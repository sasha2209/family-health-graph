"""The pilot coordinator's Monday email: the numbers for the weekly review (docs/PILOT.md), without opening the console.

Counts only, never names or health details, because email is easy to forward. Sent by the ``weekly`` job to
FHG_PILOT_REPORT_EMAILS; with no recipients it does nothing. The console's Jobs page can send it at once.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional


def compose(report: dict, new_families: int, clinics: list[dict], counts: dict, readiness: dict,
            console_url: Optional[str], now: datetime) -> tuple[str, str]:
    """(subject, body). ``clinics``: [{"name", "patients", "attention": {"identified": n, "referred": n, ...}}]."""
    f, tests, ref, cg = report["families"], report["tests"], report["referrals"], report["caregiving"]
    act = report["findings"]["families_with_an_item_to_discuss_soon"]
    stuck = ref.get("referred_no_update_14_days", 0) + ref.get("scheduled_not_done_30_days", 0)
    waiting = sum(sum(c["attention"].values()) for c in clinics)
    fails = [c for c in readiness["checks"] if c["status"] == "fail"]
    flags = []
    if waiting:
        flags.append(f"{waiting} waiting too long at clinics")
    if counts.get("grievances_overdue"):
        flags.append(f"{counts['grievances_overdue']} privacy concern(s) overdue")
    if fails:
        flags.append(f"{len(fails)} go-live check(s) failing")
    subject = f"Pilot week of {now:%d %b}: {f['total']} families (+{new_families})" + (
        f" · {'; '.join(flags)}" if flags else "")

    lines = [f"Weekly pilot summary, {now:%A %d %B %Y}. Counts only; no names or health details.", ""]
    if report.get("study", {}).get("consent_required"):
        lines += [f"Counting study participants only (information sheet {report['study']['version']}).", ""]

    lines += ["FAMILIES",
              f"  Taking part: {f['total']} (+{new_families} this week)",
              f"  Added a relative: {f['with_relatives']}   Three generations: {f['with_three_generations']}",
              f"  Used the app in the last 7 days: {f['active_last_7_days']}",
              f"  Something to discuss with a doctor soon: {act}", ""]

    lines += ["FOLLOW-THROUGH",
              f"  Tests booked: {tests['booked']}   completed: {tests['completed']}",
              f"  Referrals made: {ref['made']}   scheduled: {ref['scheduled']}   completed: {ref['completed']}",
              f"  Stuck referrals: {stuck} (referred with no update 14+ days: {ref.get('referred_no_update_14_days', 0)};"
              f" scheduled, not done 30+ days: {ref.get('scheduled_not_done_30_days', 0)})"]
    if cg["people_with_reminders"]:
        rate = f"{cg['adherence_percent']}%" if cg["adherence_percent"] is not None else "not enough data"
        lines.append(f"  Medicine reminders: {cg['people_with_reminders']} people, doses taken (28 days): {rate}")
    lines.append("")

    lines.append("CLINICS: NEEDS ATTENTION")
    if not clinics:
        lines.append("  No clinics yet.")
    for c in clinics:
        a = c["attention"]
        detail = ", ".join(f"{n} {label}" for key, label in (
            ("identified", "to discuss, no decision after 7 days"), ("referred", "referred, no update after 14 days"),
            ("scheduled", "scheduled, not done after 30 days")) if (n := a.get(key)))
        lines.append(f"  {c['name']} ({c['patients']} patients): {detail or 'nothing waiting'}")
    lines.append("")

    lines += ["PRIVACY",
              f"  Open concerns: {counts.get('grievances_open', 0)}   overdue: {counts.get('grievances_overdue', 0)}",
              f"  Breaches recorded: {counts.get('breaches', 0)}", ""]

    lines.append("GO-LIVE CHECK")
    if fails:
        lines += [f"  Fix: {c['title']}: {c['fix']}" for c in fails]
    else:
        lines.append(f"  Nothing failing ({readiness['counts']['warn']} to improve).")
    lines.append("")
    if console_url:
        lines.append(f"Console: {console_url}/admin")
    lines.append("Weekly review agenda: docs/PILOT.md. Write down one thing to change for next week.")
    return subject, "\n".join(lines)
