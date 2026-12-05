"""The graph ontology as data: which node types each relation may connect.

The validation node of the ingestion graph rejects a triple whose head or tail
type is not allowed here, and the extractor is then asked again with that
feedback. Canonical node IDs carry their type in the prefix, so a type can also
be read back from an ID.
"""

from __future__ import annotations

import math

from hcgraph.schemas.kg import NodeType, RelationType

_N = NodeType
_R = RelationType

_DRUGLIKE = frozenset({_N.DRUG, _N.DRUG_CLASS})
_RULES = frozenset({_N.DOSE_RULE, _N.PRIOR_AUTH_RULE})

#: relation -> (allowed head types, allowed tail types)
ONTOLOGY: dict[RelationType, tuple[frozenset[NodeType], frozenset[NodeType]]] = {
    _R.INTERACTS_WITH: (_DRUGLIKE, _DRUGLIKE),
    _R.INHIBITS: (_DRUGLIKE, frozenset({_N.ENZYME})),
    _R.INDUCES: (_DRUGLIKE, frozenset({_N.ENZYME})),
    _R.METABOLIZED_BY: (frozenset({_N.DRUG}), frozenset({_N.ENZYME})),
    _R.CAUSES: (_DRUGLIKE, frozenset({_N.ADVERSE_EVENT, _N.CONDITION})),
    _R.CONTRAINDICATED_IN: (_DRUGLIKE, frozenset({_N.CONDITION, _N.ADVERSE_EVENT})),
    _R.REQUIRES_DOSE_ADJUSTMENT: (frozenset({_N.DRUG}), frozenset({_N.DOSE_RULE})),
    _R.MONITORED_BY: (_DRUGLIKE | {_N.CONDITION}, frozenset({_N.LAB_TEST, _N.PROCEDURE})),
    _R.TREATS: (_DRUGLIKE, frozenset({_N.CONDITION})),
    _R.REQUIRES_PRIOR_AUTH: (frozenset({_N.DRUG, _N.PROCEDURE}), frozenset({_N.PRIOR_AUTH_RULE})),
    _R.STEP_THERAPY_AFTER: (frozenset({_N.DRUG}), _DRUGLIKE),
    _R.COVERED_UNDER: (frozenset({_N.DRUG, _N.PROCEDURE}), frozenset({_N.FORMULARY_TIER})),
    _R.CODED_AS: (
        frozenset({_N.PROCEDURE, _N.LAB_TEST, _N.CONDITION}),
        frozenset({_N.BILLING_CODE}),
    ),
    _R.BILLED_WITH: (frozenset({_N.BILLING_CODE}), frozenset({_N.BILLING_CODE, _N.CONDITION})),
    _R.GOVERNED_BY: (frozenset(NodeType) - {_N.REGULATION}, frozenset({_N.REGULATION})),
    _R.MEMBER_OF: (frozenset({_N.DRUG}), frozenset({_N.DRUG_CLASS})),
    _R.APPLIES_TO: (_RULES, frozenset({_N.CONDITION, _N.LAB_TEST})),
}

#: Relations where (a, r, b) and (b, r, a) are the same fact.
SYMMETRIC_RELATIONS: frozenset[RelationType] = frozenset({_R.INTERACTS_WITH})

#: Prior weight of a relation when ranking edges ("top 15 highest-weight edges").
#: Safety-critical and policy-deciding relations rank above background ones.
RELATION_PRIOR: dict[RelationType, float] = {
    _R.INTERACTS_WITH: 1.0,
    _R.CONTRAINDICATED_IN: 1.0,
    _R.REQUIRES_DOSE_ADJUSTMENT: 0.95,
    _R.REQUIRES_PRIOR_AUTH: 0.95,
    _R.APPLIES_TO: 0.9,
    _R.STEP_THERAPY_AFTER: 0.9,
    _R.CAUSES: 0.85,
    _R.INHIBITS: 0.85,
    _R.INDUCES: 0.85,
    _R.METABOLIZED_BY: 0.8,
    _R.GOVERNED_BY: 0.8,
    _R.BILLED_WITH: 0.8,
    _R.MONITORED_BY: 0.75,
    _R.COVERED_UNDER: 0.75,
    _R.CODED_AS: 0.7,
    _R.TREATS: 0.7,
    _R.MEMBER_OF: 0.5,
}

#: Canonical ID prefix -> node type (longest prefix first where they overlap).
ID_PREFIX_TYPES: dict[str, NodeType] = {
    "drug:": _N.DRUG,
    "class:": _N.DRUG_CLASS,
    "cond:": _N.CONDITION,
    "enzyme:": _N.ENZYME,
    "ae:": _N.ADVERSE_EVENT,
    "lab:": _N.LAB_TEST,
    "doserule:": _N.DOSE_RULE,
    "tier:": _N.FORMULARY_TIER,
    "pa:": _N.PRIOR_AUTH_RULE,
    "cpt:": _N.BILLING_CODE,
    "hcpcs:": _N.BILLING_CODE,
    "proc:": _N.PROCEDURE,
    "reg:": _N.REGULATION,
}


def node_type_of(entity_id: str) -> NodeType | None:
    """The node type encoded in a canonical ID, or ``None`` for an unknown prefix."""
    for prefix, node_type in ID_PREFIX_TYPES.items():
        if entity_id.startswith(prefix):
            return node_type
    return None


def relation_allows(relation: RelationType, head_type: NodeType, tail_type: NodeType) -> bool:
    heads, tails = ONTOLOGY[relation]
    return head_type in heads and tail_type in tails


def describe_ontology_violation(relation: RelationType, head_type: NodeType, tail_type: NodeType) -> str:
    """Feedback sentence handed back to the extractor."""
    heads, tails = ONTOLOGY[relation]
    return (
        f"{relation.value} cannot connect {head_type.value} -> {tail_type.value}; "
        f"allowed heads: {', '.join(sorted(t.value for t in heads))}; "
        f"allowed tails: {', '.join(sorted(t.value for t in tails))}"
    )


def edge_weight(confidence: float, supporting_chunks: int, relation: RelationType) -> float:
    """``confidence x ln(1 + supporting chunks) x relation prior`` (the "highest-weight" in edge pruning)."""
    return round(confidence * math.log1p(max(1, supporting_chunks)) * RELATION_PRIOR[relation], 6)


#: How a relation reads in a sentence: ``<head> <phrase> <tail>``.
RELATION_PHRASES: dict[RelationType, str] = {
    _R.INTERACTS_WITH: "interacts with",
    _R.INHIBITS: "inhibits",
    _R.INDUCES: "induces",
    _R.METABOLIZED_BY: "is metabolized by",
    _R.CAUSES: "can cause",
    _R.CONTRAINDICATED_IN: "is contraindicated in",
    _R.REQUIRES_DOSE_ADJUSTMENT: "requires the dose adjustment",
    _R.MONITORED_BY: "is monitored by",
    _R.TREATS: "treats",
    _R.REQUIRES_PRIOR_AUTH: "requires prior authorization under",
    _R.STEP_THERAPY_AFTER: "is covered only after step therapy with",
    _R.COVERED_UNDER: "is covered under",
    _R.CODED_AS: "is coded as",
    _R.BILLED_WITH: "is billed with",
    _R.GOVERNED_BY: "is governed by",
    _R.MEMBER_OF: "is a member of",
    _R.APPLIES_TO: "applies to",
}


def relation_phrase(relation: RelationType | str) -> str:
    try:
        return RELATION_PHRASES[RelationType(relation)]
    except ValueError:
        return str(relation).lower().replace("_", " ")


#: Edge attributes in the order an answer states them; ``source`` is bookkeeping and never shown.
FACT_ATTRIBUTE_ORDER = (
    "severity", "mechanism", "effect", "management", "dose", "threshold", "criteria",
    "frequency", "quantity_limit", "denial_code", "rule", "note",
)  # fmt: skip


def fact_attributes(attributes: dict[str, str]) -> list[tuple[str, str]]:
    known = [(k, attributes[k]) for k in FACT_ATTRIBUTE_ORDER if attributes.get(k)]
    other = sorted(
        (k, v) for k, v in attributes.items() if k not in FACT_ATTRIBUTE_ORDER and k != "source" and v
    )
    return known + other


def fact_sentence(
    head: str,
    relation: RelationType | str,
    tail: str,
    attributes: dict[str, str],
    citation: str,
    max_details: int = 3,
) -> str:
    """One cited sentence for one edge: ``Head phrase tail (detail; detail) [Source: Doc | Edge].``"""
    details = "; ".join(
        f"{k.replace('_', ' ')}: {v.rstrip('.')}" for k, v in fact_attributes(attributes)[:max_details]
    )
    text = f"{head} {relation_phrase(relation)} {tail}" + (f" ({details})" if details else "")
    return f"{text[:1].upper()}{text[1:]} {citation}."
