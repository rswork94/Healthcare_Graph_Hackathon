"""A read-only subset of Cypher, evaluated against one tenant's serving snapshot.

Supported:

    MATCH (a:Drug {name: 'apixaban'})-[r:INTERACTS_WITH|INHIBITS]->(b)
    WHERE b.type = 'Enzyme' AND b.name CONTAINS 'CYP'
    RETURN a, r, b LIMIT 20

- one MATCH with a chain of up to four nodes; edges may point right, left or either way;
- node labels are node types, relationship types are relation names;
- properties and WHERE conditions on ``id``, ``name`` and ``type`` with ``=``, ``CONTAINS``
  and ``STARTS WITH``, joined by ``AND``;
- RETURN is accepted and ignored (whole matches come back); LIMIT is capped.

Anything else is refused, and so is every write or procedure keyword. The
query is parsed and evaluated here: no text is ever handed to a database.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from hcgraph.mcp_servers.graph_service import edge_view
from hcgraph.schemas import Edge, NodeType, RelationType
from hcgraph.storage.snapshot import GraphSnapshot

MAX_LIMIT = 200
DEFAULT_LIMIT = 25
MAX_STEPS = 50_000
MAX_QUERY_CHARS = 600

_FORBIDDEN = re.compile(
    r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|CALL|LOAD|FOREACH|UNWIND|WITH|UNION|YIELD|"
    r"GRANT|DENY|REVOKE|INDEX|CONSTRAINT|PROFILE|EXPLAIN|OPTIONAL)\b",
    re.IGNORECASE,
)
_STRUCTURE = re.compile(
    r"^\s*MATCH\s+(?P<pattern>.+?)(?:\s+WHERE\s+(?P<where>.+?))?\s+RETURN\s+(?P<ret>.+?)"
    r"(?:\s+LIMIT\s+(?P<limit>\d+))?\s*$",
    re.IGNORECASE | re.DOTALL,
)
_NODE = re.compile(
    r"\(\s*(?P<var>[A-Za-z_]\w*)?\s*(?::\s*(?P<label>[A-Za-z]\w*))?\s*(?:\{(?P<props>[^{}]*)\})?\s*\)"
)
_REL = re.compile(
    r"(?P<left><)?-\s*(?:\[\s*(?P<var>[A-Za-z_]\w*)?\s*(?::\s*(?P<types>[A-Za-z_|\s]+?))?\s*\])?\s*-(?P<right>>)?"
)
_PROP = re.compile(r"\s*(?P<key>[A-Za-z_]\w*)\s*:\s*'(?P<value>[^']*)'\s*")
_COND = re.compile(
    r"^\s*(?P<var>[A-Za-z_]\w*)\.(?P<key>[A-Za-z_]\w*)\s*(?P<op>=|CONTAINS|STARTS\s+WITH)\s*'(?P<value>[^']*)'\s*$",
    re.IGNORECASE,
)
_KEYS = {"id", "name", "type"}


class CypherError(ValueError):
    """The query is outside the read-only subset."""


@dataclass
class _NodePattern:
    var: str | None
    label: NodeType | None
    conditions: list[tuple[str, str, str]] = field(default_factory=list)


@dataclass
class _RelPattern:
    direction: str  # "out", "in" or "any"
    types: frozenset[RelationType] | None


def _node_type(label: str) -> NodeType:
    for node_type in NodeType:
        if node_type.value.casefold() == label.casefold():
            return node_type
    raise CypherError(f"unknown node label {label!r}; labels are {', '.join(t.value for t in NodeType)}")


def _relation(name: str) -> RelationType:
    try:
        return RelationType(name.strip().upper())
    except ValueError:
        raise CypherError(f"unknown relationship type {name.strip()!r}") from None


def parse(query: str) -> tuple[list[_NodePattern], list[_RelPattern], int]:
    if len(query) > MAX_QUERY_CHARS:
        raise CypherError(f"query longer than {MAX_QUERY_CHARS} characters")
    if ";" in query or "//" in query or "/*" in query:
        raise CypherError("only one statement without comments is allowed")
    forbidden = _FORBIDDEN.search(re.sub(r"'[^']*'", "''", query))
    if forbidden:
        raise CypherError(f"read-only: {forbidden.group(1).upper()} is not allowed")
    match = _STRUCTURE.match(query)
    if not match:
        raise CypherError("expected: MATCH <pattern> [WHERE <conditions>] RETURN <items> [LIMIT n]")

    pattern = match["pattern"].strip()
    nodes: list[_NodePattern] = []
    rels: list[_RelPattern] = []
    position = 0
    while True:
        node = _NODE.match(pattern, position)
        if not node:
            raise CypherError("could not read a node pattern such as (a:Drug {name: 'apixaban'})")
        conditions: list[tuple[str, str, str]] = []
        if node["props"]:
            for part in node["props"].split(","):
                prop = _PROP.fullmatch(part)
                if not prop or prop["key"].lower() not in _KEYS:
                    raise CypherError("node properties must be id, name or type with a quoted value")
                conditions.append((prop["key"].lower(), "=", prop["value"]))
        nodes.append(
            _NodePattern(node["var"], _node_type(node["label"]) if node["label"] else None, conditions)
        )
        position = node.end()
        if position >= len(pattern):
            break
        rel = _REL.match(pattern, position)
        if not rel or rel.end() == position:
            raise CypherError("could not read a relationship pattern such as -[r:INTERACTS_WITH]->")
        if rel["left"] and rel["right"]:
            raise CypherError("a relationship cannot point both ways")
        types = frozenset(_relation(t) for t in rel["types"].split("|")) if rel["types"] else None
        rels.append(_RelPattern("in" if rel["left"] else "out" if rel["right"] else "any", types))
        position = rel.end()
    if len(nodes) > 4:
        raise CypherError("a pattern may chain at most four nodes")

    if match["where"]:
        by_var = {n.var: n for n in nodes if n.var}
        for clause in re.split(r"\s+AND\s+", match["where"], flags=re.IGNORECASE):
            cond = _COND.match(clause)
            if not cond or cond["key"].lower() not in _KEYS:
                raise CypherError(
                    "WHERE supports <var>.id|name|type with =, CONTAINS or STARTS WITH, joined by AND"
                )
            if cond["var"] not in by_var:
                raise CypherError(f"WHERE refers to an unknown node variable {cond['var']!r}")
            operator = re.sub(r"\s+", " ", cond["op"].upper())
            by_var[cond["var"]].conditions.append((cond["key"].lower(), operator, cond["value"]))

    limit = min(int(match["limit"]), MAX_LIMIT) if match["limit"] else DEFAULT_LIMIT
    return nodes, rels, max(1, limit)


def _satisfies(snapshot: GraphSnapshot, entity_id: str, pattern: _NodePattern) -> bool:
    entity = snapshot.entities.get(entity_id)
    if entity is None or (pattern.label is not None and entity.type is not pattern.label):
        return False
    names = [entity.name, *entity.aliases]
    for key, operator, value in pattern.conditions:
        wanted = value.casefold()
        candidates = [entity.entity_id] if key == "id" else [entity.type.value] if key == "type" else names
        folded = [c.casefold() for c in candidates]
        if operator == "=" and wanted not in folded:
            return False
        if operator == "CONTAINS" and not any(wanted in c for c in folded):
            return False
        if operator == "STARTS WITH" and not any(c.startswith(wanted) for c in folded):
            return False
    return True


def run(snapshot: GraphSnapshot, query: str) -> dict[str, Any]:
    nodes, rels, limit = parse(query)
    starts = sorted(e for e in snapshot.entities if _satisfies(snapshot, e, nodes[0]))
    rows: list[dict[str, Any]] = []
    steps = 0

    def view(entity_id: str) -> dict[str, str]:
        entity = snapshot.entities[entity_id]
        return {"id": entity.entity_id, "name": entity.name, "type": entity.type.value}

    def extend(path_nodes: list[str], path_edges: list[Edge]) -> None:
        nonlocal steps
        if len(rows) >= limit or steps > MAX_STEPS:
            return
        index = len(path_edges)
        if index == len(rels):
            rows.append(
                {
                    "nodes": [view(n) for n in path_nodes],
                    "edges": [
                        {
                            k: v
                            for k, v in edge_view(snapshot, e).items()
                            if k in {"edge_id", "head_id", "relation", "tail_id", "doc_ids", "attributes"}
                        }
                        for e in path_edges
                    ],
                }
            )
            return
        rel = rels[index]
        current = path_nodes[-1]
        for edge in snapshot.neighbors(current):
            steps += 1
            if rel.types is not None and edge.relation not in rel.types:
                continue
            outgoing = edge.head_id == current
            wrong_way = (rel.direction == "out" and not outgoing) or (rel.direction == "in" and outgoing)
            if wrong_way and edge.head_id != edge.tail_id:
                continue
            other = edge.tail_id if outgoing else edge.head_id
            if other in path_nodes or edge in path_edges:
                continue
            if _satisfies(snapshot, other, nodes[index + 1]):
                extend([*path_nodes, other], [*path_edges, edge])

    for start in starts:
        if len(rows) >= limit or steps > MAX_STEPS:
            break
        extend([start], [])
    return {
        "graph_version": snapshot.graph_version,
        "rows": rows,
        "row_count": len(rows),
        "limit": limit,
        "truncated": len(rows) >= limit or steps > MAX_STEPS,
    }
