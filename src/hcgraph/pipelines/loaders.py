"""Step 1 loaders: PDF, DOCX and FHIR JSON become structural blocks.

Each loader is a LangChain ``BaseLoader`` that yields one ``Document``. Its
``page_content`` is a markdown rendering (headings, paragraphs, pipe tables) and
``metadata["blocks"]`` carries the same content as typed blocks, which is what
the chunker consumes: a table stays a list of rows, so it can be kept whole or
split by rows with its header repeated.

What each loader keeps and drops:
- PDF: tables are found by their ruling lines and removed from the text flow;
  headings are recognised by font size; running headers, footers and page
  numbers are dropped; a table or paragraph that continues on the next page is
  joined back together.
- DOCX: body paragraphs and tables in document order; headers and footers are
  not part of the body and are ignored.
- FHIR: knowledge resources (MedicationKnowledge, ClinicalUseDefinition,
  formulary items, PlanDefinition) are rendered as text. Coded fields also
  become ``StructuredFact`` records, so those facts need no model to extract.
  Patient-record resources (Patient, MedicationRequest, Observation and the
  like) are never rendered: they are counted and skipped.
"""

from __future__ import annotations

import io
import json
import re
import statistics
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from html import unescape
from itertools import pairwise
from typing import Any

from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document

from hcgraph.pipelines.blocks import (
    Block,
    BlockKind,
    StructuredFact,
    blocks_to_markdown,
    heading,
    normalize_ws,
    paragraph,
)
from hcgraph.schemas import DocumentFormat

LOADER_VERSION = "loader-1"

#: FHIR resource types that describe an individual. They never reach the graph.
PATIENT_RESOURCE_TYPES = frozenset(
    {
        "Patient",
        "Person",
        "RelatedPerson",
        "Practitioner",
        "PractitionerRole",
        "Encounter",
        "EpisodeOfCare",
        "Observation",
        "Condition",
        "Procedure",
        "MedicationRequest",
        "MedicationStatement",
        "MedicationAdministration",
        "MedicationDispense",
        "AllergyIntolerance",
        "Immunization",
        "DiagnosticReport",
        "DocumentReference",
        "Composition",
        "CarePlan",
        "CareTeam",
        "Coverage",
        "Claim",
        "ClaimResponse",
        "ExplanationOfBenefit",
        "ServiceRequest",
        "Specimen",
        "Appointment",
        "Consent",
        "QuestionnaireResponse",
        "FamilyMemberHistory",
    }
)

RXNORM_SYSTEM = "http://www.nlm.nih.gov/research/umls/rxnorm"
ICD10_SYSTEMS = frozenset({"http://hl7.org/fhir/sid/icd-10-cm", "http://hl7.org/fhir/sid/icd-10"})
TIER_EXTENSION = "usdf-DrugTierID-extension"
PRIOR_AUTH_RULE_EXTENSION = "urn:hcgraph:prior-auth-rule"
STEP_THERAPY_EXTENSION = "urn:hcgraph:step-therapy-after"
QUANTITY_LIMIT_EXTENSION = "urn:hcgraph:quantity-limit"


class LoaderError(ValueError):
    """The source could not be read as the format it claims to be."""


@dataclass
class LoadedDocument:
    doc_id: str
    format: DocumentFormat
    blocks: list[Block]
    pages: int = 0
    #: FHIR resource type -> how many were skipped because they describe a person.
    excluded_resources: dict[str, int] = field(default_factory=dict)

    def to_langchain(self) -> Document:
        return Document(
            page_content=blocks_to_markdown(self.blocks),
            metadata={
                "doc_id": self.doc_id,
                "format": self.format.value,
                "pages": self.pages,
                "loader": LOADER_VERSION,
                "excluded_resources": dict(self.excluded_resources),
                "blocks": [b.model_dump(mode="json") for b in self.blocks],
            },
        )


def blocks_from_langchain(document: Document) -> list[Block]:
    return [Block.model_validate(b) for b in document.metadata.get("blocks", [])]


class _BytesLoader(BaseLoader):
    """Common shape: built from bytes (as read from Blob Storage), yields one document."""

    format: DocumentFormat

    def __init__(self, data: bytes, doc_id: str) -> None:
        self._data = data
        self._doc_id = doc_id

    def load_structured(self) -> LoadedDocument:
        raise NotImplementedError

    def lazy_load(self) -> Iterator[Document]:
        yield self.load_structured().to_langchain()


# ----------------------------------------------------------------------------
# PDF
# ----------------------------------------------------------------------------

_PAGE_NUMBER = re.compile(r"^(?:page\s+)?\d+(?:\s*(?:of|/)\s*\d+)?$", re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.!?:;][\"')\]]?$")


@dataclass
class _Line:
    page: int
    top: float
    bottom: float
    size: float
    text: str
    #: Right edge of the line and width of its first word, to tell a wrapped line from a paragraph end.
    x1: float = 0.0
    first_width: float = 0.0


@dataclass
class _PdfTable:
    page: int
    top: float
    rows: list[list[str]]


def _group_lines(words: list[dict[str, Any]], page_number: int) -> list[_Line]:
    """Words that share a baseline form a line."""
    lines: list[list[dict[str, Any]]] = []
    for word in sorted(words, key=lambda w: (round(float(w["bottom"]), 1), float(w["x0"]))):
        if lines and abs(float(lines[-1][-1]["bottom"]) - float(word["bottom"])) <= 2.5:
            lines[-1].append(word)
        else:
            lines.append([word])
    result: list[_Line] = []
    for group in lines:
        group.sort(key=lambda w: float(w["x0"]))
        result.append(
            _Line(
                page=page_number,
                top=min(float(w["top"]) for w in group),
                bottom=max(float(w["bottom"]) for w in group),
                size=round(max(float(w["size"]) for w in group), 1),
                text=" ".join(str(w["text"]) for w in group),
                x1=max(float(w["x1"]) for w in group),
                first_width=float(group[0]["x1"]) - float(group[0]["x0"]),
            )
        )
    return result


class PdfStructuredLoader(_BytesLoader):
    format = DocumentFormat.PDF

    def load_structured(self) -> LoadedDocument:
        import pdfplumber

        try:
            pdf = pdfplumber.open(io.BytesIO(self._data))
        except Exception as exc:  # pdfminer raises several unrelated types
            raise LoaderError(f"{self._doc_id}: not a readable PDF ({type(exc).__name__})") from exc
        with pdf:
            page_items: list[list[_Line | _PdfTable]] = []
            heights: list[float] = []
            for number, page in enumerate(pdf.pages, start=1):
                found = page.find_tables()
                boxes = [t.bbox for t in found]

                def outside(obj: dict[str, Any], boxes: list[Any] = boxes) -> bool:
                    if obj.get("object_type") != "char":
                        return True
                    x = (obj["x0"] + obj["x1"]) / 2
                    y = (obj["top"] + obj["bottom"]) / 2
                    return not any(x0 <= x <= x1 and top <= y <= bottom for x0, top, x1, bottom in boxes)

                words = page.filter(outside).extract_words(extra_attrs=["size"], keep_blank_chars=False)
                items: list[_Line | _PdfTable] = list(_group_lines(words, number))
                for table in found:
                    rows = [[normalize_ws(cell or "") for cell in row] for row in table.extract()]
                    rows = [row for row in rows if any(row)]
                    if rows:
                        items.append(_PdfTable(page=number, top=float(table.bbox[1]), rows=rows))
                items.sort(key=lambda item: item.top)
                page_items.append(items)
                heights.append(float(page.height))
        blocks = _assemble_pdf(page_items, heights)
        if not blocks:
            raise LoaderError(f"{self._doc_id}: the PDF has no extractable text (scanned image?)")
        return LoadedDocument(self._doc_id, self.format, blocks, pages=len(page_items))


def _assemble_pdf(page_items: list[list[_Line | _PdfTable]], heights: list[float]) -> list[Block]:
    lines = [item for items in page_items for item in items if isinstance(item, _Line)]
    if not lines and not any(isinstance(i, _PdfTable) for items in page_items for i in items):
        return []

    # --- running headers, footers and page numbers ---------------------------
    def zone(line: _Line) -> str | None:
        height = heights[line.page - 1]
        if line.bottom < height * 0.07:
            return "top"
        if line.top > height * 0.93:
            return "bottom"
        return None

    # The body font is the one most of the text is set in. The page margins do not vote: in a
    # document that is mostly tables, the small print of the running header and the page
    # numbers would otherwise outnumber the body text and turn every paragraph into a heading.
    sizes: Counter[float] = Counter()
    for line in lines:
        if zone(line) is None:
            sizes[line.size] += len(line.text)
    if not sizes:
        for line in lines:
            sizes[line.size] += len(line.text)
    body_size = sizes.most_common(1)[0][0] if sizes else 10.0

    def furniture_key(line: _Line) -> str:
        return re.sub(r"\d+", "#", line.text)

    repeated: Counter[tuple[str, str]] = Counter()
    for line in lines:
        where = zone(line)
        if where:
            repeated[(where, furniture_key(line))] += 1
    needed = min(2, len(page_items))

    def is_furniture(line: _Line) -> bool:
        where = zone(line)
        if where is None:
            return False
        if _PAGE_NUMBER.match(line.text.strip()):
            return True
        if len(page_items) > 1 and repeated[(where, furniture_key(line))] >= needed:
            return True
        return line.size <= body_size - 2

    # --- heading levels by font size ------------------------------------------
    heading_sizes = sorted(
        {ln.size for ln in lines if ln.size >= body_size + 0.75 and not is_furniture(ln)}, reverse=True
    )
    level_of = {size: rank + 1 for rank, size in enumerate(heading_sizes)}

    gaps = [
        b.top - a.top
        for items in page_items
        for a, b in pairwise(items)
        if isinstance(a, _Line) and isinstance(b, _Line) and a.size == b.size == body_size
    ]
    close = [g for g in gaps if g < body_size * 1.9]
    leading = statistics.median(close) if close else body_size * 1.3
    #: how far body text runs to the right; a line that stops short of it was ended on purpose
    right_edge = max((ln.x1 for ln in lines if ln.size == body_size and not is_furniture(ln)), default=0.0)

    def wrapped(before: _Line, after: _Line) -> bool:
        """The first word of ``after`` had no room left on ``before``: one paragraph, wrapped."""
        if not right_edge or not after.first_width:
            return False
        return before.x1 + before.size * 0.25 + after.first_width > right_edge

    blocks: list[Block] = []
    #: page of the last line folded into ``blocks[-1]``, to detect continuation across a page break
    last_page = 0
    previous: _Line | None = None
    for items in page_items:
        first_on_page = True
        for item in items:
            if isinstance(item, _PdfTable):
                last = blocks[-1] if blocks else None
                if (
                    first_on_page
                    and last is not None
                    and last.kind is BlockKind.TABLE
                    and last.rows[0] == item.rows[0]
                    and last_page == item.page - 1
                ):
                    last.rows.extend(item.rows[1:])  # the header row repeats on each page
                else:
                    width = max(len(r) for r in item.rows)
                    rows = [r + [""] * (width - len(r)) for r in item.rows]
                    blocks.append(Block(kind=BlockKind.TABLE, rows=rows, page=item.page))
                previous, last_page, first_on_page = None, item.page, False
                continue
            if is_furniture(item):
                continue
            text = normalize_ws(item.text)
            if not text:
                continue
            last = blocks[-1] if blocks else None
            if item.size in level_of:
                same_heading = (
                    previous is not None
                    and previous.page == item.page
                    and previous.size == item.size
                    and item.top - previous.top < item.size * 1.6
                    and last is not None
                    and last.kind is BlockKind.HEADING
                )
                if same_heading and last is not None:
                    last.text = f"{last.text} {text}"
                else:
                    blocks.append(
                        Block(kind=BlockKind.HEADING, text=text, level=level_of[item.size], page=item.page)
                    )
            else:
                continues = False
                if last is not None and last.kind is BlockKind.PARAGRAPH and previous is not None:
                    if previous.page == item.page:
                        continues = item.top - previous.top <= leading * 1.3
                    else:
                        # A paragraph broken by the page end resumes at the top of the next page.
                        # Either the page ended in the middle of a sentence, or it ended on a full
                        # stop with no room left for the word that opens the next page.
                        continues = first_on_page and (
                            not _SENTENCE_END.search(last.text) or wrapped(previous, item)
                        )
                if continues and last is not None:
                    last.text = f"{last.text} {text}"
                else:
                    blocks.append(Block(kind=BlockKind.PARAGRAPH, text=text, page=item.page))
            previous, last_page, first_on_page = item, item.page, False
    return blocks


# ----------------------------------------------------------------------------
# DOCX
# ----------------------------------------------------------------------------

_HEADING_STYLE = re.compile(r"^heading\s*(\d)$", re.IGNORECASE)


class DocxStructuredLoader(_BytesLoader):
    format = DocumentFormat.DOCX

    def load_structured(self) -> LoadedDocument:
        from docx import Document as open_docx
        from docx.table import Table
        from docx.text.paragraph import Paragraph

        try:
            document = open_docx(io.BytesIO(self._data))
        except Exception as exc:  # zipfile and lxml raise unrelated types
            raise LoaderError(f"{self._doc_id}: not a readable DOCX ({type(exc).__name__})") from exc
        blocks: list[Block] = []
        for element in document.iter_inner_content():
            if isinstance(element, Paragraph):
                text = normalize_ws(element.text)
                if not text:
                    continue
                style = (element.style.name if element.style is not None else "") or ""
                match = _HEADING_STYLE.match(style)
                if style.lower() == "title":
                    blocks.append(heading(text, level=1))
                elif match:
                    # "Heading 1" sits under the title, so it is level 2.
                    blocks.append(heading(text, level=int(match.group(1)) + 1))
                else:
                    blocks.append(paragraph(text))
            elif isinstance(element, Table):
                rows = [[normalize_ws(cell.text) for cell in row.cells] for row in element.rows]
                rows = [row for row in rows if any(row)]
                if rows:
                    width = max(len(r) for r in rows)
                    blocks.append(
                        Block(kind=BlockKind.TABLE, rows=[r + [""] * (width - len(r)) for r in rows])
                    )
        if not blocks:
            raise LoaderError(f"{self._doc_id}: the DOCX has no text")
        return LoadedDocument(self._doc_id, self.format, blocks)


# ----------------------------------------------------------------------------
# FHIR
# ----------------------------------------------------------------------------

_TAG = re.compile(r"<[^>]+>")


def _narrative(resource: dict[str, Any]) -> str:
    div = (resource.get("text") or {}).get("div") or ""
    return normalize_ws(unescape(_TAG.sub(" ", div)))


def _concept_text(concept: dict[str, Any] | None) -> str:
    if not concept:
        return ""
    if concept.get("text"):
        return str(concept["text"])
    for coding in concept.get("coding", []):
        if coding.get("display"):
            return str(coding["display"])
    return ""


def _concept_id(concept: dict[str, Any] | None) -> str | None:
    """Canonical ID from a coded concept, when the code system is one the graph uses."""
    for coding in (concept or {}).get("coding", []):
        system, code = coding.get("system"), coding.get("code")
        if not code:
            continue
        if system == RXNORM_SYSTEM:
            return f"drug:rxnorm:{code}"
        if system in ICD10_SYSTEMS:
            return f"cond:icd10:{code}"
    return None


def _concept_code_label(concept: dict[str, Any] | None) -> str:
    for coding in (concept or {}).get("coding", []):
        system, code = coding.get("system"), coding.get("code")
        if code and system == RXNORM_SYSTEM:
            return f"RxNorm {code}"
        if code and system in ICD10_SYSTEMS:
            return f"ICD-10-CM {code}"
    return ""


def _sentence(text: str) -> str:
    text = normalize_ws(text)
    return text if not text or text[-1] in ".!?" else text + "."


class FhirBundleLoader(_BytesLoader):
    format = DocumentFormat.FHIR_JSON

    def load_structured(self) -> LoadedDocument:
        try:
            bundle = json.loads(self._data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise LoaderError(f"{self._doc_id}: not valid JSON ({type(exc).__name__})") from exc
        if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
            raise LoaderError(f"{self._doc_id}: not a FHIR Bundle")
        entries = bundle.get("entry", [])
        if not isinstance(entries, list):
            raise LoaderError(f"{self._doc_id}: Bundle.entry is {type(entries).__name__}, not a list")
        resources = [
            e["resource"] for e in entries if isinstance(e, dict) and isinstance(e.get("resource"), dict)
        ]
        excluded: Counter[str] = Counter()
        kept: list[dict[str, Any]] = []
        for resource in resources:
            kind = str(resource.get("resourceType", ""))
            if kind in PATIENT_RESOURCE_TYPES:
                excluded[kind] += 1
            else:
                kept.append(resource)

        medications = {
            f"MedicationKnowledge/{r.get('id')}": r
            for r in kept
            if r.get("resourceType") == "MedicationKnowledge"
        }
        referenced = {
            (r.get("subject") or {}).get("reference") for r in kept if r.get("resourceType") == "Basic"
        }
        blocks: list[Block] = []
        sections: dict[str, list[Block]] = {}
        for resource in kept:
            kind = str(resource.get("resourceType"))
            if kind == "MedicationKnowledge":
                key = f"MedicationKnowledge/{resource.get('id')}"
                # A bare entry that only names a formulary item's drug is folded into that item.
                if key in referenced and not resource.get("medicineClassification"):
                    continue
                sections.setdefault("Medication knowledge", []).append(self._medication(resource))
            elif kind == "ClinicalUseDefinition":
                block = self._clinical_use(resource, medications)
                if block is not None:
                    title = "Interactions" if resource.get("type") == "interaction" else "Contraindications"
                    sections.setdefault(title, []).append(block)
            elif kind == "Basic":
                block = self._formulary_item(resource, medications)
                if block is not None:
                    sections.setdefault("Formulary items", []).append(block)
            elif kind == "InsurancePlan":
                sections.setdefault("Formulary tiers", []).extend(self._insurance_plan(resource))
            elif kind == "PlanDefinition":
                blocks.extend(self._plan_definition(resource))
            else:
                # An unknown knowledge resource still contributes its narrative, if it has one.
                text = _narrative(resource)
                if text:
                    sections.setdefault(kind, []).append(paragraph(text))

        if sections:
            title = next(
                (
                    str(r.get("name"))
                    for r in kept
                    if r.get("resourceType") == "InsurancePlan" and r.get("name")
                ),
                f"FHIR bundle {bundle.get('id') or self._doc_id}",
            )
            blocks.append(heading(title, level=1))
            order = [
                "Formulary tiers",
                "Formulary items",
                "Medication knowledge",
                "Contraindications",
                "Interactions",
            ]
            for name in [*order, *sorted(set(sections) - set(order))]:
                if sections.get(name):
                    blocks.append(heading(name, level=2))
                    blocks.extend(sections[name])
        return LoadedDocument(self._doc_id, self.format, blocks, excluded_resources=dict(excluded))

    # --- resource renderers ---------------------------------------------------

    @staticmethod
    def _medication(resource: dict[str, Any]) -> Block:
        code = resource.get("code") or {}
        name = _concept_text(code)
        details = [d for d in (_concept_code_label(code),) if d]
        synonyms = [str(s) for s in resource.get("synonym", [])]
        if synonyms:
            details.append("brand names: " + ", ".join(synonyms))
        text = name + (f" ({'; '.join(details)})" if details else "")
        facts: list[StructuredFact] = []
        classes = [
            _concept_text(c)
            for group in resource.get("medicineClassification", [])
            for c in group.get("classification", [])
        ]
        classes = [c for c in classes if c]
        if classes:
            text += " belongs to the class " + " and ".join(classes)
        text = _sentence(text)
        for class_name in classes:
            facts.append(
                StructuredFact(
                    head=name,
                    relation="MEMBER_OF",
                    tail=class_name,
                    head_type="Drug",
                    tail_type="DrugClass",
                    head_id=_concept_id(code),
                    evidence_span=text,
                )
            )
        return Block(kind=BlockKind.PARAGRAPH, text=text, structured=facts, atomic=True)

    @staticmethod
    def _subject(
        resource: dict[str, Any], medications: dict[str, dict[str, Any]]
    ) -> tuple[str, str | None, str]:
        """``(name, canonical id, code label)`` of the medication a resource is about."""
        subject = resource.get("subject") or {}
        if isinstance(subject, list):
            subject = subject[0] if subject else {}
        medication = medications.get(str(subject.get("reference")))
        code = (medication or {}).get("code")
        name = str(subject.get("display") or _concept_text(code))
        return name, _concept_id(code), _concept_code_label(code)

    def _clinical_use(self, resource: dict[str, Any], medications: dict[str, dict[str, Any]]) -> Block | None:
        name, drug_id, _ = self._subject(resource, medications)
        if not name:
            return None
        note = _narrative(resource)
        if resource.get("type") == "contraindication":
            concept = ((resource.get("contraindication") or {}).get("diseaseSymptomProcedure") or {}).get(
                "concept"
            )
            condition = _concept_text(concept)
            if not condition:
                return None
            label = _concept_code_label(concept)
            text = f"Contraindication: {name} is contraindicated in {condition}" + (
                f" ({label})" if label else ""
            )
            text = normalize_ws(f"{_sentence(text)} {_sentence(note)}")
            fact = StructuredFact(
                head=name,
                relation="CONTRAINDICATED_IN",
                tail=condition,
                head_type="Drug",
                tail_type="Condition",
                head_id=drug_id,
                tail_id=_concept_id(concept),
                evidence_span=text,
            )
            return Block(kind=BlockKind.PARAGRAPH, text=text, structured=[fact], atomic=True)
        if resource.get("type") == "interaction":
            interaction = resource.get("interaction") or {}
            facts: list[StructuredFact] = []
            others: list[str] = []
            concepts: list[dict[str, Any]] = []
            for interactant in interaction.get("interactant", []):
                concept = interactant.get("itemCodeableConcept") or {}
                if _concept_text(concept):
                    others.append(_concept_text(concept))
                    concepts.append(concept)
            if not others:
                return None
            kind = _concept_text(interaction.get("type"))
            effect = _concept_text((interaction.get("effect") or {}).get("concept"))
            management = "; ".join(
                _concept_text(m) for m in interaction.get("management", []) if _concept_text(m)
            )
            text = f"Interaction{f' ({kind})' if kind else ''}: {name} interacts with {' and '.join(others)}."
            if effect:
                text += f" Effect: {_sentence(effect)}"
            if management:
                text += f" Management: {_sentence(management)}"
            if note:
                text += f" {_sentence(note)}"
            text = normalize_ws(text)
            attributes = {
                k: v for k, v in (("severity", kind), ("effect", effect), ("management", management)) if v
            }
            for other, concept in zip(others, concepts, strict=True):
                facts.append(
                    StructuredFact(
                        head=name,
                        relation="INTERACTS_WITH",
                        tail=other,
                        head_type="Drug",
                        tail_type="Drug",
                        head_id=drug_id,
                        tail_id=_concept_id(concept),
                        evidence_span=text,
                        attributes=attributes,
                    )
                )
            return Block(kind=BlockKind.PARAGRAPH, text=text, structured=facts, atomic=True)
        return None

    def _formulary_item(
        self, resource: dict[str, Any], medications: dict[str, dict[str, Any]]
    ) -> Block | None:
        name, drug_id, label = self._subject(resource, medications)
        if not name:
            return None
        tier = rule = limit = ""
        step: dict[str, Any] | None = None
        for extension in resource.get("extension", []):
            url = str(extension.get("url", ""))
            if url.endswith(TIER_EXTENSION):
                tier = _concept_text(extension.get("valueCodeableConcept"))
            elif url == PRIOR_AUTH_RULE_EXTENSION:
                rule = str(extension.get("valueString", ""))
            elif url == STEP_THERAPY_EXTENSION:
                step = extension.get("valueCodeableConcept")
            elif url == QUANTITY_LIMIT_EXTENSION:
                limit = str(extension.get("valueString", ""))
        medication = medications.get(str((resource.get("subject") or {}).get("reference"))) or {}
        details = [d for d in (label,) if d]
        synonyms = [str(s) for s in medication.get("synonym", [])]
        if synonyms:
            details.append("brand names: " + ", ".join(synonyms))
        text = f"Formulary item: {name}" + (f" ({'; '.join(details)})" if details else "")
        text += f" is covered under {tier}." if tier else " is listed."
        text += f" Prior authorization is required under rule {rule}." if rule else " No prior authorization."
        step_name = _concept_text(step)
        if step_name:
            text += f" Step therapy: covered only after a trial of {step_name}."
        if limit:
            text += f" Quantity limit: {limit}."
        facts: list[StructuredFact] = []
        attributes = {"quantity_limit": limit} if limit else {}

        def fact(relation: str, tail: str, tail_type: str, tail_id: str | None = None) -> None:
            facts.append(
                StructuredFact(
                    head=name,
                    relation=relation,
                    tail=tail,
                    head_type="Drug",
                    tail_type=tail_type,
                    head_id=drug_id,
                    tail_id=tail_id,
                    evidence_span=text,
                    attributes=attributes if relation == "COVERED_UNDER" else {},
                )
            )

        if tier:
            fact("COVERED_UNDER", tier, "FormularyTier")
        if rule:
            fact("REQUIRES_PRIOR_AUTH", rule, "PriorAuthRule")
        if step_name:
            fact("STEP_THERAPY_AFTER", step_name, "Drug", _concept_id(step))
        return Block(kind=BlockKind.PARAGRAPH, text=text, structured=facts, atomic=True)

    @staticmethod
    def _insurance_plan(resource: dict[str, Any]) -> list[Block]:
        blocks: list[Block] = []
        start = (resource.get("period") or {}).get("start")
        if start:
            blocks.append(paragraph(f"Effective from {start}."))
        for plan in resource.get("plan", []):
            tier = _concept_text(plan.get("type"))
            comments = "; ".join(
                str(c.get("comment")) for c in plan.get("generalCost", []) if c.get("comment")
            )
            if tier:
                blocks.append(paragraph(_sentence(f"{tier}: {comments}" if comments else tier)))
        return blocks

    @staticmethod
    def _plan_definition(resource: dict[str, Any]) -> list[Block]:
        blocks = [heading(str(resource.get("title") or resource.get("name") or "Protocol"), level=1)]
        meta = [
            f"Publisher: {resource['publisher']}" if resource.get("publisher") else "",
            f"Date: {resource['date']}" if resource.get("date") else "",
        ]
        meta_text = ". ".join(m for m in meta if m)
        if meta_text:
            blocks.append(paragraph(_sentence(meta_text)))
        if resource.get("description"):
            blocks.append(paragraph(str(resource["description"])))

        def walk(actions: list[dict[str, Any]], level: int) -> None:
            for action in actions:
                if action.get("title"):
                    blocks.append(heading(str(action["title"]), level=min(level, 6)))
                for key in ("description", "textEquivalent"):
                    if action.get(key):
                        blocks.append(paragraph(str(action[key])))
                walk(action.get("action", []), level + 1)

        walk(resource.get("action", []), 2)
        return blocks


# ----------------------------------------------------------------------------
# Dispatch
# ----------------------------------------------------------------------------

_LOADERS: dict[DocumentFormat, type[_BytesLoader]] = {
    DocumentFormat.PDF: PdfStructuredLoader,
    DocumentFormat.DOCX: DocxStructuredLoader,
    DocumentFormat.FHIR_JSON: FhirBundleLoader,
}


def loader_for(format: DocumentFormat, data: bytes, doc_id: str) -> _BytesLoader:
    try:
        loader = _LOADERS[DocumentFormat(format)]
    except (KeyError, ValueError):
        raise LoaderError(f"{doc_id}: no loader for the format {format!r}") from None
    return loader(data, doc_id)


def load_structured(format: DocumentFormat, data: bytes, doc_id: str) -> LoadedDocument:
    return loader_for(format, data, doc_id).load_structured()
