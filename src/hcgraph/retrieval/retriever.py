"""Hybrid retrieval (pipeline Steps 3 to 5 at query time): seeds, traversal, fusion, pruning, context.

1. **Seeds**: entities resolved from the question, plus the nearest entities by
   embedding when the question names fewer than two.
2. **Traversal** through ``mcp-azure-cosmos-graph`` (``traverse_subgraph``) to the hop
   radius, unpruned: this candidate set is also the token baseline.
3. **Ranking** of every candidate edge three ways: dense (embedding similarity of its
   entities and source passages), centrality (personalized PageRank from the seeds,
   weighted by edge weight), lexical (BM25, which matches codes and policy IDs).
4. **RRF** fuses the three: ``sum(1 / (rrf_k + rank))``.
5. **Pruning**: each seed keeps its ``prune_top_k_edges`` best edges; edges on a shortest
   path between two seeds are always kept, because they are the multi-hop chain.
6. **Context**: graph facts first, then the best source passages, within a token budget.
   Every line carries the citation it must be cited with.
7. **Screening**: a passage that carries instructions addressed to a model (indirect
   prompt injection that got past the ingest quarantine) is left out of the context and
   of the evidence, and reported in ``flagged_chunk_ids``.
"""

from __future__ import annotations

import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from itertools import combinations
from typing import Any

from hcgraph.config import Settings
from hcgraph.llm.tokens import count_tokens
from hcgraph.mcp_servers.hub import GRAPH, McpHub
from hcgraph.retrieval.ranking import bm25_scores, personalized_pagerank, ranks, rrf
from hcgraph.schemas import EmbeddingLevel, McpCall
from hcgraph.schemas.common import SHARED_TENANT
from hcgraph.schemas.ontology import fact_attributes, relation_phrase
from hcgraph.security.injection import find_injections
from hcgraph.storage.snapshot import GraphSnapshot, effective_documents

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(])")


@lru_cache(maxsize=50_000)
def carries_instructions(text: str) -> bool:
    """True when a passage addresses instructions to a model (checked again at retrieval time)."""
    return bool(find_injections(text))


@dataclass
class RetrievalRequest:
    query: str
    query_vector: list[float] | None
    resolved_entity_ids: list[str]
    hop_radius: int
    prune_top_k_edges: int
    rrf_k: int
    mode: str = "local"  # local | global | flat_baseline
    lexical: bool = True
    path_retrieval: bool = True


@dataclass
class RetrievalResult:
    mode: str
    seeds: list[str] = field(default_factory=list)
    edges: list[dict[str, Any]] = field(default_factory=list)
    candidates: int = 0
    edges_expanded: int = 0
    chunk_ids: list[str] = field(default_factory=list)
    community_ids: list[str] = field(default_factory=list)
    paths: list[list[str]] = field(default_factory=list)
    context_text: str = ""
    #: ref ID (edge, chunk or entity) -> the document IDs it may be cited with
    citable: dict[str, list[str]] = field(default_factory=dict)
    #: ref ID -> the text a claim citing it is checked against
    evidence: dict[str, str] = field(default_factory=dict)
    baseline_tokens: int = 0
    sent_tokens: int = 0
    #: passages left out because they carry instructions addressed to a model
    flagged_chunk_ids: list[str] = field(default_factory=list)
    mcp_calls: list[McpCall] = field(default_factory=list)
    timings_ms: dict[str, float] = field(default_factory=dict)

    def to_cache(self) -> dict[str, Any]:
        data = {k: v for k, v in self.__dict__.items() if k not in {"mcp_calls", "timings_ms"}}
        return data

    @classmethod
    def from_cache(cls, data: dict[str, Any]) -> RetrievalResult:
        return cls(**data)


class Retriever:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._line_tokens: dict[tuple[str, str], int] = {}
        self._in_force: dict[tuple[int, date], set[str]] = {}

    # --- helpers -------------------------------------------------------------------

    def _docs_in_force(self, snapshot: GraphSnapshot) -> set[str]:
        key = (id(snapshot), snapshot.as_of)
        if key not in self._in_force:
            self._in_force[key] = effective_documents(snapshot.documents.values(), snapshot.as_of)
        return self._in_force[key]

    def _cite_doc(self, snapshot: GraphSnapshot, doc_ids: list[str]) -> str:
        """The document an edge is cited with: in force, the tenant's own before the shared library."""
        in_force = self._docs_in_force(snapshot)
        candidates = [d for d in doc_ids if d in in_force] or list(doc_ids)
        own = [
            d
            for d in candidates
            if snapshot.documents.get(d) and snapshot.documents[d].hospital_tenant_id != SHARED_TENANT
        ]
        ordered = own or candidates
        return (
            sorted(
                ordered,
                key=lambda d: (
                    (snapshot.documents[d].effective_from or date.min)
                    if d in snapshot.documents
                    else date.min
                ),
                reverse=True,
            )[0]
            if ordered
            else "unknown"
        )

    @staticmethod
    def _screen(snapshot: GraphSnapshot, chunk_ids: list[str], result: RetrievalResult) -> list[str]:
        """The chunk IDs that are safe to show the model; flagged ones are recorded on the result."""
        safe = []
        for chunk_id in chunk_ids:
            chunk = snapshot.chunks.get(chunk_id)
            if chunk is None:
                continue
            if carries_instructions(chunk.text):
                if chunk_id not in result.flagged_chunk_ids:
                    result.flagged_chunk_ids.append(chunk_id)
                continue
            safe.append(chunk_id)
        return safe

    @staticmethod
    def fact_line(n: int, edge: dict[str, Any], doc_id: str, attr_chars: int = 240) -> str:
        attrs = "; ".join(
            f"{k.replace('_', ' ')}: {v.rstrip('.')}" for k, v in fact_attributes(edge["attributes"])
        )
        if len(attrs) > attr_chars:
            attrs = attrs[:attr_chars].rsplit(" ", 1)[0].rstrip(",;:")
        middle = f" | {attrs}" if attrs else ""
        return (
            f"[F{n}] {edge['head_name']} ({edge['head_type']}) -[{edge['relation']}]-> "
            f"{edge['tail_name']} ({edge['tail_type']}){middle} | [Source: {doc_id} | {edge['edge_id']}]"
        )

    def _tokens(self, kind: str, key: str, text: str) -> int:
        cache_key = (kind, key)
        if cache_key not in self._line_tokens:
            if len(self._line_tokens) > 200_000:
                self._line_tokens.clear()
            self._line_tokens[cache_key] = count_tokens(text, self.settings)
        return self._line_tokens[cache_key]

    @staticmethod
    def _edge_text(edge: dict[str, Any]) -> str:
        values = " ".join(v for k, v in edge["attributes"].items() if k != "source")
        return (
            f"{edge['head_name']} {edge['head_id']} {relation_phrase(edge['relation'])} "
            f"{edge['tail_name']} {edge['tail_id']} {values} {' '.join(edge['doc_ids'])}"
        )

    @staticmethod
    def _passage(text: str, terms: set[str], max_chars: int = 700) -> str:
        sentences = _SENTENCE.split(text)
        if len(text) <= max_chars or len(sentences) < 2:
            return text[:max_chars]
        scored = sorted(
            range(len(sentences)),
            key=lambda i: (-sum(1 for t in terms if t in sentences[i].casefold()), i),
        )
        chosen: set[int] = set()
        size = 0
        for i in scored:
            if size + len(sentences[i]) > max_chars and chosen:
                break
            chosen.add(i)
            size += len(sentences[i]) + 1
        return " ".join(sentences[i] for i in sorted(chosen))

    # --- main entry ----------------------------------------------------------------

    async def retrieve(
        self, snapshot: GraphSnapshot, hub: McpHub, request: RetrievalRequest
    ) -> RetrievalResult:
        result = RetrievalResult(mode=request.mode)
        started = time.perf_counter()
        entity_sims: dict[str, float] = {}
        chunk_sims: dict[str, float] = {}
        if request.query_vector is not None:
            entity_sims = snapshot.similarities(EmbeddingLevel.ENTITY, request.query_vector)
            chunk_sims = snapshot.similarities(EmbeddingLevel.CHUNK, request.query_vector)
        result.timings_ms["vector_search"] = (time.perf_counter() - started) * 1000

        if request.mode == "flat_baseline":
            return self._flat(snapshot, request, chunk_sims, result)

        seeds = [e for e in dict.fromkeys(request.resolved_entity_ids) if e in snapshot.entities]
        if request.mode == "global" or (not seeds and request.query_vector is not None):
            result.community_ids = self._top_communities(snapshot, request)
        if len(seeds) < 2 and entity_sims:
            nearest = sorted(entity_sims.items(), key=lambda item: -item[1])
            floor = 0.70 if seeds else 0.55
            extra = [e for e, sim in nearest[:6] if sim >= floor and e not in seeds]
            seeds += extra[: (1 if seeds else 3)]
        if not seeds and result.community_ids:
            members = [m for cid in result.community_ids for m in snapshot.communities[cid].entity_ids]
            seeds = sorted(
                set(members), key=lambda e: -snapshot.graph.degree(e) if e in snapshot.graph else 0
            )[:3]
        result.seeds = seeds
        if not seeds:
            return result

        # --- traversal through MCP (unpruned: this is also the token baseline) ---------
        started = time.perf_counter()
        traversal, call = await hub.call(
            GRAPH, "traverse_subgraph", {"seed_entity_ids": seeds, "max_hops": request.hop_radius}
        )
        result.mcp_calls.append(call)
        candidates: dict[str, dict[str, Any]] = {e["edge_id"]: e for e in traversal.get("edges", [])}
        result.edges_expanded = int(traversal.get("edges_expanded", len(candidates)))
        paths: list[list[str]] = []
        if request.path_retrieval and len(request.resolved_entity_ids) >= 2:
            pairs = list(combinations([s for s in seeds if s in request.resolved_entity_ids], 2))[:3]
            for source, target in pairs:
                found, call = await hub.call(
                    GRAPH,
                    "find_paths",
                    {"source_id": source, "target_id": target, "max_length": request.hop_radius + 1},
                )
                result.mcp_calls.append(call)
                for path in found.get("paths", [])[:2]:
                    paths.append([edge["edge_id"] for edge in path])
                    for edge in path:
                        candidates.setdefault(edge["edge_id"], edge)
        result.timings_ms["graph_traversal"] = (time.perf_counter() - started) * 1000
        result.candidates = len(candidates)
        result.paths = paths

        # --- ranking and pruning ------------------------------------------------------------
        started = time.perf_counter()
        in_force = self._docs_in_force(snapshot)
        dense: dict[str, float] = {}
        for edge_id, edge in candidates.items():
            entity_part = (entity_sims.get(edge["head_id"], 0.0) + entity_sims.get(edge["tail_id"], 0.0)) / 2
            chunk_part = max((chunk_sims.get(c, 0.0) for c in edge["chunk_ids"]), default=0.0)
            dense[edge_id] = 0.6 * chunk_part + 0.4 * entity_part if chunk_sims else entity_part
        ppr = personalized_pagerank(
            ((e["head_id"], e["tail_id"], e["weight"]) for e in candidates.values()), seeds
        )
        central = {
            eid: ppr.get(e["head_id"], 0.0) + ppr.get(e["tail_id"], 0.0) for eid, e in candidates.items()
        }
        rankings = [ranks(dense), ranks(central)]
        if request.lexical:
            rankings.append(
                ranks(bm25_scores(request.query, {eid: self._edge_text(e) for eid, e in candidates.items()}))
            )
        fused = rrf(rankings, request.rrf_k, candidates)

        # An edge stated only by flagged passages is not evidence.
        for eid in list(candidates):
            sources = candidates[eid]["chunk_ids"]
            if sources and not self._screen(snapshot, sources, result):
                del candidates[eid]
                fused.pop(eid, None)
        on_path = {eid for path in paths for eid in path}
        kept: dict[str, float] = {eid: fused[eid] for eid in on_path if eid in candidates}
        for owned in self._edges_by_seed(candidates, seeds, request.hop_radius).values():
            best = sorted(owned, key=lambda eid: (-fused[eid], -candidates[eid]["weight"], eid))
            for eid in best[: request.prune_top_k_edges]:
                kept[eid] = fused[eid]
        ordered = sorted(kept, key=lambda eid: (eid not in on_path, -kept[eid], eid))
        for eid in ordered:
            edge = dict(candidates[eid])
            edge["score"] = round(kept[eid], 6)
            edge["on_path"] = eid in on_path
            result.edges.append(edge)
        result.timings_ms["rrf_pruning"] = (time.perf_counter() - started) * 1000

        # --- context --------------------------------------------------------------------------
        self._build_context(snapshot, request, result, candidates, chunk_sims, in_force)
        return result

    @staticmethod
    def _edges_by_seed(
        candidates: dict[str, dict[str, Any]], seeds: list[str], radius: int
    ) -> dict[str, list[str]]:
        """An edge belongs to every seed whose breadth-first search reaches one of its ends in range."""
        adjacency: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for eid, edge in candidates.items():
            adjacency[edge["head_id"]].append((eid, edge["tail_id"]))
            adjacency[edge["tail_id"]].append((eid, edge["head_id"]))
        owned: dict[str, list[str]] = {}
        for seed in seeds:
            distance = {seed: 0}
            queue: deque[str] = deque([seed])
            edges: set[str] = set()
            while queue:
                node = queue.popleft()
                if distance[node] >= radius:
                    continue
                for eid, other in adjacency.get(node, []):
                    edges.add(eid)
                    if other not in distance:
                        distance[other] = distance[node] + 1
                        queue.append(other)
            owned[seed] = sorted(edges)
        return owned

    def _top_communities(self, snapshot: GraphSnapshot, request: RetrievalRequest) -> list[str]:
        if request.query_vector is None:
            return []
        sims = snapshot.similarities(EmbeddingLevel.COMMUNITY, request.query_vector)
        best = sorted(sims.items(), key=lambda item: -item[1])
        return [cid for cid, _ in best[:3] if cid in snapshot.communities]

    def _build_context(
        self,
        snapshot: GraphSnapshot,
        request: RetrievalRequest,
        result: RetrievalResult,
        candidates: dict[str, dict[str, Any]],
        chunk_sims: dict[str, float],
        in_force: set[str],
    ) -> None:
        budget = self.settings.context_token_budget
        terms = {t for t in re.findall(r"[a-z0-9.-]{4,}", request.query.casefold())}
        terms |= {e["head_name"].casefold() for e in result.edges[:8]} | {
            e["tail_name"].casefold() for e in result.edges[:8]
        }

        # Baseline: every candidate edge and every passage behind it, unpruned.
        baseline = 0
        baseline_chunks: set[str] = set()
        for eid, edge in candidates.items():
            doc = self._cite_doc(snapshot, edge["doc_ids"])
            baseline += self._tokens("edge", eid, self.fact_line(0, edge, doc, attr_chars=10_000))
            baseline_chunks.update(c for c in edge["chunk_ids"] if c in snapshot.chunks)
        baseline += sum(snapshot.chunks[c].token_count for c in baseline_chunks)

        lines: list[str] = ["## Graph facts"]
        used = 0
        fact_budget = int(budget * 0.62)
        for n, edge in enumerate(result.edges, start=1):
            doc = self._cite_doc(snapshot, edge["doc_ids"])
            line = self.fact_line(n, edge, doc)
            cost = self._tokens("line", f"{edge['edge_id']}:{n}:{doc}", line)
            if used + cost > fact_budget and n > 3:
                result.edges = result.edges[: n - 1]
                break
            used += cost
            lines.append(line)
            edge["doc_id"] = doc
            result.citable[edge["edge_id"]] = sorted(set(edge["doc_ids"]) | {doc})
            safe = self._screen(snapshot, edge["chunk_ids"], result)
            support = " ".join(snapshot.chunks[c].text for c in safe)
            result.evidence[edge["edge_id"]] = f"{self._edge_text(edge)} {support}"
            for side in ("head", "tail"):
                entity_id = edge[f"{side}_id"]
                entity = snapshot.entities.get(entity_id)
                if entity is not None:
                    docs = {snapshot.chunks[c].doc_id for c in entity.chunk_ids if c in snapshot.chunks}
                    result.citable.setdefault(entity_id, sorted(docs | {doc}))
                    result.evidence.setdefault(
                        entity_id, " ".join([entity.name, *entity.aliases, entity.description])
                    )

        if result.community_ids:
            lines.append("## Topic summaries (background; cite the facts, not the summary)")
            for cid in result.community_ids:
                summary = snapshot.communities[cid].summary[:500]
                cost = self._tokens("community", cid, summary)
                if used + cost > fact_budget + 200:
                    break
                used += cost
                lines.append(f"- {summary}")

        # Passages: those behind the kept edges, best first, then the nearest by embedding.
        support_count: dict[str, int] = defaultdict(int)
        for edge in result.edges:
            for chunk_id in edge["chunk_ids"]:
                support_count[chunk_id] += 1
        pool = {c for c in support_count if c in snapshot.chunks}
        pool |= {c for c, _ in sorted(chunk_sims.items(), key=lambda item: -item[1])[:3]}
        pool = {c for c in pool if c in snapshot.chunks and snapshot.chunks[c].doc_id in in_force}
        pool = set(self._screen(snapshot, sorted(pool), result))
        order = sorted(pool, key=lambda c: (-(chunk_sims.get(c, 0.0) + 0.04 * support_count.get(c, 0)), c))
        lines.append("## Source passages")
        for chunk_id in order[: self.settings.context_max_passages]:
            chunk = snapshot.chunks[chunk_id]
            text = self._passage(chunk.text, terms)
            header = " > ".join(chunk.header_path[-2:])
            line = f"[P{len(result.chunk_ids) + 1}] [Source: {chunk.doc_id} | {chunk_id}] {header}: {text}"
            cost = count_tokens(line, self.settings)
            if used + cost > budget:
                break
            used += cost
            lines.append(line)
            result.chunk_ids.append(chunk_id)
            result.citable[chunk_id] = [chunk.doc_id]
            result.evidence[chunk_id] = chunk.text
        lines.extend(self._hospital_legend(snapshot, result))
        result.context_text = "\n".join(lines)
        result.sent_tokens = count_tokens(result.context_text, self.settings)
        result.baseline_tokens = max(baseline, result.sent_tokens)

    @staticmethod
    def _hospital_legend(snapshot: GraphSnapshot, result: RetrievalResult) -> list[str]:
        """For a snapshot of several hospitals (an admin's, ADR 0013): whose each cited document is,
        so the answer can say which hospital a rule belongs to. Empty for one hospital."""
        if len(snapshot.hospitals) < 2:
            return []
        docs = [e["doc_id"] for e in result.edges if e.get("doc_id")]
        docs += [snapshot.chunks[c].doc_id for c in result.chunk_ids if c in snapshot.chunks]
        lines = ["## Source hospitals"]
        for doc_id in dict.fromkeys(docs):
            document = snapshot.documents.get(doc_id)
            if document is None:
                continue
            owner = document.hospital_tenant_id
            whose = (
                "shared library (applies to every hospital)"
                if owner == SHARED_TENANT
                else snapshot.hospitals.get(owner, owner)
            )
            lines.append(f"- {doc_id}: {whose}")
        return lines if len(lines) > 1 else []

    def _flat(
        self,
        snapshot: GraphSnapshot,
        request: RetrievalRequest,
        chunk_sims: dict[str, float],
        result: RetrievalResult,
    ) -> RetrievalResult:
        """Flat vector RAG (compare mode and ablation baseline): nearest passages only, no graph."""
        in_force = self._docs_in_force(snapshot)
        nearest = [
            c
            for c, _ in sorted(chunk_sims.items(), key=lambda item: -item[1])
            if c in snapshot.chunks and snapshot.chunks[c].doc_id in in_force
        ]
        order = self._screen(snapshot, nearest[:12], result)
        lines = ["## Source passages"]
        used = 0
        for chunk_id in order[:8]:
            chunk = snapshot.chunks[chunk_id]
            line = f"[P{len(result.chunk_ids) + 1}] [Source: {chunk.doc_id} | {chunk_id}] {chunk.text}"
            cost = chunk.token_count + 20
            if used + cost > self.settings.context_token_budget:
                break
            used += cost
            lines.append(line)
            result.chunk_ids.append(chunk_id)
            result.citable[chunk_id] = [chunk.doc_id]
            result.evidence[chunk_id] = chunk.text
        result.context_text = "\n".join(lines)
        result.sent_tokens = count_tokens(result.context_text, self.settings)
        result.baseline_tokens = result.sent_tokens
        return result
