# Offer list dashboard: note for Hannah Brooks

**Run it on your laptop** from the repo root. It needs no hosted service and makes no network calls:
```
pip install -r requirements.txt
streamlit run dashboard/app.py
```
Search by subscriber ID (`SUB-123456`; lowercase and extra spaces are fine) or by risk rank. You can browse the whole list and filter it by plan or country.

**New in this version:**
- **"How to use this list" panel** at the top, open by default. It says which reasons to trust: the model mainly separates lapsed listeners from active ones, so lead with the listening reasons, treat everyone on the list as one group, use the other reasons for tone only, skip ↓ reasons, and read "no listening recorded" as missing data. Its numbers are worked out live from the list.
- **Download button** under the browse table. It saves exactly the filtered rows, in risk_rank order, as a CSV (for example `offer_list_dec2026_plan-duo_country-all.csv`). The CSV has the ten offer list fields as in the file, plus each reason's plain English, actual value, message variant (or "lowers risk - don't lead with this") and the lead message. It's for copy planning only, not the campaign tool import.

Screenshots: `reports/dashboard_guide_panel.png`, `reports/dashboard_lookup_SUB-103545.png`, `reports/dashboard_browse_download.png`.

## What each lookup shows
- **All ten `offer_list.csv` fields**, read as text, so the score shows exactly as the campaign tool loads it (4 decimals).
- **Each reason in plain English** with its message variant, matched exactly to your reason-to-message table (`reason_messages.csv`, `message_variants.csv`), plus the subscriber's actual value (for example "40 days since last listen").
- **A line on how likely cancelling really is:** subscribers anywhere on the list (risk bands 1–7) cancelled at about 21–31%. These rates come from September–October scores the model didn't train on.
- **Anyone not on the list** gets "SUB-… is not on this month's offer list." with a line saying why: low risk (band 8–10, about 2–8% cancel), an earlier snapshot only, no data in this extract, outside the base, or a badly formatted ID.


## What I checked (`tests/test_dashboard.py`, run with Streamlit's AppTest; output in `reports/dashboard_pytest.txt`)
**55 passed, 2 xfailed.** The 2 xfails are the import spec's 5,000 rows and 90,000.00 total, kept visible until Daniel approves.

| # | Your review lookup | Result |
|---|---|---|
| 1 | risk_rank 1 | ✅ SUB-103545, score 0.6548, all ten fields. Reasons: hasn't listened for a while (40 days), listening 31–60 days ago (no listening recorded), fewer days listening (0 active days). All three are RE-ENGAGE. |
| 2 | risk_rank 5,000 | ⚠️ "The list ends at rank 873 (SUB-103660)…". Rank 873 shows SUB-103660, score 0.3956, in full. |
| 3 | SUB-104372 | ✅ Not on the list: only in the September 1 snapshot, renewal already passed |
| 4 | SUB-187215 | ✅ Not on the list: no data, because the extract covers SUB-100001 to SUB-105000. Marked as *not* a low-risk judgment. |
| 5 | Other base IDs | ✅ SUB-250000, SUB-300000 and SUB-105001 → not on the list. Low-risk IDs show their band. Bad formats → "Enter an ID like SUB-123456." Out-of-base IDs → check the number. |
| 6 | Filter by plan (all 4) | ✅ Only that plan, still in risk_rank order, "n of 873" |
| 7 | Filter by country (all 5) | ✅ Only that market, still in risk_rank order |
| 8 | Browse | ✅ 873 rows, ranks 1–873, scores exactly as in the file |
| 9 | List total | ⚠️ **873 × $18.00 = $15,714.00 · HALF_PRICE_3M**, with the reason it isn't 5,000 × $18 = $90,000 |

Also checked: the guide panel shows the live numbers (830 of 873 lead reasons are "hasn't listened for a while", 485 reasons that lower risk). The download matches the filtered table row for row (all subscribers, Duo, Brazil, and Family × UK), keeps the ten fields exactly as in the file, and uses plain English only. No raw feature names appear where a plain-English reason should be. `cancellation_survey_reason` appears nowhere. Every listed reason has a message row and a risk-direction flag. The offer list spec tests still pass.

## Things to know before you write copy
- **485 of the 2,619 listed reasons lower that subscriber's risk** (43 in reason 1, 247 in reason 2, 195 in reason 3). These show "↓ lowers this subscriber's risk: don't lead with this" in place of the variant, and "Lead with" skips them. `offer_list.csv` itself is unchanged.
- **Every one of the 873 subscribers ends up leading with RE-ENGAGE.** For 830 it's reason 1 (hasn't listened for a while). For the other 43, reason 1 lowers risk, and reason 2 is a listening reason. In practice the model gives one story, lapsed listening, so other variants only show up as supporting reasons.
- **Listening blanks** (18 listed reasons) read "no listening recorded for this period". The clean table had filled them with a median, which would have looked like real listening.

## Known gaps
- The list is 873 subscribers, not 5,000. The $15,714 budget needs Daniel Okafor's approval.
- The extract only covers SUB-100001 to SUB-105000, so most IDs in the 200,000 base will show "no data".
- The scores run about 2× too high, and ranks inside the list aren't a priority order (MODEL_RESULTS.md, OFFER_LIST_NOTE.md).
- The 17 December review date in the request has already passed.
