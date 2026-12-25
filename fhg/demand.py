"""Demand report: what families using the app are due for, by test and by area, to show labs and hospitals.

Counts only, never names. Every count from 1 to 4 is shown as "<5" and areas with fewer than 5 families are grouped
into "Other areas", so no family can be singled out, and percentages are left out when they'd rest on fewer than 5
families. The estimated value uses the median price partners list for each test; it's an indication of open demand,
not a forecast.
"""
from __future__ import annotations

import csv
import io
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape
from statistics import median
from typing import Iterable, Optional, Union

from .bookings import TESTS
from .schedule import BY_ID as CHECKS

SMALL = 5
WINDOW_DAYS = 60
DUE = ("due", "overdue")
Count = Union[int, str]


def _n(n: int) -> Count:
    return f"<{SMALL}" if 0 < n < SMALL else n


def _pct(n: int, d: int) -> Optional[float]:
    return round(100 * n / d, 1) if d >= SMALL else None


def test_prices(catalogs: Iterable[dict]) -> dict[str, float]:
    """Median listed price per bookable test, across partners."""
    prices: dict[str, list[float]] = {}
    for p in catalogs:
        for item in p.get("catalog") or []:
            if item.get("price_inr") is not None:
                prices.setdefault(item["test"], []).append(float(item["price_inr"]))
    return {t: median(v) for t, v in prices.items()}


def check_price(check_id: str, prices: dict[str, float]) -> Optional[float]:
    """The cheapest test that answers the check (e.g. HbA1c or fasting sugar), at its median price."""
    options = [prices[t] for t in CHECKS[check_id].tests if t in prices] if check_id in CHECKS else []
    return min(options) if options else None


def report(families: list[dict], prices: dict[str, float], now: Optional[datetime] = None,
           area_prefix: Optional[str] = None) -> dict:
    """``families``: [{user_id, pincode, has_family_history, linked_relative, checkups: [{id, status}],
    bookings: [{status, rule_id, created_at}]}]. ``area_prefix`` keeps only PIN codes starting with it (e.g. "411")."""
    now = now or datetime.now(timezone.utc)
    if area_prefix:
        families = [f for f in families if (f.get("pincode") or "").startswith(area_prefix)]
    total = len(families)
    since = now - timedelta(days=WINDOW_DAYS)

    due_by_check: Counter = Counter()
    overdue_by_check: Counter = Counter()
    people_due = with_checks = booked_window = completed_people = repeat = 0
    area_families: Counter = Counter()
    area_due: Counter = Counter()
    area_checks: dict[str, Counter] = {}
    for f in families:
        area = f.get("pincode") or "Area not given"
        area_families[area] += 1
        relevant = [c for c in f["checkups"] if c["status"] != "needs_birth_date"]
        due = [c for c in relevant if c["status"] in DUE]
        with_checks += bool(relevant)
        people_due += bool(due)
        area_due[area] += bool(due)
        for c in due:
            due_by_check[c["id"]] += 1
            overdue_by_check[c["id"]] += c["status"] == "overdue"
            area_checks.setdefault(area, Counter())[c["id"]] += 1
        prompted = [b for b in f["bookings"] if b.get("rule_id")]
        booked_window += any(datetime.fromisoformat(b["created_at"]) >= since for b in prompted)
        done = [b for b in f["bookings"] if b["status"] == "completed"]
        completed_people += bool(done)
        repeat += len(done) >= 2

    by_check = []
    value_total = 0.0
    for cid, n in due_by_check.most_common():
        price = check_price(cid, prices)
        value = round(n * price) if price is not None else None
        value_total += value or 0
        by_check.append({"check": cid, "title": CHECKS[cid].title if cid in CHECKS else cid, "people_due": _n(n),
                         "of_them_overdue": _n(overdue_by_check[cid]),
                         "tests": [TESTS[t]["name"] for t in (CHECKS[cid].tests if cid in CHECKS else ()) if t in TESTS],
                         "typical_price_inr": price,
                         "estimated_value_inr": value if n >= SMALL else None})

    areas, other = [], Counter()
    other_due = other_n = 0
    for area, n in area_families.most_common():
        if n < SMALL or area == "Area not given":
            other_n += n
            other_due += area_due[area]
            other.update(area_checks.get(area, Counter()))
            continue
        areas.append({"area": area, "families": n, "people_due": _n(area_due[area]),
                      "top_checks": {c: _n(k) for c, k in area_checks.get(area, Counter()).most_common(3)}})
    if other_n:
        areas.append({"area": "Other areas", "families": _n(other_n), "people_due": _n(other_due),
                      "top_checks": {c: _n(k) for c, k in other.most_common(3)}})

    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "area_filter": area_prefix,
        "families": {"total": _n(total), "added_family_history": _n(sum(f["has_family_history"] for f in families)),
                     "linked_a_relative": _n(sum(f["linked_relative"] for f in families))},
        "demand": {"families_due_for_a_check_up": _n(people_due),
                   "per_100_families": _pct(people_due, total),
                   "estimated_value_inr": round(value_total) if people_due >= SMALL else None,
                   "by_check": by_check},
        "conversion": {"window_days": WINDOW_DAYS,
                       "families_with_a_check_up_called_for": _n(with_checks),
                       "booked_a_test_from_the_app_in_window": _n(booked_window),
                       "booking_rate_percent": _pct(booked_window, with_checks),
                       "families_with_a_completed_test": _n(completed_people),
                       "families_with_2_or_more_completed_tests": _n(repeat)},
        "by_area": areas,
        "note": "Counts only. 1 to 4 is shown as <5; areas with fewer than 5 families are grouped. Value uses the median "
                "price partners list for the cheapest test that answers each check.",
    }


def to_csv(r: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["section", "item", "value"])
    for k, v in r["families"].items():
        w.writerow(["families", k, v])
    for k in ("families_due_for_a_check_up", "per_100_families", "estimated_value_inr"):
        w.writerow(["demand", k, r["demand"][k]])
    for c in r["demand"]["by_check"]:
        w.writerow(["due by check", c["title"], c["people_due"]])
        w.writerow(["value by check (INR)", c["title"], c["estimated_value_inr"]])
    for k, v in r["conversion"].items():
        w.writerow(["conversion", k, v])
    for a in r["by_area"]:
        w.writerow(["families by area", a["area"], a["families"]])
        w.writerow(["due by area", a["area"], a["people_due"]])
    return out.getvalue()


def _inr(v) -> str:
    if v is None:
        return "—"
    return "₹" + format(round(v), ",")


def to_html(r: dict, title: str = "Demand for check-ups") -> str:
    """A one-page report to show a lab or hospital (printable)."""
    d, c = r["demand"], r["conversion"]
    def sub_line(x: dict) -> str:
        tests = ", ".join(x["tests"])
        if not tests:
            return "<div class='muted'>Not bookable in the app yet</div>"
        return "" if tests == x["title"] else f"<div class='muted'>{escape(tests)}</div>"
    rows = "".join(
        f"<tr><td>{escape(str(x['title']))}{sub_line(x)}</td>"
        f"<td class='num'>{escape(str(x['people_due']))}</td><td class='num hide-s'>{escape(str(x['of_them_overdue']))}</td>"
        f"<td class='num hide-s'>{_inr(x['typical_price_inr'])}</td><td class='num'>{_inr(x['estimated_value_inr'])}</td></tr>"
        for x in d["by_check"]) or "<tr><td colspan='5' class='muted'>No one is due yet.</td></tr>"
    areas = "".join(
        f"<tr><td>{escape(str(a['area']))}</td><td class='num'>{escape(str(a['families']))}</td>"
        f"<td class='num'>{escape(str(a['people_due']))}</td></tr>" for a in r["by_area"]) \
        or "<tr><td colspan='3' class='muted'>No areas yet.</td></tr>"
    rate = f"{c['booking_rate_percent']}%" if c["booking_rate_percent"] is not None else "—"
    per100 = round(d["per_100_families"]) if d["per_100_families"] is not None else "—"
    scope = f" · PIN codes starting {escape(r['area_filter'])}" if r["area_filter"] else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<style>
  :root {{ --bg:#f5f5f2; --surface:#fff; --text:#1d1d1b; --muted:#5f5f5a; --border:#e3e2dc; --accent:#2f6f62; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --bg:#161715; --surface:#1f201e; --text:#ecebe6; --muted:#a09f98;
    --border:#33342f; --accent:#5fb3a1; }} }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text); font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; }}
  main {{ max-width:860px; margin:0 auto; padding:24px 16px 48px; }}
  h1 {{ font-size:26px; margin:0 0 4px; }} h2 {{ font-size:18px; margin:0 0 10px; }}
  .muted {{ color:var(--muted); font-size:14px; }}
  .card {{ background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:18px; margin-top:14px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin-top:14px; }}
  .kpi {{ background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:14px; }}
  .kpi b {{ display:block; font-size:28px; font-variant-numeric:tabular-nums; }}
  .kpi.lead b {{ font-size:36px; color:var(--accent); }}
  .wrap {{ overflow-x:auto; }}
  table {{ width:100%; border-collapse:collapse; }} th,td {{ text-align:left; padding:8px 6px; border-bottom:1px solid var(--border); vertical-align:top; }}
  th {{ font-size:13px; color:var(--muted); font-weight:600; }}
  .num {{ text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
  @media (max-width:560px) {{ .hide-s {{ display:none; }} .kpi b {{ font-size:24px; }} .kpi.lead b {{ font-size:30px; }} }}
  @media print {{ body {{ background:#fff; color:#000; }} .card,.kpi {{ break-inside:avoid; }} }}
</style></head>
<body><main>
  <h1>{escape(title)}</h1>
  <div class="muted">Families using the app{scope} · {escape(r['generated_at'][:10])}</div>
  <div class="kpis">
    <div class="kpi lead"><b>{escape(str(d['families_due_for_a_check_up']))}</b>families due for a check-up their family history calls for</div>
    <div class="kpi"><b>{_inr(d['estimated_value_inr'])}</b>estimated value of those tests</div>
    <div class="kpi"><b>{escape(str(per100))}</b>due per 100 families</div>
    <div class="kpi"><b>{escape(rate)}</b>booked a test from the app in {c['window_days']} days</div>
  </div>
  <div class="card"><h2>What they're due for</h2><div class="wrap"><table>
    <thead><tr><th>Check-up</th><th class="num">Families due</th><th class="num hide-s">Overdue</th><th class="num hide-s">Typical price</th><th class="num">Est. value</th></tr></thead>
    <tbody>{rows}</tbody></table></div></div>
  <div class="card"><h2>Where they are</h2><div class="wrap"><table>
    <thead><tr><th>PIN code</th><th class="num">Families</th><th class="num">Due</th></tr></thead>
    <tbody>{areas}</tbody></table></div></div>
  <div class="card"><h2>Families</h2>
    <p>{escape(str(r['families']['total']))} families · {escape(str(r['families']['added_family_history']))} added family history ·
    {escape(str(r['families']['linked_a_relative']))} linked a relative · {escape(str(c['families_with_a_completed_test']))} completed a test ·
    {escape(str(c['families_with_2_or_more_completed_tests']))} completed two or more.</p>
    <p class="muted">{escape(r['note'])}</p></div>
</main></body></html>"""
