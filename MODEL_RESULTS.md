# Cancel risk model: results against the bar

**Recommendation: don't ship as an offer ranking.** The model fails check 2 (AUC) and check 3 (top-slice cancel rate). It can't rank risk better than "days since last listen" on its own. The one useful thing it does is find a clearly safe group (see below).

Setup: XGBoost tuned with Optuna (60 trials, 5-fold cross-validation on September–October, 2,489 rows and 482 cancellers). November 1 (1,248 rows, 260 cancellers, 20.8% base rate) was scored once. No leak alarm. Full numbers are in `reports/metrics.json`.

| # | Check | Result | Pass? |
|---|---|---|---|
| 1 | Test design | Trained on September–October, tested on November once. November labels weren't used for tuning or early stopping. August left out. | ✅ |
| 2 | November AUC ≥ best single rule + 0.05 | **0.658.** The best single rule (`days_since_last_listen`) scores 0.665 and logistic regression 0.648. Cross-validation AUC was 0.673. Not below 0.90, so no leak alarm. | ❌ |
| 3 | Top 10% cancel rate ≥ 2× base | Top 5% 22.6%, **top 10% 25.6% (1.23×)**, top 20% 28.8%, against a 20.8% base rate | ❌ |
| 4 | SHAP drivers make sense | Top drivers are days since last listen, active days, minutes in the last 30 days, sessions, and listening trends. None are dates or month stand-ins. **Caution:** 12 of the top 124 places go to subscribers with blank days 31–60 listening. The model learned that blank means risky from 44 training rows (34% cancelled), but in November that group cancelled at only 8%. | ⚠️ |
| 5 | The right people | 2 of the 32 actual cancellers in the top 10% are `unknown` type (6%, under the 20% limit) | ✅ |
| 6 | Stable | Trained on September and tested on October: AUC 0.640 (within 0.03). Plan and country groups: 0.632–0.711 (all within 0.05). **Calibration fails:** the average predicted chance is 0.42 against an actual 0.21, and the Brier score is 0.202, worse than predicting the overall rate for everyone (0.165), because of `scale_pos_weight`. | ⚠️ |

## What the model actually learned
The cancel rate by risk decile is flat at **25–32% for deciles 1–7**, then drops to **3–5% for deciles 8–10**. The model mostly makes one split, between people who listened recently and people who didn't. Inside the at-risk 70%, its ordering is about as good as random. So:
- **Usable:** deciles 8–10 (about 375 subscribers) cancel at about 3%. They can safely be left out of any offer.
- **Not usable:** a top 10% or top 20% offer list, because it isn't much better than picking at random from the people who haven't listened recently.

## Email comparison (not shipped)
Adding `price_rise_email_opened` raises November AUC from 0.658 to **0.722 (+0.065)**. On its own it scores 0.594 on November. The 0.71 seen earlier was mostly August. We still don't know when emails were opened, so this gain can't be trusted yet.

## What would help
1. **Resolve the last-30-days window.** `days_since_last_listen` and `listening_minutes_30d` carry nearly all the signal, and the 45% of subscribers showing zero minutes may be a cut-short window. Rebuild the listening windows from session logs ending exactly on each snapshot date.
2. **Get email open timestamps.** If opens happened before the snapshot, the email column is a fair feature and is worth about +0.06 AUC.
3. **Fix calibration** before using predicted chances for offer costs: drop `scale_pos_weight` or recalibrate on training folds.
4. **Treat missing listening history as unknown, not as a risk signal.** Either drop the blanks' effect or require more rows before the model can use it.

`outputs/november_cancel_scores.csv` is kept for transparency, but it **must not be used as a campaign list** until the bar is passed.
