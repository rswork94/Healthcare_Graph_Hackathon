"""A read-only subset of Gremlin, Cosmos DB's graph query language, evaluated against one tenant's snapshot.

Supported::

    g.V().has('Drug', 'name', 'clarithromycin').out('INHIBITS').values('name')
    g.V('drug:apixaban').inE('INTERACTS_WITH').outV().hasLabel('Drug').dedup().limit(10)
    g.V().hasLabel('Enzyme').has('name', containing('CYP')).count()
    g.V().has('name', 'warfarin').outE().inV().path().limit(5)

- the traversal starts at ``g.V()`` (every vertex) or ``g.V('id', ...)``;
- vertex labels are node types and edge labels are relation names, as in the
  Cosmos DB graph the ingest writes;
- filters: ``hasLabel``, ``hasId``, ``has(key, value)`` and ``has(label, key, value)``
  on ``id``, ``name`` (aliases included) and ``type``; a value may be a predicate:
  ``eq``, ``containing``, ``startingWith`` (with or without ``TextP.``/``P.``);
- moves: ``out``, ``in``, ``both`` (to vertices) and ``outE``, ``inE``, ``bothE``,
  then ``inV``, ``outV``, ``otherV`` (from edges), each optionally by edge label;
- ``dedup``, ``limit``; and at the end ``values``, ``valueMap``, ``id``, ``label``,
  ``path`` or ``count``.

Every step outside this list is refused, so no mutation (``addV``, ``addE``,
``property``, ``drop``) or side effect can be written. The text is parsed and
evaluated here: nothing is sent to a database, and the tenant comes from the
caller's key, never from the query.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from hcgraph.mcp_servers.graph_service import edge_view
from hcgraph.schemas import Edge, NodeType, RelationType
from hcgraph.storage.snapshot import GraphSnapshot

MAX_LIMIT = 200
DEFAULT_LIMIT = 25
MAX_TRAVERSERS = 50_000
MAX_QUERY_CHARS = 600
MAX_STEPS = 16

_KEYS = {"id", "name", "type"}
_MOVES = {"out", "in", "both", "outE", "inE", "bothE", "inV", "outV", "otherV"}
_FILTERS = {"hasLabel", "hasId", "has", "dedup", "limit"}
_PROJECTIONS = {"values", "valueMap", "id", "label", "path", "count"}
_PREDICATES = {"eq", "containing", "startingWith"}


class GremlinError(ValueError):
    """The traversal is outside the read-only subset."""


@dataclass(frozen=True)
class Predicate:
    op: str  # eq | containing | startingWith
    value: str

    def test(self, candidates: Iterable[str]) -> bool:
        wanted = self.value.casefold()
        folded = [c.casefold() for c in candidates]
        if self.op == "containing":
            return any(wanted in c for c in folded)
        if self.op == "startingWith":
            return any(c.startswith(wanted) for c in folded)
        return wanted in folded


Arg = str | int | Predicate


@dataclass(frozen=True)
class Step:
    name: str
    args: tuple[Arg, ...] = ()


@dataclass
class _Traverser:
    kind: str  # "v" (an entity ID), "e" (an Edge) or "value"
    item: Any
    path: list[tuple[str, Any]] = field(default_factory=list)


# --- parsing ----------------------------------------------------------------------------------------


class _Reader:
    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0

    def skip(self) -> None:
        while self.pos < len(self.text) and self.text[self.pos].isspace():
            self.pos += 1

    def peek(self) -> str:
        self.skip()
        return self.text[self.pos] if self.pos < len(self.text) else ""

    def expect(self, char: str) -> None:
        if self.peek() != char:
            found = self.text[self.pos : self.pos + 10] or "the end"
            raise GremlinError(f"expected {char!r} at character {self.pos}, found {found!r}")
        self.pos += 1

    def name(self) -> str:
        self.skip()
        start = self.pos
        while self.pos < len(self.text) and (self.text[self.pos].isalnum() or self.text[self.pos] in "_."):
            self.pos += 1
        if start == self.pos:
            raise GremlinError(f"expected a step name at character {start}")
        return self.text[start : self.pos]

    def string(self) -> str:
        quote = self.peek()
        self.pos += 1
        end = self.text.find(quote, self.pos)
        if end < 0:
            raise GremlinError("unterminated string")
        value = self.text[self.pos : end]
        if "\\" in value:
            raise GremlinError("escapes inside strings are not supported")
        self.pos = end + 1
        return value

    def arg(self) -> Arg:
        char = self.peek()
        if char in {"'", '"'}:
            return self.string()
        if char.isdigit():
            start = self.pos
            while self.pos < len(self.text) and self.text[self.pos].isdigit():
                self.pos += 1
            return int(self.text[start : self.pos])
        name = self.name()
        op = name.removeprefix("TextP.").removeprefix("P.")
        if op not in _PREDICATES:
            raise GremlinError(
                f"unsupported argument {name!r}: use a quoted string, a number or {_PREDICATES}"
            )
        self.expect("(")
        if self.peek() not in {"'", '"'}:
            raise GremlinError(f"{op}() takes one quoted string")
        value = self.string()
        self.expect(")")
        return Predicate(op, value)

    def args(self) -> tuple[Arg, ...]:
        self.expect("(")
        values: list[Arg] = []
        if self.peek() == ")":
            self.pos += 1
            return ()
        while True:
            values.append(self.arg())
            if self.peek() == ",":
                self.pos += 1
                continue
            self.expect(")")
            return tuple(values)


def parse(query: str) -> list[Step]:
    if len(query) > MAX_QUERY_CHARS:
        raise GremlinError(f"traversal longer than {MAX_QUERY_CHARS} characters")
    reader = _Reader(query.strip())
    if reader.name() != "g.V":
        raise GremlinError("a traversal starts with g.V() or g.V('<id>', ...)")
    start_args = reader.args()
    if any(not isinstance(a, str) for a in start_args):
        raise GremlinError("g.V() takes vertex IDs as quoted strings")
    steps = [Step("V", start_args)]
    while reader.peek():
        reader.expect(".")
        name = reader.name()
        if name not in _MOVES | _FILTERS | _PROJECTIONS:
            raise GremlinError(f"read-only subset: the step {name}() is not supported")
        steps.append(Step(name, reader.args()))
        if len(steps) > MAX_STEPS:
            raise GremlinError(f"a traversal may have at most {MAX_STEPS} steps")
    _check(steps)
    return steps


def _check(steps: list[Step]) -> None:
    projected = False
    for step in steps[1:]:
        if projected and step.name not in {"dedup", "limit"}:
            raise GremlinError(
                f"{step.name}() cannot follow a projection (values, valueMap, id, label, path, count)"
            )
        if step.name in _PROJECTIONS:
            projected = True
        if step.name == "limit" and (len(step.args) != 1 or not isinstance(step.args[0], int)):
            raise GremlinError("limit() takes one number")
        if step.name == "has" and len(step.args) not in {2, 3}:
            raise GremlinError("has() takes (key, value) or (label, key, value)")
        if step.name == "has":
            key = step.args[-2]
            if not isinstance(key, str) or key not in _KEYS:
                raise GremlinError(f"has() filters on {', '.join(sorted(_KEYS))}")
        if step.name in {"hasLabel", "hasId", "values"} | _MOVES and any(
            not isinstance(a, str) for a in step.args
        ):
            raise GremlinError(f"{step.name}() takes quoted strings")
        if (
            step.name in {"inV", "outV", "otherV", "dedup", "count", "id", "label", "path", "valueMap"}
            and step.args
        ):
            raise GremlinError(f"{step.name}() takes no arguments")


# --- evaluation -------------------------------------------------------------------------------------


def _node_type(label: str) -> NodeType | None:
    return next((t for t in NodeType if t.value.casefold() == label.casefold()), None)


def _relation(label: str) -> RelationType:
    try:
        return RelationType(label.strip().upper())
    except ValueError:
        raise GremlinError(f"unknown edge label {label!r}") from None


def _vertex_view(snapshot: GraphSnapshot, entity_id: str) -> dict[str, str]:
    entity = snapshot.entities[entity_id]
    return {"id": entity.entity_id, "label": entity.type.value, "name": entity.name}


def _edge_view(snapshot: GraphSnapshot, edge: Edge) -> dict[str, Any]:
    view = edge_view(snapshot, edge)
    return {
        "id": edge.edge_id,
        "label": edge.relation.value,
        "outV": edge.head_id,
        "inV": edge.tail_id,
        "doc_ids": view["doc_ids"],
        "attributes": view["attributes"],
    }


def _element(snapshot: GraphSnapshot, kind: str, item: Any) -> Any:
    if kind == "v":
        return _vertex_view(snapshot, item)
    if kind == "e":
        return _edge_view(snapshot, item)
    return item


class _Run:
    def __init__(self, snapshot: GraphSnapshot) -> None:
        self.snapshot = snapshot
        self.visited = 0
        self.capped = False

    def budget(self, traversers: list[_Traverser]) -> list[_Traverser]:
        self.visited += len(traversers)
        if self.visited > MAX_TRAVERSERS:
            self.capped = True
            keep = max(0, len(traversers) - (self.visited - MAX_TRAVERSERS))
            return traversers[:keep]
        return traversers

    def start(self, ids: tuple[Arg, ...]) -> list[_Traverser]:
        entities = self.snapshot.entities
        chosen = [i for i in ids if isinstance(i, str) and i in entities] if ids else sorted(entities)
        return self.budget([_Traverser("v", i, [("v", i)]) for i in chosen])

    def vertex_matches(self, entity_id: str, key: str, value: Arg) -> bool:
        entity = self.snapshot.entities[entity_id]
        predicate = value if isinstance(value, Predicate) else Predicate("eq", str(value))
        if key == "id":
            return predicate.test([entity.entity_id])
        if key == "type":
            return predicate.test([entity.type.value])
        return predicate.test([entity.name, *entity.aliases])

    def filter(self, traversers: list[_Traverser], step: Step) -> list[_Traverser]:
        if step.name == "dedup":
            seen: set[Any] = set()
            kept = []
            for t in traversers:
                key = (t.kind, t.item.edge_id if t.kind == "e" else repr(t.item))
                if key not in seen:
                    seen.add(key)
                    kept.append(t)
            return kept
        if step.name == "limit":
            return traversers[: min(_count(step.args[0]), MAX_LIMIT)]
        test: Callable[[_Traverser], bool]
        if step.name == "hasLabel":
            labels = {str(a).casefold() for a in step.args}

            def test(t: _Traverser) -> bool:
                if t.kind == "v":
                    return self.snapshot.entities[t.item].type.value.casefold() in labels
                return t.kind == "e" and t.item.relation.value.casefold() in labels

        elif step.name == "hasId":
            ids = {str(a) for a in step.args}

            def test(t: _Traverser) -> bool:
                return (t.kind == "v" and t.item in ids) or (t.kind == "e" and t.item.edge_id in ids)

        else:  # has
            label = str(step.args[0]) if len(step.args) == 3 else None
            prop, value = str(step.args[-2]), step.args[-1]
            if label is not None and _node_type(label) is None:
                raise GremlinError(f"unknown vertex label {label!r}")

            def test(t: _Traverser) -> bool:
                if t.kind != "v":
                    raise GremlinError("has() applies to vertices")
                if (
                    label is not None
                    and self.snapshot.entities[t.item].type.value.casefold() != label.casefold()
                ):
                    return False
                return self.vertex_matches(t.item, prop, value)

        return [t for t in traversers if t.kind != "value" and test(t)]

    def move(self, traversers: list[_Traverser], step: Step) -> list[_Traverser]:
        labels = {_relation(str(a)) for a in step.args} or None
        out: list[_Traverser] = []
        for t in traversers:
            if step.name in {"inV", "outV", "otherV"}:
                if t.kind != "e":
                    raise GremlinError(f"{step.name}() applies to edges: use outE(), inE() or bothE() first")
                edge: Edge = t.item
                came_from = t.path[-2][1] if len(t.path) >= 2 and t.path[-2][0] == "v" else None
                target = {
                    "inV": edge.tail_id,
                    "outV": edge.head_id,
                    "otherV": edge.head_id if came_from == edge.tail_id else edge.tail_id,
                }[step.name]
                if target in self.snapshot.entities:
                    out.append(_Traverser("v", target, [*t.path, ("v", target)]))
                continue
            if t.kind != "v":
                raise GremlinError(f"{step.name}() applies to vertices")
            direction = step.name.removesuffix("E")
            for edge in self.snapshot.neighbors(t.item):
                if labels is not None and edge.relation not in labels:
                    continue
                outgoing, incoming = edge.head_id == t.item, edge.tail_id == t.item
                if not (
                    (direction == "out" and outgoing)
                    or (direction == "in" and incoming)
                    or direction == "both"
                ):
                    continue
                if step.name.endswith("E"):
                    out.append(_Traverser("e", edge, [*t.path, ("e", edge)]))
                else:
                    other = edge.tail_id if outgoing else edge.head_id
                    if other in self.snapshot.entities:
                        out.append(_Traverser("v", other, [*t.path, ("v", other)]))
            if self.visited + len(out) > MAX_TRAVERSERS:
                break
        return self.budget(out)

    def project(self, traversers: list[_Traverser], step: Step) -> list[_Traverser]:
        if step.name == "count":
            return [_Traverser("value", len(traversers))]
        values: list[Any] = []
        for t in traversers:
            if t.kind == "value":
                raise GremlinError(f"{step.name}() cannot follow another projection")
            element = _element(self.snapshot, t.kind, t.item)
            if step.name == "id":
                values.append(element["id"])
            elif step.name == "label":
                values.append(element["label"])
            elif step.name == "valueMap":
                values.append(element)
            elif step.name == "path":
                values.append([_element(self.snapshot, kind, item) for kind, item in t.path])
            else:  # values
                keys = [str(a) for a in step.args] or (["name"] if t.kind == "v" else ["label"])
                values.extend(element[k] for k in keys if k in element)
        return [_Traverser("value", v) for v in values]


def _count(arg: object) -> int:
    if isinstance(arg, bool) or not isinstance(arg, int):
        raise GremlinError("limit() takes a whole number")
    return arg


def run(snapshot: GraphSnapshot, query: str) -> dict[str, Any]:
    steps = parse(query)
    evaluation = _Run(snapshot)
    traversers = evaluation.start(steps[0].args)
    explicit_limit = None
    for step in steps[1:]:
        if step.name == "limit":
            explicit_limit = min(_count(step.args[0]), MAX_LIMIT)
        if step.name in _MOVES:
            traversers = evaluation.move(traversers, step)
        elif step.name in _FILTERS:
            traversers = evaluation.filter(traversers, step)
        else:
            traversers = evaluation.project(traversers, step)
    limit = explicit_limit or DEFAULT_LIMIT
    results = [_element(snapshot, t.kind, t.item) for t in traversers[:limit]]
    return {
        "graph_version": snapshot.graph_version,
        "language": "gremlin",
        "results": results,
        "result_count": len(results),
        "limit": limit,
        "truncated": evaluation.capped or len(traversers) > limit,
    }
