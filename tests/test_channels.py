"""Pilot channels: one join link per society, group or employer; families counted by where they came from."""
from tests.test_bookings import ADMIN, api, at_risk_user, book, hooks, lab  # noqa: F401  (fixtures)


def new_family(api, via=None, history=False):
    body = {"device": "test", **({"via": via} if via else {})}
    token = api.post("/v1/users", json=body).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    if history:
        api.post("/v1/me/family", headers=h, json={"relationship": "mother", "conditions": [{"name": "type 2 diabetes"}]})
    return h


def test_create_link_redirect_and_qr(api):
    r = api.post("/admin/channels", headers=ADMIN, json={"tag": "society-baner", "name": "Baner society", "kind": "society"})
    assert r.status_code == 201
    c = r.json()
    assert c["link"].endswith("/j/society-baner") and c["qr"].endswith("/j/society-baner/qr.svg") and c["families"] == 0
    assert api.post("/admin/channels", headers=ADMIN, json={"tag": "society-baner", "name": "Again"}).status_code == 409
    assert api.post("/admin/channels", headers=ADMIN, json={"tag": "Bad Tag!", "name": "X"}).status_code == 422
    assert api.post("/admin/channels", json={"tag": "x-y", "name": "No key"}).status_code in (401, 403)

    go = api.get("/j/society-baner", follow_redirects=False)
    assert go.status_code == 302 and go.headers["location"] == "/app/via/society-baner"
    assert api.get("/j/unknown-tag", follow_redirects=False).headers["location"] == "/app/"   # still opens the app
    assert api.get("/j/society-baner/qr.svg").headers["content-type"].startswith("image/svg")
    assert api.get("/j/unknown-tag/qr.svg").status_code == 404


def test_families_counted_by_channel(api):
    api.post("/admin/channels", headers=ADMIN, json={"tag": "society-baner", "name": "Baner society", "kind": "society"})
    api.post("/admin/channels", headers=ADMIN, json={"tag": "hr-acme", "name": "Acme wellness", "kind": "employer"})
    for _ in range(6):
        new_family(api, "society-baner")
    new_family(api, "hr-acme")
    new_family(api, "not-a-channel")              # an unknown tag is ignored, and sign-up still works
    new_family(api)
    pid, _ = lab(api, "Pune Labs", [{"test": "hba1c", "price_inr": 500}])
    h = at_risk_user(api)                          # no channel
    book(api, h, pid)

    listed = {c["tag"]: c["families"] for c in api.get("/admin/channels", headers=ADMIN).json()}
    assert listed == {"society-baner": 6, "hr-acme": 1}

    r = api.get("/admin/pilot-report", headers=ADMIN).json()
    rows = {c["channel"]: c for c in r["channels"]}
    assert rows["Baner society"]["families"] == 6 and rows["Acme wellness"]["families"] == 1
    assert rows["No channel link"]["families"] == 3 and rows["No channel link"]["booked_a_test"] == 1
    assert r["channels"][-1]["channel"] == "No channel link"          # untagged last

    csv_ = api.get("/admin/pilot-report?format=csv", headers=ADMIN).text
    assert "Channels,Baner society: Families,6" in csv_
    assert "Channels,Acme wellness: Families,<5" in csv_               # small counts hidden in what's shared


def test_delete_only_unused_links(api):
    api.post("/admin/channels", headers=ADMIN, json={"tag": "camp-jan", "name": "January camp", "kind": "event"})
    api.post("/admin/channels", headers=ADMIN, json={"tag": "unused", "name": "Unused"})
    new_family(api, "camp-jan")
    assert api.delete("/admin/channels/camp-jan", headers=ADMIN).status_code == 409
    assert api.delete("/admin/channels/unused", headers=ADMIN).status_code == 204
    assert api.delete("/admin/channels/unused", headers=ADMIN).status_code == 404


def test_first_channel_sticks(tmp_path):
    from cryptography.fernet import Fernet

    from fhg.storage import FieldCipher, Store
    store = Store(tmp_path / "c.db", FieldCipher(Fernet.generate_key()))
    store.create_channel("first", "First", "society")
    store.create_channel("second", "Second", "employer")
    uid, _ = store.create_user()
    store.set_user_channel(uid, "first")
    store.set_user_channel(uid, "second")          # e.g. opening another channel's link later
    assert store.user_channels()[uid] == "first"
    assert {c["tag"]: c["families"] for c in store.channels()} == {"first": 1, "second": 0}


def test_channel_after_email_style_sign_up(api):
    """Accounts made by a first email/Apple/Google sign-in record the channel afterwards, only while new."""
    api.post("/admin/channels", headers=ADMIN, json={"tag": "seniors-kothrud", "name": "Kothrud seniors", "kind": "seniors"})
    h = new_family(api)
    assert api.post("/v1/me/channel", headers=h, json={"via": "nope"}).json() == {"recorded": False}
    assert api.post("/v1/me/channel", headers=h, json={"via": "seniors-kothrud"}).json() == {"recorded": True}
    assert {c["tag"]: c["families"] for c in api.get("/admin/channels", headers=ADMIN).json()} == {"seniors-kothrud": 1}

    old = new_family(api)
    store = api.app.state.store
    uid = api.get("/v1/auth/me", headers=old).json()["user_id"]
    with store._lock, store._conn:
        store._conn.execute("UPDATE users SET created_at = '2020-01-01T00:00:00+00:00' WHERE id = ?", (uid,))
    assert api.post("/v1/me/channel", headers=old, json={"via": "seniors-kothrud"}).json() == {"recorded": False}
