"""Writes generated documents to disk as PDF (reportlab), DOCX (python-docx) or FHIR JSON."""

from __future__ import annotations

import json
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from docx import Document as DocxDocument
from docx.shared import Pt
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from hcgraph.pipelines.blocks import Block, BlockKind

#: Fixed timestamp so regenerating the corpus does not change file metadata.
EPOCH = datetime(2026, 1, 1, 0, 0, 0)

HEADING_SIZES = {1: 18, 2: 14, 3: 12, 4: 11}
BODY_SIZE = 10
RUNNING_HEADER = "SYNTHETIC DOCUMENT - NOT FOR CLINICAL USE"


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()["Normal"]
    styles = {
        "body": ParagraphStyle(
            "body",
            parent=base,
            fontName="Helvetica",
            fontSize=BODY_SIZE,
            leading=13,
            spaceAfter=7,
            alignment=TA_LEFT,
        ),
        "cell": ParagraphStyle("cell", parent=base, fontName="Helvetica", fontSize=8, leading=10),
        "head": ParagraphStyle("head", parent=base, fontName="Helvetica-Bold", fontSize=8, leading=10),
    }
    for level, size in HEADING_SIZES.items():
        styles[f"h{level}"] = ParagraphStyle(
            f"h{level}",
            parent=base,
            fontName="Helvetica-Bold",
            fontSize=size,
            leading=size + 4,
            spaceBefore=10,
            spaceAfter=6,
        )
    return styles


def _column_widths(rows: list[list[str]], usable: float) -> list[float]:
    """Every column is at least as wide as its longest word, so no word is broken across
    lines; the room left over goes to the columns with the longest cells (the prose)."""
    columns = range(len(rows[0]))
    floor = []
    for i in columns:
        words = [
            (w, "Helvetica-Bold" if r == 0 else "Helvetica")
            for r, row in enumerate(rows)
            for w in row[i].split()
        ]
        floor.append(max((stringWidth(w, font, 8) for w, font in words), default=0.0) + 8)
    if sum(floor) >= usable:
        return [usable * f / sum(floor) for f in floor]
    weights = [min(max(max(len(row[i]) for row in rows), 6), 60) for i in columns]
    spare = usable - sum(floor)
    return [f + spare * w / sum(weights) for f, w in zip(floor, weights, strict=True)]


def write_pdf(path: Path, doc_id: str, blocks: list[Block]) -> None:
    styles = _styles()
    wide = any(b.kind is BlockKind.TABLE and len(b.rows[0]) >= 5 for b in blocks)
    pagesize = landscape(A4) if wide else A4
    margin = 18 * mm

    def running(canvas: Any, document: Any) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.drawString(margin, pagesize[1] - 10 * mm, f"{RUNNING_HEADER} | {doc_id}")
        canvas.drawRightString(pagesize[0] - margin, 8 * mm, f"Page {document.page}")
        canvas.restoreState()

    story: list[Any] = []
    usable = pagesize[0] - 2 * margin
    for block in blocks:
        if block.kind is BlockKind.HEADING:
            story.append(Paragraph(escape(block.text), styles[f"h{min(block.level, 4)}"]))
        elif block.kind is BlockKind.PARAGRAPH:
            story.append(Paragraph(escape(block.text), styles["body"]))
        else:
            header, *body = block.rows
            data = [[Paragraph(escape(c), styles["head"]) for c in header]]
            data += [[Paragraph(escape(c), styles["cell"]) for c in row] for row in body]
            widths = _column_widths(block.rows, usable)
            grid = Table(data, colWidths=widths, repeatRows=1)
            grid.setStyle(
                TableStyle(
                    [
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 3),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )
            story.append(grid)
            story.append(Spacer(1, 8))
    document = SimpleDocTemplate(
        str(path),
        pagesize=pagesize,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
        title=doc_id,
        author="hcgraph corpus generator",
        invariant=1,
    )
    document.build(story, onFirstPage=running, onLaterPages=running)


def write_docx(path: Path, doc_id: str, blocks: list[Block]) -> None:
    document = DocxDocument()
    document.core_properties.title = doc_id
    document.core_properties.author = "hcgraph corpus generator"
    document.core_properties.created = EPOCH
    document.core_properties.modified = EPOCH
    document.styles["Normal"].font.size = Pt(BODY_SIZE)
    document.sections[0].header.paragraphs[0].text = f"{RUNNING_HEADER} | {doc_id}"
    for block in blocks:
        if block.kind is BlockKind.HEADING:
            # python-docx: level 0 is the "Title" style, 1-9 are "Heading N".
            document.add_heading(block.text, level=block.level - 1)
        elif block.kind is BlockKind.PARAGRAPH:
            document.add_paragraph(block.text)
        else:
            grid = document.add_table(rows=len(block.rows), cols=len(block.rows[0]))
            grid.style = "Table Grid"
            for r, row in enumerate(block.rows):
                for c, cell in enumerate(row):
                    grid.cell(r, c).text = cell
            document.add_paragraph("")
    document.save(str(path))
    _stabilize_zip(path)


def _stabilize_zip(path: Path) -> None:
    """Rewrite a .docx with fixed entry timestamps, so regenerating the corpus is byte-identical."""
    with zipfile.ZipFile(path) as source:
        entries = [(info.filename, source.read(info.filename)) for info in source.infolist()]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as target:
        for name, data in entries:
            info = zipfile.ZipInfo(name, date_time=EPOCH.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            target.writestr(info, data)


def write_fhir(path: Path, bundle: dict[str, Any]) -> None:
    path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
