# Demand report: the page to show a lab or hospital

Admin console → Pilot report → **Demand report for labs and hospitals**, or
`GET /admin/demand-report?format=html|csv|json&area=411` (admin key).

It answers what a lab wants to know before partnering:

- **How many families are due** for a check-up their family history calls for, and how many that is per 100 families.
- **What they're due for**, by check-up (HbA1c, lipid profile, Lp(a), colonoscopy, genetic counseling…), how many are
  overdue, and the **estimated value**: families due × the median price partners list for the cheapest test that
  answers the check.
- **Where they are**, by PIN code (`area=411` for Pune).
- **Conversion**: how many families with a check-up called for booked a test from the app in the last 60 days, and how
  many completed one test, or two or more.

## Privacy

Counts only, never names, contact details or conditions. Every count from 1 to 4 is shown as "<5", areas with fewer
than 5 families are grouped into "Other areas", and percentages and values are left out when they'd rest on fewer than
5 families. When the pilot runs as a study, only families who consented to the study are counted.

## Where the area comes from

Families can add their PIN code in Settings → Your area (optional, removable). If they haven't, the PIN code on their
most recent test booking is used. Families with neither are counted under "Other areas".

## Reading it honestly

The value is an indication of open demand, not a forecast: not everyone due will book, and prices vary by lab. Pair
it with the conversion numbers, which show how many families actually booked.
