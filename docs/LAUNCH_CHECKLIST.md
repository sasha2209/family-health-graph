# Pilot launch checklist (Pune consumer pilot)

Work through this in the two weeks before the first family signs up. Tick each box; don't launch with any **must**
item open. The plan it serves is [CONSUMER_PILOT.md](CONSUMER_PILOT.md).

Many items are checked automatically: **admin console → Overview → Go-live check** shows them live, with what to fix.
Those items are marked ⚙. Aim for "Go-live check: ready" and only warnings you've decided to accept.

## 1. Company and privacy: must

- [ ] **Legal entity** that holds the data, named in the app ⚙ (`FHG_DATA_FIDUCIARY`).
- [ ] **Grievance officer** named, with an email someone actually reads ⚙.
- [ ] Read the privacy notice in the app (Settings → Your privacy) once in each language. It must match what you do.
- [ ] **Study or not?** Running as a service evaluation is fine; if you want to publish the results, get ethics
      approval first ([ETHICS.md](ETHICS.md)) ⚙.
- [ ] A one-page **data-sharing agreement** with the lab: it receives a family's details only when they book with it,
      and sends results back only to them.

## 2. Production server: must

- [ ] Deployed from the project's Dockerfile, in production mode ⚙.
- [ ] Encryption key and secrets set, and **the encryption key saved in a password manager** ⚙. Losing it loses the data.
- [ ] Public address (https) set, so QR codes and join links point to the right place ⚙.
- [ ] Email sign-in works: sign in with a real email on a phone and receive the code ⚙.
- [ ] Background jobs ran in the last day ⚙.
- [ ] Backups on, also off-site, and **one restore drill done**: restore last night's backup to a scratch server and
      open a family's record ⚙ ([RUNNING_IN_PRODUCTION.md](RUNNING_IN_PRODUCTION.md)).
- [ ] Error tracking on, and the Monday pilot email goes to you ⚙.
- [ ] Photos are read in English, Hindi and Marathi ⚙.

## 3. Lab partner: must

- [ ] One Pune lab signed (fee per completed booking, see [CONSUMER_PILOT.md](CONSUMER_PILOT.md)).
- [ ] Added in Partners with its price list ⚙, including at least **HbA1c or fasting sugar, and lipid profile** ⚙,
      the check-ups families are most often due for.
- [ ] Home sample collection: confirm which Pune PIN codes they cover.
- [ ] **One test booking end to end**: book from the app, the lab receives it, posts the result back, and it appears
      in the family's record.
- [ ] Optional: a sample-collection camp date for the first housing society.

## 4. Language: must for Marathi

- [ ] A native speaker reviewed the Marathi (and Hindi) on a real phone
      ([LANGUAGES.md](LANGUAGES.md); export the review sheet with `python -m fhg.translation_review export mr`).
- [ ] The opening message for families (in [CONSUMER_PILOT.md](CONSUMER_PILOT.md)) translated by the same person.

## 5. WhatsApp: should

- [ ] WhatsApp Business connected ⚙, and the message templates approved in WhatsApp Manager.
- [ ] Set up a medicine reminder in caregiver mode, receive it on WhatsApp, reply 1, then reply STOP and check it
      stops. (Check-up reminders arrive as app notifications: allow notifications on the test phone and check one
      arrives.)

## 6. Channels and print: must

- [ ] A **join link per channel** (console → Pilot report → Channel join links) ⚙: one per society, women's group,
      seniors' association and employer.
- [ ] Each link's **QR code** printed on a poster or card, with the channel's name written small in a corner so the
      helper doesn't mix them up. Scan every printed code once before handing it out.
- [ ] The **family health tree sheet** for each channel (console → Channel join links → Health tree sheet), printed
      for camps and saved as a PDF for WhatsApp. Its Hindi and Marathi reviewed with the rest of the app.
- [ ] The WhatsApp message for each society group, with its own link.
- [ ] 5–10 introductions made, and the first two session dates fixed.

## 7. People: must

- [ ] **Community helper** hired and trained (1 hour: the app, the three common questions "is it free, who sees it,
      is it a diagnosis", and what never to say: no promises about health outcomes).
- [ ] **Medical advisor** agreed to answer questions families raise, with a turnaround (e.g. 2 working days).
- [ ] Who answers support messages, and how fast (aim: same day).

## 8. Dry run on real phones: must

Do this with 3–5 people who aren't on the team, ideally including someone over 55, on the phones families use.

- [ ] A low-end Android phone (2–3 GB RAM) on mobile data, and an iPhone.
- [ ] Scan a channel QR code → start → app in Marathi → add parents and grandparents → photo of a real lab report →
      see check-ups due → book a test. Time it: aim for under 10 minutes to a first useful item.
- [ ] Sign in again on a second phone with email: everything is there.
- [ ] Invite a relative and accept on their phone.
- [ ] Afterwards: the console's Pilot report counts them under the right channel, and the demand report shows them
      (`/admin/demand-report?area=411`). Then delete the test accounts (Settings → delete account on each phone), so
      they don't count in the pilot.
- [ ] Fix everything that confused anyone before week 1.

## 9. Launch week

- [ ] Day 1: watch errors (Sentry) and sign-ups (console Overview) through the first session.
- [ ] Every day of week 1: read support messages; fix anything blocking families within a day or two.
- [ ] Monday: read the pilot email; check the targets and the kill rule in [CONSUMER_PILOT.md](CONSUMER_PILOT.md).
- [ ] End of week 2: replace the *(assumption)* numbers in the plan with what you've seen.
