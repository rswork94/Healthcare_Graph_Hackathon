"""Remove the vendor files JMeter copies into its HTML dashboard but the dashboard never loads.

``jmeter -e -o <dir>`` copies the whole sb-admin-2 theme with its bower components:
READMEs, LESS and SCSS sources, bower and npm manifests, unminified duplicates. This
keeps every file under ``sbadmin2-1.0.7/`` that a dashboard page (``src``/``href``) or
a loaded stylesheet (``url(...)``) references, and deletes the rest. JMeter's own
``content/`` folder and the data files are left alone. ``make load-jmeter`` runs it
after the dashboard is generated::

    uv run python tests/load/prune_jmeter_html.py tests/load/results/jmeter_html
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

VENDOR = "sbadmin2-1.0.7"
_ATTR = re.compile(r"""(?:src|href)\s*=\s*["']([^"'#?]+)""")
_URL = re.compile(r"""url\(\s*["']?([^"')#?]+)""")


def referenced(root: Path) -> set[Path]:
    """Files the pages load, and the files those stylesheets load in turn."""
    keep: set[Path] = set()
    for page in root.rglob("*.html"):
        for ref in _ATTR.findall(page.read_text(encoding="utf-8", errors="replace")):
            if "://" in ref or ref.startswith(("data:", "javascript:", "mailto:")):
                continue
            target = (page.parent / ref).resolve()
            if target.is_file():
                keep.add(target)
    for sheet in [p for p in keep if p.suffix == ".css"]:
        for ref in _URL.findall(sheet.read_text(encoding="utf-8", errors="replace")):
            if ref.startswith("data:"):
                continue
            target = (sheet.parent / ref).resolve()
            if target.is_file():
                keep.add(target)
    return keep


def prune(root: Path) -> list[Path]:
    vendor = root / VENDOR
    if not vendor.is_dir():
        return []
    keep = referenced(root)
    removed = [path for path in sorted(vendor.rglob("*")) if path.is_file() and path.resolve() not in keep]
    for path in removed:
        path.unlink()
    for folder in sorted((p for p in vendor.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)):
        if not any(folder.iterdir()):
            folder.rmdir()
    return removed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("dashboard", type=Path, help="the folder jmeter -o wrote")
    args = parser.parse_args(argv)
    removed = prune(args.dashboard)
    kept = sum(1 for p in (args.dashboard / VENDOR).rglob("*") if p.is_file())
    print(f"{args.dashboard}: removed {len(removed)} unused vendor files, kept {kept}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
