# Decision note: cancel risk model

**Goal:** rank subscribers on the 2026-11-01 snapshot by their chance of cancelling at their next renewal, within a 30-day look-ahead, so offers go to the people most likely to leave.
**Data:** the course table *Premium Retention Model Table – Subscriber Snapshots (Aug–Nov 2026)* has 5,000 rows and 25 columns. It is identical to the original extract except that `cancellation_survey_reason` is blank in every row.

## Decisions already made
- **Label:** `cancelled_at_renewal`. All 764 cancellers are kept. `cancel_type` (voluntary 675 / unknown 89) is brought back from the original extract by `subscriber_id` and used only to check results, never as a feature.
- **Prediction date:** 2026-11-01. Training uses September–October snapshots (2,489 rows), and the November snapshot (1,248 rows) is the held-out test and scoring set. August is left out of training because it came before the price rise (1.7% cancel rate, email not sent yet), so it is a different situation from November.
- **Features:** each one is as of its own row's snapshot date. Excluded: `subscriber_id`, the raw dates, `next_renewal_date`, `cancellation_survey_reason`, the raw `tenure_months` (which is wrong, so tenure is worked out again from the dates), and `cancel_type`.
- **Email column:** `price_rise_email_status` (opened / not_opened) is **left out of the main model** until we know whether opens are counted up to the snapshot date. A version with it is trained only for comparison.

## The bar (set before seeing any results)
The model is used only if it passes checks 1–4. It is rolled out more widely only if it also passes 5–6.

| # | Check | Pass |
|---|---|---|
| 1 | **Test design** | Train September–October, test November once. Never a random split. November labels are not used for training or tuning. |
| 2 | **AUC on November** | At least **0.05 above** the best single-column simple rule (about 0.64 without the email column). A realistic target is 0.72–0.80. **0.90 or above is a leak alarm: stop and investigate, don't ship.** |
| 3 | **Top of the ranking** | The top 10% cancel at least **2× the November base rate** (about 21%, so 45% or more). Also report the top 5% and top 20%. |
| 4 | **SHAP drivers make sense** | Top drivers are behaviour from before the snapshot: drops in listening, days since last listen, active days, price increase, plan. **Red flags:** date or month stand-ins, `activity_inconsistent` or `_missing` flags near the top, or any ID or date. |
| 5 | **The right people** | Report what share of the top 10% are `cancel_type = unknown` (possible payment lapses). If it's over 20%, route them to payment reminders, not discounts. Keep a random group out of the campaign so we can measure how many offers actually keep people. |
| 6 | **Stable across groups** | Training on September and testing on October gives a similar AUC (within about 0.03). No plan or country with at least 100 rows scores more than 0.05 below the overall AUC. Predicted chances are reasonably accurate (checked with a calibration plot and Brier score). |

## Still open
- Whether email opens are counted up to the snapshot date or up to today.
- Whether the last-30-days listening drop-off (45% of subscribers with zero minutes) is real, or a cut-short window.
