"""Check the gazetteer's RxCUIs and ICD-10-CM codes against public NLM services.

    uv run python scripts/verify_terminology.py          # check and write the record
    uv run python scripts/verify_terminology.py --quiet  # only print problems

Sources (no account needed, only drug names and codes are sent):
- RxNav REST API      https://rxnav.nlm.nih.gov/REST
- Clinical Tables API https://clinicaltables.nlm.nih.gov/api/icd10cm/v3

Writes data/terminology/verification.json so the repository records what was
checked and when. Exits 1 if any code does not match. CPT codes are not checked:
there is no free CPT service (see the note at the top of gazetteer.yaml).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
GAZETTEER = REPO_ROOT / "data" / "terminology" / "gazetteer.yaml"
RECORD = REPO_ROOT / "data" / "terminology" / "verification.json"
RXNAV = "https://rxnav.nlm.nih.gov/REST"
ICD10 = "https://clinicaltables.nlm.nih.gov/api/icd10cm/v3/search"
HEADERS = {"User-Agent": "terminology-check/1.0"}


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _same_drug(expected: str, actual: str) -> bool:
    """RxNorm writes combinations as 'a / b'; order and separators may differ."""
    return sorted(_norm(expected).split()) == sorted(_norm(actual).split())


def check_drug(client: httpx.Client, drug: dict[str, Any]) -> dict[str, Any]:
    name = str(drug.get("name") or drug["key"])
    rxcui = str(drug["rxcui"])
    out: dict[str, Any] = {"key": drug["key"], "name": name, "rxcui": rxcui}
    resp = client.get(f"{RXNAV}/rxcui/{rxcui}/properties.json")
    props = (resp.json() or {}).get("properties") if resp.status_code == 200 else None
    if props:
        out["rxnorm_name"] = props.get("name", "")
        out["tty"] = props.get("tty", "")
        out["ok"] = _same_drug(name, out["rxnorm_name"]) and out["tty"] in {"IN", "MIN", "PIN"}
    else:
        out["ok"] = False
        out["rxnorm_name"] = None
    if not out["ok"]:
        found = client.get(f"{RXNAV}/rxcui.json", params={"name": name.replace("/", " / "), "search": 2})
        ids = ((found.json() or {}).get("idGroup") or {}).get("rxnormId") or []
        out["suggested_rxcui"] = ids
    return out


def check_condition(client: httpx.Client, cond: dict[str, Any]) -> dict[str, Any]:
    code = str(cond["icd10"])
    out: dict[str, Any] = {"key": cond["key"], "name": cond["name"], "icd10": code}
    resp = client.get(ICD10, params={"sf": "code", "terms": code, "maxList": 20})
    rows = resp.json()[3] if resp.status_code == 200 else []
    exact = [row for row in rows if row[0] == code]
    out["ok"] = bool(exact)
    out["icd10_name"] = exact[0][1] if exact else None
    if not exact:
        out["nearby"] = [row[0] for row in rows][:8]
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--quiet", action="store_true", help="only print problems")
    args = parser.parse_args()

    gazetteer = yaml.safe_load(GAZETTEER.read_text(encoding="utf-8"))
    with httpx.Client(timeout=20.0, headers=HEADERS) as client:
        drugs = [check_drug(client, d) for d in gazetteer["drugs"]]
        conditions = [check_condition(client, c) for c in gazetteer["conditions"]]

    bad_drugs = [d for d in drugs if not d["ok"]]
    bad_conditions = [c for c in conditions if not c["ok"]]
    for d in drugs:
        if not d["ok"]:
            print(
                f"DRUG  {d['key']}: RxCUI {d['rxcui']} is {d['rxnorm_name']!r} ({d.get('tty')}); "
                f"expected {d['name']!r}; RxNav suggests {d.get('suggested_rxcui')}"
            )
        elif not args.quiet:
            print(f"ok    {d['rxcui']:>8}  {d['rxnorm_name']}")
    for c in conditions:
        if not c["ok"]:
            print(f"ICD10 {c['key']}: {c['icd10']} not found; nearby {c.get('nearby')}")
        elif not args.quiet:
            print(f"ok    {c['icd10']:>8}  {c['icd10_name']}")

    record = {
        "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "gazetteer_version": gazetteer["version"],
        "sources": {"rxnorm": RXNAV, "icd10cm": ICD10},
        "drugs_checked": len(drugs),
        "drugs_ok": len(drugs) - len(bad_drugs),
        "conditions_checked": len(conditions),
        "conditions_ok": len(conditions) - len(bad_conditions),
        "cpt_checked": 0,
        "drugs": drugs,
        "conditions": conditions,
    }
    RECORD.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(
        f"\ndrugs {record['drugs_ok']}/{record['drugs_checked']} ok, "
        f"conditions {record['conditions_ok']}/{record['conditions_checked']} ok; "
        f"wrote {RECORD.relative_to(REPO_ROOT)}"
    )
    return 1 if bad_drugs or bad_conditions else 0


if __name__ == "__main__":
    sys.exit(main())
