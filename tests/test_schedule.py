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


def test_monitoring_checks_for_a_parent():
    mother = FamilyMember(relationship=Relationship.MOTHER, conditions=[
        Condition(name="type 2 diabetes", category="type_2_diabetes"),
        Condition(name="high BP", category="hypertension")], observations=[
        Observation(code="hba1c", value=7.4, unit="%", effective_date=date(2026, 11, 1)),
        Observation(code="creatinine", value=1.0, unit="mg/dL", effective_date=date(2025, 6, 1))])
    s = {c["id"]: c for c in schedule.build_for_member(mother, {}, TODAY)}
    assert set(s) == {"hba1c", "kidney", "urine_albumin", "eye", "lipids"}
    assert (s["hba1c"]["status"], s["hba1c"]["due_on"]) == ("upcoming", "2027-02-01")      # every 3 months
    assert s["kidney"]["status"] == "overdue" and s["kidney"]["last_done_how"] == "a lab result in their record"
    assert s["eye"]["status"] == "due"
    s = {c["id"]: c for c in schedule.build_for_member(
        mother, {schedule.member_key(mother.id, "eye"): date(2026, 10, 1)}, TODAY)}
    assert (s["eye"]["status"], s["eye"]["due_on"]) == ("upcoming", "2027-10-01")
    father = FamilyMember(relationship=Relationship.FATHER, conditions=[Condition(name="asthma")])
    assert schedule.build_for_member(father, {}, TODAY) == []


def test_care_circle_sees_and_marks_a_parents_checkups(tmp_path):
    api = TestClient(create_app(Settings(db_path=str(tmp_path / "c.db"), encryption_key=Fernet.generate_key().decode(),
                                         admin_key="k"), push_in_background=False))
    account = lambda: {"Authorization": f"Bearer {api.post('/v1/users').json()['token']}"}  # noqa: E731
    me, sib, stranger = account(), account(), account()
    api.post("/v1/ingest/text", headers=me, json={"text": "My mother has type 2 diabetes."})
    uid = api.get("/v1/auth/me", headers=me).json()["user_id"]
    cid = f"{uid}.{api.get('/v1/profile', headers=me).json()['family'][0]['id']}"
    api.post(f"/v1/care/{cid}/medications", headers=me, json={"name": "Glycomet 500", "dosage": "1-0-1"})
    inv = api.post(f"/v1/care/{cid}/invite", headers=me).json()
    api.post(f"/v1/care/join/{inv['token']}", headers=sib, json={"name": "Rahul"})

    checks = {c["id"]: c for c in api.get(f"/v1/care/{cid}", headers=sib).json()["checkups"]}
    assert checks["hba1c"]["status"] == "due"
    out = api.put(f"/v1/care/{cid}/checkups/eye/done", headers=sib, json={"done_on": "2026-12-01"}).json()
    assert next(c for c in out["checkups"] if c["id"] == "eye")["status"] == "upcoming"
    assert api.put(f"/v1/care/{cid}/checkups/eye/done", headers=stranger, json={}).status_code == 404
    assert api.put(f"/v1/care/{cid}/checkups/nonsense/done", headers=me, json={}).status_code == 404

    api.post("/admin/tasks/reminders", headers={"X-Admin-Key": "k"})
    api.post("/admin/tasks/reminders", headers={"X-Admin-Key": "k"})
    for h in (me, sib):                                                   # the whole circle, once per check
        notes = [n["message"] for n in api.get("/v1/notifications", headers=h).json() if "check-up is due" in n["message"] and "HbA1c" in n["message"]]
        assert len(notes) == 1, notes
    assert not any("Eye check" in n["message"] for n in api.get("/v1/notifications", headers=me).json())


def test_checkup_names_follow_the_apps_language(tmp_path):
    api = TestClient(create_app(Settings(db_path=str(tmp_path / "l.db"), encryption_key=Fernet.generate_key().decode())))
    h = {"Authorization": f"Bearer {api.post('/v1/users').json()['token']}"}
    api.post("/v1/ingest/text", headers=h, json={"text": "My mother has type 2 diabetes."})
    uid = api.get("/v1/auth/me", headers=h).json()["user_id"]
    cid = f"{uid}.{api.get('/v1/profile', headers=h).json()['family'][0]['id']}"
    api.post(f"/v1/care/{cid}/medications", headers=h, json={"name": "Glycomet 500", "dosage": "1-0-1"})
    title = lambda r: next(c["title"] for c in r.json()["checkups"] if c["id"] == "eye")  # noqa: E731
    assert title(api.get(f"/v1/care/{cid}", headers=h)) == "Eye check for diabetes (retina)"
    assert title(api.get(f"/v1/care/{cid}", headers=h | {"X-Lang": "mr"})) == "मधुमेहासाठी डोळ्यांची तपासणी (रेटिना)"
    assert title(api.get(f"/v1/care/{cid}", headers=h | {"X-Lang": "xx"})) == "Eye check for diabetes (retina)"


def test_clinic_recall_list_and_doctor_summary(tmp_path):
    api = TestClient(create_app(Settings(db_path=str(tmp_path / "r.db"), encryption_key=Fernet.generate_key().decode())))
    account = lambda: {"Authorization": f"Bearer {api.post('/v1/users').json()['token']}"}  # noqa: E731
    lead, other_clinic = account(), account()
    org = api.post("/v1/orgs", headers=lead, json={"name": "Kothrud Family Clinic"}).json()
    for name, text in (("Ravi Patil", "My father had colon cancer at 48."), ("Asha Rao", "My mother has asthma.")):
        h = account()
        api.put("/v1/profile/demographics", headers=h, json={"birth_date": "1975-01-01", "sex": "male"})
        api.post("/v1/ingest/text", headers=h, json={"text": text})
        api.post("/v1/clinics", headers=h, json={"code": org["patient_code"], "display_name": name})

    recall = api.get(f"/v1/orgs/{org['id']}/recall", headers=lead).json()
    assert {(r["display_name"], r["check"]) for r in recall} >= {("Ravi Patil", "colonoscopy")}
    assert not any(r["display_name"] == "Asha Rao" for r in recall)          # nothing due for her
    csv = api.get(f"/v1/orgs/{org['id']}/recall?format=csv", headers=lead)
    assert csv.headers["content-type"].startswith("text/csv") and "Ravi Patil,Colonoscopy,Due" in csv.text
    assert "colon cancer" not in csv.text                                    # name, check and date only
    assert api.get(f"/v1/orgs/{org['id']}/recall", headers=other_clinic).status_code == 404

    ref = next(r["patient_ref"] for r in recall if r["display_name"] == "Ravi Patil")
    html = api.get(f"/v1/orgs/{org['id']}/patients/{ref}/report", headers=lead).text
    assert "Check-up schedule" in html and "Colonoscopy" in html and "Due now" in html


def test_a_completed_clinic_referral_counts_as_done():
    p = profile()
    referrals = [{"rule_id": "lynch_criteria", "status": "completed", "updated_at": "2026-10-05T09:00:00+00:00"},
                 {"rule_id": "colorectal_family_history", "status": "scheduled", "updated_at": "2026-12-01T09:00:00+00:00"}]
    s = {c["id"]: c for c in schedule.build(p, generate_insights(p).insights, [], {}, TODAY, referrals=referrals)}
    assert s["genetic_counseling"]["status"] == "done"
    assert s["genetic_counseling"]["last_done_how"] == "your clinic completed the referral"
    assert s["colonoscopy"]["last_done"] is None                           # scheduled isn't done


def test_clinic_reminds_patients_from_the_recall_list(tmp_path):
    api = TestClient(create_app(Settings(db_path=str(tmp_path / "m.db"), encryption_key=Fernet.generate_key().decode()),
                                push_in_background=False))
    account = lambda: {"Authorization": f"Bearer {api.post('/v1/users').json()['token']}"}  # noqa: E731
    lead, patient, other = account(), account(), account()
    org = api.post("/v1/orgs", headers=lead, json={"name": "Kothrud Family Clinic"}).json()
    api.put("/v1/profile/language", headers=patient, json={"lang": "mr"})
    api.put("/v1/profile/demographics", headers=patient, json={"birth_date": "1975-01-01", "sex": "male"})
    api.post("/v1/ingest/text", headers=patient, json={"text": "My father had colon cancer at 48."})
    api.post("/v1/clinics", headers=patient, json={"code": org["patient_code"], "display_name": "Ravi Patil"})
    row = next(r for r in api.get(f"/v1/orgs/{org['id']}/recall", headers=lead).json() if r["check"] == "colonoscopy")
    assert row["last_reminded"] is None
    item = {"patient_ref": row["patient_ref"], "check": "colonoscopy"}

    out = api.post(f"/v1/orgs/{org['id']}/recall/remind", headers=lead,
                   json={"items": [item, {"patient_ref": row["patient_ref"], "check": "psa"},
                                   {"patient_ref": "nobody", "check": "colonoscopy"}]}).json()
    assert out["sent"] == 1 and {s["reason"] for s in out["skipped"]} == {"not_due", "not_connected"}
    note = api.get("/v1/notifications", headers=patient).json()[0]["message"]
    assert note.startswith("Kothrud Family Clinic आठवण करून देत आहे: कोलोनोस्कोपी")      # in the patient's language
    # Not again within 14 days; the recall list shows when.
    again = api.post(f"/v1/orgs/{org['id']}/recall/remind", headers=lead, json={"items": [item]}).json()
    assert again["sent"] == 0 and again["skipped"][0]["reason"] == "reminded_recently"
    assert next(r for r in api.get(f"/v1/orgs/{org['id']}/recall", headers=lead).json()
                if r["check"] == "colonoscopy")["last_reminded"]
    assert api.post(f"/v1/orgs/{org['id']}/recall/remind", headers=other, json={"items": [item]}).status_code == 404
    assert any(e["action"] == "clinic.sent_reminder" for e in api.get("/v1/audit", headers=patient).json())
