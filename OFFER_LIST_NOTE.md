# Offer list: December 2026 cycle (HALF_PRICE_3M)

**List:** `offer_list.csv`, **873 subscribers** (November 1 risk deciles 1–7) × $18.00 = **$15,714.00**.
**For Daniel Okafor:** the import spec expects 5,000 rows and $90,000.00. This extract has only 1,248 subscribers with a 2026-11-01 score, and the spec doesn't allow padding or using older snapshots. So the list needs **approval for a 873-row / $15,714.00 load** before it can be imported. Otherwise it fails reject rules 5 and 9.

## Spec check
`tests/test_offer_list.py` checks every field rule and all nine file-level rules: **17 passed, 2 xfailed**. The 2 xfails are the spec's 5,000-row count and 90,000.00 total, kept visible until approval. Full output is in `reports/offer_list_pytest.txt`. No leaked columns: `cancellation_survey_reason` isn't used anywhere.

## Cancellers caught compared with random (November outcomes, measured after the scores were fixed)
Random baseline = list size × cancellers ÷ 1,248. For this list, 873 × 260 ÷ 1,248 = 181.9. The random range comes from 10,000 random 873-subscriber lists (seed 42).

| | On list | Random baseline (95% range) | Lift | Share caught (random 70%) | p-value |
|---|---|---|---|---|---|
| **Voluntary cancellers (main)** | **223 of 233** | 163.0 (151–175) | **1.37×** | 95.7% | < 0.0001 |
| All cancellers | 249 of 260 | 181.9 (169–195) | 1.37× | 95.8% | < 0.0001 |
| Unknown (no survey reason) | 26 of 27 | 18.9 (14–23) | 1.38× | 96.3% | 0.0008 |

- **Offers to people who stayed:** 624 of 873, which is $11,232 (71% of the spend).
- **Cost per canceller caught:** $63.11 for the list, against $86.40 for random. For voluntary cancellers: $70.47 against $96.41.

### Gain table
| Top | Offers | Voluntary caught (random) | Lift | All caught (random) | Lift |
|---|---|---|---|---|---|
| 10% | 124 | 30 (23.2) | 1.30× | 32 (25.8) | 1.24× |
| 20% | 249 | 65 (46.5) | 1.40× | 72 (51.9) | 1.39× |
| 30% | 374 | 95 (69.8) | 1.36× | 106 (77.9) | 1.36× |
| 50% | 624 | 160 (116.5) | 1.37× | 178 (130.0) | 1.37× |
| **70% (this list)** | **873** | **223 (163.0)** | **1.37×** | **249 (181.9)** | **1.37×** |
| 100% | 1,248 | 233 (233.0) | 1.00× | 260 (260.0) | 1.00× |

The lift is about the same at every size. The gain comes from **leaving out the safe deciles 8–10** (11 of 260 cancellers among 375 subscribers), not from the order of the people on the list. Chart: `reports/offer_list_gain.png`.

## Reasons
SHAP drivers were converted to the spec's 19 allowed names, giving each row 3 different reasons. 442 driver slots with no allowed equivalent (`days_to_renewal`, the listening trend ratios, `activity_inconsistent` and the `_missing` flags) were skipped, moving down to the next driver.
- `reason_1` is `days_since_last_listen` for 830 of 873 rows, `payment_method` for 28 and `listening_minutes_30d` for 15.
- The most common `reason_2` is `active_days_30d` (465). The most common `reason_3` are `listening_minutes_30d` (318) and `active_days_30d` (284).

## Caveats
- **The model failed our stage 2 bar** (MODEL_RESULTS.md). Ranks *inside* this list aren't meaningful, because deciles 1–7 cancel at a similar rate. Treat it as one eligible group, not a priority order.
- **Predicted chances run about 2× too high.** Use `cancel_risk_score` for ranking only, not as a probability.
- **The cut-off was set from September–October scores the model didn't train on** (deciles 8–10 at about 3%). I had already seen the same pattern in November during stage 2, so November isn't a fully independent check of where the cut falls.
- **Catching a canceller isn't the same as saving one.** Whether $18 pays back depends on the save rate. On this list it needs save rate × value of keeping a subscriber ≥ about $70.
- **Recommendation:** randomly hold back 10–20% of the eligible group with no offer as a control, so the campaign measures the real save rate.
- **The 27 unknown cancellers** may include payment-failure lapses. The extract can't tell. We've asked billing for a "renewal payment failed" field.
