# Premium subscriber cancel risk

One row per subscriber, labelled with whether they cancelled at their next renewal. Every feature is as of that subscriber's own snapshot date. This table feeds the cancel risk model, which picks who gets an offer before the price goes up.

| File | What it is |
|---|---|
| `data/original/premium_subscriber_extract_aug_nov_2026_original.csv` | The extract exactly as received (5,000 rows, 25 columns). Not edited. |
| `clean_subscriber_table.ipynb` | Notebook that builds the clean table, with every check shown |
| `data/clean/clean_subscriber_table.csv` | The clean table (5,000 rows, 33 columns) |

## Decisions
- **Cancelling:** `cancelled` = `cancelled_at_renewal`. All 764 cancellers are kept. `cancel_type` is `voluntary` (survey reason given, 675) or `unknown` (no reason, 89). The `unknown` group may include payment-failure lapses, but their pre-snapshot failure rate (72%) is no higher than stayers' (77%). `payment_failures_90d` is measured before the snapshot, so it isn't used to set the label.
- **Prediction date:** 2026-11-01. The November snapshot is `split = predict` (1,248 rows). August–October is `split = train` (3,752 rows), and all of their outcomes are known by 2026-10-31.
- **Look-ahead:** 30 days, meaning the first renewal after each row's snapshot (`days_to_renewal` is 1–30).
- **Column that gives the answer away:** `cancellation_survey_reason` is only filled in when someone cancels. On its own it scores AUC 0.94, so a model using it would look perfect in testing and be useless for the campaign. It has been **dropped**.

## Problems fixed or flagged
- `tenure_months` disagreed with the dates in 4,822 of 5,000 rows (correlation −0.02), so it was worked out again from `signup_date` and `snapshot_date`.
- In 686 rows, the active days are more than the sessions, or there are minutes with 0 sessions. These are flagged in `activity_inconsistent`.
- Days 31–60 and 61–90 listening had 101 and 108 blanks. These are filled with medians from the training rows only, and each has a `_missing` flag.
- `skip_rate_30d` has 126 blanks, which are missing data: there are no real zeros and the lowest value is 0.05. They're kept blank, with `skip_rate_missing` added.
- `price_rise_email_opened` is blank only for August, meaning the email hadn't been sent yet. It's replaced by `price_rise_email_status` (not_sent / opened / not_opened). **Open:** we don't know when emails were opened, so check this column for leakage before modelling.
- August (`pre_price_rise = 1`) came before the price rise, with a 1.7% cancel rate versus about 20% in later months. It's flagged so the model stage can drop it.

## Note: key prompt
> "Drop `cancellation_survey_reason` from the table. It is written at the moment of cancelling, so it gives the answer away. Keep a copy of the original extract untouched. Prediction date = 2026-11-01: Aug–Oct snapshots are training history, the Nov snapshot is the prediction set, and any fill-in values are calculated from training rows only."

After the drop, the leak check on training rows shows no column scoring near 0.94. The top column is now `price_rise_email_status` at 0.74, which is the email question that's still open.

---

## Stage 2: cancel risk model
| File | What it is |
|---|---|
| `DECISION_NOTE.md` | The decisions and the pass/fail bar, set before training |
| `PROMPT_train_cancel_model.md` | The prompt used to build the model |
| `data/course/premium_retention_model_table_aug_nov_2026.csv` | The course table the model was trained on |
| `train_cancel_model.ipynb` | XGBoost + Optuna training, baselines, SHAP, bar checks and scoring |
| `models/`, `reports/`, `outputs/` | The model and tuned parameters, metrics and charts, and the November 1 scores and audit |
| `MODEL_RESULTS.md` | **Result: fails the bar (AUC 0.658, top 10% at 1.23× the base rate). Don't ship as an offer ranking.** |

---

## Stage 3: offer list for the December 2026 campaign
| File | What it is |
|---|---|
| `PROMPT_build_offer_list.md` | The prompt used to build the list |
| `Retention_Campaign_Tool_Offer_List_Import_Spec.md` | The import spec the list must meet |
| `build_offer_list.py` | Builds `offer_list.csv` and measures cancellers caught compared with random |
| `offer_list.csv` | **873 subscribers × $18.00 = $15,714.00** (November 1 risk deciles 1–7) |
| `tests/test_offer_list.py` | Checks every spec rule: 17 passed, plus 2 expected fails for the spec's 5,000 rows and 90,000.00 total (awaiting approval) |
| `reports/offer_list_lift.json`, `reports/offer_list_gain.png`, `reports/offer_list_pytest.txt` | The comparison with random, the gain chart and the test output |
| `OFFER_LIST_NOTE.md` | **Catches 223 of 233 voluntary cancellers, against 163 expected at random (1.37×, p < 0.0001). Needs Daniel Okafor's approval for 873 rows.** |

---

## Stage 4: searchable offer list dashboard
Run with `streamlit run dashboard/app.py`.

| File | What it is |
|---|---|
| `PROMPT_build_dashboard.md` | The prompt used to build the dashboard |
| `Offer_List_Dashboard_Request.md` | Hannah Brooks's request |
| `reason_messages.csv`, `message_variants.csv` | Hannah's reason-to-message table, word for word |
| `dashboard/build_dashboard_data.py`, `dashboard/data/` | Status for each of the 5,000 extract subscribers, actual values for each reason, risk direction, and cancel rates by band |
| `dashboard/app.py`, `dashboard/wording.py` | The Streamlit app and its wording: search by ID or rank, a "how to use this list" panel, browse and filter, CSV download of the filtered rows, list total |
| `tests/test_dashboard.py` | Hannah's nine review lookups with AppTest. Also checks the guide panel and the download. All tests: 55 passed, 2 expected fails. |
| `reports/dashboard_lookup_SUB-103545.png`, `reports/dashboard_guide_panel.png`, `reports/dashboard_browse_download.png` | Screenshots: one lookup, the guide panel, and the browse table with its download button |
| `DASHBOARD_NOTE.md` | How to run it, what was checked, and known gaps |
