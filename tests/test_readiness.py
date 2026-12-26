"""The console's go-live check: what a pilot still needs before real families sign up."""
from datetime import datetime, timedelta, timezone

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from fhg import readiness
from fhg.api import Settings, create_app
from fhg.storage import Store
from fhg.security import load_cipher

NOW = datetime(2027, 1, 10, 12, 0, tzinfo=timezone.utc)
ADMIN = {"X-Admin-Key": "k"}


def store(tmp_path):
    return Store(str(tmp_path / "r.db"), load_cipher(Fernet.generate_key().decode(), tmp_path / "k"))


def by_title(result):
    return {c["title"]: c for c in result["checks"]}


def test_a_fresh_development_server_is_not_ready(tmp_path):
    r = readiness.run(Settings(db_path=str(tmp_path / "x.db")), store(tmp_path), {}, NOW, ocr_languages=set)
    c = by_title(r)
    assert r["ready"] is False
    for title in ("Encryption key", "FHG_AUTH_SECRET", "FHG_PSEUDONYM_SECRET", "Public address", "Email sign-in",
                  "Background jobs", "Backups", "Grievance officer"):
        assert c[title]["status"] == "fail" and c[title]["fix"], title
    assert c["WhatsApp"]["status"] == "warn" and "Not connected" in c["WhatsApp"]["detail"]
    assert c["Reading documents"]["status"] == "warn"
    assert c["Study"]["status"] == "ok"                    # service evaluation is a fine way to run a pilot


def ready_settings(tmp_path, **kw):
    return Settings(
        db_path=str(tmp_path / "x.db"), environment="production", encryption_key="x" * 40, auth_secret="a" * 40,
        pseudonym_secret="p" * 40, public_url="https://fhg.example.org", scheduler=True, backup_dir="/var/data/b",
        sentry_dsn="https://key@sentry.example/1", grievance_officer_name="Asha Rao",
        grievance_officer_email="privacy@example.org", data_fiduciary="Example Health Pvt Ltd",
        whatsapp_number="+91 80000 00000", whatsapp_access_token="t", whatsapp_phone_number_id="1",
        whatsapp_app_secret="s", whatsapp_verify_token="v", pilot_report_emails=("coordinator@example.org",), **kw)


ENV = {"FHG_EMAIL_BACKEND": "smtp", "FHG_PUSH_BACKEND": "expo", "FHG_BACKUP_S3_BUCKET": "b",
       "FHG_OCR_LANGS": "eng+hin+mar"}


def test_jobs_must_have_run_recently_and_succeeded(tmp_path):
    s = store(tmp_path)
    s.record_job_run("care", (NOW - timedelta(minutes=20)).isoformat(), "ok", {})
    s.record_job_run("reminders", (NOW - timedelta(hours=30)).isoformat(), "ok", {})
    s.record_job_run("backup", (NOW - timedelta(hours=3)).isoformat(), "error", {"error": "disk full"})
    c = by_title(readiness.run(ready_settings(tmp_path), s, ENV, NOW, ocr_languages=lambda: {"eng", "hin", "mar"}))
    assert c["Job: care"]["status"] == "ok" and c["Job: care"]["detail"] == "Last ran 20 min ago."
    assert c["Job: reminders"]["status"] == "fail"
    assert c["Job: backup"]["status"] == "fail" and "failed" in c["Job: backup"]["detail"]
    assert c["Job: housekeeping"]["status"] == "warn"                       # not run yet


def test_a_configured_server_is_ready(tmp_path):
    s = store(tmp_path)
    for job in readiness.JOB_LIMITS:
        s.record_job_run(job, (NOW - timedelta(minutes=30)).isoformat(), "ok", {})
    r = readiness.run(ready_settings(tmp_path), s, ENV, NOW, ocr_languages=lambda: {"eng", "hin", "mar"})
    assert r["ready"] is True
    assert {c["title"] for c in r["checks"] if c["status"] != "ok"} == {"Where families come from", "A lab with a price list"}
    assert not any("x" * 40 in c["detail"] or "a" * 40 in c["detail"] for c in r["checks"])   # never shows secrets


def test_the_study_needs_its_approved_sheet(tmp_path):
    s = store(tmp_path)
    c = by_title(readiness.run(ready_settings(tmp_path, study=True), s, ENV, NOW, ocr_languages=set))
    assert c["Study information sheet"]["status"] == "fail" and c["Study contacts"]["status"] == "fail"
    c = by_title(readiness.run(ready_settings(tmp_path, study=True, study_version="IEC/2027/3 v2",
                                              study_investigator="Dr A", study_committee="IEC X"),
                               s, ENV, NOW, ocr_languages=set))
    assert c["Study information sheet"]["status"] == "ok" and c["Study contacts"]["status"] == "ok"


def test_console_endpoint(tmp_path):
    api = TestClient(create_app(Settings(db_path=str(tmp_path / "e.db"), encryption_key=Fernet.generate_key().decode(),
                                         admin_key="k")))
    assert api.get("/admin/readiness").status_code in (401, 403)
    api.post("/admin/practice-clinics", headers=ADMIN, json={})
    r = api.get("/admin/readiness", headers=ADMIN).json()
    assert set(r) == {"ready", "counts", "checked_at", "checks"}
    assert by_title(r)["Practice clinics deleted"]["status"] == "warn"
    assert by_title(r)["Encryption key"]["status"] == "ok"


def test_community_pilot_sources_and_common_prices(tmp_path):
    s = store(tmp_path)
    c = by_title(readiness.run(ready_settings(tmp_path), s, ENV, NOW, ocr_languages=set))
    assert c["Where families come from"]["status"] == "warn" and "CONSUMER_PILOT" in c["Where families come from"]["fix"]
    assert "Prices for the most common check-ups" not in c                   # no lab yet: one warning is enough
    s.create_channel("society-baner", "Baner society", "society")
    partner, _key, _secret = s.create_partner("Pune Labs", "lab", None)
    s.set_partner_catalog(partner["id"], [{"test": "hba1c", "price_inr": 450}])
    c = by_title(readiness.run(ready_settings(tmp_path), s, ENV, NOW, ocr_languages=set))
    assert c["Where families come from"]["status"] == "ok" and "1 channel join link" in c["Where families come from"]["detail"]
    assert c["Prices for the most common check-ups"]["status"] == "warn"
    assert "Lipid profile" in c["Prices for the most common check-ups"]["detail"]
