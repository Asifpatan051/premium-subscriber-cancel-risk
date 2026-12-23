"""Offer list dashboard for Lifecycle Marketing (December 2026, HALF_PRICE_3M).

Run from the repo root:   streamlit run dashboard/app.py
Everything is read from files in this repo; no network calls. The wording lives in dashboard/wording.py.
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wording import FIELDS, ID_RE, Wording, load_data  # noqa: E402


@st.cache_data
def cached():
    return load_data()


W = Wording(*cached())
offer, N = W.offer, W.n


def show_on_list(row):
    with st.container(border=True):
        st.markdown(f"### {row.subscriber_id} · On this month's offer list")
        st.markdown(f"**Risk rank {row.risk_rank} of {N} · Cancel risk score {row.cancel_risk_score}**")
        st.caption(f"Subscribers anywhere on this list (risk bands 1–7) cancelled about {W.on_lo}–{W.on_hi}% of the "
                   "time, with no reliable difference between bands. Use the score to rank, not as a chance of "
                   "cancelling.")
        st.markdown("**Why they may leave**")
        for k in (1, 2, 3):
            plain, variant, copy, val, raises = W.reason_parts(row, k)
            st.markdown(f"{k}. **{plain}** · {val}")
            if raises:
                st.markdown(f"&nbsp;&nbsp;&nbsp;&nbsp;→ **{variant}**: {copy}")
            else:
                st.markdown("&nbsp;&nbsp;&nbsp;&nbsp;↓ lowers this subscriber's risk: don't lead with this")
        st.markdown(f"**Lead with:** {W.lead_with(row)}")
        st.markdown(f"Plan **{row.plan_type}** · Country **{row.country}** · Offer **{row.offer_code}** · "
                    f"Discount **${row.discount_spend_usd}**")
        with st.expander("All ten offer list fields, as in offer_list.csv"):
            st.dataframe(pd.DataFrame({"field": FIELDS, "value": [row[f] for f in FIELDS]}),
                         hide_index=True, width="stretch")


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
            st.markdown(W.not_on_list_line(sid))


def show_rank(rank):
    if rank > N:
        st.info(f"The list ends at rank {N} ({offer.iloc[-1].subscriber_id}). This month's list has {N} subscribers, "
                "not 5,000. See the list total.")
    else:
        show_on_list(offer.iloc[rank - 1])


# ---------------------------------------------------------------- page
st.set_page_config(page_title="Offer list dashboard · December 2026", layout="wide")
st.title("Offer list dashboard · December 2026")
st.markdown(f"**{N:,} subscribers × ${float(offer.discount_spend_usd.iloc[0]):.2f} = ${W.spend:,.2f} discount spend · "
            f"{offer.offer_code.iloc[0]}**")
st.caption("The budget allows 5,000 offers ($90,000), but only 1,248 subscribers have a November 1 score in this "
           f"extract, and {N} of them (risk deciles 1–7) made the list. The smaller list is waiting on Daniel "
           "Okafor's approval.")

g = W.guide_numbers()
with st.expander("How to use this list: which reasons to trust", expanded=True):
    st.markdown(
        f"""
- **Trust the listening reasons.** The model really only separates **lapsed listeners from active ones**.
  "Hasn't listened for a while" is reason 1 for **{g['r1_lapsed']} of {N}** subscribers, and
  **{g['n_raise_listening']} of the {g['n_raise']}** reasons that raise risk are listening or activity reasons
  (RE-ENGAGE). People on this list cancelled about **{W.on_lo}–{W.on_hi}%** of the time. The active listeners left
  off it cancelled about **{W.low_lo}–{W.low_hi}%**.
- **Treat everyone on the list as one group.** Rank order inside the list isn't a priority order: band 1 didn't
  cancel more often than band 7. Use rank to break ties, not to decide who matters more.
- **Use the other reasons for tone, not targeting.** Price, plan, country, payment method, tenure, skips,
  playlists, devices and support contacts only move scores a little. They can shape a supporting line, but don't
  build a separate campaign segment on them.
- **Skip reasons marked ↓.** {g['n_lowers']} of the {g['n_reasons']} listed reasons *lower* that subscriber's risk,
  for example "Skipping a lot of tracks" for someone who barely skips. "Lead with" already skips them, which is why
  **{g['lead_reengage']} of {N}** subscribers lead with RE-ENGAGE.
- **"No listening recorded" means missing data, not a drop** ({g['blanks']} reasons). Don't send "your listening
  dropped" copy to those subscribers.
- **The score ranks, it isn't a chance.** Scores run about twice too high. Use the band cancel rates above for how
  likely cancelling really is.
"""
    )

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
view = W.filter(plan, country)
table = W.browse_table(view)
st.markdown(f"Showing **{len(table)} of {N}** subscribers, in risk_rank order (highest risk first).")
st.download_button(
    f"Download these {len(table)} rows (CSV)",
    data=W.export_frame(view).to_csv(index=False).encode("utf-8"),
    file_name=W.export_name(plan, country), mime="text/csv", key="download",
    disabled=len(table) == 0,
    help="The ten offer list fields plus plain-English reasons, values, variants and lead message, for copy "
         "planning. This isn't the campaign tool import file. Use offer_list.csv for that.",
)
st.dataframe(table, hide_index=True, width="stretch", height=420)
