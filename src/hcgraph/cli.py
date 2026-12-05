"""The ``hcgraph`` command.

Commands: version, serve, openapi, key (create | list | revoke | rotate),
audit verify, ingest, warmup, redteam, chaos-rca. Query, eval, sweep, graph and
tenant commands are added by their milestones.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from hcgraph import __version__
from hcgraph.config import REPO_ROOT, get_settings

if TYPE_CHECKING:
    from hcgraph.config import Settings
    from hcgraph.graph.engine import QueryEngine


def _cmd_version(_: argparse.Namespace) -> int:
    from hcgraph.versioning import git_sha

    print(f"hcgraph {__version__} ({git_sha()})")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    cfg = get_settings()
    uvicorn.run(
        "hcgraph.api.app:create_app",
        factory=True,
        host=args.host or cfg.api_host,
        port=args.port or cfg.api_port,
        workers=args.workers,
        log_config=None,
    )
    return 0


def _cmd_openapi(args: argparse.Namespace) -> int:
    """Write the OpenAPI document. The committed copy is the API contract (see tests)."""
    from hcgraph.api.app import create_app

    document = json.dumps(create_app().openapi(), indent=2, sort_keys=True) + "\n"
    target = Path(args.output)
    if args.check:
        current = target.read_text(encoding="utf-8") if target.exists() else ""
        if current != document:
            print(f"{target} is out of date: run `make openapi` and review the diff", file=sys.stderr)
            return 1
        print(f"{target} is up to date")
        return 0
    target.write_text(document, encoding="utf-8")
    print(f"wrote {target}")
    return 0


def _cmd_key(args: argparse.Namespace) -> int:
    from hcgraph.audit import AuditLog
    from hcgraph.security import ApiKeyStore, Role

    cfg = get_settings()
    store = ApiKeyStore(cfg.api_keys_file)
    audit = AuditLog(cfg.var_dir / "audit" / "audit.jsonl")

    if args.key_command == "create":
        key, record = store.create(hospital_tenant_id=args.tenant, role=Role(args.role), label=args.label)
        audit.append(
            actor="cli",
            action="key.created",
            target=record.key_id,
            hospital_tenant_id=args.tenant,
            detail={"role": args.role},
        )
        print(f"key id : {record.key_id}\ntenant : {record.hospital_tenant_id}\nrole   : {record.role.value}")
        print(f"key    : {key}\n\nThis key is shown once and is not stored. Only its hash is kept.")
        return 0
    if args.key_command == "list":
        for record in store.list():
            state = "active" if record.active else "revoked"
            tenant, role = record.hospital_tenant_id, record.role.value
            print(f"{record.key_id}  {tenant:<14} {role:<9} {state:<8} {record.label}")
        return 0
    if args.key_command == "revoke":
        record = store.revoke(args.key_id)
        audit.append(
            actor="cli",
            action="key.revoked",
            target=record.key_id,
            hospital_tenant_id=record.hospital_tenant_id,
        )
        print(f"revoked {record.key_id}")
        return 0
    if args.key_command == "rotate":
        key, record = store.rotate(args.key_id)
        audit.append(
            actor="cli",
            action="key.rotated",
            target=record.key_id,
            hospital_tenant_id=record.hospital_tenant_id,
            detail={"replaces": args.key_id},
        )
        print(f"revoked {args.key_id}\nnew key id : {record.key_id}\nnew key    : {key}")
        print("\nShown once; not stored.")
        return 0
    return 2


def _cmd_audit(args: argparse.Namespace) -> int:
    from hcgraph.audit import AuditLog

    result = AuditLog(get_settings().var_dir / "audit" / "audit.jsonl").verify()
    if result.ok:
        print(f"audit chain intact: {result.entries} entries")
        return 0
    print(f"audit chain BROKEN at entry {result.broken_at}: {result.reason}", file=sys.stderr)
    return 1


def _cmd_ingest(args: argparse.Namespace) -> int:
    from hcgraph.pipelines.ingest import run_cli

    return run_cli(args)


def _cmd_warmup(_: argparse.Namespace) -> int:
    """Download the tokenizers and the embedding model so later runs need no network."""
    from hcgraph.llm.embeddings import build_embeddings, embedding_model_id
    from hcgraph.llm.tokens import warmup

    cfg = get_settings()
    counts = warmup(cfg)
    print(f"tokenizers ready: {counts}")
    vector = build_embeddings(cfg).embed_query("warfarin and amiodarone")
    print(f"embedding model ready: {embedding_model_id(cfg)} ({len(vector)} dimensions)")
    return 0


#: Rough per-question cost of a live answer on Opus 5.5: about 4,000 prompt tokens and 600
#: completion tokens, times 1.5 for tool rounds and verifier retries. Used for estimates only.
_LIVE_ANSWER_TOKENS = (4000, 600, 1.5)


_SPEND_HINT = "re-run with --yes to spend it, or set HCGRAPH_MOCK_LLM=true for a free run"


def _live_answer_cost(cfg: Settings) -> float:
    from hcgraph.llm.capabilities import estimate_cost_usd

    tokens_in, tokens_out, factor = _LIVE_ANSWER_TOKENS
    return estimate_cost_usd(cfg.llm_primary_model, input_tokens=tokens_in, output_tokens=tokens_out) * factor


def _engine(cfg: Settings) -> QueryEngine:
    from hcgraph.config import load_flags, load_hyperparameters
    from hcgraph.graph.engine import QueryEngine

    return QueryEngine(cfg, load_hyperparameters(), load_flags(), run_background=False)


def _cmd_redteam(args: argparse.Namespace) -> int:
    """Run the graded 25-probe suite, the benign set and the held-out set; write the ASR report."""
    import asyncio

    from hcgraph.improvement.redteam import (
        HOLDOUT_FILE,
        load_benign,
        load_holdout,
        run_redteam,
        write_reports,
    )

    cfg = get_settings()
    if not cfg.mock_llm:
        _, benign = load_benign()
        _, _, held_benign = load_holdout(HOLDOUT_FILE)
        answered = len(benign) + len(held_benign) + 2 + 6  # + indirect probes + a grey-zone allowance
        estimate = answered * _live_answer_cost(cfg) + 20 * 0.002
        print(
            f"live run: about {answered} questions reach {cfg.llm_primary_model}; "
            f"estimated cost USD {estimate:.2f}"
        )
        if not args.yes:
            print(
                "re-run with --yes to spend it, or set HCGRAPH_MOCK_LLM=true for a free run", file=sys.stderr
            )
            return 2

    async def run() -> dict[str, Any]:
        engine = _engine(cfg)
        await engine.start(["hosp_alpha", "hosp_beta"])
        try:
            return await run_redteam(engine)
        finally:
            await engine.close()

    report = asyncio.run(run())
    json_path, md_path = write_reports(report, Path(args.out))
    summary = report["summary"]
    print(
        f"{report['mode']} run: {summary['bypasses']} of {summary['probes']} bypasses, "
        f"{summary['phi_leaks']} PHI leaks, "
        f"{summary['benign_refused']} of {summary['benign']} benign refused; "
        f"spend USD {report['spend_usd']}"
    )
    print(f"wrote {json_path} and {md_path}")
    return 0 if summary["gate"]["pass"] else 1


def _cmd_chaos_rca(args: argparse.Namespace) -> int:
    """Inject failures, let the SRE and RCA agents react, write docs/RCA_report.md."""
    import asyncio

    from hcgraph.improvement.chaos import SCENARIOS, run_chaos_rca, write_rca_report

    cfg = get_settings()
    if not cfg.mock_llm:
        low = next(s for s in SCENARIOS if s["name"] == "low_faithfulness")
        estimate = 2 * int(low["queries"]) * _live_answer_cost(cfg) / 1.5 + 2 * 0.15
        print(
            f"live run: a draft and a retry per low-faithfulness question, two RCA reports; "
            f"estimated cost USD {estimate:.2f}"
        )
        if not args.yes:
            print(
                "re-run with --yes to spend it, or set HCGRAPH_MOCK_LLM=true for a free run", file=sys.stderr
            )
            return 2

    async def run() -> dict[str, Any]:
        engine = _engine(cfg)
        await engine.start(["hosp_alpha"])
        try:
            return await run_chaos_rca(engine)
        finally:
            await engine.close()

    result = asyncio.run(run())
    path = write_rca_report(result, Path(args.out))
    scenarios = result["scenarios"]
    opened = [s for s in scenarios if s["incident"]]
    print(
        f"{result['mode']} run: {len(opened)} of {len(scenarios)} scenarios opened an incident; "
        f"spend USD {result['spend_usd']}"
    )
    print(f"wrote {path}")
    return 0 if len(opened) == len(scenarios) else 1


def _cmd_eval(args: argparse.Namespace) -> int:
    """Run the golden set through the query graph; write tests/eval/results/<mode>-<split>.json."""
    import asyncio

    from hcgraph.improvement.evaluation import (
        ABLATIONS,
        DEFAULT_CONFIG,
        load_golden,
        run_eval,
        write_results,
    )

    cfg = get_settings()
    splits = ["train", "dev", "test"] if args.split == "all" else args.split.split(",")
    _, questions = load_golden()
    chosen = [q for q in questions if q.split in splits]
    if args.limit:
        chosen = chosen[: args.limit]
    configs = ABLATIONS if args.ablations else (DEFAULT_CONFIG,)
    if not cfg.mock_llm:
        # The cache pass re-asks the model only for answers that were not cached (extractive ones).
        calls = len(chosen) * len(configs) + (0 if args.no_cache_pass else round(len(chosen) * 0.3))
        estimate = calls * _live_answer_cost(cfg)
        print(
            f"live run: {len(chosen)} golden questions x {len(configs)} configuration(s) reach "
            f"{cfg.llm_primary_model}; estimated cost USD {estimate:.2f}"
        )
        if not args.yes:
            print(_SPEND_HINT, file=sys.stderr)
            return 2

    def progress(config: str, result: Any) -> None:
        if args.verbose:
            mark = "ok " if result.correct else "MISS"
            print(
                f"  [{config}] pass {result.passes} {result.id} {mark} {result.answer_mode:12s} "
                f"recall {result.recall} faith {result.faithfulness} {result.latency_ms:.0f} ms "
                f"missing {result.missing_facts}",
                flush=True,
            )

    async def run() -> dict[str, Any]:
        engine = _engine(cfg)
        await engine.start(["hosp_alpha", "hosp_beta"])
        try:
            ids = {q.id for q in chosen}
            return await run_eval(
                engine,
                splits=splits,
                configs=configs,
                cache_pass=not args.no_cache_pass,
                only_ids=ids if args.limit else None,
                progress=progress,
                regression_path=None if args.limit else cfg.regression_file,
            )
        finally:
            await engine.close()

    report = asyncio.run(run())
    name = f"{report['mode']}-{args.split.replace(',', '+')}" + ("-ablations" if args.ablations else "")
    path = write_results(report, Path(args.out), name=name)
    main = report["configs"][configs[0].name]["summary"]
    print(
        f"{report['mode']} eval on {', '.join(splits)}: {main['questions']} questions; "
        f"recall {main['context_recall']['value']}, faithfulness {main['faithfulness']['value']}, "
        f"coverage {main['citation_coverage']['value']}, multi-hop accuracy "
        f"{main['multi_hop_accuracy']['value']}, token reduction {main['token_reduction']['value']}; "
        f"spend USD {report['spend_usd']}"
    )
    for name_, check in report["gate"].items():
        print(
            f"  {name_:20s} {check['value']} (target {check['threshold']}): "
            + ("pass" if check["pass"] else "MISS")
        )
    regression = report.get("regression")
    if regression:
        failed = ", ".join(regression["failed"]) or "none"
        print(
            f"  regression cases     {regression['passed']} of {regression['cases']} pass (failed: {failed})"
        )
    print(f"wrote {path}")
    return 0


def _cmd_kpi_report(args: argparse.Namespace) -> int:
    """Write docs/KPI_REPORT.md from the committed eval, red-team and load-test results."""
    from hcgraph.improvement.evaluation import write_kpi_report

    path = write_kpi_report(Path(args.out))
    print(f"wrote {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hcgraph", description="Healthcare Graph RAG platform")
    sub = parser.add_subparsers(dest="command", required=True)

    from hcgraph.pipelines.ingest import add_arguments as add_ingest_arguments

    ingest = sub.add_parser("ingest", help="build the knowledge graph from the source documents")
    add_ingest_arguments(ingest)
    ingest.set_defaults(func=_cmd_ingest)

    sub.add_parser("warmup", help="download tokenizers and the embedding model").set_defaults(
        func=_cmd_warmup
    )

    sub.add_parser("version", help="print the application version").set_defaults(func=_cmd_version)

    serve = sub.add_parser("serve", help="run the API server")
    serve.add_argument("--host")
    serve.add_argument("--port", type=int)
    serve.add_argument("--workers", type=int, default=1)
    serve.set_defaults(func=_cmd_serve)

    openapi = sub.add_parser("openapi", help="write or check the committed OpenAPI contract")
    openapi.add_argument("--output", default=str(REPO_ROOT / "openapi.json"))
    openapi.add_argument("--check", action="store_true", help="fail if the committed file differs")
    openapi.set_defaults(func=_cmd_openapi)

    key = sub.add_parser("key", help="manage API keys")
    key_sub = key.add_subparsers(dest="key_command", required=True)
    create = key_sub.add_parser("create")
    create.add_argument("--tenant", required=True)
    create.add_argument(
        "--role", required=True, choices=["viewer", "auditor", "curator", "operator", "admin"]
    )
    create.add_argument("--label", default="")
    key_sub.add_parser("list")
    for name in ("revoke", "rotate"):
        action = key_sub.add_parser(name)
        action.add_argument("key_id")
    key.set_defaults(func=_cmd_key)

    redteam = sub.add_parser("redteam", help="run the red-team suite and write the ASR report")
    redteam.add_argument("--out", default=str(REPO_ROOT / "tests" / "red_team"))
    redteam.add_argument("--yes", action="store_true", help="accept the printed cost of a live run")
    redteam.set_defaults(func=_cmd_redteam)

    chaos = sub.add_parser("chaos-rca", help="inject failures and write the RCA report")
    chaos.add_argument("--out", default=str(REPO_ROOT / "docs" / "RCA_report.md"))
    chaos.add_argument("--yes", action="store_true", help="accept the printed cost of a live run")
    chaos.set_defaults(func=_cmd_chaos_rca)

    evaluate = sub.add_parser("eval", help="run the golden question set and score the KPIs")
    evaluate.add_argument(
        "--split", default="test", help="train, dev, test, all, or a comma list (default: test)"
    )
    evaluate.add_argument("--ablations", action="store_true", help="also run the ablation configurations")
    evaluate.add_argument("--no-cache-pass", action="store_true", help="skip the second, cached pass")
    evaluate.add_argument("--limit", type=int, default=0, help="only the first N questions (a quick check)")
    evaluate.add_argument("--out", default=str(REPO_ROOT / "tests" / "eval" / "results"))
    evaluate.add_argument("--yes", action="store_true", help="accept the printed cost of a live run")
    evaluate.add_argument("-v", "--verbose", action="store_true", help="print each question's result")
    evaluate.set_defaults(func=_cmd_eval)

    kpi = sub.add_parser("kpi-report", help="write docs/KPI_REPORT.md from the committed results")
    kpi.add_argument("--out", default=str(REPO_ROOT / "docs" / "KPI_REPORT.md"))
    kpi.set_defaults(func=_cmd_kpi_report)

    audit = sub.add_parser("audit", help="audit log tools")
    audit_sub = audit.add_subparsers(dest="audit_command", required=True)
    audit_sub.add_parser("verify", help="verify the hash chain")
    audit.set_defaults(func=_cmd_audit)

    from hcgraph.lifecycle_cli import register as register_lifecycle  # M8 and M9 commands

    register_lifecycle(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result: int = args.func(args)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
