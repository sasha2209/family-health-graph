"""The coordinator's Monday email: the weekly review's numbers, counts only."""
from datetime import datetime

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from fhg.api import Settings, create_app
from fhg.scheduler import IST, Job, due_since

ADMIN = {"X-Admin-Key": "k"}


class Outbox:
    def __init__(self):
        self.sent = []

    def send(self, to, subject, body):
        self.sent.append((to, subject, body))


def account(api):
    return {"Authorization": f"Bearer {api.post('/v1/users').json()['token']}"}


def test_weekly_jobs_run_on_their_day():
    job = Job("weekly", lambda: {}, at=(9, 0), weekday=0)
    assert due_since(job, datetime(2026, 12, 24, 12, 0, tzinfo=IST)) == datetime(2026, 12, 21, 9, 0, tzinfo=IST)
    assert due_since(job, datetime(2026, 12, 21, 8, 59, tzinfo=IST)) == datetime(2026, 12, 14, 9, 0, tzinfo=IST)


def test_summary_has_the_numbers_and_no_names(tmp_path):
    out = Outbox()
    api = TestClient(create_app(Settings(db_path=str(tmp_path / "w.db"), encryption_key=Fernet.generate_key().decode(),
                                         admin_key="k", public_url="https://fhg.example.org",
                                         pilot_report_emails=("coordinator@example.org", "lead@example.org")),
                                email_sender=out))
    lead = account(api)
    org = api.post("/v1/orgs", headers=lead, json={"name": "Kothrud Family Clinic"}).json()
    for name in ("Priya Kulkarni", "Ravi Patil"):
        h = account(api)
        api.post("/v1/ingest/text", headers=h, json={"text": "My mother had breast cancer at 44."})
        api.post("/v1/clinics", headers=h, json={"code": org["patient_code"], "display_name": name})

    preview = api.get("/admin/weekly-summary", headers=ADMIN).json()
    body = preview["body"]
    assert preview["recipients"] == 2 and preview["subject"].startswith("Pilot week of")
    assert "Taking part: 3 (+3 this week)" in body and "Kothrud Family Clinic (2 patients): nothing waiting" in body
    assert "Something to discuss with a doctor soon: " in body and "GO-LIVE CHECK" in body
    assert "Fix: Backups:" in body                                           # a failing go-live check is listed
    assert "https://fhg.example.org/admin" in body
    assert "Priya" not in body and "Ravi" not in body and "breast" not in body        # counts only

    r = api.post("/admin/jobs/weekly/run", headers=ADMIN).json()
    assert [to for to, _, _ in out.sent] == ["coordinator@example.org", "lead@example.org"]
    assert out.sent[0][1] == preview["subject"]
    assert api.get("/admin/readiness", headers=ADMIN).json()["checks"] and r


def test_no_recipients_no_email(tmp_path):
    out = Outbox()
    api = TestClient(create_app(Settings(db_path=str(tmp_path / "n.db"), encryption_key=Fernet.generate_key().decode(),
                                         admin_key="k"), email_sender=out))
    api.post("/admin/jobs/weekly/run", headers=ADMIN)
    assert out.sent == []
    checks = {c["title"]: c for c in api.get("/admin/readiness", headers=ADMIN).json()["checks"]}
    assert checks["Weekly pilot email"]["status"] == "warn"
