# Consumer pilot: prove families want it, then take the numbers to labs

**Goal:** 200–500 Pune families use the app under its own name for 8–10 weeks. At the end, the
[demand report](DEMAND_REPORT.md) shows labs real numbers: how many families are due for which tests, where they live,
and how many booked. This is a test with a budget and a stop rule, not a launch.

This runs alongside the clinic pilot ([PILOT.md](PILOT.md)), and can run without one. Families come through communities instead of a clinic.
The app, reminders, booking and reports are the same.

> Numbers marked *(assumption)* are starting guesses. Replace them with what you see in weeks 1–2.

## What has to be true at the end

Decide these before starting, and don't move them afterwards.

| Question | Measured by | Continue if | Rethink if |
|---|---|---|---|
| Do families build a useful record? | Pilot report: families with relatives added | ≥ 50% of families who join | < 30% |
| Does it find something worth doing? | Demand report: due per 100 families | ≥ 30 per 100 *(assumption)* | < 15 per 100 |
| Do they act on it? | Demand report: booked a test from the app in 60 days | ≥ 10% of families with a check-up called for | < 5% |
| Do they bring family? | Pilot report: linked a relative | ≥ 15% | < 5% |
| Is it a habit? | Pilot report: active in the last 7 days, at week 8 | ≥ 25% | < 10% |

**Kill rule:** if by week 6 fewer than 100 families have joined despite all channels running, or bookings are below
5%, stop and talk to 10 families about why before spending more.

## Who does what

| Role | Who | Time |
|---|---|---|
| Owner | You | 2–3 hours a week: approve, read the Monday email, make the handful of introductions below |
| Community helper | Part-time, Marathi-speaking, paid *(about ₹15–25k a month, assumption)* | Runs society, HR and group sessions; follows up on WhatsApp |
| Medical advisor | A Pune doctor (family physician or physician) | On call for medical questions families raise; reviews any "discuss soon" items people ask about |
| Lab partner | One Pune lab | Listed in the app with its price list; optionally runs a sample-collection camp |

You don't need to pitch families yourself. Your job is the 5–10 introductions that open each channel.

## Channels: one introduction reaches about 100 families

Pick three and run them in parallel, so you learn which one works.

| Channel | The one introduction | How families join | Why it fits |
|---|---|---|---|
| **Housing societies** | Society secretary or committee | Post in the society WhatsApp group + a 20-minute session in the clubhouse, ideally with the lab's sample-collection camp the same morning | Pune has many cooperative societies with active WhatsApp groups (assumption); a camp turns "due for HbA1c" into a test that day |
| **Haldi-Kumkum and women's groups** (January–February) | Organiser of a mahila mandal or society Haldi-Kumkum | 10-minute talk in Marathi: "write down your family's health history while everyone's together" | Women usually manage the family's health records; seasonal gatherings of many families |
| **Senior citizens' associations** | Association president | Session on caregiver mode: medicine reminders on WhatsApp, records for parents | Adult children join to look after parents, so two generations come in at once |
| **Employer wellness** | One HR or wellness lead at a Pune company | Email + lunch talk; join link in the intranet | Reaches many families in one step; employees often manage parents' health |
| **Clinic QR** | The pilot clinic, if any ([PILOT.md](PILOT.md)) | Poster at reception (already built) | Trusted setting |

**Message to lead with** (Marathi first, English second): *"Your family's health history decides when you need tests
like sugar, cholesterol or cancer screening. Add it once, keep everyone's reports in one place, and get a reminder
when a test is due."* Never lead with risk or fear; the app's items are prompts to talk to a doctor, not diagnoses.

## Timeline

| When | What |
|---|---|
| **Week −2 to −1** (by mid-January 2027) | Go-live checklist ([RUNNING_IN_PRODUCTION.md](RUNNING_IN_PRODUCTION.md)). Native-speaker review of the Marathi ([LANGUAGES.md](LANGUAGES.md)). Add the lab partner and its Pune price list in the console, so booking works and the demand report can estimate value. Hire the helper; line up the medical advisor. Make 5–10 introductions across three channels. Print QR posters. Optional: add channel tags (see below). |
| **Weeks 1–2** | First two channels go live. The helper runs 2–3 sessions a week. Check daily that sign-up, adding history and photo upload work on the phones people actually have. Replace the *(assumption)* numbers in the targets with what you see. |
| **Weeks 3–6** | All channels running. Monday: pilot report and demand report (`area=411`). Drop the weakest channel and double down on the best. Week 6: apply the kill rule. |
| **Weeks 6–8** | Push follow-through: remind families who are due, with the lab camp or home collection. The week-8 survey questions appear in the app automatically. |
| **Weeks 8–10** | Final demand report and pilot report. 10 short calls with families: what made them book, or not. |
| **Week 10** | Take the numbers to labs (below). |

## Budget *(all assumptions; adjust to quotes)*

| Item | Estimate |
|---|---|
| Community helper, 2.5 months | ₹40–60k |
| Printing: posters, QR cards | ₹5–10k |
| WhatsApp Business messaging | ₹5–10k |
| Snacks and venue for sessions | ₹10–20k |
| Medical advisor honorarium | ₹10–25k |
| **Total** | **about ₹70k–1.25 lakh** |

A lab camp is usually paid for by the lab, in return for the bookings.

## Consent, safety and ethics

- Families agree to the privacy terms in the app; nothing is shared with a lab unless they book with it.
- Anything urgent goes to a doctor: the app says items are prompts, and the medical advisor answers questions families
  raise in sessions.
- If you want to publish the results or call it research, run it as a study ([ETHICS.md](ETHICS.md)): the app then
  asks for study consent and only counts those who agree.
- The demand report shows counts only; small numbers are hidden.

## What to take to labs at week 10

1. The demand report for Pune (`area=411`): families due, by test and PIN code, estimated value, booking rate.
2. Proof of follow-through: bookings completed through the app during the pilot, and how many families booked twice.
3. Three or four quotes from the family calls.
4. The ask: be listed in the app for Pune at a fee per completed booking. Start with the labs that serve the PIN codes
   with the most families due.

## One thing to build first (optional)

**Channel tags.** Today the app can't tell which channel a family came from, so you can't compare societies against
HR against Haldi-Kumkum. A tagged join link per channel (for example `/join?via=society-baner`), counted in the pilot
report, would answer that. It's a small build; do it before week 1 if you want the comparison.
