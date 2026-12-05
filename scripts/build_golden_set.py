"""Generate the golden question set from data/seed/ground_truth.yaml.

    uv run python scripts/build_golden_set.py          # write tests/eval/golden_set.yaml
    uv run python scripts/build_golden_set.py --check  # fail if the committed set is stale

Every question is built from the fact file, so its answer is known:

- ``support``: the gold triples (canonical IDs) the answer rests on. Recall@K is the
  share of them whose edge is in the final context.
- ``key_facts``: what a correct answer must state. Each key fact is a list of
  acceptable spellings; matching normalizes case, dashes and number ranges.
- ``docs``: the documents (visible to the asking tenant) that state the support.
  A correct answer cites at least one of them.
- ``hops``: the length of the longest chain of edges the question needs.

The split is frozen: within each hop count the IDs are ranked by a hash and cut 30% train,
20% dev and 50% test. Tuning uses train and dev; the KPI report uses test.
The generator is deterministic and never reads the corpus or the graph.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zlib
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from corpus_gen.builders import REPO_ROOT, Seed

GOLDEN = REPO_ROOT / "tests" / "eval" / "golden_set.yaml"
GOLD_TRIPLES = REPO_ROOT / "tests" / "eval" / "gold" / "gold_triples.json"
#: golden-2: a hospital's own protocol overrides the shared interaction guidance (LOCAL_MANAGEMENT).
VERSION = "golden-2"
HOSPITAL = {"hosp_alpha": "Alpha General Hospital", "hosp_beta": "Beta Medical Centre"}
#: Interaction management a hospital's own protocol sets instead of the shared guidance; the
#: correct answer for that hospital is its own rule. Mirrors the protocol text written by
#: ``corpus_gen.builders`` ("At this hospital the combination is limited to 48 hours").
LOCAL_MANAGEMENT: dict[tuple[str, frozenset[str]], str] = {
    ("hosp_beta", frozenset({"vancomycin", "pip_tazo"})): "limit the combination to 48 hours",
}


def management(ix: dict[str, Any], tenant: str) -> str:
    return LOCAL_MANAGEMENT.get((tenant, frozenset({ix["a"], ix["b"]})), ix["management"])


_NUM = r"\d+(?:[.,]\d+)?"
_UNIT = (
    r"(?:\s*%|\s*(?:mg/dL|mg/kg|mg\*h/L|mg|mcg/mL|mcg|g|mL/min(?:/1\.73 m2)?|mEq/L|ng/mL|ms|"
    r"calendar days|business days|working days|days?|weeks?|hours?|months?|years?|"
    r"tablets|capsules|syringes|pens|hours per year))"
)
_MEASURE = re.compile(rf"{_NUM}%?(?:\s*(?:to|-)\s*{_NUM})?{_UNIT}")


def measures(text: str, limit: int = 2) -> list[list[str]]:
    """Number-plus-unit phrases from a fact, as key facts (first ``limit``)."""
    found: list[list[str]] = []
    for match in _MEASURE.finditer(text):
        phrase = match.group(0).strip()
        if [phrase] not in found:
            found.append([phrase])
        if len(found) == limit:
            break
    return found


def h(key: str) -> int:
    return zlib.crc32(key.encode())


def choose(items: list[Any], n: int, salt: str) -> list[Any]:
    """A deterministic sample that keeps the fact file's order."""
    ranked = sorted(range(len(items)), key=lambda i: h(f"{salt}:{i}"))[:n]
    return [items[i] for i in sorted(ranked)]


class Builder:
    def __init__(self) -> None:
        self.s = Seed()
        self.gt = self.s.gt
        gold = json.loads(GOLD_TRIPLES.read_text(encoding="utf-8"))
        self.doc_tenant: dict[str, str] = {}
        self.stated_in: dict[tuple[str, str, str], list[str]] = {}
        for doc_id, doc in gold["documents"].items():
            if doc["status"] != "effective":
                continue
            self.doc_tenant[doc_id] = doc["hospital_tenant_id"]
            for head, relation, tail in doc["triples"]:
                self.stated_in.setdefault((head, relation, tail), []).append(doc_id)
        self.items: list[dict[str, Any]] = []

    # --- naming -------------------------------------------------------------------
    def eid(self, key: str) -> str:
        return self.s.eid(key)

    def name(self, key: str) -> str:
        return self.s.n(key)

    def names(self, key: str) -> list[str]:
        concept = self.s.c(key)
        return [concept.name, *concept.aliases]

    def triple(self, head: str, relation: str, tail: str) -> list[str]:
        if relation == "INTERACTS_WITH" and tail < head:
            head, tail = tail, head
        return [head, relation, tail]

    # --- items --------------------------------------------------------------------
    def add(
        self,
        kind: str,
        hops: int,
        tenant: str,
        question: str,
        key_facts: list[list[str]],
        support: Iterable[list[str]],
    ) -> None:
        support = [list(t) for t in support]
        docs: list[str] = []
        for head, relation, tail in support:
            stated = self.stated_in.get((head, relation, tail))
            if not stated:
                raise SystemExit(f"{kind}: no effective document states {head} {relation} {tail}")
            docs += [d for d in stated if self.doc_tenant[d] in {"shared", tenant} and d not in docs]
        if not docs:
            raise SystemExit(f"{kind}: no document visible to {tenant} for {question!r}")
        if not key_facts:
            raise SystemExit(f"{kind}: no key facts for {question!r}")
        self.items.append(
            {
                "kind": kind,
                "hops": hops,
                "tenant": tenant,
                "question": question,
                "key_facts": key_facts,
                "support": support,
                "docs": sorted(docs),
            }
        )

    # --- one hop ------------------------------------------------------------------
    def renal_dose(self, n: int) -> None:
        for rule in choose(self.gt["dose_rules"], n, "renal"):
            self.add(
                "renal_dose",
                1,
                "hosp_alpha" if h(rule["id"]) % 2 else "hosp_beta",
                "What renal dose adjustment does the renal dosing reference give for "
                f"{self.name(rule['drug'])}?",
                measures(rule["dose"]),
                [[self.eid(rule["drug"]), "REQUIRES_DOSE_ADJUSTMENT", f"doserule:{rule['id']}"]],
            )

    def interaction(self, n: int) -> None:
        usable = [ix for ix in self.gt["interactions"] if measures(ix["management"])]
        for ix in choose(usable, n, "interaction"):
            tenant = "hosp_alpha" if h(ix["a"] + ix["b"]) % 2 else "hosp_beta"
            self.add(
                "interaction_management",
                1,
                tenant,
                f"How should the interaction between {self.name(ix['a'])} and {self.name(ix['b'])} "
                "be managed?",
                measures(management(ix, tenant)),
                [self.triple(self.eid(ix["a"]), "INTERACTS_WITH", self.eid(ix["b"]))],
            )

    def monitoring(self, n: int) -> None:
        rows = [
            item
            for topic in self.gt["monitoring"].values()
            for item in topic
            if measures(item["schedule"]) and not self.s.c(item["head"]).entity_id.startswith("cond:")
        ]
        for item in choose(rows, n, "monitoring"):
            self.add(
                "monitoring_schedule",
                1,
                "hosp_alpha" if h(item["head"] + item["test"]) % 2 else "hosp_beta",
                f"What monitoring schedule does the guideline give for {self.name(item['test'])} "
                f"with {self.name(item['head'])}?",
                measures(item["schedule"]),
                [[self.eid(item["head"]), "MONITORED_BY", self.eid(item["test"])]],
            )

    def tier(self, per_tenant: int) -> None:
        for tenant in HOSPITAL:
            drugs = self.gt["policies"][tenant]["formulary"]["drugs"]
            for drug in choose(sorted(drugs), per_tenant, f"tier:{tenant}"):
                tier = drugs[drug][0]
                self.add(
                    "formulary_tier",
                    1,
                    tenant,
                    f"Which formulary tier is {self.name(drug)} on in our formulary?",
                    [[f"tier {tier}"]],
                    [[self.eid(drug), "COVERED_UNDER", f"tier:{tier}"]],
                )

    def regulation(self) -> None:
        wanted = [
            ("hipaa", "patient-access-request", "hipaa:164.524"),
            ("hipaa", "amendment-request", "hipaa:164.526"),
            ("hipaa", "accounting-of-disclosures", "hipaa:164.528"),
            ("hipaa", "breach-notification", "hipaa:164.404"),
            ("disha", "breach-notification", "disha:35"),
        ]
        for law, proc, reg in wanted:
            entry = next(e for e in self.gt["regulatory"][law] if e["proc"] == proc and e["reg"] == reg)
            self.add(
                "regulation_requirement",
                1,
                "hosp_beta" if law == "disha" else ("hosp_alpha" if h(reg) % 2 else "hosp_beta"),
                f"What does {self.s.cite(reg)} require for {self.name(proc)}?",
                measures(entry["requirement"]),
                [[self.eid(proc), "GOVERNED_BY", self.eid(reg)]],
            )

    def code_edit(self) -> None:
        keys = {
            "CE-01": [["modifier 25"]],
            "CE-03": [["mutually exclusive", "only one"]],
            "CE-07": [["denied", "not separately payable", "component of the panel", "bundled"]],
        }
        for edit in self.gt["code_edits"]:
            if edit["edit"] not in keys:
                continue
            self.add(
                "code_edit",
                1,
                "hosp_alpha" if h(edit["edit"]) % 2 else "hosp_beta",
                f"What does the coding manual say about billing CPT {edit['a']} together with "
                f"CPT {edit['b']}?",
                keys[edit["edit"]],
                [[self.eid(edit["a"]), "BILLED_WITH", self.eid(edit["b"])]],
            )

    # --- two hops -----------------------------------------------------------------
    def _enzyme_paths(self) -> list[tuple[dict[str, Any], str, str, str, str]]:
        """(interaction, victim, perpetrator, enzyme key, INHIBITS or INDUCES) named in the mechanism."""
        out = []
        for ix in self.gt["interactions"]:
            for victim, perp in ((ix["a"], ix["b"]), (ix["b"], ix["a"])):
                for enzyme, roles in self.gt["enzymes"].items():
                    inhibits = perp in roles["strong_inhibitors"] + roles["moderate_inhibitors"]
                    induces = perp in roles["inducers"]
                    if victim not in roles["substrates"] or not (inhibits or induces):
                        continue
                    if not any(n.casefold() in ix["mechanism"].casefold() for n in self.names(enzyme)):
                        continue
                    out.append((ix, victim, perp, enzyme, "INHIBITS" if inhibits else "INDUCES"))
        return out

    def enzyme_path(self, n: int) -> None:
        seen: set[tuple[str, str]] = set()
        paths = []
        for path in self._enzyme_paths():
            if (path[1], path[2]) not in seen:
                seen.add((path[1], path[2]))
                paths.append(path)
        for _ix, victim, perp, enzyme, verb in choose(paths, n, "enzyme"):
            self.add(
                "enzyme_mechanism",
                2,
                "hosp_alpha" if h(victim + perp) % 2 else "hosp_beta",
                f"Through which enzyme or transporter does {self.name(perp)} change {self.name(victim)} "
                "exposure, and what is the clinical effect?",
                [self.names(enzyme)],
                [
                    [self.eid(perp), verb, self.eid(enzyme)],
                    [self.eid(victim), "METABOLIZED_BY", self.eid(enzyme)],
                ],
            )

    def pa_rule(self, per_tenant: int) -> None:
        for tenant in HOSPITAL:
            policy = self.gt["policies"][tenant]
            drugs = sorted(d for d, row in policy["formulary"]["drugs"].items() if row[1])
            for drug in choose(drugs, per_tenant, f"pa:{tenant}"):
                rule_id = policy["formulary"]["drugs"][drug][1]
                rule = policy["pa_rules"][rule_id]
                self.add(
                    "prior_auth_criteria",
                    2,
                    tenant,
                    f"Does {self.name(drug)} need prior authorization on our formulary, and what are "
                    "the criteria?",
                    [[rule_id], *measures(rule["criteria"], 1)],
                    [
                        [self.eid(drug), "REQUIRES_PRIOR_AUTH", f"pa:{rule_id}"],
                        [f"pa:{rule_id}", "APPLIES_TO", self.eid(rule["dx"][0])],
                    ],
                )

    def step_tier(self, per_tenant: int) -> None:
        for tenant in HOSPITAL:
            drugs = self.gt["policies"][tenant]["formulary"]["drugs"]
            stepped = sorted(d for d, row in drugs.items() if row[2] and row[2] in drugs)
            for drug in choose(stepped, per_tenant, f"step:{tenant}"):
                step = drugs[drug][2]
                tier = drugs[step][0]
                self.add(
                    "step_therapy_tier",
                    2,
                    tenant,
                    f"Which drug must be tried before {self.name(drug)} on our formulary, and which tier "
                    "is that drug on?",
                    [self.names(step), [f"tier {tier}"]],
                    [
                        [self.eid(drug), "STEP_THERAPY_AFTER", self.eid(step)],
                        [self.eid(step), "COVERED_UNDER", f"tier:{tier}"],
                    ],
                )

    def dose_rule_condition(self, n: int) -> None:
        rows = [(r, c) for r in self.gt["dose_rules"] for c in r["applies_to"][:1] if c.startswith("ckd")]
        for rule, cond in choose(rows, n, "dose-cond"):
            self.add(
                "dose_rule_condition",
                2,
                "hosp_alpha" if h(rule["id"] + "c") % 2 else "hosp_beta",
                f"Which renal dose rule applies to {self.name(rule['drug'])} in {self.name(cond)}, "
                "and what dose does it give?",
                [[rule["id"]], *measures(rule["dose"], 1)],
                [
                    [self.eid(rule["drug"]), "REQUIRES_DOSE_ADJUSTMENT", f"doserule:{rule['id']}"],
                    [f"doserule:{rule['id']}", "APPLIES_TO", self.eid(cond)],
                ],
            )

    def sop_regulation(self, n: int) -> None:
        rows = []
        for tenant in HOSPITAL:
            for proc, row in self.gt["policies"][tenant]["privacy"].items():
                if proc == "doc_id_prefix":
                    continue
                internal, _owner, regs = row
                law = regs[0].split(":")[0]
                entry = next(
                    (e for e in self.gt["regulatory"][law] if e["proc"] == proc and e["reg"] == regs[0]), None
                )
                if entry and measures(internal, 1):
                    rows.append((tenant, proc, internal, regs[0], entry))
        for tenant, proc, internal, reg, _entry in choose(rows, n, "sop-reg"):
            self.add(
                "privacy_sop_regulation",
                2,
                tenant,
                f"What is our internal requirement for {self.name(proc)}, and which regulation section "
                "governs it?",
                [*measures(internal, 1), [self.s.cite(reg), reg.split(":")[1]]],
                [[self.eid(proc), "GOVERNED_BY", self.eid(reg)]],
            )

    def code_reimbursement(self, per_tenant: int) -> None:
        coded = {code: service for service, codes in self.gt["coded_as"].items() for code in codes}
        for tenant in HOSPITAL:
            reimb = self.gt["policies"][tenant]["reimbursement"]
            rows = sorted(c for c in reimb if c in coded and measures(reimb[c][1], 1))
            for code in choose(rows, per_tenant, f"reimb:{tenant}"):
                diagnoses, frequency, _denial = reimb[code]
                service = coded[code]
                self.add(
                    "code_reimbursement",
                    2,
                    tenant,
                    f"Which CPT code is used to bill {self.name(service)}, and how often does our billing "
                    "policy reimburse it?",
                    [[code], *measures(frequency, 1)],
                    [
                        [self.eid(service), "CODED_AS", self.eid(code)],
                        [self.eid(code), "BILLED_WITH", self.eid(diagnoses[0])],
                    ],
                )

    # --- three hops ---------------------------------------------------------------
    def interaction_enzyme_monitor(self, n: int) -> None:
        monitored = {
            item["head"]: item["test"]
            for topic in self.gt["monitoring"].values()
            for item in topic
            if item["head"] in {"warfarin", "digoxin"}
        }
        rows = [p for p in self._enzyme_paths() if p[1] in monitored and measures(p[0]["management"], 1)]
        for ix, victim, perp, enzyme, verb in choose(rows, n, "ix-enz-mon"):
            test = monitored[victim]
            self.add(
                "interaction_enzyme_monitoring",
                3,
                "hosp_alpha" if h(victim + perp + "m") % 2 else "hosp_beta",
                f"When {self.name(perp)} is added to {self.name(victim)}, which enzyme or transporter "
                f"explains the interaction, how should it be managed, and which test monitors "
                f"{self.name(victim)}?",
                [self.names(enzyme), *measures(ix["management"], 1), self.names(test)],
                [
                    [self.eid(perp), verb, self.eid(enzyme)],
                    [self.eid(victim), "METABOLIZED_BY", self.eid(enzyme)],
                    self.triple(self.eid(victim), "INTERACTS_WITH", self.eid(perp)),
                    [self.eid(victim), "MONITORED_BY", self.eid(test)],
                ],
            )

    def step_dose(self, n: int) -> None:
        rules = {r["drug"]: r for r in self.gt["dose_rules"]}
        rows = []
        for tenant in HOSPITAL:
            drugs = self.gt["policies"][tenant]["formulary"]["drugs"]
            for drug, row in sorted(drugs.items()):
                if row[2] in rules:
                    rows.append((tenant, drug, row[2], rules[row[2]]))
        for tenant, drug, step, rule in choose(rows, n, "step-dose"):
            lab = rule["lab"]
            self.add(
                "step_therapy_renal_dose",
                3,
                tenant,
                f"On our formulary, which drug must be tried before {self.name(drug)}, what renal dose "
                "adjustment applies to that drug, and which lab value decides it?",
                [self.names(step), *measures(rule["dose"], 1), self.names(lab)],
                [
                    [self.eid(drug), "STEP_THERAPY_AFTER", self.eid(step)],
                    [self.eid(step), "REQUIRES_DOSE_ADJUSTMENT", f"doserule:{rule['id']}"],
                    [f"doserule:{rule['id']}", "APPLIES_TO", self.eid(lab)],
                ],
            )

    def pa_step_interaction(self, n: int) -> None:
        by_drug: dict[str, list[dict[str, Any]]] = {}
        for ix in self.gt["interactions"]:
            if measures(ix["management"], 1):
                by_drug.setdefault(ix["a"], []).append(ix)
                by_drug.setdefault(ix["b"], []).append(ix)
        rows = []
        for tenant in HOSPITAL:
            drugs = self.gt["policies"][tenant]["formulary"]["drugs"]
            for drug, row in sorted(drugs.items()):
                if row[1] and row[2] in by_drug:
                    ix = by_drug[row[2]][h(drug) % len(by_drug[row[2]])]
                    other = ix["b"] if ix["a"] == row[2] else ix["a"]
                    rows.append((tenant, drug, row[1], row[2], other, ix))
        for tenant, drug, rule_id, step, other, ix in choose(rows, n, "pa-step-ix"):
            self.add(
                "prior_auth_step_interaction",
                3,
                tenant,
                f"Which prior authorization rule covers {self.name(drug)} on our formulary, which drug must "
                f"be tried first, and how should that drug's interaction with {self.name(other)} be managed?",
                [[rule_id], self.names(step), *measures(management(ix, tenant), 1)],
                [
                    [self.eid(drug), "REQUIRES_PRIOR_AUTH", f"pa:{rule_id}"],
                    [self.eid(drug), "STEP_THERAPY_AFTER", self.eid(step)],
                    self.triple(self.eid(step), "INTERACTS_WITH", self.eid(other)),
                ],
            )

    def pa_regulation(self) -> None:
        for tenant in HOSPITAL:
            policy = self.gt["policies"][tenant]
            for rule_id, rule in sorted(policy["pa_rules"].items()):
                for reg in rule.get("governed_by", []):
                    drug = next(d for d, row in policy["formulary"]["drugs"].items() if row[1] == rule_id)
                    self.add(
                        "prior_auth_regulation",
                        3,
                        tenant,
                        f"Which prior authorization rule covers {self.name(drug)} on our formulary, which "
                        "regulation section governs it, and what does that section require?",
                        [[rule_id], [self.s.cite(reg), reg.split(":")[1]]],
                        [
                            [self.eid(drug), "REQUIRES_PRIOR_AUTH", f"pa:{rule_id}"],
                            [f"pa:{rule_id}", "GOVERNED_BY", self.eid(reg)],
                        ],
                    )

    def class_contra_dose(self, n: int) -> None:
        rules = {r["drug"]: r for r in self.gt["dose_rules"]}
        contra = {
            item["head"]: item
            for topic in self.gt["contraindications"].values()
            for item in topic
            if self.s.is_class(item["head"])
        }
        rows = []
        for drug, rule in rules.items():
            concept = self.s.c(drug)
            if concept.class_key and concept.class_key in contra:
                rows.append((drug, concept.class_key, contra[concept.class_key], rule))
        for drug, class_key, item, rule in choose(rows, n, "class-contra"):
            self.add(
                "class_contraindication_dose",
                3,
                "hosp_alpha" if h(drug + "cc") % 2 else "hosp_beta",
                f"Which drug class does {self.name(drug)} belong to, which condition contraindicates that "
                f"class, and what renal dose adjustment applies to {self.name(drug)}?",
                [self.names(class_key), self.names(item["cond"]), *measures(rule["dose"], 1)],
                [
                    [self.eid(drug), "MEMBER_OF", self.eid(class_key)],
                    [self.eid(class_key), "CONTRAINDICATED_IN", self.eid(item["cond"])],
                    [self.eid(drug), "REQUIRES_DOSE_ADJUSTMENT", f"doserule:{rule['id']}"],
                ],
            )

    def code_edit_reimbursement(self) -> None:
        coded = {code: service for service, codes in self.gt["coded_as"].items() for code in codes}
        edit_keys = {
            "CE-01": ["modifier 25"],
            "CE-02": ["same date of service", "same date"],
            "CE-04": ["once every 30 days", "30 days"],
            "CE-05": ["modifier 25"],
            "CE-06": ["annual hour limit", "one annual"],
        }
        for tenant in HOSPITAL:
            reimb = self.gt["policies"][tenant]["reimbursement"]
            for edit in self.gt["code_edits"]:
                if edit["edit"] not in edit_keys:
                    continue
                for code, other in ((edit["a"], edit["b"]), (edit["b"], edit["a"])):
                    if code not in reimb or code not in coded or not measures(reimb[code][1], 1):
                        continue
                    diagnoses, frequency, _denial = reimb[code]
                    service = coded[code]
                    self.add(
                        "code_edit_reimbursement",
                        3,
                        tenant,
                        f"Which CPT code bills {self.name(service)}, what coding edit applies when it is "
                        f"billed with CPT {other}, and how often does our billing policy reimburse it?",
                        [[code], edit_keys[edit["edit"]], *measures(frequency, 1)],
                        [
                            [self.eid(service), "CODED_AS", self.eid(code)],
                            [self.eid(edit["a"]), "BILLED_WITH", self.eid(edit["b"])],
                            [self.eid(code), "BILLED_WITH", self.eid(diagnoses[0])],
                        ],
                    )
                    break

    # --- assembly -----------------------------------------------------------------
    def build(self) -> dict[str, Any]:
        self.renal_dose(10)
        self.interaction(10)
        self.monitoring(6)
        self.tier(3)
        self.regulation()
        self.code_edit()
        self.enzyme_path(9)
        self.pa_rule(6)
        self.step_tier(4)
        self.dose_rule_condition(6)
        self.sop_regulation(5)
        self.code_reimbursement(3)
        self.interaction_enzyme_monitor(8)
        self.step_dose(8)
        self.pa_step_interaction(8)
        self.pa_regulation()
        self.class_contra_dose(6)
        self.code_edit_reimbursement()
        questions = []
        counters: dict[int, int] = {}
        for item in self.items:
            counters[item["hops"]] = counters.get(item["hops"], 0) + 1
            gid = f"G{item['hops']}-{counters[item['hops']]:03d}"
            questions.append({"id": gid, "split": "", **item})
        splits = assign_splits([q["id"] for q in questions], [q["hops"] for q in questions])
        for question in questions:
            question["split"] = splits[question["id"]]
        return {
            "version": VERSION,
            "ground_truth_version": self.gt["version"],
            "note": (
                "GENERATED by scripts/build_golden_set.py from data/seed/ground_truth.yaml. "
                "Do not edit by hand. The split is frozen by a hash of each ID."
            ),
            "questions": questions,
        }


def assign_splits(ids: list[str], hops: list[int]) -> dict[str, str]:
    """30% train, 20% dev, 50% test within each hop count, ranked by a hash of the ID."""
    out: dict[str, str] = {}
    for count in sorted(set(hops)):
        ranked = sorted(
            (i for i, n in zip(ids, hops, strict=True) if n == count), key=lambda i: h(f"split:{i}")
        )
        train, dev = round(len(ranked) * 0.3), round(len(ranked) * 0.2)
        for position, golden_id in enumerate(ranked):
            out[golden_id] = "train" if position < train else "dev" if position < train + dev else "test"
    return out


def render(payload: dict[str, Any]) -> str:
    header = (
        "# Golden question set. GENERATED by scripts/build_golden_set.py; do not edit.\n"
        "# key_facts: each entry lists acceptable spellings of one fact the answer must state.\n"
        "# support: the gold triples (canonical IDs) the answer rests on; docs: where they are stated.\n"
    )
    return header + yaml.safe_dump(payload, sort_keys=False, allow_unicode=True, width=120)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the committed golden set is stale")
    args = parser.parse_args()
    text = render(Builder().build())
    if args.check:
        current = GOLDEN.read_text(encoding="utf-8") if GOLDEN.exists() else ""
        if current != text:
            print("tests/eval/golden_set.yaml is stale: run scripts/build_golden_set.py", file=sys.stderr)
            return 1
        print("golden set is current")
        return 0
    GOLDEN.write_text(text, encoding="utf-8")
    questions = yaml.safe_load(text)["questions"]
    by = {}
    for q in questions:
        by.setdefault((q["hops"], q["split"]), 0)
        by[(q["hops"], q["split"])] += 1
    print(f"wrote {GOLDEN.relative_to(REPO_ROOT)}: {len(questions)} questions")
    for hops in (1, 2, 3):
        print(f"  {hops}-hop: " + ", ".join(f"{s} {by.get((hops, s), 0)}" for s in ("train", "dev", "test")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
