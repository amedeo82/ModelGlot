"""Workflow events, checkout identity and publishing privileges are contracts."""

import shlex
from pathlib import Path

import pytest

from scripts.ci_shards import RUNNERS
from tests.scripts.test_version_policy import commit, git, write
from tests.workflow_payload import (
    Workflow,
    read_action,
    read_workflow,
    read_workflow_triggers,
)

ROOT = Path(__file__).resolve().parents[2]


def load(name: str) -> Workflow:
    return read_workflow(ROOT / ".github/workflows" / name)


def test_post_merge_serializes_and_limits_publish_permissions() -> None:
    config = load("post-merge.yml")
    workflow_text = (ROOT / ".github/workflows/post-merge.yml").read_text(
        encoding="utf-8"
    )
    assert "bootstrap_version:" in workflow_text
    assert "Initial ModelGlot version (7.0.0, major releases only)" in workflow_text
    assert config["concurrency"] == {
        "group": "${{ github.workflow }}-${{ github.ref }}",
        "cancel-in-progress": False,
        "queue": "max",
    }
    assert set(config["jobs"]) == {
        "release-intent",
        "warm-dependency-cache",
        "publish",
    }
    intent = config["jobs"]["release-intent"]
    assert intent["permissions"] == {"contents": "read"}
    assert intent["outputs"]["release"] == "${{ steps.intent.outputs.release }}"
    assert (
        intent["outputs"]["requires_app"] == "${{ steps.intent.outputs.requires_app }}"
    )
    intent_step = next(
        step
        for step in intent["steps"]
        if step.get("name") == "Check merged release intent"
    )
    assert "--preflight" in intent_step["run"]
    assert "jq -r" in intent_step["run"]
    assert "requires_app" in intent_step["run"]
    assert "MODELGLOT_RELEASE_APP_ID" not in intent_step["env"]
    token_step = next(
        step
        for step in intent["steps"]
        if step.get("name") == "Verify release token requirements"
    )
    assert (
        token_step["env"]["REQUIRES_APP"] == "${{ steps.intent.outputs.requires_app }}"
    )
    assert token_step["env"]["RELEASE_APP_ID"] == "${{ vars.MODELGLOT_RELEASE_APP_ID }}"
    assert (
        'if [ "$REQUIRES_APP" = "true" ] && [ -z "$RELEASE_APP_ID" ]'
        in (token_step["run"])
    )
    cache = config["jobs"]["warm-dependency-cache"]
    matrix = cache["strategy"]["matrix"]
    assert isinstance(matrix, dict)
    assert {e["os"] for e in matrix["include"]} == {
        "Linux",
        "Windows",
        "macOS",
    }
    publish = config["jobs"]["publish"]
    assert publish["runs-on"] == "macos-15-intel"
    assert {e["runner"] for e in matrix["include"]} == set(RUNNERS.values())
    setup = next(
        step
        for step in publish["steps"]
        if step.get("uses") == "./.github/actions/ci-environment"
    )
    assert setup["with"]["runner-label"] == publish["runs-on"]
    assert publish["needs"] == "release-intent"
    assert "needs.release-intent.outputs.release == 'true'" in publish["if"]
    assert publish["environment"] == "pypi"
    assert publish["permissions"] == {"contents": "write", "id-token": "write"}
    assert "workflows" not in publish["permissions"]
    assert cache["permissions"] == {"contents": "read"}
    for job in (intent, cache):
        assert job["if"] == "github.ref == 'refs/heads/main'"
    for job in (intent, cache, publish):
        checkout = next(
            s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout@")
        )
        assert checkout["with"]["ref"] == "${{ github.sha }}"
        assert checkout["with"]["fetch-depth"] == 0
    app_token = next(
        step
        for step in publish["steps"]
        if step.get("name") == "Create release app token"
    )
    assert app_token["uses"] == (
        "actions/create-github-app-token@f418cff399f7aef4c2f0ad47e25ca7a6abbdd6fc"
    )
    assert app_token["if"] == "needs.release-intent.outputs.requires_app == 'true'"
    checkout = next(
        step
        for step in publish["steps"]
        if step.get("uses", "").startswith("actions/checkout@")
    )
    assert checkout["with"]["token"] == (
        "${{ steps.release-token.outputs.token || github.token }}"
    )
    step = next(s for s in publish["steps"] if s.get("name") == "Publish release")
    assert step["env"]["GH_TOKEN"] == (
        "${{ steps.release-token.outputs.token || github.token }}"
    )
    assert step["env"]["RELEASE_COMMIT"] == "${{ inputs.release_commit || github.sha }}"
    assert step["env"]["BOOTSTRAP_VERSION"] == "${{ inputs.bootstrap_version }}"
    assert "-m scripts.publish_release" in step["run"]
    assert 'if [ -n "$BOOTSTRAP_VERSION" ]' in step["run"]
    assert '--bootstrap-version "$BOOTSTRAP_VERSION"' in step["run"]


def test_title_edits_only_trigger_the_separate_required_check() -> None:
    policy = load("version-policy.yml")
    tests = load("tests.yml")
    policy_events = read_workflow_triggers(
        ROOT / ".github/workflows/version-policy.yml"
    )
    tests_events = read_workflow_triggers(ROOT / ".github/workflows/tests.yml")
    assert set(policy_events) == {"pull_request"}
    pull_request = policy_events["pull_request"]
    assert pull_request is not None
    assert set(pull_request["types"]) == {
        "opened",
        "synchronize",
        "reopened",
        "edited",
        "ready_for_review",
    }
    assert tests_events["pull_request"] is None
    assert policy["concurrency"]["group"] != tests["concurrency"]["group"]
    assert "version-policy" not in tests["jobs"]
    job = policy["jobs"]["version-policy"]
    assert job["name"] == "Version policy"
    assert job["permissions"] == {"contents": "read", "pull-requests": "read"}
    checkout = next(
        s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout@")
    )
    assert checkout["with"]["ref"] == "${{ github.event.pull_request.head.sha }}"
    assert checkout["with"]["fetch-depth"] == 0
    current = next(
        s for s in job["steps"] if s.get("name") == "Read current pull request"
    )
    assert 'gh api "repos/$PR_REPOSITORY/pulls/$PR_NUMBER"' in current["run"]
    assert "refs/pull/$PR_NUMBER/merge" in current["run"]
    check = next(s for s in job["steps"] if s.get("name") == "Check version policy")
    assert "--pr-json" in check["run"]
    assert "--merge-commit" in check["run"]
    assert "title" not in check["env"]


def test_all_project_setup_jobs_have_history_and_fetch_canonical_tags() -> None:
    for filename in ("tests.yml", "version-policy.yml", "post-merge.yml"):
        for job in load(filename)["jobs"].values():
            if any(
                s.get("uses") == "./.github/actions/ci-environment"
                for s in job["steps"]
            ):
                checkout = next(
                    s
                    for s in job["steps"]
                    if s.get("uses", "").startswith("actions/checkout@")
                )
                assert checkout["with"]["fetch-depth"] == 0
    setup = read_action(ROOT / ".github/actions/ci-environment/action.yml")
    fetch = setup["runs"]["steps"][0]
    assert fetch["env"]["CI_REPOSITORY"] == "${{ github.repository }}"


def test_ci_checks_out_the_event_merge_commit_from_the_base_repository() -> None:
    config = load("tests.yml")
    assert set(read_workflow_triggers(ROOT / ".github/workflows/tests.yml")) == {
        "pull_request"
    }
    checkouts = [
        step["with"]
        for job in config["jobs"].values()
        for step in job["steps"]
        if step.get("uses", "").startswith("actions/checkout@")
    ]
    assert checkouts
    for checkout in checkouts:
        assert checkout["ref"] == "${{ github.sha }}"
        assert checkout.get("repository", "${{ github.repository }}") == (
            "${{ github.repository }}"
        )


@pytest.mark.parametrize("conflicting_tag", [False, True])
def test_ci_tag_fetch_uses_only_canonical_tags(
    tmp_path: Path, conflicting_tag: bool
) -> None:
    upstream = tmp_path / "upstream.git"
    upstream.mkdir()
    git(upstream, "init", "-b", "main")
    write(upstream, "file", "release")
    released = commit(upstream)
    git(upstream, "tag", "-a", "v1.2.3", "-m", "release")
    checkout = tmp_path / "fork"
    git(tmp_path, "clone", str(upstream), str(checkout))
    write(checkout, "file", "pull request")
    head = commit(checkout)
    git(checkout, "tag", "v99.0.0")
    if conflicting_tag:
        git(checkout, "tag", "-f", "v1.2.3")
    write(upstream, "file", "new release")
    latest = commit(upstream)
    git(upstream, "tag", "v1.2.4")

    setup = read_action(ROOT / ".github/actions/ci-environment/action.yml")
    command = shlex.split(setup["runs"]["steps"][0]["run"])
    command = [
        arg.replace("$CI_SERVER/$CI_REPOSITORY.git", upstream.as_posix())
        for arg in command
    ]
    assert command[0] == "git"
    for _ in range(2):
        git(checkout, *command[1:])
        assert git(checkout, "tag", "--list").splitlines() == ["v1.2.3", "v1.2.4"]
        assert git(checkout, "rev-parse", "v1.2.3^{}") == released
        assert git(checkout, "rev-parse", "v1.2.4") == latest
        assert git(checkout, "rev-parse", "HEAD") == head
        assert git(checkout, "status", "--porcelain") == ""
