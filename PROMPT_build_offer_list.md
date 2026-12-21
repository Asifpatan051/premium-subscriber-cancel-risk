# Prompt for Claude Code: build the offer list and measure its gain over random

Build `offer_list.csv` for the Retention Campaign Tool from our November 1 scores, check it against `Retention_Campaign_Tool_Offer_List_Import_Spec.md` with pytest, and measure how many cancellers it catches compared with picking at random. Read `DECISION_NOTE.md`, `MODEL_RESULTS.md` and the import spec first. The decisions below are fixed, so don't change them to improve the numbers.

**Source files:** the stage 2 score file is `outputs/november_cancel_scores.csv`. It has 1,248 rows, one per 2026-11-01 subscriber: `subscriber_id`, `cancel_risk`, `risk_rank`, `risk_decile`, `in_top_10pct`, and the top 3 SHAP drivers with their values and SHAP amounts. It has no `snapshot_date` column, because every row is 2026-11-01. The clean extract is `data/clean/clean_subscriber_table.csv`. It has 5,000 rows and 33 columns, one row per subscriber for August–November 2026, with `cancellation_survey_reason` removed. It includes `split`, `snapshot_date`, `cancelled`, `cancel_type` (voluntary/unknown), `plan_type`, `country`, recalculated `tenure_months`, `price_rise_email_status`, and the missing-value and data-problem flags.

## Inputs (from this repo; use our own versions, not the original extract)
- `outputs/november_cancel_scores.csv`: November 1 scores (1,248 rows; `cancel_risk`, `risk_rank`, `risk_decile`)
- `models/xgb_cancel_model.json`, plus the data preparation in `train_cancel_model.ipynb` (sections 1–2), to rebuild the November feature matrix and SHAP values
- `data/clean/clean_subscriber_table.csv`: where `plan_type`, `country` and `cancel_type` come from (`snapshot_date == 2026-11-01`)
- `outputs/november_audit.csv`: November outcomes (`cancelled_at_renewal`, `cancel_type`). **Use these only for measurement in step 3, never for choosing who goes on the list.**

## 1. Who gets an offer (fixed decisions)
- Eligible: the 1,248 subscribers with a 2026-11-01 score. No August–October rows and no padding.
- **Cut-off: risk deciles 1–7 (`risk_decile <= 7`) = 873 subscribers.** Leave out deciles 8–10. On September–October scores the model didn't train on, they cancel at about 3%, while deciles 1–7 sit at 21–31% with no reliable order between them.
- `risk_rank` = 1..873, by `cancel_risk` from highest to lowest. Break ties by `subscriber_id` ascending.
- Spend = 873 × 18.00 = **15,714.00**. This breaks spec rules 5 and 9 (5,000 rows and 90,000.00). That's deliberate and must be approved by Daniel Okafor before loading. Don't pad or trim to get around it.

## 2. Build `offer_list.csv` exactly to the spec
- The header copied exactly: `subscriber_id,risk_rank,cancel_risk_score,reason_1,reason_2,reason_3,plan_type,country,offer_code,discount_spend_usd`
- `cancel_risk_score` = `cancel_risk` rounded to 4 decimals, written as `0.0000`. After rounding, assert it never rises as rank goes down.
- **Reasons:** recompute SHAP for the 873 rows from the saved model. Rank each row's features by |SHAP|, convert each name to one of the spec's 19 allowed names, remove duplicates keeping the first, and take the first 3. Conversions:
  - `plan_type=*` → `plan_type`, `country=*` → `country`, `payment_method=*` → `payment_method`
  - `tenure_months_calc` → `tenure_months`, `price_increase` → `monthly_price`
  - **No allowed equivalent, so skip:** `days_to_renewal`, `listen_trend_30_vs_31_60`, `listen_trend_31_60_vs_61_90`, `activity_inconsistent`, and all `*_missing` flags
  - Never use `cancellation_survey_reason`. Assert every row ends up with 3 different allowed names.
- `plan_type` and `country` are joined from the clean table, with exact spelling and case. Assert there are no unmatched IDs.
- `offer_code` = `HALF_PRICE_3M`, `discount_spend_usd` = `18.00` on every row.
- Write UTF-8 with no BOM, `\n` line endings, no quoting and no index column.

## 3. Measure cancellers caught compared with random
Use the November outcomes. The scores were fixed before these outcomes were looked at, so this is a check on what we already have, not tuning. N = 1,248 subscribers, C = 260 cancellers (233 voluntary, 27 unknown), K = list size.
- **Cancellers caught** = cancellers on the list.
- **Random baseline** = K × C / N. That's what picking K subscribers at random would catch on average: 873 × 260 / 1,248 = 181.9.
- **Lift** = caught ÷ random baseline. **Share of cancellers caught** = caught ÷ C (random gets K / N = 70%).
- **Is the gain real?** Draw 10,000 random lists of size K (seed 42). Report the random 95% range and the share of random lists that catch at least as many as ours (a p-value).
- Repeat all of it for **voluntary cancellers only** (C = 233, baseline = K × 233 / N). This is the main result, because only people choosing to cancel can be kept by an offer. Report the unknown group (27) separately.
- Also report:
  - **Offers to people who stayed** (K − caught) and the money spent on them
  - **Cost per canceller caught** compared with random (15,714 ÷ caught, against 15,714 ÷ 181.9)
  - A **gain table** for the top 10%, 20%, 30%, 50%, 70% and 100%, showing caught, random baseline, lift and share, for all cancellers and for voluntary only
- Save a gain chart showing the share of cancellers caught against the share of subscribers offered, for the model compared with the random diagonal.

## 4. Test against the spec
Write `tests/test_offer_list.py` (pytest) that reads `offer_list.csv` and checks every rule in the field table plus all nine file-level rules:
- encoding and BOM, delimiter, line endings, the exact header
- unique IDs and the `^SUB-\d{6}$` format, no blank or NA/null cells
- ranks running from 1 to N in order, scores not rising and to 4 decimals within 0–1
- the reason names, and the three reasons on each row being different
- the allowed plan and country values, the offer code, and spend of 18.00 on every row

Use `N_ROWS = 873` and `SPEND_TOTAL = 15714.00` as named settings. Add two tests that check the spec's own 5,000 rows and 90,000.00 total, marked `@pytest.mark.xfail(strict=True, reason="Awaiting Daniel Okafor approval for a 873-row / 15,714.00 list")`, so the known clash shows up in every run rather than being hidden.

## Hand back for review
1. `offer_list.csv` (873 rows)
2. `tests/test_offer_list.py` and the full pytest output (everything passes except the 2 expected xfails)
3. `reports/offer_list_lift.json` and `reports/offer_list_gain.png`
4. `OFFER_LIST_NOTE.md`, one page:
   - the size and spend, and the budget request for Daniel
   - caught compared with random, lift and the p-value, for all and voluntary cancellers
   - the gain table
   - how many reasons had to be skipped and moved down, and how often each allowed reason appears in reason_1–3
   - caveats: the model failed our bar (MODEL_RESULTS.md), predicted chances run about 2× too high, ranks inside deciles 1–7 aren't meaningful, and the recommendation to keep a random 10–20% of eligible subscribers out of the campaign as a control group to measure the save rate
5. One commit, with a message that quotes this prompt's first line. Push it, then give me the commit link.
