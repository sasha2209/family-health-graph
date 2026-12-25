"""White label: a lab or hospital offers Family Health Graph to its own customers under its own name.

Each partner gets a join link (``/p/<slug>``, also as a QR code) and a look (name, colour, logo). People who join
through it see the partner's name in the app, the partner's tests listed first, and "Powered by Family Health
Graph". The person stays the owner of their record: joining shares nothing with the partner. They can remove the
partner's branding at any time, and nothing about their health reaches the partner unless they book a test or
consent to share.

The partner's dashboard shows the business the app brings back (customers who joined, bookings, repeat tests,
value) and how many of its customers are due for a check-up, as counts only. Counts from 1 to 4 that describe
customers' health are shown as "<5" so nobody can be singled out.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Callable, Iterable, Optional, Union

SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,38}[a-z0-9])$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
RESERVED = {"admin", "api", "app", "c", "p", "v1", "join", "fhg", "family-health-graph", "help", "support"}
SMALL = 5   # health counts below this are shown as "<5"

Count = Union[int, str]


def brand_problems(slug: str, display_name: str, color: str, logo_url: Optional[str]) -> list[str]:
    """What's wrong with a partner's look, in plain words (empty if nothing)."""
    out = []
    if not SLUG_RE.match(slug) or slug in RESERVED:
        out.append("The link name must be 3 to 40 lowercase letters, digits or hyphens (e.g. 'krsnaa-pune'), "
                   "and not a reserved word.")
    if not display_name.strip():
        out.append("Give the name customers should see.")
    if not COLOR_RE.match(color):
        out.append("The colour must be a hex colour like #1F6FB2.")
    elif contrast_with_white(color) < 4.5:
        out.append("That colour is too light for white text on buttons. Pick a darker shade "
                   f"(contrast {contrast_with_white(color):.1f}:1, needs 4.5:1).")
    if logo_url and not logo_url.startswith("https://"):
        out.append("The logo must be an https:// link.")
    return out


def contrast_with_white(hex_color: str) -> float:
    """WCAG contrast ratio of white text on this colour."""
    def channel(c: int) -> float:
        v = c / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    lum = 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
    return 1.05 / (lum + 0.05)


def public_brand(brand: dict) -> dict:
    """What the app and join page may show: the look, nothing internal."""
    return {k: brand.get(k) for k in ("slug", "display_name", "color", "logo_url", "tagline", "support_phone", "kind")}


def prefer_partner(offers: list[dict], partner_id: Optional[str]) -> list[dict]:
    """The partner a person joined through is listed first for each test (then cheapest first, as before)."""
    if not partner_id:
        return offers
    return [o | {"offers": sorted(o["offers"], key=lambda r: r["partner_id"] != partner_id)} for o in offers]


def _small(n: int) -> Count:
    return "<5" if 0 < n < SMALL else n


def dashboard(customers: list[dict], bookings: Iterable[dict], due_checks: Callable[[str], list[str]],
              has_family_history: Callable[[str], bool], now: Optional[datetime] = None) -> dict:
    """The partner's return on the app.

    ``customers``: people who joined through the partner's link. ``bookings``: the partner's bookings (from anyone).
    ``due_checks(user_id)``: the checks that person is due or overdue for. ``has_family_history(user_id)``.
    """
    now = now or datetime.now(timezone.utc)
    mine = {c["user_id"] for c in customers}
    bookings = list(bookings)
    joined_30 = sum(1 for c in customers if c["joined_at"] and
                    now - datetime.fromisoformat(c["joined_at"]) <= timedelta(days=30))

    by_status = Counter(b["status"] for b in bookings)
    completed = [b for b in bookings if b["status"] == "completed"]
    from_link = [b for b in bookings if b["user_id"] in mine]
    completed_per_person = Counter(b["user_id"] for b in completed)
    from_checkups = [b for b in bookings if b.get("rule_id")]

    due = Counter()
    due_people = 0
    with_history = 0
    for uid in mine:
        checks = due_checks(uid)
        due.update(checks)
        due_people += bool(checks)
        with_history += bool(has_family_history(uid))

    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "customers": {"joined": len(customers), "joined_last_30_days": joined_30,
                      "added_family_history": _small(with_history)},
        "bookings": {
            "total": len(bookings),
            "by_status": dict(sorted(by_status.items())),
            "from_people_who_joined_through_you": len(from_link),
            "prompted_by_a_check_up_or_finding": len(from_checkups),
            "completed": len(completed),
            "completed_value_inr": round(sum(b.get("price_inr") or 0 for b in completed), 2),
            "repeat_customers": sum(1 for n in completed_per_person.values() if n >= 2),
        },
        "open_demand": {
            "note": "Your customers who are due or overdue for a check-up their family history calls for. "
                    "Counts only; 1 to 4 is shown as <5.",
            "people_due": _small(due_people),
            "by_check": {k: _small(v) for k, v in sorted(due.items(), key=lambda kv: -kv[1])},
        },
    }
