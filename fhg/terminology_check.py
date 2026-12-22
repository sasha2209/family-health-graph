"""Check the SNOMED CT codes in fhg/terminology.py against a SNOMED CT terminology server.

    python -m fhg.terminology_check                                  # the public HL7 server, tx.fhir.org
    python -m fhg.terminology_check --server https://<snowstorm>/fhir  # e.g. India's national release (NRCeS)

For each code it confirms that the code exists and isn't retired (inactive), and that its name still matches
SNOMED_DISPLAY. Run it when you add a condition, and once a year when a new SNOMED CT release comes out. The test
suite only checks each code's check digit, so CI works without a network.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from typing import Optional

from .terminology import CONCEPTS, SNOMED, SNOMED_DISPLAY

DEFAULT_SERVER = "https://tx.fhir.org/r4"


def lookup(server: str, code: str, timeout: float = 20) -> tuple[Optional[str], bool]:
    """(display, active) for a SNOMED CT code, from a FHIR terminology server's CodeSystem/$lookup."""
    url = f"{server.rstrip('/')}/CodeSystem/$lookup?" + urllib.parse.urlencode({"system": SNOMED, "code": code})
    req = urllib.request.Request(url, headers={"Accept": "application/fhir+json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        params = json.load(resp).get("parameter", [])
    display = next((p.get("valueString") for p in params if p.get("name") == "display"), None)
    inactive = any(p.get("name") == "property"
                   and any(x.get("valueCode") == "inactive" for x in p.get("part", []))
                   and any(x.get("valueBoolean") is True for x in p.get("part", [])) for p in params)
    return display, not inactive


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m fhg.terminology_check", description=__doc__.split("\n\n")[0])
    ap.add_argument("--server", default=DEFAULT_SERVER, help="FHIR terminology server base URL")
    args = ap.parse_args(argv)
    problems = 0
    for concept in CONCEPTS:
        for code in concept.snomed_codes:
            try:
                display, active = lookup(args.server, code)
            except Exception as exc:  # network or server error: report, keep going
                print(f"?  {code:<12} {concept.category}: lookup failed ({exc})")
                problems += 1
                continue
            ours = SNOMED_DISPLAY.get(code)
            if display is None:
                print(f"✗  {code:<12} {concept.category}: not found")
            elif not active:
                print(f"✗  {code:<12} {concept.category}: inactive (retired): {display}")
            elif ours != display:
                print(f"!  {code:<12} {concept.category}: name is now {display!r} (we have {ours!r})")
            else:
                print(f"✓  {code:<12} {display}")
                continue
            problems += 1
    print(f"\n{problems} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
