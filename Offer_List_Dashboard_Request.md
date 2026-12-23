# Offer List Dashboard Request from Lifecycle Marketing

This is Retention Marketing's request for the offer list dashboard. It covers the lookups I will run at the 17 December review and the message variant we send for each reason.

## What I will try in the 17 December review

I will run these live against the scored offer list (offer_list.csv), on the full 5,000 rows:

| # | Lookup | What I expect to see |
|---|---|---|
| 1 | The subscriber at risk_rank 1 | Their full row, at the top of the list |
| 2 | The subscriber at risk_rank 5,000 | The last offer on the list, with its full row |
| 3 | SUB-104372 (flagged from a recent support contact) | Their row straight away if they made the 5,000. If not, the "not on this month's offer list" message |
| 4 | SUB-187215 (flagged from a recent support contact) | Same as above |
| 5 | An ID I pick from the 200,000 base (SUB-100001 to SUB-300000) that is not among the 5,000 | A clear "not on this month's offer list" result, not an error or a blank screen |
| 6 | Filter by plan_type: Individual, Duo, Family, Student | Only that plan's subscribers, still in risk_rank order |
| 7 | Filter by country: US, UK, Germany, Brazil, Sweden | Only that market's subscribers, still in risk_rank order |
| 8 | Browse the whole list | risk_rank order, highest risk first |
| 9 | List total | 5,000 subscribers × 18.00 USD = 90,000 USD discount spend, offer_code HALF_PRICE_3M |

A search is by subscriber_id in the form SUB- plus six digits.

## What I need to see for each subscriber

Every lookup must show these offer_list fields:

| Field | Notes |
|---|---|
| subscriber_id | SUB- plus six digits |
| risk_rank | 1 to 5,000 |
| cancel_risk_score | Shown as a number. I need to tell a near-certain canceller from a borderline one |
| reason_1, reason_2, reason_3 | In plain words, with the message variant beside each one |
| plan_type | Individual, Duo, Family or Student |
| country | US, UK, Germany, Brazil or Sweden |
| offer_code | HALF_PRICE_3M |
| discount_spend_usd | 18.00 |

A raw feature name like `skip_rate_30d` does not help me write copy. Please show the plain-English reason and variant from the table below. I will run the dashboard on my laptop from the project repo. It does not need a hosted service.

## Reason-to-message table (Retention Marketing)

There is one row for each reason label the churn model can give. The exit-survey answer has no row because it is not one of the model's reasons.

| Reason Label | Plain-English Reason | Message Variant |
|---|---|---|
| days_since_last_listen | Hasn't listened for a while | RE-ENGAGE |
| listening_minutes_30d | Listening dropped in the last month | RE-ENGAGE |
| listening_minutes_31_60d | Listening changed one to two months ago | RE-ENGAGE |
| listening_minutes_61_90d | Listening changed two to three months ago | RE-ENGAGE |
| sessions_30d | Opening the app less often | RE-ENGAGE |
| active_days_30d | Fewer days listening this month | RE-ENGAGE |
| offline_downloads_30d | Few or no offline downloads lately | RE-ENGAGE |
| skip_rate_30d | Skipping a lot of tracks | DISCOVERY |
| playlists_created_90d | Making few new playlists | DISCOVERY |
| tenure_months | How long they have been a subscriber | LOYALTY |
| monthly_price | What they pay each month now | PRICE-VALUE |
| price_before_rise | What they paid before the price rise | PRICE-VALUE |
| price_rise_email_opened | Read the price rise email | PRICE-VALUE |
| plan_type | Which Premium plan they are on | PRICE-VALUE |
| payment_failures_90d | Recent failed payments | PAYMENT-HELP |
| payment_method | How they pay | PAYMENT-HELP |
| support_contacts_90d | Contacted customer support recently | SUPPORT-FOLLOWUP |
| devices_used_30d | Number of devices they listen on | GENERAL |
| country | Which market they are in | GENERAL |

| Message Variant | What the copy leads with |
|---|---|
| RE-ENGAGE | Come back to your music, with the half-price offer |
| DISCOVERY | New music picked for you, with the half-price offer |
| PRICE-VALUE | What Premium gives you for the price, with the half-price offer |
| LOYALTY | Thank you for staying with us, with the half-price offer |
| PAYMENT-HELP | Help to update your payment details, with the half-price offer |
| SUPPORT-FOLLOWUP | Follow-up on your recent support contact, with the half-price offer |
| GENERAL | Standard half-price offer copy |

Hannah Brooks, Lifecycle Marketing Manager