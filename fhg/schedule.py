"""The check-up schedule: what a person's action items mean in dates.

The rules say "colonoscopy from about age 40" or "check your cholesterol". This turns them into a list of checks with
a due date each: when the person reaches the start age, or the interval since the last time it was done. "Last done"
comes from lab results in the record, completed test bookings, or the person saying "I had it done" (stored in
``screenings_done``). Only checks that the person's own action items call for are listed; this is not a general
health-check plan, and it is not a diagnosis.

Titles and reasons are English templates translated with the action items (fhg/insights/hi.py, mr.py).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable, Optional

from .insights.lang import mark, tr
from .insights.rules import colorectal_screening_start, prostate_screening_start
from .models import HealthProfile, Insight

OVERDUE_AFTER_DAYS = 90       # a repeat check this long past its date is "overdue", not just "due"


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    rules: tuple[str, ...]                      # action items that call for it
    every_months: Optional[int]                 # None: once
    observations: frozenset[str] = frozenset()  # lab results that count as having it done
    tests: tuple[str, ...] = ()                 # bookable tests (fhg/bookings.py) that count, and that it offers


CHECKS = [
    Check("colonoscopy", mark("Colonoscopy"), ("colorectal_family_history",), 60),
    Check("psa", mark("Talk to a doctor about a PSA test"), ("prostate_family_history",), 24),
    Check("lipid_profile", mark("Lipid profile (cholesterol)"),
          ("premature_ascvd_family_history", "familial_hypercholesterolemia"), 60,
          frozenset({"ldl_cholesterol", "total_cholesterol", "hdl_cholesterol", "triglycerides"}), ("lipid_profile",)),
    Check("lipoprotein_a", mark("Lipoprotein(a), once in a lifetime"),
          ("premature_ascvd_family_history", "familial_hypercholesterolemia"), None,
          frozenset({"lipoprotein_a"}), ("lipoprotein_a",)),
    Check("blood_sugar", mark("HbA1c or fasting blood sugar"), ("diabetes_risk", "indian_diabetes_risk"), 36,
          frozenset({"hba1c", "fasting_glucose"}), ("hba1c", "fasting_glucose")),
    Check("blood_pressure", mark("Blood pressure recheck"), ("blood_pressure",), 1,
          frozenset({"systolic_bp"})),
    Check("genetic_counseling", mark("Genetic counseling"), ("hboc_family_pattern", "lynch_criteria"), None,
          frozenset(), ("genetic_counseling",)),
]
BY_ID = {c.id: c for c in CHECKS}

STATUS_ORDER = {"overdue": 0, "due": 1, "needs_birth_date": 2, "upcoming": 3, "done": 4}
HOW = {"result": mark("a lab result in your record"), "booking": mark("a completed test booking"),
       "you": mark("you marked it done"), "clinic": mark("your clinic completed the referral")}


def _add_months(d: date, months: int) -> date:
    import calendar
    y, m = divmod(d.month - 1 + months, 12)
    year = d.year + y
    return date(year, m + 1, min(d.day, calendar.monthrange(year, m + 1)[1]))


def _interval(check: Check, p: HealthProfile) -> Optional[int]:
    """Months between checks, adjusted by what the record shows."""
    if check.id == "blood_sugar":
        a1c = p.latest("hba1c")
        if a1c is not None and a1c.value >= 5.7:
            return 12                               # prediabetes range: yearly
    ldl = p.latest("ldl_cholesterol")
    if check.id == "lipid_profile" and ldl is not None and ldl.value >= 160:
        return 12                                   # high LDL: yearly
    return check.every_months


def last_done(check: Check, p: HealthProfile, bookings: Iterable[dict], marked: dict[str, date],
              referrals: Iterable[dict] = ()) -> tuple[Optional[date], Optional[str]]:
    candidates: list[tuple[date, str]] = []
    for r in referrals:                       # a clinic referral for the same action item, marked completed
        if r["status"] == "completed" and r["rule_id"] in check.rules:
            candidates.append((date.fromisoformat(r["updated_at"][:10]), "clinic"))
    for o in p.observations:
        if o.code in check.observations and o.effective_date:
            candidates.append((o.effective_date, "result"))
    for b in bookings:
        if b["status"] in ("completed", "completed_elsewhere") and set(b.get("tests") or []) & set(check.tests):
            candidates.append((date.fromisoformat(b["updated_at"][:10]), "booking"))
    if check.id in marked:
        candidates.append((marked[check.id], "you"))
    return max(candidates) if candidates else (None, None)


def build(p: HealthProfile, insights: list[Insight], bookings: Iterable[dict], marked: dict[str, date],
          today: Optional[date] = None, referrals: Iterable[dict] = ()) -> list[dict]:
    """The person's checks, most urgent first."""
    today = today or date.today()
    bookings, referrals = list(bookings), list(referrals)
    found = {i.rule_id: i for i in insights}
    out = []
    for check in CHECKS:
        rules = [r for r in check.rules if r in found]
        if not rules:
            continue
        start = {"colonoscopy": colorectal_screening_start, "psa": prostate_screening_start}.get(check.id)
        start_age = start(p) if start else None
        done_on, how = last_done(check, p, bookings, marked, referrals)
        every = _interval(check, p)
        due: Optional[date]
        if done_on and every is None:
            due, status = None, "done"
        elif done_on:
            due = _add_months(done_on, every)
            status = "upcoming" if due > today else (
                "overdue" if (today - due).days > OVERDUE_AFTER_DAYS else "due")
        elif start_age is not None and p.birth_date is None:
            due, status = None, "needs_birth_date"
        elif start_age is not None and (p.age(today) or 0) < start_age:
            due, status = _add_months(p.birth_date, 12 * start_age), "upcoming"
        else:
            due, status = today, "due"
        out.append({
            "id": check.id, "title": tr(check.title), "because": found[rules[0]].title, "rule_id": rules[0],
            "status": status, "due_on": due.isoformat() if due else None, "start_age": start_age,
            "every_months": every, "last_done": done_on.isoformat() if done_on else None,
            "last_done_how": tr(HOW[how]) if how else None, "tests": list(check.tests),
        })
    return sorted(out, key=lambda c: (STATUS_ORDER[c["status"]], c["due_on"] or "9999"))


def reminders_due(items: list[dict], today: date) -> list[dict]:
    """Checks to remind about from the daily job: a repeat check whose date has come, or a start age just reached.
    A never-done test that an action item recommends is already followed up by the booking reminders."""
    return [c for c in items if c["status"] in ("due", "overdue") and c["due_on"]
            and (c["last_done"] or c["start_age"] is not None) and c["due_on"] <= today.isoformat()]


# --- monitoring for a relative you care for -------------------------------------------------------
# For a parent with a long-term condition, what's routinely checked and how often (ADA Standards of Care for diabetes;
# common practice for high blood pressure and cholesterol). Shown in caregiver mode; reminders go to the care circle.
@dataclass(frozen=True)
class MonitoringCheck:
    id: str
    title: str
    conditions: frozenset[str]
    every_months: int
    observations: frozenset[str] = frozenset()


DIABETES = frozenset({"type_2_diabetes", "type_1_diabetes"})
MONITORING = [
    MonitoringCheck("hba1c", mark("HbA1c (3-month blood sugar)"), DIABETES, 3, frozenset({"hba1c"})),
    MonitoringCheck("kidney", mark("Kidney function (creatinine, eGFR)"), DIABETES | {"hypertension"}, 12,
                    frozenset({"creatinine", "egfr"})),
    MonitoringCheck("urine_albumin", mark("Urine albumin test (ACR)"), DIABETES, 12),
    MonitoringCheck("eye", mark("Eye check for diabetes (retina)"), DIABETES, 12),
    MonitoringCheck("lipids", mark("Lipid profile (cholesterol)"),
                    DIABETES | {"hypertension", "hyperlipidemia", "familial_hypercholesterolemia",
                                "coronary_artery_disease", "stroke"}, 12,
                    frozenset({"ldl_cholesterol", "total_cholesterol", "hdl_cholesterol", "triglycerides"})),
]
MONITORING_BY_ID = {c.id: c for c in MONITORING}
HOW_MEMBER = {"result": mark("a lab result in their record"), "you": mark("marked done in the app")}


def member_key(member_id: str, check_id: str) -> str:
    """How a relative's "I had it done" is stored in screenings_done (on the record owner's account)."""
    return f"{member_id}:{check_id}"


def build_for_member(member, marked: dict[str, date], today: Optional[date] = None) -> list[dict]:
    """Monitoring checks for a relative's long-term conditions, most urgent first."""
    from .terminology import CONCEPTS_BY_CATEGORY
    today = today or date.today()
    has = {c.category for c in member.conditions if c.category}
    out = []
    for check in MONITORING:
        why = sorted(has & check.conditions)
        if not why:
            continue
        candidates = [(o.effective_date, "result") for o in member.observations
                      if o.code in check.observations and o.effective_date]
        mine = marked.get(member_key(member.id, check.id))
        if mine:
            candidates.append((mine, "you"))
        done_on, how = max(candidates) if candidates else (None, None)
        if done_on:
            due = _add_months(done_on, check.every_months)
            status = "upcoming" if due > today else ("overdue" if (today - due).days > OVERDUE_AFTER_DAYS else "due")
        else:
            due, status = today, "due"
        out.append({
            "id": check.id, "title": tr(check.title), "rule_id": None, "start_age": None, "tests": [],
            "because": tr(" and ").join(tr(CONCEPTS_BY_CATEGORY[c].display) for c in why if c in CONCEPTS_BY_CATEGORY),
            "status": status, "due_on": due.isoformat(), "every_months": check.every_months,
            "last_done": done_on.isoformat() if done_on else None,
            "last_done_how": tr(HOW_MEMBER[how]) if how else None,
        })
    return sorted(out, key=lambda c: (STATUS_ORDER[c["status"]], c["due_on"]))
