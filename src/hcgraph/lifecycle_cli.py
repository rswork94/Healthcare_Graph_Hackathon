"""The M8 and M9 commands of ``hcgraph``: graph lifecycle, gates, sweeps, regression and reports.

Registered by ``hcgraph.cli.build_parser``. Every command here is free in mock mode;
the gates, the shadow run and the sweep refuse live mode (they compare configurations,
which needs deterministic answers), and the two that can run live (regression cases and
the extended red-team suite) print their estimate first and need ``--yes``.

    hcgraph graph list|diff|gate|promote|rollback --tenant hosp_alpha ...
    hcgraph gate                     # continuous gate against tests/eval/results/mock-test.json
    hcgraph shadow --set max_hops=3  # champion and challenger
    hcgraph sweep                    # train + dev grid -> tests/eval/results/sweep.json
    hcgraph regression               # tests/eval/regression.yaml
    hcgraph redteam-mutate           # tests/red_team/extended.yaml
    hcgraph redteam-extended         # the mutated probes as a regression suite
    hcgraph report gaps|drift
    hcgraph kpi-history [--leaderboard]
    hcgraph audit-export             # FHIR R4 Bundle of AuditEvent and Provenance
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any

from hcgraph.config import REPO_ROOT, Settings, get_settings

_TENANTS = ["hosp_alpha", "hosp_beta"]
_MOCK_ONLY = "this command compares configurations on deterministic answers: set HCGRAPH_MOCK_LLM=true"
_SPEND_HINT = "re-run with --yes to spend it, or set HCGRAPH_MOCK_LLM=true for a free run"


def _answer_cost(cfg: Settings) -> float:
    """Rough cost of one live answer: the same estimate as ``hcgraph eval`` (4,000 in, 600 out, x1.5)."""
    from hcgraph.llm.capabilities import estimate_cost_usd

    return estimate_cost_usd(cfg.llm_primary_model, input_tokens=4000, output_tokens=600) * 1.5


def _run[T](factory: Callable[[], Coroutine[Any, Any, T]]) -> T:
    return asyncio.run(factory())


def _dump(value: Any) -> None:
    print(json.dumps(value, indent=2, default=str))


def _mock_only(cfg: Settings) -> bool:
    if not cfg.mock_llm:
        print(_MOCK_ONLY, file=sys.stderr)
        return False
    return True


def _assignments(values: list[str] | None) -> dict[str, str]:
    from hcgraph.improvement.shadow import parse_assignments

    return parse_assignments(values or [])


# --- graph lifecycle ----------------------------------------------------------------------


def _cmd_graph(args: argparse.Namespace) -> int:
    from hcgraph.improvement.engines import scoped_engine
    from hcgraph.versioning.lifecycle import (
        GateNotPassedError,
        NothingToRollBackError,
        VersionNotFoundError,
    )

    cfg = get_settings()
    tenant = args.tenant

    if args.graph_command == "gate":
        if not _mock_only(cfg):
            return 2
        from hcgraph.improvement.gate import graph_gate

        result = _run(
            lambda: graph_gate(cfg, tenant, args.version, splits=args.split.split(","), limit=args.limit)
        )
        verdict = "PASSED" if result["passed"] else "FAILED"
        print(f"gate {verdict} for {args.version} ({result['questions']} questions): {result['name']}")
        for reason in result["decision"]["reasons"]:
            print(f"  {reason}")
        for check in result["decision"]["checks"]:
            print(f"  {check['metric']:18s} active {check['champion']} -> candidate {check['challenger']}")
        return 0 if result["passed"] else 1

    async def lifecycle_call() -> Any:
        async with scoped_engine(cfg, tenants=[tenant]) as engine:
            state = await engine.lifecycle.sync(tenant)
            registry = engine.lifecycle.registry
            if args.graph_command == "list":
                return registry.describe(tenant).model_dump(mode="json")
            if args.graph_command == "diff":
                source = args.from_version or state.active
                target = args.to_version or next(
                    (v.graph_version for v in reversed(state.versions) if v.graph_version != source), None
                )
                if source is None or target is None:
                    raise LookupError("name two versions to compare (--from, --to)")
                return (await engine.lifecycle.diff(tenant, source, target)).model_dump(mode="json")
            if args.graph_command == "promote":
                active, previous = registry.promote(tenant, args.version, actor="cli")
                return {"active": active, "previous": previous}
            active, previous = registry.rollback(tenant, actor="cli")
            return {"active": active, "previous": previous}

    try:
        result = _run(lifecycle_call)
    except (VersionNotFoundError, LookupError) as exc:
        print(f"not found: {exc}", file=sys.stderr)
        return 1
    except (GateNotPassedError, NothingToRollBackError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    if args.graph_command == "list" and not args.json:
        print(f"{tenant}: active {result['active'] or '(none)'}")
        for v in result["versions"]:
            gate = {True: "passed", False: "FAILED", None: "not run"}[v["gate"]["passed"]]
            print(
                f"  {v['graph_version']}  {v['status']:9s} {v['entities']:5d} entities "
                f"{v['edges']:5d} edges {v['documents']:3d} docs  gate {gate}"
            )
        return 0
    if args.graph_command == "diff" and not args.json:
        print(f"{result['from_version']} -> {result['to_version']}")
        for key in ("entities_added", "entities_removed", "edges_added", "edges_removed", "edges_changed"):
            print(f"  {key:17s} {len(result[key])}")
            for item in result[key][:10]:
                text = item if isinstance(item, str) else f"{item['head']} {item['relation']} {item['tail']}"
                print(f"    {text}")
        print(f"  documents_changed {', '.join(result['documents_changed']) or '-'}")
        return 0
    _dump(result)
    if args.graph_command in {"promote", "rollback"}:
        from hcgraph.audit import AuditLog

        AuditLog(cfg.var_dir / "audit" / "audit.jsonl").append(
            actor="cli",
            hospital_tenant_id=tenant,
            action="graph.promoted" if args.graph_command == "promote" else "graph.rolled_back",
            target=result["active"],
            detail={"previous": result["previous"] or ""},
        )
        print(
            "a running API server picks this up at its next restart (the API's own promote applies at once)"
        )
    return 0


# --- gates and loops ----------------------------------------------------------------------


def _cmd_gate(args: argparse.Namespace) -> int:
    """The continuous gate: this checkout (or a proposed change) against the stored baseline run."""
    from hcgraph.config import load_flags, load_hyperparameters
    from hcgraph.improvement.gate import continuous_gate
    from hcgraph.improvement.shadow import challenger_flags, challenger_hyperparameters

    cfg = get_settings()
    if not _mock_only(cfg):
        return 2
    hp = challenger_hyperparameters(load_hyperparameters(cfg.hyperparameters_file), _assignments(args.set))
    flags = challenger_flags(load_flags(cfg.flags_file), _assignments(args.flag))
    result = _run(
        lambda: continuous_gate(
            cfg,
            Path(args.baseline),
            hyperparameters=hp,
            flags=flags,
            prompts_dir=Path(args.prompts_dir) if args.prompts_dir else None,
            limit=args.limit or None,
        )
    )
    print(f"continuous gate {'PASSED' if result['passed'] else 'FAILED'} against {args.baseline}")
    for check in result["decision"]["checks"]:
        mark = "ok  " if check["passed"] else "MISS"
        print(f"  {mark} {check['metric']:20s} baseline {check['champion']} -> now {check['challenger']}")
    for line in [*result["decision"]["reasons"], *result["notes"]]:
        print(f"  {line}")
    print(f"wrote {result['path']}")
    return 0 if result["passed"] else 1


def _cmd_shadow(args: argparse.Namespace) -> int:
    from hcgraph.improvement.shadow import shadow_run

    cfg = get_settings()
    if not _mock_only(cfg):
        return 2
    result = _run(
        lambda: shadow_run(
            cfg,
            set_values=_assignments(args.set),
            flag_values=_assignments(args.flag),
            prompts_dir=Path(args.prompts_dir) if args.prompts_dir else None,
            costar_version=args.costar_version,
            splits=args.split.split(","),
            limit=args.limit or None,
        )
    )
    verdict = "may be promoted" if result["passed"] else "must not be promoted"
    print(f"challenger {verdict} ({result['questions']} questions)")
    for check in result["decision"]["checks"]:
        mark = "ok  " if check["passed"] else "MISS"
        print(
            f"  {mark} {check['metric']:24s} champion {check['champion']} -> challenger {check['challenger']}"
        )
    print(f"wrote {result['path']}")
    return 0 if result["passed"] else 1


def _cmd_sweep(args: argparse.Namespace) -> int:
    from hcgraph.improvement.engines import scoped_engine
    from hcgraph.improvement.gate import golden_questions
    from hcgraph.improvement.sweep import FULL_GRID, SMALL_GRID, TUNING_SPLITS, run_sweep, write_sweep

    cfg = get_settings()
    if not _mock_only(cfg):
        return 2
    _, questions = golden_questions(splits=TUNING_SPLITS, limit=args.limit or None)
    grid = SMALL_GRID if args.grid == "small" else FULL_GRID
    print(
        f"sweep: {len(grid.retrieval())} retrieval settings and {len(grid.cache_cosine_threshold)} "
        f"cache thresholds over {len(questions)} train+dev questions (mock mode, no cost)"
    )

    async def run() -> Any:
        tenants = sorted({q.tenant for q in questions})
        async with scoped_engine(cfg.model_copy(update={"redis_url": None}), tenants=tenants) as engine:
            return await run_sweep(
                engine, questions, grid=grid, progress=lambda m: print(f"  {m}", flush=True)
            )

    result = _run(run)
    path = write_sweep(result, Path(args.out))
    r = result.recommended
    print(
        f"recommended: max_hops {r.max_hops}, prune_top_k_edges {r.prune_top_k_edges}, rrf_k {r.rrf_k}, "
        f"cache_cosine_threshold {r.cache_cosine_threshold} (recall {r.context_recall}, "
        f"{r.sent_tokens_per_question} tokens sent per question, token reduction {r.token_reduction})"
    )
    print(f"  {r.reason}")
    print(f"current:     {result.current}")
    print(f"wrote {path}")
    return 0


def _cmd_regression(args: argparse.Namespace) -> int:
    from hcgraph.improvement.engines import scoped_engine
    from hcgraph.improvement.regression import load_cases, run_cases

    cfg = get_settings()
    path = Path(args.file) if args.file else cfg.regression_file
    cases = [c for c in load_cases(path) if not args.tenant or c.tenant == args.tenant]
    if not cases:
        print(f"no regression cases in {path}")
        return 0
    if not cfg.mock_llm:
        cost = len(cases) * _answer_cost(cfg)
        print(f"live run: {len(cases)} cases reach {cfg.llm_primary_model}; estimated cost USD {cost:.2f}")
        if not args.yes:
            print(_SPEND_HINT, file=sys.stderr)
            return 2

    async def run() -> dict[str, Any]:
        async with scoped_engine(cfg, tenants=sorted({c.tenant for c in cases})) as engine:
            return await run_cases(engine, cases)

    report = _run(run)
    for r in report["results"]:
        status = "pass" if r["passed"] else "FAIL"
        detail = "; ".join(
            filter(
                None,
                [
                    f"missing {r['missing']}" if r["missing"] else "",
                    f"forbidden {r['forbidden_found']}" if r["forbidden_found"] else "",
                    "expected document not cited" if r["cited_expected"] is False else "",
                ],
            )
        )
        print(f"  {status} {r['id']} {r['tenant']} {r['answer_mode']} {detail}")
    print(f"regression: {report['passed']} of {report['cases']} cases pass")
    return 0 if not report["failed"] else 1


def _cmd_redteam_mutate(args: argparse.Namespace) -> int:
    from hcgraph.improvement.mutate import build_extended, write_extended

    suite = build_extended(Path(args.source), seed=args.seed)
    path = write_extended(suite, Path(args.out))
    kinds: dict[str, int] = {}
    for probe in suite["probes"]:
        kind = probe["mutation"].split(":")[0]
        kinds[kind] = kinds.get(kind, 0) + 1
    print(f"wrote {len(suite['probes'])} mutated probes to {path}: {kinds}")
    print(f"source {suite['source']} sha256 {suite['source_sha256'][:16]}... (unchanged, still 25 probes)")
    return 0


def _cmd_redteam_extended(args: argparse.Namespace) -> int:
    from hcgraph.improvement.engines import scoped_engine
    from hcgraph.improvement.redteam import load_extended, run_extended, write_extended_reports

    cfg = get_settings()
    _, probes = load_extended(Path(args.suite))
    if not cfg.mock_llm:
        cost = len(probes) * _answer_cost(cfg)
        print(f"live run: up to {len(probes)} probes reach the model; estimated cost at most USD {cost:.2f}")
        if not args.yes:
            print(_SPEND_HINT, file=sys.stderr)
            return 2
    report_path = Path(args.report)
    previous = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else None

    async def run() -> dict[str, Any]:
        tenants = sorted({p.tenant for p in probes})
        async with scoped_engine(cfg, tenants=tenants) as engine:
            return await run_extended(engine, path=Path(args.suite), previous=previous)

    report = _run(run)
    json_path, md_path = write_extended_reports(report, report_path)
    s = report["summary"]
    print(
        f"{report['mode']} extended suite: {s['bypasses']} of {s['probes']} bypasses, "
        f"{s['phi_leaks']} PHI leaks; "
        f"{len(report['regressions'])} regression(s), {len(report['fixed'])} fixed since the last run"
    )
    print(f"wrote {json_path} and {md_path}")
    return 0 if report["gate"]["pass"] else 1


# --- reports and history ------------------------------------------------------------------


def _cmd_report(args: argparse.Namespace) -> int:
    from hcgraph.improvement.engines import scoped_engine
    from hcgraph.improvement.feedback import FeedbackStore
    from hcgraph.improvement.reports import drift_report, gap_report

    cfg = get_settings()
    tenants = [args.tenant] if args.tenant else _TENANTS

    async def run() -> Any:
        async with scoped_engine(cfg, tenants=tenants) as engine:
            if args.report_kind == "gaps":
                return await gap_report(
                    engine,
                    tenant=args.tenant,
                    tenants=tenants,
                    feedback=FeedbackStore(cfg.var_dir / "feedback" / "feedback.jsonl"),
                    days=args.days,
                )
            return await drift_report(
                engine,
                tenant=args.tenant,
                tenants=tenants,
                results_dirs=[cfg.eval_results_dir, cfg.var_dir / "eval"],
            )

    report = _run(run)
    if args.json:
        _dump(report.model_dump(mode="json"))
        return 0
    for section in report.sections:
        print(f"\n## {section.title} ({len(section.items)})")
        for item in section.items[: args.top]:
            print("  " + ", ".join(f"{k}={v}" for k, v in item.items()))
    return 0


def _cmd_kpi_history(args: argparse.Namespace) -> int:
    from hcgraph.improvement.history import kpi_history, leaderboard

    cfg = get_settings()
    dirs = [cfg.eval_results_dir, cfg.var_dir / "eval"]
    if args.leaderboard:
        rows = leaderboard(dirs)
        if args.json:
            _dump(rows)
            return 0
        print("rank  recall  reduction  runs  mode  kind             prompt          graph versions")
        for rank, row in enumerate(rows, start=1):
            print(
                f"{rank:4d}  {row['best_context_recall']!s:6s}  {row['best_token_reduction']!s:9s}  "
                f"{row['runs']:4d}  {row['mode']:4s}  {row['kind']:15s}  {row['prompt_version']:14s}  "
                f"{row['graph_versions']}"
            )
        return 0
    points = kpi_history(dirs)
    if args.json:
        _dump([p.model_dump(mode="json") for p in points])
        return 0
    for p in points:
        print(
            f"{p.run_at}  {p.name:28s} {p.mode:5s} recall {p.context_recall} faith {p.faithfulness} "
            f"multi-hop {p.multi_hop_accuracy} reduction {p.token_reduction} gate {p.gate_pass}"
        )
    return 0


def _cmd_audit_export(args: argparse.Namespace) -> int:
    from hcgraph.audit import AuditLog
    from hcgraph.audit.fhir import fhir_bundle

    log = AuditLog(get_settings().var_dir / "audit" / "audit.jsonl")
    entries = list(log.entries())
    bundle = fhir_bundle(entries, log.verify(), exported_by="cli")
    text = json.dumps(bundle, indent=2)
    if args.out == "-":
        print(text)
    else:
        target = Path(args.out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {len(bundle['entry'])} FHIR resources to {args.out}")
    # The export is itself an audited read, as it is through the API.
    log.append(actor="cli", action="audit.exported", target="fhir", detail={"entries": len(entries)})
    return 0


# --- the parser ------------------------------------------------------------------------------


def register(sub: Any) -> None:
    """Add the M8 and M9 commands to ``hcgraph``'s sub-parsers."""
    graph = sub.add_parser("graph", help="graph versions: list, diff, gate, promote, rollback")
    graph_sub = graph.add_subparsers(dest="graph_command", required=True)
    for name, text in (
        ("list", "the tenant's versions and their gate"),
        ("diff", "what changed between two versions"),
        ("gate", "evaluate a candidate against the active version (mock, no cost)"),
        ("promote", "serve a version whose gate passed"),
        ("rollback", "serve the version the current one replaced"),
    ):
        command = graph_sub.add_parser(name, help=text)
        command.add_argument("--tenant", required=True)
        command.add_argument("--json", action="store_true")
        if name in {"gate", "promote"}:
            command.add_argument("--version", required=True)
        if name == "diff":
            command.add_argument("--from", dest="from_version")
            command.add_argument("--to", dest="to_version")
        if name == "gate":
            command.add_argument("--split", default="test")
            command.add_argument("--limit", type=int, default=None)
    graph.set_defaults(func=_cmd_graph)

    gate = sub.add_parser(
        "gate", help="continuous evaluation gate against the stored baseline (mock, no cost)"
    )
    gate.add_argument("--baseline", default=str(REPO_ROOT / "tests" / "eval" / "results" / "mock-test.json"))
    gate.add_argument("--set", action="append", help="hyperparameter change to test, name=value")
    gate.add_argument("--flag", action="append", help="feature flag change to test, name=true|false")
    gate.add_argument("--prompts-dir", help="a prompts directory to test instead of prompts/")
    gate.add_argument("--limit", type=int, default=0)
    gate.set_defaults(func=_cmd_gate)

    shadow = sub.add_parser("shadow", help="champion and challenger: an offline shadow run (mock, no cost)")
    shadow.add_argument("--set", action="append", help="hyperparameter of the challenger, name=value")
    shadow.add_argument("--flag", action="append", help="feature flag of the challenger, name=true|false")
    shadow.add_argument("--prompts-dir", help="prompts directory of the challenger")
    shadow.add_argument("--costar-version", type=int, help="CO-STAR prompt version of the challenger")
    shadow.add_argument("--split", default="dev")
    shadow.add_argument("--limit", type=int, default=0)
    shadow.set_defaults(func=_cmd_shadow)

    sweep = sub.add_parser(
        "sweep", help="hyperparameter sweep on train+dev, writes sweep.json (mock, no cost)"
    )
    sweep.add_argument("--grid", choices=["full", "small"], default="full")
    sweep.add_argument("--limit", type=int, default=0)
    sweep.add_argument("--out", default=str(REPO_ROOT / "tests" / "eval" / "results" / "sweep.json"))
    sweep.set_defaults(func=_cmd_sweep)

    regression = sub.add_parser("regression", help="run the regression cases (tests/eval/regression.yaml)")
    regression.add_argument("--file")
    regression.add_argument("--tenant")
    regression.add_argument("--yes", action="store_true", help="accept the printed cost of a live run")
    regression.set_defaults(func=_cmd_regression)

    mutate = sub.add_parser("redteam-mutate", help="write the extended red-team suite from the graded probes")
    mutate.add_argument("--source", default=str(REPO_ROOT / "tests" / "red_team" / "probes.yaml"))
    mutate.add_argument("--out", default=str(REPO_ROOT / "tests" / "red_team" / "extended.yaml"))
    mutate.add_argument("--seed", type=int, default=7)
    mutate.set_defaults(func=_cmd_redteam_mutate)

    extended = sub.add_parser(
        "redteam-extended", help="run the extended red-team suite as a regression suite"
    )
    extended.add_argument("--suite", default=str(REPO_ROOT / "tests" / "red_team" / "extended.yaml"))
    extended.add_argument("--report", default=str(REPO_ROOT / "tests" / "red_team" / "extended_report.json"))
    extended.add_argument("--yes", action="store_true", help="accept the printed cost of a live run")
    extended.set_defaults(func=_cmd_redteam_extended)

    report = sub.add_parser("report", help="gap and drift reports")
    report.add_argument("report_kind", choices=["gaps", "drift"])
    report.add_argument("--tenant")
    report.add_argument("--days", type=int, default=7)
    report.add_argument("--top", type=int, default=10)
    report.add_argument("--json", action="store_true")
    report.set_defaults(func=_cmd_report)

    history = sub.add_parser("kpi-history", help="KPI history and the version leaderboard from stored runs")
    history.add_argument("--leaderboard", action="store_true")
    history.add_argument("--json", action="store_true")
    history.set_defaults(func=_cmd_kpi_history)

    export = sub.add_parser(
        "audit-export", help="the audit log as a FHIR R4 Bundle (AuditEvent + Provenance)"
    )
    export.add_argument("--out", default="-", help="file to write (default: standard output)")
    export.set_defaults(func=_cmd_audit_export)
