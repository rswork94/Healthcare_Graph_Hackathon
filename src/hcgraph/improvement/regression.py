"""Regression cases: reviewed failures that every later evaluation must get right.

A curator triages a negative feedback item as ``regression`` with a note such as::

    expect: 30 days | thirty days
    cite: FORM-ALPHA-001
    forbid: not covered

The trace's scrubbed question and those checks become a case in
``tests/eval/regression.yaml``. ``hcgraph regression`` (``make regression``) and every
``hcgraph eval`` run the cases; ``tests/integration/test_improvement_loops.py`` shows a
case failing, then passing after a fix.
"""

from __future__ import annotations

import re
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

from hcgraph.graph.engine import QueryEngine
from hcgraph.improvement.evaluation import _clear_caches, fact_found, normalize_text
from hcgraph.schemas import QueryOverrides, QueryRequest
from hcgraph.schemas.lifecycle import RegressionCase, RegressionResult
from hcgraph.security import Principal, Role

REGRESSION_VERSION = "regression-1"
_DIRECTIVE = re.compile(r"^\s*(expect|cite|forbid)\s*:\s*(.+?)\s*$", re.IGNORECASE)
_lock = threading.Lock()


def parse_note(note: str) -> dict[str, list[Any]]:
    """The checks a triage note asks for. Other lines are kept as the case's note."""
    out: dict[str, list[Any]] = {"expect": [], "cite": [], "forbid": []}
    for line in note.splitlines():
        match = _DIRECTIVE.match(line)
        if match is None:
            continue
        kind, value = match[1].casefold(), match[2]
        if kind == "expect":
            alternatives = [a.strip() for a in value.split("|") if a.strip()]
            if alternatives:
                out["expect"].append(alternatives)
        else:
            out[kind] += [v.strip() for v in value.split(",") if v.strip()]
    return out


def free_text(note: str) -> str:
    return "\n".join(line for line in note.splitlines() if not _DIRECTIVE.match(line)).strip()


def load_cases(path: Path) -> list[RegressionCase]:
    if not path.exists():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cases = [RegressionCase.model_validate(c) for c in data.get("cases") or []]
    if len({c.id for c in cases}) != len(cases):
        raise ValueError(f"{path}: duplicate regression case IDs")
    return cases


def save_cases(path: Path, cases: Sequence[RegressionCase]) -> None:
    payload = {
        "version": REGRESSION_VERSION,
        "cases": [
            c.model_dump(mode="json", exclude={"schema_version"}, exclude_defaults=True) for c in cases
        ],
    }
    header = (
        "# Regression cases: reviewed failures every evaluation must keep getting right.\n"
        "# Added by feedback triage (POST /api/v1/feedback/{id}/triage) or by hand; run by\n"
        "# `make regression` and by every `hcgraph eval`. Questions are PHI-scrubbed text.\n"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    text = header + yaml.safe_dump(payload, sort_keys=False, allow_unicode=True, width=100)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def next_id(cases: Sequence[RegressionCase]) -> str:
    numbers = [int(c.id.split("-")[1]) for c in cases]
    return f"reg-{(max(numbers) + 1 if numbers else 1):04d}"


def add_case(path: Path, **fields: Any) -> RegressionCase:
    """Append a case with the next free ID. Raises ``ValueError`` when it has no check."""
    with _lock:
        cases = load_cases(path)
        case = RegressionCase(id=next_id(cases), **fields)
        if not (case.expect or case.cite or case.forbid):
            raise ValueError(
                "a regression case needs a check: add 'expect: <fact>', 'cite: <DOC-ID>' "
                "or 'forbid: <phrase>' to the note"
            )
        save_cases(path, [*cases, case])
        return case


def check(
    case: RegressionCase, answer: str, cited_docs: set[str]
) -> tuple[list[str], list[str], bool | None]:
    """``(missing facts, forbidden phrases found, an expected document cited)``."""
    normalized = normalize_text(answer)
    missing = [alts[0] for alts in case.expect if not fact_found(normalized, alts)]
    forbidden = [p for p in case.forbid if normalize_text(p) in normalized]
    cited = bool(cited_docs & set(case.cite)) if case.cite else None
    return missing, forbidden, cited


async def run_case(engine: QueryEngine, case: RegressionCase) -> RegressionResult:
    principal = Principal(key_id="regression", hospital_tenant_id=case.tenant, role=Role.VIEWER)
    request = QueryRequest(query=case.question, as_of=case.as_of, overrides=QueryOverrides(**case.overrides))
    response = await engine.answer(principal, request)
    missing, forbidden, cited = check(case, response.answer, {c.doc_id for c in response.citations})
    return RegressionResult(
        id=case.id,
        tenant=case.tenant,
        passed=not missing and not forbidden and cited is not False,
        answer_mode=response.answer_mode.value,
        missing=missing,
        forbidden_found=forbidden,
        cited_expected=cited,
        trace_id=response.trace_id,
    )


async def run_cases(
    engine: QueryEngine, cases: Sequence[RegressionCase], *, tenants: Sequence[str] | None = None
) -> dict[str, Any]:
    """Every case from an empty answer cache (a cached answer would hide a fix or a break)."""
    _clear_caches(engine)
    chosen = [c for c in cases if tenants is None or c.tenant in tenants]
    results = [await run_case(engine, c) for c in chosen]
    return {
        "cases": len(results),
        "passed": sum(1 for r in results if r.passed),
        "failed": [r.id for r in results if not r.passed],
        "results": [r.model_dump(mode="json", exclude={"schema_version"}) for r in results],
    }
