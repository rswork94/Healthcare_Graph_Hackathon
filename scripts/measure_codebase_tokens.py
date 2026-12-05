"""Measure what the codebase indexes save an assistant: tokens read to answer five code questions.

Two ways to find the answer to each question:

* **Without an index**: grep ``src/`` for the words in the question and read every matching file
  whole, which is what an assistant does when it has nothing better.
* **Knowing the file**: read only the file that holds the answer, whole (the best an
  assistant can do without an index, and only if it already knows where to look).
* **With the indexes**: read the module's entry in ``docs/CODEBASE_MAP.md``, run
  ``graphify explain`` on the symbol, then read only that symbol's definition (the graph gives
  the file and line).

Both are counted with the tokenizer the project uses for its own budgets (tiktoken). The script
checks that the definition it reads actually contains the answer, so the saving is not bought
by reading the wrong thing. It calls no model and costs nothing.

    uv run python scripts/measure_codebase_tokens.py          # prints a Markdown table
    uv run python scripts/measure_codebase_tokens.py --json   # machine-readable
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from hcgraph.llm.tokens import count_tokens  # noqa: E402


@dataclass(frozen=True)
class Question:
    text: str
    grep: tuple[str, ...]  # what an assistant without an index would search for
    node_id: str  # the graphify node that answers it
    answer_marker: str  # a string the definition must contain for the answer to be there


QUESTIONS = (
    Question(
        "How does the query graph decide to widen the hop radius?",
        ("hop_radius", "max_hops"),
        "src_hcgraph_graph_query_graph_build_query_graph_sufficiency_check",
        "BRIDGE_REFERENCE",
    ),
    Question(
        "When is a sentence in an answer counted as unsupported?",
        ("citation", "faithfulness"),
        "src_hcgraph_tools_citation_verifier_verify_answer",
        "not in the cited evidence",
    ),
    Question(
        "Which fields record the token savings of a query?",
        ("baseline", "token"),
        "src_hcgraph_schemas_trace_tokenaccounting",
        "baseline_context",
    ),
    Question(
        "Which demo keys does the API issue, and with which roles?",
        ("demo", "api key"),
        "src_hcgraph_api_app_issue_demo_keys",
        "Role.VIEWER",
    ),
    Question(
        "How does an MCP tool call get its tenant without the model setting it?",
        ("tenant", "mcp"),
        "src_hcgraph_mcp_servers_hub_mcphub",
        "tenant",
    ),
)


def _grep_files(terms: tuple[str, ...]) -> list[Path]:
    pattern = re.compile("|".join(re.escape(t) for t in terms), re.IGNORECASE)
    return sorted(p for p in (REPO / "src").rglob("*.py") if pattern.search(p.read_text(encoding="utf-8")))


def _node(graph: dict[str, object], node_id: str) -> dict[str, str]:
    for node in graph["nodes"]:  # type: ignore[attr-defined]
        if node["id"] == node_id:
            return node  # type: ignore[no-any-return]
    raise SystemExit(f"{node_id}: not in graphify-out/graph.json; run `make graph`")


def _definition(path: Path, line: int) -> str:
    source = path.read_text(encoding="utf-8")
    for item in ast.walk(ast.parse(source)):
        if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) and item.lineno == line:
            lines = source.splitlines()
            start = min([d.lineno for d in item.decorator_list] + [item.lineno]) - 1
            return "\n".join(lines[start : item.end_lineno])
    raise SystemExit(f"{path}:{line}: no definition starts there; the graph is stale (`make graph`)")


def _map_entry(module_path: str) -> str:
    text = (REPO / "docs" / "CODEBASE_MAP.md").read_text(encoding="utf-8")
    match = re.search(rf"^## `[^`]+` \({re.escape(module_path)},.*?(?=^## |\Z)", text, re.M | re.S)
    return match.group(0) if match else ""


def measure() -> list[dict[str, object]]:
    graph = json.loads((REPO / "graphify-out" / "graph.json").read_text(encoding="utf-8"))
    rows: list[dict[str, object]] = []
    for q in QUESTIONS:
        files = _grep_files(q.grep)
        without = sum(count_tokens(p.read_text(encoding="utf-8")) for p in files)
        node = _node(graph, q.node_id)
        explained = subprocess.run(
            ["graphify", "explain", node["label"], "--graph", str(REPO / "graphify-out" / "graph.json")],
            capture_output=True,
            text=True,
            check=False,
            cwd=REPO,
        ).stdout
        definition = _definition(REPO / node["source_file"], int(node["source_location"].lstrip("L")))
        if q.answer_marker not in definition:
            raise SystemExit(f"{q.text!r}: the definition read does not contain the answer")
        with_index = (
            count_tokens(_map_entry(node["source_file"])) + count_tokens(explained) + count_tokens(definition)
        )
        right_file = count_tokens((REPO / node["source_file"]).read_text(encoding="utf-8"))
        rows.append(
            {
                "question": q.text,
                "files_read_without_index": len(files),
                "tokens_without_index": without,
                "tokens_right_file_whole": right_file,
                "tokens_with_index": with_index,
                "saving": round(1 - with_index / without, 4) if without else None,
                "saving_vs_right_file": round(1 - with_index / right_file, 4),
            }
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    rows = measure()
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    total_without = sum(int(r["tokens_without_index"]) for r in rows)  # type: ignore[call-overload]
    total_with = sum(int(r["tokens_with_index"]) for r in rows)  # type: ignore[call-overload]
    total_right = sum(int(r["tokens_right_file_whole"]) for r in rows)  # type: ignore[call-overload]
    print(
        "| Question | Files grep finds | Grep and read them all | Read the right file whole | "
        "With the indexes | Saving vs grep | Saving vs right file |"
    )
    print("|---|---|---|---|---|---|---|")
    for r in rows:
        print(
            f"| {r['question']} | {r['files_read_without_index']} | {r['tokens_without_index']:,} | "
            f"{r['tokens_right_file_whole']:,} | {r['tokens_with_index']:,} | "
            f"{float(r['saving']):.1%} | {float(r['saving_vs_right_file']):.1%} |"  # type: ignore[arg-type]
        )
    print(
        f"| **All five** | | **{total_without:,}** | **{total_right:,}** | **{total_with:,}** | "
        f"**{1 - total_with / total_without:.1%}** | **{1 - total_with / total_right:.1%}** |"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
