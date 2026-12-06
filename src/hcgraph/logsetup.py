"""JSON logging with a redaction filter so PHI and secrets never reach logs.

The filter is a last line of defence. Code should log IDs and hashes, not
content; the filter catches what slips through.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

# Order matters: more specific patterns first.
_REDACTIONS: tuple[tuple[re.Pattern[str], str], ...] = (
    # API keys and bearer tokens
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}"), "[REDACTED:api_key]"),
    (re.compile(r"sk-or-[A-Za-z0-9_\-]{8,}"), "[REDACTED:api_key]"),
    (re.compile(r"hcg_[A-Za-z0-9]{16,}"), "[REDACTED:api_key]"),
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{12,}"), "Bearer [REDACTED:token]"),
    (re.compile(r"(?i)(AccountKey|SharedAccessSignature|password|secret)=[^;\s\"']+"), r"\1=[REDACTED]"),
    # Identifiers (the full PHI scrubber lives in hcgraph.tools; this is the log-safe subset)
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[REDACTED:email]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED:ssn]"),
    (re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b"), "[REDACTED:aadhaar]"),
    (re.compile(r"\b\d{2}-\d{4}-\d{4}-\d{4}\b"), "[REDACTED:abha]"),
    (re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"), "[REDACTED:pan]"),
    (re.compile(r"(?i)\bMRN[:#\s-]*\d{5,}\b"), "[REDACTED:mrn]"),
    (re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s-]?)?\(?\d{3}\)?[\s-]\d{3}[\s-]\d{4}(?!\d)"), "[REDACTED:phone]"),
    (re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"), "[REDACTED:phone]"),
)


def redact(text: str) -> str:
    """Replace secrets and direct identifiers in ``text``."""
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def _redact_value(value: Any) -> Any:
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {k: _redact_value(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_redact_value(v) for v in value]
    return value


class RedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = None
        extra = getattr(record, "fields", None)
        if isinstance(extra, dict):
            record.fields = _redact_value(extra)
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            payload.update(fields)
        if record.exc_info:
            payload["exc"] = redact(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO", json_output: bool = True) -> None:
    """Install one handler on the root logger. Safe to call more than once."""
    root = logging.getLogger()
    for handler in list(root.handlers):
        if getattr(handler, "_hcgraph", False):
            root.removeHandler(handler)
    handler = logging.StreamHandler()
    handler._hcgraph = True  # type: ignore[attr-defined]
    handler.addFilter(RedactionFilter())
    handler.setFormatter(
        JsonFormatter()
        if json_output
        else logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    )
    root.addHandler(handler)
    root.setLevel(level.upper())


def log(logger: logging.Logger, level: int, msg: str, **fields: Any) -> None:
    """Structured log call: ``log(logger, logging.INFO, "ingest done", docs=28)``."""
    logger.log(level, msg, extra={"fields": fields})
