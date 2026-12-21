# Retention Campaign Tool, Offer List Import Spec

**Owner:** Mei Chen, CRM Operations Specialist, Retention Marketing
**Consumer:** Retention campaign tool, offer-list import (loaded by Daniel Okafor)
**Applies to:** December 2026 renewal cycle
**Last updated:** 2026-11-16
**Expected file name:** `offer_list.csv`

This is the column contract the campaign tool enforces at import. A file that fails any rule below is rejected whole, the importer does not partially load. Build the file from your top 5,000 ranked subscribers and validate it before committing.

---

## Field table, `offer_list_row`

Ten columns, in this exact order. No extra columns, no renames, no reordering.

| # | Column | Type | Format | Allowed values / rules | Null |
|---|--------|------|--------|------------------------|------|
| 1 | `subscriber_id` | string | `^SUB-\d{6}$` | Must exist in the Premium base (`SUB-100001`, `SUB-300000`). Unique across the file. | No |
| 2 | `risk_rank` | integer | plain digits, no thousands separator | `1`, `5000`. Unique and consecutive, every value 1..5000 appears exactly once. `1` = highest cancel risk. | No |
| 3 | `cancel_risk_score` | float | 4 decimal places, e.g. `0.8471` | `0.0000`, `1.0000` inclusive. | No |
| 4 | `reason_1` | enum | lower snake_case, exact match | One of the model feature names listed below. Top SHAP reason. | No |
| 5 | `reason_2` | enum | lower snake_case, exact match | Same enum as `reason_1`. Must differ from `reason_1`. | No |
| 6 | `reason_3` | enum | lower snake_case, exact match | Same enum as `reason_1`. Must differ from `reason_1` and `reason_2`. | No |
| 7 | `plan_type` | enum | exact case | `Individual`, `Duo`, `Family`, `Student` | No |
| 8 | `country` | enum | exact case | `US`, `UK`, `Germany`, `Brazil`, `Sweden` | No |
| 9 | `offer_code` | enum | upper case | `HALF_PRICE_3M`, the only accepted value this cycle | No |
| 10 | `discount_spend_usd` | decimal(2) | 2 decimal places, e.g. `18.00` | Fixed at `18.00` on every row. No currency symbol, no other value. | No |

### Allowed values for `reason_1`, `reason_2`, `reason_3`

Only these 19 model feature names. Anything else (including a SHAP display label, a prose phrase, or `cancellation_survey_reason`) is rejected.

```
days_since_last_listen
listening_minutes_30d
listening_minutes_31_60d
listening_minutes_61_90d
sessions_30d
active_days_30d
skip_rate_30d
playlists_created_90d
offline_downloads_30d
devices_used_30d
tenure_months
monthly_price
price_before_rise
payment_failures_90d
support_contacts_90d
price_rise_email_opened
plan_type
country
payment_method
```

### Header row (copy verbatim)

```
subscriber_id,risk_rank,cancel_risk_score,reason_1,reason_2,reason_3,plan_type,country,offer_code,discount_spend_usd
```

---

## File-level reject rules

The importer rejects the file if any of these fail.

1. **Encoding**, UTF-8, no byte-order mark.
2. **Delimiter**, comma. No quoting is needed; no field in this spec may contain a comma.
3. **Line endings**, `\n` or `\r\n`, consistent throughout. Final newline optional.
4. **Header**, exactly one header row, matching the verbatim header above (names, order, case).
5. **Row count**, exactly 5,000 data rows. Not 4,999, not 5,001.
6. **Unique IDs**, no `subscriber_id` appears twice.
7. **No blank cells**, every cell on every row is populated. Empty strings, `NA`, `NaN`, `None` and `null` all count as blank.
8. **Rank ordering**, rows sorted by `risk_rank` ascending, and `cancel_risk_score` must not increase as `risk_rank` increases (ties are allowed, a rise is not).
9. **Spend total**, `sum(discount_spend_usd)` must equal `90000.00`, the full retention offer budget for this cycle (5,000 × 18.00).

The 5,000 cut-off is set by the offer budget, not by a score threshold. Do not trim or pad the file to hit a rounder score boundary.

---

## Notes

- This spec defines format only; it holds no subscriber rows. Scores and reasons come from your stage 2 score file (`subscriber_id`, `snapshot_date`, `cancel_risk_score`, `reason_1`, `reason_2`, `reason_3`); `plan_type` and `country` come from the shared extract `spotify_premium_subscriber_activity_billing_aug_nov_2026.csv`.
- `snapshot_date` is **not** an import column. Rank over the 2026-11-01 prediction-date scores and drop the column.
- Suggested check before committing: a pytest module (e.g. `tests/test_offer_list.py`) that reads `offer_list.csv` and asserts every row in the field table plus all nine file-level rules. Keep it in the repo next to the list.
- Due into the campaign tool 2026-12-08, ahead of the 2026-12-10 offer list review with Daniel Okafor and Mei Chen. Load happens only after Marcus Holt's zero-leaked-columns sign-off.
- Format questions: Mei Chen, CRM Operations. Budget or offer-code changes: Daniel Okafor, Retention Campaign Lead.