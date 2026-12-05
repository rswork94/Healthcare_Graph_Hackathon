"""Answer feedback and its triage queue.

``POST /feedback`` appends a ``created`` event; a curator's triage appends a
``triaged`` event. The log is append-only JSONL (``var/feedback/feedback.jsonl``), so
every decision keeps who made it and when. Lines written before M9 had no event or
ID: they read as ``created`` with an ID derived from their time and trace.

Comments are PHI-scrubbed before they are stored. A triaged negative becomes a
regression case (``hcgraph.improvement.regression``).
"""

from __future__ import annotations

import hashlib
import json
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hcgraph.schemas.lifecycle import FeedbackItem, FeedbackStatus


class FeedbackNotFoundError(KeyError):
    pass


@dataclass(frozen=True)
class Feedback:
    item: FeedbackItem
    hospital_tenant_id: str
    key_id: str
    note: str = ""
    regression_case: str | None = None


def _legacy_id(line: dict[str, Any]) -> str:
    seed = f"{line.get('at', '')}|{line.get('trace_id', '')}|{line.get('key_id', '')}"
    return "fb-" + hashlib.sha256(seed.encode()).hexdigest()[:12]


class FeedbackStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def _append(self, event: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock, self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")

    def add(self, *, trace_id: str, rating: int, comment: str, tenant: str, key_id: str) -> str:
        """Store new feedback (``comment`` must already be scrubbed); returns its ID."""
        feedback_id = f"fb-{uuid.uuid4().hex[:12]}"
        self._append(
            {
                "event": "created",
                "feedback_id": feedback_id,
                "at": datetime.now(UTC).isoformat(),
                "trace_id": trace_id,
                "rating": rating,
                "comment": comment,
                "hospital_tenant_id": tenant,
                "key_id": key_id,
            }
        )
        return feedback_id

    def triage(
        self, feedback_id: str, *, status: FeedbackStatus, note: str, by: str, regression_case: str | None
    ) -> None:
        self._append(
            {
                "event": "triaged",
                "feedback_id": feedback_id,
                "at": datetime.now(UTC).isoformat(),
                "status": status,
                "note": note,
                "by": by,
                "regression_case": regression_case,
            }
        )

    def all(self) -> list[Feedback]:
        """Every feedback item with its latest triage, oldest first."""
        if not self.path.exists():
            return []
        created: dict[str, dict[str, Any]] = {}
        triaged: dict[str, dict[str, Any]] = {}
        for raw in self.path.read_text(encoding="utf-8").splitlines():
            if not raw.strip():
                continue
            try:
                line = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if line.get("event", "created") == "created":
                created[line.get("feedback_id") or _legacy_id(line)] = line
            elif line.get("event") == "triaged":
                triaged[line["feedback_id"]] = line
        out: list[Feedback] = []
        for feedback_id, line in created.items():
            decision = triaged.get(feedback_id, {})
            item = FeedbackItem(
                feedback_id=feedback_id,
                trace_id=str(line.get("trace_id", "")),
                rating=int(line.get("rating", 0)),
                reason=str(line.get("comment", "")),
                status=decision.get("status", "new"),
                created_at=datetime.fromisoformat(line["at"]),
            )
            out.append(
                Feedback(
                    item=item,
                    hospital_tenant_id=str(line.get("hospital_tenant_id", "")),
                    key_id=str(line.get("key_id", "")),
                    note=str(decision.get("note", "")),
                    regression_case=decision.get("regression_case"),
                )
            )
        return out

    def get(self, feedback_id: str) -> Feedback:
        found = next((f for f in self.all() if f.item.feedback_id == feedback_id), None)
        if found is None:
            raise FeedbackNotFoundError(feedback_id)
        return found

    def visible(self, tenant: str | None) -> list[Feedback]:
        """Newest first; ``tenant=None`` sees every tenant (admin)."""
        items = [f for f in self.all() if tenant is None or f.hospital_tenant_id == tenant]
        return sorted(items, key=lambda f: f.item.created_at, reverse=True)
