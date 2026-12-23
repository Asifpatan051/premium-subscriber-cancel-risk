"""Data loading and all the wording the offer list dashboard shows. Imported by dashboard/app.py and the tests."""
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BASE_MIN, BASE_MAX = 100001, 300000          # Premium base, per the import spec
EXTRACT_MIN, EXTRACT_MAX = 100001, 105000    # what our extract covers
ID_RE = re.compile(r"^SUB-\d{6}$")
FIELDS = ["subscriber_id", "risk_rank", "cancel_risk_score", "reason_1", "reason_2", "reason_3",
          "plan_type", "country", "offer_code", "discount_spend_usd"]
PAY = {"paypal": "PayPal", "apple_pay": "Apple Pay", "credit_card": "Credit card",
       "debit_card": "Debit card", "google_pay": "Google Pay"}


def load_data(root=ROOT):
    """offer_list.csv is read as text so every value (incl. the 4-decimal score) shows exactly as in the file."""
    root = Path(root)
    offer = pd.read_csv(root / "offer_list.csv", dtype=str, keep_default_na=False)
    reasons = pd.read_csv(root / "reason_messages.csv", dtype=str).set_index("reason_label")
    variants = pd.read_csv(root / "message_variants.csv", dtype=str).set_index("message_variant")
    lookup = pd.read_csv(root / "dashboard/data/lookup.csv", dtype=str, keep_default_na=False)
    bands = pd.read_csv(root / "dashboard/data/band_rates.csv")
    assert list(offer.columns) == FIELDS
    offer = offer.merge(lookup[lookup.status == "on_list"].drop(columns=["status", "risk_decile", "snapshot_date"]),
                        on="subscriber_id", how="left", validate="1:1")
    offer["rank_int"] = offer.risk_rank.astype(int)
    offer = offer.sort_values("rank_int").reset_index(drop=True)
    return offer, reasons, variants, lookup.set_index("subscriber_id"), bands


def num(v):
    f = float(v)
    return str(int(f)) if f.is_integer() else f"{f:,.1f}"


def plural(v, one, many):
    return f"{num(v)} {one if float(v) == 1 else many}"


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


class Wording:
    def __init__(self, offer, reasons, variants, lookup, bands):
        self.offer, self.reasons, self.variants, self.lookup, self.bands = offer, reasons, variants, lookup, bands
        self.n = len(offer)
        pct = lambda x: int(x * 100 + 0.5)
        on, low = bands[bands.risk_decile <= 7].cancel_rate, bands[bands.risk_decile >= 8].cancel_rate
        self.on_lo, self.on_hi, self.low_lo, self.low_hi = pct(on.min()), pct(on.max()), pct(low.min()), pct(low.max())
        self.spend = sum(float(x) for x in offer.discount_spend_usd)

    # ---- one reason on a listed subscriber
    def reason_parts(self, row, k):
        label = row[f"reason_{k}"]
        if label not in self.reasons.index:
            raise KeyError(f"Reason label '{label}' has no row in reason_messages.csv")
        plain, variant = self.reasons.at[label, "plain_english_reason"], self.reasons.at[label, "message_variant"]
        raises = row[f"reason_{k}_raises_risk"] == "True"
        return (plain, variant, self.variants.at[variant, "copy_leads_with"],
                value_text(label, row[f"reason_{k}_value"]), raises)

    def lead_with(self, row):
        for k in (1, 2, 3):
            _, variant, _, _, raises = self.reason_parts(row, k)
            if raises:
                return f"{variant} (from reason {k})"
        return "GENERAL: Standard half-price offer copy"

    def reason_cell(self, row, k):
        plain, variant, _, _, raises = self.reason_parts(row, k)
        return f"{plain} — {variant}" if raises else f"{plain} (↓ lowers risk)"

    # ---- an ID that is not on the list
    def not_on_list_line(self, sid):
        n = int(sid[4:])
        if not BASE_MIN <= n <= BASE_MAX:
            return f"This ID is outside the Premium base (SUB-{BASE_MIN} to SUB-{BASE_MAX}). Check the number."
        if sid in self.lookup.index:
            r = self.lookup.loc[sid]
            if r.status == "low_risk":
                return (f"Scored low risk (band {r.risk_decile} of 10). Subscribers in bands 8–10 cancelled about "
                        f"{self.low_lo}–{self.low_hi}% of the time, so they weren't offered the discount.")
            if r.status == "earlier_snapshot_only":
                d = pd.Timestamp(r.snapshot_date)
                return (f"No November 1 score. This subscriber only appears in the {d:%B} {d.day} snapshot, "
                        "and that renewal has already passed.")
        return (f"We have no data for this subscriber: this extract only covers SUB-{EXTRACT_MIN} to "
                f"SUB-{EXTRACT_MAX}, so they weren't scored. This isn't a judgment that they're low risk.")

    # ---- browse table and its download
    def filter(self, plan="All", country="All"):
        view = self.offer
        if plan != "All":
            view = view[view.plan_type == plan]
        if country != "All":
            view = view[view.country == country]
        return view

    def browse_table(self, view):
        return pd.DataFrame({
            "risk_rank": view.rank_int, "subscriber_id": view.subscriber_id,
            "cancel_risk_score": view.cancel_risk_score,
            **{f"reason_{k}": [self.reason_cell(r, k) for _, r in view.iterrows()] for k in (1, 2, 3)},
            "plan_type": view.plan_type, "country": view.country, "offer_code": view.offer_code,
            "discount_spend_usd": view.discount_spend_usd,
        })

    def export_frame(self, view):
        """The ten offer_list fields exactly as in the file, then per reason: plain English, actual value,
        variant (or 'lowers risk - don't lead with this'), and the overall lead variant. For copy planning only."""
        out = view[FIELDS].copy()
        for k in (1, 2, 3):
            parts = [self.reason_parts(r, k) for _, r in view.iterrows()]
            out[f"reason_{k}_plain_english"] = [p[0] for p in parts]
            out[f"reason_{k}_value"] = [p[3] for p in parts]
            out[f"reason_{k}_message_variant"] = [p[1] if p[4] else "lowers risk - don't lead with this" for p in parts]
        out["lead_with"] = [self.lead_with(r) for _, r in view.iterrows()]
        return out.reset_index(drop=True)

    @staticmethod
    def export_name(plan, country):
        return f"offer_list_dec2026_plan-{plan.lower()}_country-{country.lower()}.csv"

    # ---- numbers for the "how to use this list" panel
    def guide_numbers(self):
        o = self.offer
        r1_lapsed = int((o.reason_1 == "days_since_last_listen").sum())
        listening = set(self.reasons.index[self.reasons.message_variant == "RE-ENGAGE"])
        raising = [(o[f"reason_{k}"], o[f"reason_{k}_raises_risk"] == "True") for k in (1, 2, 3)]
        n_raise = sum(int(m.sum()) for _, m in raising)
        n_raise_listening = sum(int((lab[m]).isin(listening).sum()) for lab, m in raising)
        n_lowers = sum(int((~m).sum()) for _, m in raising)
        blanks = sum(int((o[f"reason_{k}_value"] == "").sum()) for k in (1, 2, 3))
        leads = [self.lead_with(r).split(" ")[0] for _, r in o.iterrows()]
        return dict(r1_lapsed=r1_lapsed, n_raise=n_raise, n_raise_listening=n_raise_listening, n_lowers=n_lowers,
                    n_reasons=3 * self.n, blanks=blanks, lead_reengage=leads.count("RE-ENGAGE"))
