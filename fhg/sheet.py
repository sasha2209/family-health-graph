"""The family health tree sheet: one printable A4 page in English, Hindi or Marathi.

A free handout for camps, society sessions and WhatsApp forwards: families fill in three generations on paper, see
which check-ups that can mean for them, and scan the QR code to keep it in the app (with reminders). The QR code can
carry a pilot channel's join link (/j/<tag>), so sign-ups from each handout are counted for that channel.

The "what it can mean" lines follow the app's own rules (fhg/insights/rules.py) and are worded as things to ask a
doctor about, never as a diagnosis. The Hindi and Marathi need a native speaker's review like the rest of the app
(docs/LANGUAGES.md).
"""
from __future__ import annotations

import io
from html import escape

import segno

LANGS = ("en", "hi", "mr")

# Rows: who; the app's relationship names, in the order families think about them.
PEOPLE = ("you", "father", "mother", "sibling", "sibling", "fathers_father", "fathers_mother", "mothers_father",
          "mothers_mother")
CONDITIONS = ("diabetes", "bp", "heart", "cancer", "other")

TEXT = {
    "en": {
        "title": "Our family’s health tree",
        "intro": "Fill this in together: parents, grandparents, brothers and sisters. It takes about 10 minutes. "
                 "Tick what each person has or had, and write the age it started if you know it.",
        "you": "You", "father": "Father", "mother": "Mother", "sibling": "Brother / sister",
        "fathers_father": "Father’s father", "fathers_mother": "Father’s mother",
        "mothers_father": "Mother’s father", "mothers_mother": "Mother’s mother",
        "person": "Person", "name": "Name (optional)",
        "diabetes": "Diabetes (sugar)", "bp": "High BP", "heart": "Heart attack / stroke",
        "cancer": "Cancer: which?", "other": "Other (thyroid, kidney…)",
        "age": "age", "living": "Living? Age now, or age at death",
        "means_title": "What it can mean for you",
        "means": [
            ("Diabetes in a parent, brother or sister", "Ask about a sugar test (HbA1c or fasting sugar), especially "
             "if you are over 30 or overweight."),
            ("Heart attack or stroke in a parent, brother or sister at a young age (men before 55, women before 65)",
             "Ask about a lipid profile (cholesterol), and a Lipoprotein(a) test once in your life."),
            ("Bowel (colorectal) cancer in a parent, brother or sister",
             "Bowel screening may need to start earlier than the usual age of 45."),
            ("Breast or ovarian cancer in close relatives, especially young or in several people",
             "Ask a doctor whether genetic counselling is right for your family."),
            ("Prostate cancer in a father or brother", "For men: ask about a PSA test, earlier than the usual age of 50."),
        ],
        "not_diagnosis": "This is a guide for talking to your doctor. It is not a diagnosis.",
        "qr_title": "Keep it safe, and get reminders",
        "qr_body": "Scan to add this to the free app. It shows which check-ups your family history calls for, "
                   "and reminds you when each one is due. Your record is private and encrypted.",
        "footer": "Keep this sheet with your family’s medical papers. Update it when something changes.",
    },
    "hi": {
        "title": "हमारे परिवार का स्वास्थ्य वृक्ष",
        "intro": "इसे परिवार के साथ मिलकर भरें: माता-पिता, दादा-दादी, नाना-नानी, भाई-बहन। लगभग 10 मिनट लगते हैं। "
                 "हर व्यक्ति को जो बीमारी है या थी, उस पर निशान लगाएँ, और पता हो तो किस उम्र में शुरू हुई, लिखें।",
        "you": "आप", "father": "पिता", "mother": "माता", "sibling": "भाई / बहन",
        "fathers_father": "दादा", "fathers_mother": "दादी", "mothers_father": "नाना", "mothers_mother": "नानी",
        "person": "व्यक्ति", "name": "नाम (वैकल्पिक)",
        "diabetes": "डायबिटीज़ (शुगर)", "bp": "हाई बीपी", "heart": "हार्ट अटैक / लकवा",
        "cancer": "कैंसर: कौन सा?", "other": "अन्य (थायरॉइड, किडनी…)",
        "age": "उम्र", "living": "जीवित? अभी की उम्र, या मृत्यु के समय उम्र",
        "means_title": "आपके लिए इसका क्या मतलब हो सकता है",
        "means": [
            ("माता-पिता, भाई या बहन को डायबिटीज़", "शुगर टेस्ट (HbA1c या फ़ास्टिंग शुगर) के बारे में पूछें, ख़ासकर "
             "अगर आपकी उम्र 30 से ज़्यादा है या वज़न ज़्यादा है।"),
            ("माता-पिता, भाई या बहन को कम उम्र में हार्ट अटैक या लकवा (पुरुष 55 से पहले, महिला 65 से पहले)",
             "लिपिड प्रोफ़ाइल (कोलेस्ट्रॉल) और जीवन में एक बार लिपोप्रोटीन(a) टेस्ट के बारे में पूछें।"),
            ("माता-पिता, भाई या बहन को आँत (कोलोरेक्टल) का कैंसर",
             "आँत की जाँच सामान्य 45 वर्ष की उम्र से पहले शुरू करनी पड़ सकती है।"),
            ("नज़दीकी रिश्तेदारों में स्तन या अंडाशय का कैंसर, ख़ासकर कम उम्र में या कई लोगों में",
             "डॉक्टर से पूछें कि क्या आपके परिवार के लिए जेनेटिक काउंसलिंग सही है।"),
            ("पिता या भाई को प्रोस्टेट कैंसर", "पुरुषों के लिए: PSA टेस्ट के बारे में पूछें, सामान्य 50 वर्ष से पहले।"),
        ],
        "not_diagnosis": "यह डॉक्टर से बात करने के लिए एक गाइड है। यह निदान नहीं है।",
        "qr_title": "इसे सुरक्षित रखें, और रिमाइंडर पाएँ",
        "qr_body": "मुफ़्त ऐप में जोड़ने के लिए स्कैन करें। यह बताता है कि आपके पारिवारिक इतिहास के अनुसार कौन-सी जाँचें "
                   "ज़रूरी हैं, और हर जाँच का समय आने पर याद दिलाता है। आपका रिकॉर्ड निजी और एन्क्रिप्टेड है।",
        "footer": "इस शीट को परिवार के मेडिकल काग़ज़ों के साथ रखें। कुछ बदले तो इसे अपडेट करें।",
    },
    "mr": {
        "title": "आमच्या कुटुंबाचा आरोग्य वृक्ष",
        "intro": "हे कुटुंबासोबत मिळून भरा: आई-वडील, आजी-आजोबा, भाऊ-बहीण. सुमारे 10 मिनिटे लागतात. "
                 "प्रत्येक व्यक्तीला असलेल्या किंवा होऊन गेलेल्या आजारावर खूण करा, आणि माहीत असल्यास तो कोणत्या वयात सुरू झाला ते लिहा.",
        "you": "तुम्ही", "father": "वडील", "mother": "आई", "sibling": "भाऊ / बहीण",
        "fathers_father": "आजोबा (वडिलांचे वडील)", "fathers_mother": "आजी (वडिलांची आई)",
        "mothers_father": "आजोबा (आईचे वडील)", "mothers_mother": "आजी (आईची आई)",
        "person": "व्यक्ती", "name": "नाव (ऐच्छिक)",
        "diabetes": "मधुमेह (शुगर)", "bp": "उच्च रक्तदाब", "heart": "हृदयविकाराचा झटका / पक्षाघात",
        "cancer": "कर्करोग: कोणता?", "other": "इतर (थायरॉईड, किडनी…)",
        "age": "वय", "living": "हयात? आताचे वय, किंवा मृत्यूच्या वेळचे वय",
        "means_title": "तुमच्यासाठी याचा काय अर्थ असू शकतो",
        "means": [
            ("आई-वडील, भाऊ किंवा बहिणीला मधुमेह", "शुगर तपासणीबद्दल (HbA1c किंवा उपाशीपोटी शुगर) विचारा, विशेषतः "
             "तुमचे वय 30 पेक्षा जास्त असेल किंवा वजन जास्त असेल तर."),
            ("आई-वडील, भाऊ किंवा बहिणीला कमी वयात हृदयविकाराचा झटका किंवा पक्षाघात (पुरुष 55 पूर्वी, स्त्रिया 65 पूर्वी)",
             "लिपिड प्रोफाइल (कोलेस्टेरॉल) आणि आयुष्यात एकदा लिपोप्रोटीन(a) तपासणीबद्दल विचारा."),
            ("आई-वडील, भाऊ किंवा बहिणीला आतड्याचा (कोलोरेक्टल) कर्करोग",
             "आतड्याची तपासणी नेहमीच्या 45 वर्षांच्या वयापेक्षा आधी सुरू करावी लागू शकते."),
            ("जवळच्या नातेवाईकांना स्तन किंवा अंडाशयाचा कर्करोग, विशेषतः कमी वयात किंवा अनेकांना",
             "तुमच्या कुटुंबासाठी जेनेटिक काउन्सेलिंग योग्य आहे का, हे डॉक्टरांना विचारा."),
            ("वडील किंवा भावाला प्रोस्टेट कर्करोग", "पुरुषांसाठी: PSA तपासणीबद्दल विचारा, नेहमीच्या 50 वर्षांपेक्षा आधी."),
        ],
        "not_diagnosis": "हे डॉक्टरांशी बोलण्यासाठी मार्गदर्शन आहे. हे निदान नाही.",
        "qr_title": "हे सुरक्षित ठेवा, आणि आठवणी मिळवा",
        "qr_body": "मोफत ॲपमध्ये जोडण्यासाठी स्कॅन करा. तुमच्या कौटुंबिक इतिहासानुसार कोणत्या तपासण्या आवश्यक आहेत ते ते "
                   "दाखवते, आणि प्रत्येक तपासणीची वेळ आल्यावर आठवण करून देते. तुमची नोंद खाजगी आणि एन्क्रिप्टेड आहे.",
        "footer": "ही शीट कुटुंबाच्या वैद्यकीय कागदपत्रांसोबत ठेवा. काही बदलल्यास ती अद्ययावत करा.",
    },
}


def qr_svg(url: str) -> str:
    buf = io.BytesIO()
    segno.make(url, error="m").save(buf, kind="svg", scale=4, border=1, dark="#1d1d1b", xmldecl=False,
                                    omitsize=True)
    return buf.getvalue().decode()


def render(lang: str, join_url: str, label: str = "") -> str:
    """The sheet as a printable HTML page. ``join_url`` goes in the QR code (and is printed under it).
    ``label``: an optional small note, e.g. the channel's name, so a helper doesn't mix up stacks of handouts."""
    t = TEXT[lang if lang in TEXT else "en"]
    e = lambda k: escape(t[k])  # noqa: E731
    head = "".join(f"<th>{e(c)}</th>" for c in CONDITIONS)
    cell = (f"<td><span class='box'></span><span class='age'>{e('age')} ____</span></td>")
    rows = "".join(
        f"<tr><th scope='row'>{e(p)}<span class='line'></span></th>{cell * len(CONDITIONS)}<td class='living'></td></tr>"
        for p in PEOPLE)
    means = "".join(f"<li><b>{escape(a)}</b> → {escape(b)}</li>" for a, b in t["means"])
    note = f"<div class='label'>{escape(label)}</div>" if label else ""
    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e('title')}</title>
<style>
  @page {{ size: A4; margin: 10mm; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; color: #1d1d1b; background: #fff;
    font: 11.5px/1.4 "Noto Sans Devanagari", "Noto Sans", "Mukta", "Segoe UI", Roboto, Arial, sans-serif; }}
  .page {{ width: 190mm; margin: 0 auto; padding: 4mm 0; }}
  h1 {{ font-size: 24px; margin: 0 0 4px; color: #2f6f62; }}
  .intro {{ margin: 0 0 8px; font-size: 12.5px; }}
  table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
  th, td {{ border: 1px solid #9a9a92; padding: 4px 5px; vertical-align: top; }}
  thead th {{ background: #eef4f2; font-size: 11px; text-align: center; }}
  thead th:first-child {{ width: 24%; text-align: left; }}
  thead th:last-child {{ width: 15%; }}
  tbody th {{ text-align: left; font-weight: 600; height: 15.5mm; }}
  .line {{ display: block; border-bottom: 1px dotted #9a9a92; height: 14px; margin-top: 2px; }}
  .box {{ display: inline-block; width: 13px; height: 13px; border: 1.5px solid #1d1d1b; border-radius: 2px;
    vertical-align: -2px; }}
  .age {{ display: block; color: #5f5f5a; font-size: 10px; margin-top: 7px; white-space: nowrap; }}
  .bottom {{ display: grid; grid-template-columns: 1fr 40mm; gap: 6mm; margin-top: 8px; }}
  h2 {{ font-size: 14px; margin: 0 0 4px; }}
  ul {{ margin: 0; padding-left: 16px; }} li {{ margin: 2px 0; }}
  .warn {{ margin-top: 5px; font-weight: 600; }}
  .qr {{ border: 2px solid #2f6f62; border-radius: 10px; padding: 6px; text-align: center; }}
  .qr svg {{ width: 100%; height: auto; display: block; }}
  .qr h2 {{ font-size: 12.5px; color: #2f6f62; }}
  .qr p {{ margin: 4px 0 0; font-size: 10px; }}
  .url {{ font-size: 9px; color: #5f5f5a; word-break: break-all; margin-top: 3px; }}
  .foot {{ display: flex; justify-content: space-between; margin-top: 6px; color: #5f5f5a; font-size: 10px; }}
  .label {{ font-size: 9px; color: #9a9a92; }}
  @media screen {{ body {{ background: #e9e8e3; }} .page {{ background: #fff; margin: 12px auto; padding: 10mm;
    width: 210mm; box-shadow: 0 1px 6px rgba(0,0,0,.15); }} }}
</style></head>
<body><div class="page">
  <h1>{e('title')}</h1>
  <p class="intro">{e('intro')}</p>
  <table>
    <thead><tr><th>{e('person')} · {e('name')}</th>{head}<th>{e('living')}</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  <div class="bottom">
    <div><h2>{e('means_title')}</h2><ul>{means}</ul><div class="warn">{e('not_diagnosis')}</div></div>
    <div class="qr"><h2>{e('qr_title')}</h2>{qr_svg(join_url)}<p>{e('qr_body')}</p>
      <div class="url">{escape(join_url)}</div></div>
  </div>
  <div class="foot"><span>{e('footer')}</span>{note}</div>
</div></body></html>"""
