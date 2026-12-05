"""把验收标准里能机械核对的部分变成断言：workflow 本身也是被测对象。"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "backend-ci.yml"
USES_SHA_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}$")


@pytest.fixture(scope="module")
def raw() -> str:
    assert WORKFLOW_PATH.is_file(), f"缺少流水线文件 {WORKFLOW_PATH}"
    return WORKFLOW_PATH.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def workflow(raw: str) -> dict:
    data = yaml.safe_load(raw)
    assert isinstance(data, dict)
    return data


def _triggers(workflow: dict) -> dict:
    # PyYAML 按 YAML 1.1 会把裸 on 解析成布尔 True
    value = workflow.get("on", workflow.get(True))
    assert isinstance(value, dict), "on 触发段缺失"
    return value


def _steps(workflow: dict, job: str) -> list[dict]:
    return workflow["jobs"][job].get("steps", [])


def _all_steps(workflow: dict) -> list[dict]:
    return [step for job in workflow["jobs"].values() for step in job.get("steps", [])]


def _find_step(workflow: dict, job: str, needle: str) -> dict:
    for step in _steps(workflow, job):
        if needle in (step.get("name") or "") or needle in (step.get("uses") or ""):
            return step
    raise AssertionError(f"{job} 作业里找不到步骤 {needle}")


def test_triggers_cover_pr_and_push_to_main(workflow: dict) -> None:
    triggers = _triggers(workflow)
    assert "pull_request" in triggers
    assert triggers["push"]["branches"] == ["main"]


def test_paths_filter_covers_backend_and_workflow(workflow: dict) -> None:
    triggers = _triggers(workflow)
    assert "backend/**" in triggers["pull_request"]["paths"]
    assert "backend/**" in triggers["push"]["paths"]
    assert ".github/workflows/backend-ci.yml" in triggers["pull_request"]["paths"]


def test_permissions_are_contents_read_only(workflow: dict) -> None:
    assert workflow["permissions"] == {"contents": "read"}


def test_concurrency_cancels_in_progress_runs(workflow: dict) -> None:
    concurrency = workflow["concurrency"]
    assert concurrency["cancel-in-progress"] is True
    assert "github.ref" in concurrency["group"]


def test_every_action_is_pinned_to_full_sha(workflow: dict) -> None:
    uses = [step["uses"] for step in _all_steps(workflow) if "uses" in step]
    assert len(uses) >= 3
    for value in uses:
        assert USES_SHA_RE.match(value), f"第三方 action 未固定到 40 位 SHA：{value}"
        assert not re.search(r"@(v\d+|latest|main|master)$", value)


def test_python_version_is_311(workflow: dict) -> None:
    assert workflow["env"]["PYTHON_VERSION"] == "3.11"
    setup_steps = [s for s in _all_steps(workflow) if "setup-python" in (s.get("uses") or "")]
    assert len(setup_steps) == 2
    for step in setup_steps:
        assert step["with"]["python-version"] == "${{ env.PYTHON_VERSION }}"


def test_lint_job_runs_ruff_check_and_format(workflow: dict) -> None:
    assert "lint" in workflow["jobs"]
    runs = " ".join(step.get("run", "") for step in _steps(workflow, "lint"))
    assert "ruff check backend" in runs
    assert "ruff format --check backend" in runs


def test_pip_cache_is_keyed_on_requirements(workflow: dict) -> None:
    setup_steps = [s for s in _all_steps(workflow) if "setup-python" in (s.get("uses") or "")]
    for step in setup_steps:
        assert step["with"]["cache"] == "pip"
        assert "backend/requirements*.txt" in step["with"]["cache-dependency-path"]


def test_services_use_pgvector_and_redis_with_health_checks(workflow: dict) -> None:
    services = workflow["jobs"]["test"]["services"]
    assert services["postgres"]["image"] == "pgvector/pgvector:pg16"
    assert services["redis"]["image"] == "redis:7"
    assert "--health-cmd" in services["postgres"]["options"]
    assert "pg_isready" in services["postgres"]["options"]
    assert "--health-cmd" in services["redis"]["options"]
    assert "redis-cli ping" in services["redis"]["options"]
    assert services["postgres"]["ports"] == ["5432:5432"]
    assert services["redis"]["ports"] == ["6379:6379"]


def test_workflow_env_declares_ci_variables(workflow: dict) -> None:
    env = workflow["env"]
    assert env["APP_ENV"] == "ci"
    assert env["DATABASE_URL"].startswith("postgresql+psycopg://")
    assert env["REDIS_URL"].startswith("redis://")
    assert env["COV_MIN"] == "80"


def test_alembic_runs_before_pytest(workflow: dict) -> None:
    names = [step.get("name") or step.get("uses", "") for step in _steps(workflow, "test")]
    alembic_index = next(i for i, n in enumerate(names) if "Alembic" in n)
    pytest_index = next(i for i, n in enumerate(names) if "pytest" in n.lower())
    assert alembic_index < pytest_index


def test_pytest_command_matches_contract(workflow: dict) -> None:
    step = _find_step(workflow, "test", "Run pytest")
    run = step["run"]
    for token in ("pytest -q", "--cov=app", "--cov-report=xml", "--junitxml=report.xml"):
        assert token in run, f"pytest 命令缺少 {token}"
    assert step["working-directory"] == "backend"


def test_coverage_gate_reads_cov_min(workflow: dict) -> None:
    gate = next(
        step for step in _steps(workflow, "test") if "check_coverage.py" in (step.get("run") or "")
    )
    assert "coverage.xml" in gate["run"]
    assert workflow["env"]["COV_MIN"] == "80"


def test_reports_uploaded_with_14_day_retention(workflow: dict) -> None:
    upload = next(
        step for step in _steps(workflow, "test") if "upload-artifact" in (step.get("uses") or "")
    )
    assert upload["if"] == "always()"
    assert upload["with"]["retention-days"] == 14
    paths = upload["with"]["path"]
    assert "backend/coverage.xml" in paths
    assert "backend/report.xml" in paths


def test_no_pr_target_or_secrets_usage(raw: str, workflow: dict) -> None:
    assert "pull_request_target" not in raw
    assert "secrets." not in raw
    assert set(workflow["jobs"]) == {"lint", "test"}
