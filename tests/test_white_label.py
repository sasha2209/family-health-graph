"""White label: a lab's own join link and look, its tests first, and a dashboard of what the app brings it."""
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from fhg import white_label
from fhg.api import Settings, create_app
from tests.test_bookings import ADMIN, CONTACT, Hooks, at_risk_user, book, lab

BRAND = {"slug": "krsnaa-pune", "display_name": "Krsnaa Diagnostics", "color": "#1f4e8c",
         "logo_url": "https://cdn.example.com/logo.png", "tagline": "Your family's tests, in one place",
         "support_phone": "+91 20 1234 5678"}


@pytest.fixture
def api(tmp_path):
    return TestClient(create_app(Settings(db_path=str(tmp_path / "w.db"), encryption_key=Fernet.generate_key().decode(),
                                          admin_key="admin-secret"), webhook_sender=Hooks(), webhooks_in_background=False))


def branded_lab(api, brand=BRAND):
    pid, key = lab(api, "Krsnaa", [{"test": "hba1c", "price_inr": 500}, {"test": "fasting_glucose", "price_inr": 150}])
    r = api.put(f"/admin/partners/{pid}/brand", headers=ADMIN, json=brand)
    assert r.status_code == 200, r.text
    return pid, key, r.json()


def test_brand_set_up_and_public(api):
    pid, _, out = branded_lab(api)
    assert out["join_url"].endswith("/p/krsnaa-pune") and out["color"] == "#1F4E8C"
    public = api.get("/v1/public/partners/KRSNAA-PUNE").json()
    assert public == {"slug": "krsnaa-pune", "display_name": "Krsnaa Diagnostics", "color": "#1F4E8C",
                      "logo_url": "https://cdn.example.com/logo.png", "tagline": "Your family's tests, in one place",
                      "support_phone": "+91 20 1234 5678", "kind": "lab"}
    r = api.get("/p/krsnaa-pune", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/app/with/krsnaa-pune"
    assert api.get("/p/krsnaa-pune/qr.svg").headers["content-type"] == "image/svg+xml"
    assert api.get("/p/nobody").status_code == 404

    # Turned off: the link stops working.
    api.post(f"/admin/partners/{pid}/deactivate", headers=ADMIN)
    assert api.get("/v1/public/partners/krsnaa-pune").status_code == 404


@pytest.mark.parametrize("change,problem", [
    ({"slug": "Bad Slug"}, "link name"), ({"slug": "admin"}, "link name"), ({"color": "blue"}, "hex colour"),
    ({"color": "#FFD966"}, "too light"), ({"logo_url": "http://x.example/logo.png"}, "https"),
])
def test_bad_brand_is_explained(api, change, problem):
    pid, _ = lab(api, "Some Lab", [])
    r = api.put(f"/admin/partners/{pid}/brand", headers=ADMIN, json=BRAND | change)
    assert r.status_code == 422 and problem in r.text


def test_link_name_is_unique(api):
    branded_lab(api)
    other, _ = lab(api, "Other Lab", [])
    assert api.put(f"/admin/partners/{other}/brand", headers=ADMIN, json=BRAND).status_code == 409


def test_join_shows_partner_and_lists_its_tests_first(api):
    pid, _, _ = branded_lab(api)
    lab(api, "Cheaper Diagnostics", [{"test": "hba1c", "price_inr": 299}])
    h = at_risk_user(api)
    assert api.get("/v1/me/partner", headers=h).json() is None
    offers = lambda: next(t for t in api.get("/v1/insights/diabetes_risk/tests", headers=h).json()["tests"]
                          if t["test"] == "hba1c")["offers"]
    assert [o["partner_name"] for o in offers()] == ["Cheaper Diagnostics", "Krsnaa"]   # cheapest first

    r = api.post("/v1/me/partner", headers=h, json={"slug": "krsnaa-pune"}).json()
    assert r["joined"] and r["partner"]["display_name"] == "Krsnaa Diagnostics"
    assert api.get("/v1/me/partner", headers=h).json()["slug"] == "krsnaa-pune"
    assert [o["partner_name"] for o in offers()] == ["Krsnaa", "Cheaper Diagnostics"]    # their lab first

    # A second partner's link doesn't switch them.
    other, _ = lab(api, "Second Lab", [])
    api.put(f"/admin/partners/{other}/brand", headers=ADMIN, json=BRAND | {"slug": "second", "display_name": "Second"})
    r = api.post("/v1/me/partner", headers=h, json={"slug": "second"}).json()
    assert not r["joined"] and r["partner"]["slug"] == "krsnaa-pune"

    # They can remove the branding.
    assert api.delete("/v1/me/partner", headers=h).status_code == 204
    assert api.get("/v1/me/partner", headers=h).json() is None
    assert [o["partner_name"] for o in offers()] == ["Cheaper Diagnostics", "Krsnaa"]


def test_joining_shares_nothing_with_the_partner(api):
    _, key, _ = branded_lab(api)
    h = at_risk_user(api)
    api.post("/v1/me/partner", headers=h, json={"slug": "krsnaa-pune"})
    assert api.get("/v1/partner/bookings", headers=key).json() == []
    d = api.get("/v1/partner/dashboard", headers=key).json()
    assert d["customers"]["joined"] == 1
    text = str(d)
    assert "Priya" not in text and "diabetes" not in text.lower()


def test_dashboard_counts_the_business_and_hides_small_numbers(api):
    pid, key, _ = branded_lab(api)
    people = [at_risk_user(api) for _ in range(6)]
    for h in people:
        api.post("/v1/me/partner", headers=h, json={"slug": "krsnaa-pune"})
    outsider = at_risk_user(api)                                   # books with them, didn't join via the link

    b1 = book(api, people[0], pid)
    b2 = book(api, people[0], pid, tests=("fasting_glucose",))
    b3 = book(api, outsider, pid)
    for b in (b1, b2):
        api.post(f"/v1/partner/bookings/{b['id']}/status", headers=key, json={"status": "scheduled"})
        api.post(f"/v1/partner/bookings/{b['id']}/status", headers=key, json={"status": "completed"})

    d = api.get("/v1/partner/dashboard", headers=key).json()
    assert d["join_link"] == "/p/krsnaa-pune"
    assert d["customers"]["joined"] == 6 and d["customers"]["joined_last_30_days"] == 6
    assert d["customers"]["added_family_history"] == 6
    bk = d["bookings"]
    assert bk["total"] == 3 and bk["from_people_who_joined_through_you"] == 2 and bk["completed"] == 2
    assert bk["completed_value_inr"] == 650 and bk["repeat_customers"] == 1
    assert bk["prompted_by_a_check_up_or_finding"] == 3 and bk["by_status"] == {"completed": 2, "requested": 1}
    od = d["open_demand"]
    assert od["people_due"] == 5 and od["by_check"] == {"blood_sugar": 5}   # the one tested is no longer due

    # Another lab sees none of this.
    _, other_key = lab(api, "Other", [])
    o = api.get("/v1/partner/dashboard", headers=other_key).json()
    assert o["customers"]["joined"] == 0 and o["bookings"]["total"] == 0 and o["join_link"] is None


def test_small_counts_are_hidden():
    d = white_label.dashboard([{"user_id": "a", "joined_at": None}], [], lambda u: ["blood_sugar"], lambda u: True)
    assert d["customers"]["added_family_history"] == "<5"
    assert d["open_demand"] == d["open_demand"] | {"people_due": "<5", "by_check": {"blood_sugar": "<5"}}
    assert d["customers"]["joined"] == 1      # how many joined is the partner's own number


def test_contrast():
    assert white_label.contrast_with_white("#000000") == pytest.approx(21)
    assert white_label.contrast_with_white("#FFFFFF") == pytest.approx(1)
