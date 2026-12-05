"""commit-msg hook: enforce Conventional Commits (https://www.conventionalcommits.org)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

PATTERN = re.compile(
    r"^(feat|fix|docs|test|refactor|perf|build|ci|chore|revert)(\([a-z0-9_\-/]+\))?!?: .{3,}"
)


def main() -> int:
    first_line = Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()[0] if len(sys.argv) > 1 else ""
    if PATTERN.match(first_line) or first_line.startswith("Merge "):
        return 0
    print("commit message must follow Conventional Commits, for example:", file=sys.stderr)
    print("  feat(retrieval): add lexical rank to RRF", file=sys.stderr)
    print(f"got: {first_line!r}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
