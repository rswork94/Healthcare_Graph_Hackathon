from __future__ import annotations

import itertools
import json
from pathlib import Path

from hcgraph.audit import GENESIS_HASH, AuditLog


def _filled(path: Path, n: int = 5) -> AuditLog:
    log = AuditLog(path)
    for i in range(n):
        log.append(
            actor=f"key_{i}", action="query.answered", target=f"trace-{i}", hospital_tenant_id="hosp_alpha"
        )
    return log


def test_chain_links_and_verifies(tmp_path: Path) -> None:
    log = _filled(tmp_path / "audit.jsonl")
    entries = list(log.entries())
    assert entries[0].prev_hash == GENESIS_HASH
    assert all(b.prev_hash == a.entry_hash for a, b in itertools.pairwise(entries))
    result = log.verify()
    assert result.ok and result.entries == 5


def test_chain_continues_across_restarts(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"
    _filled(path, 3)
    reopened = AuditLog(path)
    entry = reopened.append(actor="system", action="config.changed")
    assert entry.seq == 4
    assert reopened.verify().ok


def _rewrite(path: Path, mutate: object) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(mutate(lines)) + "\n", encoding="utf-8")  # type: ignore[operator]


def test_editing_an_entry_is_detected(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"
    log = _filled(path)

    def edit(lines: list[str]) -> list[str]:
        doc = json.loads(lines[2])
        doc["actor"] = "someone_else"
        lines[2] = json.dumps(doc)
        return lines

    _rewrite(path, edit)
    result = log.verify()
    assert not result.ok and result.broken_at == 3 and result.reason == "entry was modified"


def test_deleting_an_entry_is_detected(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"
    log = _filled(path)
    _rewrite(path, lambda lines: lines[:1] + lines[2:])
    result = log.verify()
    assert not result.ok and result.broken_at == 3


def test_reordering_is_detected(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"
    log = _filled(path)
    _rewrite(path, lambda lines: [lines[1], lines[0], *lines[2:]])
    assert not log.verify().ok


def test_empty_log_is_valid(tmp_path: Path) -> None:
    result = AuditLog(tmp_path / "none.jsonl").verify()
    assert result.ok and result.entries == 0
