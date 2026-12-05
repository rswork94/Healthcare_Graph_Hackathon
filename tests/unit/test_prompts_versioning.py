from __future__ import annotations

import json
from pathlib import Path

import pytest

from hcgraph.config import Hyperparameters
from hcgraph.prompts import load_prompt, prompt_identities
from hcgraph.versioning import cache_namespace, provenance, version_tuple

SNAPSHOT = Path(__file__).parent / "snapshots" / "prompt_hashes.json"

COSTAR_VERBATIM = [
    "You are an Enterprise Healthcare Clinical & Regulatory AI Engine serving PwC Healthcare Advisory teams.",
    "Resolve multi-hop clinical protocol, drug safety, and reimbursement queries strictly from verified "
    "Knowledge Graph triples and source chunks.",
    "Structured, clinical, and audit-ready with inline graph/document citations "
    "([Source: Doc_ID | Node/Edge_ID]).",
    "Objective, authoritative, risk-aware, and compliant with medical governance standards.",
    "Hospital Chief Medical Officers, Clinical Compliance Auditors, and Healthcare Operations Leads.",
    "Evidence-grounded synthesis only; enforce PHI redaction and refuse diagnostic or "
    "prescription generation.",
]


def test_costar_prompt_uses_the_case_study_wording() -> None:
    text = load_prompt("costar").text
    for sentence in COSTAR_VERBATIM:
        assert sentence in text
    for heading in (
        "# C (Context)",
        "# O (Objective)",
        "# S (Style)",
        "# T (Tone)",
        "# A (Audience)",
        "# R (Response)",
    ):
        assert heading in text


def test_costar_static_part_comes_first_and_is_placeholder_free() -> None:
    """The static part must be byte-stable so provider prompt caching applies to it."""
    static, dynamic = load_prompt("costar").text.split("---DYNAMIC---")
    assert "{" not in static
    for placeholder in (
        "{hospital_tenant_id}",
        "{sre_state}",
        "{hop_radius}",
        "{evidence}",
        "{verifier_feedback}",
    ):
        assert placeholder in dynamic


def test_prompts_match_the_recorded_snapshot() -> None:
    """Editing a prompt changes its hash. Bump the version (new file) or re-record on purpose:
    `uv run python scripts/update_prompt_snapshots.py`."""
    recorded = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert prompt_identities() == recorded


def test_versions_resolve(tmp_path: Path) -> None:
    (tmp_path / "demo.v1.md").write_text("one", encoding="utf-8")
    (tmp_path / "demo.v2.md").write_text("two", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("ignored", encoding="utf-8")
    assert load_prompt("demo", prompts_dir=tmp_path).version == 2
    assert load_prompt("demo", 1, prompts_dir=tmp_path).text == "one"
    assert (
        load_prompt("demo", 1, prompts_dir=tmp_path).identity
        != load_prompt("demo", 2, prompts_dir=tmp_path).identity
    )
    assert list(prompt_identities(tmp_path)) == ["demo"]
    with pytest.raises(FileNotFoundError):
        load_prompt("demo", 3, prompts_dir=tmp_path)
    with pytest.raises(FileNotFoundError):
        load_prompt("missing", prompts_dir=tmp_path)


def test_version_tuple_and_provenance() -> None:
    versions = version_tuple(
        model="claude-opus-5-5", graph_version="graph-abc", hyperparameters=Hyperparameters()
    )
    assert versions.app and versions.git_sha
    assert set(versions.prompts) >= {"costar", "extraction", "guard", "rca"}
    record = provenance("trace-1", versions)
    assert (record.trace_id, record.graph_version, record.model) == (
        "trace-1",
        "graph-abc",
        "claude-opus-5-5",
    )
    assert record.config_snapshot_id == Hyperparameters().snapshot_id()


def test_cache_namespace_changes_with_graph_model_and_tenant() -> None:
    base = version_tuple(model="claude-opus-5-5", graph_version="graph-a")
    same = cache_namespace(base, "hosp_alpha")
    assert same == cache_namespace(
        version_tuple(model="claude-opus-5-5", graph_version="graph-a"), "hosp_alpha"
    )
    assert same != cache_namespace(
        version_tuple(model="claude-opus-5-5", graph_version="graph-b"), "hosp_alpha"
    )
    assert same != cache_namespace(
        version_tuple(model="claude-sonnet-5-5", graph_version="graph-a"), "hosp_alpha"
    )
    assert same != cache_namespace(base, "hosp_beta")
