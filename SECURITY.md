# Security

Family Health Graph holds family health records, so we take reports seriously.

## Reporting a vulnerability

Please email the security contact configured for the deployment (`FHG_GRIEVANCE_OFFICER_EMAIL` doubles as the
privacy and security contact until a dedicated address is set), with steps to reproduce. Don't open a public issue,
and don't access, change or delete other people's data while testing; use accounts you created.

We aim to acknowledge reports within 3 working days and to tell you what we're doing about them.

## How the system protects data

See [docs/TRUST_AND_COMPLIANCE.md](docs/TRUST_AND_COMPLIANCE.md#security).

## What the tests guard

- **One family can't reach another's data.** `tests/test_isolation.py` builds a full record for one account:
  relatives, a document, caregiver mode, a booking, an invitation, a family link, a clinic. A second account then
  calls every route that takes an ID with the first account's IDs. Every call must be refused and change nothing.
  A positive control checks that the same requests work for the owner, so a refusal means "not yours", not "bad
  request". The test also covers:
  - partners see only their own bookings;
  - one clinic's staff can't reach another clinic's patients;
  - a caregiver reaches only the person they were invited for, and can't manage the care circle.

  Add new routes that take an ID to that test.
- **Bulk abuse is limited.** Per IP address and hour: at most 120 new accounts (`FHG_LIMIT_ACCOUNTS_PER_HOUR`) and
  40 sign-in emails (`FHG_LIMIT_SIGN_IN_EMAILS_PER_HOUR`), on top of 5 sign-in codes per email address. The limits
  are generous because a clinic's waiting room shares one Wi-Fi address. The admin console locks an address out
  for 15 minutes after 10 wrong keys.
