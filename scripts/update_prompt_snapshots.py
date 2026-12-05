"""Re-record tests/unit/snapshots/prompt_hashes.json after a deliberate prompt change.

Prefer adding a new version file (prompts/<name>.v<N+1>.md) over editing one in
place: traces and cached answers refer to prompts by version and hash.
"""

from __future__ import annotations

import json
from pathlib import Path

from hcgraph.prompts import prompt_identities

TARGET = Path(__file__).resolve().parents[1] / "tests" / "unit" / "snapshots" / "prompt_hashes.json"


def main() -> None:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    identities = prompt_identities()
    TARGET.write_text(json.dumps(identities, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for name, identity in identities.items():
        print(f"{name}: {identity}")
    print(f"wrote {TARGET}")


if __name__ == "__main__":
    main()
