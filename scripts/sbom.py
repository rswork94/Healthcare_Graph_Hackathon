"""Write the software bill of materials: CycloneDX 1.5 JSON of the locked runtime dependencies.

    uv run python scripts/sbom.py            # writes sbom/hcgraph.cdx.json
    uv run python scripts/sbom.py --check    # fails if the committed SBOM is out of date

The SBOM comes from ``uv export`` over ``uv.lock`` (runtime dependencies only,
no dev tools), so it lists exactly what a deployment installs, with the
distribution hashes. The timestamp is dropped and the serial number is derived
from the lockfile, so the file only changes when the dependencies do.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "sbom" / "hcgraph.cdx.json"


def build() -> str:
    exported = subprocess.run(
        [
            "uv",
            "export",
            "--format",
            "cyclonedx1.5",
            "--frozen",
            "--no-dev",
            "--preview-features",
            "sbom-export",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    bom = json.loads(exported)
    lock_digest = hashlib.sha256((ROOT / "uv.lock").read_bytes()).hexdigest()
    bom["serialNumber"] = f"urn:uuid:{uuid.UUID(lock_digest[:32])}"
    bom.get("metadata", {}).pop("timestamp", None)
    bom["components"] = sorted(bom.get("components", []), key=lambda c: c.get("bom-ref", ""))
    return json.dumps(bom, indent=1, sort_keys=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    document = build()
    count = len(json.loads(document).get("components", []))
    if args.check:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != document:
            print(f"{TARGET.relative_to(ROOT)} is out of date: run `make sbom`", file=sys.stderr)
            return 1
        print(f"{TARGET.relative_to(ROOT)} is up to date ({count} components)")
        return 0
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(document, encoding="utf-8")
    print(f"wrote {TARGET.relative_to(ROOT)}: {count} components")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
