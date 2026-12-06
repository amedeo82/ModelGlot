"""Re-run CI jobs that GitHub cancelled because no hosted runner was assigned.

GitHub gives up on a queued hosted job after several acquisition attempts and
cancels it. The cancellation carries a "not acquired by Runner of type hosted"
annotation and happens independently of the job timeout, so the only remedy is
to run the job again. This helper detects that situation and requests a re-run
of the failed jobs of the CI run.
"""

import argparse
import json
import os
import re
import subprocess
from dataclasses import dataclass
from typing import Protocol, cast

ACQUISITION_MARKER = "not acquired by Runner of type hosted"
DOWNSTREAM_JOBS = frozenset({"pytest", "playwright", "Collect test timings"})
FAILED_CONCLUSIONS = frozenset({"failure", "cancelled"})


class _BinaryProcessFailure(Protocol):
    stderr: bytes | None


@dataclass(frozen=True)
class Job:
    id: int
    name: str
    conclusion: str
    runner_name: str | None


@dataclass(frozen=True)
class Decision:
    retry: bool
    reason: str
    unassigned: tuple[int, ...]


def load_json(raw: bytes) -> object:
    return json.loads(raw)


def parse_jobs(payload: object) -> list[Job]:
    if not isinstance(payload, list):
        raise ValueError("Expected a list of job pages")
    jobs: list[Job] = []
    for page in payload:
        if not isinstance(page, dict):
            raise ValueError("Expected a job page")
        entries = page.get("jobs")
        if not isinstance(entries, list):
            raise ValueError("Expected a job list")
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError("Expected a job")
            identifier = entry.get("id")
            name = entry.get("name")
            conclusion = entry.get("conclusion")
            runner_name = entry.get("runner_name")
            if (
                type(identifier) is not int
                or not isinstance(name, str)
                or not isinstance(conclusion, str)
                or (runner_name is not None and not isinstance(runner_name, str))
            ):
                raise ValueError("Invalid job record")
            jobs.append(Job(identifier, name, conclusion, runner_name))
    return jobs


def decide(jobs: list[Job], messages: dict[int, str]) -> Decision:
    failed = [job for job in jobs if job.conclusion in FAILED_CONCLUSIONS]
    unassigned = [
        job
        for job in failed
        if not job.runner_name and ACQUISITION_MARKER in messages.get(job.id, "")
    ]
    if not unassigned:
        return Decision(False, "No job was cancelled for lack of a runner", ())
    unassigned_ids = {job.id for job in unassigned}
    genuine = [
        job
        for job in failed
        if job.id not in unassigned_ids and job.name not in DOWNSTREAM_JOBS
    ]
    if genuine:
        names = ", ".join(sorted(job.name for job in genuine))
        return Decision(
            False,
            f"Other jobs failed: {names}",
            tuple(job.id for job in unassigned),
        )
    return Decision(
        True,
        "Re-running the jobs cancelled for lack of a runner",
        tuple(job.id for job in unassigned),
    )


class GitHub:
    def __init__(self, repository: str):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise ValueError("Expected owner/repository")
        self.repository = repository

    def api(self, path: str, *args: str) -> bytes:
        return subprocess.run(
            ["gh", "api", path, *args],
            check=True,
            capture_output=True,
            timeout=60,
        ).stdout

    def jobs(self, run_id: int) -> list[Job]:
        return parse_jobs(
            load_json(
                self.api(
                    f"repos/{self.repository}/actions/runs/{run_id}/jobs?per_page=100",
                    "--paginate",
                    "--slurp",
                )
            )
        )

    def annotations(self, job_id: int) -> str:
        try:
            payload = load_json(
                self.api(f"repos/{self.repository}/check-runs/{job_id}/annotations")
            )
        except subprocess.CalledProcessError as error:
            stderr = cast(_BinaryProcessFailure, error).stderr or b""
            text = stderr.decode("utf-8", "replace")
            if "HTTP 404" in text:
                return ""
            raise RuntimeError(
                f"Could not read the annotations of check run {job_id}"
            ) from error
        if not isinstance(payload, list):
            raise ValueError("Expected an annotation list")
        messages = []
        for entry in payload:
            if not isinstance(entry, dict):
                raise ValueError("Expected an annotation")
            message = entry.get("message")
            if not isinstance(message, str):
                raise ValueError("Invalid annotation")
            messages.append(message)
        return "\n".join(messages)

    def rerun_failed(self, run_id: int) -> None:
        self.api(
            f"repos/{self.repository}/actions/runs/{run_id}/rerun-failed-jobs",
            "--method",
            "POST",
        )


class _Arguments(argparse.Namespace):
    run_id: int


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", type=int, required=True)
    arguments = _Arguments()
    parser.parse_args(namespace=arguments)
    github = GitHub(os.environ["GITHUB_REPOSITORY"])
    jobs = github.jobs(arguments.run_id)
    messages = {
        job.id: github.annotations(job.id)
        for job in jobs
        if job.conclusion in FAILED_CONCLUSIONS
    }
    decision = decide(jobs, messages)
    print(decision.reason)
    if not decision.retry:
        return
    github.rerun_failed(arguments.run_id)
    print(f"Re-run requested for jobs {', '.join(map(str, decision.unassigned))}")


if __name__ == "__main__":
    main()
