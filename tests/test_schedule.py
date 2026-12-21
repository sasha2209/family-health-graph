"""The check-up schedule: action items turned into due dates, kept current by results, bookings and "I had it done"."""
from datetime import date

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from fhg import schedule
from fhg.api import Settings, create_app
from fhg.insights import generate_insights
from fhg.models import Condition, FamilyMember, HealthProfile, Observation, Relationship, Sex

TODAY = date(2026, 12, 20)


def profile(**kw):
    father = FamilyMember(relationship=Relationship.FATHER, conditions=[
        Condition(name="colon cancer", category="colorectal_cancer", onset_age=48),
        Condition(name="heart attack", category="coronary_artery_disease", onset_age=50)])
    mother = FamilyMember(relationship=Relationship.MOTHER, conditions=[
        Condition(name="type 2 diabetes", category="type_2_diabetes")])
    return HealthProfile(**({"sex": Sex.MALE, "birth_date": date(1990, 3, 10), "family": [father, mother]} | kw))


def items(p, bookings=(), marked=None, today=TODAY):
    return {c["id"]: c for c in schedule.build(p, generate_insights(p).insights, bookings, marked or {}, today)}


def test_start_ages_become_dates():
    s = items(profile())
    assert s["colonoscopy"]["status"] == "upcoming" and s["colonoscopy"]["start_age"] == 38
    assert s["colonoscopy"]["due_on"] == "2028-03-10"                     # 10 years before the father's diagnosis
    assert s["lipoprotein_a"]["status"] == "due" and s["genetic_counseling"]["status"] == "due"
    assert "psa" not in s                                                 # no prostate cancer in the family
    # Already past the start age, never done: due now.
    assert items(profile(birth_date=date(1980, 1, 1)))["colonoscopy"]["status"] == "due"
    assert items(profile(birth_date=None))["colonoscopy"]["status"] == "needs_birth_date"


def test_last_done_from_results_bookings_or_the_person():
    p = profile(observations=[
        Observation(code="hba1c", value=6.0, unit="%", effective_date=date(2026, 1, 5)),
        Observation(code="ldl_cholesterol", value=130, unit="mg/dL", effective_date=date(2020, 6, 1)),
        Observation(code="lipoprotein_a", value=20, unit="mg/dL", effective_date=date(2025, 2, 1))])
    s = items(p)
    assert s["blood_sugar"]["every_months"] == 12                         # prediabetes range: yearly
    assert (s["blood_sugar"]["status"], s["blood_sugar"]["due_on"]) == ("upcoming", "2027-01-05")
    assert s["blood_sugar"]["last_done_how"] == "a lab result in your record"
    assert (s["lipid_profile"]["status"], s["lipid_profile"]["due_on"]) == ("overdue", "2025-06-01")
    assert s["lipoprotein_a"]["status"] == "done"                         # once in a lifetime
    booked = [{"status": "completed", "tests": ["genetic_counseling"], "updated_at": "2026-11-02T10:00:00+00:00"}]
    assert items(p, booked)["genetic_counseling"]["status"] == "done"
    s = items(p, marked={"lipid_profile": date(2026, 12, 1)})
    assert (s["lipid_profile"]["status"], s["lipid_profile"]["last_done_how"]) == ("upcoming", "you marked it done")
    order = [c["status"] for c in schedule.build(p, generate_insights(p).insights, [], {}, TODAY)]
    assert order == sorted(order, key=schedule.STATUS_ORDER.get)          # most urgent first


def test_reminders_only_for_repeats_and_start_ages():
    p = profile(birth_date=date(1980, 1, 1), observations=[
        Observation(code="ldl_cholesterol", value=130, unit="mg/dL", effective_date=date(2020, 6, 1))])
    due = {c["id"] for c in schedule.reminders_due(list(items(p).values()), TODAY)}
    # The overdue repeat and the reached start age; never-done tests are left to the booking reminders.
    assert due == {"colonoscopy", "lipid_profile"}


def test_api_and_daily_reminder(tmp_path):
    api = TestClient(create_app(Settings(db_path=str(tmp_path / "s.db"), encryption_key=Fernet.generate_key().decode(),
                                         admin_key="k"), push_in_background=False))
    h = {"Authorization": f"Bearer {api.post('/v1/users').json()['token']}"}
    api.put("/v1/profile/demographics", headers=h, json={"birth_date": "1980-01-01", "sex": "male"})
    api.post("/v1/ingest/text", headers=h, json={"text": "My father had colon cancer at 48."})
    s = {c["id"]: c for c in api.get("/v1/schedule", headers=h).json()}
    assert s["colonoscopy"]["status"] == "due"
    assert {c["id"]: c for c in api.get("/v1/schedule?lang=mr", headers=h).json()}["colonoscopy"]["title"] == "कोलोनोस्कोपी"

    api.post("/admin/tasks/reminders", headers={"X-Admin-Key": "k"})
    api.post("/admin/tasks/reminders", headers={"X-Admin-Key": "k"})
    notes = [n["message"] for n in api.get("/v1/notifications", headers=h).json() if "Colonoscopy" in n["message"]]
    assert len(notes) == 1                                                # once, not every day

    assert api.put("/v1/schedule/colonoscopy/done", headers=h, json={"done_on": "2099-01-01"}).status_code == 422
    assert api.put("/v1/schedule/nonsense/done", headers=h, json={}).status_code == 404
    s = {c["id"]: c for c in api.put("/v1/schedule/colonoscopy/done", headers=h, json={"done_on": "2026-11-01"}).json()}
    assert (s["colonoscopy"]["status"], s["colonoscopy"]["due_on"]) == ("upcoming", "2031-11-01")
    s = {c["id"]: c for c in api.put("/v1/schedule/colonoscopy/done", headers=h, json={"forget": True}).json()}
    assert s["colonoscopy"]["status"] == "due"
    other = {"Authorization": f"Bearer {api.post('/v1/users').json()['token']}"}
    assert api.get("/v1/schedule", headers=other).json() == []           # nothing for someone without such items
