"""Step 2 chunking (``hcgraph.pipelines.chunking``): header-aware, table-atomic, entity-aware.

Two kinds of test. The corpus tests load every non-fixture document in
``data/raw`` and split it with the production settings (500 tokens, 50 overlap,
the committed gazetteer, hash embeddings); they hold the global limits of the
milestone gate. The synthetic tests build a few blocks by hand, one rule each.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache
from itertools import pairwise
from typing import Any

import pytest

from hcgraph.config import REPO_ROOT, get_settings
from hcgraph.llm.embeddings import HashEmbeddings
from hcgraph.llm.tokens import WORDPIECE_LIMIT, count_tokens, count_wordpieces
from hcgraph.pipelines import chunking
from hcgraph.pipelines.blocks import (
    Block,
    BlockKind,
    StructuredFact,
    blocks_to_markdown,
    heading,
    paragraph,
    table,
)
from hcgraph.pipelines.chunking import (
    CHUNKER_VERSION,
    ChunkDraft,
    EntityAwareSemanticSplitter,
    chunk_id,
    split_sentences,
)
from hcgraph.pipelines.loaders import load_structured
from hcgraph.schemas import ChunkKind, DocumentFormat
from hcgraph.schemas.kg import NodeType
from hcgraph.terminology.gazetteer import Gazetteer, load_gazetteer, parse_gazetteer

RAW_DIR = REPO_ROOT / "data" / "raw"
MANIFEST: dict[str, Any] = json.loads((RAW_DIR / "manifest.json").read_text(encoding="utf-8"))
DOCS: dict[str, dict[str, Any]] = {d["doc_id"]: d for d in MANIFEST["documents"]}
DOC_IDS = [d for d, e in DOCS.items() if e["fixture"] is None]

CHUNK_SIZE = 500
CHUNK_OVERLAP = 50


class PreconditionError(RuntimeError):
    """A synthetic case did not come out the way the test needs. Not the defect an xfail is about."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise PreconditionError(message)


def _gazetteer() -> Gazetteer:
    return load_gazetteer(get_settings().gazetteer_file)


def _flat(text: str) -> str:
    return " ".join(text.split())


def _row(cells: list[str]) -> str:
    return " | ".join(cells)


def _splitter(
    chunk_size: int = CHUNK_SIZE, chunk_overlap: int = CHUNK_OVERLAP, **kwargs: Any
) -> EntityAwareSemanticSplitter:
    return EntityAwareSemanticSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        gazetteer=kwargs.pop("gazetteer", _gazetteer()),
        **kwargs,
    )


# ----------------------------------------------------------------------------
# The corpus, split once
# ----------------------------------------------------------------------------


@dataclass
class Section:
    """The blocks under one heading and the chunks that carry that heading's path."""

    path: tuple[str, ...]
    blocks: list[Block]
    chunks: list[ChunkDraft]


@dataclass
class Placed:
    """A prose chunk located in the flattened prose of its section."""

    chunk: ChunkDraft
    start: int
    end: int


def _walk(blocks: list[Block]) -> list[tuple[tuple[str, ...], list[Block]]]:
    """Sections as a reader sees them: a heading closes every heading at its level or deeper."""
    path: list[tuple[int, str]] = []
    sections: list[tuple[tuple[str, ...], list[Block]]] = []
    current: list[Block] = []
    for block in blocks:
        if block.kind is BlockKind.HEADING:
            if current:
                sections.append((tuple(name for _, name in path), current))
                current = []
            while path and path[-1][0] >= block.level:
                path.pop()
            path.append((block.level, block.text))
        else:
            current.append(block)
    if current:
        sections.append((tuple(name for _, name in path), current))
    return sections


@cache
def _corpus() -> dict[str, tuple[list[Block], list[ChunkDraft]]]:
    """Every non-fixture document: its loaded blocks and its chunks. Callers must not mutate them."""
    splitter = _splitter(embeddings=HashEmbeddings())
    corpus: dict[str, tuple[list[Block], list[ChunkDraft]]] = {}
    for doc_id in DOC_IDS:
        entry = DOCS[doc_id]
        data = (RAW_DIR / entry["path"]).read_bytes()
        blocks = load_structured(DocumentFormat(entry["format"]), data, doc_id).blocks
        corpus[doc_id] = (blocks, splitter.split_blocks(blocks))
    return corpus


@cache
def _sections(doc_id: str) -> tuple[Section, ...]:
    blocks, drafts = _corpus()[doc_id]
    walked = _walk(blocks)
    paths = [path for path, _ in walked]
    assert len(set(paths)) == len(paths), (
        "two sections share one header path; these tests cannot tell them apart"
    )
    by_path: dict[tuple[str, ...], list[ChunkDraft]] = {}
    for draft in drafts:
        by_path.setdefault(tuple(draft.header_path), []).append(draft)
    assert set(by_path) == set(paths)
    return tuple(Section(path, section_blocks, by_path[path]) for path, section_blocks in walked)


def _prose(section: Section) -> str:
    return " ".join(_flat(b.text) for b in section.blocks if b.kind is BlockKind.PARAGRAPH)


def _sentence_spans(section: Section) -> list[tuple[int, int]]:
    """Where each sentence of the section's paragraphs sits in ``_prose(section)``."""
    spans: list[tuple[int, int]] = []
    offset = 0
    for block in section.blocks:
        if block.kind is not BlockKind.PARAGRAPH:
            continue
        text = _flat(block.text)
        cursor = 0
        for sentence in split_sentences(text, _gazetteer()):
            start = text.index(sentence, cursor)
            spans.append((offset + start, offset + start + len(sentence)))
            cursor = start + len(sentence)
        offset += len(text) + 1
    return spans


def _placed(section: Section) -> list[Placed]:
    """The section's prose chunks, each found in the section's prose, in order."""
    prose = _prose(section)
    placed: list[Placed] = []
    cursor = 0
    for chunk in section.chunks:
        if chunk.kind is not ChunkKind.TEXT:
            continue
        body = _flat(chunk.body)
        start = prose.find(body, cursor)
        assert start >= 0, f"chunk text is not a contiguous piece of its section: {body[:80]!r}"
        placed.append(Placed(chunk, start, start + len(body)))
        cursor = start + 1
    return placed


def _runs(section: Section) -> list[list[ChunkDraft]]:
    """Consecutive prose chunks with nothing (no table chunk) between them."""
    runs: list[list[ChunkDraft]] = []
    current: list[ChunkDraft] = []
    for chunk in section.chunks:
        if chunk.kind is ChunkKind.TEXT:
            current.append(chunk)
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    return runs


def _overlaps(doc_id: str) -> list[tuple[str, str]]:
    """``(section leaf, repeated text)`` for every pair of consecutive prose chunks of a document."""
    found: list[tuple[str, str]] = []
    for section in _sections(doc_id):
        if any(b.atomic for b in section.blocks):
            continue
        prose = _prose(section)
        where = {id(p.chunk): p for p in _placed(section)}
        for run in _runs(section):
            for first, second in pairwise(run):
                a, b = where[id(first)], where[id(second)]
                found.append((section.path[-1], prose[b.start : a.end] if b.start < a.end else ""))
    return found


_WARNING_OPENERS = ("warning", "caution", "note")
_POINTS_AT_TABLE = r"(?i)\bbelow\b(?!\s*[\d<>≤≥])|\bthe following\b|\bas follows\b|\b(?:this|the)\s+table\b"


def _trailing_warnings(blocks: list[Block], index: int) -> list[str]:
    """The Warning / Caution / Note paragraphs that directly follow the table at ``index``."""
    found: list[str] = []
    for block in blocks[index + 1 :]:
        if block.kind is not BlockKind.PARAGRAPH or not block.text.lower().startswith(_WARNING_OPENERS):
            break
        found.append(block.text)
    return found


def _lead_in(blocks: list[Block], index: int) -> str | None:
    """The paragraph before the table at ``index`` if it introduces it, by the module's stated forms:
    it ends with a colon, opens with "The following" / "The table below" / "Table N" / "Listed below",
    is one short sentence (at most 40 tokens) that is not itself a warning, or is a paragraph of at
    most 80 tokens whose last sentence points at the table ("The rule IDs below are ...")."""
    if index == 0 or blocks[index - 1].kind is not BlockKind.PARAGRAPH:
        return None
    text = blocks[index - 1].text.strip()
    opens = re.match(r"(?i)(the following|the table below|table \d+|listed below)\b", text) is not None
    if text.endswith(":") or opens:
        return text
    if text.lower().startswith(_WARNING_OPENERS):
        return None
    sentences = split_sentences(text, _gazetteer())
    short = count_tokens(text) <= 40 and len(sentences) == 1
    # A paragraph of at most 80 tokens whose last sentence points at the table.
    points = count_tokens(text) <= 80 and re.search(_POINTS_AT_TABLE, sentences[-1]) is not None
    return text if short or points else None


# --- the limits of the gate ---------------------------------------------------


def test_corpus_under_test_is_every_non_fixture_document() -> None:
    assert len(DOC_IDS) == 25
    assert sorted(DOCS[d]["format"] for d in DOC_IDS).count("pdf") == 12
    assert min(len(drafts) for _, drafts in _corpus().values()) == 6
    assert sum(len(drafts) for _, drafts in _corpus().values()) == 283


@pytest.mark.parametrize("doc_id", DOC_IDS)
def test_no_chunk_exceeds_500_tokens_or_512_wordpieces(doc_id: str) -> None:
    _, drafts = _corpus()[doc_id]
    for draft in drafts:
        tokens, wordpieces = count_tokens(draft.text), count_wordpieces(draft.text)
        assert tokens <= CHUNK_SIZE, (draft.header_path, tokens)
        assert wordpieces <= WORDPIECE_LIMIT == 512, (draft.header_path, wordpieces)
        # The counts stored on the chunk are the real ones, not an estimate.
        assert (draft.token_count, draft.wordpiece_count) == (tokens, wordpieces)
        assert draft.body.strip() != ""


def test_the_limits_are_binding_on_this_corpus() -> None:
    """Some chunk sits just under each limit, so the two tests above are not vacuous."""
    drafts = [draft for _, document in _corpus().values() for draft in document]
    assert max(d.token_count for d in drafts) == 499
    assert max(d.wordpiece_count for d in drafts) == 511
    # WordPiece, not tiktoken, is what stopped at least one chunk from growing.
    assert any(d.wordpiece_count > d.token_count >= 400 for d in drafts)


@pytest.mark.parametrize("doc_id", DOC_IDS)
def test_every_chunk_starts_with_its_header_path_line(doc_id: str) -> None:
    blocks, drafts = _corpus()[doc_id]
    title = next(b.text for b in blocks if b.kind is BlockKind.HEADING)
    section_paths = [path for path, _ in _walk(blocks)]

    for draft in drafts:
        line = "[" + " > ".join(draft.header_path) + "]"
        assert draft.text == f"{line}\n{draft.body}"
        assert draft.text.split("\n", 1)[0] == line
        assert draft.header_path[0] == title
        assert tuple(draft.header_path) in section_paths
    # Every section that has content has at least one chunk, and chunks follow the document order.
    assert list(dict.fromkeys(tuple(d.header_path) for d in drafts)) == section_paths


# --- tables ---------------------------------------------------------------------


@pytest.mark.parametrize("doc_id", DOC_IDS)
def test_table_rows_stay_with_their_header_row_lead_in_and_warning(doc_id: str) -> None:
    for section in _sections(doc_id):
        tables = [i for i, b in enumerate(section.blocks) if b.kind is BlockKind.TABLE]
        table_chunks = [c for c in section.chunks if c.kind is ChunkKind.TABLE]
        if not tables:
            assert table_chunks == []
            continue
        assert len(tables) == 1, "these checks assume at most one table per section, as in this corpus"
        block = section.blocks[tables[0]]
        header, rows = _row(block.rows[0]), [_row(r) for r in block.rows[1:]]
        warnings = _trailing_warnings(section.blocks, tables[0])
        lead = _lead_in(section.blocks, tables[0])
        assert len(set(rows)) == len(rows) and header not in rows

        holders = [c for c in section.chunks if any(line in rows for line in c.body.split("\n"))]
        assert holders == table_chunks
        for chunk in holders:
            lines = chunk.body.split("\n")
            before = [lead] if lead else []
            body_rows = lines[len(before) + 1 : len(lines) - len(warnings)]
            # Lead-in, then the header row once, then whole rows, then every warning.
            assert lines[: len(before)] == before
            assert lines[len(before)] == header
            assert lines.count(header) == 1
            assert body_rows and all(line in rows for line in body_rows)
            assert lines[len(lines) - len(warnings) :] == warnings
        # Split between rows: each row once, in order, across the parts.
        assert [line for c in holders for line in c.body.split("\n") if line in rows] == rows
        # The warning lives with the table and nowhere else.
        for warning in warnings:
            assert not any(warning in c.body for c in section.chunks if c.kind is ChunkKind.TEXT)


GUIDELINES = [
    "GL-ANTICOAG-001",
    "GL-DIABETES-CKD-002",
    "GL-HEART-FAILURE-003",
    "GL-LIPID-004",
    "GL-ANTIMICROBIAL-005",
]
POINTER = "The rule IDs below are shared with the Renal Dose Adjustment Reference (REF-RENAL-DOSING-008)."


def test_guideline_dose_table_stays_with_the_paragraph_that_points_at_it() -> None:
    table_bodies: list[str] = []
    for doc_id in GUIDELINES:
        section = next(s for s in _sections(doc_id) if s.path[-1] == "6. Dose adjustment in kidney disease")
        index = next(i for i, b in enumerate(section.blocks) if b.kind is BlockKind.TABLE)
        _require(section.blocks[index - 1].text.endswith(POINTER), "the paragraph before the table changed")
        table_bodies += [c.body for c in section.chunks if c.kind is ChunkKind.TABLE]
    _require(len(table_bodies) == 7, "five guideline dose tables, two of them in two parts")

    # The paragraph is repeated in every part, like any other lead-in.
    assert [POINTER in body for body in table_bodies] == [True] * 7


def test_corpus_exercises_warnings_lead_ins_and_split_tables() -> None:
    """Counts behind the test above, so it is known to have looked at real cases."""
    tables = with_warning = with_lead_in = split = 0
    parts: dict[str, list[int]] = {}
    for doc_id in DOC_IDS:
        for section in _sections(doc_id):
            for index, block in enumerate(section.blocks):
                if block.kind is not BlockKind.TABLE:
                    continue
                count = sum(c.kind is ChunkKind.TABLE for c in section.chunks)
                parts.setdefault(doc_id, []).append(count)
                tables += 1
                with_warning += bool(_trailing_warnings(section.blocks, index))
                with_lead_in += _lead_in(section.blocks, index) is not None
                split += count > 1

    assert (tables, with_warning, with_lead_in, split) == (49, 14, 14, 9)
    # The largest table of the corpus (41 interaction rows) needs six chunks.
    assert parts["REF-DDI-MATRIX-006"] == [2, 6, 2]


def test_every_part_of_the_largest_split_table_repeats_header_and_caution() -> None:
    section = next(s for s in _sections("REF-DDI-MATRIX-006") if s.path[-1] == "3. Major interactions")
    block = next(b for b in section.blocks if b.kind is BlockKind.TABLE)
    caution = section.blocks[-1].text

    assert caution.startswith("Caution: for a major interaction the stated dose change is made on the day")
    assert len(block.rows) == 42
    assert [c.kind for c in section.chunks] == [ChunkKind.TABLE] * 6
    for chunk in section.chunks:
        lines = chunk.body.split("\n")
        assert lines[0] == "Drug A | Drug B | Mechanism | Clinical effect | Management"
        assert lines[-1] == caution
    assert sum(len(c.body.split("\n")) - 2 for c in section.chunks) == 41


# --- prose ----------------------------------------------------------------------


@pytest.mark.parametrize("doc_id", DOC_IDS)
def test_no_chunk_boundary_falls_inside_an_entity_mention_or_a_sentence(doc_id: str) -> None:
    gazetteer = _gazetteer()
    for section in _sections(doc_id):
        if any(b.atomic for b in section.blocks):
            continue
        prose = _prose(section)
        mentions = [(m.start, m.end, m.surface) for m in gazetteer.find_mentions(prose)]
        spans = _sentence_spans(section)
        starts, ends = {s for s, _ in spans}, {e for _, e in spans}
        for placed in _placed(section):
            for edge in (placed.start, placed.end):
                cut = [surface for start, end, surface in mentions if start < edge < end]
                assert cut == [], (section.path, cut)
            assert placed.start in starts and placed.end in ends, (section.path, placed.chunk.body[:60])


def test_corpus_prose_has_multi_word_mentions_next_to_chunk_boundaries() -> None:
    """The mention test above has something to protect: multi-word terms in sections cut into chunks."""
    gazetteer = _gazetteer()
    multi_word = 0
    cut_sections = 0
    for doc_id in DOC_IDS:
        for section in _sections(doc_id):
            if any(b.atomic for b in section.blocks) or len(_placed(section)) < 2:
                continue
            cut_sections += 1
            multi_word += sum(
                " " in m.surface or "/" in m.surface for m in gazetteer.find_mentions(_prose(section))
            )
    assert (cut_sections, multi_word) == (6, 59)


@pytest.mark.parametrize("doc_id", DOC_IDS)
def test_no_sentence_and_no_table_row_is_lost(doc_id: str) -> None:
    for section in _sections(doc_id):
        if any(b.atomic for b in section.blocks):
            continue
        prose = _prose(section)
        placed = _placed(section)
        table_lines = {
            line for c in section.chunks if c.kind is ChunkKind.TABLE for line in c.body.split("\n")
        }
        for start, end in _sentence_spans(section):
            in_prose_chunk = any(p.start <= start and end <= p.end for p in placed)
            in_table_chunk = any(prose[start:end] in line for line in table_lines)
            assert in_prose_chunk or in_table_chunk, (section.path, prose[start:end])


def test_consecutive_prose_chunks_overlap_by_whole_sentences() -> None:
    gazetteer = _gazetteer()
    pairs = [(doc_id, leaf, repeated) for doc_id in DOC_IDS for leaf, repeated in _overlaps(doc_id)]

    # Eleven chunk boundaries inside prose in this corpus, in two kinds of section.
    assert len(pairs) == 11
    assert {leaf for _, leaf, _ in pairs} == {"5. Drug interactions", "3. Denial rules"}
    for doc_id, leaf, repeated in pairs:
        if not repeated:
            continue
        sentences = split_sentences(repeated, gazetteer)
        # The next chunk starts by repeating the end of the one before: one to three whole sentences.
        assert 1 <= len(sentences) <= 3, (doc_id, leaf)
        assert " ".join(sentences) == repeated
        assert repeated[-1] in ".!?)", (doc_id, leaf, repeated[-20:])
    # One boundary repeats nothing: the sentence before it is longer than the whole overlap.
    assert [(doc_id, leaf) for doc_id, leaf, repeated in pairs if not repeated] == [
        ("POL-REIMB-ALPHA-015", "3. Denial rules")
    ]


def test_no_continuation_chunk_of_the_corpus_opens_with_an_anaphor_or_a_bare_dose_clause() -> None:
    """The module's rule, read off the chunks: a chunk that continues a section does not open with a
    sentence that leans on the one before it (an anaphor, or a dose clause that does not name the drug
    the previous sentence named)."""
    gazetteer = _gazetteer()
    drug_types = {NodeType.DRUG, NodeType.DRUG_CLASS}

    def names_drug(sentence: str) -> bool:
        return any(m.type in drug_types for m in gazetteer.find_mentions(sentence))

    checked = 0
    dangling: list[tuple[str, str]] = []
    for doc_id in DOC_IDS:
        for section in _sections(doc_id):
            if any(b.atomic for b in section.blocks):
                continue
            prose = _prose(section)
            spans = _sentence_spans(section)
            sentences = [prose[start:end] for start, end in spans]
            starts = [start for start, _ in spans]
            for placed in _placed(section):
                position = starts.index(placed.start)
                if position == 0:
                    continue
                first, previous = sentences[position], sentences[position - 1]
                checked += 1
                leans = chunking._ANAPHORA.match(first) is not None or (
                    names_drug(previous)
                    and not names_drug(first)
                    and chunking._DOSE_CLAUSE.search(first) is not None
                )
                if leans:
                    dangling.append((doc_id, first))
    assert checked == 11
    assert dangling == []


def test_overlap_is_at_most_50_tokens_over_the_corpus() -> None:
    too_long = [
        (doc_id, leaf, count_tokens(repeated))
        for doc_id in DOC_IDS
        for leaf, repeated in _overlaps(doc_id)
        if count_tokens(repeated) > CHUNK_OVERLAP
    ]
    assert too_long == []


# --- structured (FHIR) resources ------------------------------------------------


@pytest.mark.parametrize("doc_id", [d for d in DOC_IDS if DOCS[d]["format"] == "fhir_json"])
def test_fhir_resources_are_never_split_and_keep_their_facts(doc_id: str) -> None:
    for section in _sections(doc_id):
        atomic = [b for b in section.blocks if b.atomic]
        if not atomic:
            assert all(c.structured == [] and c.needs_extraction for c in section.chunks)
            continue
        holders = [c for c in section.chunks if set(c.body.split("\n")) & {b.text for b in atomic}]
        # Whole resources, one per line, each exactly once and in order: no overlap, nothing cut.
        assert [line for c in holders for line in c.body.split("\n")] == [b.text for b in atomic]
        by_text = {b.text: b for b in atomic}
        for chunk in holders:
            resources = [by_text[line] for line in chunk.body.split("\n")]
            assert chunk.kind is ChunkKind.TEXT
            assert chunk.structured == [fact for b in resources for fact in b.structured]
            assert all(fact.evidence_span in chunk.text for fact in chunk.structured)
            # Every resource in the chunk is fully coded, so no model call is needed for it.
            assert chunk.needs_extraction is (not all(b.structured for b in resources))


def test_formulary_bundle_chunks_need_no_extraction() -> None:
    blocks, drafts = _corpus()["FHIR-FORM-ALPHA-013"]
    assert [d.needs_extraction for d in drafts] == [True, False, False, False, False, False]
    assert sum(len(d.structured) for d in drafts) == sum(len(b.structured) for b in blocks) == 76
    assert drafts[0].body.startswith("Effective from 2026-04-01.\nTier 1: Preferred generic")


# --- the LangChain interface ----------------------------------------------------


@pytest.mark.parametrize("doc_id", ["REG-DISHA-010", "REF-DDI-MATRIX-006"])
def test_split_text_on_markdown_gives_the_same_chunks_as_split_blocks(doc_id: str) -> None:
    blocks, drafts = _corpus()[doc_id]
    splitter = _splitter(embeddings=HashEmbeddings())
    assert splitter.split_text(blocks_to_markdown(blocks)) == [d.text for d in drafts]


# ----------------------------------------------------------------------------
# Synthetic cases: header paths
# ----------------------------------------------------------------------------


def _ward(number: int) -> str:
    """A filler sentence: 16 tokens, no entity mention, no anaphor, no dose."""
    return f"Ward team {number:02d} files the weekly stock report before the Monday pharmacy meeting."


NEUTRAL = "Night staff countersign the report with the charge nurse before the meeting on Monday."
ANAPHOR_IT = "It must be countersigned by the charge nurse before the meeting starts on Monday."


def _dosing_section(sentences: list[str], **kwargs: Any) -> list[ChunkDraft]:
    """One paragraph under ``[Guide > 4. Dosing]``, split at 120 tokens."""
    kwargs.setdefault("chunk_size", 120)
    kwargs.setdefault("chunk_overlap", 0)
    blocks = [heading("Guide", 1), heading("4. Dosing", 2), paragraph(" ".join(sentences))]
    return _splitter(**kwargs).split_blocks(blocks)


def _sentences(draft: ChunkDraft) -> list[str]:
    return split_sentences(draft.body, _gazetteer())


def test_header_path_follows_the_heading_levels() -> None:
    blocks = [
        heading("Guide", 1),
        paragraph("Intro text."),
        heading("4. Dosing", 2),
        paragraph("Dosing text."),
        heading("4.2 Renal impairment", 3),
        paragraph("Renal text."),
        heading("5. Monitoring", 2),
        paragraph("Monitoring text."),
        heading("Appendix", 1),
        paragraph("Appendix text."),
    ]
    drafts = _splitter().split_blocks(blocks)

    assert [d.text for d in drafts] == [
        "[Guide]\nIntro text.",
        "[Guide > 4. Dosing]\nDosing text.",
        "[Guide > 4. Dosing > 4.2 Renal impairment]\nRenal text.",
        "[Guide > 5. Monitoring]\nMonitoring text.",
        "[Appendix]\nAppendix text.",
    ]
    assert [d.header_path for d in drafts][2] == ["Guide", "4. Dosing", "4.2 Renal impairment"]
    assert [d.body for d in drafts][2] == "Renal text."
    assert {d.kind for d in drafts} == {ChunkKind.TEXT}


def test_title_argument_heads_the_path_and_is_not_repeated() -> None:
    splitter = _splitter()
    with_title_heading = [heading("Guide", 1), heading("4. Dosing", 2), paragraph("Dosing text.")]

    assert [d.text for d in splitter.split_blocks(with_title_heading, title="Guide")] == [
        "[Guide > 4. Dosing]\nDosing text."
    ]
    assert [d.text for d in splitter.split_blocks([paragraph("Loose text.")], title="Loose notes")] == [
        "[Loose notes]\nLoose text."
    ]


def test_blocks_without_any_heading_have_no_header_line() -> None:
    drafts = _splitter().split_blocks([paragraph("No heading here.")])
    assert [(d.text, d.body, d.header_path) for d in drafts] == [("No heading here.", "No heading here.", [])]
    assert _splitter().split_blocks([]) == []
    assert _splitter().split_blocks([heading("Only a heading", 1)]) == []


def test_long_header_path_is_shortened_from_the_middle() -> None:
    title = "Anticoagulation Guideline for Adult Inpatients and Outpatients"
    middle = "4. Dosing in special populations including the frail elderly and patients with low body weight"
    parent = "4.2 Renal impairment, dialysis and acute kidney injury during the admission"
    leaf = "4.2.1 Apixaban dose reduction criteria and the documentation the pharmacist must complete"
    blocks = [
        heading(title, 1),
        heading(middle, 2),
        heading(parent, 3),
        heading(leaf, 4),
        paragraph("Reduce the dose when two criteria are met."),
    ]
    assert count_tokens(f"[{title} > {middle} > {parent} > {leaf}]") > 60

    draft = _splitter().split_blocks(blocks)[0]
    line = draft.text.split("\n")[0]

    assert line == f"[{title} > ... > {parent} > {leaf}]"
    assert count_tokens(line) <= 60
    # The stored path is still the whole path.
    assert draft.header_path == [title, middle, parent, leaf]
    assert draft.text == f"{line}\nReduce the dose when two criteria are met."


def test_chunk_size_too_small_for_the_header_path_is_an_error() -> None:
    with pytest.raises(ValueError, match=r"chunk_size 40 leaves no room after the header path '\[Guide\]'"):
        _splitter(chunk_size=40, chunk_overlap=0).split_blocks([heading("Guide", 1), paragraph("Text.")])


def test_chunk_id_and_version() -> None:
    assert chunk_id("GL-ANTICOAG-001", 3) == "GL-ANTICOAG-001::c0003"
    assert not set("#/?") & set(chunk_id("GL-ANTICOAG-001", 12345))
    assert CHUNKER_VERSION == "chunker-1"


# ----------------------------------------------------------------------------
# Synthetic cases: tables
# ----------------------------------------------------------------------------

RULE_HEADER = ["Rule", "Drug", "Adjusted dose"]
WARNING = "Warning: recalculate the dose after any acute illness."


def _rule_rows(count: int) -> list[list[str]]:
    return [
        [
            f"RD-{i:02d}",
            "apixaban",
            f"Give {i}.5 mg twice daily when creatinine clearance is below {10 + i} mL/min",
        ]
        for i in range(1, count + 1)
    ]


@pytest.mark.parametrize(
    "lead_in",
    [
        "Doses for adults with reduced kidney function are as follows:",
        "The following rules were agreed by the renal pharmacy group. They apply to every adult inpatient.",
        "Adult doses are set out here.",
    ],
    ids=["ends-with-colon", "opens-with-the-following", "one-short-sentence"],
)
def test_table_stays_with_its_lead_in_and_its_warnings(lead_in: str) -> None:
    rows = _rule_rows(3)
    caution = "Caution: these rules do not apply to patients on dialysis."
    blocks = [
        heading("Guide", 1),
        heading("6. Dose adjustment", 2),
        paragraph(
            "Kidney function is estimated before the first dose. A fresh result is needed after any illness."
        ),
        paragraph(lead_in),
        table(RULE_HEADER, rows),
        paragraph(WARNING),
        paragraph(caution),
        paragraph("Results are filed in the chart."),
    ]
    drafts = _splitter().split_blocks(blocks)

    assert [d.kind for d in drafts] == [ChunkKind.TEXT, ChunkKind.TABLE, ChunkKind.TEXT]
    assert drafts[1].text == "\n".join(
        [
            "[Guide > 6. Dose adjustment]",
            lead_in,
            _row(RULE_HEADER),
            *[_row(r) for r in rows],
            WARNING,
            caution,
        ]
    )
    assert drafts[0].body == (
        "Kidney function is estimated before the first dose. A fresh result is needed after any illness."
    )
    assert drafts[2].body == "Results are filed in the chart."
    # Neither the lead-in nor a warning is repeated outside the table chunk.
    assert not any(text in drafts[i].body for i in (0, 2) for text in (lead_in, WARNING, caution))


@pytest.mark.parametrize("opener", ["Warning", "Caution", "Note", "Important", "Contraindicated", "Do not"])
def test_warning_like_paragraph_after_a_table_is_kept_with_it(opener: str) -> None:
    trailing = f"{opener}: use these doses in dialysis only on renal pharmacy advice."
    blocks = [
        heading("Guide", 1),
        table(RULE_HEADER, _rule_rows(2)),
        paragraph(trailing),
        paragraph("Filed."),
    ]
    drafts = _splitter().split_blocks(blocks)

    assert [d.kind for d in drafts] == [ChunkKind.TABLE, ChunkKind.TEXT]
    assert drafts[0].body.split("\n")[-1] == trailing
    assert drafts[1].body == "Filed."


def test_large_table_is_split_between_rows_and_every_part_repeats_header_lead_in_and_warning() -> None:
    rows = _rule_rows(30)
    lead_in = "The following rules apply to adults:"
    blocks = [
        heading("Guide", 1),
        heading("6. Dose adjustment", 2),
        paragraph(lead_in),
        table(RULE_HEADER, rows),
        paragraph(WARNING),
    ]
    drafts = _splitter(chunk_size=200, chunk_overlap=20).split_blocks(blocks)

    assert len(drafts) == 5
    row_lines = [_row(r) for r in rows]
    seen: list[str] = []
    for draft in drafts:
        lines = draft.text.split("\n")
        assert draft.kind is ChunkKind.TABLE
        assert lines[:3] == ["[Guide > 6. Dose adjustment]", lead_in, _row(RULE_HEADER)]
        assert lines[-1] == WARNING
        assert lines.count(_row(RULE_HEADER)) == 1
        assert all(line in row_lines for line in lines[3:-1]) and len(lines) > 4
        assert count_tokens(draft.text) <= 200 and count_wordpieces(draft.text) <= 512
        seen.extend(lines[3:-1])
    # Whole rows, each exactly once, in order: the cut is between rows and rows do not overlap.
    assert seen == row_lines
    # Each part but the last is full: one more row would not have fitted.
    for draft, following in pairwise(drafts):
        next_row = following.body.split("\n")[2]
        grown = draft.text.replace(f"\n{WARNING}", f"\n{next_row}\n{WARNING}")
        assert count_tokens(grown) > 200


def test_table_that_fits_is_one_chunk_whatever_the_overlap() -> None:
    rows = _rule_rows(4)
    drafts = _splitter().split_blocks([heading("Guide", 1), table(RULE_HEADER, rows)])
    assert [d.text for d in drafts] == ["\n".join(["[Guide]", _row(RULE_HEADER), *[_row(r) for r in rows]])]
    assert drafts[0].kind is ChunkKind.TABLE


LONG_LEAD_IN = (
    "The following rules apply to adults with reduced kidney function. Each rule was agreed by the renal "
    "pharmacy group, the anticoagulation clinic, the medicines committee and the stewardship team after "
    "the annual review of incidents, audits and published evidence. A rule applies from the first dose "
    "after the result that triggers it, and it stays in force until two results taken a day apart are "
    "both back above the threshold. It is reviewed by the same group every April, and earlier if a safety "
    "alert or a change to a product licence requires it."
)
LONG_WARNING = (
    "Warning: recalculate the dose after any acute illness, contrast study, change of diuretic or "
    "admission to critical care, and do not apply these rules to patients on dialysis, to patients under "
    "18 or to pregnant patients without advice from the renal pharmacy team."
)
TABLE_HEADER_LINE = "[Guide > 6. Dose adjustment]"


def _dose_table_section(lead_in: str | None, rows: int, warning: str) -> list[ChunkDraft]:
    """A table under [Guide > 6. Dose adjustment] at 200 tokens, the smallest chunk size Settings allows."""
    blocks = [heading("Guide", 1), heading("6. Dose adjustment", 2)]
    if lead_in is not None:
        blocks.append(paragraph(lead_in))
    blocks += [table(RULE_HEADER, _rule_rows(rows)), paragraph(warning)]
    return _splitter(chunk_size=200, chunk_overlap=0).split_blocks(blocks)


def test_table_parts_keep_the_warning_when_the_lead_in_no_longer_fits() -> None:
    """Lead-in + header row + one row + warning is over 200 tokens: the parts keep header row and warning."""
    rows = [_row(r) for r in _rule_rows(12)]
    one_row = "\n".join([TABLE_HEADER_LINE, LONG_LEAD_IN, _row(RULE_HEADER), rows[0], LONG_WARNING])
    _require(count_tokens(one_row) > 200, "lead-in, header row, one row and warning should not fit together")

    drafts = _dose_table_section(LONG_LEAD_IN, 12, LONG_WARNING)

    table_parts = [d for d in drafts if _row(RULE_HEADER) in d.body]
    assert [d.body.split("\n") for d in table_parts] == [
        [_row(RULE_HEADER), *rows[i : i + 4], LONG_WARNING] for i in range(0, 12, 4)
    ]
    assert all(d.kind is ChunkKind.TABLE and d.token_count <= 200 for d in table_parts)


def test_lead_in_too_long_to_repeat_is_still_somewhere_in_the_chunks() -> None:
    _require(
        count_tokens(f"{TABLE_HEADER_LINE}\n{LONG_LEAD_IN}") <= 200, "the lead-in alone should fit a chunk"
    )
    drafts = _dose_table_section(LONG_LEAD_IN, 12, LONG_WARNING)
    parts = [d for d in drafts if d.kind is ChunkKind.TABLE]
    _require(len(parts) == 3, "the table should be split into three parts")
    _require(all(LONG_WARNING in d.body for d in parts), "every part should still carry the warning")

    # The lead-in is not repeated, and it is not dropped: it stays with the prose before the table.
    assert [d.kind for d in drafts] == [ChunkKind.TEXT, *[ChunkKind.TABLE] * 3]
    assert drafts[0].body == LONG_LEAD_IN
    assert not any("renal pharmacy group" in d.body for d in parts)


def test_rows_keep_their_warning_when_the_warning_is_long() -> None:
    warning = "Warning: " + " ".join(
        f"Recalculate rule {i} after any acute illness, contrast study or change of diuretic."
        for i in range(1, 10)
    )
    _require(count_tokens(f"{TABLE_HEADER_LINE}\n{warning}") <= 200, "the warning alone should fit a chunk")
    one_row = "\n".join([TABLE_HEADER_LINE, _row(RULE_HEADER), _row(_rule_rows(1)[0]), warning])
    _require(count_tokens(one_row) > 200, "header row, one row and the warning should not fit together")

    drafts = _dose_table_section(None, 4, warning)
    holders = [d for d in drafts if re.search(r"RD-0\d", d.body)]
    _require(
        sorted(re.findall(r"RD-0\d", " ".join(d.body for d in holders)))
        == ["RD-01", "RD-02", "RD-03", "RD-04"],
        "each of the four rows should be in a chunk, once",
    )

    # Every part opens the warning with whole sentences, within a third of the chunk ...
    opening = warning.split(" Recalculate rule 4")[0]
    assert all(d.kind is ChunkKind.TABLE and d.body.split("\n")[-1] == opening for d in holders)
    assert count_tokens(opening) <= 200 // 3 < count_tokens(warning.split(" Recalculate rule 5")[0])
    # ... and the whole warning follows the table, so nothing of the document is dropped.
    assert [d.body for d in drafts if d not in holders] == [warning]
    assert drafts[-1].body == warning and drafts[-1].kind is ChunkKind.TEXT
    assert all(d.token_count <= 200 for d in drafts)


def test_row_larger_than_a_chunk_is_packed_by_cells_and_keeps_the_warning() -> None:
    """One row cannot fit a 200-token chunk: its cells become ``Column: cell.`` sentences, in order,
    and each piece still ends with the warning."""
    criteria = " ".join(
        f"Criterion {i} is that the creatinine clearance has stayed under the threshold on two results."
        for i in range(1, 13)
    )
    rows = [["RD-01", "apixaban", "Give 2.5 mg twice daily"], ["RD-02", "apixaban", criteria]]
    _require(count_tokens(_row(rows[1])) > 200, "the second row should be larger than a chunk")
    blocks = [
        heading("Guide", 1),
        heading("6. Dose adjustment", 2),
        table(RULE_HEADER, rows),
        paragraph(WARNING),
    ]

    drafts = _splitter(chunk_size=200, chunk_overlap=0).split_blocks(blocks)

    assert all(d.kind is ChunkKind.TABLE and d.token_count <= 200 for d in drafts)
    assert all(d.body.split("\n")[-1] == WARNING for d in drafts)
    assert drafts[0].body.split("\n") == [_row(RULE_HEADER), _row(rows[0]), WARNING]
    pieces = " ".join(d.body.split("\n")[0] for d in drafts[1:])
    assert len(drafts) > 2
    assert pieces == f"Rule: RD-02. Drug: apixaban. Adjusted dose: {criteria}."


# ----------------------------------------------------------------------------
# Synthetic cases: packing, overlap, semantic cut
# ----------------------------------------------------------------------------


def test_sentences_are_packed_whole_up_to_the_chunk_size() -> None:
    sentences = [_ward(i) for i in range(1, 13)]
    drafts = _dosing_section(sentences)

    assert [d.body for d in drafts] == [" ".join(sentences[:7]), " ".join(sentences[7:])]
    assert [d.text.split("\n")[0] for d in drafts] == ["[Guide > 4. Dosing]"] * 2
    assert all(count_tokens(d.text) <= 120 for d in drafts)
    # The first chunk is full: the next sentence would not have fitted.
    assert count_tokens(f"{drafts[0].text} {sentences[7]}") > 120


def test_next_chunk_repeats_whole_sentences_up_to_the_overlap() -> None:
    sentences = [_ward(i) for i in range(1, 13)]
    drafts = _dosing_section(sentences, chunk_overlap=50)

    assert [_sentences(d) for d in drafts] == [sentences[0:7], sentences[4:11], sentences[8:12]]
    # Three 16-token sentences fit in 50 tokens, a fourth does not.
    repeated = " ".join(sentences[4:7])
    assert drafts[0].body.endswith(repeated) and drafts[1].body.startswith(repeated)
    assert count_tokens(repeated) <= 50 < count_tokens(" ".join(sentences[3:7]))


def test_overlap_does_not_open_a_chunk_with_an_anaphor() -> None:
    sentences = [_ward(i) for i in range(1, 13)]
    sentences[4] = ANAPHOR_IT
    drafts = _dosing_section(sentences, chunk_overlap=50)
    _require(_sentences(drafts[0]) == sentences[0:7], "the first chunk should be 1 to 7")

    # Three sentences would fit the overlap, but the first of them is the anaphor: two are repeated.
    assert [_sentences(d) for d in drafts] == [sentences[0:7], sentences[5:12]]
    assert _sentences(drafts[1])[0] != ANAPHOR_IT


def test_smaller_overlap_repeats_fewer_sentences_and_zero_repeats_none() -> None:
    sentences = [_ward(i) for i in range(1, 13)]

    assert [_sentences(d) for d in _dosing_section(sentences, chunk_overlap=40)] == [
        sentences[0:7],
        sentences[5:12],
    ]
    assert [_sentences(d) for d in _dosing_section(sentences, chunk_overlap=0)] == [
        sentences[0:7],
        sentences[7:12],
    ]


def test_overlap_never_exceeds_chunk_overlap_tokens() -> None:
    def audit(number: int) -> str:
        return (
            f"Ward team {number:02d} files the weekly stock report, the controlled drug register, the fridge "
            "temperature log, the crash trolley checklist, the oxygen cylinder count, the discharge "
            "medication audit, the antimicrobial point prevalence survey and the falls review before the "
            "Monday meeting."
        )

    sentences = [*[_ward(i) for i in range(1, 7)], audit(7), audit(8), _ward(9)]
    drafts = _dosing_section(sentences, chunk_size=200, chunk_overlap=50)
    _require(50 < count_tokens(audit(7)) <= 100, "the long sentence should be between 51 and 100 tokens")
    _require(len(drafts) >= 2 and drafts[0].body.endswith(audit(7)), "the first chunk should end with it")

    # A sentence longer than the overlap is not repeated, whole or in part.
    repeated = [s for s in _sentences(drafts[1]) if s in _sentences(drafts[0])]
    assert repeated == []
    assert _sentences(drafts[1])[0] == audit(8)


def _topic_sentences() -> list[str]:
    lab = "Laboratory analyser {:02d} needs fresh calibration fluid after each overnight maintenance cycle."
    return [*[_ward(i) for i in range(1, 6)], *[lab.format(i) for i in range(6, 13)]]


def test_cut_goes_where_the_text_on_its_two_sides_is_least_similar() -> None:
    sentences = _topic_sentences()
    blocks = [heading("Guide", 1), heading("4. Dosing", 2), paragraph(" ".join(sentences))]

    plain = _splitter(chunk_size=120, chunk_overlap=0)
    semantic = _splitter(chunk_size=120, chunk_overlap=0, embeddings=HashEmbeddings())

    # Without embeddings the chunk is simply filled; with them the cut moves back to the topic change.
    assert [_sentences(d) for d in plain.split_blocks(blocks)] == [sentences[:7], sentences[7:]]
    assert [_sentences(d) for d in semantic.split_blocks(blocks)] == [sentences[:5], sentences[5:]]
    assert (plain.semantic_cuts, semantic.semantic_cuts) == (0, 1)


def test_paragraph_boundary_is_preferred_and_shows_as_a_line_break() -> None:
    sentences = [_ward(i) for i in range(1, 13)]
    two_paragraphs = [paragraph(" ".join(sentences[:5])), paragraph(" ".join(sentences[5:]))]

    drafts = _splitter(chunk_size=120, chunk_overlap=0).split_blocks([heading("Guide", 1), *two_paragraphs])
    assert [_sentences(d) for d in drafts] == [sentences[:5], sentences[5:]]

    whole = _splitter().split_blocks([heading("Guide", 1), *two_paragraphs])
    assert [d.text for d in whole] == ["[Guide]\n" + " ".join(sentences[:5]) + "\n" + " ".join(sentences[5:])]


def test_wordpiece_limit_splits_text_that_fits_the_token_budget() -> None:
    """Punctuation runs are cheap in tiktoken and dear in WordPiece: 443 tokens, 1,125 pieces."""
    sentences = [f"Reading {i:02d} ::::::::::::::::::::::: was filed." for i in range(1, 41)]
    blocks = [heading("Guide", 1), paragraph(" ".join(sentences))]
    whole = "[Guide]\n" + " ".join(sentences)
    assert count_tokens(whole) <= 500 and count_wordpieces(whole) > 2 * 512

    drafts = _splitter(chunk_overlap=0).split_blocks(blocks)

    assert len(drafts) == 3
    assert all(count_wordpieces(d.text) <= 512 for d in drafts)
    assert all(d.wordpiece_count == count_wordpieces(d.text) for d in drafts)
    assert [s for d in drafts for s in _sentences(d)] == sentences
    # With the limit lifted the same text is one chunk: it was the WordPiece limit that split it.
    assert len(_splitter(chunk_overlap=0, wordpiece_limit=10_000).split_blocks(blocks)) == 1


# ----------------------------------------------------------------------------
# Synthetic cases: anaphora and dose clauses
# ----------------------------------------------------------------------------

ANAPHORS = [
    ANAPHOR_IT,
    "This agent is then reviewed by the charge nurse before the meeting starts on Monday.",
    "The dose is then reviewed by the charge nurse before the meeting starts on Monday.",
    "These reports are countersigned by the charge nurse before the meeting starts on Monday.",
    "Their reports are countersigned by the charge nurse before the meeting starts on Monday.",
    "In such cases the charge nurse reviews the report before the meeting starts on Monday.",
    "However, the charge nurse reviews every report before the Monday meeting starts again.",
    "Otherwise the charge nurse reviews the report before the meeting starts on Monday morning.",
]


def _with_eighth(sentence: str, seventh: str | None = None) -> list[str]:
    """Twelve filler sentences with the eighth (and optionally the seventh) replaced."""
    sentences = [_ward(i) for i in range(1, 13)]
    sentences[7] = sentence
    if seventh is not None:
        sentences[6] = seventh
    return sentences


def test_control_the_cut_falls_before_the_eighth_sentence() -> None:
    """What the anaphora tests below compare against: a neutral eighth sentence opens the second chunk."""
    drafts = _dosing_section(_with_eighth(NEUTRAL))
    assert [len(_sentences(d)) for d in drafts] == [7, 5]
    assert _sentences(drafts[1])[0] == NEUTRAL


@pytest.mark.parametrize("anaphor", ANAPHORS, ids=[" ".join(a.split()[:3]).rstrip(",") for a in ANAPHORS])
def test_sentence_opening_with_an_anaphor_does_not_open_a_chunk(anaphor: str) -> None:
    assert abs(count_tokens(anaphor) - count_tokens(NEUTRAL)) <= 1
    sentences = _with_eighth(anaphor)

    drafts = _dosing_section(sentences)

    # The cut moved one sentence back: the anaphor follows its antecedent in the second chunk.
    assert [_sentences(d) for d in drafts] == [sentences[:6], sentences[6:]]
    assert drafts[1].body.startswith(f"{_ward(7)} {anaphor}")
    assert not any(_sentences(d)[0] == anaphor for d in drafts)


def test_sentence_opening_with_the_drug_does_not_open_a_chunk() -> None:
    anaphor = "The drug is then reviewed by the charge nurse before the meeting starts on Monday."
    sentences = _with_eighth(anaphor)

    drafts = _dosing_section(sentences)

    assert not any(_sentences(d)[0] == anaphor for d in drafts)


DRUG_SENTENCE = "Apixaban is the usual first choice for stroke prevention on this hospital ward."
DOSE_WITHOUT_DRUG = "Maximum 10 mg daily in adults with reduced kidney function or low body weight."
DOSE_WITH_DRUG = "Apixaban 2.5 mg twice daily applies when two criteria are met."


def test_dose_sentences_used_below_are_what_they_claim() -> None:
    gazetteer = _gazetteer()
    drug_types = {NodeType.DRUG, NodeType.DRUG_CLASS}

    def names_drug(sentence: str) -> bool:
        return any(m.type in drug_types for m in gazetteer.find_mentions(sentence))

    assert names_drug(DRUG_SENTENCE) and names_drug(DOSE_WITH_DRUG)
    assert not names_drug(DOSE_WITHOUT_DRUG) and not names_drug(_ward(7))
    assert count_tokens(DRUG_SENTENCE) == count_tokens(_ward(7)) == 16


def test_dose_clause_that_does_not_name_its_drug_stays_with_the_sentence_that_does() -> None:
    sentences = _with_eighth(DOSE_WITHOUT_DRUG, seventh=DRUG_SENTENCE)

    drafts = _dosing_section(sentences)

    assert [_sentences(d) for d in drafts] == [sentences[:6], sentences[6:]]
    assert drafts[1].body.startswith(f"{DRUG_SENTENCE} {DOSE_WITHOUT_DRUG}")


def test_dose_clause_that_names_its_drug_may_open_a_chunk() -> None:
    sentences = _with_eighth(DOSE_WITH_DRUG, seventh=DRUG_SENTENCE)

    drafts = _dosing_section(sentences)

    assert [_sentences(d) for d in drafts] == [sentences[:7], sentences[7:]]
    assert _sentences(drafts[1])[0] == DOSE_WITH_DRUG


def test_dose_clause_after_a_sentence_that_names_no_drug_may_open_a_chunk() -> None:
    sentences = _with_eighth(DOSE_WITHOUT_DRUG)

    drafts = _dosing_section(sentences)

    assert [_sentences(d) for d in drafts] == [sentences[:7], sentences[7:]]
    assert _sentences(drafts[1])[0] == DOSE_WITHOUT_DRUG


def test_unbroken_run_of_anaphors_is_cut_with_the_previous_sentences_carried_over() -> None:
    """Every sentence after the first opens with "It", so no cut is allowed and one is forced.
    The overlap then puts the sentences before the cut into the next chunk."""
    sentences = [_ward(1)] + [
        f"It also covers item {i:02d} of the weekly stock report for the Monday meeting."
        for i in range(2, 13)
    ]

    drafts = _dosing_section(sentences, chunk_overlap=50)

    assert [_sentences(d) for d in drafts] == [sentences[0:6], sentences[3:9], sentences[6:12]]
    for previous, draft in pairwise(drafts):
        first_new = next(s for s in _sentences(draft) if s not in _sentences(previous))
        position = _sentences(draft).index(first_new)
        assert position >= 1
        assert _sentences(draft)[position - 1] == sentences[sentences.index(first_new) - 1]


# ----------------------------------------------------------------------------
# Synthetic cases: entity mentions
# ----------------------------------------------------------------------------


def test_sentence_split_never_breaks_inside_an_entity_mention() -> None:
    gazetteer = _gazetteer()

    assert split_sentences(
        "Audit controls are required by 45 C.F.R. 164.312(b) for all systems. Review the logs weekly.",
        gazetteer,
    ) == ["Audit controls are required by 45 C.F.R. 164.312(b) for all systems.", "Review the logs weekly."]
    assert split_sentences(
        "Consent is governed by DISHA s. 29 in all cases. Record it before collection.", gazetteer
    ) == ["Consent is governed by DISHA s. 29 in all cases.", "Record it before collection."]
    # The same shape without a mention does break there: it is the mention that protects it.
    assert split_sentences("Consent is governed by rule s. 29 in all cases.", gazetteer) == [
        "Consent is governed by rule s.",
        "29 in all cases.",
    ]


def test_sentence_split_respects_codes_abbreviations_initials_and_quotes() -> None:
    gazetteer = _gazetteer()

    assert split_sentences(
        "Stage 3 is coded N18.30. Stage 4 is coded N18.4. End-stage is N18.6.", gazetteer
    ) == [
        "Stage 3 is coded N18.30.",
        "Stage 4 is coded N18.4.",
        "End-stage is N18.6.",
    ]
    assert split_sentences(
        "Give e.g. Apixaban at the usual dose. Dr. Rao reviews it. J. Smith signs.", gazetteer
    ) == [
        "Give e.g. Apixaban at the usual dose.",
        "Dr. Rao reviews it.",
        "J. Smith signs.",
    ]
    assert split_sentences('The label says "take with food." Then the nurse signs.', gazetteer) == [
        'The label says "take with food."',
        "Then the nurse signs.",
    ]
    assert split_sentences("The INR was 4.8. Repeat in 3 days! Is it stable? Yes.", gazetteer) == [
        "The INR was 4.8.",
        "Repeat in 3 days!",
        "Is it stable?",
        "Yes.",
    ]
    assert split_sentences("   ", gazetteer) == []


MULTI_WORD_TERMS = ("atrial fibrillation", "chronic kidney disease", "direct oral anticoagulants")
LONG_SENTENCE = (
    "The audit covers "
    + ", then ".join(["atrial fibrillation and chronic kidney disease with direct oral anticoagulants"] * 40)
    + " in every ward"
)


def _cuts_inside_terms(gazetteer: Gazetteer, chunk_size: int) -> tuple[int, int]:
    """Split the one long sentence; return ``(chunks, cuts that fall inside a multi-word term)``."""
    splitter = _splitter(chunk_size=chunk_size, chunk_overlap=0, gazetteer=gazetteer)
    bodies = [d.body for d in splitter.split_blocks([heading("Guide", 1), paragraph(LONG_SENTENCE)])]
    assert " ".join(bodies) == LONG_SENTENCE  # nothing lost, nothing repeated
    terms = [(m.start, m.end) for m in _gazetteer().find_mentions(LONG_SENTENCE)]
    assert len(terms) == 120
    inside = 0
    position = 0
    for body in bodies[:-1]:
        position += len(body) + 1
        inside += any(start < position < end for start, end in terms)
    return len(bodies), inside


@pytest.mark.parametrize("chunk_size", [60, 67, 73, 81, 90])
def test_sentence_longer_than_a_chunk_is_never_cut_inside_a_multi_word_term(chunk_size: int) -> None:
    assert count_tokens(LONG_SENTENCE) > 700
    assert {m.surface for m in _gazetteer().find_mentions(LONG_SENTENCE)} == set(MULTI_WORD_TERMS)

    chunks, inside = _cuts_inside_terms(_gazetteer(), chunk_size)

    assert chunks >= 9
    assert inside == 0
    # A splitter whose gazetteer does not know the terms cuts through them at the same sizes.
    _, unprotected = _cuts_inside_terms(parse_gazetteer({"version": "empty"}), chunk_size)
    assert unprotected >= 3


def test_pieces_of_a_hard_split_sentence_respect_the_limits() -> None:
    drafts = _splitter(chunk_size=73, chunk_overlap=0).split_blocks(
        [heading("Guide", 1), paragraph(LONG_SENTENCE)]
    )
    assert all(count_tokens(d.text) <= 73 for d in drafts)
    assert all(d.text.startswith("[Guide]\n") for d in drafts)


# ----------------------------------------------------------------------------
# Synthetic cases: atomic (FHIR) blocks and the LangChain interface
# ----------------------------------------------------------------------------


def _resource(number: int, *, coded: bool = True) -> Block:
    text = f"Formulary item: drug{number} is covered under Tier 2. No prior authorization."
    fact = StructuredFact(
        head=f"drug{number}",
        relation="COVERED_UNDER",
        tail="Tier 2",
        head_type="Drug",
        tail_type="FormularyTier",
        evidence_span=text,
    )
    return Block(kind=BlockKind.PARAGRAPH, text=text, structured=[fact] if coded else [], atomic=True)


def test_atomic_resources_are_packed_whole_without_overlap() -> None:
    resources = [_resource(i) for i in range(1, 21)]
    blocks = [
        heading("Bundle", 1),
        heading("Formulary items", 2),
        paragraph("Effective from 2026-04-01."),
        *resources,
    ]

    drafts = _splitter(chunk_size=100, chunk_overlap=20).split_blocks(blocks)

    assert drafts[0].text == "[Bundle > Formulary items]\nEffective from 2026-04-01."
    assert (drafts[0].needs_extraction, drafts[0].structured) == (True, [])
    packed = drafts[1:]
    assert [d.body.split("\n") for d in packed] == [
        [r.text for r in resources[i : i + 5]] for i in range(0, 20, 5)
    ]
    assert [d.needs_extraction for d in packed] == [False] * 4
    assert [[f.head for f in d.structured] for d in packed] == [
        [f"drug{n}" for n in range(i, i + 5)] for i in range(1, 21, 5)
    ]
    assert all(count_tokens(d.text) <= 100 for d in packed)


def test_chunk_with_an_uncoded_resource_still_needs_extraction() -> None:
    blocks = [heading("Bundle", 1), _resource(1), _resource(2, coded=False), _resource(3)]

    drafts = _splitter().split_blocks(blocks)

    assert len(drafts) == 1
    assert drafts[0].needs_extraction is True
    assert [f.head for f in drafts[0].structured] == ["drug1", "drug3"]


def test_split_text_takes_markdown_and_returns_chunk_texts() -> None:
    sentences = [_ward(i) for i in range(1, 13)]
    markdown = (
        "# Guide\n\n## 4. Dosing\n\n"
        + " ".join(sentences)
        + "\n\n| Rule | Drug |\n| --- | --- |\n| RD-01 | apixaban |"
    )

    texts = _splitter(chunk_size=120, chunk_overlap=0).split_text(markdown)

    assert texts == [
        "[Guide > 4. Dosing]\n" + " ".join(sentences[:7]),
        "[Guide > 4. Dosing]\n" + " ".join(sentences[7:]),
        "[Guide > 4. Dosing]\nRule | Drug\nRD-01 | apixaban",
    ]
