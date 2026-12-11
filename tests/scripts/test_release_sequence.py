"""The documented historical release sequence matches the repository history."""

import re
from pathlib import Path

from scripts.check_version_policy import next_version, release_kind
from tests.scripts.test_version_policy import git

ROOT = Path(__file__).resolve().parents[2]

SEQUENCE = (
    ("a8fa836e344e35e697c6114872c59b6bcccf181d", "major", "7.0.0"),
    ("62cd58fe90468ac4f7712d70661fd6ecba59d51c", "patch", "7.0.1"),
    ("553c3a10e63acda1ee1cd647d7bbe7b534653bc7", "patch", "7.0.2"),
    ("3186b8d10526cbcf61ef90dfe380fd4a2ce70bb0", "minor", "7.1.0"),
    ("893d1cc85deb5219917dba6af20452f2fd9a525c", "minor", "7.2.0"),
    ("1136445921d0ed26d36367a9a9862d0718b54486", "minor", "7.3.0"),
    ("912d6052b306bde2e31cb82ce200129f035edc66", "minor", "7.4.0"),
    ("35aa22e3d471b4635b9a837cfbf66537dbbf9ed9", "patch", "7.4.1"),
    ("059ed889762c89a3dda6c36769d9eb8c28f32a61", "patch", "7.4.2"),
    ("e331e5e6b18829ea452b0890ea1aaad7444443fd", "patch", "7.4.3"),
    ("bc8836d29ccaffdfecc57716e29d641e78520f54", "patch", "7.4.4"),
    ("885fa12d04247d868a68a1e60eb1ad78cdcf82c5", "major", "8.0.0"),
    ("80cbe26fb91f5d1b55a13802c5b7de9e476bc4ad", "patch", "8.0.1"),
    ("9a1d74d1c0c6b0047c4147cd6c5dca410bcc9880", "patch", "8.0.2"),
)


def documented_rows() -> list[tuple[str, str]]:
    rows = []
    for line in (ROOT / "docs/releasing.md").read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 4 or not re.fullmatch(r"\d+\.\d+\.\d+", cells[3].strip("`")):
            continue
        commit = re.search(r"\b[0-9a-f]{40}\b", line)
        if commit is None:
            continue
        rows.append((commit.group(0), cells[3].strip("`")))
    return rows


def test_runbook_documents_the_published_release_sequence() -> None:
    assert documented_rows() == [(commit, version) for commit, _, version in SEQUENCE]


def changed_paths(commit: str) -> list[str]:
    output = git(
        ROOT, "diff", "--no-renames", "--name-only", "-z", f"{commit}^", commit
    )
    return [path for path in output.split("\0") if path]


def test_historical_commits_produce_the_documented_versions() -> None:
    version = SEQUENCE[0][2]
    for commit, intent, expected in SEQUENCE:
        title = git(ROOT, "show", "-s", "--format=%s", commit)
        assert release_kind(title, changed_paths(commit)) == intent
        if commit != SEQUENCE[0][0]:
            version = next_version(version, intent)
        assert version == expected


def test_historical_commits_are_ancestors_of_the_current_branch() -> None:
    for commit, _, _ in SEQUENCE:
        assert git(ROOT, "merge-base", "--is-ancestor", commit, "HEAD") == ""
