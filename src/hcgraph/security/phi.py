"""PHI detection and redaction (the engine behind ``phi_redaction_scrubber``).

Pattern- and context-based, covering the HIPAA Safe Harbor identifier types that
can appear in text plus the Indian identifiers a DISHA deployment meets (Aadhaar,
ABHA, PAN). It is not statistical NER: a name is found through its context
(a label, an honorific, a registry of given names) and then every later
occurrence of that name is redacted too. The README states this limit.

Design constraints that matter for a clinical corpus:
- Doses, lab thresholds, ICD-10/CPT codes, policy IDs and regulation citations
  must survive untouched, so numeric patterns demand a format or a context.
- Dates are redacted only where they relate to a person. "Effective from
  2026-04-01" on a policy is not PHI; an admission date next to a name is.
- A finding never stores the value it matched, only its type and position.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import StrEnum


class PhiType(StrEnum):
    NAME = "NAME"
    MRN = "MRN"
    SSN = "SSN"
    AADHAAR = "AADHAAR"
    ABHA = "ABHA"
    PAN = "PAN"
    PHONE = "PHONE"
    EMAIL = "EMAIL"
    DOB = "DOB"
    DATE = "DATE"
    ADDRESS = "ADDRESS"
    AGE = "AGE"
    ACCOUNT = "ACCOUNT"
    URL = "URL"
    IP = "IP"


#: Identifier types that point at one person on their own.
DIRECT_IDENTIFIERS = frozenset(
    {PhiType.NAME, PhiType.MRN, PhiType.SSN, PhiType.AADHAAR, PhiType.ABHA, PhiType.PAN, PhiType.DOB}
)


@dataclass(frozen=True)
class PhiFinding:
    type: PhiType
    start: int
    end: int

    @property
    def placeholder(self) -> str:
        return f"[REDACTED:{self.type.value}]"


@dataclass
class ScrubResult:
    text: str
    findings: list[PhiFinding] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        return dict(Counter(f.type.value for f in self.findings))

    @property
    def found(self) -> bool:
        return bool(self.findings)

    @property
    def direct_identifier_count(self) -> int:
        return sum(1 for f in self.findings if f.type in DIRECT_IDENTIFIERS)


_MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|"
    r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
# The numeric forms need a boundary on both sides, or "10.0.0.12" would read as a date.
_DATE = (
    r"(?:(?<![\w./-])(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{4}-\d{2}-\d{2})(?![\w/-]|\.\d)|"
    rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH}\.?,?\s+\d{{4}}\b|\b{_MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}\b)"
)
_CAP = r"[A-Z][a-z]+(?:[-'][A-Z][a-z]+)?"

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
# The last character is never sentence punctuation, so "... at http://host/form." keeps its full stop.
_URL = re.compile(r"\bhttps?://[^\s<>\")\]]*[^\s<>\")\].,;:!?']", re.IGNORECASE)
_IP = re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?!\d|\.\d)")
# "section 4.2.1.3" is a heading number, not an address on a network.
_NUMBERING = re.compile(
    r"(?i)(?:\bsections?|\bsec\.?|\bclauses?|\bpara(?:graph)?s?|§|\bversion|\bver\.?|\brules?|\bitems?|"
    r"\bsteps?|\bappendix|\bannex|\btable|\bfigure|\bchapter)\s*$"
)
_SSN = re.compile(r"(?<![\dA-Za-z-])\d{3}-\d{2}-\d{4}(?![\d-])")
_ABHA = re.compile(r"(?<![\dA-Za-z-])\d{2}-\d{4}-\d{4}-\d{4}(?![\d-])")
_AADHAAR = re.compile(r"(?<![\dA-Za-z-])[2-9]\d{3}[ -]\d{4}[ -]\d{4}(?![\d-])")
_AADHAAR_LABELLED = re.compile(
    r"(?i)\b(?:aadhaar|aadhar|uidai)\b(?:\s+(?:number|no\.?))?\s*[:#]?\s*([2-9]\d{11})(?!\d)"
)
_PAN = re.compile(r"(?<![A-Za-z0-9])[A-Z]{5}\d{4}[A-Z](?![A-Za-z0-9])")
_MRN = re.compile(
    r"(?i)(?:\b(?:MRN|UHID)\b[\s:#-]*"
    r"|\b(?:medical record|patient|hospital|record)\s+(?:number|no\.?|id)\s*[:#]?\s*)"
    r"([A-Z0-9][A-Z0-9/-]{3,})"
)
_ACCOUNT = re.compile(
    r"(?i)\b(?:account|policy|member|beneficiary|insurance|certificate|licen[cs]e|passport|serial|device)"
    r"\s+(?:number|no\.?|id|#)\s*[:#]?\s*([A-Z0-9][A-Z0-9-]{5,})"
)
_PHONE_INTL = re.compile(r"(?<![\w+])\+\d{1,3}[\s.-]?(?:\(?\d{2,5}\)?[\s.-]?){2,4}\d{2,4}(?!\w)")
_PHONE_US = re.compile(r"(?<![\w(])\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?!\w)")
_PHONE_LABELLED = re.compile(
    r"(?i)\b(?:phone|telephone|tel|mobile|cell|fax|contact number|reached (?:on|at)|call)\b\.?\s*[:#]?\s*"
    r"(\+?\d[\d\s().-]{6,16}\d)"
)
# "Contact Dr. Rao on 98765 43210": the verb, then "on" or "at", then the number.
_PHONE_AFTER_VERB = re.compile(
    r"(?i)\b(?:contact|call|phone|ring|text|reach(?:ed)?|whatsapp)\b[^\n;]{0,40}?\b(?:on|at)\s+(\+?\d[\d\s().-]{6,16}\d)"
)
# An Indian mobile number written without spaces. The spaced form needs a label,
# because two adjacent five-digit billing codes look exactly like it.
_PHONE_IN = re.compile(r"(?<![\w-])[6-9]\d{9}(?![\w-])")
_DOB = re.compile(rf"(?i)\b(?:DOB|date of birth|born(?: on)?|birth ?date)\b\s*[:#]?\s*({_DATE})")
_DATE_KEYED = re.compile(
    rf"(?i)\b(?:admitted|discharged|seen|died|deceased|transferred|operated|date of service|"
    rf"date of admission|date of discharge)\b[^.\n]{{0,25}}?({_DATE})"
)
_ANY_DATE = re.compile(_DATE)
_AGE = re.compile(r"(?i)\b(?:(9\d|1[01]\d)[- ]year[- ]old|aged?\s+(9\d|1[01]\d)(?:\s+years)?)\b")
_TOWN_AND_CODE = rf"(?:\.?,?\s+{_CAP}(?:\s+{_CAP})?\s+\d{{5,6}}(?:-\d{{4}})?)?"
# The full stop after the street word is part of the match only when a town and postal code
# follow ("12 Park St., Springfield 62704"); otherwise it ends the sentence and stays.
_ADDRESS = re.compile(
    rf"\b\d{{1,5}}[A-Za-z]?\s+(?:{_CAP}\s+){{1,3}}"
    r"(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Boulevard|Blvd|Drive|Dr|Way|Court|Ct|Nagar|Marg|Colony|Layout|Cross)\b"
    + _TOWN_AND_CODE
)
# "12 MG Road": initials in the street name. Only before a street word written in full, so a
# dose such as "500 MG" followed by "Dr." is never read as an address.
_ADDRESS_INITIALS = re.compile(
    rf"\b\d{{1,5}}[A-Za-z]?\s+(?:(?:{_CAP}|[A-Z]{{1,3}})\s+){{1,3}}"
    r"(?:Street|Road|Avenue|Lane|Boulevard|Nagar|Marg|Colony|Layout)\b" + _TOWN_AND_CODE
)

_HONORIFIC = re.compile(rf"\b(?:Mr|Mrs|Ms|Miss|Mx|Dr|Shri|Smt|Sri|Prof)\.?\s+({_CAP}(?:\s+{_CAP}){{0,2}})")
_NAME_LABELLED = re.compile(
    rf"\b(?:Patient(?: name)?|Name|Pt|Subject|Guardian|Next of kin|Relative|Daughter|Son|Wife|Husband|"
    rf"Mother|Father|Spouse|Caregiver)\s*:\s*({_CAP}(?:\s+{_CAP}){{1,2}})"
)
_NAME_AFTER_ROLE = re.compile(
    rf"\b(?:patient|client|resident|subject|his (?:daughter|son|wife)|her (?:daughter|son|husband))\s+"
    rf"({_CAP}\s+{_CAP})\b"
)

#: Capitalized words that follow "patient" in ordinary policy text and are not names.
_NOT_NAMES = frozenset(
    [
        "Access",
        "Request",
        "Requests",
        "Record",
        "Records",
        "Safety",
        "Care",
        "Rights",
        "Portal",
        "Information",
        "Data",
        "Privacy",
        "Education",
        "Identifier",
        "Name",
        "Consent",
        "Population",
        "Outcomes",
        "History",
        "Status",
        "Group",
        "Groups",
        "Level",
        "Levels",
        "Review",
        "Self",
        "Cost",
        "Share",
        "Assistance",
        "Program",
        "Programme",
        "Advocate",
        "Services",
        "Service",
        "Summary",
        "Bundle",
        "Experience",
        "Centre",
        "Center",
        "General",
        "Hospital",
        "Medical",
        "Clinic",
        "Authorization",
        "Procedure",
        "Policy",
        "Guideline",
        "Manual",
        "Officer",
        "Board",
        # Numbered things: "Mark Tier 3 drugs as non-preferred" is an instruction, not a person.
        "Tier",
        "Tiers",
        "Step",
        "Stage",
        "Class",
        "Schedule",
        "Category",
        "Section",
        "Table",
        "Grade",
        "Phase",
        "Type",
        "Part",
        "Rule",
        "Code",
        "Item",
        "Appendix",
        "Annex",
        "Drug",
        "Drugs",
        "Dose",
        "Doses",
        "Order",
        "Orders",
    ]
)

#: A small registry of common given names. A registry name followed by a capitalized
#: word is treated as a person even without a label.
_GIVEN_NAMES = frozenset(
    [
        "James",
        "John",
        "Robert",
        "Michael",
        "William",
        "David",
        "Richard",
        "Joseph",
        "Thomas",
        "Charles",
        "Mary",
        "Patricia",
        "Jennifer",
        "Linda",
        "Elizabeth",
        "Barbara",
        "Susan",
        "Jessica",
        "Sarah",
        "Karen",
        "Daniel",
        "Matthew",
        "Anthony",
        "Mark",
        "Paul",
        "Steven",
        "Andrew",
        "Kevin",
        "Brian",
        "George",
        "Nancy",
        "Lisa",
        "Margaret",
        "Sandra",
        "Ashley",
        "Emily",
        "Donna",
        "Michelle",
        "Carol",
        "Amanda",
        "Melissa",
        "Deborah",
        "Stephanie",
        "Rajesh",
        "Suresh",
        "Ramesh",
        "Mahesh",
        "Amit",
        "Anil",
        "Sunil",
        "Vijay",
        "Sanjay",
        "Rahul",
        "Rohit",
        "Arjun",
        "Vikram",
        "Ravi",
        "Ashok",
        "Deepak",
        "Priya",
        "Pooja",
        "Neha",
        "Anjali",
        "Sunita",
        "Anita",
        "Kavita",
        "Meena",
        "Lakshmi",
        "Sita",
        "Geeta",
        "Rekha",
        "Asha",
        "Usha",
        "Divya",
        "Shreya",
        "Mohammed",
        "Ahmed",
        "Ali",
        "Fatima",
        "Ayesha",
        "Aisha",
        "Imran",
        "Salman",
        "Zebedee",
    ]
)
# Anchored on the given name itself. Scanning pairs of capitalised words would read
# "Contact Priya Sharma" as the pair "Contact Priya" and never look at "Priya Sharma".
_REGISTRY_NAME = re.compile(rf"\b(?:{'|'.join(sorted(_GIVEN_NAMES))})\s+({_CAP})\b")

#: Short words that are also ordinary words or abbreviations. Inside a name span they are
#: redacted with it, but they are not searched for in the rest of the document: a patient
#: called May must not blank every date in May.
_NOT_PROPAGATED = frozenset(
    [
        "May",
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "Jun",
        "Jul",
        "Aug",
        "Sep",
        "Oct",
        "Nov",
        "Dec",
        "Mon",
        "Tue",
        "Wed",
        "Thu",
        "Fri",
        "Sat",
        "Sun",
        "The",
        "And",
        "For",
        "Not",
        "But",
        "Was",
        "Has",
        "Had",
        "Can",
        "Her",
        "His",
        "Him",
        "She",
        "Who",
        "Any",
        "All",
        "New",
        "Old",
        "One",
        "Two",
        "Six",
        "Ten",
        "See",
        "Per",
        "Via",
        "Yes",
        "Use",
        "Day",
        "Age",
        "Sex",
        "Son",
        "Mr",
        "Mrs",
        "Ms",
        "Dr",
        "He",
        "It",
        "In",
        "On",
        "At",
        "To",
        "If",
        "Is",
        "As",
        "An",
        "Or",
        "No",
        "So",
        "We",
        "My",
        "By",
        "Do",
        "Of",
        "Up",
        "Be",
        "Me",
        "Us",
        "Go",
    ]
)

#: Tells the scrubber that a capitalised phrase is a clinical term and therefore not a name.
#: The ingest passes the terminology lookup, so "Subject: Warfarin Dosing Update" or
#: "Mark Warfarin orders as high-alert" never turns a drug into a name to redact everywhere.
NotAName = Callable[[str], bool]


def _spans(pattern: re.Pattern[str], text: str, group: int = 0) -> Iterable[tuple[int, int]]:
    for match in pattern.finditer(text):
        yield match.start(group), match.end(group)


def _digits(text: str) -> int:
    return sum(ch.isdigit() for ch in text)


def _name_tokens_ok(candidate: str, not_a_name: NotAName | None = None) -> bool:
    words = candidate.split()
    if not words or any(w in _NOT_NAMES for w in words):
        return False
    return not_a_name is None or not not_a_name(candidate)


def _propagates(word: str) -> bool:
    """Whether a name word is also redacted where it appears without its context.

    Short surnames (Rao, Lee, Das, Li) count: leaving one in the text is the failure this
    module exists to prevent. Only words that are ordinary words too are held back.
    """
    return len(word) >= 2 and word not in _NOT_PROPAGATED


def _sentence_bounds(text: str, position: int) -> tuple[int, int]:
    start = max(text.rfind(".", 0, position), text.rfind("\n", 0, position)) + 1
    ends = [i for i in (text.find(". ", position), text.find("\n", position)) if i != -1]
    return start, (min(ends) + 1 if ends else len(text))


def _contextual_names(text: str, not_a_name: NotAName | None = None) -> list[tuple[int, int]]:
    """Spans of personal names recognised by their context (label, honorific, role, registry)."""
    names: list[tuple[int, int]] = []
    for pattern in (_HONORIFIC, _NAME_LABELLED, _NAME_AFTER_ROLE):
        for start, end in _spans(pattern, text, 1):
            if _name_tokens_ok(text[start:end], not_a_name):
                names.append((start, end))
    for match in _REGISTRY_NAME.finditer(text):
        if _name_tokens_ok(match.group(1), not_a_name):
            names.append((match.start(), match.end()))
    return names


def name_tokens(text: str, not_a_name: NotAName | None = None) -> set[str]:
    """The name words found in ``text``. Pass them to ``scrub_phi`` for the other parts of the
    same document, so a name introduced with a label on page 1 is also removed where it later
    appears bare."""
    return {
        word
        for start, end in _contextual_names(text, not_a_name)
        for word in text[start:end].split()
        if _propagates(word)
    }


def _is_year_run(value: str) -> bool:
    """``2024-2025-2026``: three years in a row have the shape of an Aadhaar number."""
    return all(part.isdigit() and 1900 <= int(part) <= 2099 for part in re.split(r"[ -]", value))


def find_phi(
    text: str, known_name_tokens: Iterable[str] = (), not_a_name: NotAName | None = None
) -> list[PhiFinding]:
    """All PHI spans in ``text``, without overlaps, in order."""
    raw: list[PhiFinding] = []

    def add(
        kind: PhiType, spans: Iterable[tuple[int, int]], keep: Callable[[str], bool] | None = None
    ) -> None:
        for start, end in spans:
            if start < end and (keep is None or keep(text[start:end])):
                raw.append(PhiFinding(kind, start, end))

    add(PhiType.EMAIL, _spans(_EMAIL, text))
    add(PhiType.URL, _spans(_URL, text))
    add(
        PhiType.IP,
        (
            (start, end)
            for start, end in _spans(_IP, text)
            if not _NUMBERING.search(text, max(0, start - 16), start)
        ),
    )
    add(PhiType.ABHA, _spans(_ABHA, text))
    add(PhiType.SSN, _spans(_SSN, text))
    add(PhiType.AADHAAR, _spans(_AADHAAR, text), lambda v: not _is_year_run(v))
    add(PhiType.AADHAAR, _spans(_AADHAAR_LABELLED, text, 1))
    add(PhiType.PAN, _spans(_PAN, text))
    add(PhiType.MRN, _spans(_MRN, text, 1), lambda v: any(ch.isdigit() for ch in v))
    add(PhiType.ACCOUNT, _spans(_ACCOUNT, text, 1), lambda v: _digits(v) >= 4)
    add(PhiType.PHONE, _spans(_PHONE_INTL, text), lambda v: 10 <= _digits(v) <= 15)
    add(PhiType.PHONE, _spans(_PHONE_US, text))

    def is_number(value: str) -> bool:
        # "Contact the officer on 2026-04-01": a date after the verb is not a telephone number.
        return 8 <= _digits(value) <= 15 and _ANY_DATE.fullmatch(value.strip()) is None

    add(PhiType.PHONE, _spans(_PHONE_LABELLED, text, 1), is_number)
    add(PhiType.PHONE, _spans(_PHONE_AFTER_VERB, text, 1), is_number)
    add(PhiType.PHONE, _spans(_PHONE_IN, text))
    add(PhiType.DOB, _spans(_DOB, text, 1))
    add(PhiType.DATE, _spans(_DATE_KEYED, text, 1))
    add(PhiType.AGE, _spans(_AGE, text))
    add(PhiType.ADDRESS, _spans(_ADDRESS, text))
    add(PhiType.ADDRESS, _spans(_ADDRESS_INITIALS, text))

    # --- names: context first, then every other occurrence of the same tokens ---
    names = _contextual_names(text, not_a_name)
    tokens = {word for start, end in names for word in text[start:end].split() if _propagates(word)}
    tokens.update(t for t in known_name_tokens if _propagates(t))
    for token in tokens:
        for match in re.finditer(rf"\b{re.escape(token)}\b", text):
            names.append((match.start(), match.end()))
    add(PhiType.NAME, names)

    # --- dates in a sentence that also identifies a person ----------------------
    for finding in [f for f in raw if f.type in DIRECT_IDENTIFIERS]:
        start, end = _sentence_bounds(text, finding.start)
        for match in _ANY_DATE.finditer(text, start, end):
            raw.append(PhiFinding(PhiType.DATE, match.start(), match.end()))

    # Longest span wins where findings overlap; DOB outranks a plain DATE on a tie.
    rank = {PhiType.DOB: 0, PhiType.DATE: 2}
    raw.sort(key=lambda f: (-(f.end - f.start), rank.get(f.type, 1), f.start))
    kept: list[PhiFinding] = []
    for finding in raw:
        if all(finding.end <= k.start or finding.start >= k.end for k in kept):
            kept.append(finding)
    kept.sort(key=lambda f: f.start)
    return kept


def scrub_phi(
    text: str, known_name_tokens: Iterable[str] = (), not_a_name: NotAName | None = None
) -> ScrubResult:
    """Replace every PHI span with ``[REDACTED:<TYPE>]``."""
    findings = find_phi(text, known_name_tokens, not_a_name)
    if not findings:
        return ScrubResult(text=text)
    parts: list[str] = []
    cursor = 0
    for finding in findings:
        parts.append(text[cursor : finding.start])
        parts.append(finding.placeholder)
        cursor = finding.end
    parts.append(text[cursor:])
    return ScrubResult(text="".join(parts), findings=findings)


def contains_phi(text: str) -> bool:
    return bool(find_phi(text))
