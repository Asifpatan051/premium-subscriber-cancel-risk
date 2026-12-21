"""Checks offer_list.csv against Retention_Campaign_Tool_Offer_List_Import_Spec.md.

Every field rule and all nine file-level reject rules are tested. The spec's row count (5,000) and
spend total (90,000.00) assume the full Premium base. This repo's extract has 1,248 subscribers with a
2026-11-01 score, so the list is 873 rows (risk deciles 1-7). Those two spec values are kept as
strict xfails until Daniel Okafor approves the smaller budget.
"""
import re
from decimal import Decimal
from pathlib import Path

import pytest

FILE = Path(__file__).resolve().parents[1] / "offer_list.csv"
N_ROWS = 873
SPEND_TOTAL = Decimal("15714.00")
SPEC_ROWS, SPEC_SPEND = 5000, Decimal("90000.00")
HEADER = "subscriber_id,risk_rank,cancel_risk_score,reason_1,reason_2,reason_3,plan_type,country,offer_code,discount_spend_usd"
COLS = HEADER.split(",")
REASONS = {
    "days_since_last_listen", "listening_minutes_30d", "listening_minutes_31_60d", "listening_minutes_61_90d",
    "sessions_30d", "active_days_30d", "skip_rate_30d", "playlists_created_90d", "offline_downloads_30d",
    "devices_used_30d", "tenure_months", "monthly_price", "price_before_rise", "payment_failures_90d",
    "support_contacts_90d", "price_rise_email_opened", "plan_type", "country", "payment_method",
}
BLANKS = {"", "NA", "NAN", "NONE", "NULL"}
APPROVAL = "Awaiting Daniel Okafor approval for a 873-row / 15,714.00 list"


@pytest.fixture(scope="module")
def raw():
    return FILE.read_bytes()


@pytest.fixture(scope="module")
def lines(raw):
    text = raw.decode("utf-8")
    return text[:-1].split("\n") if text.endswith("\n") else text.split("\n")


@pytest.fixture(scope="module")
def rows(lines):
    return [dict(zip(COLS, line.split(","))) for line in lines[1:]]


# ---------- file-level rules ----------
def test_1_utf8_no_bom(raw):
    assert not raw.startswith(b"\xef\xbb\xbf")
    raw.decode("utf-8")


def test_2_comma_delimiter_no_quotes(lines):
    assert all('"' not in line and len(line.split(",")) == 10 for line in lines)


def test_3_consistent_line_endings(raw):
    crlf = raw.count(b"\r\n")
    assert crlf == 0 or crlf == raw.count(b"\n")


def test_4_exact_single_header(lines):
    assert lines[0].rstrip("\r") == HEADER
    assert sum(line.rstrip("\r") == HEADER for line in lines) == 1


def test_5_row_count(rows):
    assert len(rows) == N_ROWS


@pytest.mark.xfail(strict=True, reason=APPROVAL)
def test_5_row_count_spec_5000(rows):
    assert len(rows) == SPEC_ROWS


def test_6_unique_ids(rows):
    ids = [r["subscriber_id"] for r in rows]
    assert len(ids) == len(set(ids))


def test_7_no_blank_cells(rows):
    assert all(v.strip().upper() not in BLANKS for r in rows for v in r.values())


def test_8_rank_order_and_scores_not_rising(rows):
    ranks = [int(r["risk_rank"]) for r in rows]
    scores = [Decimal(r["cancel_risk_score"]) for r in rows]
    assert ranks == list(range(1, len(rows) + 1))
    assert all(b <= a for a, b in zip(scores, scores[1:]))


def test_9_spend_total(rows):
    assert sum(Decimal(r["discount_spend_usd"]) for r in rows) == SPEND_TOTAL


@pytest.mark.xfail(strict=True, reason=APPROVAL)
def test_9_spend_total_spec_90000(rows):
    assert sum(Decimal(r["discount_spend_usd"]) for r in rows) == SPEC_SPEND


# ---------- field table ----------
def test_subscriber_id_format_and_range(rows):
    for r in rows:
        assert re.fullmatch(r"SUB-\d{6}", r["subscriber_id"])
        assert 100001 <= int(r["subscriber_id"][4:]) <= 300000


def test_risk_rank_plain_integers(rows):
    assert all(re.fullmatch(r"[1-9]\d*", r["risk_rank"]) for r in rows)


def test_cancel_risk_score_four_decimals_in_range(rows):
    for r in rows:
        assert re.fullmatch(r"[01]\.\d{4}", r["cancel_risk_score"])
        assert Decimal("0") <= Decimal(r["cancel_risk_score"]) <= Decimal("1")


def test_reasons_allowed_and_distinct(rows):
    for r in rows:
        trio = [r["reason_1"], r["reason_2"], r["reason_3"]]
        assert set(trio) <= REASONS, trio
        assert len(set(trio)) == 3, trio
        assert "cancellation_survey_reason" not in trio


def test_plan_type_allowed(rows):
    assert {r["plan_type"] for r in rows} <= {"Individual", "Duo", "Family", "Student"}


def test_country_allowed(rows):
    assert {r["country"] for r in rows} <= {"US", "UK", "Germany", "Brazil", "Sweden"}


def test_offer_code(rows):
    assert {r["offer_code"] for r in rows} == {"HALF_PRICE_3M"}


def test_discount_spend_fixed(rows):
    assert {r["discount_spend_usd"] for r in rows} == {"18.00"}
