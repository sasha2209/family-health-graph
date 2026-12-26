"""Go-live check: is this server ready for real families? (docs/RUNNING_IN_PRODUCTION.md)

The console's Overview runs these against the live configuration and data, so a missed step shows up before the
first family signs up instead of when something fails quietly weeks later.
Each check is "ok", "warn" (works, but should be fixed for the pilot) or "fail" (fix before families sign up),
with what to do about it. Nothing here reveals a secret: only whether one is set.
"""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Mapping, Optional

OK, WARN, FAIL = "ok", "warn", "fail"

# How long each background job may go without a successful run (fhg/scheduler.py runs care hourly, the rest daily).
JOB_LIMITS = {"care": timedelta(hours=2), "reminders": timedelta(hours=26), "backup": timedelta(hours=26),
              "housekeeping": timedelta(hours=26)}
DEV_DEFAULTS = {"auth_secret": "dev-auth-secret", "pseudonym_secret": "dev-pseudonym-secret"}


@dataclass
class Check:
    area: str
    title: str
    status: str
    detail: str
    fix: str = ""


def _installed_ocr_languages() -> set[str]:
    if not shutil.which("tesseract"):
        return set()
    try:
        out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return set(out.split()[1:]) if out else set()


def run(settings, store, env: Mapping[str, str], now: Optional[datetime] = None,
        ocr_languages: Callable[[], set[str]] = _installed_ocr_languages) -> dict:
    now = now or datetime.now(timezone.utc)
    checks: list[Check] = []

    def add(area: str, title: str, ok: bool, detail_ok: str, detail_bad: str, fix: str, bad: str = FAIL) -> None:
        checks.append(Check(area, title, OK if ok else bad, detail_ok if ok else detail_bad, "" if ok else fix))

    # --- security ------------------------------------------------------------------------------
    sec = "Security"
    add(sec, "Production mode", settings.environment == "production",
        "FHG_ENVIRONMENT is production.", f"FHG_ENVIRONMENT is {settings.environment!r}.",
        "Set FHG_ENVIRONMENT=production on the live service.", WARN)
    add(sec, "Encryption key", bool(settings.encryption_key),
        "FHG_ENCRYPTION_KEY is set.", "No FHG_ENCRYPTION_KEY: health data is encrypted with a development key file.",
        "Set FHG_ENCRYPTION_KEY to a long random value, and keep a copy in a password manager. Losing it makes the "
        "data unreadable.")
    for name, default in DEV_DEFAULTS.items():
        var = "FHG_" + name.upper()
        add(sec, var, getattr(settings, name) != default, f"{var} is set.", f"{var} still has its development value.",
            f"Set {var} to a long random value (render.yaml generates one).")
    url = settings.public_url or ""
    add(sec, "Public address", url.startswith("https://"), f"Links use {url}.",
        "FHG_PUBLIC_URL isn't an https address." if url else "FHG_PUBLIC_URL isn't set, so links use whatever host "
        "a request came in on.", "Set FHG_PUBLIC_URL to the https address families use (Render sets it).")

    # --- sign-in and messages ------------------------------------------------------------------
    msg = "Sign-in and messages"
    add(msg, "Email sign-in", env.get("FHG_EMAIL_BACKEND", "console") == "smtp",
        "Sign-in codes are emailed.", "Sign-in codes are only printed to the server log, so families can't secure "
        "their accounts or sign in on a new phone.", "Set FHG_EMAIL_BACKEND=smtp and the FHG_SMTP_* settings "
        "(docs/DEPLOY.md).")
    add(msg, "Phone notifications", env.get("FHG_PUSH_BACKEND", "console") == "expo",
        "Notifications go to phones through Expo.", "Notifications are only logged, not sent to phones.",
        "Set FHG_PUSH_BACKEND=expo once the store builds are out (docs/RELEASE.md).", WARN)
    wa = {"FHG_WHATSAPP_NUMBER": settings.whatsapp_number, "FHG_WHATSAPP_ACCESS_TOKEN": settings.whatsapp_access_token,
          "FHG_WHATSAPP_PHONE_NUMBER_ID": settings.whatsapp_phone_number_id,
          "FHG_WHATSAPP_APP_SECRET": settings.whatsapp_app_secret,
          "FHG_WHATSAPP_VERIFY_TOKEN": settings.whatsapp_verify_token}
    missing = [k for k, v in wa.items() if not v]
    add(msg, "WhatsApp", not missing, "WhatsApp is connected: forwarding documents, the assistant and parents' "
        "medicine reminders work.", ("Not connected" if len(missing) == len(wa) else "Partly set up, missing "
        + ", ".join(missing)) + ": forwarding by WhatsApp and parents' reminders are off.",
        "Connect the WhatsApp Business number (docs/FORWARDING.md) and get the care_optin and medicine_reminder "
        "templates approved by Meta (docs/CAREGIVER_MODE.md).", WARN)

    # --- operations ----------------------------------------------------------------------------
    ops = "Operations"
    add(ops, "Background jobs", settings.scheduler, "The scheduler is on.", "The scheduler is off: no medicine "
        "reminders, test reminders, backups or housekeeping run.", "Set FHG_SCHEDULER=on on exactly one instance.")
    if settings.scheduler:
        runs = {r["name"]: r for r in store.job_runs()}
        for job, limit in JOB_LIMITS.items():
            r = runs.get(job)
            if r is None:
                checks.append(Check(ops, f"Job: {job}", WARN, "Hasn't run yet.",
                                    "Wait for its first run, or run it now from Jobs & backups."))
                continue
            last = datetime.fromisoformat(r["last_run_at"])
            age = now - (last if last.tzinfo else last.replace(tzinfo=timezone.utc))
            if r["status"] != "ok":
                checks.append(Check(ops, f"Job: {job}", FAIL, f"Last run failed ({_ago(age)}).",
                                    "Open Jobs & backups for the error, fix it, then run it again."))
            elif age > limit:
                checks.append(Check(ops, f"Job: {job}", FAIL, f"Last ran {_ago(age)}: it should run more often.",
                                    "Check the service is running and FHG_SCHEDULER=on."))
            else:
                checks.append(Check(ops, f"Job: {job}", OK, f"Last ran {_ago(age)}."))
    add(ops, "Backups", bool(settings.backup_dir), f"Encrypted backups go to {settings.backup_dir}.",
        "FHG_BACKUP_DIR isn't set: there are no backups.", "Set FHG_BACKUP_DIR to a directory on a persistent disk.")
    add(ops, "Off-site backups", bool(env.get("FHG_BACKUP_S3_BUCKET")), "Backups are also copied off-site.",
        "Backups stay on the server's own disk, so losing the disk loses them too.",
        "Set FHG_BACKUP_S3_BUCKET (and the AWS_* credentials), then do one restore drill.", WARN)
    add(ops, "Weekly pilot email", bool(getattr(settings, "pilot_report_emails", ())),
        "The coordinator gets the Monday summary.", "Nobody gets the Monday pilot summary.",
        "Set FHG_PILOT_REPORT_EMAILS to the coordinator's address (comma-separate several).", WARN)
    add(ops, "Error tracking", bool(settings.sentry_dsn), "Errors are reported to Sentry.",
        "Nobody hears about errors unless they read the logs.", "Set FHG_SENTRY_DSN.", WARN)
    wanted = [x for x in env.get("FHG_OCR_LANGS", "eng+hin").split("+") if x]
    have = ocr_languages()
    absent = [x for x in wanted if x not in have]
    add(ops, "Reading documents", not absent, f"Photos and PDFs are read in {', '.join(wanted)}.",
        ("Tesseract isn't installed: photos can't be read on the server." if not have
         else f"Missing OCR languages: {', '.join(absent)}."),
        "Deploy with the project's Dockerfile, which installs Tesseract and the Hindi and Marathi data.", WARN)

    # --- privacy -------------------------------------------------------------------------------
    priv = "Privacy (DPDP Act)"
    add(priv, "Grievance officer", bool(settings.grievance_officer_name and settings.grievance_officer_email),
        f"Concerns go to {settings.grievance_officer_name}.", "No grievance officer named: the privacy notice can't "
        "say who answers concerns.", "Set FHG_GRIEVANCE_OFFICER_NAME and FHG_GRIEVANCE_OFFICER_EMAIL.")
    add(priv, "Data fiduciary", settings.data_fiduciary != "Family Health Graph",
        f"The privacy notice names {settings.data_fiduciary}.", "The privacy notice names the product, not the "
        "legal entity responsible for the data.", "Set FHG_DATA_FIDUCIARY to the company's legal name.", WARN)

    # --- the pilot -----------------------------------------------------------------------------
    pilot = "Pilot"
    counts = store.counts()
    channels = store.channels()
    sources = [f"{counts['clinics']} clinic(s)"] if counts["clinics"] else []
    sources += [f"{len(channels)} channel join link(s)"] if channels else []
    add(pilot, "Where families come from", bool(sources), " and ".join(sources) + " set up.",
        "No clinic and no channel join links yet.",
        "For a clinic pilot, the clinic's lead creates it in the app or portal (docs/PILOT.md). For a community "
        "pilot, make a join link per society, group or employer in Pilot report (docs/CONSUMER_PILOT.md).", WARN)
    labs = [p for p in store.partners() if p["kind"] == "lab"]
    priced = store.partner_catalogs()
    add(pilot, "A lab with a price list", any(p["id"] in priced for p in labs),
        "Families can book tests.", "No active lab with a price list: \"Get tested\" has nothing to offer.",
        "Add the lab partner and its prices in Partners.", WARN)
    offered = {item["test"] for p in labs for item in (priced.get(p["id"]) or [])}
    common = {"Blood sugar (HbA1c or fasting)": {"hba1c", "fasting_glucose"}, "Lipid profile": {"lipid_profile"}}
    missing = [name for name, tests in common.items() if not offered & tests]
    if any(p["id"] in priced for p in labs):
        add(pilot, "Prices for the most common check-ups", not missing,
            "Blood sugar and lipid profile can be booked, so the demand report can value them.",
            f"No lab lists: {', '.join(missing)}. These are the check-ups families are most often due for.",
            "Ask the lab for these prices and add them to its price list in Partners.", WARN)
    leftover = store.practice_orgs()
    add(pilot, "Practice clinics deleted", not leftover, "No practice clinics left.",
        f"{len(leftover)} practice clinic(s) still exist.", "Delete them in Practice clinic once training is done.",
        WARN)
    if settings.study:
        approved = not settings.study_version.lower().startswith("draft")
        add(pilot, "Study information sheet", approved, f"Approved version {settings.study_version}.",
            "The study is on, but the information sheet is still the draft.", "Put the committee's approved "
            "wording in fhg/study.py and set FHG_STUDY_VERSION as on the approval letter (docs/ETHICS.md).")
        add(pilot, "Study contacts", bool(settings.study_investigator and settings.study_committee),
            "The investigator and ethics committee are named.", "The information sheet doesn't name the "
            "investigator or the ethics committee.", "Set FHG_STUDY_INVESTIGATOR and FHG_STUDY_COMMITTEE (and their "
            "contacts).")
    else:
        checks.append(Check(pilot, "Study", OK, "Running as service evaluation: results aren't for publication. "
                            "To publish, see docs/ETHICS.md."))

    out = [asdict(c) for c in checks]
    n = {s: sum(1 for c in checks if c.status == s) for s in (OK, WARN, FAIL)}
    return {"ready": n[FAIL] == 0, "counts": n, "checked_at": now.isoformat(), "checks": out}


def _ago(delta: timedelta) -> str:
    minutes = int(delta.total_seconds() // 60)
    if minutes < 60:
        return f"{max(minutes, 0)} min ago"
    if minutes < 48 * 60:
        return f"{minutes // 60} h ago"
    return f"{minutes // (24 * 60)} days ago"
