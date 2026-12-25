# White label: offering the app under a lab's or hospital's name

A lab chain or hospital gives Family Health Graph to its own customers. Families see the partner's name and
colour, and the partner gets more repeat tests. Family Health Graph stays behind the scenes.

## Setting up a partner (admin console → Partners)

1. **Add the partner** (name, kind, webhook) and copy its API key.
2. **Price list:** the tests it offers.
3. **Branding:** set the link name (e.g. `krsnaa-pune`), the name customers see, a colour (dark enough for white
   text; the console checks the contrast), and optionally a logo, tagline and support phone.
4. Saving gives the **join link** `https://<your domain>/p/<link name>` and a **QR code** at `/p/<link name>/qr.svg`.
   The partner puts these on reports, SMS, its app, its website and posters at collection centres.

## What families see

- The join page shows the partner's band ("Powered by Family Health Graph"), what the app does, and that the
  partner sees nothing about their health unless they book a test with it or choose to share.
- On Home: the partner's band, with "Your check-ups" and a call button.
- When booking a test, the partner's offer is listed first.
- "Remove <partner> from my app" takes the branding away. Their record and past bookings are unaffected.
- The first partner a person joins through stays; another partner's link doesn't switch them.

## What the partner sees

`GET /v1/partner/dashboard` (with its API key) returns the return on the app:

| Section | What it counts |
|---|---|
| `customers` | joined through the link (all time, last 30 days); how many added family history |
| `bookings` | total and by status; from people who joined through the link; prompted by a check-up or finding; completed; completed value (₹); repeat customers (2+ completed) |
| `open_demand` | customers due or overdue for a check-up their family history calls for, overall and by check |

Counts only, never names or conditions. Health counts from 1 to 4 show as `<5`, so nobody can be singled out.
Bookings are the partner's own operations, so those counts are exact. A partner never sees another partner's
customers or bookings.

## API

| Endpoint | Who | What |
|---|---|---|
| `PUT /admin/partners/{id}/brand` | admin | set link name and look |
| `GET /v1/public/partners/{slug}` | anyone | the look, for the join page |
| `GET /p/{slug}`, `/p/{slug}/qr.svg` | anyone | join link (opens the app) and its QR code |
| `GET/POST/DELETE /v1/me/partner` | the person | see, join, or remove their partner |
| `GET /v1/partner/dashboard` | partner (API key) | the return on the app |
