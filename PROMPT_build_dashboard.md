# Prompt for Claude Code: build Hannah's searchable offer list dashboard

Build a Streamlit dashboard (`dashboard/app.py`) that lets Hannah Brooks look up any subscriber ID and browse the December offer list. It runs on her laptop from this repo with `streamlit run dashboard/app.py`, with no hosted service. It must cover all 5,000 subscribers in our extract: the 873 on the list get a full lookup, and everyone else gets a clear "not on this month's offer list" result. Read `Offer_List_Dashboard_Request.md` (Hannah's request), `Retention_Campaign_Tool_Offer_List_Import_Spec.md` and `OFFER_LIST_NOTE.md` first. Don't change `offer_list.csv`.

## Source files (use ours, not the original extract)
- `offer_list.csv`: the 873-row list, the only source for the ID, rank, score, the three reason labels, plan, country, offer code and discount. **Read every column as text** (`dtype=str`) and show the values exactly as they are in the file. Never format the score again: it stays at 4 decimals, as in the spec.
- `reason_messages.csv`: create it from Hannah's reason-to-message table, word for word. Columns: `reason_label, plain_english_reason, message_variant`, 19 rows. Also create `message_variants.csv` (`message_variant, copy_leads_with`, 7 rows).
- `data/clean/clean_subscriber_table.csv`: the actual feature values (November 1 rows) shown beside each reason, plus each subscriber's snapshot dates for the "not on the list" cases.
- `outputs/november_cancel_scores.csv`: `risk_decile` for the 375 November subscribers who aren't on the list (bands 8–10).
- `models/xgb_cancel_model.json` and the data preparation in `train_cancel_model.ipynb`: used only to work out whether each listed reason raises or lowers that subscriber's risk (see step 1).

## 1. Prepare the data — `dashboard/build_dashboard_data.py` (run once; commit the output)
Write `dashboard/data/lookup.csv`, one row per subscriber in the extract (5,000 rows):
- `status`: `on_list` (873) / `low_risk` (scored November 1, deciles 8–10: 375) / `earlier_snapshot_only` (August–October only: 3,752). Assert the counts add up to 5,000.
- For `low_risk`: `risk_decile`. For `earlier_snapshot_only`: `snapshot_date`.
- For `on_list`: for each of reason_1–3, the subscriber's actual November 1 value and a `raises_risk` flag. Work out the flag from SHAP using the saved model, adding up one-hot columns to their base feature (for example all `country=*` → `country`). It's `True` when the total SHAP for that feature is above 0.

Write `dashboard/data/band_rates.csv` with the cancel rate for each risk band, from September–October scores the model didn't train on (5-fold, same settings and seed as the model). **Don't use November outcomes.**

## 2. What a lookup on the list shows (exact wording)
```
SUB-103545 · On this month's offer list

Risk rank 1 of 873 · Cancel risk score 0.6548
Subscribers anywhere on this list (risk bands 1–7) cancelled about 21–31% of the
time, with no reliable difference between bands. Use the score to rank, not as a
chance of cancelling.

Why they may leave
1. Hasn't listened for a while ............. 40 days since last listen
   → RE-ENGAGE: Come back to your music, with the half-price offer
2. ...
3. ...

Lead with: RE-ENGAGE (from reason 1)

Plan Individual · Country US · Offer HALF_PRICE_3M · Discount $18.00
```
- "of 873" is the row count of `offer_list.csv`. Take the 21–31% range from `band_rates.csv`, not as a fixed number.
- Plain-English reason, variant and "copy leads with" are matched exactly on the reason label from `reason_messages.csv` / `message_variants.csv`. If a label has no match, show an error, not a fallback.
- Values have a unit for each feature: days, minutes, sessions, active days, %, playlists, downloads, devices, months, $, failures, contacts. Show plan, country and payment method as their text values. **A blank value reads "no listening recorded for this period" (or "no data recorded"), never 0.**
- If `raises_risk` is False, show the reason, its value and the note **"↓ lowers this subscriber's risk: don't lead with this"** in place of the variant line. "Lead with" uses the first reason that raises risk. If none do, it reads "GENERAL: Standard half-price offer copy".
- Every lookup shows all ten offer list fields.

## 3. What a lookup not on the list shows
The headline is always **"SUB-XXXXXX is not on this month's offer list."**, followed by one line:
- `low_risk`: *Scored low risk (band {d} of 10). Subscribers in bands 8–10 cancelled about {min}–{max}% of the time, so they weren't offered the discount.* (rates from `band_rates.csv`)
- `earlier_snapshot_only`: *No November 1 score. This subscriber only appears in the {date} snapshot, and that renewal has already passed.*
- A correctly formatted ID between SUB-100001 and SUB-300000 that isn't in the extract: *We have no data for this subscriber: this extract only covers SUB-100001 to SUB-105000, so they weren't scored. This isn't a judgment that they're low risk.*
- A correctly formatted ID outside SUB-100001 to SUB-300000: *This ID is outside the Premium base (SUB-100001 to SUB-300000). Check the number.*

No score or reasons are shown for anyone not on the list. Input is trimmed and changed to upper case before checking. If it doesn't match `^SUB-\d{6}$`, show the hint *"Enter an ID like SUB-123456."*, not a result. The app must never show a Python error or a blank page.

## 4. The rest of the page
- **Search box** by subscriber ID, plus **look up by rank**: a number input from 1 to 873. Entering a rank above 873 shows *"The list ends at rank 873 (SUB-…). This month's list has 873 subscribers, not 5,000. See the list total."*
- **Browse table:** all 873 rows in risk_rank order, highest risk first. Show the ten fields, with each reason's plain-English text and variant. Filters for `plan_type` (Individual, Duo, Family, Student) and `country` (US, UK, Germany, Brazil, Sweden) keep risk_rank order and show "n of 873".
- **List total**, worked out from the file: **"873 subscribers × $18.00 = $15,714.00 discount spend · HALF_PRICE_3M"**, followed by: *"The budget allows 5,000 offers ($90,000), but only 1,248 subscribers have a November 1 score in this extract, and 873 of them (risk deciles 1–7) made the list. The smaller list is waiting on Daniel Okafor's approval."*
- Load the data with `st.cache_data`. No network calls.

## 5. Tests — `tests/test_dashboard.py`
Use `streamlit.testing.v1.AppTest` to run Hannah's nine review lookups and check exactly what appears:
1. rank 1 → SUB-103545, score `0.6548`, all ten fields
2. rank 5,000 → the "list ends at rank 873" message, and rank 873 → SUB-103660
3. SUB-104372 → not on the list, earlier-snapshot line (September 1)
4. SUB-187215 → not on the list, no-data line
5. one more base ID not in the extract (for example SUB-250000), plus a badly formatted ID → hint, and an out-of-base ID → check-the-number line
6–7. each plan and country filter keeps risk_rank order and shows only that group
8. browse is in risk_rank order with 873 rows
9. the total reads 873 × $18.00 = $15,714.00, HALF_PRICE_3M

Also check: no raw feature name appears where a plain-English reason should be, `cancellation_survey_reason` appears nowhere, a low-risk ID shows its band line, and no exception is raised. Keep `tests/test_offer_list.py` passing.

## Hand back for review
1. `dashboard/app.py`, `dashboard/build_dashboard_data.py`, `dashboard/data/*`, `reason_messages.csv`, `message_variants.csv`, and a `requirements.txt` update (streamlit)
2. pytest output for both test files
3. **A screenshot of one lookup** (rank 1, SUB-103545) from the running app, saved as `reports/dashboard_lookup_SUB-103545.png`
4. `DASHBOARD_NOTE.md`: how to run it, what was checked (the nine lookups with results), how many listed reasons are marked "lowers risk", and the known gaps (873 not 5,000; the extract only covers SUB-100001 to SUB-105000; the scores run about 2× too high)
5. One commit, with a message that quotes this prompt's first line. Push it, then give me the commit link.
