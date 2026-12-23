"""Prepare the data the dashboard reads. Run once from the repo root:  python dashboard/build_dashboard_data.py
Writes dashboard/data/lookup.csv (one row per extract subscriber) and dashboard/data/band_rates.csv.
offer_list.csv is not changed."""
import json
import nbformat
import numpy as np
import pandas as pd
import shap
import xgboost as xgb
from sklearn.model_selection import StratifiedKFold

PRED_DATE = '2026-11-01'
ol = pd.read_csv('offer_list.csv', dtype=str)
clean = pd.read_csv('data/clean/clean_subscriber_table.csv')
scores = pd.read_csv('outputs/november_cancel_scores.csv')

# rebuild the training and November feature matrices exactly as train_cancel_model.ipynb (cells 1 and 3)
nb = nbformat.read('train_cancel_model.ipynb', 4); g = {}
for i in (1, 3):
    exec(nb.cells[i].source, g)
Xtr, ytr = g['Xtr'], g['ytr']
Xte = g['Xte'].reset_index(drop=True)
te_ids = g['df'].loc[g['te'], 'subscriber_id'].reset_index(drop=True)
best = json.load(open('models/best_params.json'))

# --- band rates: Sep-Oct out-of-fold scores (no November outcomes) ---
oof = np.zeros(len(ytr))
for a, b in StratifiedKFold(5, shuffle=True, random_state=42).split(Xtr, ytr):
    m = xgb.XGBClassifier(**best, objective='binary:logistic', tree_method='hist', random_state=42, n_jobs=2)
    oof[b] = m.fit(Xtr.iloc[a], ytr.iloc[a]).predict_proba(Xtr.iloc[b])[:, 1]
d = pd.DataFrame({'p': oof, 'y': ytr.values}).sort_values('p', ascending=False).reset_index(drop=True)
d['risk_decile'] = np.ceil((d.index + 1) / len(d) * 10).astype(int)
bands = d.groupby('risk_decile').agg(cancel_rate=('y', 'mean'), subscribers=('y', 'size')).reset_index()
bands['cancel_rate'] = bands.cancel_rate.round(3)
bands.to_csv('dashboard/data/band_rates.csv', index=False)

# --- does each listed reason raise or lower that subscriber's risk? (SHAP, one-hots summed to base feature) ---
model = xgb.XGBClassifier(); model.load_model('models/xgb_cancel_model.json')
sv = pd.DataFrame(shap.TreeExplainer(model).shap_values(Xte), columns=Xte.columns, index=te_ids)
RENAME = {'tenure_months_calc': 'tenure_months', 'price_increase': 'monthly_price'}
base = lambda f: f.split('=')[0] if '=' in f else RENAME.get(f, f)
sv_base = sv.T.groupby(sv.columns.map(base)).sum().T

nov = clean[clean.snapshot_date == PRED_DATE].set_index('subscriber_id')
rows = []
for _, r in ol.iterrows():
    sid = r.subscriber_id; out = {'subscriber_id': sid, 'status': 'on_list'}
    for k in (1, 2, 3):
        f = r[f'reason_{k}']
        v = nov.at[sid, f]   # actual Nov 1 value from the clean table (tenure_months there is the recalculated one)
        # the clean table filled blank 31-60d / 61-90d listening with the training median; show those as blank
        filled = f + '_missing' in nov.columns and nov.at[sid, f + '_missing'] == 1
        out[f'reason_{k}_value'] = '' if (pd.isna(v) or filled) else str(v)
        out[f'reason_{k}_raises_risk'] = bool(sv_base.at[sid, f] > 0)
    rows.append(out)
listed = set(ol.subscriber_id)
low = scores[~scores.subscriber_id.isin(listed)]
assert (low.risk_decile >= 8).all()
rows += [{'subscriber_id': s, 'status': 'low_risk', 'risk_decile': int(dcl)} for s, dcl in zip(low.subscriber_id, low.risk_decile)]
earlier = clean[clean.snapshot_date != PRED_DATE]
rows += [{'subscriber_id': s, 'status': 'earlier_snapshot_only', 'snapshot_date': dt} for s, dt in zip(earlier.subscriber_id, earlier.snapshot_date)]
lookup = pd.DataFrame(rows)
assert lookup.subscriber_id.is_unique and len(lookup) == len(clean) == 5000
counts = lookup.status.value_counts().to_dict()
assert counts == {'earlier_snapshot_only': 3752, 'on_list': 873, 'low_risk': 375}, counts
lookup['risk_decile'] = lookup.risk_decile.astype('Int64')
lookup.to_csv('dashboard/data/lookup.csv', index=False)

flags = lookup[lookup.status == 'on_list'][[f'reason_{k}_raises_risk' for k in (1, 2, 3)]]
print(counts); print(bands.to_string(index=False))
print('listed reasons that lower risk:', int((~flags.astype(bool)).sum().sum()), 'of', flags.size,
      '| rows with no risk-raising reason:', int((~flags.astype(bool)).all(axis=1).sum()))
