"""Clinical terminology: surface forms -> canonical node IDs (Step 3 of the pipeline).

Brand names, generic names, abbreviations and codes all resolve to one node ID:

    "Coumadin", "warfarin", "RxNorm 11289"        -> drug:rxnorm:11289
    "CKD stage 4", "severe renal impairment", "N18.4" -> cond:icd10:N18.4
    "PA-A-101"                                     -> pa:PA-A-101   (pattern, not in the file)

Resolution order: ID patterns, exact match on a normalized surface form, a
concept contained in a longer phrase, then a fuzzy match. Anything else is
reported as unresolved and ends up in the gap report rather than as a guess.
The same object serves ingest (canonicalization), the chunker (never cut inside
an entity mention) and the terminology MCP server.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml

from hcgraph.config import get_settings
from hcgraph.schemas.kg import NodeType
from hcgraph.schemas.ontology import node_type_of

ResolutionMethod = Literal["pattern", "exact", "contained", "fuzzy", "unresolved"]

#: Minimum similarity for a fuzzy match. Tuned so "atorvastatine" resolves and
#: "rosuvastatin" never resolves to "pravastatin" (0.87).
FUZZY_CUTOFF = 0.9
#: Words whose fuzzy suggestions are kept in memory (emptied when full).
SUGGESTIONS_KEPT = 16_384


@dataclass(frozen=True)
class Concept:
    entity_id: str
    type: NodeType
    key: str
    name: str
    aliases: tuple[str, ...] = ()
    codes: Mapping[str, str] = field(default_factory=dict)
    class_key: str | None = None
    #: Free text that describes the concept but is not a name for it (a code's descriptor).
    description: str = ""

    @property
    def surface_forms(self) -> tuple[str, ...]:
        return (self.name, *self.aliases)


@dataclass(frozen=True)
class Mention:
    start: int
    end: int
    surface: str
    entity_id: str
    type: NodeType
    #: False for a pattern hit whose code is not in the gazetteer (e.g. an unlisted ICD-10 code).
    known: bool = True


@dataclass(frozen=True)
class Resolution:
    entity_id: str | None
    type: NodeType | None
    name: str
    method: ResolutionMethod
    score: float = 1.0
    candidates: tuple[str, ...] = ()

    @property
    def resolved(self) -> bool:
        return self.entity_id is not None


def normalize_surface(text: str) -> str:
    """Case, hyphen and spacing differences do not make a different term."""
    lowered = text.casefold().replace("\u2011", "-").replace("\u2013", "-")
    lowered = re.sub(r"[-\s]+", " ", lowered)
    return lowered.strip(" .,;:()[]\"'")


def _is_case_sensitive(form: str) -> bool:
    """Short abbreviations (AF, PE, INR, CK) must match as written, or they hit ordinary words."""
    return len(form) <= 4 or form.upper() == form


def _form_regex(form: str) -> str:
    tokens = [re.escape(t) for t in re.split(r"[-\s]+", form) if t]
    return r"[\s\-]+".join(tokens)


# --- ID patterns: entities that documents define themselves, plus codes ----------

_PA_RULE = re.compile(r"(?<![A-Za-z0-9-])PA-[A-Z]-\d{3}(?![A-Za-z0-9])")
_DOSE_RULE = re.compile(r"(?<![A-Za-z0-9-])RD-\d{2}(?![A-Za-z0-9])")
_TIER = re.compile(r"(?<![A-Za-z0-9])Tier\s+([1-4])(?![A-Za-z0-9])", re.IGNORECASE)
_HIPAA = re.compile(r"(?:45\s*C\.?F\.?R\.?\s*(?:§\s*)?|§\s*)(16[04]\.\d{3}(?:\([a-z0-9]{1,3}\))*)")
_DISHA = re.compile(r"DISHA\s+(?:Section|Sec\.?|s\.)\s*(\d{1,3})(?![A-Za-z0-9])", re.IGNORECASE)
_RXNORM = re.compile(r"RxNorm\s*(?:code|CUI|RxCUI)?\s*[:#]?\s*(\d{2,8})(?!\d)", re.IGNORECASE)
_ICD10 = re.compile(r"(?<![A-Za-z0-9.])([A-TV-Z]\d{2}\.[0-9A-Z]{1,4})(?![A-Za-z0-9])")


class Gazetteer:
    def __init__(self, version: str, concepts: Iterable[Concept]) -> None:
        self.version = version
        self.concepts: dict[str, Concept] = {}
        self._by_key: dict[str, Concept] = {}
        self._by_form: dict[str, Concept] = {}
        self._by_rxcui: dict[str, Concept] = {}
        self._members: dict[str, list[Concept]] = {}
        for concept in concepts:
            if concept.entity_id in self.concepts:
                raise ValueError(f"duplicate entity id in gazetteer: {concept.entity_id}")
            if concept.key in self._by_key:
                raise ValueError(f"duplicate key in gazetteer: {concept.key}")
            self.concepts[concept.entity_id] = concept
            self._by_key[concept.key] = concept
            if "rxnorm" in concept.codes:
                self._by_rxcui[concept.codes["rxnorm"]] = concept
            if concept.class_key:
                self._members.setdefault(concept.class_key, []).append(concept)
            for form in concept.surface_forms:
                norm = normalize_surface(form)
                other = self._by_form.get(norm)
                if other is not None and other.entity_id != concept.entity_id:
                    raise ValueError(
                        f"surface form {form!r} is claimed by {other.entity_id} and {concept.entity_id}"
                    )
                self._by_form[norm] = concept
        self._sensitive, self._insensitive = self._compile()
        self._fuzzy_forms = [f for f in self._by_form if len(f) >= 6]
        #: ``suggest`` answers by (normalized word, n, cutoff). The gazetteer does not change
        #: after loading, and a fuzzy scan of every surface form costs milliseconds per word.
        self._suggestions: dict[tuple[str, int, float], list[tuple[str, float]]] = {}

    # ------------------------------------------------------------------ build
    def _compile(self) -> tuple[re.Pattern[str], re.Pattern[str]]:
        sensitive: list[str] = []
        insensitive: list[str] = []
        for concept in self.concepts.values():
            for form in concept.surface_forms:
                pattern = _form_regex(form)
                if _is_case_sensitive(form):
                    sensitive.append(pattern)
                else:
                    # tolerate a plural "s" on ordinary words ("macrolides", "seizures")
                    insensitive.append(pattern + ("s?" if form[-1].isalpha() and form[-1] != "s" else ""))
        # Longest alternative first, so "creatinine clearance" wins over "creatinine".
        sensitive.sort(key=len, reverse=True)
        insensitive.sort(key=len, reverse=True)
        left, right = r"(?<![A-Za-z0-9])", r"(?![A-Za-z0-9]|\.\d)"
        return (
            re.compile(left + "(" + "|".join(sensitive) + ")" + right),
            re.compile(left + "(" + "|".join(insensitive) + ")" + right, re.IGNORECASE),
        )

    # ---------------------------------------------------------------- lookups
    def by_key(self, key: str) -> Concept:
        try:
            return self._by_key[key]
        except KeyError:
            raise KeyError(f"unknown gazetteer key: {key}") from None

    def id_for(self, key: str) -> str:
        return self.by_key(key).entity_id

    def get(self, entity_id: str) -> Concept | None:
        return self.concepts.get(entity_id)

    def class_members(self, class_key: str) -> list[Concept]:
        return list(self._members.get(class_key, []))

    def lookup(self, surface: str) -> Concept | None:
        """Exact match on a normalized surface form, with a plural fallback."""
        norm = normalize_surface(surface)
        hit = self._by_form.get(norm)
        if hit is None and norm.endswith("s"):
            hit = self._by_form.get(norm[:-1])
        return hit

    def name_of(self, entity_id: str) -> str:
        concept = self.concepts.get(entity_id)
        if concept is not None:
            return concept.name
        if entity_id.startswith("tier:"):
            return f"Formulary Tier {entity_id.split(':', 1)[1]}"
        return entity_id.split(":", 1)[1] if ":" in entity_id else entity_id

    def describe(self, entity_id: str) -> str:
        """One sentence used as the base of an entity's embedding text."""
        concept = self.concepts.get(entity_id)
        if concept is None:
            node_type = node_type_of(entity_id)
            return f"{self.name_of(entity_id)} ({node_type.value if node_type else 'entity'})"
        parts = [f"{concept.name} ({concept.type.value})"]
        if concept.description:
            parts.append(concept.description)
        if concept.aliases:
            parts.append("also called " + ", ".join(concept.aliases[:6]))
        if concept.class_key:
            parts.append("class: " + self.by_key(concept.class_key).name)
        for system, code in concept.codes.items():
            parts.append(f"{system} {code}")
        return "; ".join(parts)

    # ---------------------------------------------------------------- mentions
    def _pattern_mentions(self, text: str) -> list[Mention]:
        found: list[Mention] = []

        def add(match: re.Match[str], entity_id: str, node_type: NodeType, known: bool = True) -> None:
            found.append(Mention(match.start(), match.end(), match.group(0), entity_id, node_type, known))

        for m in _PA_RULE.finditer(text):
            add(m, f"pa:{m.group(0)}", NodeType.PRIOR_AUTH_RULE)
        for m in _DOSE_RULE.finditer(text):
            add(m, f"doserule:{m.group(0)}", NodeType.DOSE_RULE)
        for m in _TIER.finditer(text):
            add(m, f"tier:{m.group(1)}", NodeType.FORMULARY_TIER)
        for m in _HIPAA.finditer(text):
            entity_id = f"reg:hipaa:{m.group(1)}"
            add(m, entity_id, NodeType.REGULATION, entity_id in self.concepts)
        for m in _DISHA.finditer(text):
            entity_id = f"reg:disha:{m.group(1)}"
            add(m, entity_id, NodeType.REGULATION, entity_id in self.concepts)
        for m in _RXNORM.finditer(text):
            concept = self._by_rxcui.get(m.group(1))
            if concept is not None:
                add(m, concept.entity_id, NodeType.DRUG)
        for m in _ICD10.finditer(text):
            entity_id = f"cond:icd10:{m.group(1)}"
            add(m, entity_id, NodeType.CONDITION, entity_id in self.concepts)
        return found

    def find_mentions(self, text: str) -> list[Mention]:
        """Every entity mention in ``text``, longest match first, without overlaps."""
        candidates = self._pattern_mentions(text)
        for regex in (self._sensitive, self._insensitive):
            for m in regex.finditer(text):
                concept = self.lookup(m.group(1))
                if concept is not None:
                    candidates.append(
                        Mention(m.start(), m.end(), m.group(1), concept.entity_id, concept.type)
                    )
        candidates.sort(key=lambda mention: (-(mention.end - mention.start), mention.start))
        taken: list[Mention] = []
        for mention in candidates:
            if all(mention.end <= t.start or mention.start >= t.end for t in taken):
                taken.append(mention)
        taken.sort(key=lambda mention: mention.start)
        return taken

    def suggest(self, word: str, n: int = 3, cutoff: float = 0.8) -> list[tuple[str, float]]:
        """Concepts named like ``word``: ``(entity ID, similarity)``, best first, one per concept."""
        norm = normalize_surface(word)
        if len(norm) < 4:
            return []
        key = (norm, n, cutoff)
        if (known := self._suggestions.get(key)) is not None:
            return list(known)
        found: dict[str, float] = {}
        for form in difflib.get_close_matches(norm, self._fuzzy_forms, n=n * 4, cutoff=cutoff):
            entity_id = self._by_form[form].entity_id
            score = round(difflib.SequenceMatcher(None, norm, form).ratio(), 3)
            found[entity_id] = max(score, found.get(entity_id, 0.0))
        result = sorted(found.items(), key=lambda item: -item[1])[:n]
        if len(self._suggestions) >= SUGGESTIONS_KEPT:
            self._suggestions.clear()
        self._suggestions[key] = result
        return list(result)

    # --------------------------------------------------------------- resolve
    def resolve(self, mention: str, type_hint: NodeType | None = None) -> Resolution:
        """Map one mention (as an extractor or a user wrote it) to a canonical ID."""
        text = mention.strip()
        if not text:
            return Resolution(None, None, mention, "unresolved", 0.0)

        exact = self.lookup(text)
        if exact is not None and (type_hint is None or exact.type is type_hint):
            return Resolution(exact.entity_id, exact.type, exact.name, "exact")

        inside = self.find_mentions(text)
        patterns = [m for m in inside if m.entity_id not in self.concepts or not m.known]
        whole = [m for m in inside if m.end - m.start >= len(text) - 2]
        if whole:
            hit = whole[0]
            method: ResolutionMethod = "pattern" if hit in patterns else "exact"
            return Resolution(hit.entity_id, hit.type, self.name_of(hit.entity_id), method)
        if exact is not None:
            return Resolution(exact.entity_id, exact.type, exact.name, "exact")

        if inside:
            typed = [m for m in inside if type_hint is None or m.type is type_hint] or inside
            ids = list(dict.fromkeys(m.entity_id for m in typed))
            if len(ids) == 1:
                hit = typed[0]
                return Resolution(hit.entity_id, hit.type, self.name_of(hit.entity_id), "contained", 0.95)
            # Several concepts in one mention: take the one covering most of it, report the rest.
            best = max(typed, key=lambda m: m.end - m.start)
            return Resolution(
                best.entity_id, best.type, self.name_of(best.entity_id), "contained", 0.8, tuple(ids)
            )

        norm = normalize_surface(text)
        close = difflib.get_close_matches(norm, self._fuzzy_forms, n=3, cutoff=FUZZY_CUTOFF)
        for form in close:
            concept = self._by_form[form]
            if type_hint is None or concept.type is type_hint:
                score = difflib.SequenceMatcher(None, norm, form).ratio()
                return Resolution(concept.entity_id, concept.type, concept.name, "fuzzy", round(score, 3))
        return Resolution(None, type_hint, mention, "unresolved", 0.0)


# ------------------------------------------------------------------- loading

_Builder = Callable[[dict[str, Any]], Concept]


def _display(key: str, entry: dict[str, Any]) -> str:
    return str(entry.get("name") or key.replace("_", " "))


def _aliases(entry: dict[str, Any], *extra: str) -> tuple[str, ...]:
    values = [*entry.get("brands", []), *entry.get("synonyms", []), *entry.get("citations", []), *extra]
    return tuple(dict.fromkeys(str(v) for v in values if v))


def _simple(prefix: str, node_type: NodeType) -> _Builder:
    def build(entry: dict[str, Any]) -> Concept:
        key = str(entry["key"])
        return Concept(f"{prefix}:{key}", node_type, key, _display(key, entry), _aliases(entry))

    return build


def _drug(entry: dict[str, Any]) -> Concept:
    key = str(entry["key"])
    rxcui = str(entry["rxcui"])
    return Concept(
        f"drug:rxnorm:{rxcui}",
        NodeType.DRUG,
        key,
        _display(key, entry),
        _aliases(entry),
        {"rxnorm": rxcui},
        entry.get("class"),
    )


def _condition(entry: dict[str, Any]) -> Concept:
    key, code = str(entry["key"]), str(entry["icd10"])
    return Concept(
        f"cond:icd10:{code}",
        NodeType.CONDITION,
        key,
        _display(key, entry),
        _aliases(entry, code),
        {"icd10": code},
    )


def _billing(entry: dict[str, Any]) -> Concept:
    code, system = str(entry["code"]), str(entry["system"])
    label = "CPT" if system == "cpt" else "HCPCS"
    return Concept(
        f"{system}:{code}",
        NodeType.BILLING_CODE,
        code,
        f"{label} {code}",
        (code,),
        {system: code},
        description=str(entry["descriptor"]),
    )


def _regulation(entry: dict[str, Any]) -> Concept:
    key = str(entry["key"])
    return Concept(f"reg:{key}", NodeType.REGULATION, key, str(entry["name"]), _aliases(entry))


_SECTIONS: dict[str, _Builder] = {
    "drug_classes": _simple("class", NodeType.DRUG_CLASS),
    "drugs": _drug,
    "conditions": _condition,
    "adverse_events": _simple("ae", NodeType.ADVERSE_EVENT),
    "enzymes": _simple("enzyme", NodeType.ENZYME),
    "lab_tests": _simple("lab", NodeType.LAB_TEST),
    "procedures": _simple("proc", NodeType.PROCEDURE),
    "billing_codes": _billing,
    "regulations": _regulation,
}


def parse_gazetteer(data: Mapping[str, Any]) -> Gazetteer:
    concepts: list[Concept] = []
    for section, build in _SECTIONS.items():
        concepts.extend(build(entry) for entry in data.get(section, []))
    return Gazetteer(str(data.get("version", "gaz-0")), concepts)


@lru_cache(maxsize=4)
def _load(path: str) -> Gazetteer:
    return parse_gazetteer(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def load_gazetteer(path: Path | None = None) -> Gazetteer:
    """The process-wide gazetteer (parsed once per file)."""
    return _load(str(path or get_settings().gazetteer_file))
