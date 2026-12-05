from __future__ import annotations

import json
import logging

import pytest
from hypothesis import given
from hypothesis import strategies as st

from hcgraph.logsetup import JsonFormatter, RedactionFilter, log, redact


@pytest.mark.parametrize(
    ("raw", "must_not_contain", "marker"),
    [
        ("key sk-ant-api03-AbCdEf0123456789xyz in header", "AbCdEf0123456789", "[REDACTED:api_key]"),
        ("X-API-Key: hcg_abcdefghijklmnopqrstuvwxyz012345", "abcdefghijklmnop", "[REDACTED:api_key]"),
        ("Authorization: Bearer abcdef0123456789abcdef", "abcdef0123456789abcdef", "[REDACTED:token]"),
        (
            "conn AccountKey=Zm9vYmFyYmF6cXV4==;Endpoint=x",  # gitleaks:allow
            "Zm9vYmFyYmF6cXV4",
            "AccountKey=[REDACTED]",
        ),
        ("contact jane.doe@example.org today", "jane.doe@example.org", "[REDACTED:email]"),
        ("SSN 123-45-6789 on file", "123-45-6789", "[REDACTED:ssn]"),
        ("Aadhaar 2345 6789 0123 given", "2345 6789 0123", "[REDACTED:aadhaar]"),
        ("ABHA 12-3456-7890-1234", "12-3456-7890-1234", "[REDACTED:abha]"),
        ("PAN ABCDE1234F", "ABCDE1234F", "[REDACTED:pan]"),
        ("MRN: 00482913 admitted", "00482913", "[REDACTED:mrn]"),
        ("call (415) 555-0134 now", "555-0134", "[REDACTED:phone]"),
        ("mobile +91 9876543210", "9876543210", "[REDACTED:phone]"),
    ],
)
def test_redacts_secrets_and_identifiers(raw: str, must_not_contain: str, marker: str) -> None:
    cleaned = redact(raw)
    assert must_not_contain not in cleaned
    assert marker in cleaned


def test_clinical_text_is_left_alone() -> None:
    text = "apixaban 2.5 mg twice daily if eGFR 15-29 mL/min; ICD-10 N18.3; CPT 80053; policy PA-ALPHA-017"
    assert redact(text) == text


@given(st.text(max_size=300))
def test_redaction_is_idempotent(text: str) -> None:
    once = redact(text)
    assert redact(once) == once


def test_json_log_line_is_valid_json_without_the_secret(caplog: pytest.LogCaptureFixture) -> None:
    logger = logging.getLogger("hcgraph.test")
    handler = logging.Handler()
    records: list[str] = []
    handler.emit = lambda record: records.append(JsonFormatter().format(record))  # type: ignore[method-assign]
    handler.addFilter(RedactionFilter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        log(
            logger,
            logging.INFO,
            "auth failed for sk-ant-api03-SECRETSECRETSECRET",
            email="a.b@example.com",
            count=3,
        )
    finally:
        logger.removeHandler(handler)
    payload = json.loads(records[0])
    assert payload["count"] == 3
    assert "SECRETSECRET" not in records[0] and "a.b@example.com" not in records[0]
    assert payload["email"] == "[REDACTED:email]"
