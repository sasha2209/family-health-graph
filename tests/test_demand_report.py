"""Demand report: who is due for what, by area, with value and conversion; counts only, small numbers hidden."""
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from fhg import demand
from fhg.api import Settings, create_app
from tests.test_bookings import ADMIN, Hooks, at_risk_user, book, lab

NOW = datetime(2026, 12, 20, tzinfo=timezone.utc)


@pytest.fixture
def api(tmp_path):
    return TestClient(create_app(Settings(db_path=str(tmp_path / "d.db"), encryption_key=Fernet.generate_key().decode(),
                                          admin_key="admin-secret"), webhook_sender=Hooks(), webhooks_in_background=False))


def fam(pin, checks, bookings=(), history=True, linked=False):
    return {"user_id": pin, "pincode": pin, "has_family_history": history, "linked_relative": linked,
            "checkups": [{"id": c, "status": s} for c, s in checks], "bookings": list(bookings)}


def test_counts_value_conversion_and_hiding():
    recent = (NOW - timedelta(days=10)).isoformat()
    old = (NOW - timedelta(days=200)).isoformat()
    families = ([fam("411001", [("blood_sugar", "due")]) for _ in range(6)]
                + [fam("411038", [("blood_sugar", "overdue"), ("lipid_profile", "due")],
                       [{"status": "completed", "rule_id": "diabetes_risk", "created_at": recent},
                        {"status": "completed", "rule_id": None, "created_at": old}])]
                + [fam(None, [("colonoscopy", "needs_birth_date")], history=False)])
    r = demand.report(families, {"hba1c": 450, "fasting_glucose": 150, "lipid_profile": 600}, NOW)

    assert r["families"] == {"total": 8, "added_family_history": 7, "linked_a_relative": 0}
    d = r["demand"]
    assert d["families_due_for_a_check_up"] == 7 and d["per_100_families"] == 87.5
    sugar = d["by_check"][0]
    assert sugar["check"] == "blood_sugar" and sugar["people_due"] == 7 and sugar["of_them_overdue"] == "<5"
    assert sugar["typical_price_inr"] == 150 and sugar["estimated_value_inr"] == 1050    # cheapest answering test
    lipid = d["by_check"][1]
    assert lipid["people_due"] == "<5" and lipid["estimated_value_inr"] is None          # too few to show a value
    assert d["estimated_value_inr"] == 1650

    c = r["conversion"]
    assert c["families_with_a_check_up_called_for"] == 7        # "needs birth date" doesn't count
    assert c["booked_a_test_from_the_app_in_window"] == "<5" and c["booking_rate_percent"] == 14.3
    assert c["families_with_2_or_more_completed_tests"] == "<5"

    assert r["by_area"][0] == {"area": "411001", "families": 6, "people_due": 6, "top_checks": {"blood_sugar": 6}}
    other = r["by_area"][1]
    assert other["area"] == "Other areas" and other["families"] == "<5"                 # small areas grouped


def test_area_filter_and_small_totals():
    r = demand.report([fam("411001", [("blood_sugar", "due")]), fam("560001", [("blood_sugar", "due")])], {}, NOW,
                      area_prefix="411")
    assert r["families"]["total"] == "<5" and r["demand"]["per_100_families"] is None
    assert r["demand"]["estimated_value_inr"] is None


def test_admin_report_end_to_end(api):
    pid, _ = lab(api, "Pune Labs", [{"test": "hba1c", "price_inr": 500}, {"test": "fasting_glucose", "price_inr": 200}])
    people = [at_risk_user(api) for _ in range(6)]
    for h in people:
        assert api.put("/v1/me/area", headers=h, json={"pincode": "411001"}).json() == {"pincode": "411001"}
    assert api.get("/v1/me/area", headers=people[0]).json() == {"pincode": "411001"}
    assert api.put("/v1/me/area", headers=people[0], json={"pincode": "12345"}).status_code == 422
    book(api, people[0], pid)

    r = api.get("/admin/demand-report", headers=ADMIN).json()
    assert r["families"]["total"] == 6
    assert r["demand"]["by_check"][0]["check"] == "blood_sugar"
    assert r["demand"]["by_check"][0]["typical_price_inr"] == 200
    assert r["by_area"][0]["area"] == "411001" and r["by_area"][0]["families"] == 6
    assert r["conversion"]["booked_a_test_from_the_app_in_window"] == "<5"
    assert "Priya" not in str(r)                                                  # no contact details, no names

    csv_ = api.get("/admin/demand-report?format=csv", headers=ADMIN)
    assert csv_.headers["content-type"].startswith("text/csv") and "due by check" in csv_.text
    html = api.get("/admin/demand-report?format=html&area=411", headers=ADMIN)
    assert "families due for a check-up" in html.text and "PIN codes starting 411" in html.text
    assert api.get("/admin/demand-report").status_code in (401, 403)


def test_area_falls_back_to_booking_pincode(api):
    pid, _ = lab(api, "Pune Labs", [{"test": "hba1c", "price_inr": 500}])
    h = at_risk_user(api)
    book(api, h, pid)                                     # CONTACT has pincode 411001
    r = api.get("/admin/demand-report?area=411", headers=ADMIN).json()
    assert r["families"]["total"] == "<5"                 # counted in Pune via the booking's PIN code
    assert api.get("/admin/demand-report?area=560", headers=ADMIN).json()["families"]["total"] == 0
