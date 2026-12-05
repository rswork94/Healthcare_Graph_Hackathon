"""Structural blocks: the common shape every loader produces and the chunker consumes.

A PDF, a Word file and a FHIR bundle all become a flat list of headings,
paragraphs and tables. Keeping tables as rows (not as flattened text) is what
lets the chunker treat a table as one unit and repeat its header row when a
large table must be split.
"""

from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class BlockKind(StrEnum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    TABLE = "table"


class StructuredFact(BaseModel):
    """A fact read from coded FHIR fields: exact, so it needs no model to extract it."""

    model_config = ConfigDict(extra="forbid")

    head: str
    relation: str
    tail: str
    head_type: str
    tail_type: str
    #: Canonical IDs taken from coded fields (``drug:rxnorm:11289``), when the source had a code.
    head_id: str | None = None
    tail_id: str | None = None
    evidence_span: str = ""
    attributes: dict[str, str] = Field(default_factory=dict)


class Block(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: BlockKind
    #: Heading or paragraph text. Empty for tables.
    text: str = ""
    #: Heading depth, 1 for the document title. 0 for other kinds.
    level: int = 0
    #: Table rows; the first row is the header row.
    rows: list[list[str]] = Field(default_factory=list)
    page: int | None = None
    #: Facts that came with the block from a structured source (FHIR).
    structured: list[StructuredFact] = Field(default_factory=list)
    #: Never split this block, whatever its size (one FHIR resource).
    atomic: bool = False

    def as_text(self) -> str:
        """Plain-text rendering, used for token counts, embeddings and evidence checks."""
        if self.kind is BlockKind.HEADING:
            return self.text
        if self.kind is BlockKind.TABLE:
            return table_to_text(self.rows)
        return self.text


def heading(text: str, level: int = 2) -> Block:
    return Block(kind=BlockKind.HEADING, text=text.strip(), level=level)


def paragraph(text: str) -> Block:
    return Block(kind=BlockKind.PARAGRAPH, text=normalize_ws(text))


def table(header: list[str], rows: list[list[str]]) -> Block:
    width = len(header)
    for row in rows:
        if len(row) != width:
            raise ValueError(f"table row has {len(row)} cells, header has {width}")
    return Block(kind=BlockKind.TABLE, rows=[header, *rows])


def normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def table_to_text(rows: list[list[str]]) -> str:
    """Pipe-separated rows. One row per line, so a row is never broken mid-cell."""
    return "\n".join(" | ".join(normalize_ws(cell) for cell in row) for row in rows)


def blocks_to_markdown(blocks: list[Block]) -> str:
    """The ``page_content`` of the LangChain ``Document`` a loader yields."""
    parts: list[str] = []
    for block in blocks:
        if block.kind is BlockKind.HEADING:
            parts.append("#" * max(1, block.level) + " " + block.text)
        elif block.kind is BlockKind.TABLE:
            header, *body = block.rows
            lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
            lines += ["| " + " | ".join(normalize_ws(c) for c in row) + " |" for row in body]
            parts.append("\n".join(lines))
        else:
            parts.append(block.text)
    return "\n\n".join(parts)


_MD_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_MD_RULE = re.compile(r"^\|?\s*:?-{3,}")


def markdown_to_blocks(text: str) -> list[Block]:
    """Inverse of :func:`blocks_to_markdown`, tolerant of plain text without any markup."""
    blocks: list[Block] = []
    for raw in re.split(r"\n\s*\n", text.strip()):
        chunk = raw.strip()
        if not chunk:
            continue
        lines = chunk.splitlines()
        match = _MD_HEADING.match(lines[0])
        if match and len(lines) == 1:
            blocks.append(heading(match.group(2), level=len(match.group(1))))
        elif all(line.lstrip().startswith("|") for line in lines) and len(lines) >= 2:
            rows = [
                [cell.strip() for cell in line.strip().strip("|").split("|")]
                for line in lines
                if not _MD_RULE.match(line.strip())
            ]
            width = max(len(r) for r in rows)
            rows = [r + [""] * (width - len(r)) for r in rows]
            blocks.append(Block(kind=BlockKind.TABLE, rows=rows))
        else:
            blocks.append(paragraph(chunk))
    return blocks
