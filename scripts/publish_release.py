"""Publish one main commit, resuming its tag and staged distribution files."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import BinaryIO, Literal, NotRequired, Protocol, TypedDict, cast, overload

from .check_version_policy import (
    VERSION,
    changed_paths,
    check_packaging,
    git,
    next_version,
    release_kind,
    release_paths,
)


class _ReleaseAsset(TypedDict):
    name: str
    state: str
    size: int
    digest: NotRequired[str | None]


class _Release(TypedDict):
    id: int
    tag_name: str
    prerelease: bool
    draft: bool
    assets: list[_ReleaseAsset]


class _ReleaseNotes(TypedDict):
    name: str
    body: str


# Reserve the version of the unpublished Windows signing draft.
WITHDRAWN_RELEASE = ("v6.19.38", "fda456aea40f7d3297003fafc710460afbb27cea")

# The audited ModelGlot baseline. The bootstrap may only publish this commit.
BOOTSTRAP_COMMIT = "a8fa836e344e35e697c6114872c59b6bcccf181d"

PYPI_JSON_URL = "https://pypi.org/pypi/modelglot/{version}/json"

# Build code must never observe the privileged release token.
TOKEN_VARIABLES = ("GH_TOKEN", "GITHUB_TOKEN")


def command(
    args: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    check: bool = True,
) -> str:
    return subprocess.run(
        args,
        cwd=cwd,
        check=check,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    ).stdout


def build_environment() -> dict[str, str]:
    environment = {
        key: value for key, value in os.environ.items() if key not in TOKEN_VARIABLES
    }
    environment["GIT_TERMINAL_PROMPT"] = "0"
    return environment


def file_digest(path: Path) -> tuple[int, str]:
    data = path.read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


def pypi_files(version: str) -> dict[str, tuple[int, str]] | None:
    """Return the published files of a PyPI version as name -> (size, sha256)."""
    url = PYPI_JSON_URL.format(version=version)
    try:
        stream = cast(BinaryIO, urllib.request.urlopen(url, timeout=60))
        with stream:
            raw = stream.read()
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise ValueError(f"PyPI rejected the release request for {version}") from error
    except urllib.error.URLError as error:
        raise ValueError(f"Could not read the PyPI release {version}") from error
    payload: object = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError(f"PyPI returned an invalid release payload for {version}")
    entries = payload.get("urls")
    if not isinstance(entries, list):
        raise ValueError(f"PyPI returned an invalid file list for {version}")
    files: dict[str, tuple[int, str]] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError(f"PyPI returned an invalid file record for {version}")
        name = entry.get("filename")
        size = entry.get("size")
        digests = entry.get("digests")
        digest = digests.get("sha256") if isinstance(digests, dict) else None
        if (
            not isinstance(name, str)
            or not isinstance(size, int)
            or not isinstance(digest, str)
        ):
            raise ValueError(f"PyPI returned an invalid file record for {version}")
        files[name] = (size, digest)
    return files


def distribution_names(version: str) -> tuple[str, str]:
    stem = f"modelglot-{version}"
    return f"{stem}-py3-none-any.whl", f"{stem}.tar.gz"


class Publisher:
    def __init__(self, repository: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise ValueError("Expected owner/repository")
        self.repository = repository

    def gh(self, *args: str) -> str:
        return command(["gh", "release", *args, "--repo", self.repository])

    @overload
    def release_api(
        self, suffix: Literal["/generate-notes"], *args: str
    ) -> _ReleaseNotes: ...

    @overload
    def release_api(self, suffix: int | Literal[""], *args: str) -> _Release: ...

    def release_api(
        self, suffix: int | Literal["", "/generate-notes"], *args: str
    ) -> _Release | _ReleaseNotes:
        path = f"/{suffix}" if isinstance(suffix, int) else suffix
        release: _Release | _ReleaseNotes = json.loads(
            command(["gh", "api", f"repos/{self.repository}/releases{path}", *args])
        )
        return release

    def releases(self) -> dict[str, _Release]:
        pages: list[list[_Release]] = json.loads(
            command(
                [
                    "gh",
                    "api",
                    "--paginate",
                    "--slurp",
                    f"repos/{self.repository}/releases?per_page=100",
                ]
            )
        )
        return {release["tag_name"]: release for page in pages for release in page}

    def intent(
        self,
        target: str,
        *,
        bootstrap_version: str | None = None,
        bootstrap_commit: str = BOOTSTRAP_COMMIT,
    ) -> str | None:
        """Classify the actual main commit, independently of its PR branch diff."""
        if not re.fullmatch(r"[0-9a-f]{40}", target):
            raise ValueError("Release target must be a full commit SHA")
        command(["git", "fetch", "--tags", "origin", "main"])
        history = git("rev-list", "--first-parent", "origin/main").splitlines()
        if target not in history:
            raise ValueError("Release target is not on main's first-parent history")
        withdrawn_tag, withdrawn_commit = WITHDRAWN_RELEASE
        if target == withdrawn_commit:
            raise ValueError(f"Release {withdrawn_tag} was withdrawn")
        title = git("show", "-s", "--format=%s", target)
        paths = changed_paths(f"{target}^", target)
        if not release_paths(paths) and bootstrap_version is None:
            # A PR branch can contain changes already merged by another PR. The
            # resulting main commit is then documentation-only despite its title.
            return None
        kind = release_kind(title, paths)
        if bootstrap_version is not None:
            if bootstrap_version != "7.0.0":
                raise ValueError("ModelGlot bootstrap version must be 7.0.0")
            if target != bootstrap_commit:
                raise ValueError(f"ModelGlot bootstrap must target {bootstrap_commit}")
            if kind != "major":
                raise ValueError("ModelGlot bootstrap requires a major release")
            check_packaging(target)
        return kind

    def preflight_result(
        self, release: bool, tag: str = "", requires_app: bool = False
    ) -> None:
        print(
            json.dumps({"release": release, "tag": tag, "requires_app": requires_app})
        )

    def publish(
        self,
        target: str,
        *,
        bootstrap_version: str | None = None,
        preflight: bool = False,
        bootstrap_commit: str = BOOTSTRAP_COMMIT,
    ) -> None:
        kind = self.intent(
            target,
            bootstrap_version=bootstrap_version,
            bootstrap_commit=bootstrap_commit,
        )
        if kind is None:
            if preflight:
                self.preflight_result(False)
            else:
                print(f"No release for {target}")
            return
        command(["git", "fetch", "--tags", "origin", "main"])
        history = git("rev-list", "--first-parent", "origin/main").splitlines()

        tags = {}
        # Peeled annotated-tag entries follow their unpeeled entries.
        for line in git("show-ref", "--tags", "--dereference").splitlines():
            sha, ref = line.split()
            name = ref.removeprefix("refs/tags/").removesuffix("^{}")
            if name.startswith("v") and VERSION.fullmatch(name[1:]):
                tags[name] = sha
        previous = None
        if bootstrap_version is None:
            for sha in history[history.index(target) + 1 :]:
                names = [name for name, commit in tags.items() if commit == sha]
                if names:
                    if len(names) != 1:
                        raise ValueError(f"Ambiguous release tags at {sha}")
                    previous = names[0]
                    break
                if release_paths(changed_paths(f"{sha}^", sha)):
                    raise ValueError(
                        f"Earlier release {sha} is unfinished; retry its post-merge run"
                    )
            if previous is None:
                raise ValueError("No baseline release tag found")
            releases = self.releases()
            predecessor = releases.get(previous)
            withdrawn_predecessor = (previous, tags[previous]) == WITHDRAWN_RELEASE
            if (
                not predecessor
                or predecessor["prerelease"]
                or (predecessor["draft"] and not withdrawn_predecessor)
            ):
                raise ValueError(
                    f"Earlier release {previous} is unfinished; retry its post-merge run"
                )
            version = next_version(previous[1:], kind)
        else:
            releases = self.releases()
            version = bootstrap_version
        tag = f"v{version}"
        if any(sha == target and name != tag for name, sha in tags.items()):
            raise ValueError("Target already has another version")
        if tag in tags and tags[tag] != target:
            raise ValueError(f"Tag {tag} belongs to a different commit")
        release = releases.get(tag)
        if release and tag not in tags:
            raise ValueError(f"Release {tag} has no matching remote tag")
        if release and release["prerelease"]:
            raise ValueError(f"Release {tag} unexpectedly is a prerelease")
        if release and not release["draft"]:
            self.verify_published_release(tag, version, release)
            if preflight:
                self.preflight_result(False)
            else:
                print(f"{tag} already published")
            return
        if preflight:
            # A new tag pointing at a historical commit changes workflow files
            # relative to the default branch, so GitHub rejects the automatic
            # GITHUB_TOKEN. An existing matching tag needs no tag push.
            requires_app = tag not in tags and target != history[0]
            self.preflight_result(True, tag, requires_app)
            return
        if tag not in tags:
            self.create_tag(tag, target)
        if release is None:
            note_fields = ["-f", f"tag_name={tag}"]
            if previous is not None:
                note_fields += ["-f", f"previous_tag_name={previous}"]
            notes = self.release_api("/generate-notes", *note_fields)
            release = self.release_api(
                "",
                "-f",
                f"tag_name={tag}",
                "-f",
                f"name={tag}",
                "-f",
                f"body={notes['body']}",
                "-F",
                "draft=true",
            )
        print(f"Publishing {tag} from {target}")
        with tempfile.TemporaryDirectory(prefix="modelglot-release-") as temporary:
            root = Path(temporary).resolve()
            source, dist = root / "source", root / "dist"
            dist.mkdir()
            command(["git", "worktree", "add", "--detach", str(source), target])
            try:
                if command(["git", "status", "--porcelain"], cwd=source).strip():
                    raise ValueError("Release source must be clean")
                self.stage(tag, release["id"], version, source, dist)
                self.publish_distributions(version, dist)
                self.gh("edit", tag, "--draft=false", "--latest", "--verify-tag")
            finally:
                if not source.is_relative_to(root):
                    raise ValueError("Release worktree escaped its temporary directory")
                command(["git", "worktree", "remove", "--force", str(source)])

    def create_tag(self, tag: str, target: str) -> None:
        command(["git", "tag", tag, target])
        try:
            command(["git", "push", "origin", f"refs/tags/{tag}"])
        except subprocess.CalledProcessError as error:
            command(["git", "tag", "-d", tag], check=False)
            stderr = cast(_TextProcessFailure, error).stderr or ""
            if "without 'workflows' permission" in stderr:
                raise ValueError(
                    "The release GitHub App needs Workflows: write permission to tag "
                    "a historical commit"
                ) from error
            raise
        # The checkout credentials are no longer needed once the tag exists.
        command(
            [
                "git",
                "config",
                "--local",
                "--unset-all",
                "http.https://github.com/.extraheader",
            ],
            check=False,
        )
        command(
            ["git", "config", "--local", "--unset-all", "http.extraheader"], check=False
        )

    def publish_distributions(self, version: str, dist: Path) -> None:
        names = distribution_names(version)
        expected = {}
        for name in names:
            path = dist / name
            if not path.is_file():
                raise ValueError(f"Missing distribution {name}")
            expected[name] = file_digest(path)
        published = pypi_files(version)
        if published is None:
            command(
                [
                    "uv",
                    "publish",
                    "--trusted-publishing",
                    "always",
                    *(str(dist / name) for name in names),
                ],
                env=build_environment(),
            )
            return
        if published != expected:
            raise ValueError(
                f"PyPI already contains a different {version} release; the published "
                "files are immutable"
            )
        print(f"PyPI already contains {version}; the upload is skipped")

    def verify_published_release(
        self, tag: str, version: str, release: _Release
    ) -> None:
        names = set(distribution_names(version))
        assets = release["assets"]
        if {asset["name"] for asset in assets} != names or len(assets) != 2:
            raise ValueError(
                f"The published release {tag} does not contain the expected distributions"
            )
        published = pypi_files(version)
        if published is None:
            raise ValueError(
                f"The published release {tag} has no matching PyPI release"
            )
        for asset in assets:
            size, digest = published.get(asset["name"], (-1, ""))
            if (
                asset["state"] != "uploaded"
                or asset["size"] != size
                or asset.get("digest") != "sha256:" + digest
            ):
                raise ValueError(
                    f"The published release {tag} does not match the PyPI files"
                )

    def validate(self, source: Path, dist: Path, version: str) -> None:
        command(
            [
                sys.executable,
                str(source / "scripts/validate_release.py"),
                str(dist),
                "--version",
                version,
            ],
            cwd=source,
            env=build_environment(),
        )

    def stage(
        self, tag: str, release_id: int, version: str, source: Path, dist: Path
    ) -> None:
        names = set(distribution_names(version))
        assets = self.release_api(release_id)["assets"]
        if any(asset["name"] not in names for asset in assets):
            raise ValueError(f"Unexpected assets on {tag}")
        complete = (
            {asset["name"] for asset in assets} == names
            and len(assets) == 2
            and all(asset["state"] == "uploaded" for asset in assets)
        )
        if complete:
            self.gh("download", tag, "--dir", str(dist))
        else:
            # Publication never begins until both uploaded assets are verified.
            for asset in assets:
                self.gh("delete-asset", tag, asset["name"], "--yes")
            builder = source / "scripts/build_macos_launcher.py"
            # Historical releases predate the native templates and retain their format.
            if builder.is_file():
                command(
                    [sys.executable, str(builder)], cwd=source, env=build_environment()
                )
            command(
                ["uv", "build", "--no-sources", "--out-dir", str(dist)],
                cwd=source,
                env=build_environment(),
            )
            self.validate(source, dist, version)
            self.gh("upload", tag, *(str(dist / name) for name in sorted(names)))
            assets = self.release_api(release_id)["assets"]
        if {asset["name"] for asset in assets} != names or len(assets) != 2:
            raise ValueError(f"Incomplete staged distributions for {tag}")
        for asset in assets:
            data = (dist / asset["name"]).read_bytes()
            digest = "sha256:" + hashlib.sha256(data).hexdigest()
            if (
                asset["state"] != "uploaded"
                or asset["size"] != len(data)
                or asset.get("digest") != digest
            ):
                raise ValueError(f"Staged asset failed verification: {asset['name']}")
        self.validate(source, dist, version)


class _TextProcessFailure(Protocol):
    stderr: str | None


class _Arguments(argparse.Namespace):
    repository: str
    commit: str
    bootstrap_version: str | None
    preflight: bool


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--bootstrap-version")
    parser.add_argument("--preflight", action="store_true")
    args = _Arguments()
    parser.parse_args(namespace=args)
    try:
        Publisher(args.repository).publish(
            args.commit,
            bootstrap_version=args.bootstrap_version,
            preflight=args.preflight,
        )
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        print(f"Release failed: {error}", file=sys.stderr)
        if isinstance(error, subprocess.CalledProcessError):
            print(cast(_TextProcessFailure, error).stderr, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
