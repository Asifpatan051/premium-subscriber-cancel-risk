"""Hannah's nine review lookups (Offer_List_Dashboard_Request.md), run against dashboard/app.py with AppTest."""
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "dashboard" / "app.py")
OFFER = pd.read_csv(ROOT / "offer_list.csv", dtype=str)
RAW_FEATURES = set(pd.read_csv(ROOT / "reason_messages.csv").reason_label)


def run(**inputs):
    at = AppTest.from_file(APP, default_timeout=60).run()
    for key, val in inputs.items():
        if key in ("sid",):
            at.text_input(key=key).input(val)
        elif key == "rank":
            at.number_input(key=key).set_value(val)
        else:
            at.selectbox(key=key).select(val)
    at.run()
    assert not at.exception, at.exception
    return at


def text(at):
    return "\n".join([m.value for m in at.markdown] + [c.value for c in at.caption]
                     + [w.value for w in at.warning] + [i.value for i in at.info])


def browse(at):
    return at.dataframe[-1].value


def assert_full_row(t, row):
    assert f"### {row.subscriber_id} · On this month's offer list" in t
    assert f"Risk rank {row.risk_rank} of 873 · Cancel risk score {row.cancel_risk_score}" in t
    assert f"Plan **{row.plan_type}** · Country **{row.country}** · Offer **{row.offer_code}** · Discount **${row.discount_spend_usd}**" in t
    assert t.count("→ **") + t.count("↓ lowers this subscriber's risk") == 3


# 1
def test_1_rank_1():
    at = run(rank=1); t = text(at)
    assert_full_row(t, OFFER.iloc[0])
    assert "SUB-103545" in t and "0.6548" in t
    assert "Hasn't listened for a while** · 40 days since last listen" in t
    assert "Listening changed one to two months ago** · no listening recorded for this period" in t
    fields = at.dataframe[0].value
    assert list(fields.field) == list(OFFER.columns) and list(fields.value) == list(OFFER.iloc[0])


# 2
def test_2_rank_5000_and_last_offer():
    t = text(run(rank=5000))
    assert "The list ends at rank 873 (SUB-103660)" in t and "not 5,000" in t
    t = text(run(rank=873))
    assert_full_row(t, OFFER.iloc[-1]); assert "SUB-103660" in t and "0.3956" in t


# 3
def test_3_sub_104372_earlier_snapshot():
    t = text(run(sid="SUB-104372"))
    assert "### SUB-104372 is not on this month's offer list." in t
    assert "only appears in the September 1 snapshot" in t
    assert "Cancel risk score" not in t


# 4
def test_4_sub_187215_no_data():
    t = text(run(sid="SUB-187215"))
    assert "### SUB-187215 is not on this month's offer list." in t
    assert "We have no data for this subscriber" in t and "isn't a judgment that they're low risk" in t


# 5
@pytest.mark.parametrize("sid", ["SUB-250000", "SUB-300000", "SUB-105001"])
def test_5_base_id_not_on_list(sid):
    t = text(run(sid=sid))
    assert f"### {sid} is not on this month's offer list." in t and "We have no data" in t


def test_5_low_risk_id_shows_band():
    low = pd.read_csv(ROOT / "dashboard/data/lookup.csv", dtype=str).query("status == 'low_risk'").iloc[0]
    t = text(run(sid=low.subscriber_id))
    assert "is not on this month's offer list." in t
    assert f"Scored low risk (band {low.risk_decile} of 10)" in t and "cancelled about 2–8%" in t


@pytest.mark.parametrize("raw", ["104372", "SUB-10437", "SUB-1043720", "hello"])
def test_5_bad_format_hint(raw):
    t = text(run(sid=raw)); assert "Enter an ID like SUB-123456." in t
    assert "is not on this month's offer list" not in t and "· On this month's offer list" not in t


def test_5_out_of_base_and_cleanup():
    assert "outside the Premium base" in text(run(sid="SUB-000123"))
    assert "### SUB-103545 · On this month's offer list" in text(run(sid="  sub-103545 "))


# 6 / 7
@pytest.mark.parametrize("key,val", [("plan", p) for p in ("Individual", "Duo", "Family", "Student")]
                         + [("country", c) for c in ("US", "UK", "Germany", "Brazil", "Sweden")])
def test_6_7_filters_keep_rank_order(key, val):
    at = run(**{key: val}); df = browse(at); col = "plan_type" if key == "plan" else "country"
    expected = OFFER[OFFER[col] == val]
    assert set(df[col]) == {val} and len(df) == len(expected)
    assert list(df.risk_rank) == sorted(df.risk_rank) == list(expected.risk_rank.astype(int))
    assert f"Showing **{len(df)} of 873**" in text(at)


# 8
def test_8_browse_whole_list():
    df = browse(run())
    assert len(df) == 873 and list(df.risk_rank) == list(range(1, 874))
    assert list(df.subscriber_id) == list(OFFER.subscriber_id)
    assert list(df.cancel_risk_score) == list(OFFER.cancel_risk_score)


# 9
def test_9_list_total():
    t = text(run())
    assert "873 subscribers × $18.00 = $15,714.00 discount spend · HALF_PRICE_3M" in t
    assert "The budget allows 5,000 offers ($90,000)" in t and "Daniel Okafor" in t


# plain English only, no leaked column, every list subscriber renders
def test_no_raw_feature_names_in_reasons():
    df = browse(run())
    for k in (1, 2, 3):
        assert not set(df[f"reason_{k}"]) & RAW_FEATURES
    assert "cancellation_survey_reason" not in (ROOT / "dashboard/app.py").read_text()


@pytest.mark.parametrize("rank", [1, 2, 100, 437, 600, 873])
def test_lookups_render_without_error(rank):
    t = text(run(rank=rank)); assert_full_row(t, OFFER.iloc[rank - 1])


def test_every_listed_reason_has_a_message_and_flag():
    lookup = pd.read_csv(ROOT / "dashboard/data/lookup.csv", dtype=str).query("status == 'on_list'")
    m = OFFER.merge(lookup, on="subscriber_id", validate="1:1")
    assert len(m) == 873
    for k in (1, 2, 3):
        assert set(m[f"reason_{k}"]) <= RAW_FEATURES
        assert set(m[f"reason_{k}_raises_risk"]) <= {"True", "False"}


# ---------------- improvements: guide panel and download of the filtered table
import sys  # noqa: E402
sys.path.insert(0, str(ROOT / "dashboard"))
from wording import FIELDS, Wording, load_data  # noqa: E402

W = Wording(*load_data())


def test_guide_panel_shows_with_live_numbers():
    at = run(); g = W.guide_numbers()
    assert at.expander[0].label == "How to use this list: which reasons to trust"
    t = text(at)
    assert "Trust the listening reasons." in t and "lapsed listeners from active ones" in t
    assert f"{g['r1_lapsed']} of 873" in t and f"{g['n_lowers']} of the 2619" in t
    assert "Treat everyone on the list as one group." in t and "Skip reasons marked ↓." in t
    assert g["r1_lapsed"] == 830 and g["n_lowers"] == 485 and g["lead_reengage"] == 873


@pytest.mark.parametrize("plan,country", [("All", "All"), ("Duo", "All"), ("All", "Brazil"), ("Family", "UK")])
def test_download_matches_filtered_table(plan, country):
    at = run(plan=plan, country=country)
    btn = at.get("download_button")
    shown = browse(at)
    assert len(btn) == 1 and btn[0].proto.label == f"Download these {len(shown)} rows (CSV)"
    exp = W.export_frame(W.filter(plan, country))
    assert list(exp.columns[:10]) == FIELDS
    assert list(exp.subscriber_id) == list(shown.subscriber_id)                  # same rows, same rank order
    src = OFFER.set_index("subscriber_id").loc[exp.subscriber_id].reset_index()
    assert exp[FIELDS].equals(src[FIELDS])                                         # ten fields exactly as the file
    assert not set(exp.filter(like="plain_english").stack()) & RAW_FEATURES        # plain English only
    assert W.export_name(plan, country) == f"offer_list_dec2026_plan-{plan.lower()}_country-{country.lower()}.csv"


def test_download_flags_reasons_that_lower_risk():
    exp = W.export_frame(W.offer)
    n_low = sum((exp[f"reason_{k}_message_variant"] == "lowers risk - don't lead with this").sum() for k in (1, 2, 3))
    assert n_low == 485 and set(exp.lead_with.str.split().str[0]) == {"RE-ENGAGE"}
