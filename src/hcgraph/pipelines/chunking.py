"""Step 2: header-aware, table-atomic, entity-aware semantic chunking.

``EntityAwareSemanticSplitter`` is a LangChain ``TextSplitter``. The rules, in
the order they are applied:

1. Split on section headings first. Every chunk starts with its header path
   (``[Guideline > 4. Dosing > 4.2 Renal impairment]``), so a chunk read on its
   own still says where it came from.
2. A table is atomic. It stays with the paragraph that introduces it and with
   the warning or caution paragraphs that follow it. A table too large for one
   chunk is split by rows; the header row, the lead-in and the warning are
   repeated in every part, so no row is ever read without its warning. When
   they leave no room for a row, the lead-in stays with the prose before the
   table, and a very long warning is repeated by its opening sentences and
   follows the table whole. No text of the document is dropped.
3. Prose is packed sentence by sentence up to ``chunk_size`` tiktoken tokens.
   When a section does not fit in one chunk, the cut is made near the limit at
   the sentence boundary where the text before and after is least similar
   (bge embeddings), with a preference for paragraph boundaries.
4. A cut is never made inside an entity mention, and never between a sentence
   that names a drug and the following sentence that gives its dose or
   contraindication without naming it again.
5. The next chunk repeats up to ``chunk_overlap`` tokens of whole sentences,
   never more. The repeat does not open with a sentence that leans on the one
   before it, and a last sentence longer than the overlap is not repeated.
6. Every chunk also fits bge's 512-WordPiece window, so nothing is silently
   truncated when it is embedded.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from langchain_core.embeddings import Embeddings
from langchain_text_splitters import TextSplitter

from hcgraph.llm.tokens import WORDPIECE_LIMIT, count_tokens, count_wordpieces
from hcgraph.pipelines.blocks import (
    Block,
    BlockKind,
    StructuredFact,
    markdown_to_blocks,
    normalize_ws,
    table_to_text,
)
from hcgraph.schemas import ChunkKind, NodeType
from hcgraph.terminology.gazetteer import Gazetteer, load_gazetteer

CHUNKER_VERSION = "chunker-1"

#: A cut is looked for once the chunk is at least this full.
MIN_FILL = 0.6
#: How much a paragraph boundary is preferred over a mid-paragraph cut (in cosine units).
PARAGRAPH_BONUS = 0.15

_WARNING = re.compile(
    r"^(?:warning|caution|note|important|contraindication|contraindicated|black box|boxed warning|"
    r"do not|alert)\b",
    re.IGNORECASE,
)
_LEAD_IN = re.compile(r"(?::$)|^(?:the following|the table below|table \d+|listed below)\b", re.IGNORECASE)
# A closing sentence that points at what comes next: "The rule IDs below are shared with ...".
# "below 30 mL/min" is a threshold, not a pointer.
_POINTER = re.compile(
    r"\bbelow\b(?!\s*[\d<>≤≥])|\bthe following\b|\bas follows\b|\b(?:this|the)\s+table\b", re.IGNORECASE
)
#: A paragraph that ends by pointing at the table travels with it when it is at most this long.
LEAD_IN_MAX_TOKENS = 80
#: Share of a chunk that a warning repeated in every part of a split table may take.
WARNING_SHARE = 3
_BOUNDARY = re.compile(r"(?<=[.!?])[\"')\]]?\s+(?=[\"'(\[]?[A-Z0-9])")
_ABBREVIATIONS = frozenset(
    [
        "e.g.",
        "i.e.",
        "vs.",
        "dr.",
        "mr.",
        "mrs.",
        "ms.",
        "st.",
        "no.",
        "nos.",
        "approx.",
        "fig.",
        "sec.",
        "cf.",
        "etc.",
        "al.",
        "inc.",
        "ltd.",
        "dept.",
        "ref.",
        "max.",
        "min.",
        "est.",
        "incl.",
        "excl.",
        "viz.",
    ]
)
_LIST_MARKER = re.compile(r"^\(?(?:\d{1,2}|[a-zA-Z]|[ivxIVX]{1,4})[.)]$")
_ANAPHORA = re.compile(
    r"^(?:it|this|these|those|they|that|such|its|their|the (?:dose|same|latter|former|combination|"
    r"interaction|rule|exception|reduction|adjustment|drug|agent|medication|medicine)|"
    r"in (?:that|this|these|such) cases?|if so|if not|"
    r"otherwise|however|therefore|thus|instead|for (?:this|that) reason|then|both|either|neither)\b",
    re.IGNORECASE,
)
_DOSE_CLAUSE = re.compile(
    r"\b\d+(?:\.\d+)?\s?(?:mg|mcg|micrograms?|g|mL|units?|IU|mmol|mEq)\b|"
    r"\b(?:dose|dosing|contraindicated|avoid|reduce|halve|withhold|discontinue|maximum|not exceed|do not)\b",
    re.IGNORECASE,
)
_DRUG_TYPES = frozenset({NodeType.DRUG, NodeType.DRUG_CLASS})


@dataclass
class ChunkDraft:
    """A chunk before it gets an ID and a tenant (the ingest node adds those)."""

    text: str
    body: str
    kind: ChunkKind
    header_path: list[str]
    token_count: int
    wordpiece_count: int
    structured: list[StructuredFact] = field(default_factory=list)
    page: int | None = None
    #: False when every fact in the chunk came from coded fields, so no model call is needed.
    needs_extraction: bool = True


@dataclass
class _Unit:
    """The smallest piece the packer moves around: a sentence or an atomic block."""

    text: str
    kind: Literal["sentence", "atomic"]
    paragraph_start: bool = False
    #: A cut directly before this unit is not allowed.
    glued: bool = False
    structured: list[StructuredFact] = field(default_factory=list)
    page: int | None = None


def chunk_id(doc_id: str, order: int) -> str:
    """``GL-ANTICOAG-001::c0003``. No ``#``, ``/`` or ``?``: Cosmos forbids them in an ID."""
    return f"{doc_id}::c{order:04d}"


class EntityAwareSemanticSplitter(TextSplitter):
    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        *,
        gazetteer: Gazetteer | None = None,
        embeddings: Embeddings | None = None,
        token_counter: Callable[[str], int] = count_tokens,
        wordpiece_counter: Callable[[str], int] = count_wordpieces,
        wordpiece_limit: int = WORDPIECE_LIMIT,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            chunk_size=chunk_size, chunk_overlap=chunk_overlap, length_function=token_counter, **kwargs
        )
        self._gazetteer = gazetteer or load_gazetteer()
        self._embeddings = embeddings
        self._tokens = token_counter
        self._wordpieces = wordpiece_counter
        self._wordpiece_limit = wordpiece_limit
        #: How many cuts were chosen by embedding similarity (reported by the ingest).
        self.semantic_cuts = 0

    # ------------------------------------------------------------------ API

    def split_text(self, text: str) -> list[str]:
        """LangChain interface: markdown or plain text in, chunk texts out."""
        return [draft.text for draft in self.split_blocks(markdown_to_blocks(text))]

    def split_blocks(self, blocks: Sequence[Block], title: str | None = None) -> list[ChunkDraft]:
        drafts: list[ChunkDraft] = []
        path: list[tuple[int, str]] = []
        if title:
            path.append((1, title))
        section: list[Block] = []

        def flush() -> None:
            if section:
                drafts.extend(self._split_section([name for _, name in path], list(section)))
                section.clear()

        for block in blocks:
            if block.kind is BlockKind.HEADING:
                flush()
                level = max(1, block.level)
                if title and level == 1 and normalize_ws(block.text) == normalize_ws(title):
                    continue
                while path and path[-1][0] >= level:
                    path.pop()
                path.append((level, normalize_ws(block.text)))
            else:
                section.append(block)
        flush()
        return drafts

    # ------------------------------------------------------------- sections

    def _split_section(self, header_path: list[str], blocks: list[Block]) -> list[ChunkDraft]:
        header = self._header_line(header_path)
        budget = self._chunk_size - self._tokens(header) - 1
        if budget < 40:
            raise ValueError(f"chunk_size {self._chunk_size} leaves no room after the header path {header!r}")
        drafts: list[ChunkDraft] = []
        prose: list[Block] = []
        atomics: list[Block] = []

        def flush_prose() -> None:
            if prose:
                drafts.extend(self._prose_chunks(header, header_path, list(prose), budget))
                prose.clear()

        def flush_atomics() -> None:
            if atomics:
                drafts.extend(self._atomic_chunks(header, header_path, list(atomics), budget))
                atomics.clear()

        index = 0
        while index < len(blocks):
            block = blocks[index]
            if block.kind is BlockKind.TABLE:
                flush_atomics()
                trail: list[Block] = []
                look = index + 1
                while (
                    look < len(blocks)
                    and blocks[look].kind is BlockKind.PARAGRAPH
                    and not blocks[look].atomic
                    and _WARNING.match(blocks[look].text)
                ):
                    trail.append(blocks[look])
                    look += 1
                lead = prose[-1] if prose and self._is_lead_in(prose[-1]) else None
                before, after = self._table_frame(header, block, lead, trail, budget)
                if before:
                    prose.pop()  # the lead-in travels with the table; otherwise it stays in the prose
                flush_prose()
                drafts.extend(self._table_chunks(header, header_path, block, before, after, trail, budget))
                index = look
                continue
            if block.atomic:
                flush_prose()
                atomics.append(block)
            else:
                flush_atomics()
                prose.append(block)
            index += 1
        flush_prose()
        flush_atomics()
        return drafts

    def _header_line(self, header_path: list[str]) -> str:
        if not header_path:
            return ""
        parts = list(header_path)
        line = "[" + " > ".join(parts) + "]"
        # A very deep or wordy path is shortened from the middle; the title and the leaf stay.
        while len(parts) > 2 and self._tokens(line) > 60:
            parts.pop(1)
            line = "[" + " > ... > ".join([parts[0], " > ".join(parts[1:])]) + "]"
        return line

    def _is_lead_in(self, block: Block) -> bool:
        if block.kind is not BlockKind.PARAGRAPH or block.atomic:
            return False
        text = block.text.strip()
        if _LEAD_IN.search(text):
            return True
        if _WARNING.match(text):
            return False
        tokens = self._tokens(text)
        sentences = self._sentences(text)
        if tokens <= 40 and len(sentences) == 1:
            return True
        # A short paragraph whose closing sentence points at the table.
        return tokens <= LEAD_IN_MAX_TOKENS and bool(sentences) and _POINTER.search(sentences[-1]) is not None

    def _fits(self, text: str, budget: int, header: str) -> bool:
        if self._tokens(text) > budget:
            return False
        return self._wordpieces(f"{header}\n{text}" if header else text) <= self._wordpiece_limit

    def _draft(
        self,
        header: str,
        header_path: list[str],
        body: str,
        kind: ChunkKind,
        structured: list[StructuredFact] | None = None,
        page: int | None = None,
        needs_extraction: bool = True,
    ) -> ChunkDraft:
        text = f"{header}\n{body}" if header else body
        return ChunkDraft(
            text=text,
            body=body,
            kind=kind,
            header_path=list(header_path),
            token_count=self._tokens(text),
            wordpiece_count=self._wordpieces(text),
            structured=list(structured or []),
            page=page,
            needs_extraction=needs_extraction,
        )

    # --------------------------------------------------------------- tables

    def _table_frame(
        self, header: str, table: Block, lead: Block | None, trail: list[Block], budget: int
    ) -> tuple[list[str], list[str]]:
        """What the table carries besides its rows: the lead-in lines and the warning lines.

        A table that fits one chunk carries both whole. A table split by rows repeats them in
        every part, so they must leave room for its largest row. When they do not, the lead-in
        is given up first (the caller leaves it with the prose before the table). When the
        warning alone is still too long, every part repeats its opening sentences and
        ``_table_chunks`` puts the whole warning after the table.
        """
        head_row, *body_rows = table.rows
        before = [lead.text] if lead is not None else []
        after = [b.text for b in trail]

        def fits(rows: list[list[str]], before: list[str], after: list[str]) -> bool:
            return self._fits("\n".join([*before, table_to_text([head_row, *rows]), *after]), budget, header)

        if fits(body_rows, before, after):
            return before, after
        # Rows larger than a chunk on their own are packed cell by cell and do not set the frame.
        alone = [row for row in body_rows if fits([row], [], [])]
        if not alone:
            return [], self._opening(after, budget // WARNING_SHARE, header)
        largest = [max(alone, key=lambda row: self._tokens(" | ".join(row)))]
        if fits(largest, before, after):
            return before, after
        if before and fits(largest, [], after):
            return [], after
        return [], self._opening(after, budget // WARNING_SHARE, header)

    def _opening(self, lines: list[str], cap: int, header: str) -> list[str]:
        """The leading whole sentences of a warning within ``cap`` tokens."""
        sentences = [sentence for line in lines for sentence in self._sentences(line)]
        kept: list[str] = []
        for sentence in sentences:
            if self._tokens(" ".join([*kept, sentence])) > cap:
                break
            kept.append(sentence)
        if not kept and sentences:
            # Even the first sentence is longer: it is cut at a clause mark, never inside an entity.
            pieces = self._hard_split(_Unit(text=sentences[0], kind="sentence"), cap, header)
            kept = [pieces[0].text] if pieces else []
        return [" ".join(kept)] if kept else []

    def _table_chunks(
        self,
        header: str,
        header_path: list[str],
        table: Block,
        before: list[str],
        after: list[str],
        trail: list[Block],
        budget: int,
    ) -> list[ChunkDraft]:
        """The table as one chunk, or split by rows with ``before`` and ``after`` in every part."""
        head_row, *body_rows = table.rows

        def render(rows: list[list[str]]) -> str:
            return "\n".join([*before, table_to_text([head_row, *rows]), *after])

        drafts: list[ChunkDraft] = []
        current: list[list[str]] = []
        whole = render(body_rows)
        if self._fits(whole, budget, header):
            drafts.append(self._draft(header, header_path, whole, ChunkKind.TABLE, page=table.page))
            body_rows = []
        for row in body_rows:
            if current and not self._fits(render([*current, row]), budget, header):
                drafts.append(
                    self._draft(header, header_path, render(current), ChunkKind.TABLE, page=table.page)
                )
                current = []
            current.append(row)
            if len(current) == 1 and not self._fits(render(current), budget, header):
                # One row too large for a chunk: its cells are packed as sentences instead.
                current = []
                drafts.extend(self._row_chunks(header, header_path, head_row, row, after, table.page, budget))
        if current:
            drafts.append(self._draft(header, header_path, render(current), ChunkKind.TABLE, page=table.page))
        if drafts and table.structured:
            drafts[0].structured = list(table.structured)
        # Nothing of the document is dropped: a warning that no part could carry whole follows the table.
        warning = [b.text for b in trail]
        if warning and not any(all(line in d.body for line in warning) for d in drafts):
            drafts.extend(self._prose_chunks(header, header_path, trail, budget))
        return drafts

    def _row_chunks(
        self,
        header: str,
        header_path: list[str],
        head_row: list[str],
        row: list[str],
        after: list[str],
        page: int | None,
        budget: int,
    ) -> list[ChunkDraft]:
        """One oversized row as ``Column: cell.`` sentences; each piece still ends with the warning."""
        cells = " ".join(f"{name}: {cell}." for name, cell in zip(head_row, row, strict=False) if cell)
        tail = "\n".join(after)
        room = budget - self._tokens(tail) - 1 if tail else budget
        if room < budget // 2:
            # The warning would crowd the row out. It goes after the table instead.
            tail, room = "", budget
        drafts: list[ChunkDraft] = []
        for piece in self._prose_chunks(
            header, header_path, [Block(kind=BlockKind.PARAGRAPH, text=cells)], room
        ):
            body = f"{piece.body}\n{tail}" if tail else piece.body
            if not self._fits(body, budget, header):
                body = piece.body
            drafts.append(self._draft(header, header_path, body, ChunkKind.TABLE, page=page))
        return drafts

    # --------------------------------------------------------------- atomic

    def _atomic_chunks(
        self, header: str, header_path: list[str], blocks: list[Block], budget: int
    ) -> list[ChunkDraft]:
        """Whole resources packed together. A resource is never split unless it cannot fit alone."""
        drafts: list[ChunkDraft] = []
        current: list[Block] = []

        def emit() -> None:
            if current:
                body = "\n".join(b.as_text() for b in current)
                facts = [f for b in current for f in b.structured]
                drafts.append(
                    self._draft(
                        header,
                        header_path,
                        body,
                        ChunkKind.TEXT,
                        facts,
                        current[0].page,
                        needs_extraction=not all(b.structured for b in current),
                    )
                )
                current.clear()

        for block in blocks:
            text = block.as_text()
            if not self._fits(text, budget, header):
                emit()
                pieces = self._prose_chunks(
                    header, header_path, [Block(kind=BlockKind.PARAGRAPH, text=text)], budget
                )
                if pieces:
                    pieces[0].structured = list(block.structured)
                drafts.extend(pieces)
                continue
            if current and not self._fits("\n".join([*(b.as_text() for b in current), text]), budget, header):
                emit()
            current.append(block)
        emit()
        return drafts

    # ---------------------------------------------------------------- prose

    def _sentences(self, text: str) -> list[str]:
        return split_sentences(text, self._gazetteer)

    def _units(self, blocks: list[Block]) -> list[_Unit]:
        units: list[_Unit] = []
        for block in blocks:
            sentences = self._sentences(block.as_text())
            for position, sentence in enumerate(sentences):
                units.append(
                    _Unit(text=sentence, kind="sentence", paragraph_start=position == 0, page=block.page)
                )
        mentions = [self._gazetteer.find_mentions(u.text) for u in units]
        for i in range(1, len(units)):
            names_drug = any(m.type in _DRUG_TYPES for m in mentions[i])
            previous_names_drug = any(m.type in _DRUG_TYPES for m in mentions[i - 1])
            text = units[i].text
            if _ANAPHORA.match(text) or (
                previous_names_drug and not names_drug and _DOSE_CLAUSE.search(text) is not None
            ):
                units[i].glued = True
        return units

    def _hard_split(self, unit: _Unit, budget: int, header: str) -> list[_Unit]:
        """A single sentence larger than a chunk: break at clause marks, else at words,
        and never inside an entity mention."""
        text = unit.text
        spans = [(m.start, m.end) for m in self._gazetteer.find_mentions(text)]
        points = [m.end() for m in re.finditer(r"[;,]\s+|\s+", text)]
        points = [p for p in points if not any(s < p < e for s, e in spans)]
        pieces: list[str] = []
        start = 0
        while start < len(text):
            best = None
            for point in points:
                if point <= start:
                    continue
                if self._fits(text[start:point].strip(), budget, header):
                    best = point
                else:
                    break
            if best is None:
                # No allowed break fits (one enormous token): cut by characters as a last resort.
                best = min(len(text), start + max(40, budget * 2))
                while best > start + 1 and not self._fits(text[start:best], budget, header):
                    best = start + (best - start) // 2
            if self._fits(text[start:].strip(), budget, header):
                best = len(text)
            pieces.append(text[start:best].strip())
            start = best
        return [
            _Unit(
                text=p,
                kind="sentence",
                paragraph_start=unit.paragraph_start and i == 0,
                glued=i > 0,
                page=unit.page,
            )
            for i, p in enumerate(pieces)
            if p
        ]

    def _overlap_tail(self, units: list[_Unit]) -> list[_Unit]:
        """The last whole sentences of a chunk, at most ``chunk_overlap`` tokens, which the next repeats."""
        if self._chunk_overlap <= 0:
            return []
        tail: list[_Unit] = []
        for unit in reversed(units):
            if self._tokens(" ".join(u.text for u in [unit, *tail])) > self._chunk_overlap:
                break
            tail.insert(0, unit)
        # The repeat has to read on its own: it does not open with a sentence that leans on the one
        # before it ("It must be countersigned ..."), the same rule a cut follows. When every
        # sentence in reach leans on its predecessor the repeat is kept as it is: a forced cut
        # with some context is better than one with none.
        first_free = next((i for i, unit in enumerate(tail) if not unit.glued), None)
        return tail if first_free is None else tail[first_free:]

    def _choose_cut(self, units: list[_Unit], start: int, end: int, carried: list[_Unit], budget: int) -> int:
        """The boundary in ``(start, end]`` to cut at: least similar text on its two sides."""

        def filled(cut: int) -> int:
            return self._tokens(" ".join(u.text for u in [*carried, *units[start:cut]]))

        allowed = [c for c in range(start + 1, end + 1) if c == len(units) or not units[c].glued]
        if not allowed:
            return end
        near = [c for c in allowed if filled(c) >= MIN_FILL * budget] or allowed[-1:]
        if len(near) == 1:
            return near[0]
        scores = dict.fromkeys(near, 0.0)
        if self._embeddings is not None:
            left = [" ".join(u.text for u in units[max(start, c - 2) : c]) for c in near]
            right = [" ".join(u.text for u in units[c : c + 2]) for c in near]
            vectors = self._embeddings.embed_documents([*left, *right])
            for offset, cut in enumerate(near):
                scores[cut] = _cosine(vectors[offset], vectors[len(near) + offset])
            self.semantic_cuts += 1
        for cut in near:
            if cut < len(units) and units[cut].paragraph_start:
                scores[cut] -= PARAGRAPH_BONUS
        # Lowest similarity wins; on a tie the later boundary, which fills the chunk more.
        return min(near, key=lambda c: (round(scores[c], 6), -c))

    def _prose_chunks(
        self, header: str, header_path: list[str], blocks: list[Block], budget: int
    ) -> list[ChunkDraft]:
        units = self._units(blocks)
        drafts: list[ChunkDraft] = []
        start = 0
        carried: list[_Unit] = []

        def body_of(parts: list[_Unit]) -> str:
            lines: list[str] = []
            for position, unit in enumerate(parts):
                if unit.paragraph_start and position > 0:
                    lines.append("\n" + unit.text)
                else:
                    lines.append(unit.text)
            return " ".join(lines).replace(" \n", "\n")

        while start < len(units):
            end = start
            while end < len(units) and self._fits(
                body_of([*carried, *units[start : end + 1]]), budget, header
            ):
                end += 1
            if end == start:
                if carried:
                    carried = []  # the overlap leaves no room for the next sentence: drop it
                    continue
                pieces = self._hard_split(units[start], budget, header)
                if len(pieces) <= 1 and pieces and not self._fits(pieces[0].text, budget, header):
                    raise ValueError("a sentence could not be split to fit the chunk size")
                units[start : start + 1] = pieces
                continue
            if end < len(units):
                end = self._choose_cut(units, start, end, carried, budget)
            parts = [*carried, *units[start:end]]
            drafts.append(
                self._draft(header, header_path, body_of(parts), ChunkKind.TEXT, page=parts[0].page)
            )
            carried = self._overlap_tail(units[start:end]) if end < len(units) else []
            start = end
        return drafts


def split_sentences(text: str, gazetteer: Gazetteer) -> list[str]:
    """Sentence split that never breaks inside an entity mention or after an abbreviation."""
    text = normalize_ws(text)
    if not text:
        return []
    spans = [(m.start, m.end) for m in gazetteer.find_mentions(text)]
    sentences: list[str] = []
    start = 0
    for match in _BOUNDARY.finditer(text):
        cut = match.start()
        if any(s < cut < e or s < match.end() < e for s, e in spans):
            continue
        before = text[start:cut]
        last_word = before.rsplit(" ", 1)[-1]
        if last_word.lower() in _ABBREVIATIONS or _LIST_MARKER.match(before.strip()):
            continue
        if re.fullmatch(r"[A-Z]\.", last_word):  # an initial, as in "J. Smith"
            continue
        gap = match.group(0)
        closing = len(gap) - len(gap.lstrip("\"')]"))  # a closing quote or bracket stays with its sentence
        sentences.append(text[start : cut + closing].strip())
        start = match.end()
    tail = text[start:].strip()
    if tail:
        sentences.append(tail)
    return [s for s in sentences if s]


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0
