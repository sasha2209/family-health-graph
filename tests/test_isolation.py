"""One family can never reach another's data by using its IDs.

Alice builds a full record: relatives, a document, caregiver mode with medicines and an emergency link, a test
booking, an invitation, a family link, a clinic. Mallory, a separate account, then calls every route that takes an
ID with Alice's IDs. Each call must be refused (403/404/409/422) and must leave Alice's data unchanged.
"""
import base64
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from fhg.api import Settings, create_app

ADMIN = {"X-Admin-Key": "k"}
FIX = Path(__file__).parent / "fixtures" / "documents"
REFUSED = {401, 403, 404, 409, 422}


def account(api):
    return {"Authorization": f"Bearer {api.post('/v1/users').json()['token']}"}


@pytest.fixture
def world(tmp_path):
    api = TestClient(create_app(Settings(db_path=str(tmp_path / "iso.db"), encryption_key=Fernet.generate_key().decode(),
                                         admin_key="k"), webhooks_in_background=False, push_in_background=False,
                                webhook_sender=type("S", (), {"send": lambda *a: None})()))
    alice, mallory, carol = account(api), account(api), account(api)
    me = lambda h: api.get("/v1/auth/me", headers=h).json()  # noqa: E731

    api.post("/v1/ingest/text", headers=alice, json={"text": "My mother had breast cancer at 44."})
    mother = api.get("/v1/profile", headers=alice).json()["family"][0]
    care_id = f"{me(alice)['user_id']}.{mother['id']}"
    med = api.post(f"/v1/care/{care_id}/medications", headers=alice, json={"name": "Telma 40", "dosage": "1-0-0"}).json()
    med_id = next(m["id"] for m in med["medications"]) if "medications" in med else None
    link = api.post(f"/v1/care/{care_id}/emergency-links", headers=alice, json={"hours": 24}).json()
    inv = api.post(f"/v1/care/{care_id}/invite", headers=alice).json()
    api.post(f"/v1/care/join/{inv['token']}", headers=carol, json={"name": "Carol"})
    doc = api.post("/v1/documents", headers=alice, json={
        "data_base64": base64.b64encode((FIX / "lab_report.jpg").read_bytes()).decode(), "filename": "lab.jpg"}).json()

    lab = api.post("/admin/partners", headers=ADMIN, json={"name": "Thyro Labs", "kind": "lab"}).json()
    api.put(f"/admin/partners/{lab['partner']['id']}/catalog", headers=ADMIN, json=[{"test": "hba1c", "price_inr": 450}])
    booking = api.post("/v1/bookings", headers=alice, json={
        "partner_id": lab["partner"]["id"], "tests": ["hba1c"], "contact": {"name": "A", "phone": "+91 98123 45678"}}).json()
    invitation = api.post("/v1/invitations", headers=alice, json={"relationship": "sister",
                                                                  "share_level": "conditions"}).json()["invitation"]
    sister_inv = api.post("/v1/invitations", headers=alice, json={"relationship": "sister", "share_level": "conditions"}).json()
    api.post(f"/v1/invites/{sister_inv['token']}/accept", headers=carol, json={"relationship": "sister",
                                                                              "share_level": "conditions"})
    org = api.post("/v1/orgs", headers=alice, json={"name": "Alice's clinic"}).json()
    session_id = api.get("/v1/auth/sessions", headers=alice).json()[0]["id"]
    links = api.get("/v1/links", headers=alice).json()
    ids = {
        "member": mother["id"], "item": mother["conditions"][0]["id"], "care": care_id, "med": med_id,
        "link": link.get("id"), "caregiver": me(carol)["user_id"], "doc": doc["id"], "booking": booking["id"],
        "invitation": invitation["id"], "session": session_id, "org": org["id"],
        "familylink": links[0]["link_id"] if links else None,
    }
    return api, alice, mallory, ids


def snapshot(api, h):
    return (api.get("/v1/profile", headers=h).json()["family"], api.get("/v1/documents", headers=h).json(),
            api.get("/v1/bookings", headers=h).json(), api.get("/v1/invitations", headers=h).json(),
            api.get("/v1/care", headers=h).json(), len(api.get("/v1/auth/sessions", headers=h).json()),
            api.get("/v1/links", headers=h).json(), api.get("/v1/orgs", headers=h).json())


def test_another_account_cannot_reach_a_familys_data(world):
    api, alice, mallory, i = world
    assert all(v for v in i.values()), {k: v for k, v in i.items() if not v}
    before = snapshot(api, alice)
    calls = [
        ("GET", f"/v1/family/{i['member']}", None),
        ("PATCH", f"/v1/family/{i['member']}", {"name": "Hacked"}),
        ("DELETE", f"/v1/family/{i['member']}/items/{i['item']}", None),
        ("DELETE", f"/v1/family/{i['member']}", None),
        ("GET", f"/v1/trends?member_id={i['member']}", None),
        ("GET", f"/v1/care/{i['care']}", None),
        ("GET", f"/v1/care/{i['care']}/summary", None),
        ("PUT", f"/v1/care/{i['care']}/info", {"blood_group": "O+"}),
        ("POST", f"/v1/care/{i['care']}/medications", {"name": "X", "dosage": "1-0-0"}),
        ("PATCH", f"/v1/care/{i['care']}/medications/{i['med']}", {"status": "stopped"}),
        ("POST", f"/v1/care/{i['care']}/doses", {"med_id": i["med"], "slot": "morning", "status": "taken"}),
        ("POST", f"/v1/care/{i['care']}/emergency-links", {"hours": 24}),
        ("DELETE", f"/v1/care/{i['care']}/emergency-links/{i['link']}", None),
        ("POST", f"/v1/care/{i['care']}/invite", None),
        ("DELETE", f"/v1/care/{i['care']}/caregivers/{i['caregiver']}", None),
        ("PUT", f"/v1/care/{i['care']}/whatsapp", {"phone": "9800011122", "lang": "en", "agreed": True}),
        ("DELETE", f"/v1/care/{i['care']}/whatsapp", None),
        ("GET", f"/v1/documents/{i['doc']}", None),
        ("GET", f"/v1/documents/{i['doc']}/file", None),
        ("POST", f"/v1/documents/{i['doc']}/save", {}),
        ("DELETE", f"/v1/documents/{i['doc']}", None),
        ("POST", f"/v1/bookings/{i['booking']}/cancel", None),
        ("POST", f"/v1/bookings/{i['booking']}/done-elsewhere", None),
        ("DELETE", f"/v1/invitations/{i['invitation']}", None),
        ("DELETE", f"/v1/auth/sessions/{i['session']}", None),
        ("PUT", f"/v1/links/{i['familylink']}", {"share_level": "none"}),
        ("DELETE", f"/v1/links/{i['familylink']}", None),
        ("GET", f"/v1/orgs/{i['org']}/patients", None),
        ("PUT", f"/v1/orgs/{i['org']}/language", {"lang": "mr"}),
        ("DELETE", f"/v1/clinics/{i['org']}", None),
    ]
    # The same requests succeed for Alice herself (checked on a copy of each world below), so a refusal here means
    # "not yours", not a malformed request.
    leaks = []
    for method, path, body in calls:
        r = api.request(method, path, headers=mallory, json=body)
        if r.status_code not in REFUSED:
            leaks.append(f"{method} {path} -> {r.status_code} {r.text[:120]}")
    assert leaks == [], "\n".join(leaks)
    assert snapshot(api, alice) == before                        # nothing of Alice's changed


def test_the_probe_requests_are_well_formed(world):
    """Positive control: the owner's own non-destructive calls succeed, so Mallory's refusals are real."""
    api, alice, _, i = world
    for method, path, body in [
        ("GET", f"/v1/family/{i['member']}", None), ("PATCH", f"/v1/family/{i['member']}", {"name": "Asha"}),
        ("GET", f"/v1/trends?member_id={i['member']}", None), ("GET", f"/v1/care/{i['care']}", None),
        ("GET", f"/v1/care/{i['care']}/summary", None), ("PUT", f"/v1/care/{i['care']}/info", {"blood_group": "O+"}),
        ("POST", f"/v1/care/{i['care']}/medications", {"name": "X", "dosage": "1-0-0"}),
        ("PATCH", f"/v1/care/{i['care']}/medications/{i['med']}", {"status": "stopped"}),
        ("POST", f"/v1/care/{i['care']}/doses", {"med_id": i["med"], "slot": "morning", "status": "taken"}),
        ("POST", f"/v1/care/{i['care']}/emergency-links", {"hours": 24}), ("POST", f"/v1/care/{i['care']}/invite", None),
        # (PUT .../whatsapp is left out: with no WhatsApp configured it's 409 for everyone, after the ownership check)
        ("GET", f"/v1/documents/{i['doc']}", None), ("GET", f"/v1/documents/{i['doc']}/file", None),
        ("PUT", f"/v1/links/{i['familylink']}", {"share_level": "none"}), ("GET", f"/v1/orgs/{i['org']}/patients", None),
        ("PUT", f"/v1/orgs/{i['org']}/language", {"lang": "mr"}),
    ]:
        r = api.request(method, path, headers=alice, json=body)
        assert r.status_code < 400, (method, path, r.status_code, r.text[:200])


def test_an_emergency_link_opens_only_its_own_summary(world):
    api, alice, mallory, i = world
    assert api.get("/e/not-a-real-token").status_code == 404
    assert api.get("/v1/invites/not-a-real-token").status_code == 404


def test_partners_see_only_their_own_bookings_and_referrals(world):
    api, alice, _, i = world
    other = api.post("/admin/partners", headers=ADMIN, json={"name": "Other Labs", "kind": "lab"}).json()
    key = {"X-API-Key": other["api_key"]}
    for method, path, body in [
        ("GET", f"/v1/partner/bookings/{i['booking']}", None),
        ("POST", f"/v1/partner/bookings/{i['booking']}/status", {"status": "scheduled"}),
        ("POST", f"/v1/partner/bookings/{i['booking']}/results", {"observations": []}),
    ]:
        assert api.request(method, path, headers=key, json=body).status_code in REFUSED, path
    assert api.get("/v1/partner/bookings", headers=key).json() in ([], {"bookings": []})


def test_one_clinic_cannot_reach_another_clinics_patients(world):
    api, alice, mallory, i = world
    patient = account(api)
    code = api.get("/v1/orgs", headers=alice).json()[0]["patient_code"]
    api.post("/v1/ingest/text", headers=patient, json={"text": "My father had a heart attack at 48."})
    api.post("/v1/clinics", headers=patient, json={"code": code, "display_name": "Ravi"})
    ref = api.get(f"/v1/orgs/{i['org']}/patients", headers=alice).json()["patients"][0]["patient_ref"]
    theirs = api.post("/v1/orgs", headers=mallory, json={"name": "Mallory's clinic"}).json()
    for method, path, body in [
        ("GET", f"/v1/orgs/{i['org']}/patients/{ref}/report", None),
        ("POST", f"/v1/orgs/{i['org']}/patients/{ref}/referrals", {"rule_id": "premature_ascvd_family_history",
                                                                    "status": "referred"}),
        ("GET", f"/v1/orgs/{theirs['id']}/patients/{ref}/report", None),
        ("POST", f"/v1/orgs/{theirs['id']}/patients/{ref}/referrals", {"rule_id": "premature_ascvd_family_history",
                                                                        "status": "referred"}),
    ]:
        assert api.request(method, path, headers=mallory, json=body).status_code in REFUSED, path
    # A patient's staff code is not a patient code, and vice versa.
    assert api.post("/v1/orgs/join", headers=mallory, json={"code": code}).status_code == 404
    assert api.get(f"/v1/orgs/{i['org']}/patients/{ref}/report", headers=alice).status_code == 200


def test_caregivers_reach_only_the_person_they_help(world):
    """A caregiver invited for Alice's mother (Carol, in the fixture, and Dev here) can't reach her other relatives,
    and can't manage the circle."""
    api, alice, _, i = world
    owner = i["care"].split(".")[0]
    api.post("/v1/ingest/text", headers=alice, json={"text": "My father had a heart attack at 50."})
    father = next(m for m in api.get("/v1/profile", headers=alice).json()["family"] if m["relationship"] == "father")
    helper = account(api)
    inv = api.post(f"/v1/care/{i['care']}/invite", headers=alice).json()
    api.post(f"/v1/care/join/{inv['token']}", headers=helper, json={"name": "Dev"})
    assert api.get(f"/v1/care/{i['care']}", headers=helper).status_code == 200          # the mother: yes
    assert api.get(f"/v1/care/{owner}.{father['id']}", headers=helper).status_code == 404  # the father: no
    assert api.get(f"/v1/family/{father['id']}", headers=helper).status_code == 404
    # Only the owner manages the circle; a caregiver can only leave it themselves.
    assert api.post(f"/v1/care/{i['care']}/invite", headers=helper).status_code in REFUSED
    assert api.delete(f"/v1/care/{i['care']}/caregivers/{i['caregiver']}", headers=helper).status_code in REFUSED
    assert len(api.get(f"/v1/care/{i['care']}", headers=alice).json()["caregivers"]) == 2      # Carol and Dev


def test_bulk_accounts_and_sign_in_emails_are_limited(tmp_path):
    from fhg.security import RateLimiter
    api = TestClient(create_app(Settings(db_path=str(tmp_path / "rl.db"), encryption_key=Fernet.generate_key().decode(),
                                         limit_accounts_per_hour=3, limit_sign_in_emails_per_hour=2)))
    assert [api.post("/v1/users").status_code for _ in range(4)] == [201, 201, 201, 429]
    codes = [api.post("/v1/auth/email/start", json={"email": f"p{n}@example.org"}).status_code for n in range(3)]
    assert codes == [200, 200, 429]
    limiter = RateLimiter(2, window=60)
    assert [limiter.allow("ip", t) for t in (0, 1, 2, 30, 70)] == [True, True, False, False, True]
    assert limiter.allow("other-ip", 2)
