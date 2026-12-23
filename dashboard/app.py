"""Offer list dashboard for Lifecycle Marketing (December 2026, HALF_PRICE_3M).

Run from the repo root:   streamlit run dashboard/app.py
Everything is read from files in this repo; no network calls. offer_list.csv is read as text so every
value, including the 4-decimal cancel_risk_score, is shown exactly as the campaign tool will load it.
"""
import re
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
BASE_MIN, BASE_MAX = 100001, 300000          # Premium base, per the import spec
EXTRACT_MIN, EXTRACT_MAX = 100001, 105000    # what our extract covers
ID_RE = re.compile(r"^SUB-\d{6}$")
FIELDS = ["subscriber_id", "risk_rank", "cancel_risk_score", "reason_1", "reason_2", "reason_3",
          "plan_type", "country", "offer_code", "discount_spend_usd"]


# ---------------------------------------------------------------- data
@st.cache_data
def load():
    offer = pd.read_csv(ROOT / "offer_list.csv", dtype=str, keep_default_na=False)
    reasons = pd.read_csv(ROOT / "reason_messages.csv", dtype=str).set_index("reason_label")
    variants = pd.read_csv(ROOT / "message_variants.csv", dtype=str).set_index("message_variant")
    lookup = pd.read_csv(ROOT / "dashboard/data/lookup.csv", dtype=str, keep_default_na=False)
    bands = pd.read_csv(ROOT / "dashboard/data/band_rates.csv")
    assert list(offer.columns) == FIELDS
    offer = offer.merge(lookup[lookup.status == "on_list"].drop(columns=["status", "risk_decile", "snapshot_date"]),
                        on="subscriber_id", how="left", validate="1:1")
    offer["rank_int"] = offer.risk_rank.astype(int)
    offer = offer.sort_values("rank_int").reset_index(drop=True)
    return offer, reasons, variants, lookup.set_index("subscriber_id"), bands


offer, REASONS, VARIANTS, LOOKUP, BANDS = load()
N = len(offer)
pct = lambda x: int(x * 100 + 0.5)
ON_LO, ON_HI = pct(BANDS[BANDS.risk_decile <= 7].cancel_rate.min()), pct(BANDS[BANDS.risk_decile <= 7].cancel_rate.max())
LOW_LO, LOW_HI = pct(BANDS[BANDS.risk_decile >= 8].cancel_rate.min()), pct(BANDS[BANDS.risk_decile >= 8].cancel_rate.max())
SPEND = sum(float(x) for x in offer.discount_spend_usd)


# ---------------------------------------------------------------- wording
def num(v):
    f = float(v)
    return str(int(f)) if f.is_integer() else f"{f:,.1f}"


def plural(v, one, many):
    return f"{num(v)} {one if float(v) == 1 else many}"


PAY = {"paypal": "PayPal", "apple_pay": "Apple Pay", "credit_card": "Credit card",
       "debit_card": "Debit card", "google_pay": "Google Pay"}
VALUE = {
    "days_since_last_listen": lambda v: plural(v, "day", "days") + " since last listen",
    "listening_minutes_30d": lambda v: plural(v, "minute", "minutes") + " in the last 30 days",
    "listening_minutes_31_60d": lambda v: plural(v, "minute", "minutes") + " 31–60 days ago",
    "listening_minutes_61_90d": lambda v: plural(v, "minute", "minutes") + " 61–90 days ago",
    "sessions_30d": lambda v: plural(v, "session", "sessions") + " in the last 30 days",
    "active_days_30d": lambda v: plural(v, "active day", "active days") + " in the last 30",
    "offline_downloads_30d": lambda v: plural(v, "offline download", "offline downloads") + " in the last 30 days",
    "skip_rate_30d": lambda v: f"{float(v) * 100:.0f}% of tracks skipped in the last 30 days",
    "playlists_created_90d": lambda v: plural(v, "playlist", "playlists") + " created in the last 90 days",
    "tenure_months": lambda v: plural(v, "month", "months") + " as a subscriber",
    "monthly_price": lambda v: f"${float(v):.2f} a month now",
    "price_before_rise": lambda v: f"${float(v):.2f} a month before the rise",
    "price_rise_email_opened": lambda v: "Opened" if float(v) == 1 else "Not opened",
    "plan_type": lambda v: f"{v} plan",
    "payment_failures_90d": lambda v: plural(v, "failed payment", "failed payments") + " in the last 90 days",
    "payment_method": lambda v: PAY.get(v, v),
    "support_contacts_90d": lambda v: plural(v, "support contact", "support contacts") + " in the last 90 days",
    "devices_used_30d": lambda v: plural(v, "device", "devices") + " in the last 30 days",
    "country": lambda v: v,
}


def value_text(label, v):
    if v == "":
        return "no listening recorded for this period" if label.startswith("listening_minutes") else "no data recorded"
    return VALUE[label](v)


def reason_parts(row, k):
    label = row[f"reason_{k}"]
    if label not in REASONS.index:
        raise KeyError(f"Reason label '{label}' has no row in reason_messages.csv")
    plain, variant = REASONS.at[label, "plain_english_reason"], REASONS.at[label, "message_variant"]
    raises = row[f"reason_{k}_raises_risk"] == "True"
    return plain, variant, VARIANTS.at[variant, "copy_leads_with"], value_text(label, row[f"reason_{k}_value"]), raises


def lead_with(row):
    for k in (1, 2, 3):
        plain, variant, copy, _, raises = reason_parts(row, k)
        if raises:
            return f"{variant} (from reason {k})"
    return "GENERAL: Standard half-price offer copy"


def show_on_list(row):
    with st.container(border=True):
        st.markdown(f"### {row.subscriber_id} · On this month's offer list")
        st.markdown(f"**Risk rank {row.risk_rank} of {N} · Cancel risk score {row.cancel_risk_score}**")
        st.caption(f"Subscribers anywhere on this list (risk bands 1–7) cancelled about {ON_LO}–{ON_HI}% of the time, "
                   "with no reliable difference between bands. Use the score to rank, not as a chance of cancelling.")
        st.markdown("**Why they may leave**")
        for k in (1, 2, 3):
            plain, variant, copy, val, raises = reason_parts(row, k)
            st.markdown(f"{k}. **{plain}** · {val}")
            if raises:
                st.markdown(f"&nbsp;&nbsp;&nbsp;&nbsp;→ **{variant}**: {copy}")
            else:
                st.markdown("&nbsp;&nbsp;&nbsp;&nbsp;↓ lowers this subscriber's risk: don't lead with this")
        st.markdown(f"**Lead with:** {lead_with(row)}")
        st.markdown(f"Plan **{row.plan_type}** · Country **{row.country}** · Offer **{row.offer_code}** · "
                    f"Discount **${row.discount_spend_usd}**")
        with st.expander("All ten offer list fields, as in offer_list.csv"):
            st.dataframe(pd.DataFrame({"field": FIELDS, "value": [row[f] for f in FIELDS]}),
                         hide_index=True, width="stretch")


def not_on_list_line(sid):
    n = int(sid[4:])
    if not BASE_MIN <= n <= BASE_MAX:
        return f"This ID is outside the Premium base (SUB-{BASE_MIN} to SUB-{BASE_MAX}). Check the number."
    if sid in LOOKUP.index:
        r = LOOKUP.loc[sid]
        if r.status == "low_risk":
            return (f"Scored low risk (band {r.risk_decile} of 10). Subscribers in bands 8–10 cancelled about "
                    f"{LOW_LO}–{LOW_HI}% of the time, so they weren't offered the discount.")
        if r.status == "earlier_snapshot_only":
            d = pd.Timestamp(r.snapshot_date)
            return (f"No November 1 score. This subscriber only appears in the {d:%B} {d.day} snapshot, "
                    "and that renewal has already passed.")
    return (f"We have no data for this subscriber: this extract only covers SUB-{EXTRACT_MIN} to SUB-{EXTRACT_MAX}, "
            "so they weren't scored. This isn't a judgment that they're low risk.")


def show_id(raw):
    sid = raw.strip().upper()
    if not ID_RE.fullmatch(sid):
        st.warning("Enter an ID like SUB-123456.")
        return
    hit = offer[offer.subscriber_id == sid]
    if len(hit):
        show_on_list(hit.iloc[0])
    else:
        with st.container(border=True):
            st.markdown(f"### {sid} is not on this month's offer list.")
            st.markdown(not_on_list_line(sid))


def show_rank(rank):
    if rank > N:
        last = offer.iloc[-1]
        st.info(f"The list ends at rank {N} ({last.subscriber_id}). This month's list has {N} subscribers, "
                "not 5,000. See the list total.")
    else:
        show_on_list(offer.iloc[rank - 1])


# ---------------------------------------------------------------- page
st.set_page_config(page_title="Offer list dashboard · December 2026", layout="wide")
st.title("Offer list dashboard · December 2026")
st.markdown(f"**{N:,} subscribers × ${float(offer.discount_spend_usd.iloc[0]):.2f} = ${SPEND:,.2f} discount spend · "
            f"{offer.offer_code.iloc[0]}**")
st.caption("The budget allows 5,000 offers ($90,000), but only 1,248 subscribers have a November 1 score in this "
           f"extract, and {N} of them (risk deciles 1–7) made the list. The smaller list is waiting on Daniel "
           "Okafor's approval.")

st.header("Look up a subscriber")
c1, c2 = st.columns(2)
sid_in = c1.text_input("Subscriber ID", placeholder="SUB-123456", key="sid")
rank_in = c2.number_input("Or risk rank (1 = highest risk)", min_value=1, step=1, value=None, key="rank")
if sid_in:
    show_id(sid_in)
if rank_in is not None:
    show_rank(int(rank_in))

st.header("Browse the list")
f1, f2 = st.columns(2)
plan = f1.selectbox("Plan", ["All", "Individual", "Duo", "Family", "Student"], key="plan")
country = f2.selectbox("Country", ["All", "US", "UK", "Germany", "Brazil", "Sweden"], key="country")
view = offer
if plan != "All":
    view = view[view.plan_type == plan]
if country != "All":
    view = view[view.country == country]


def reason_cell(row, k):
    plain, variant, _, _, raises = reason_parts(row, k)
    return f"{plain} — {variant}" if raises else f"{plain} (↓ lowers risk)"


table = pd.DataFrame({
    "risk_rank": view.rank_int, "subscriber_id": view.subscriber_id, "cancel_risk_score": view.cancel_risk_score,
    **{f"reason_{k}": [reason_cell(r, k) for _, r in view.iterrows()] for k in (1, 2, 3)},
    "plan_type": view.plan_type, "country": view.country, "offer_code": view.offer_code,
    "discount_spend_usd": view.discount_spend_usd,
})
st.markdown(f"Showing **{len(table)} of {N}** subscribers, in risk_rank order (highest risk first).")
st.dataframe(table, hide_index=True, width="stretch", height=420)
