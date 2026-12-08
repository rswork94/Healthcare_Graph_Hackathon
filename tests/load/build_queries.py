"""Build ``tests/load/queries.csv``, the question pool of the k6 and JMeter load tests.

The pool is made of three parts, all derived from ``tests/eval/golden_set.yaml``:

- ``golden``: every 2-hop and 3-hop golden question, verbatim;
- ``paraphrase``: one reworded copy of each, from a template per question kind
  (these exercise the semantic answer cache);
- ``novel``: about 10% of the pool, new questions built from templates and the
  entity names (drugs, billed services, privacy topics) found in the golden set.

Each row carries the tenant of its source question; the load tools send it with
that tenant's API key (the tenant itself is never sent).

It also builds ``tests/load/queries_unique.csv``, the pool of the cache-miss
scenarios: questions about every pair and a sample of triples of the harvested
drugs. No two share an entity set, and the semantic cache is gated on the entity
set, so no question can be answered from another's cache entry, exact or
semantic; the load tools send each one once.

The script is deterministic (fixed seed, sorted inputs), reads no network and
calls no model, so the CSVs can be rebuilt and diffed at any time::

    uv run python tests/load/build_queries.py            # write the CSVs
    uv run python tests/load/build_queries.py --check    # fail if a CSV is stale
"""

from __future__ import annotations

import argparse
import csv
import io
import random
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLDEN_SET = REPO_ROOT / "tests" / "eval" / "golden_set.yaml"
OUTPUT = Path(__file__).resolve().parent / "queries.csv"
UNIQUE_OUTPUT = Path(__file__).resolve().parent / "queries_unique.csv"
#: Questions in the cache-miss pool: 30 minutes at 2 a second, more than any default run sends.
UNIQUE_COUNT = 3600
SEED = 20261205
#: Share of the final pool that is novel templated questions.
NOVEL_SHARE = 0.10
COLUMNS = ("id", "tenant", "kind", "hops", "question_type", "source_id", "query")
#: Characters that would break the JSON body JMeter builds by plain substitution.
JSON_UNSAFE = re.compile(r'["\\\x00-\x1f]')


@dataclass(frozen=True)
class Row:
    id: str
    tenant: str
    kind: str  # golden | paraphrase | novel | unique
    hops: int
    question_type: str
    source_id: str
    query: str


Slots = dict[str, str]

# --- paraphrase templates, one per multi-hop question kind -------------------------------------------

#: question kind -> (pattern that pulls the slots out of the golden question, paraphrase builder)
PARAPHRASES: dict[str, tuple[re.Pattern[str], Callable[[Slots], str]]] = {
    "enzyme_mechanism": (
        re.compile(r"does (?P<a>.+?) change (?P<b>.+?) exposure"),
        lambda s: (
            f"How does {s['a']} alter {s['b']} exposure: which enzyme or transporter is responsible, "
            "and what happens clinically?"
        ),
    ),
    "prior_auth_criteria": (
        re.compile(r"Does (?P<a>.+?) need prior authorization"),
        lambda s: (
            f"Is prior authorization required for {s['a']} on our formulary, "
            "and which criteria have to be met?"
        ),
    ),
    "step_therapy_tier": (
        re.compile(r"tried before (?P<a>.+?) on our formulary"),
        lambda s: (
            f"Before a patient can get {s['a']} on our formulary, which drug do they have to try first, "
            "and what tier is that drug on?"
        ),
    ),
    "dose_rule_condition": (
        re.compile(r"applies to (?P<a>.+?) in chronic kidney disease stage (?P<n>\d)"),
        lambda s: (
            f"For a patient with chronic kidney disease stage {s['n']} taking {s['a']}, "
            "which renal dose rule applies and what dose does it set?"
        ),
    ),
    "privacy_sop_regulation": (
        re.compile(r"requirement for (?P<a>.+?), and"),
        lambda s: (
            f"Which regulation section governs our internal {s['a']} requirement, and what does our "
            "requirement say?"
        ),
    ),
    "code_reimbursement": (
        re.compile(r"used to bill (?P<a>.+?), and"),
        lambda s: (
            f"How often does our billing policy reimburse {s['a']}, and which CPT code is it billed under?"
        ),
    ),
    "interaction_enzyme_monitoring": (
        re.compile(r"When (?P<a>.+?) is added to (?P<b>.+?), "),
        lambda s: (
            f"If a patient on {s['b']} starts {s['a']}, which enzyme or transporter is involved, how should "
            f"the interaction be managed, and which test monitors {s['b']}?"
        ),
    ),
    "step_therapy_renal_dose": (
        re.compile(r"tried before (?P<a>.+?), what"),
        lambda s: (
            f"Which drug has to be tried before {s['a']} on our formulary, what renal dose adjustment does "
            "that drug need, and which lab value drives the adjustment?"
        ),
    ),
    "prior_auth_step_interaction": (
        re.compile(r"covers (?P<a>.+?) on our formulary.*interaction with (?P<b>.+?) be managed"),
        lambda s: (
            f"For {s['a']} on our formulary, what prior authorization rule applies, which drug must be tried "
            f"first, and how is that drug's interaction with {s['b']} managed?"
        ),
    ),
    "prior_auth_regulation": (
        re.compile(r"covers (?P<a>.+?) on our formulary"),
        lambda s: (
            f"Which regulation section governs the prior authorization rule for {s['a']} on our formulary, "
            "and what does that section require?"
        ),
    ),
    "class_contraindication_dose": (
        re.compile(r"does (?P<a>.+?) belong to"),
        lambda s: (
            f"What drug class is {s['a']} in, which condition contraindicates that class, and how is the "
            f"dose of {s['a']} adjusted for kidney function?"
        ),
    ),
    "code_edit_reimbursement": (
        re.compile(r"bills (?P<a>.+?), what coding edit applies when it is billed with CPT (?P<c>\S+?),"),
        lambda s: (
            f"When {s['a']} is billed together with CPT {s['c']}, which coding edit applies, which CPT code "
            f"bills {s['a']}, and how often does our billing policy reimburse it?"
        ),
    ),
}

# --- entity harvesting for the novel questions ---------------------------------------------------------

#: Patterns over every golden question (any hop count) that name a drug.
DRUG_PATTERNS = (
    re.compile(r"does (?P<x>.+?) change (?P<y>.+?) exposure"),
    re.compile(r"Does (?P<x>.+?) need prior authorization"),
    re.compile(r"tried before (?P<x>.+?)(?: on our formulary|, what)"),
    re.compile(r"applies to (?P<x>.+?) in chronic kidney disease"),
    re.compile(r"When (?P<x>.+?) is added to (?P<y>.+?), "),
    re.compile(r"does (?P<x>.+?) belong to"),
    re.compile(r"covers (?P<x>.+?) on our formulary"),
    re.compile(r"interaction with (?P<x>.+?) be managed"),
    re.compile(r"reference give for (?P<x>.+?)\?"),
)
SERVICE_PATTERN = re.compile(r"(?:used to bill|CPT code bills) (?P<x>.+?), ")
TOPIC_PATTERN = re.compile(r"requirement for (?P<x>.+?), and")


def harvest(questions: list[dict[str, Any]]) -> tuple[list[str], list[str], list[str]]:
    drugs: set[str] = set()
    services: set[str] = set()
    topics: set[str] = set()
    for q in questions:
        text = str(q["question"])
        for pattern in DRUG_PATTERNS:
            match = pattern.search(text)
            if match:
                drugs.update(v for v in match.groupdict().values() if v)
        if match := SERVICE_PATTERN.search(text):
            services.add(match["x"])
        if match := TOPIC_PATTERN.search(text):
            topics.add(match["x"])
    return sorted(drugs), sorted(services), sorted(topics)


NOVEL_TEMPLATES: tuple[tuple[str, int, str], ...] = (
    # (question type, hops, template); {a} and {b} are drugs, {svc} a billed service, {topic} a privacy topic
    (
        "novel_renal_formulary",
        3,
        "Does {a} need a renal dose adjustment in chronic kidney disease stage {n}, "
        "which lab value decides it, and does our formulary require prior authorization for {a}?",
    ),
    (
        "novel_interaction_monitoring",
        2,
        "Which enzyme or transporter is involved when {a} is given together with {b}, and how should the "
        "combination be monitored?",
    ),
    (
        "novel_step_renal",
        2,
        "Is {a} subject to step therapy on our formulary, and what renal dose adjustment applies to it?",
    ),
    (
        "novel_code_edit",
        2,
        "Which CPT code bills {svc}, and which coding edit applies when it is billed on the same day as an "
        "office visit?",
    ),
    (
        "novel_privacy",
        2,
        "What does our internal SOP require for {topic}, and which regulation section is it based on?",
    ),
)

TENANTS = ("hosp_alpha", "hosp_beta")

#: Cache-miss pool templates by number of drugs. Every question names a different set of drugs.
UNIQUE_TEMPLATES: dict[int, tuple[tuple[str, int, str], ...]] = {
    2: (
        (
            "unique_pair_interaction",
            2,
            "What happens when {a} and {b} are prescribed together: which enzyme or transporter links them, "
            "and what monitoring does the combination need?",
        ),
    ),
    3: (
        (
            "unique_triple_formulary",
            2,
            "On our formulary, which of {a}, {b} and {c} need prior authorization, and does any pair of them "
            "interact?",
        ),
        (
            "unique_triple_renal",
            2,
            "For a patient taking {a}, {b} and {c}, which of them need a renal dose adjustment and which "
            "enzyme links any two of them?",
        ),
    ),
}


def novel_questions(
    count: int, drugs: list[str], services: list[str], topics: list[str], taken: set[str]
) -> list[Row]:
    rng = random.Random(SEED)
    rows: list[Row] = []
    attempts = 0
    while len(rows) < count:
        attempts += 1
        if attempts > count * 200:
            raise RuntimeError("could not build enough distinct novel questions; widen the templates")
        qtype, hops, template = NOVEL_TEMPLATES[len(rows) % len(NOVEL_TEMPLATES)]
        a, b = rng.sample(drugs, 2)
        text = template.format(
            a=a, b=b, n=rng.choice((3, 4)), svc=rng.choice(services), topic=rng.choice(topics)
        )
        if text in taken:
            continue
        taken.add(text)
        index = len(rows) + 1
        rows.append(
            Row(
                id=f"N-{index:03d}",
                tenant=TENANTS[index % 2],
                kind="novel",
                hops=hops,
                question_type=qtype,
                source_id="",
                query=text,
            )
        )
    return rows


def drugs_named(text: str, drugs: list[str]) -> frozenset[str]:
    folded = text.casefold()
    return frozenset(d for d in drugs if re.search(rf"(?<![\w/]){re.escape(d.casefold())}(?![\w/])", folded))


def unique_questions(count: int, drugs: list[str], taken: set[str]) -> list[Row]:
    """``count`` questions, each about a set of drugs no other question names: pairs, then triples.

    A set that a question of the main pool names (``taken``) is left out, so the main pool's
    cached answers cannot serve a question of this one either.
    """
    rng = random.Random(SEED + 1)
    used = {drugs_named(text, drugs) for text in taken}
    sets: list[tuple[str, ...]] = [tuple(p) for p in combinations(drugs, 2) if frozenset(p) not in used]
    triples = [tuple(t) for t in combinations(drugs, 3) if frozenset(t) not in used]
    rng.shuffle(triples)
    sets += triples[: max(0, count - len(sets))]
    if len(sets) < count:
        raise RuntimeError(f"only {len(sets)} distinct drug sets for {count} unique questions")
    rng.shuffle(sets)
    rows: list[Row] = []
    for index, names in enumerate(sets[:count], start=1):
        qtype, hops, template = rng.choice(UNIQUE_TEMPLATES[len(names)])
        order = list(names)
        rng.shuffle(order)
        text = template.format(**dict(zip("abc", order, strict=False)))
        if text in taken:
            raise RuntimeError(f"unique question {index} repeats a question of the main pool")
        rows.append(
            Row(
                id=f"U-{index:04d}",
                tenant=TENANTS[index % 2],
                kind="unique",
                hops=hops,
                question_type=qtype,
                source_id="",
                query=text,
            )
        )
    return rows


def build_unique_rows(golden_path: Path = GOLDEN_SET, main_pool: list[Row] | None = None) -> list[Row]:
    data = yaml.safe_load(golden_path.read_text(encoding="utf-8"))
    drugs, _, _ = harvest(list(data["questions"]))
    taken = {r.query for r in (main_pool if main_pool is not None else build_rows(golden_path))}
    rows = unique_questions(UNIQUE_COUNT, drugs, taken)
    unsafe = [r.id for r in rows if JSON_UNSAFE.search(r.query)]
    if unsafe:
        raise RuntimeError(f"questions with a quote, backslash or control character: {', '.join(unsafe)}")
    return rows


def paraphrase(question: dict[str, Any]) -> str:
    text = str(question["question"])
    entry = PARAPHRASES.get(str(question["kind"]))
    if entry is not None:
        pattern, build = entry
        match = pattern.search(text)
        if match:
            return build({k: v for k, v in match.groupdict().items() if v is not None})
    # Fallback for a question kind without a template: a neutral rewording.
    return "Using our hospital's references, " + text[0].lower() + text[1:]


def build_rows(golden_path: Path = GOLDEN_SET) -> list[Row]:
    data = yaml.safe_load(golden_path.read_text(encoding="utf-8"))
    questions: list[dict[str, Any]] = list(data["questions"])
    multi = sorted((q for q in questions if int(q["hops"]) >= 2), key=lambda q: str(q["id"]))
    rows: list[Row] = []
    for q in multi:
        rows.append(
            Row(
                id=str(q["id"]),
                tenant=str(q["tenant"]),
                kind="golden",
                hops=int(q["hops"]),
                question_type=str(q["kind"]),
                source_id=str(q["id"]),
                query=str(q["question"]),
            )
        )
    for q in multi:
        rows.append(
            Row(
                id=f"{q['id']}-P",
                tenant=str(q["tenant"]),
                kind="paraphrase",
                hops=int(q["hops"]),
                question_type=str(q["kind"]),
                source_id=str(q["id"]),
                query=paraphrase(q),
            )
        )
    # novel / (base + novel) == NOVEL_SHARE
    count = round(NOVEL_SHARE * len(rows) / (1 - NOVEL_SHARE))
    drugs, services, topics = harvest(questions)
    rows += novel_questions(count, drugs, services, topics, {r.query for r in rows})
    duplicates = len(rows) - len({(r.tenant, r.query) for r in rows})
    if duplicates:
        raise RuntimeError(f"{duplicates} duplicate questions in the pool")
    # The JMeter plan pastes the question into a JSON body as is ({"query": "${query}"}).
    unsafe = [r.id for r in rows if JSON_UNSAFE.search(r.query)]
    if unsafe:
        raise RuntimeError(f"questions with a quote, backslash or control character: {', '.join(unsafe)}")
    return rows


def render(rows: list[Row]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(COLUMNS)
    for r in rows:
        writer.writerow((r.id, r.tenant, r.kind, r.hops, r.question_type, r.source_id, r.query))
    return buffer.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--out", type=Path, default=OUTPUT, help="where to write the main pool")
    parser.add_argument("--unique-out", type=Path, default=UNIQUE_OUTPUT, help="where to write the miss pool")
    parser.add_argument("--check", action="store_true", help="fail if a CSV differs from a fresh build")
    args = parser.parse_args(argv)
    rows = build_rows()
    pools = ((args.out, rows), (args.unique_out, build_unique_rows(main_pool=rows)))
    stale = False
    for path, pool in pools:
        text = render(pool)
        if args.check:
            current = path.read_text(encoding="utf-8") if path.exists() else ""
            if current != text:
                print(f"{path} is stale: run uv run python tests/load/build_queries.py", file=sys.stderr)
                stale = True
            else:
                print(f"{path} is up to date ({len(pool)} questions)")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        kinds: dict[str, int] = {}
        for r in pool:
            kinds[r.kind] = kinds.get(r.kind, 0) + 1
        summary = ", ".join(f"{k} {v}" for k, v in kinds.items())
        print(f"wrote {path} ({len(pool)} questions: {summary})")
    return 1 if stale else 0


if __name__ == "__main__":
    raise SystemExit(main())
