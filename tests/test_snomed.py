"""SNOMED CT coding: every condition has a valid, named code, and FHIR exports carry SNOMED CT and ICD-10."""
from fhg.ingest.fhir import parse_fhir, to_fhir_bundle
from fhg.models import Condition, FamilyMember, HealthProfile, Relationship
from fhg.terminology import CONCEPTS, ICD10, SNOMED, SNOMED_DISPLAY, category_from_code, verhoeff_valid


def test_every_condition_has_a_valid_named_snomed_code():
    for c in CONCEPTS:
        assert c.snomed_codes, c.category
        for code in c.snomed_codes:
            assert verhoeff_valid(code), (c.category, code)            # catches a mistyped digit
            assert code in SNOMED_DISPLAY, (c.category, code)
            assert category_from_code(SNOMED, code) == c.category       # importing the code finds the condition
    assert not verhoeff_valid("254837008") and not verhoeff_valid("abc")


def test_export_carries_snomed_with_its_name_and_icd10():
    p = HealthProfile(family=[FamilyMember(relationship=Relationship.MOTHER, conditions=[
        Condition(name="thalassemia trait", category="thalassemia", onset_age=30)])])
    fmh = next(e["resource"] for e in to_fhir_bundle(p)["entry"] if e["resource"]["resourceType"] == "FamilyMemberHistory")
    codings = fmh["condition"][0]["code"]["coding"]
    assert {"system": SNOMED, "code": "40108008", "display": "Thalassemia"} in codings
    assert {"system": ICD10, "code": "D56"} in codings
    # And it comes back in as the same condition.
    back = parse_fhir(to_fhir_bundle(p))
    assert back.family[0].conditions[0].category == "thalassemia"


def test_new_conditions_in_hindi_marathi_and_hinglish():
    from fhg.ingest.text import parse_family_history_text as parse
    for text, want in [("माँ को दमा है। पापा को थायराइड है।", {"mother": ["asthma"], "father": ["hypothyroidism"]}),
                       ("आईला थॅलेसेमिया आहे. वडिलांना काचबिंदू आहे.", {"mother": ["thalassemia"], "father": ["glaucoma"]}),
                       ("mummy ko dama hai, papa ko thyroid ki problem hai",
                        {"mother": ["asthma"], "father": ["hypothyroidism"]})]:
        f = parse(text)
        assert {m.relationship.value: [c.category for c in m.conditions] for m in f.family} == want, text
