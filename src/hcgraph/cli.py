"""The ``hcgraph`` command.

Commands: version, serve, openapi, key (create | list | revoke | rotate),
audit verify, ingest, warmup. Query, eval, redteam, sweep, graph and tenant
commands are added by their milestones.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from hcgraph import __version__
from hcgraph.config import REPO_ROOT, get_settings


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

    audit = sub.add_parser("audit", help="audit log tools")
    audit_sub = audit.add_subparsers(dest="audit_command", required=True)
    audit_sub.add_parser("verify", help="verify the hash chain")
    audit.set_defaults(func=_cmd_audit)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result: int = args.func(args)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
