"""Generate the synthetic corpus from data/seed/ground_truth.yaml.

    uv run python scripts/generate_corpus.py          # write data/raw and the gold triples
    uv run python scripts/generate_corpus.py --check  # fail if the committed corpus is stale

Outputs:
- data/raw/<tenant>/<doc_id>.<pdf|docx|json>   the documents
- data/raw/manifest.json                        what each document is (read by the ingest)
- tests/eval/gold/gold_triples.json             the facts each document states (read only by
                                                the audit and the evaluation, never by ingest)
- tests/eval/gold/canaries.json                 PHI canary tokens the audit searches for

The generator is deterministic: the same fact file gives the same text.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from corpus_gen.builders import REPO_ROOT, Built, Seed, build_all
from corpus_gen.writers import write_docx, write_fhir, write_pdf

from hcgraph.pipelines.blocks import blocks_to_markdown

RAW_DIR = REPO_ROOT / "data" / "raw"
GOLD_DIR = REPO_ROOT / "tests" / "eval" / "gold"
EXTENSIONS = {"pdf": "pdf", "docx": "docx", "fhir_json": "json"}


def _text_of(built: Built) -> str:
    if built.fhir is not None:
        return json.dumps(built.fhir, sort_keys=True, ensure_ascii=False)
    return blocks_to_markdown(built.blocks)


def manifest_entry(built: Built) -> dict[str, Any]:
    spec = built.spec
    name = f"{spec['doc_id']}.{EXTENSIONS[spec['format']]}"
    return {
        "doc_id": spec["doc_id"],
        "hospital_tenant_id": spec["tenant"],
        "title": spec["title"],
        "doc_type": spec["doc_type"],
        "format": spec["format"],
        "path": f"{spec['tenant']}/{name}",
        "status": spec.get("status", "effective"),
        "effective_from": spec.get("effective_from"),
        "effective_to": spec.get("effective_to"),
        "review_due": spec.get("review_due"),
        "fixture": spec.get("fixture"),
        "synthetic": True,
        # Hash of the generated text, not of the file bytes: stable across regeneration.
        "source_text_sha256": hashlib.sha256(_text_of(built).encode()).hexdigest(),
    }


def gold_payload(seed: Seed, documents: list[Built]) -> dict[str, Any]:
    by_doc: dict[str, Any] = {}
    for built in documents:
        triples = sorted({g.key() for g in built.gold})
        by_doc[built.spec["doc_id"]] = {
            "hospital_tenant_id": built.spec["tenant"],
            "status": built.spec.get("status", "effective"),
            "triples": [list(t) for t in triples],
        }
    return {
        "ground_truth_version": seed.gt["version"],
        "gazetteer_version": seed.gaz.version,
        "note": "INTERACTS_WITH is symmetric: its head and tail are stored in sorted order.",
        "documents": by_doc,
    }


def write_corpus(seed: Seed, documents: list[Built]) -> None:
    for built in documents:
        spec = built.spec
        folder = RAW_DIR / spec["tenant"]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{spec['doc_id']}.{EXTENSIONS[spec['format']]}"
        if built.fhir is not None:
            write_fhir(path, built.fhir)
        elif spec["format"] == "pdf":
            write_pdf(path, spec["doc_id"], built.blocks)
        else:
            write_docx(path, spec["doc_id"], built.blocks)
    manifest = {
        "ground_truth_version": seed.gt["version"],
        "as_of": seed.gt["as_of"],
        "tenants": seed.gt["tenants"],
        "documents": [manifest_entry(b) for b in documents],
    }
    (RAW_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    (GOLD_DIR / "gold_triples.json").write_text(
        json.dumps(gold_payload(seed, documents), indent=1) + "\n", encoding="utf-8"
    )
    (GOLD_DIR / "canaries.json").write_text(
        json.dumps(seed.gt["canaries"], indent=2) + "\n", encoding="utf-8"
    )


def check(seed: Seed, documents: list[Built]) -> int:
    """The committed manifest must match what the fact file generates now."""
    path = RAW_DIR / "manifest.json"
    if not path.exists():
        print("data/raw/manifest.json is missing; run scripts/generate_corpus.py")
        return 1
    committed = {d["doc_id"]: d["source_text_sha256"] for d in json.loads(path.read_text())["documents"]}
    current = {b.spec["doc_id"]: manifest_entry(b)["source_text_sha256"] for b in documents}
    stale = sorted(k for k in current if committed.get(k) != current[k]) + sorted(
        set(committed) - set(current)
    )
    if stale:
        print("corpus is stale; regenerate with scripts/generate_corpus.py:", ", ".join(stale))
        return 1
    print(f"corpus is up to date ({len(current)} documents)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="verify data/raw matches the fact file")
    args = parser.parse_args()
    seed = Seed()
    documents = build_all(seed)
    if args.check:
        return check(seed, documents)
    write_corpus(seed, documents)
    gold = sum(len({g.key() for g in b.gold}) for b in documents)
    words = sum(len(_text_of(b).split()) for b in documents if b.fhir is None)
    print(f"wrote {len(documents)} documents to {RAW_DIR.relative_to(REPO_ROOT)}")
    print(f"  {gold} gold triples (per document, de-duplicated), about {words:,} words of prose and tables")
    by_format: dict[str, int] = {}
    for built in documents:
        by_format[built.spec["format"]] = by_format.get(built.spec["format"], 0) + 1
    print("  formats:", ", ".join(f"{k}={v}" for k, v in sorted(by_format.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
