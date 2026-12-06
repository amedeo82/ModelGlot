"""The retry helper re-runs only the jobs cancelled for lack of a runner."""

import subprocess
from pathlib import Path

import pytest

from scripts.ci_retry import ACQUISITION_MARKER, GitHub, Job, decide, parse_jobs
from tests.workflow_payload import read_workflow, read_workflow_run_triggers

ROOT = Path(__file__).resolve().parents[2]
ACQUISITION_ANNOTATION = (
    f"The job was {ACQUISITION_MARKER} even after multiple attempts"
)


def job(
    identifier: int, name: str, conclusion: str, runner_name: str | None = ""
) -> Job:
    return Job(identifier, name, conclusion, runner_name)


def test_retry_is_requested_when_a_shard_never_received_a_runner() -> None:
    jobs = [
        job(1, "pytest (Linux, shard 1/3)", "success", "GitHub Actions 1"),
        job(2, "pytest (macOS, shard 1/1)", "cancelled"),
        job(3, "pytest", "failure", "GitHub Actions 3"),
    ]
    decision = decide(jobs, {2: ACQUISITION_ANNOTATION})
    assert decision.retry is True
    assert decision.unassigned == (2,)


def test_job_without_a_runner_accepts_the_api_null_value() -> None:
    jobs = parse_jobs(
        [
            {
                "jobs": [
                    {
                        "id": 2,
                        "name": "pytest (macOS, shard 1/1)",
                        "conclusion": "cancelled",
                        "runner_name": None,
                    }
                ]
            }
        ]
    )
    assert jobs == [job(2, "pytest (macOS, shard 1/1)", "cancelled", None)]
    decision = decide(jobs, {2: ACQUISITION_ANNOTATION})
    assert decision.retry is True
    assert decision.unassigned == (2,)


def test_job_with_an_invalid_runner_name_is_rejected() -> None:
    with pytest.raises(ValueError, match="Invalid job record"):
        parse_jobs(
            [
                {
                    "jobs": [
                        {
                            "id": 2,
                            "name": "pytest (macOS, shard 1/1)",
                            "conclusion": "cancelled",
                            "runner_name": 7,
                        }
                    ]
                }
            ]
        )


def test_no_retry_without_an_acquisition_annotation() -> None:
    jobs = [job(2, "pytest (macOS, shard 1/1)", "cancelled")]
    decision = decide(jobs, {2: "The job was cancelled"})
    assert decision.retry is False
    assert decision.unassigned == ()


def test_a_started_job_is_never_treated_as_unassigned() -> None:
    jobs = [job(2, "pytest (macOS, shard 1/1)", "cancelled", "GitHub Actions 2")]
    decision = decide(jobs, {2: ACQUISITION_ANNOTATION})
    assert decision.retry is False


def test_a_genuine_failure_blocks_the_retry() -> None:
    jobs = [
        job(2, "pytest (macOS, shard 1/1)", "cancelled"),
        job(4, "ruff-check", "failure", "GitHub Actions 4"),
    ]
    decision = decide(jobs, {2: ACQUISITION_ANNOTATION})
    assert decision.retry is False
    assert "ruff-check" in decision.reason


def test_missing_annotations_are_treated_as_an_empty_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    github = GitHub("owner/repo")

    def missing(path: str, *args: str) -> bytes:
        raise subprocess.CalledProcessError(
            1, ["gh", "api"], stderr=b"gh: HTTP 404 Not Found"
        )

    monkeypatch.setattr(github, "api", missing)
    assert github.annotations(2) == ""


def test_unreadable_annotations_fail_instead_of_skipping_the_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    github = GitHub("owner/repo")

    def denied(path: str, *args: str) -> bytes:
        raise subprocess.CalledProcessError(
            1, ["gh", "api"], stderr=b"gh: HTTP 403 Forbidden"
        )

    monkeypatch.setattr(github, "api", denied)
    with pytest.raises(RuntimeError, match="annotations"):
        github.annotations(2)


def test_retry_workflow_reacts_to_completed_ci_runs_with_bounded_attempts() -> None:
    path = ROOT / ".github/workflows/ci-retry.yml"
    config = read_workflow(path)
    triggers = read_workflow_run_triggers(path)
    assert config["name"] == "CI retry"
    assert triggers["workflow_run"] == {"workflows": ["CI"], "types": ["completed"]}
    assert config["permissions"] == {
        "actions": "write",
        "checks": "read",
        "contents": "read",
    }
    job_config = config["jobs"]["retry-unassigned-jobs"]
    assert "run_attempt < 3" in job_config["if"]
    assert job_config["runs-on"] == "ubuntu-latest"
    assert job_config["timeout-minutes"] == 10
    checkout = next(
        step
        for step in job_config["steps"]
        if step.get("uses", "").startswith("actions/checkout@")
    )
    # The helper carries actions:write, so it must come from the trusted
    # default branch that owns this workflow, never from the PR head SHA.
    assert "ref" not in checkout.get("with", {})
    run = next(step["run"] for step in job_config["steps"] if "run" in step)
    assert "python -m scripts.ci_retry" in run
    assert "--run-id ${{ github.event.workflow_run.id }}" in run
