# Medical coding

Conditions are recorded against a curated list of concepts in `fhg/terminology.py`: the conditions where family
history changes care, plus common ones families mention (41 in all, from breast cancer to thalassemia and glaucoma).

- **SNOMED CT.** Every concept has a SNOMED CT code with its preferred name (`SNOMED_DISPLAY`). India holds a national
  SNOMED CT licence, distributed by NRCeS (C-DAC, Pune), so it's free to use here; ABDM uses it. Codes coming in
  from hospitals, ABHA records or partners are read as SNOMED CT or ICD-10.
- **ICD-10** prefixes for each concept, for records that use them (billing, hospital systems).
- **LOINC** for lab tests (`LOINC_TO_OBSERVATION`).
- **FHIR R4.** Exports send each condition with SNOMED CT (code and name) and ICD-10, so a receiver that knows either
  can read it. Family history goes out as `FamilyMemberHistory`, with relationships in HL7 v3 RoleCode.
- **Languages.** Conditions are recognised in English, Hindi, Hinglish and Marathi typed text (`fhg/i18n.py`), and
  named in the person's language in the app and advice.

## Checking the codes

The tests check every SNOMED CT code's check digit (a Verhoeff digit catches mistyped or swapped digits). To confirm
the codes against the SNOMED CT release itself: that each exists, isn't retired, and still has the same name:

```bash
python -m fhg.terminology_check                                   # the public HL7 server, tx.fhir.org
python -m fhg.terminology_check --server https://<snowstorm>/fhir   # e.g. NRCeS's national release
```

Run it after adding a condition, and once a year after a new SNOMED CT release.

## Adding a condition

Add a `Concept` to `CONCEPTS` with English synonyms (specific enough not to match a lab test's name, so
"hypothyroidism" and "thyroid problem", not "thyroid"), ICD-10 prefixes and the SNOMED CT code. Then:

1. add the code's name to `SNOMED_DISPLAY`;
2. run `python -m fhg.terminology_check`;
3. add the Hindi and Marathi names to `fhg/insights/hi.py` and `mr.py` (the tests require them);
4. optionally, add Hindi and Marathi words to `fhg/i18n.py`.

A new condition is recorded, coded, exported and shown straight away. It changes advice only if a rule in
`fhg/insights/rules.py` uses it.
