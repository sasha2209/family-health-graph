"""The printable family health tree sheet: three languages, QR to a channel's join link."""
from fhg import sheet
from tests.test_bookings import ADMIN, api, hooks  # noqa: F401  (fixtures)


def test_every_language_has_every_string():
    keys = set(sheet.TEXT["en"])
    for lang in sheet.LANGS:
        assert set(sheet.TEXT[lang]) == keys, lang
        assert len(sheet.TEXT[lang]["means"]) == len(sheet.TEXT["en"]["means"])
        for k in (*sheet.PEOPLE, *sheet.CONDITIONS):
            assert sheet.TEXT[lang][k], (lang, k)


def test_sheet_page_with_and_without_a_channel(api):
    api.post("/admin/channels", headers=ADMIN, json={"tag": "society-baner", "name": "Baner society", "kind": "society"})
    r = api.get("/sheet?lang=mr&via=society-baner")
    assert r.status_code == 200 and "आमच्या कुटुंबाचा आरोग्य वृक्ष" in r.text
    assert "/j/society-baner" in r.text and "Baner society" in r.text and "<svg" in r.text
    assert "निदान नाही" in r.text                                  # "not a diagnosis"

    plain = api.get("/sheet?lang=en&via=no-such-channel").text  # unknown channel: plain app link, no label
    assert "/app/" in plain and "/j/" not in plain and "Our family’s health tree" in plain
    assert api.get("/sheet").status_code == 200                  # Marathi by default
    assert api.get("/sheet?lang=fr").status_code == 422
