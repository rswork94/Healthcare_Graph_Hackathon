"""M11 operations files: Prometheus config, alert rules, Grafana dashboard, runbooks, SBOM.

promtool is not a dependency, so the structure is checked here: every alert has
an expression, a severity and a runbook that exists; every metric a rule or a
panel uses is one the service emits (checked against a live ``/metrics`` in
``tests/integration/test_api_hardening.py``).
"""

from __future__ import annotations

import json
import re
from typing import Any

import yaml

from hcgraph.config import REPO_ROOT

OPS = REPO_ROOT / "ops"
RUNBOOKS = REPO_ROOT / "docs" / "runbooks"
METRIC = re.compile(r"\bhcgraph_[a-z0-9_]+")


def alert_rules() -> list[dict[str, Any]]:
    data = yaml.safe_load((OPS / "alert_rules.yml").read_text(encoding="utf-8"))
    return [rule for group in data["groups"] for rule in group["rules"]]


def referenced_metrics() -> set[str]:
    text = (OPS / "alert_rules.yml").read_text(encoding="utf-8")
    text += (OPS / "grafana" / "dashboard.json").read_text(encoding="utf-8")
    return set(METRIC.findall(text))


def test_prometheus_config_scrapes_the_api_and_loads_the_rules() -> None:
    config = yaml.safe_load((OPS / "prometheus.yml").read_text(encoding="utf-8"))
    assert config["rule_files"] == ["alert_rules.yml"]
    (job,) = config["scrape_configs"]
    assert job["metrics_path"] == "/metrics"
    assert job["static_configs"][0]["targets"] == ["127.0.0.1:8100"]


def test_every_alert_has_an_expression_a_severity_and_an_existing_runbook() -> None:
    rules = alert_rules()
    names = [r["alert"] for r in rules]
    assert len(names) == len(set(names)) >= 15
    for rule in rules:
        assert METRIC.search(rule["expr"]) or "up{" in rule["expr"], rule["alert"]
        assert rule["labels"]["severity"] in {"page", "ticket", "info"}, rule["alert"]
        runbook = REPO_ROOT / rule["annotations"]["runbook"]
        assert runbook.is_file(), f"{rule['alert']}: {runbook} is missing"
        assert rule["annotations"]["summary"].strip()


def test_one_runbook_per_sre_alert_type_and_the_index_links_them_all() -> None:
    from hcgraph.schemas import AlertType

    for alert_type in AlertType:
        assert (RUNBOOKS / f"{alert_type.value}.md").is_file(), alert_type
    index = (RUNBOOKS / "README.md").read_text(encoding="utf-8")
    for page in RUNBOOKS.glob("*.md"):
        if page.name != "README.md":
            assert f"({page.name})" in index, f"{page.name} is not linked from the runbook index"
    for page in RUNBOOKS.glob("*.md"):
        text = page.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([a-z_]+\.md)\)", text):
            assert (RUNBOOKS / target).is_file(), f"{page.name} links to missing {target}"


def test_grafana_dashboard_is_valid_and_only_uses_emitted_metric_names() -> None:
    dashboard = json.loads((OPS / "grafana" / "dashboard.json").read_text(encoding="utf-8"))
    panels = dashboard["panels"]
    assert dashboard["uid"] and dashboard["title"] and len(panels) >= 20
    ids = [p["id"] for p in panels]
    assert len(ids) == len(set(ids))
    for panel in panels:
        if panel["type"] == "row":
            continue
        assert panel["targets"], panel["title"]
        for target in panel["targets"]:
            assert METRIC.search(target["expr"]), panel["title"]
    assert referenced_metrics(), "the files reference hcgraph metrics"


def test_sbom_is_cyclonedx_and_lists_the_runtime_dependencies() -> None:
    sbom = json.loads((REPO_ROOT / "sbom" / "hcgraph.cdx.json").read_text(encoding="utf-8"))
    assert sbom["bomFormat"] == "CycloneDX" and sbom["specVersion"].startswith("1.")
    names = {c["name"] for c in sbom["components"]}
    assert {"fastapi", "langgraph", "anthropic", "opentelemetry-sdk"} <= names
    assert "pytest" not in names, "dev tools are not shipped"


def test_backup_drill_report_if_present_passed() -> None:
    report_path = REPO_ROOT / "docs" / "backup_drill.json"
    if not report_path.exists():
        return
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["passed"] and report["rto"]["measured_s"] <= report["rto"]["target_s"]


def test_runbook_paths_in_alert_rules_are_relative_to_the_repo() -> None:
    for rule in alert_rules():
        assert rule["annotations"]["runbook"].startswith("docs/runbooks/")
