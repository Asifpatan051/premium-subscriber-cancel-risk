"""Build offer_list.csv (Retention Campaign Tool import spec) and measure cancellers caught vs random.
See PROMPT_build_offer_list.md. Run from the repo root: python build_offer_list.py"""
import json, numpy as np, pandas as pd, xgboost as xgb, shap, nbformat, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt

ENUM = """days_since_last_listen listening_minutes_30d listening_minutes_31_60d listening_minutes_61_90d sessions_30d
active_days_30d skip_rate_30d playlists_created_90d offline_downloads_30d devices_used_30d tenure_months monthly_price
price_before_rise payment_failures_90d support_contacts_90d price_rise_email_opened plan_type country payment_method""".split()
RENAME = {'tenure_months_calc': 'tenure_months', 'price_increase': 'monthly_price'}
def to_enum(f):
    f = f.split('=')[0] if '=' in f else RENAME.get(f, f)
    return f if f in ENUM else None   # days_to_renewal, listen_trend_*, activity_inconsistent, *_missing -> skipped

# --- rebuild the November feature matrix exactly as train_cancel_model.ipynb sections 1 (cells 1 and 3) ---
nb = nbformat.read('train_cancel_model.ipynb', 4); g = {}
for i in (1, 3): exec(nb.cells[i].source, g)
Xte, te_ids = g['Xte'].reset_index(drop=True), g['df'].loc[g['te'], 'subscriber_id'].reset_index(drop=True)

scores = pd.read_csv('outputs/november_cancel_scores.csv')
clean = pd.read_csv('data/clean/clean_subscriber_table.csv')
nov = clean[clean.snapshot_date == '2026-11-01'][['subscriber_id', 'plan_type', 'country', 'cancel_type']]
audit = pd.read_csv('outputs/november_audit.csv')[['subscriber_id', 'cancelled_at_renewal', 'cancel_type']]
assert len(scores) == 1248 and set(scores.subscriber_id) == set(te_ids) == set(nov.subscriber_id)

# sanity: saved model reproduces the stage 2 scores
model = xgb.XGBClassifier(); model.load_model('models/xgb_cancel_model.json')
p = pd.Series(model.predict_proba(Xte)[:, 1], index=te_ids)
assert np.allclose(p.loc[scores.subscriber_id].values, scores.cancel_risk.values, atol=1e-6)

# --- 1. who gets an offer: deciles 1-7 ---
lst = scores[scores.risk_decile <= 7].sort_values(['cancel_risk', 'subscriber_id'], ascending=[False, True]).reset_index(drop=True)
K = len(lst); assert K == 873
lst['risk_rank'] = np.arange(1, K + 1)

# --- 2. reasons from SHAP, mapped to the spec enum ---
sv = pd.DataFrame(shap.TreeExplainer(model).shap_values(Xte), columns=Xte.columns, index=te_ids)
reasons, skipped = [], 0
for sid in lst.subscriber_id:
    out = []
    for f in sv.loc[sid].abs().sort_values(ascending=False).index:
        e = to_enum(f)
        if e is None: skipped += 1; continue
        if e not in out: out.append(e)
        if len(out) == 3: break
    assert len(out) == 3, sid
    reasons.append(out)
lst[['reason_1', 'reason_2', 'reason_3']] = pd.DataFrame(reasons)
lst = lst.merge(nov[['subscriber_id', 'plan_type', 'country']], on='subscriber_id', how='left', validate='1:1')
assert lst[['plan_type', 'country']].notna().all().all()
lst['cancel_risk_score'] = lst.cancel_risk.round(4)
assert (lst.cancel_risk_score.diff().dropna() <= 0).all()
lst['offer_code'] = 'HALF_PRICE_3M'; lst['discount_spend_usd'] = 18.00
COLS = 'subscriber_id,risk_rank,cancel_risk_score,reason_1,reason_2,reason_3,plan_type,country,offer_code,discount_spend_usd'.split(',')
lst = lst.sort_values('risk_rank')[COLS]
out = lst.assign(cancel_risk_score=lst.cancel_risk_score.map('{:.4f}'.format),
                 discount_spend_usd=lst.discount_spend_usd.map('{:.2f}'.format))
with open('offer_list.csv', 'w', encoding='utf-8', newline='') as fh:   # UTF-8, no BOM, \n endings
    fh.write(out.to_csv(index=False, lineterminator='\n'))

# --- 3. cancellers caught vs random (November outcomes; measurement only) ---
pop = scores[['subscriber_id', 'risk_rank']].merge(audit, on='subscriber_id', validate='1:1').sort_values('risk_rank').reset_index(drop=True)
N = len(pop); on = pop.subscriber_id.isin(lst.subscriber_id).values
y_all = pop.cancelled_at_renewal.values == 1
y_vol = (pop.cancel_type == 'voluntary').values
y_unk = (pop.cancel_type == 'unknown').values
rng = np.random.default_rng(42); SIMS = 10_000
def measure(y, k_mask):
    k, C = int(k_mask.sum()), int(y.sum()); caught = int(y[k_mask].sum()); base = k * C / N
    sims = np.array([y[rng.choice(N, k, replace=False)].sum() for _ in range(SIMS)])
    return dict(list_size=k, cancellers_total=C, caught=caught, random_baseline=round(base, 1), lift=round(caught / base, 3),
                share_caught=round(caught / C, 3), random_share=round(k / N, 3),
                random_95pct_range=[int(np.percentile(sims, 2.5)), int(np.percentile(sims, 97.5))],
                p_value=round(float((sims >= caught).mean()), 4))
res = dict(N=N, K=K, spend_usd=round(K * 18.0, 2),
           all_cancellers=measure(y_all, on), voluntary=measure(y_vol, on), unknown=measure(y_unk, on))
caught_all = res['all_cancellers']['caught']
res['offers_to_stayers'] = K - caught_all; res['spend_on_stayers_usd'] = round((K - caught_all) * 18.0, 2)
res['cost_per_canceller_caught'] = dict(model=round(K * 18 / caught_all, 2), random=round(K * 18 / (K * y_all.sum() / N), 2))
res['cost_per_voluntary_caught'] = dict(model=round(K * 18 / res['voluntary']['caught'], 2), random=round(K * 18 / (K * y_vol.sum() / N), 2))
gain = []
for f in (0.10, 0.20, 0.30, 0.50, 0.70, 1.00):
    k = int(N * f); m = np.arange(N) < k  # floor: 70% -> 873 = the offer list
    for name, y in (('all', y_all), ('voluntary', y_vol)):
        c = int(y[m].sum()); b = k * y.sum() / N
        gain.append(dict(top=f'{int(f*100)}%', group=name, offers=k, caught=c, random_baseline=round(b, 1), lift=round(c / b, 3), share_caught=round(c / y.sum(), 3)))
res['gain_table'] = gain
res['reasons'] = dict(skipped_non_enum_features=skipped,
                      frequency={c: lst[c].value_counts().to_dict() for c in ('reason_1', 'reason_2', 'reason_3')})
json.dump(res, open('reports/offer_list_lift.json', 'w'), indent=2)

x = np.arange(N + 1) / N
plt.figure(figsize=(6, 5))
for name, y in (('All cancellers', y_all), ('Voluntary cancellers', y_vol)):
    plt.plot(x, np.r_[0, np.cumsum(y)] / y.sum(), label=name)
plt.plot([0, 1], [0, 1], '--', c='grey', label='Random')
plt.axvline(K / N, c='k', lw=0.8, ls=':'); plt.text(K / N + 0.01, 0.55, f'offer list:\ntop {K} ({K/N:.0%})')
plt.xlabel('Share of November subscribers offered (by risk rank)'); plt.ylabel('Share of cancellers caught')
plt.title('Offer list gain vs random — Nov 1, 2026'); plt.legend(loc='upper left'); plt.tight_layout()
plt.savefig('reports/offer_list_gain.png', dpi=120)
print(json.dumps({k: v for k, v in res.items() if k not in ('gain_table', 'reasons')}, indent=1))
print(pd.DataFrame(gain).to_string(index=False)); print('skipped', skipped); print(res['reasons']['frequency']['reason_1'])
