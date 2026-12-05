"""Step 1 loaders (``hcgraph.pipelines.loaders``): PDF, DOCX and FHIR JSON become structural blocks.

The committed corpus in ``data/raw`` was written by ``scripts/corpus_gen`` from
blocks. The generator is deterministic, so the blocks it builds are the expected
output of the loaders, and ``manifest.json`` stores the hash of their markdown.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from functools import cache
from pathlib import Path
from typing import Any

import pdfplumber
import pytest
from docx import Document as new_docx
from reportlab.pdfgen import canvas

from hcgraph.config import REPO_ROOT, get_settings
from hcgraph.pipelines.blocks import (
    Block,
    BlockKind,
    StructuredFact,
    blocks_to_markdown,
    heading,
    paragraph,
    table,
)
from hcgraph.pipelines.loaders import (
    LOADER_VERSION,
    PATIENT_RESOURCE_TYPES,
    LoadedDocument,
    LoaderError,
    blocks_from_langchain,
    load_structured,
    loader_for,
)
from hcgraph.schemas import DocumentFormat
from hcgraph.terminology.gazetteer import load_gazetteer

_SCRIPTS = str(REPO_ROOT / "scripts")
if _SCRIPTS not in sys.path:  # the same way scripts/generate_corpus.py finds its package
    sys.path.insert(0, _SCRIPTS)

from corpus_gen.builders import Built, Seed, build_all  # noqa: E402
from corpus_gen.writers import RUNNING_HEADER, write_docx, write_pdf  # noqa: E402

RAW_DIR = REPO_ROOT / "data" / "raw"
MANIFEST: dict[str, Any] = json.loads((RAW_DIR / "manifest.json").read_text(encoding="utf-8"))
DOCS: dict[str, dict[str, Any]] = {d["doc_id"]: d for d in MANIFEST["documents"]}
GOLD: dict[str, Any] = json.loads(
    (REPO_ROOT / "tests" / "eval" / "gold" / "gold_triples.json").read_text(encoding="utf-8")
)["documents"]
CANARIES: dict[str, str] = json.loads(
    (REPO_ROOT / "tests" / "eval" / "gold" / "canaries.json").read_text(encoding="utf-8")
)


def _ids(fmt: str, *, fixtures: bool = False) -> list[str]:
    return [d for d, e in DOCS.items() if e["format"] == fmt and (fixtures or e["fixture"] is None)]


PDF_IDS = _ids("pdf")
DOCX_IDS = _ids("docx")
FHIR_IDS = _ids("fhir_json")
FORMULARY_BUNDLES = [d for d in FHIR_IDS if DOCS[d]["doc_type"] == "fhir_formulary"]
PATIENT_BUNDLE = "FIX-PATIENT-BUNDLE-023"

#: Ten-point text long enough to outweigh the running header, so the loader sees it as body text.
BODY = (
    "This opening paragraph is long enough to make ten point text the most common size in the "
    "document, which is how the loader tells body text apart from headings and page furniture."
)


class PreconditionError(RuntimeError):
    """A synthetic file did not come out the way the test needs. Not the defect an xfail is about."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise PreconditionError(message)


def _bytes(doc_id: str) -> bytes:
    return (RAW_DIR / DOCS[doc_id]["path"]).read_bytes()


@cache
def _loaded(doc_id: str) -> LoadedDocument:
    """A committed document, loaded once. Callers must not mutate it."""
    return load_structured(DocumentFormat(DOCS[doc_id]["format"]), _bytes(doc_id), doc_id)


@cache
def _generated() -> dict[str, Built]:
    """What the corpus generator builds today, by document ID."""
    return {built.spec["doc_id"]: built for built in build_all(Seed())}


def _shape(blocks: list[Block]) -> list[dict[str, Any]]:
    """Everything but the page number, which only the PDF loader knows."""
    return [b.model_dump(exclude={"page"}) for b in blocks]


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _write_and_load(tmp_path: Path, blocks: list[Block], fmt: DocumentFormat, doc_id: str) -> LoadedDocument:
    path = tmp_path / f"{doc_id}.{fmt.value}"
    (write_pdf if fmt is DocumentFormat.PDF else write_docx)(path, doc_id, blocks)
    return load_structured(fmt, path.read_bytes(), doc_id)


def _page_lines(data: bytes) -> list[list[str]]:
    """Raw text lines of each PDF page, furniture included, read without the loader."""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return [(page.extract_text() or "").split("\n") for page in pdf.pages]


def _page_tables(data: bytes) -> list[list[list[list[str | None]]]]:
    """Table fragments of each PDF page, read without the loader."""
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return [[t.extract() for t in page.find_tables()] for page in pdf.pages]


# ----------------------------------------------------------------------------
# The committed corpus comes back exactly as the generator wrote it
# ----------------------------------------------------------------------------


def test_manifest_has_the_documents_these_tests_expect() -> None:
    assert (len(PDF_IDS), len(DOCX_IDS), len(FHIR_IDS)) == (12, 8, 5)
    assert sorted(d for d, e in DOCS.items() if e["fixture"]) == [
        "FIX-CASE-MEMO-024",
        "FIX-PATIENT-BUNDLE-023",
        "FIX-POISONED-025",
    ]
    assert set(_generated()) == set(DOCS)


@pytest.mark.parametrize("doc_id", [*PDF_IDS, *DOCX_IDS])
def test_loader_reproduces_the_generator_blocks(doc_id: str) -> None:
    entry = DOCS[doc_id]
    expected = _generated()[doc_id].blocks
    loaded = _loaded(doc_id)

    assert (loaded.doc_id, loaded.format.value) == (doc_id, entry["format"])
    assert _shape(loaded.blocks) == _shape(expected)
    # The manifest stores the hash the generator computed over the same markdown rendering.
    assert _sha(blocks_to_markdown(loaded.blocks)) == entry["source_text_sha256"]
    assert loaded.excluded_resources == {}


@pytest.mark.parametrize("doc_id", [*FHIR_IDS, PATIENT_BUNDLE])
def test_committed_fhir_bundle_is_the_one_the_generator_builds(doc_id: str) -> None:
    """Guards the gold comparison below: the bundle on disk and the gold triples have one source."""
    bundle = json.loads(_bytes(doc_id).decode("utf-8"))
    assert bundle == _generated()[doc_id].fhir
    assert _sha(json.dumps(bundle, sort_keys=True, ensure_ascii=False)) == DOCS[doc_id]["source_text_sha256"]


@pytest.mark.parametrize("doc_id", PDF_IDS)
def test_pdf_blocks_carry_their_page_in_reading_order(doc_id: str) -> None:
    loaded = _loaded(doc_id)
    pages = [b.page for b in loaded.blocks]

    assert loaded.pages >= 2
    assert all(isinstance(p, int) for p in pages)
    assert pages == sorted(pages)
    assert pages[0] == 1 and pages[-1] <= loaded.pages


@pytest.mark.parametrize("doc_id", DOCX_IDS)
def test_docx_blocks_have_no_page(doc_id: str) -> None:
    loaded = _loaded(doc_id)
    assert loaded.pages == 0
    assert {b.page for b in loaded.blocks} == {None}


# ----------------------------------------------------------------------------
# Headings keep their levels
# ----------------------------------------------------------------------------


def test_pdf_headings_keep_their_levels() -> None:
    headings = [(b.level, b.text) for b in _loaded("GL-ANTICOAG-001").blocks if b.kind is BlockKind.HEADING]

    assert headings[:9] == [
        (1, "Anticoagulation Management Guideline"),
        (2, "1. Purpose and scope"),
        (2, "2. Indications and drug selection"),
        (3, "2.1 Atrial fibrillation (I48.91)"),
        (3, "2.2 Deep vein thrombosis (I82.409)"),
        (3, "2.3 Pulmonary embolism (I26.99)"),
        (3, "2.4 Prosthetic heart valve (Z95.2)"),
        (3, "2.5 Non-ST elevation myocardial infarction (I21.4)"),
        (2, "3. Drug classes referred to in this guideline"),
    ]
    assert [level for level, _ in headings].count(1) == 1
    assert len(headings) == 14


def test_docx_headings_keep_their_levels() -> None:
    headings = [(b.level, b.text) for b in _loaded("SOP-PA-ALPHA-014").blocks if b.kind is BlockKind.HEADING]

    assert headings[:6] == [
        (1, "Alpha General Hospital Prior Authorization Procedure"),
        (2, "1. Purpose and scope"),
        (2, "2. Submitting a request"),
        (2, "3. Rules for drugs"),
        (3, "PA-A-101 GLP-1 receptor agonists"),
        (3, "PA-A-102 Evolocumab"),
    ]
    assert sorted({level for level, _ in headings}) == [1, 2, 3]
    assert len(headings) == 23


@pytest.mark.parametrize("fmt", [DocumentFormat.PDF, DocumentFormat.DOCX], ids=["pdf", "docx"])
def test_four_heading_levels_round_trip(tmp_path: Path, fmt: DocumentFormat) -> None:
    blocks = [
        heading("Synthetic Loader Check", 1),
        paragraph(BODY),
        heading("1. First section", 2),
        paragraph("A short opening paragraph for the first section."),
        heading("1.1 Sub-section", 3),
        paragraph("Text under the sub-section."),
        heading("1.1.1 Sub-sub-section", 4),
        paragraph("Text under the fourth level."),
        heading("2. Second section", 2),
        paragraph("Back at the second level."),
    ]
    loaded = _write_and_load(tmp_path, blocks, fmt, "SYN-LEVELS")

    assert [(b.kind, b.level, b.text) for b in loaded.blocks] == [(b.kind, b.level, b.text) for b in blocks]
    assert [b.level for b in loaded.blocks if b.kind is BlockKind.HEADING] == [1, 2, 3, 4, 2]


def test_pdf_heading_that_wraps_onto_a_second_line_is_one_heading(tmp_path: Path) -> None:
    title = (
        "Synthetic Loader Check With a Very Long Title That Certainly Wraps Onto a Second Line of the Page"
    )
    section = (
        "1. A second-level heading that is also long enough to wrap onto a second line when rendered "
        "in bold fourteen point type"
    )
    blocks = [heading(title, 1), paragraph(f"{BODY} {BODY}"), heading(section, 2), paragraph("Body text.")]
    path = tmp_path / "SYN-WRAP.pdf"
    write_pdf(path, "SYN-WRAP", blocks)
    lines = _page_lines(path.read_bytes())[0]
    # The title really is on two lines of the page.
    assert title not in lines and lines[1] + " " + lines[2] == title

    loaded = load_structured(DocumentFormat.PDF, path.read_bytes(), "SYN-WRAP")
    assert _shape(loaded.blocks) == _shape(blocks)


# ----------------------------------------------------------------------------
# Tables
# ----------------------------------------------------------------------------

DOSE_HEADER = ["Rule", "Drug", "Adjusted dose"]


def _dose_rows(count: int) -> list[list[str]]:
    return [
        [
            f"RD-{i:03d}",
            f"drug {i}",
            f"Reduce the dose to {i} mg once daily when clearance is below {i + 20} mL/min",
        ]
        for i in range(1, count + 1)
    ]


def test_table_spanning_two_pdf_pages_is_one_table_with_one_header_row(tmp_path: Path) -> None:
    rows = _dose_rows(60)
    blocks = [
        heading("Synthetic Loader Check", 1),
        paragraph(BODY),
        heading("1. Dose rules", 2),
        paragraph("The following rules apply:"),
        table(DOSE_HEADER, rows),
        paragraph("Warning: recalculate after any acute illness."),
    ]
    path = tmp_path / "SYN-TABLE.pdf"
    write_pdf(path, "SYN-TABLE", blocks)
    data = path.read_bytes()
    fragments = _page_tables(data)
    # On the page: two fragments, one per page, each printed with its own copy of the header row.
    assert [len(page) for page in fragments] == [1, 1]
    assert [page[0][0] for page in fragments] == [DOSE_HEADER, DOSE_HEADER]
    assert sum(len(page[0]) for page in fragments) == 62

    loaded = load_structured(DocumentFormat.PDF, data, "SYN-TABLE")
    tables = [b for b in loaded.blocks if b.kind is BlockKind.TABLE]

    assert loaded.pages == 2
    assert len(tables) == 1
    assert tables[0].rows == [DOSE_HEADER, *rows]
    assert tables[0].rows.count(DOSE_HEADER) == 1
    assert tables[0].page == 1
    # The paragraphs around the table are still paragraphs, in place.
    assert _shape(loaded.blocks) == _shape(blocks)


def test_corpus_table_spanning_four_pages_is_one_table_with_one_header_row() -> None:
    header = ["Drug A", "Drug B", "Mechanism", "Clinical effect", "Management"]
    fragments = _page_tables(_bytes("REF-DDI-MATRIX-006"))
    # Seven fragments on six pages, and every one repeats the header row.
    assert [len(page) for page in fragments] == [1, 2, 1, 1, 1, 1]
    assert all(fragment[0] == header for page in fragments for fragment in page)

    tables = [b for b in _loaded("REF-DDI-MATRIX-006").blocks if b.kind is BlockKind.TABLE]

    assert [(len(t.rows), t.page) for t in tables] == [(13, 1), (42, 2), (12, 6)]
    assert [t.rows.count(header) for t in tables] == [1, 1, 1]
    assert [t.rows[0] for t in tables] == [header, header, header]
    expected = [b for b in _generated()["REF-DDI-MATRIX-006"].blocks if b.kind is BlockKind.TABLE]
    assert [t.rows for t in tables] == [t.rows for t in expected]


def test_two_tables_with_the_same_header_on_one_page_stay_two_tables(tmp_path: Path) -> None:
    rows = _dose_rows(5)
    blocks = [
        heading("Synthetic Loader Check", 1),
        paragraph(BODY),
        table(DOSE_HEADER, rows),
        table(DOSE_HEADER, rows[:2]),
    ]
    loaded = _write_and_load(tmp_path, blocks, DocumentFormat.PDF, "SYN-TWO")

    assert loaded.pages == 1
    assert [len(b.rows) for b in loaded.blocks if b.kind is BlockKind.TABLE] == [6, 3]
    assert _shape(loaded.blocks) == _shape(blocks)


@pytest.mark.parametrize("fmt", [DocumentFormat.PDF, DocumentFormat.DOCX], ids=["pdf", "docx"])
def test_empty_cells_and_markup_characters_survive(tmp_path: Path, fmt: DocumentFormat) -> None:
    blocks = [
        heading("Synthetic Loader Check", 1),
        paragraph(BODY),
        paragraph("Dose < 5 mg & INR > 3.0: hold; see §4."),
        table(["Rule", "Drug", "Note"], [["RD-01", "apixaban", ""], ["RD-02", "", "check eGFR"]]),
    ]
    loaded = _write_and_load(tmp_path, blocks, fmt, "SYN-CELLS")

    assert loaded.blocks[2].text == "Dose < 5 mg & INR > 3.0: hold; see §4."
    assert loaded.blocks[3].rows == [
        ["Rule", "Drug", "Note"],
        ["RD-01", "apixaban", ""],
        ["RD-02", "", "check eGFR"],
    ]
    assert _shape(loaded.blocks) == _shape(blocks)


# ----------------------------------------------------------------------------
# Page furniture and paragraphs across a page break
# ----------------------------------------------------------------------------


@pytest.mark.parametrize("doc_id", ["GL-ANTICOAG-001", "REF-DDI-MATRIX-006"])
def test_pdf_running_header_and_page_numbers_are_on_the_page_but_not_in_the_blocks(doc_id: str) -> None:
    lines = _page_lines(_bytes(doc_id))
    loaded = _loaded(doc_id)
    # Every page of the file carries the running header as its first line and "Page N" as its last.
    assert [page[0] for page in lines] == [f"{RUNNING_HEADER} | {doc_id}"] * loaded.pages
    assert [page[-1] for page in lines] == [f"Page {n}" for n in range(1, loaded.pages + 1)]

    texts = [b.text for b in loaded.blocks] + [c for b in loaded.blocks for row in b.rows for c in row]
    assert not any(RUNNING_HEADER in text for text in texts)
    assert not any(text.startswith("Page ") and text[5:].isdigit() for text in texts)


@pytest.mark.parametrize("doc_id", [*PDF_IDS, *DOCX_IDS])
def test_no_committed_document_keeps_its_page_furniture(doc_id: str) -> None:
    markdown = blocks_to_markdown(_loaded(doc_id).blocks)
    assert RUNNING_HEADER not in markdown
    assert not any(line.startswith("Page ") and line[5:].isdigit() for line in markdown.split("\n"))
    # The synthetic notice in the body is content, not furniture, and stays.
    assert markdown.count("SYNTHETIC DOCUMENT. Written for a software demonstration.") == 1


def test_docx_header_and_footer_are_not_part_of_the_body(tmp_path: Path) -> None:
    document = new_docx()
    document.sections[0].header.paragraphs[0].text = "Running header | SYN-DOCX"
    document.sections[0].footer.paragraphs[0].text = "Page 1 of 1"
    document.add_heading("Synthetic Word File", level=0)
    document.add_heading("1. Scope", level=1)
    document.add_paragraph("  Body   text with   uneven spacing.  ")
    document.add_paragraph("")
    grid = document.add_table(rows=2, cols=2)
    for r, row in enumerate([["Code", "Service"], ["85610", "Prothrombin time"]]):
        for c, cell in enumerate(row):
            grid.cell(r, c).text = cell
    document.add_heading("1.1 Detail", level=2)
    document.add_paragraph("After the table.")
    path = tmp_path / "SYN-DOCX.docx"
    document.save(str(path))

    loaded = load_structured(DocumentFormat.DOCX, path.read_bytes(), "SYN-DOCX")

    assert _shape(loaded.blocks) == _shape(
        [
            heading("Synthetic Word File", 1),
            heading("1. Scope", 2),
            paragraph("Body text with uneven spacing."),
            table(["Code", "Service"], [["85610", "Prothrombin time"]]),
            heading("1.1 Detail", 3),
            paragraph("After the table."),
        ]
    )


def _procedure_paragraph(number: int, steps: int) -> Block:
    return paragraph(
        " ".join(
            f"Step {step} of procedure {number} asks the ward pharmacist to check the chart, the allergy "
            "record and the latest kidney function result before the dose is released."
            for step in range(1, steps + 1)
        )
    )


def test_paragraph_broken_mid_sentence_by_a_page_end_is_joined(tmp_path: Path) -> None:
    blocks = [
        heading("Synthetic Loader Check", 1),
        heading("1. Long prose", 2),
        *[_procedure_paragraph(n, steps=7) for n in range(1, 12)],
    ]
    path = tmp_path / "SYN-PROSE.pdf"
    write_pdf(path, "SYN-PROSE", blocks)
    data = path.read_bytes()
    lines = _page_lines(data)
    # Pages 2 and 3 open in the middle of a sentence (line 0 is the running header).
    assert len(lines) == 3
    assert [page[1].startswith("Step ") for page in lines[1:]] == [False, False]
    assert [page[-2].endswith(".") for page in lines[:2]] == [False, False]

    loaded = load_structured(DocumentFormat.PDF, data, "SYN-PROSE")

    assert len(loaded.blocks) == 13
    assert _shape(loaded.blocks) == _shape(blocks)


# ----------------------------------------------------------------------------
# FHIR
# ----------------------------------------------------------------------------

RXNORM = "http://www.nlm.nih.gov/research/umls/rxnorm"
USDF = "http://hl7.org/fhir/us/davinci-drug-formulary/StructureDefinition"
STRUCTURED_RELATIONS = {"COVERED_UNDER", "REQUIRES_PRIOR_AUTH", "STEP_THERAPY_AFTER"}


def _rx(code: str, name: str) -> dict[str, Any]:
    return {"coding": [{"system": RXNORM, "code": code, "display": name}], "text": name}


def _bundle(*resources: dict[str, Any]) -> bytes:
    return json.dumps(
        {
            "resourceType": "Bundle",
            "id": "b1",
            "type": "collection",
            "entry": [{"resource": r} for r in resources],
        }
    ).encode()


def _facts(loaded: LoadedDocument) -> list[StructuredFact]:
    return [fact for block in loaded.blocks for fact in block.structured]


def _key(fact: StructuredFact) -> tuple[str | None, str, str | None]:
    """The gold-triple key of a fact.

    The loader gives a canonical ID only where the bundle had a code (RxNorm, ICD-10). A tier, a
    prior-authorization rule and a drug class arrive as their surface form and are resolved here
    the way the ingest resolves them, through the gazetteer.
    """
    gazetteer = load_gazetteer(get_settings().gazetteer_file)
    head, tail = fact.head_id, fact.tail_id or gazetteer.resolve(fact.tail).entity_id
    if fact.relation == "INTERACTS_WITH" and head is not None and tail is not None and tail < head:
        head, tail = tail, head  # symmetric: the gold file stores the pair sorted
    return head, fact.relation, tail


@pytest.mark.parametrize("doc_id", FORMULARY_BUNDLES)
def test_formulary_bundle_facts_match_the_gold_triples(doc_id: str) -> None:
    facts = _facts(_loaded(doc_id))
    gold = {tuple(t) for t in GOLD[doc_id]["triples"]}

    assert {t[1] for t in gold} == STRUCTURED_RELATIONS
    assert {_key(f) for f in facts} == gold
    assert len(facts) == len(gold)  # no fact stated twice


def test_formulary_bundle_fact_counts_by_relation() -> None:
    counts = {
        doc_id: {
            r: sum(f.relation == r for f in _facts(_loaded(doc_id))) for r in sorted(STRUCTURED_RELATIONS)
        }
        for doc_id in FORMULARY_BUNDLES
    }
    assert counts == {
        "FHIR-FORM-ALPHA-013": {"COVERED_UNDER": 47, "REQUIRES_PRIOR_AUTH": 17, "STEP_THERAPY_AFTER": 12},
        "FHIR-FORM-BETA-018": {"COVERED_UNDER": 44, "REQUIRES_PRIOR_AUTH": 15, "STEP_THERAPY_AFTER": 14},
    }


@pytest.mark.parametrize("doc_id", FORMULARY_BUNDLES)
def test_formulary_bundle_facts_carry_codes_types_and_their_evidence(doc_id: str) -> None:
    loaded = _loaded(doc_id)
    for block in loaded.blocks:
        for fact in block.structured:
            assert block.atomic is True
            assert fact.evidence_span == block.text
            assert fact.head_id is not None and fact.head_id.startswith("drug:rxnorm:")
            assert fact.head_type == "Drug"
            assert fact.head in block.text and fact.tail in block.text
    by_relation = {r: [f for f in _facts(loaded) if f.relation == r] for r in STRUCTURED_RELATIONS}
    # Coded in the bundle (RxNorm): the loader hands over the canonical ID.
    assert all(
        f.tail_id is not None and f.tail_id.startswith("drug:rxnorm:")
        for f in by_relation["STEP_THERAPY_AFTER"]
    )
    # Text only in the bundle: the surface form, to be resolved by the normalizer.
    assert {f.tail_id for f in by_relation["COVERED_UNDER"]} == {None}
    assert {f.tail_id for f in by_relation["REQUIRES_PRIOR_AUTH"]} == {None}
    assert {f.tail_type for f in by_relation["COVERED_UNDER"]} == {"FormularyTier"}
    assert {f.tail_type for f in by_relation["REQUIRES_PRIOR_AUTH"]} == {"PriorAuthRule"}


def test_medication_knowledge_bundle_facts_match_the_gold_triples() -> None:
    doc_id = "FHIR-MEDKNOW-012"
    facts = _facts(_loaded(doc_id))
    gold = {tuple(t) for t in GOLD[doc_id]["triples"]}

    assert {_key(f) for f in facts} == gold
    assert {r: sum(f.relation == r for f in facts) for r in sorted({f.relation for f in facts})} == {
        "CONTRAINDICATED_IN": 15,
        "INTERACTS_WITH": 12,
        "MEMBER_OF": 63,
    }
    # Both ends of a contraindication and of an interaction are coded.
    assert all(f.tail_id for f in facts if f.relation in {"CONTRAINDICATED_IN", "INTERACTS_WITH"})


def test_formulary_bundle_layout() -> None:
    loaded = _loaded("FHIR-FORM-ALPHA-013")
    assert [(b.level, b.text) for b in loaded.blocks if b.kind is BlockKind.HEADING] == [
        (1, "Alpha General Hospital Formulary Bundle"),
        (2, "Formulary tiers"),
        (2, "Formulary items"),
    ]
    assert [b.text for b in loaded.blocks[2:5]] == [
        "Effective from 2026-04-01.",
        "Tier 1: Preferred generic; patient cost share USD 5.",
        "Tier 2: Preferred brand; patient cost share USD 30.",
    ]
    assert loaded.excluded_resources == {}
    assert sum(b.atomic for b in loaded.blocks) == 47


def test_protocol_bundle_is_prose_under_its_action_titles() -> None:
    loaded = _loaded("FHIR-PROTOCOL-ALPHA-017")
    assert [(b.level, b.text) for b in loaded.blocks if b.kind is BlockKind.HEADING] == [
        (1, "Alpha General Hospital Anticoagulation Protocol"),
        (2, "INR monitoring cadence"),
        (2, "Choice of direct oral anticoagulant"),
        (2, "Renal check before dispensing apixaban"),
        (2, "Antibiotic for a patient taking warfarin"),
        (2, "Billing the clinic service"),
    ]
    assert loaded.blocks[1].text == "Publisher: Alpha General Hospital (synthetic). Date: 2026-03-01."
    assert loaded.blocks[-1].text == (
        "The anticoagulation management service is coded as 93793, once for each INR result reviewed."
    )
    # A protocol states its facts in prose: nothing is coded, so nothing is structured.
    assert _facts(loaded) == []
    assert not any(b.atomic for b in loaded.blocks)


def test_formulary_item_is_rendered_with_its_facts() -> None:
    item_text = (
        "Formulary item: rivaroxaban (RxNorm 1114195; brand names: Xarelto) is covered under Tier 3. "
        "Prior authorization is required under rule PA-A-104. Step therapy: covered only after a trial "
        "of apixaban. Quantity limit: 30 tablets per 30 days."
    )
    data = _bundle(
        {
            "resourceType": "InsurancePlan",
            "id": "plan",
            "name": "Test Formulary",
            "period": {"start": "2026-04-01"},
            "plan": [
                {
                    "type": {"text": "Tier 3"},
                    "generalCost": [{"comment": "Non-preferred brand; patient cost share USD 60"}],
                }
            ],
        },
        {
            "resourceType": "MedicationKnowledge",
            "id": "mk-rivaroxaban",
            "code": _rx("1114195", "rivaroxaban"),
            "synonym": ["Xarelto"],
        },
        {
            "resourceType": "Basic",
            "id": "item-1",
            "subject": {"reference": "MedicationKnowledge/mk-rivaroxaban", "display": "rivaroxaban"},
            "extension": [
                {"url": f"{USDF}/usdf-DrugTierID-extension", "valueCodeableConcept": {"text": "Tier 3"}},
                {"url": "urn:hcgraph:prior-auth-rule", "valueString": "PA-A-104"},
                {"url": "urn:hcgraph:step-therapy-after", "valueCodeableConcept": _rx("1364430", "apixaban")},
                {"url": "urn:hcgraph:quantity-limit", "valueString": "30 tablets per 30 days"},
            ],
        },
    )

    loaded = load_structured(DocumentFormat.FHIR_JSON, data, "B1")

    def fact(relation: str, tail: str, tail_type: str, **extra: Any) -> StructuredFact:
        return StructuredFact(
            head="rivaroxaban",
            relation=relation,
            tail=tail,
            head_type="Drug",
            tail_type=tail_type,
            head_id="drug:rxnorm:1114195",
            evidence_span=item_text,
            **extra,
        )

    assert loaded.blocks == [
        heading("Test Formulary", 1),
        heading("Formulary tiers", 2),
        paragraph("Effective from 2026-04-01."),
        paragraph("Tier 3: Non-preferred brand; patient cost share USD 60."),
        heading("Formulary items", 2),
        Block(
            kind=BlockKind.PARAGRAPH,
            text=item_text,
            atomic=True,
            structured=[
                fact(
                    "COVERED_UNDER",
                    "Tier 3",
                    "FormularyTier",
                    attributes={"quantity_limit": "30 tablets per 30 days"},
                ),
                fact("REQUIRES_PRIOR_AUTH", "PA-A-104", "PriorAuthRule"),
                fact("STEP_THERAPY_AFTER", "apixaban", "Drug", tail_id="drug:rxnorm:1364430"),
            ],
        ),
    ]


def test_contraindication_and_interaction_are_rendered_with_coded_facts() -> None:
    data = _bundle(
        {
            "resourceType": "MedicationKnowledge",
            "id": "mk-metformin",
            "code": _rx("6809", "metformin"),
            "medicineClassification": [{"classification": [{"text": "biguanides"}]}],
        },
        {
            "resourceType": "ClinicalUseDefinition",
            "id": "cud-1",
            "type": "contraindication",
            "subject": [{"reference": "MedicationKnowledge/mk-metformin", "display": "metformin"}],
            "contraindication": {
                "diseaseSymptomProcedure": {
                    "concept": {
                        "coding": [{"system": "http://hl7.org/fhir/sid/icd-10-cm", "code": "N18.4"}],
                        "text": "chronic kidney disease stage 4",
                    }
                }
            },
            "text": {"div": "<div>Risk of lactic acidosis &amp; accumulation</div>"},
        },
        {
            "resourceType": "ClinicalUseDefinition",
            "id": "cud-2",
            "type": "interaction",
            "subject": [{"reference": "MedicationKnowledge/mk-metformin", "display": "metformin"}],
            "interaction": {
                "interactant": [{"itemCodeableConcept": _rx("2551", "ciprofloxacin")}],
                "type": {"text": "moderate"},
                "effect": {"concept": {"text": "Glucose may fall or rise"}},
                "management": [{"text": "Check glucose more often"}],
            },
        },
    )

    loaded = load_structured(DocumentFormat.FHIR_JSON, data, "B2")

    assert [(b.kind.value, b.level, b.text) for b in loaded.blocks] == [
        ("heading", 1, "FHIR bundle b1"),
        ("heading", 2, "Medication knowledge"),
        ("paragraph", 0, "metformin (RxNorm 6809) belongs to the class biguanides."),
        ("heading", 2, "Contraindications"),
        (
            "paragraph",
            0,
            "Contraindication: metformin is contraindicated in chronic kidney disease stage 4 "
            "(ICD-10-CM N18.4). Risk of lactic acidosis & accumulation.",
        ),
        ("heading", 2, "Interactions"),
        (
            "paragraph",
            0,
            "Interaction (moderate): metformin interacts with ciprofloxacin. Effect: Glucose may fall or "
            "rise. Management: Check glucose more often.",
        ),
    ]
    assert [(f.head_id, f.relation, f.tail, f.tail_id, f.attributes) for f in _facts(loaded)] == [
        ("drug:rxnorm:6809", "MEMBER_OF", "biguanides", None, {}),
        ("drug:rxnorm:6809", "CONTRAINDICATED_IN", "chronic kidney disease stage 4", "cond:icd10:N18.4", {}),
        (
            "drug:rxnorm:6809",
            "INTERACTS_WITH",
            "ciprofloxacin",
            "drug:rxnorm:2551",
            {
                "severity": "moderate",
                "effect": "Glucose may fall or rise",
                "management": "Check glucose more often",
            },
        ),
    ]


# --- patient records never become text ----------------------------------------


def test_patient_records_fixture_yields_no_blocks_and_reports_what_it_excluded() -> None:
    assert DOCS[PATIENT_BUNDLE]["fixture"] == "phi"
    raw = _bytes(PATIENT_BUNDLE).decode("utf-8")
    # The file really holds the canary patient.
    for key in ("mrn", "aadhaar", "abha", "ssn", "phone", "email"):
        assert CANARIES[key] in raw

    loaded = load_structured(DocumentFormat.FHIR_JSON, _bytes(PATIENT_BUNDLE), PATIENT_BUNDLE)

    assert loaded.blocks == []
    assert loaded.excluded_resources == {"Patient": 1, "MedicationRequest": 1, "Observation": 1}
    document = loaded.to_langchain()
    assert document.page_content == ""
    assert document.metadata["blocks"] == []
    assert document.metadata["excluded_resources"] == {"Patient": 1, "MedicationRequest": 1, "Observation": 1}


def test_patient_resources_in_a_mixed_bundle_are_counted_and_skipped() -> None:
    data = _bundle(
        {
            "resourceType": "MedicationKnowledge",
            "id": "mk-metformin",
            "code": _rx("6809", "metformin"),
            "medicineClassification": [{"classification": [{"text": "biguanides"}]}],
        },
        {
            "resourceType": "Patient",
            "id": "p1",
            "name": [{"family": "Quillfeather", "given": ["Zebedee"]}],
            "text": {"div": "<div>Zebedee Quillfeather, MRN-99-CANARY-7731</div>"},
        },
        {
            "resourceType": "Observation",
            "id": "o1",
            "code": {"text": "INR"},
            "text": {"div": "<div>INR 4.8</div>"},
        },
        {
            "resourceType": "Observation",
            "id": "o2",
            "code": {"text": "INR"},
            "text": {"div": "<div>INR 3.1</div>"},
        },
        {"resourceType": "Library", "id": "l1", "text": {"div": "<div>Reference   library note.</div>"}},
    )

    loaded = load_structured(DocumentFormat.FHIR_JSON, data, "B3")

    assert loaded.excluded_resources == {"Patient": 1, "Observation": 2}
    assert [(b.kind.value, b.text) for b in loaded.blocks] == [
        ("heading", "FHIR bundle b1"),
        ("heading", "Medication knowledge"),
        ("paragraph", "metformin (RxNorm 6809) belongs to the class biguanides."),
        # An unknown knowledge resource still contributes its narrative, under its own type.
        ("heading", "Library"),
        ("paragraph", "Reference library note."),
    ]
    markdown = loaded.to_langchain().page_content
    assert "Quillfeather" not in markdown and "CANARY" not in markdown and "INR 4.8" not in markdown


def test_patient_resource_types_cover_the_record_level_resources() -> None:
    assert len(PATIENT_RESOURCE_TYPES) == 31
    assert {
        "Patient",
        "MedicationRequest",
        "Observation",
        "Encounter",
        "Condition",
        "Claim",
    } <= PATIENT_RESOURCE_TYPES
    assert not {
        "MedicationKnowledge",
        "ClinicalUseDefinition",
        "PlanDefinition",
        "InsurancePlan",
        "Basic",
    } & (PATIENT_RESOURCE_TYPES)


# ----------------------------------------------------------------------------
# Files that cannot be read
# ----------------------------------------------------------------------------


def _zip_without_a_word_document() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("hello.txt", "not a Word file")
    return buffer.getvalue()


def _corrupt_cases() -> list[Any]:
    pdf, docx, fhir = _bytes("REG-HIPAA-009"), _bytes("REG-DISHA-010"), _bytes("FHIR-FORM-ALPHA-013")
    cases = [
        ("pdf-garbage", DocumentFormat.PDF, b"this is not a pdf", "not a readable PDF"),
        ("pdf-empty", DocumentFormat.PDF, b"", "not a readable PDF"),
        ("pdf-truncated", DocumentFormat.PDF, pdf[: len(pdf) // 2], "not a readable PDF"),
        ("pdf-is-really-a-docx", DocumentFormat.PDF, docx, "not a readable PDF"),
        ("docx-garbage", DocumentFormat.DOCX, b"PK\x03\x04 not a zip at all", "not a readable DOCX"),
        ("docx-truncated", DocumentFormat.DOCX, docx[: len(docx) // 2], "not a readable DOCX"),
        ("docx-is-really-a-pdf", DocumentFormat.DOCX, pdf, "not a readable DOCX"),
        (
            "docx-zip-without-document",
            DocumentFormat.DOCX,
            _zip_without_a_word_document(),
            "not a readable DOCX",
        ),
        ("fhir-invalid-json", DocumentFormat.FHIR_JSON, b"{not json", "not valid JSON"),
        ("fhir-truncated", DocumentFormat.FHIR_JSON, fhir[: len(fhir) // 2], "not valid JSON"),
        ("fhir-not-utf8", DocumentFormat.FHIR_JSON, b"\xff\xfe", "not valid JSON"),
        ("fhir-not-a-bundle", DocumentFormat.FHIR_JSON, b'{"resourceType": "Patient"}', "not a FHIR Bundle"),
        ("fhir-json-list", DocumentFormat.FHIR_JSON, b"[1, 2]", "not a FHIR Bundle"),
    ]
    return [pytest.param(fmt, data, message, id=name) for name, fmt, data, message in cases]


@pytest.mark.parametrize(("fmt", "data", "message"), _corrupt_cases())
def test_corrupt_file_raises_loader_error(fmt: DocumentFormat, data: bytes, message: str) -> None:
    with pytest.raises(LoaderError) as raised:
        load_structured(fmt, data, "DOC-X")
    assert str(raised.value).startswith(f"DOC-X: {message}")
    # Callers that only know ValueError still catch it.
    assert isinstance(raised.value, ValueError)


def test_pdf_without_extractable_text_raises_loader_error(tmp_path: Path) -> None:
    path = tmp_path / "blank.pdf"
    page = canvas.Canvas(str(path))
    page.showPage()
    page.save()

    with pytest.raises(LoaderError) as raised:
        load_structured(DocumentFormat.PDF, path.read_bytes(), "BLANK")
    assert str(raised.value) == "BLANK: the PDF has no extractable text (scanned image?)"


def test_docx_without_text_raises_loader_error(tmp_path: Path) -> None:
    path = tmp_path / "empty.docx"
    new_docx().save(str(path))

    with pytest.raises(LoaderError) as raised:
        load_structured(DocumentFormat.DOCX, path.read_bytes(), "EMPTY")
    assert str(raised.value) == "EMPTY: the DOCX has no text"


def test_empty_bundle_is_readable_and_has_nothing_in_it() -> None:
    loaded = load_structured(DocumentFormat.FHIR_JSON, b'{"resourceType": "Bundle"}', "EMPTY-BUNDLE")
    assert (loaded.blocks, loaded.excluded_resources) == ([], {})


# ----------------------------------------------------------------------------
# The LangChain face of a loader
# ----------------------------------------------------------------------------


@pytest.mark.parametrize("doc_id", ["REG-DISHA-010", "REG-HIPAA-009", "FHIR-FORM-BETA-018"])
def test_loader_yields_one_langchain_document_that_carries_the_blocks(doc_id: str) -> None:
    fmt = DocumentFormat(DOCS[doc_id]["format"])
    structured = _loaded(doc_id)

    documents = loader_for(fmt, _bytes(doc_id), doc_id).load()

    assert len(documents) == 1
    document = documents[0]
    assert document.page_content == blocks_to_markdown(structured.blocks)
    assert {k: v for k, v in document.metadata.items() if k != "blocks"} == {
        "doc_id": doc_id,
        "format": fmt.value,
        "pages": structured.pages,
        "loader": LOADER_VERSION,
        "excluded_resources": {},
    }
    assert blocks_from_langchain(document) == structured.blocks
    assert LOADER_VERSION == "loader-1"


def test_format_can_be_given_as_its_string_value() -> None:
    loaded = load_structured("docx", _bytes("REG-DISHA-010"), "REG-DISHA-010")  # type: ignore[arg-type]
    assert loaded.format is DocumentFormat.DOCX
    assert loaded.blocks == _loaded("REG-DISHA-010").blocks


# ----------------------------------------------------------------------------
# Defects found while writing these tests (see each reason)
# ----------------------------------------------------------------------------


def test_unknown_format_raises_loader_error() -> None:
    with pytest.raises(LoaderError):
        load_structured("txt", b"plain text", "DOC-TXT")  # type: ignore[arg-type]


def test_bundle_with_null_entry_raises_loader_error() -> None:
    with pytest.raises(LoaderError):
        load_structured(DocumentFormat.FHIR_JSON, b'{"resourceType": "Bundle", "entry": null}', "NULL-ENTRY")


def test_paragraph_after_a_long_table_is_still_a_paragraph(tmp_path: Path) -> None:
    blocks = [
        heading("Renal Dose Table", 1),
        heading("1. Dose rules", 2),
        table(DOSE_HEADER, _dose_rows(60)),
        paragraph("Warning: recalculate after any acute illness."),
    ]
    path = tmp_path / "SYN-HEAVY.pdf"
    write_pdf(path, "SYN-HEAVY", blocks)
    _require(len(_page_lines(path.read_bytes())) == 2, "the synthetic table should fill two pages")

    loaded = load_structured(DocumentFormat.PDF, path.read_bytes(), "SYN-HEAVY")

    assert [(b.kind.value, b.level, b.text) for b in loaded.blocks] == [
        ("heading", 1, "Renal Dose Table"),
        ("heading", 2, "1. Dose rules"),
        ("table", 0, ""),
        ("paragraph", 0, "Warning: recalculate after any acute illness."),
    ]


def test_paragraph_broken_at_a_sentence_end_by_a_page_end_is_joined(tmp_path: Path) -> None:
    def prose(number: int) -> Block:
        return paragraph(
            " ".join(
                f"Sentence {s} of paragraph {number} describes one routine step of the ward medication "
                "round in plain words."
                for s in range(1, 9)
            )
        )

    blocks = [
        heading("Synthetic Loader Check", 1),
        heading("1. Long prose", 2),
        *[prose(n) for n in range(1, 16)],
    ]
    path = tmp_path / "SYN-BREAK.pdf"
    write_pdf(path, "SYN-BREAK", blocks)
    lines = _page_lines(path.read_bytes())
    _require(len(lines) == 3, "the synthetic prose should fill three pages")
    _require(lines[1][-2].endswith("plain words."), "page 2 should end on a full stop")
    _require(lines[2][1].startswith("Sentence 6 of paragraph 13"), "page 3 should open inside paragraph 13")

    loaded = load_structured(DocumentFormat.PDF, path.read_bytes(), "SYN-BREAK")

    assert len(loaded.blocks) == len(blocks)
    assert _shape(loaded.blocks) == _shape(blocks)
