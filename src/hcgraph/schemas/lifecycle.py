"""Graph lifecycle, evaluation history and the improvement loops (M8, M9).

Two kinds of record live here:

- API contracts: the version list, the graph diff, the pointer move of a promotion
  or rollback, stored evaluation runs, KPI history, sweeps, feedback triage,
  the curation queue and the gap and drift reports;
- stored records: the per-tenant version registry and the curator's overrides.

They are new contracts (``schema_version`` 1 like every other record); no existing
contract changed shape, so no upgrade path is needed.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import Field

from hcgraph.schemas.common import Record, TenantId, utcnow

#: A graph version as the ingest pipeline writes it (``g-`` and twelve hex digits). Curator
#: overrides add ``+cur<N>`` to the served version, never to a registered one.
GRAPH_VERSION_PATTERN = r"^g-[0-9a-f]{6,40}$"

VersionStatus = Literal["active", "candidate", "retired"]


# ----------------------------------------------------------------------------
# Graph lifecycle
# ----------------------------------------------------------------------------


class GateStatus(Record):
    """The evaluation gate of one graph version: not run (``None``), passed or failed."""

    passed: bool | None = None
    #: Name of the stored evaluation run that decided it.
    run: str | None = None


class VersionEntry(Record):
    """One registered graph version of a tenant (stored)."""

    graph_version: str
    created_at: datetime = Field(default_factory=utcnow)
    status: VersionStatus = "candidate"
    #: Partition -> the version of that partition served with this graph version
    #: (the tenant's own partition and the shared library).
    partitions: dict[str, str] = Field(default_factory=dict)
    entities: int = 0
    edges: int = 0
    documents: int = 0
    gate: GateStatus = Field(default_factory=GateStatus)
    #: Where the version was found: ``store``, ``blob`` or ``bundled``.
    source: str = ""


class Activation(Record):
    """One move of the active pointer."""

    graph_version: str
    at: datetime = Field(default_factory=utcnow)
    action: Literal["bootstrap", "promote", "rollback"]
    actor: str = ""


class TenantVersions(Record):
    """The version registry of one tenant (stored as one JSON file)."""

    hospital_tenant_id: TenantId
    active: str | None = None
    versions: list[VersionEntry] = Field(default_factory=list)
    history: list[Activation] = Field(default_factory=list)
    #: Versions a rollback returns to, most recent last.
    previous: list[str] = Field(default_factory=list)

    def entry(self, graph_version: str) -> VersionEntry | None:
        return next((v for v in self.versions if v.graph_version == graph_version), None)


class GraphVersionInfo(Record):
    graph_version: str
    created_at: datetime
    status: VersionStatus
    entities: int = 0
    edges: int = 0
    documents: int = 0
    gate: GateStatus = Field(default_factory=GateStatus)


class VersionsResponse(Record):
    active: str
    versions: list[GraphVersionInfo] = Field(default_factory=list)


class EdgeRef(Record):
    edge_id: str
    head: str
    relation: str
    tail: str


class GraphDiff(Record):
    """What changed between two graph versions of the tenant's view (shared library plus its own)."""

    from_version: str
    to_version: str
    entities_added: list[str] = Field(default_factory=list)
    entities_removed: list[str] = Field(default_factory=list)
    edges_added: list[EdgeRef] = Field(default_factory=list)
    edges_removed: list[EdgeRef] = Field(default_factory=list)
    #: Same edge ID, different evidence: documents, passages, confidence or attributes.
    edges_changed: list[EdgeRef] = Field(default_factory=list)
    #: Documents added, removed, or with a new content hash, status or effective dates.
    documents_changed: list[str] = Field(default_factory=list)


class PromoteRequest(Record):
    graph_version: str = Field(pattern=GRAPH_VERSION_PATTERN)


class RollbackRequest(Record):
    pass


class PointerMove(Record):
    active: str
    previous: str | None = None


# ----------------------------------------------------------------------------
# Evaluation history
# ----------------------------------------------------------------------------


class EvalRunInfo(Record):
    name: str
    run_at: str
    mode: str
    splits: list[str] = Field(default_factory=list)
    golden_version: str = ""
    #: The stored run's gate: metric -> ``{"value", "threshold", "pass"}``.
    gate: dict[str, Any] = Field(default_factory=dict)


class KpiPoint(Record):
    run_at: str
    name: str
    mode: str
    #: ``eval`` (a full evaluation run), ``graph_gate``, ``continuous_gate`` or ``shadow``.
    kind: str = "eval"
    graph_versions: dict[str, str] = Field(default_factory=dict)
    prompt_version: str | None = None
    model: str = ""
    context_recall: float | None = None
    faithfulness: float | None = None
    multi_hop_accuracy: float | None = None
    token_reduction: float | None = None
    gate_pass: bool | None = None


class SweepPoint(Record):
    max_hops: int
    prune_top_k_edges: int
    rrf_k: int
    cache_cosine_threshold: float
    context_recall: float | None = None
    #: Against the unpruned k-hop context of the same radius, so it grows with the radius
    #: (the baseline grows); settings are compared on ``sent_tokens_per_question``.
    token_reduction: float | None = None
    sent_tokens_per_question: float | None = None
    p95_ms: float | None = None
    key_fact_recall: float | None = None
    #: Cache stage only. Half the questions are cached, then every question is asked reworded:
    #: ``cache_hit_ratio`` is the share of the cached half served from the cache,
    #: ``foreign_cache_hits`` counts the other half served another question's answer, and
    #: ``wrong_cache_hits`` those of them that lost a key fact the uncached answer had.
    cache_hit_ratio: float | None = None
    foreign_cache_hits: int | None = None
    wrong_cache_hits: int | None = None
    #: ``retrieval`` (the hop, pruning and fusion grid) or ``cache`` (the threshold scan).
    stage: Literal["retrieval", "cache"] = "retrieval"
    on_frontier: bool = False


class SweepRecommendation(SweepPoint):
    reason: str = ""


class SweepResult(Record):
    run_at: str
    points: list[SweepPoint] = Field(default_factory=list)
    recommended: SweepRecommendation
    mode: str = "mock"
    splits: list[str] = Field(default_factory=list)
    questions: int = 0
    #: The configuration in force when the sweep ran (a person applies the recommendation).
    current: dict[str, float | int] = Field(default_factory=dict)


# ----------------------------------------------------------------------------
# Feedback and regression
# ----------------------------------------------------------------------------

FeedbackStatus = Literal["new", "regression", "dismissed"]


class FeedbackItem(Record):
    feedback_id: str
    trace_id: str
    rating: int
    reason: str = ""
    status: FeedbackStatus = "new"
    created_at: datetime


class TriageRequest(Record):
    decision: Literal["regression", "dismiss"]
    #: Free text. Lines ``expect: <fact>`` (alternatives separated by ``|``), ``cite: <DOC-ID>``
    #: and ``forbid: <phrase>`` become the checks of the regression case.
    note: str = Field(default="", max_length=1000)


class TriageResult(Record):
    feedback_id: str
    status: FeedbackStatus
    regression_case: str | None = None


class RegressionCase(Record):
    """A reviewed failure kept as a test (stored in ``tests/eval/regression.yaml``).

    The question is the trace's PHI-scrubbed text. A case passes when the answer states
    every ``expect`` fact (one of its alternatives), cites one of ``cite`` when given,
    and contains none of ``forbid``.
    """

    id: str = Field(pattern=r"^reg-[0-9]{4,}$")
    tenant: TenantId
    question: str = Field(min_length=3, max_length=2000)
    expect: list[list[str]] = Field(default_factory=list)
    cite: list[str] = Field(default_factory=list)
    forbid: list[str] = Field(default_factory=list)
    as_of: date | None = None
    overrides: dict[str, int] = Field(default_factory=dict)
    #: Where it came from: ``feedback <id> (trace <id>)`` or ``seed``.
    source: str = ""
    note: str = ""
    added_at: datetime = Field(default_factory=utcnow)


class RegressionResult(Record):
    id: str
    tenant: str
    passed: bool
    answer_mode: str
    missing: list[str] = Field(default_factory=list)
    forbidden_found: list[str] = Field(default_factory=list)
    cited_expected: bool | None = None
    trace_id: str = ""


# ----------------------------------------------------------------------------
# Curation
# ----------------------------------------------------------------------------

CurationKind = Literal["low_confidence", "merge_candidate", "contradiction"]
CurationAction = Literal["approve", "reject", "merge", "resolve"]
CurationStatus = Literal["open", "approved", "rejected", "merged", "resolved"]


class CurationItem(Record):
    item_id: str
    kind: CurationKind
    summary: str
    edge_ids: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    confidence: float | None = None
    status: CurationStatus = "open"


class CurationQueue(Record):
    items: list[CurationItem] = Field(default_factory=list)


class CurationDecisionRequest(Record):
    item_id: str = Field(min_length=3, max_length=80)
    action: CurationAction
    note: str = Field(default="", max_length=1000)


class CurationOverride(Record):
    """A curator's decision, applied to the tenant's view each time its graph is loaded (stored)."""

    seq: int = Field(ge=1)
    item_id: str
    kind: CurationKind
    action: CurationAction
    hospital_tenant_id: TenantId
    #: For a merge: ``[keep, drop]``. For a contradiction: the winning edge first.
    edge_ids: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    summary: str = ""
    note: str = ""
    decided_by: str = ""
    decided_at: datetime = Field(default_factory=utcnow)


class CurationDecisionResult(Record):
    item_id: str
    status: CurationStatus
    override_seq: int
    #: The served graph version after the decision (``<graph version>+cur<seq>``).
    graph_version: str = ""


# ----------------------------------------------------------------------------
# Gap and drift reports
# ----------------------------------------------------------------------------


class ReportSection(Record):
    title: str
    items: list[dict[str, Any]] = Field(default_factory=list)


class ImprovementReport(Record):
    generated_at: datetime = Field(default_factory=utcnow)
    sections: list[ReportSection] = Field(default_factory=list)
