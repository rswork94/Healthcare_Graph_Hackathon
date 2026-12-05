"""Knowledge-graph records: documents, chunks, triples, entities, edges, communities.

Field names that the case study fixes are kept verbatim: a triple is
``{"head", "relation", "tail", "provenance": Chunk_ID}`` and every stored record is
partitioned by ``hospital_tenant_id``.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from pydantic import Field

from hcgraph.schemas.common import Record, TenantId, utcnow


class NodeType(StrEnum):
    DRUG = "Drug"
    DRUG_CLASS = "DrugClass"
    CONDITION = "Condition"
    ENZYME = "Enzyme"
    ADVERSE_EVENT = "AdverseEvent"
    LAB_TEST = "LabTest"
    DOSE_RULE = "DoseRule"
    FORMULARY_TIER = "FormularyTier"
    PRIOR_AUTH_RULE = "PriorAuthRule"
    BILLING_CODE = "BillingCode"
    PROCEDURE = "Procedure"
    REGULATION = "Regulation"


class RelationType(StrEnum):
    INTERACTS_WITH = "INTERACTS_WITH"
    INHIBITS = "INHIBITS"
    METABOLIZED_BY = "METABOLIZED_BY"
    CAUSES = "CAUSES"
    CONTRAINDICATED_IN = "CONTRAINDICATED_IN"
    REQUIRES_DOSE_ADJUSTMENT = "REQUIRES_DOSE_ADJUSTMENT"
    MONITORED_BY = "MONITORED_BY"
    TREATS = "TREATS"
    REQUIRES_PRIOR_AUTH = "REQUIRES_PRIOR_AUTH"
    STEP_THERAPY_AFTER = "STEP_THERAPY_AFTER"
    COVERED_UNDER = "COVERED_UNDER"
    CODED_AS = "CODED_AS"
    BILLED_WITH = "BILLED_WITH"
    GOVERNED_BY = "GOVERNED_BY"
    #: Drug -> DrugClass. Added in M1 so class-level facts reach their member drugs.
    MEMBER_OF = "MEMBER_OF"
    #: DoseRule or PriorAuthRule -> Condition or LabTest: where the rule applies.
    APPLIES_TO = "APPLIES_TO"
    #: Drug -> Enzyme. Kept apart from INHIBITS: the two have opposite clinical effects.
    INDUCES = "INDUCES"


class DocumentStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    EFFECTIVE = "effective"
    SUPERSEDED = "superseded"
    QUARANTINED = "quarantined"


class DocumentFormat(StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    FHIR_JSON = "fhir_json"


class ChunkKind(StrEnum):
    TEXT = "text"
    TABLE = "table"


class EmbeddingLevel(StrEnum):
    """The three embedding levels of Step 4."""

    ENTITY = "entity"
    COMMUNITY = "community"
    CHUNK = "chunk"


class DocumentRecord(Record):
    doc_id: str
    hospital_tenant_id: TenantId
    title: str
    doc_type: str
    format: DocumentFormat
    source_uri: str
    version: int = Field(default=1, ge=1)
    content_hash: str
    status: DocumentStatus = DocumentStatus.EFFECTIVE
    effective_from: date | None = None
    effective_to: date | None = None
    review_due: date | None = None
    synthetic: bool = True


class Chunk(Record):
    chunk_id: str
    doc_id: str
    hospital_tenant_id: TenantId
    order: int = Field(ge=0)
    kind: ChunkKind = ChunkKind.TEXT
    header_path: list[str] = Field(default_factory=list)
    text: str
    token_count: int = Field(ge=0)
    wordpiece_count: int = Field(ge=0)
    content_hash: str
    #: Chunk -> entity pointers (the other direction lives on ``Entity.chunk_ids``).
    entity_ids: list[str] = Field(default_factory=list)


class Triple(Record):
    """One extracted fact. ``provenance`` is the Chunk_ID, as the case study requires."""

    head: str
    relation: RelationType
    tail: str
    provenance: str
    head_type: NodeType
    tail_type: NodeType
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    evidence_span: str = ""
    doc_id: str = ""
    #: Qualifiers that make the fact specific (dose, threshold, policy ID).
    attributes: dict[str, str] = Field(default_factory=dict)


class Entity(Record):
    """A canonical node, e.g. ``drug:rxnorm:11289`` or ``cond:icd10:N18.3``."""

    entity_id: str
    hospital_tenant_id: TenantId
    type: NodeType
    name: str
    aliases: list[str] = Field(default_factory=list)
    description: str = ""
    codes: dict[str, str] = Field(default_factory=dict)
    #: Entity -> chunk pointers.
    chunk_ids: list[str] = Field(default_factory=list)
    community_ids: list[str] = Field(default_factory=list)


class Edge(Record):
    edge_id: str
    hospital_tenant_id: TenantId
    head_id: str
    relation: RelationType
    tail_id: str
    weight: float = Field(default=1.0, ge=0.0)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    supporting_chunk_ids: list[str] = Field(default_factory=list)
    doc_ids: list[str] = Field(default_factory=list)
    attributes: dict[str, str] = Field(default_factory=dict)


class Community(Record):
    community_id: str
    hospital_tenant_id: TenantId
    level: int = Field(ge=0)
    parent_id: str | None = None
    entity_ids: list[str] = Field(default_factory=list)
    summary: str = ""


class ComponentVersions(Record):
    chunker: str
    extractor: str
    normalizer: str
    embedding_model: str
    embedding_dim: int
    extraction_prompt: str
    extraction_model: str


class IngestManifest(Record):
    """One per ingest run; stored in Blob next to the graph snapshot."""

    run_id: str
    graph_version: str
    parent_graph_version: str | None = None
    hospital_tenant_ids: list[TenantId]
    started_at: datetime = Field(default_factory=utcnow)
    finished_at: datetime | None = None
    #: doc_id -> content hash, for incremental re-ingest.
    document_hashes: dict[str, str] = Field(default_factory=dict)
    components: ComponentVersions
    hyperparameters: dict[str, float | int] = Field(default_factory=dict)
    counts: dict[str, int] = Field(default_factory=dict)
    quarantined_doc_ids: list[str] = Field(default_factory=list)
    failed_doc_ids: list[str] = Field(default_factory=list)
