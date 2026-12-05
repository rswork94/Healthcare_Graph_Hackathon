"""Graph quality metrics, including extraction accuracy against the fact file.

The gold triples are written by the corpus generator (tests/eval/gold). They are
read here and by the evaluation harness only: no ingest or query code path sees
them, and the caller passes the file explicitly.

Two precision figures are reported, because the gold list of a document holds
only the facts the generator planted in it:

- strict: an extracted triple counts only if that same document's gold list has it;
- corpus: it counts if any document the tenant can read states it. A sentence
  such as "Clarithromycin strongly inhibits CYP3A4" inside an interaction table
  is a true fact that is gold for the CYP reference, not for the table.

Extracted triples outside both lists are "unverified": new true facts or errors.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from hcgraph.schemas import Edge, Entity, Triple
from hcgraph.schemas.common import SHARED_TENANT
from hcgraph.schemas.ontology import SYMMETRIC_RELATIONS

Key = tuple[str, str, str]


def triple_key(head: str, relation: str, tail: str) -> Key:
    if relation in {r.value for r in SYMMETRIC_RELATIONS} and tail < head:
        head, tail = tail, head
    return (head, relation, tail)


def load_gold(path: Path) -> dict[str, dict[str, Any]]:
    """doc_id -> ``{"hospital_tenant_id", "status", "triples": set[Key]}``."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        doc_id: {
            "hospital_tenant_id": entry["hospital_tenant_id"],
            "status": entry.get("status", "effective"),
            "triples": {triple_key(*t) for t in entry["triples"]},
        }
        for doc_id, entry in payload["documents"].items()
    }


def _prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4)}


def score_extraction(
    triples: Iterable[Triple],
    gold: dict[str, dict[str, Any]],
    skip_doc_ids: Iterable[str] = (),
    only_doc_ids: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Score normalized triples (head and tail are canonical IDs) against the gold lists.

    ``only_doc_ids`` limits the score to the documents that were ingested; the
    other gold lists still count as known facts for the corpus precision.
    """
    skipped = set(skip_doc_ids)
    wanted = None if only_doc_ids is None else set(only_doc_ids)
    extracted: dict[str, set[Key]] = {}
    for triple in triples:
        extracted.setdefault(triple.doc_id, set()).add(
            triple_key(triple.head, triple.relation.value, triple.tail)
        )
    visible: dict[str, set[Key]] = {}
    for entry in gold.values():
        visible.setdefault(entry["hospital_tenant_id"], set()).update(entry["triples"])
    shared = visible.get(SHARED_TENANT, set())

    tp = fp = fn = corpus_true = 0
    by_relation: dict[str, Counter[str]] = {}
    per_document: dict[str, dict[str, Any]] = {}
    for doc_id, entry in sorted(gold.items()):
        if doc_id in skipped or (wanted is not None and doc_id not in wanted):
            continue
        want: set[Key] = entry["triples"]
        got = extracted.get(doc_id, set())
        known = want | shared | visible.get(entry["hospital_tenant_id"], set())
        hit, extra, missed = got & want, got - want, want - got
        true_elsewhere = {t for t in extra if t in known}
        tp, fp, fn = tp + len(hit), fp + len(extra), fn + len(missed)
        corpus_true += len(true_elsewhere)
        for label, group in (("tp", hit), ("fp", extra - true_elsewhere), ("fn", missed)):
            for _, relation, _ in group:
                by_relation.setdefault(relation, Counter())[label] += 1
        if want or got:
            per_document[doc_id] = {
                "gold": len(want),
                "extracted": len(got),
                "missed": len(missed),
                "unverified": len(extra - true_elsewhere),
                **_prf(len(hit), len(extra), len(missed)),
            }
    strict = _prf(tp, fp, fn)
    corpus = _prf(tp + corpus_true, fp - corpus_true, fn)
    return {
        "gold_triples": tp + fn,
        "extracted_triples": tp + fp,
        "strict": strict,
        "corpus": corpus,
        "unverified_triples": fp - corpus_true,
        "by_relation": {
            relation: {**dict(counts), **_prf(counts["tp"], counts["fp"], counts["fn"])}
            for relation, counts in sorted(by_relation.items())
        },
        "per_document": per_document,
    }


def graph_metrics(entities: Sequence[Entity], edges: Sequence[Edge]) -> dict[str, Any]:
    by_type = Counter(e.type.value for e in entities)
    by_relation = Counter(e.relation.value for e in edges)
    provisional = sum(1 for e in entities if e.codes.get("provisional") == "true")
    multi_source = sum(1 for e in edges if len(e.supporting_chunk_ids) > 1)
    return {
        "entities": len(entities),
        "edges": len(edges),
        "entities_by_type": dict(sorted(by_type.items())),
        "edges_by_relation": dict(sorted(by_relation.items())),
        "provisional_entities": provisional,
        "provisional_share": round(provisional / len(entities), 4) if entities else 0.0,
        "edges_with_several_supporting_chunks": multi_source,
        "mean_edge_weight": round(sum(e.weight for e in edges) / len(edges), 4) if edges else 0.0,
    }
