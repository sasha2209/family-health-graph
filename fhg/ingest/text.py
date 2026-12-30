"""Parse free-text family history into structured relatives and conditions.

Handles the way people actually describe family history, e.g.::

    My mom was diagnosed with breast cancer at 46.
    My mother's sister had ovarian cancer in her late 50s.
    Dad had a heart attack at 51 and also has type 2 diabetes.
    Grandpa on my father's side died of colon cancer when he was 72.
    My mother and sister both have high cholesterol.

The parser is deterministic and conservative: anything it is unsure about is
left unset (e.g. unknown age) rather than guessed, and the API offers a
preview mode so the user can confirm before anything is saved.
"""
from __future__ import annotations

import re
from typing import Optional

from ..models import Condition, FamilyMember, HealthProfile, Relationship
from ..terminology import clean_text, find_conditions

_PARENT = {"mother": ("mother", "mom", "mum", "mommy"), "father": ("father", "dad", "daddy")}
_SIDE_OF = {"mother": "maternal", "father": "paternal"}

_BASE_WORDS: dict[str, Relationship] = {
    "maternal grandmother": Relationship.MATERNAL_GRANDMOTHER,
    "maternal grandfather": Relationship.MATERNAL_GRANDFATHER,
    "paternal grandmother": Relationship.PATERNAL_GRANDMOTHER,
    "paternal grandfather": Relationship.PATERNAL_GRANDFATHER,
    "maternal aunt": Relationship.MATERNAL_AUNT,
    "maternal uncle": Relationship.MATERNAL_UNCLE,
    "paternal aunt": Relationship.PATERNAL_AUNT,
    "paternal uncle": Relationship.PATERNAL_UNCLE,
    "maternal cousin": Relationship.MATERNAL_COUSIN,
    "paternal cousin": Relationship.PATERNAL_COUSIN,
    "half-sister": Relationship.HALF_SISTER,
    "half sister": Relationship.HALF_SISTER,
    "half-brother": Relationship.HALF_BROTHER,
    "half brother": Relationship.HALF_BROTHER,
    "grandmother": Relationship.GRANDMOTHER,
    "grandma": Relationship.GRANDMOTHER,
    "granny": Relationship.GRANDMOTHER,
    "grandfather": Relationship.GRANDFATHER,
    "grandpa": Relationship.GRANDFATHER,
    "aunt": Relationship.AUNT,
    "auntie": Relationship.AUNT,
    "uncle": Relationship.UNCLE,
    "cousin": Relationship.COUSIN,
    "niece": Relationship.NIECE,
    "nephew": Relationship.NEPHEW,
    "sister": Relationship.SISTER,
    "brother": Relationship.BROTHER,
    "daughter": Relationship.DAUGHTER,
    "son": Relationship.SON,
}
for _p, _words in _PARENT.items():
    for _w in _words:
        _BASE_WORDS[_w] = Relationship(_p)

# "<parent>'s <relative>" -> sided relationship
_POSSESSIVE_TARGETS = {
    "mother": "grandmother", "mom": "grandmother", "mum": "grandmother",
    "father": "grandfather", "dad": "grandfather",
    "sister": "aunt", "brother": "uncle",
}
for _p, _words in _PARENT.items():
    side = _SIDE_OF[_p]
    for _w in _words:
        for _target, _rel in _POSSESSIVE_TARGETS.items():
            _BASE_WORDS[f"{_w}'s {_target}"] = Relationship(f"{side}_{_rel}")

_REL_PHRASES = sorted(_BASE_WORDS, key=len, reverse=True)
_REL_RE = re.compile("|".join(rf"\b{re.escape(p)}\b" for p in _REL_PHRASES))

_SIDE_RE = re.compile(
    r"(?:on\s+)?(?:my\s+|the\s+)?(?:(mother|mom|mum|father|dad)'s|(maternal|paternal))\s+side"
)
_DISTINCT_RE = re.compile(r"(?:other|another|second|older|younger|oldest|youngest|twin)\s+$")
_SELF_RE = re.compile(r"(?<![a-z'])(i|i've|i'm|me|myself)(?![a-z'])")
_DECEASED_RE = re.compile(r"\b(died|passed away|passed|deceased|death)\b")
# "BP" / "high BP" as said in India means high blood pressure, but not "BP 140/90" (a reading). Only here, in typed
# family history: lab reports go through fhg/documents, where "BP" is a measurement.
_READING = r"(?!\s*(?:[:=-]|\b(?:is|was|of|reading|level|at)\b)?\s*\d)"
_BP_RE = re.compile(rf"\b(?:high\s+)?b\.?p\b\.?{_READING}", re.I)
# Likewise "sugar" = diabetes, but not "blood sugar 110" or "fasting sugar".
_SUGAR_RE = re.compile(rf"(?<!blood )(?<!fasting )(?<!random )\b(?:high\s+)?sugar\b{_READING}", re.I)
# "my brother and I", "I and my mother": you, named together with relatives.
_SELF_WITH_RE = re.compile(r"(?:\b(?:and|&)\s+)(i)(?![a-z'])|(?<![a-z'])(i)(?=\s+(?:and|&)\s)")
_SELF = object()
_SAME_RE = re.compile(r"\b(so did|so does|so has|too|as well|also|same)\b")

_AGE_PATTERNS: list[tuple[re.Pattern, bool]] = [
    (re.compile(r"\b(?:at|aged?|age of)\s+(?:about|around|roughly|approximately|~)\s*(\d{1,3})\b"), True),
    (re.compile(r"\b(?:at|aged?|age of)\s+(?:age\s+)?(\d{1,3})\b"), False),
    (re.compile(r"\bwhen (?:she|he|they) (?:was|were) (?:about |around )?(\d{1,3})\b"), False),
    (re.compile(r"\((?:age\s*|aged\s*)?(\d{1,3})\)"), False),
]
_DECADE_RE = re.compile(r"\bin (?:her|his|their) (early |mid |mid-|late )?(\d)0'?s\b")
_DECADE_OFFSET = {"early ": 2, "mid ": 5, "mid-": 5, "late ": 8, None: 5}

_SINGULAR = {
    Relationship.MOTHER, Relationship.FATHER,
    Relationship.MATERNAL_GRANDMOTHER, Relationship.MATERNAL_GRANDFATHER,
    Relationship.PATERNAL_GRANDMOTHER, Relationship.PATERNAL_GRANDFATHER,
}

_UNSIDED_TO_SIDED = {
    Relationship.GRANDMOTHER: "grandmother",
    Relationship.GRANDFATHER: "grandfather",
    Relationship.AUNT: "aunt",
    Relationship.UNCLE: "uncle",
    Relationship.COUSIN: "cousin",
}


def _find_age(segment: str) -> tuple[Optional[int], bool]:
    for pattern, estimated in _AGE_PATTERNS:
        m = pattern.search(segment)
        if m:
            age = int(m.group(1))
            if 0 < age < 120:
                return age, estimated
    m = _DECADE_RE.search(segment)
    if m:
        return int(m.group(2)) * 10 + _DECADE_OFFSET[m.group(1)], True
    return None, False


def parse_relationship(text: str) -> Optional[Relationship]:
    """Parse a relationship label such as 'Maternal Aunt' or "mom's mom"."""
    raw = text.strip().lower()
    try:
        return Relationship(raw.replace(" ", "_").replace("-", "_"))
    except ValueError:
        pass
    cleaned = clean_text(raw)
    side_m = _SIDE_RE.search(cleaned)
    side = None
    if side_m:
        side = side_m.group(2) or _SIDE_OF["mother" if side_m.group(1) in _PARENT["mother"] else "father"]
        cleaned = cleaned[: side_m.start()] + cleaned[side_m.end():]
    m = _REL_RE.search(cleaned)
    if not m:
        return None
    rel = _BASE_WORDS[m.group(0)]
    if side and rel in _UNSIDED_TO_SIDED:
        rel = Relationship(f"{side}_{_UNSIDED_TO_SIDED[rel]}")
    return rel


def parse_family_history_text(text: str) -> HealthProfile:
    """Return a profile fragment containing what the text describes (English, Hindi or Hinglish)."""
    from ..i18n import normalize_family_text

    text = _SUGAR_RE.sub("diabetes", _BP_RE.sub("high blood pressure", normalize_family_text(text)))
    fragment = HealthProfile()
    members: list[FamilyMember] = []

    def get_member(rel: Relationship, distinct: bool) -> FamilyMember:
        if not distinct or rel in _SINGULAR:
            for m in members:
                if m.relationship == rel:
                    return m
        member = FamilyMember(relationship=rel, source="text")
        members.append(member)
        return member

    for raw_sentence in re.split(r"[.\n;!?]+", text):
        sentence = clean_text(raw_sentence).strip()
        if not sentence:
            continue

        side = None
        side_m = _SIDE_RE.search(sentence)
        if side_m:
            word = side_m.group(1)
            side = side_m.group(2) or ("maternal" if word in _PARENT["mother"] else "paternal")
            # Blank out the side phrase so "mother's" there is not read as a relative.
            sentence = sentence[: side_m.start()] + " " * (side_m.end() - side_m.start()) + sentence[side_m.end():]

        conditions = find_conditions(sentence)
        if not conditions:
            continue

        # Each relative mention, and relatives named together ("my mother and father") as one group: a condition
        # belongs to the group it's said about, not to every relative in the sentence.
        groups: list[tuple[int, int, list]] = []          # (start, end, members); _SELF is you
        mentions = [(m.start(), m.end(), m) for m in _REL_RE.finditer(sentence)]
        if mentions:
            mentions += [(m.start(m.lastindex), m.end(m.lastindex), None) for m in _SELF_WITH_RE.finditer(sentence)]
        for start_, end_, m in sorted(mentions, key=lambda x: x[0]):
            if m is None:
                member = _SELF
            else:
                rel = _BASE_WORDS[m.group(0)]
                if side and rel in _UNSIDED_TO_SIDED:
                    rel = Relationship(f"{side}_{_UNSIDED_TO_SIDED[rel]}")
                distinct = bool(_DISTINCT_RE.search(sentence[max(0, m.start() - 12): m.start()]))
                member = get_member(rel, distinct)
            m_start, m_end = start_, end_
            joined = groups and not any(groups[-1][1] <= c[2] < m_start for c in conditions)
            if joined:
                start, _end, mems = groups[-1]
                groups[-1] = (start, m_end, mems if member in mems else [*mems, member])
            else:
                groups.append((m_start, m_end, [member]))

        is_self = not groups and bool(_SELF_RE.search(sentence))
        if not groups and not is_self:
            continue

        # "Diabetes in mother and heart disease in father": conditions come before the relative they're about.
        before = bool(groups) and conditions[0][2] < groups[0][0]

        def group_of(cond_start: int) -> int:
            if before:
                return next((g for g, (gs, _, _) in enumerate(groups) if gs > cond_start), len(groups) - 1)
            return max((g for g, (gs, _, _) in enumerate(groups) if gs <= cond_start), default=0)

        def span(g: int) -> tuple[int, int]:
            """The part of the sentence about group ``g``."""
            if before:
                return (groups[g - 1][1] if g else 0), groups[g][1]
            return (groups[g][0] if g else 0), (groups[g + 1][0] if g + 1 < len(groups) else len(sentence))

        per_group: dict[int, list[Condition]] = {}
        for i, (category, matched, start, end) in enumerate(conditions):
            g = group_of(start) if groups else None
            limit = conditions[i + 1][2] if i + 1 < len(conditions) else len(sentence)
            if g is not None and not before:
                limit = min(limit, span(g)[1])
            age, estimated = _find_age(sentence[end:limit])
            if age is None and (sum(1 for c in conditions if (group_of(c[2]) if groups else None) == g) == 1):
                lo, hi = span(g) if groups else (0, len(sentence))
                age, estimated = _find_age(sentence[lo:hi])
            cond = Condition(name=matched, category=category, onset_age=age, age_estimated=estimated, source="text")
            if is_self:
                fragment.conditions.append(cond)
            else:
                per_group.setdefault(g, []).append(cond)

        # "...and so did my uncle": a later relative with no condition of their own shares the previous one's.
        for g in range(1, len(groups)):
            last_end = max((c[3] for c in conditions if group_of(c[2]) == g - 1), default=groups[g][0])
            if g not in per_group and g - 1 in per_group and _SAME_RE.search(sentence[last_end:span(g)[1]]):
                per_group[g] = [c.model_copy(update={"onset_age": None, "age_estimated": False}) for c in per_group[g - 1]]

        for g, conds in per_group.items():
            lo, hi = span(g) if len(groups) > 1 else (0, len(sentence))
            deceased = bool(_DECEASED_RE.search(sentence[lo:hi]))
            for member in groups[g][2]:
                if member is _SELF:
                    for cond in conds:
                        if not any(c.category == cond.category for c in fragment.conditions):
                            fragment.conditions.append(cond.model_copy())
                    continue
                for cond in conds:
                    if any(c.category == cond.category for c in member.conditions):
                        continue
                    member.conditions.append(cond.model_copy())
                    if deceased:
                        member.deceased = True

    fragment.family = members
    return fragment
