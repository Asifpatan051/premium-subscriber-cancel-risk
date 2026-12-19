# Prompt for Claude Code: train, tune and score the cancel risk model

Build a notebook `train_cancel_model.ipynb` that trains an XGBoost cancel risk model, tunes it with Optuna, checks it against the bar in `DECISION_NOTE.md`, and scores every November 1 subscriber. Read `DECISION_NOTE.md` first. Its decisions and bar are fixed, so don't change them to fit the results.

## Inputs
- `data/course/premium_retention_model_table_aug_nov_2026.csv`: the course table (5,000 rows, 25 columns). This is the modelling data.
- `data/original/premium_subscriber_extract_aug_nov_2026_original.csv`: use it **only** to bring back `cancel_type` by `subscriber_id`: `voluntary` if `cancellation_survey_reason` is filled, `unknown` if it's blank and `cancelled_at_renewal = 1`. Assert that the IDs match one-to-one.

## 1. Prepare the data (point-in-time, no leakage)
- Label: `y = cancelled_at_renewal`.
- Split by `snapshot_date`: **train** = 2026-09-01 and 2026-10-01; **test/score** = 2026-11-01. Leave August out of training (it came before the price rise). Assert that every training row's `next_renewal_date` is before 2026-11-01.
- Drop as features: `subscriber_id`, `snapshot_date`, `signup_date`, `next_renewal_date`, `cancellation_survey_reason`, `cancelled_at_renewal`, `cancel_type`, raw `tenure_months`, and `price_before_rise` (it's included in `price_increase`).
- Build:
  - `tenure_months` = whole months from `signup_date` to `snapshot_date`
  - `price_increase` = `monthly_price − price_before_rise`
  - `days_to_renewal` = `next_renewal_date − snapshot_date`
  - `listen_trend_30_vs_31_60` = `listening_minutes_30d / (listening_minutes_31_60d + 1)`
  - `listen_trend_31_60_vs_61_90` = the same ratio for the two earlier windows
  - `activity_inconsistent` = active days > sessions, or minutes > 0 with 0 sessions
  - `_missing` flags for `listening_minutes_31_60d`, `listening_minutes_61_90d` and `skip_rate_30d`
- **Leave blanks as NaN** (XGBoost handles them natively). Don't fill with 0 or medians.
- One-hot encode `plan_type`, `country` and `payment_method` using categories from the training rows only.
- `price_rise_email_status` (opened / not_opened from `price_rise_email_opened`): **leave it out of the main model.** Build it only for the comparison model in step 4.

## 2. Simple rules to beat
On November, report the AUC of each single feature on its own (with the sign flipped where needed) and a plain logistic regression. The best single feature, excluding email, is the score to beat. It should be about 0.64.

## 3. Train and tune
- XGBoost `XGBClassifier(objective="binary:logistic", eval_metric="auc", tree_method="hist", random_state=42)`.
- Optuna: TPE sampler with seed 42, **60 trials**. The objective is the **mean AUC from 5-fold stratified cross-validation on the training rows only** (September–October), with early stopping (50 rounds) inside each fold. Search over:
  - `max_depth` 2–6, `learning_rate` 0.01–0.2 (log), `n_estimators` up to 2,000 with early stopping
  - `min_child_weight` 1–20, `subsample` 0.6–1.0, `colsample_bytree` 0.5–1.0
  - `reg_lambda` 1e-3–10 (log), `reg_alpha` 1e-3–10 (log), `gamma` 0–5
  - `scale_pos_weight` between 1 and (negatives / positives)
- Refit on all September–October rows using the best parameters, with the average best number of trees from cross-validation.
- **Score November exactly once.** Never use November labels for tuning, early stopping, feature choices or picking thresholds.

## 4. Comparison model
Retrain with the same tuned settings, adding `price_rise_email_status`. Report its November AUC next to the main model. Don't ship it: it's there to show how much the email column might be adding, which could be a leak.

## 5. Check against the bar (DECISION_NOTE.md)
Report pass or fail for each check, with the numbers:
1. The test design was followed (state the row counts per split).
2. November AUC compared with the best simple rule (+0.05 needed). **If AUC ≥ 0.90, stop, report the top features, and don't score.**
3. Cancel rate in the top 5%, 10% and 20% compared with the November base rate (the top 10% needs at least 2× the base).
4. SHAP (`TreeExplainer`) on November: a bar chart of the top 15 drivers and a beeswarm plot. Flag any red-flag feature from the note.
5. The share of `cancel_type = unknown` among actual cancellers in the top 10%.
6. Stability: train on September with the same settings and test on October (AUC within 0.03 of November). November AUC by `plan_type` and `country` for groups with at least 100 rows. A calibration plot (10 bins) and the Brier score.

## 6. Score everyone on November 1
Write `outputs/november_cancel_scores.csv` with one row for each of the 1,248 November 1 subscribers. Columns: `subscriber_id`, `cancel_risk` (the predicted chance), `risk_rank` (1 = highest), `risk_decile` (1 = top 10%), `in_top_10pct`, and the **three biggest SHAP drivers for each subscriber** with their values. Leave the label and `cancel_type` out of this file. Write them to a separate `outputs/november_audit.csv` for checking only.

## Outputs
- `train_cancel_model.ipynb`, run from start to finish
- `models/xgb_cancel_model.json` and `models/best_params.json`
- `reports/metrics.json` (simple rules, cross-validation AUC, November AUC, top-slice cancel rates, unknown share, stability, Brier score)
- `reports/shap_bar.png`, `reports/shap_beeswarm.png`, `reports/calibration.png`
- `outputs/november_cancel_scores.csv`, `outputs/november_audit.csv`
- A short `MODEL_RESULTS.md` with the bar table filled in, including pass/fail, and a one-line recommendation: ship to a careful first campaign / ship more widely / don't ship.

Fix random seeds everywhere. Pin package versions in `requirements.txt`. Commit everything with a message that quotes this prompt's first line.
