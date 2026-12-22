"""Terminology normalization.

Maps free text ("my mom's breast cancer"), ICD-10-CM codes and SNOMED CT codes
onto a small set of canonical condition categories that the insight rules
understand. Also maps LOINC lab codes onto canonical observation codes.

The concept list is intentionally small and focused on conditions where family
history changes preventive care. Extending it is a data change, not a code change.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

SNOMED = "http://snomed.info/sct"
ICD10 = "http://hl7.org/fhir/sid/icd-10-cm"
ICD10_ALT = "http://hl7.org/fhir/sid/icd-10"
LOINC = "http://loinc.org"


@dataclass(frozen=True)
class Concept:
    category: str
    display: str
    group: str
    synonyms: tuple[str, ...]
    icd10_prefixes: tuple[str, ...] = ()
    snomed_codes: tuple[str, ...] = ()


CONCEPTS: tuple[Concept, ...] = (
    # --- cancers -----------------------------------------------------------
    Concept("breast_cancer", "Breast cancer", "cancer",
            ("breast cancer", "breast carcinoma", "carcinoma of breast", "ductal carcinoma",
             "lobular carcinoma", "malignant neoplasm of breast"),
            ("C50",), ("254837009",)),
    Concept("ovarian_cancer", "Ovarian cancer", "cancer",
            ("ovarian cancer", "ovary cancer", "cancer of the ovary", "ovarian carcinoma",
             "fallopian tube cancer", "primary peritoneal cancer", "malignant neoplasm of ovary"),
            ("C56", "C57.0"), ("363443007",)),
    Concept("pancreatic_cancer", "Pancreatic cancer", "cancer",
            ("pancreatic cancer", "pancreas cancer", "cancer of the pancreas",
             "pancreatic adenocarcinoma", "malignant neoplasm of pancreas"),
            ("C25",), ("363418001",)),
    Concept("prostate_cancer", "Prostate cancer", "cancer",
            ("prostate cancer", "cancer of the prostate", "prostate carcinoma",
             "malignant neoplasm of prostate"),
            ("C61",), ("399068003",)),
    Concept("colorectal_cancer", "Colorectal cancer", "cancer",
            ("colorectal cancer", "colon cancer", "rectal cancer", "bowel cancer",
             "cancer of the colon", "colorectal carcinoma", "colon carcinoma",
             "malignant neoplasm of colon"),
            ("C18", "C19", "C20"), ("363406005", "363351006")),
    Concept("endometrial_cancer", "Endometrial (uterine) cancer", "cancer",
            ("endometrial cancer", "uterine cancer", "cancer of the uterus", "womb cancer",
             "endometrial carcinoma"),
            ("C54", "C55"), ("254878006",)),
    Concept("stomach_cancer", "Stomach cancer", "cancer",
            ("stomach cancer", "gastric cancer"), ("C16",), ("363349007",)),
    Concept("melanoma", "Melanoma", "cancer", ("melanoma",), ("C43",), ("372244006",)),
    Concept("cancer_unspecified", "Cancer (type not recorded)", "cancer",
            ("cancer", "tumor", "tumour", "malignancy"), (), ("363346000",)),
    Concept("lung_cancer", "Lung cancer", "cancer",
            ("lung cancer", "cancer of the lung", "lung carcinoma", "malignant neoplasm of lung"),
            ("C34",), ("93880001",)),
    Concept("liver_cancer", "Liver cancer", "cancer",
            ("liver cancer", "cancer of the liver", "hepatocellular carcinoma", "hepatoma"),
            ("C22",), ("93870000",)),
    Concept("cervical_cancer", "Cervical cancer", "cancer",
            ("cervical cancer", "cancer of the cervix", "cervix cancer", "carcinoma cervix"),
            ("C53",), ("363354003",)),
    Concept("thyroid_cancer", "Thyroid cancer", "cancer",
            ("thyroid cancer", "cancer of the thyroid", "thyroid carcinoma"), ("C73",), ("363478007",)),
    Concept("oral_cancer", "Mouth (oral) cancer", "cancer",
            ("oral cancer", "mouth cancer", "cancer of the mouth", "tongue cancer", "oral cavity cancer"),
            ("C00", "C01", "C02", "C03", "C04", "C05", "C06"), ("363505006",)),
    # --- cardiovascular ----------------------------------------------------
    Concept("coronary_artery_disease", "Coronary artery disease / heart attack", "cardiovascular",
            ("coronary artery disease", "coronary heart disease", "heart attack",
             "myocardial infarction", "cad", "angina", "ischemic heart disease",
             "ischaemic heart disease", "heart disease", "bypass surgery", "cabg"),
            ("I20", "I21", "I22", "I23", "I24", "I25"), ("53741008", "22298006")),
    Concept("congenital_heart_disease", "Congenital heart disease", "cardiovascular",
            ("congenital heart disease", "congenital heart defect"),
            ("Q20", "Q21", "Q22", "Q23", "Q24"), ("13213009",)),
    Concept("cardiomyopathy", "Cardiomyopathy", "cardiovascular",
            ("cardiomyopathy", "enlarged heart", "heart muscle disease"), ("I42",), ("85898001",)),
    Concept("sudden_cardiac_death", "Sudden cardiac death", "cardiovascular",
            ("sudden cardiac death", "sudden cardiac arrest", "died suddenly of a heart problem"),
            ("I46.1",), ("95281009",)),
    Concept("stroke", "Stroke", "cardiovascular",
            ("stroke", "cerebrovascular accident", "cva", "ischemic stroke"),
            ("I63", "I64"), ("230690007",)),
    Concept("hypertension", "High blood pressure", "cardiovascular",
            ("hypertension", "high blood pressure", "htn"), ("I10",), ("38341003",)),
    Concept("familial_hypercholesterolemia", "Familial hypercholesterolemia", "cardiovascular",
            ("familial hypercholesterolemia", "familial hypercholesterolaemia"),
            ("E78.01",), ("398036000",)),
    Concept("hyperlipidemia", "High cholesterol", "cardiovascular",
            ("high cholesterol", "hyperlipidemia", "hypercholesterolemia", "dyslipidemia"),
            ("E78.0", "E78.1", "E78.2", "E78.4", "E78.5"), ("55822004",)),
    # --- metabolic ---------------------------------------------------------
    Concept("type_1_diabetes", "Type 1 diabetes", "metabolic",
            ("type 1 diabetes", "type i diabetes", "juvenile diabetes", "diabetes mellitus type 1",
             "type 1 diabetes mellitus", "t1d"),
            ("E10",), ("46635009",)),
    Concept("type_2_diabetes", "Type 2 diabetes", "metabolic",
            ("type 2 diabetes", "type ii diabetes", "diabetes mellitus type 2",
             "type 2 diabetes mellitus", "t2d", "adult-onset diabetes", "diabetes"),
            ("E11",), ("44054006",)),
    Concept("hypothyroidism", "Hypothyroidism (underactive thyroid)", "metabolic",
            ("hypothyroidism", "underactive thyroid", "low thyroid", "thyroid problem", "thyroid disease"),
            ("E03",), ("40930008",)),
    Concept("obesity", "Obesity", "metabolic", ("obesity", "obese", "morbid obesity"), ("E66",), ("414916001",)),
    # --- blood -------------------------------------------------------------
    Concept("thalassemia", "Thalassemia", "blood",
            ("thalassemia", "thalassaemia", "thalassemia trait", "thalassemia minor", "thalassemia major"),
            ("D56",), ("40108008",)),
    Concept("sickle_cell", "Sickle cell disease", "blood",
            ("sickle cell disease", "sickle cell anemia", "sickle cell anaemia", "sickle cell"),
            ("D57",), ("417357006",)),
    # --- kidney, lungs, eyes, bones, gut -------------------------------------
    Concept("chronic_kidney_disease", "Chronic kidney disease", "kidney",
            ("chronic kidney disease", "kidney disease", "kidney failure", "renal failure", "ckd",
             "on dialysis"), ("N18",), ("709044004",)),
    Concept("asthma", "Asthma", "respiratory", ("asthma",), ("J45",), ("195967001",)),
    Concept("glaucoma", "Glaucoma", "eye", ("glaucoma",), ("H40",), ("23986001",)),
    Concept("osteoporosis", "Osteoporosis", "musculoskeletal", ("osteoporosis", "brittle bones"),
            ("M80", "M81"), ("64859006",)),
    Concept("celiac_disease", "Celiac disease", "digestive",
            ("celiac disease", "coeliac disease", "celiac", "coeliac"), ("K90.0",), ("396331005",)),
    # --- genetic / known hereditary syndromes --------------------------------
    Concept("hboc_variant", "Known BRCA1/BRCA2 variant", "genetic",
            ("brca1", "brca2", "brca mutation", "brca gene", "brca variant", "brca"),
            ("Z15.01", "Z15.02"), ("412734009", "412738007")),
    Concept("lynch_syndrome", "Lynch syndrome", "genetic",
            ("lynch syndrome", "hnpcc", "hereditary nonpolyposis colorectal cancer"), (), ("315058005",)),
    # --- safety ------------------------------------------------------------
    Concept("malignant_hyperthermia", "Malignant hyperthermia / anesthesia reaction", "safety",
            ("malignant hyperthermia", "bad reaction to anesthesia", "reaction to anesthesia",
             "anesthesia reaction", "reaction to anaesthesia"),
            ("T88.3",), ("405501007",)),
    # --- neurological (informational only) -----------------------------------
    Concept("dementia", "Alzheimer's disease / dementia", "neurological",
            ("alzheimer's disease", "alzheimer's", "alzheimers", "dementia"), ("G30", "F03"),
            ("52448006", "26929004")),
    Concept("parkinsons", "Parkinson's disease", "neurological",
            ("parkinson's disease", "parkinson's", "parkinsons", "parkinson disease"), ("G20",), ("49049000",)),
    # --- mental health (family history; informational only) -------------------
    Concept("depression", "Depression", "mental_health",
            ("depression", "depressive disorder", "clinical depression"), ("F32", "F33"), ("35489007",)),
    Concept("bipolar_disorder", "Bipolar disorder", "mental_health",
            ("bipolar disorder", "bipolar", "manic depression"), ("F31",), ("13746004",)),
    Concept("schizophrenia", "Schizophrenia", "mental_health", ("schizophrenia",), ("F20",), ("58214004",)),
)

# The SNOMED CT preferred name of each code above, as the International release states it (checked against a SNOMED
# CT terminology server with `python -m fhg.terminology_check`). Sent as the coding's display in FHIR exports.
SNOMED_DISPLAY: dict[str, str] = {
    "254837009": "Malignant neoplasm of breast", "363443007": "Malignant neoplasm of ovary",
    "363418001": "Malignant neoplasm of pancreas", "399068003": "Malignant neoplasm of prostate",
    "363406005": "Malignant neoplasm of colon", "363351006": "Malignant neoplasm of rectum",
    "254878006": "Endometrial carcinoma", "363349007": "Malignant neoplasm of stomach",
    "372244006": "Malignant melanoma", "363346000": "Malignant neoplastic disease",
    "93880001": "Primary malignant neoplasm of lung", "93870000": "Malignant neoplasm of liver",
    "363354003": "Malignant neoplasm of cervix uteri", "363478007": "Malignant neoplasm of thyroid gland",
    "363505006": "Malignant neoplasm of oral cavity",
    "53741008": "Coronary arteriosclerosis", "22298006": "Myocardial infarction",
    "13213009": "Congenital heart disease", "85898001": "Cardiomyopathy", "95281009": "Sudden cardiac death",
    "230690007": "Cerebrovascular accident", "38341003": "Hypertensive disorder",
    "398036000": "Familial hypercholesterolemia", "55822004": "Hyperlipidemia",
    "46635009": "Type 1 diabetes mellitus", "44054006": "Type 2 diabetes mellitus",
    "40930008": "Hypothyroidism", "414916001": "Obesity", "40108008": "Thalassemia",
    "417357006": "Sickling disorder due to hemoglobin S", "709044004": "Chronic kidney disease",
    "195967001": "Asthma", "23986001": "Glaucoma", "64859006": "Osteoporosis", "396331005": "Celiac disease",
    "412734009": "BRCA1 gene mutation detected", "412738007": "BRCA2 gene mutation detected",
    "315058005": "HNPCC - hereditary nonpolyposis colon cancer", "405501007": "Malignant hyperthermia",
    "52448006": "Dementia", "26929004": "Alzheimer's disease", "49049000": "Parkinson's disease",
    "35489007": "Depressive disorder", "13746004": "Bipolar disorder", "58214004": "Schizophrenia",
}


def verhoeff_valid(sctid: str) -> bool:
    """SNOMED CT identifiers end in a Verhoeff check digit: catches a mistyped or transposed digit."""
    d = ((0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (1, 2, 3, 4, 0, 6, 7, 8, 9, 5), (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
         (3, 4, 0, 1, 2, 8, 9, 5, 6, 7), (4, 0, 1, 2, 3, 9, 5, 6, 7, 8), (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
         (6, 5, 9, 8, 7, 1, 0, 4, 3, 2), (7, 6, 5, 9, 8, 2, 1, 0, 4, 3), (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
         (9, 8, 7, 6, 5, 4, 3, 2, 1, 0))
    p = ((0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (1, 5, 7, 6, 2, 8, 3, 0, 9, 4), (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
         (8, 9, 1, 6, 0, 4, 3, 5, 2, 7), (9, 4, 5, 3, 1, 2, 6, 8, 7, 0), (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
         (2, 7, 9, 3, 8, 0, 6, 4, 1, 5), (7, 0, 4, 6, 9, 1, 3, 2, 5, 8))
    if not sctid.isdigit() or not 6 <= len(sctid) <= 18:
        return False
    c = 0
    for i, ch in enumerate(reversed(sctid)):
        c = d[c][p[i % 8][int(ch)]]
    return c == 0


CONCEPTS_BY_CATEGORY: dict[str, Concept] = {c.category: c for c in CONCEPTS}

# Longest synonym first so "colon cancer" wins over "cancer".
_SYNONYMS: list[tuple[str, str]] = sorted(
    ((syn, c.category) for c in CONCEPTS for syn in c.synonyms),
    key=lambda pair: -len(pair[0]),
)
_SYNONYM_RE = re.compile(
    "|".join(f"(?<![a-z0-9]){re.escape(s)}(?![a-z0-9])" for s, _ in _SYNONYMS)
)
_SYNONYM_LOOKUP = {s: cat for s, cat in _SYNONYMS}

# "breast and ovarian cancer" -> "breast cancer and ovarian cancer"
_CANCER_SITES = ("breast|ovarian|colon|prostate|pancreatic|stomach|uterine|endometrial|rectal|bowel|lung|liver|"
                 "cervical|thyroid|oral|mouth")
_SHARED_NOUN_RE = re.compile(
    rf"\b({_CANCER_SITES})\s*(?:,|and|or|&)\s*({_CANCER_SITES})\s+cancers?\b"
)


def clean_text(text: str) -> str:
    text = text.lower().replace("’", "'").replace("‘", "'")
    text = _SHARED_NOUN_RE.sub(r"\1 cancer and \2 cancer", text)
    return re.sub(r"cancers\b", "cancer", text)


def find_conditions(text: str) -> list[tuple[str, str, int, int]]:
    """Return (category, matched_text, start, end) for each condition mention.

    ``text`` must already be passed through :func:`clean_text`.
    """
    return [
        (_SYNONYM_LOOKUP[m.group(0)], m.group(0), m.start(), m.end())
        for m in _SYNONYM_RE.finditer(text)
    ]


def category_from_text(text: str) -> Optional[str]:
    hits = find_conditions(clean_text(text))
    if not hits:
        return None
    # Prefer the most specific (non-generic) match.
    specific = [h for h in hits if h[0] != "cancer_unspecified"]
    return (specific or hits)[0][0]


def category_from_code(system: Optional[str], code: Optional[str]) -> Optional[str]:
    if not code:
        return None
    code = code.strip()
    if system == SNOMED:
        for c in CONCEPTS:
            if code in c.snomed_codes:
                return c.category
        return None
    if system in (ICD10, ICD10_ALT) or (system is None and re.match(r"^[A-Z]\d", code.upper())):
        code = code.upper()
        best: tuple[int, Optional[str]] = (0, None)
        for c in CONCEPTS:
            for prefix in c.icd10_prefixes:
                if code.startswith(prefix) and len(prefix) > best[0]:
                    best = (len(prefix), c.category)
        return best[1]
    return None


def primary_coding(category: str) -> Optional[tuple[str, str]]:
    """A (system, code) pair to use when exporting a category to FHIR."""
    concept = CONCEPTS_BY_CATEGORY.get(category)
    if not concept:
        return None
    if concept.snomed_codes:
        return SNOMED, concept.snomed_codes[0]
    if concept.icd10_prefixes:
        return ICD10, concept.icd10_prefixes[0]
    return None


# --- observations -----------------------------------------------------------

LOINC_TO_OBSERVATION: dict[str, str] = {
    "13457-7": "ldl_cholesterol",
    "18262-6": "ldl_cholesterol",
    "2089-1": "ldl_cholesterol",
    "2093-3": "total_cholesterol",
    "2085-9": "hdl_cholesterol",
    "10835-7": "lipoprotein_a",
    "4548-4": "hba1c",
    "17856-6": "hba1c",
    "39156-5": "bmi",
    "8480-6": "systolic_bp",
    "8462-4": "diastolic_bp",
    "2571-8": "triglycerides",
    "1558-6": "fasting_glucose",
    "1521-0": "postprandial_glucose",
    "3016-3": "tsh",
    "718-7": "hemoglobin",
    "2160-0": "creatinine",
    "33914-3": "egfr",
    "62238-1": "egfr",
    "1989-3": "vitamin_d",
    "2132-9": "vitamin_b12",
    "8280-0": "waist_circumference",
}
BP_PANEL_CODES = {"85354-9", "55284-4"}

OBSERVATION_TO_LOINC: dict[str, tuple[str, str]] = {
    "ldl_cholesterol": ("13457-7", "LDL cholesterol"),
    "total_cholesterol": ("2093-3", "Total cholesterol"),
    "hdl_cholesterol": ("2085-9", "HDL cholesterol"),
    "lipoprotein_a": ("10835-7", "Lipoprotein(a)"),
    "hba1c": ("4548-4", "Hemoglobin A1c"),
    "bmi": ("39156-5", "Body mass index"),
    "systolic_bp": ("8480-6", "Systolic blood pressure"),
    "diastolic_bp": ("8462-4", "Diastolic blood pressure"),
    "triglycerides": ("2571-8", "Triglycerides"),
    "fasting_glucose": ("1558-6", "Fasting glucose"),
    "postprandial_glucose": ("1521-0", "Glucose 2 hours after a meal"),
    "tsh": ("3016-3", "Thyroid stimulating hormone (TSH)"),
    "hemoglobin": ("718-7", "Hemoglobin"),
    "creatinine": ("2160-0", "Creatinine"),
    "egfr": ("33914-3", "Estimated GFR"),
    "vitamin_d": ("1989-3", "Vitamin D (25-hydroxy)"),
    "vitamin_b12": ("2132-9", "Vitamin B12"),
    "waist_circumference": ("8280-0", "Waist circumference"),
}

OBSERVATION_ALIASES: dict[str, str] = {
    "ldl": "ldl_cholesterol",
    "ldl cholesterol": "ldl_cholesterol",
    "ldl-c": "ldl_cholesterol",
    "a1c": "hba1c",
    "hba1c": "hba1c",
    "hemoglobin a1c": "hba1c",
    "bmi": "bmi",
    "systolic": "systolic_bp",
    "diastolic": "diastolic_bp",
    "lp(a)": "lipoprotein_a",
}


def ldl_mg_dl(value: float, unit: str) -> float:
    """Normalize an LDL value to mg/dL."""
    if "mmol" in (unit or "").lower():
        return value * 38.67
    return value
