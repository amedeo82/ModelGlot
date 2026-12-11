# Releasing ModelGlot

This runbook is for repository maintainers and authorized release operators. It
covers the first ModelGlot release, ordinary releases, retries, and recovery.
Coding agents must not execute the external release steps unless the user
explicitly authorizes them.

## Release ownership

- Repository: `amedeo82/ModelGlot`
- Publishing workflow: `.github/workflows/post-merge.yml`
- GitHub environment: `pypi`
- PyPI distribution: `modelglot`
- Release-intent check: `.github/workflows/version-policy.yml`
- Publisher implementation: `scripts/publish_release.py`
- Artifact validator: `scripts/validate_release.py`
- Version policy: `scripts/check_version_policy.py`

`origin` is the ModelGlot repository. `upstream` is read-only integration
history and must never be pushed to. The ModelGlot publisher, GitHub Releases,
tags, and PyPI publisher must all identify `amedeo82/ModelGlot`; never reuse
upstream publishing identities or release identifiers.

## What the publisher does

A successful release performs these operations in order:

1. Validates the release target as a full commit SHA on `main`'s first-parent
   history.
2. Determines the release intent from the commit title and changed paths.
3. Finds the previous published ModelGlot release tag.
4. Calculates the next semantic version.
5. Creates and pushes the `vX.Y.Z` tag.
6. Creates a draft GitHub Release with generated notes.
7. Builds the wheel and source distribution from a clean detached worktree at
   the release commit.
8. Validates metadata, entry points, package contents, and native templates.
9. Uploads the wheel and source distribution as GitHub Release assets and
    verifies their digests.
10. Publishes the same artifacts to PyPI using OIDC trusted publishing.
11. Makes the GitHub Release public and marks it as the latest release.

The publisher is intentionally serial. It refuses to skip an unfinished
earlier release and supports retrying the same release commit. A separate
`Check merged release intent` job classifies the actual commit on `main` before
the `Publish to PyPI` job enters the protected `pypi` environment. Commits whose
final merged diff contains no release paths therefore skip publication and do
not request a deployment approval, even when their historical PR title had a
release prefix.

The preflight also reports the planned tag and whether creating it needs the
release GitHub App. A new tag that points at a historical commit changes
workflow files relative to `main`, and GitHub rejects that push when the token
cannot write workflow files. The automatic `GITHUB_TOKEN` can never hold that
permission, so the workflow mints a short-lived App installation token for
those releases. A release whose matching tag already exists on `origin`, and
every release that targets the current `main` head, publish with the automatic
token alone.

Publication is idempotent. The publisher compares the staged distributions
with the files that PyPI already exposes for that version: identical files mean
the upload is skipped and only the GitHub Release is finalized, and different
files fail the release because published versions are immutable. Build code
never receives the release token: the publisher removes the checkout
credentials after the tag push and runs the historical builder, the wheel and
source distribution build, and the archive validation without `GH_TOKEN` or
`GITHUB_TOKEN`.

## Prerequisites

Complete these checks before enabling or triggering the publishing workflow.

### 1. Protect `main`

`main` must require pull requests and the stable CI checks. Require the
following check contexts rather than individual shard jobs:

- `Ban suppressions and legacy annotations`
- `ruff-format`
- `ruff-check`
- `pyrefly`
- `Version policy`
- `pytest`
- `playwright`

GitHub may display these names with the workflow prefix. Configure the names
shown by the branch-protection interface. Also require the branch to be up to
date before merging when practical.

The post-merge publisher does not wait for PR CI, so branch protection is the
primary guard against publishing an unverified commit.

### 2. Configure the GitHub `pypi` environment

The environment should:

- restrict deployments to `main`;
- require an authorized reviewer;
- avoid self-review restrictions only if the repository owner is intentionally
  the sole approver;
- contain no long-lived PyPI token because publishing uses OIDC.

Verify the environment and branch policy without changing them:

```powershell
gh api repos/amedeo82/ModelGlot/environments
gh api repos/amedeo82/ModelGlot/environments/pypi/deployment-branch-policies
```

### 3. Configure the release GitHub App

GitHub does not allow the automatic `GITHUB_TOKEN` to receive the `workflows`
permission. Adding `workflows: write` to the workflow YAML is invalid and does
not solve this restriction. Creating a tag for a historical release commit can
require that permission when its `.github/workflows/` contents differ from the
current branch contents.

Create a GitHub App dedicated to ModelGlot releases with these repository
permissions:

- **Contents: read and write** for tags and GitHub Releases;
- **Workflows: read and write** for tags whose historical commits contain older
  workflow definitions.

Install the app only on `amedeo82/ModelGlot`, then configure:

- repository variable `MODELGLOT_RELEASE_APP_ID` with the numeric app ID. It
  must be a repository variable because the preflight job runs outside the
  protected `pypi` environment and has to decide whether the token is
  required;
- repository or `pypi` environment secret
  `MODELGLOT_RELEASE_APP_PRIVATE_KEY` with the app's private key.

The workflow mints a short-lived installation token only after the `pypi`
deployment is approved, and only when the preflight reports that the release
needs it. It uses that token for checkout, tag creation, and GitHub Release
operations. Do not store a long-lived personal access token.

Without the app, the workflow falls back to `GITHUB_TOKEN`; ordinary releases
whose commit is the current `main` head can work, and a historical release
whose matching tag already exists on `origin` is resumed without any tag
push. A historical release that still needs its tag fails in preflight with a
configuration error before requesting approval, because GitHub's workflow-file
protection would otherwise reject the tag.

### 4. Configure PyPI Trusted Publishing

The `modelglot` project exists on PyPI as of the `7.0.0` bootstrap. For a new project
configuration or a restored publisher, create a pending publisher from the PyPI
account's **Publishing** page with these values:

| Field | Value |
|---|---|
| Distribution/project name | `modelglot` |
| GitHub owner | `amedeo82` |
| GitHub repository | `ModelGlot` |
| GitHub Actions workflow | `post-merge.yml` |
| GitHub environment | `pypi` |

The workflow filename is the basename, not the full path. The pending publisher
must match the distribution name in `pyproject.toml` exactly.

A pending publisher does not reserve the project name until its first successful
upload. For the existing `modelglot` project, verify that the configured publisher
matches the values above before the next release.

### 5. Verify the workflow and tools

```powershell
gh auth status
gh workflow list --repo amedeo82/ModelGlot --all
uv --version
```

`Post merge` must be active before dispatching it. Enabling or disabling a
workflow is a repository-settings change and requires explicit maintainer
authorization.

```powershell
gh workflow enable post-merge.yml --repo amedeo82/ModelGlot
```

## Release intent

The title of a merged pull request determines the version increment.

| Changed release paths | Title | Result |
|---|---|---|
| Yes | `patch: <description>` | Patch increment |
| Yes | `minor: <description>` | Minor increment |
| Yes | `major: <description>` | Major increment |
| No | No release prefix | No release |

A change touches release paths when it modifies any of:

- `assets/`
- `scripts/`
- `src/`
- `pyproject.toml`
- `uv.lock`

Use exactly one space after the colon. Documentation-only and tests-only pull
requests must not use a release prefix. Never edit a version number in
`pyproject.toml`; the version comes from the Git tag through `hatch-vcs`.

A backwards-compatible feature normally uses `minor:`. A corrective change
normally uses `patch:`. Use `major:` for an incompatible public-contract,
migration, packaging-identity, or runtime-isolation change.

The `Release intent` check evaluates the prospective merge commit that GitHub
publishes for the pull request, not the branch diff. A pull request whose
branch contains release paths that another pull request already merged into
`main` therefore produces a merge result without release paths, and its title
must not use a release prefix. The check fails when GitHub publishes no merge
ref, which happens for a pull request with unresolved conflicts.

## Ordinary release procedure

1. Implement and verify the change on a branch.
2. Open a pull request with the correct release-intent title.
3. Wait for CI and `Release intent` to pass.
4. Merge the approved pull request into `main`.
5. The `push` trigger starts `Post merge` automatically. The preflight evaluates
   the final merge commit; if it contains no release paths, the run ends without
   a PyPI deployment.
6. For a release commit, review the `Publish to PyPI` deployment and approve it
   if the environment requests approval.
7. Confirm that the run created the expected tag, GitHub Release, wheel, source
   distribution, and PyPI release.
8. Install the published version in a clean environment as a smoke test.

Useful commands:

```powershell
gh run list --repo amedeo82/ModelGlot --workflow post-merge.yml --limit 10
gh run view <run-id> --repo amedeo82/ModelGlot --log-failed
gh release list --repo amedeo82/ModelGlot
gh release view vX.Y.Z --repo amedeo82/ModelGlot
```

A PyPI release is available at:

```text
https://pypi.org/project/modelglot/
```

Allow for normal PyPI index propagation before diagnosing a missing version.

## Initial ModelGlot bootstrap (completed)

The bootstrap was completed on 2026-12-06 with version `7.0.0` and must not be
repeated. This section is retained as the audited release history and recovery
reference. Commits published after `v8.0.2` follow the ordinary release procedure
above.

### Preconditions

Do not bootstrap if `v7.0.0` already exists locally, on `origin`, as a GitHub
Release, or on PyPI. Check all relevant state first:

```powershell
git ls-remote --tags origin refs/tags/v7.0.0
gh release view v7.0.0 --repo amedeo82/ModelGlot
```

The `modelglot` project is published on PyPI and has been since the `7.0.0`
bootstrap. If any part of the `7.0.0` release already exists, inspect it instead of
starting another release. A matching tag and draft can be resumed with the same bootstrap
command; an already published matching release is a no-op. Stop for maintainer
review if the tag points to another commit or a release has no matching tag.

### Required order

There are **12 historical releases**, ending at `8.0.0`, plus the pipeline-repair
patch at `8.0.1` and the subsequent upstream-integration patch at `8.0.2`. The complete
sequence contains **14 releases** and ends at `8.0.2`. The count includes every
commit on `main`'s first-parent history from the completed ModelGlot rename
onward whose actual merged diff touches `assets/`, `scripts/`, `src/`,
`pyproject.toml`, or `uv.lock`. The two earlier rebrand commits (`eee2feb3` and
`77662311`) still expose the pre-rename Python package instead of `modelglot`;
they are intermediate migration states, not independently publishable ModelGlot
packages. Their result is included in the `7.0.0`
baseline at `a8fa836e`, the first commit whose `src/` tree contains the
`modelglot` namespace.

| # | Release commit | Intent | Version |
|---|---|---|---|
| 1 | `a8fa836e344e35e697c6114872c59b6bcccf181d` | `major: Rename Python namespace to ModelGlot (#8)` | `7.0.0` |
| 2 | `62cd58fe90468ac4f7712d70661fd6ecba59d51c` | `patch: Integrate upstream request hints and search fixes (#9)` | `7.0.1` |
| 3 | `553c3a10e63acda1ee1cd647d7bbe7b534653bc7` | `patch: Integrate upstream unsigned thinking stream recovery` | `7.0.2` |
| 4 | `3186b8d10526cbcf61ef90dfe380fd4a2ce70bb0` | `minor: Document release workflows and support bootstrap retries` | `7.1.0` |
| 5 | `893d1cc85deb5219917dba6af20452f2fd9a525c` | `minor: Add all curated Anthropic marketplaces to Claude Desktop profile (#10)` | `7.2.0` |
| 6 | `1136445921d0ed26d36367a9a9862d0718b54486` | `minor: Add managed MCP connectors to Claude Desktop (#11)` | `7.3.0` |
| 7 | `912d6052b306bde2e31cb82ce200129f035edc66` | `minor: Improve token optimization dashboard (#13)` | `7.4.0` |
| 8 | `35aa22e3d471b4635b9a837cfbf66537dbbf9ed9` | `patch: Integrate upstream Gemini signature, Claude background login and installer fixes (#15)` | `7.4.1` |
| 9 | `059ed889762c89a3dda6c36769d9eb8c28f32a61` | `patch: Integrate upstream Gemini, installer and streaming cleanup (#17)` | `7.4.2` |
| 10 | `e331e5e6b18829ea452b0890ea1aaad7444443fd` | `patch: Integrate upstream ProviderCall, messaging markdown and type-check hardening (#18)` | `7.4.3` |
| 11 | `bc8836d29ccaffdfecc57716e29d641e78520f54` | `patch: Integrate upstream provider factory table and installer module path fix (#19)` | `7.4.4` |
| 12 | `885fa12d04247d868a68a1e60eb1ad78cdcf82c5` | `major: Add component lifecycle, branded installers and Desktop connectors (#20)` | `8.0.0` |
| 13 | `80cbe26fb91f5d1b55a13802c5b7de9e476bc4ad` | `patch: Repair release bootstrap, CI retry and release installers (#23)` | `8.0.1` |
| 14 | `9a1d74d1c0c6b0047c4147cd6c5dca410bcc9880` | `patch: Integrate upstream provider settings keyed by provider (#24)` | `8.0.2` |

Commit `3186b8d1` is a release despite its documentation-oriented title because
it changes `scripts/publish_release.py`. PR #14 (`f41ca35d`) does not create a
release: its final merged commit contains only documentation and an image; the
token-optimization feature had already landed in PR #13. PRs #16, #21, and #22
also have no release-path changes. Commits without release paths never consume
an intermediate version number.

### Publish `7.0.0`

Dispatch `Post merge` with the exact bootstrap commit and the fixed bootstrap
version:

```powershell
gh workflow run post-merge.yml `
  --repo amedeo82/ModelGlot `
  --ref main `
  -f release_commit=a8fa836e344e35e697c6114872c59b6bcccf181d `
  -f bootstrap_version=7.0.0
```

The bootstrap accepts only `7.0.0`, only a major release commit, and only the
audited rename commit `a8fa836e344e35e697c6114872c59b6bcccf181d`. It skips
legacy upstream release history and creates the first ModelGlot tag.

### Recover a historical release without the release App

The release App is the permanent mechanism, but a historical release can also
be recovered with a maintainer-created matching tag when the App is not
configured yet. The tag must point to the exact release commit of the table,
and the publisher verifies that match before it continues:

```powershell
git fetch origin main --tags
git tag v7.0.0 a8fa836e344e35e697c6114872c59b6bcccf181d
git push origin refs/tags/v7.0.0
```

The preflight then reports `requires_app: false`, because no tag push is left
for the workflow to perform. Never create a tag for another commit, and never
replace an existing tag: the publisher rejects both cases.

### Publish `7.0.1` through `8.0.2`

After `7.0.0` completes successfully, dispatch each remaining release commit in the
table order without `bootstrap_version`. For example:

```powershell
gh workflow run post-merge.yml `
  --repo amedeo82/ModelGlot `
  --ref main `
  -f release_commit=62cd58fe90468ac4f7712d70661fd6ecba59d51c
```

For rows 2–12, replace `release_commit` with the full SHA from the table. The
`8.0.1` pipeline-repair release and the `8.0.2` upstream-integration release were
published through the ordinary release procedure; retry their merge commits if
necessary. Do not dispatch the next release
until the previous one is complete. The publisher intentionally rejects a later
release when an earlier release is unfinished, and the preflight reports that
error before entering the `pypi` environment. The release app described in the
prerequisites is required for historical tags; do not add `workflows: write` to
the workflow and never replace an existing tag.

Two obsolete manual runs created before the concurrency fix may still be queued
and target `8.0.0` without the earlier releases. Cancel them before starting any
new sequence:

```powershell
gh run cancel 47504124674 --repo amedeo82/ModelGlot
gh run cancel 47509206235 --repo amedeo82/ModelGlot
```

## Retry and recovery

A failed ordinary publication must be retried with the same full release
commit. Do not create a replacement tag manually and do not change the requested
version.

```powershell
gh workflow run post-merge.yml `
  --repo amedeo82/ModelGlot `
  --ref main `
  -f release_commit=<full-release-commit-sha>
```

Do not supply `bootstrap_version` during an ordinary retry. For an interrupted
initial `7.0.0` bootstrap, rerun the same bootstrap command with
`bootstrap_version=7.0.0`. The publisher resumes a matching tag and draft;
it rejects a tag for another commit and does not rebuild an already published
matching release.

Inspect the failed step before retrying:

```powershell
gh run view <run-id> --repo amedeo82/ModelGlot --log-failed
```

Common failures and responses:

| Failure | Meaning | Response |
|---|---|---|
| `No baseline release tag found` | The initial ModelGlot baseline has not been published | Complete the `7.0.0` bootstrap first |
| `Earlier release ... is unfinished` | A prior release in the sequence failed | Retry the prior full commit and wait for completion |
| `ModelGlot bootstrap version must be 7.0.0` | An invalid bootstrap value was supplied | Use `7.0.0` only for the initial bootstrap |
| `ModelGlot bootstrap must target ...` | The bootstrap commit is not the audited rename commit | Dispatch `a8fa836e344e35e697c6114872c59b6bcccf181d` |
| `ModelGlot bootstrap requires a major release` | The bootstrap target is not a major release commit | Select the recorded major rebranding commit |
| `This release must create a tag for a historical commit` | The release App is not configured and the tag does not exist yet | Configure the release GitHub App, or create the matching tag as described in the recovery section |
| `The release GitHub App needs Workflows: write permission` | The App installation cannot update historical workflow files | Grant the App the Workflows write permission, then retry the same commit |
| `refusing to allow a GitHub App ... without workflows permission` | The job used `GITHUB_TOKEN` or an app without workflow-file write access | Configure the release GitHub App with Contents and Workflows write access, then retry the same commit |
| `Tag v7.0.0 belongs to a different commit` | Existing bootstrap state does not match the requested target | Stop and inspect the tag and release before any mutation |
| `Release v7.0.0 has no matching remote tag` | The draft and remote tag are inconsistent | Stop; do not create or delete tags by hand while investigating the inconsistent state |
| `PyPI already contains a different ... release` | PyPI holds files that differ from the staged distributions | Stop; published versions are immutable and need a corrective patch release |
| `The published release ... does not match the PyPI files` | The public GitHub Release and PyPI disagree | Stop and inspect both releases before any mutation |
| PyPI rejects the publisher identity | PyPI trusted-publisher values do not match the workflow | Recreate the pending publisher with owner, repository, workflow, and environment matching this runbook |
| The deployment waits for approval | The `pypi` environment requires review | An authorized maintainer must approve the deployment |
| No workflow run starts | `Post merge` is disabled or the event did not match | Verify workflow state and the `main` trigger |

PyPI versions are immutable. Never attempt to replace an already published
`modelglot` version with different bytes. If a published release is defective,
publish a corrective patch with a new version.

If a release was pushed to PyPI but the GitHub Release was not finalized, retry
the same commit. The publisher recognizes the existing release and staged
assets, compares them with the files PyPI already exposes, skips the repeated
upload, and completes the remaining finalization safely.

## Verification checklist

After each release, verify all of the following:

- The GitHub Actions run completed successfully.
- The expected `vX.Y.Z` tag points to the requested full commit SHA.
- The GitHub Release is public, is the latest release, and is not a prerelease.
- The release contains exactly one wheel and one source distribution.
- The wheel and source distribution have the expected `modelglot-X.Y.Z` names.
- The GitHub release assets have matching digests and sizes.
- PyPI exposes the same version and distribution metadata.
- A clean installation can import `modelglot` and run `modelglot-server
  --version`.
- The installable version matches the GitHub release version.

Example installation check:

```powershell
uvx --from "modelglot==X.Y.Z" modelglot-server --version
```

## Component lifecycle (RTK, Headroom, Cua Driver)

Optional components follow an ownership-aware lifecycle recorded in
`~/.modelglot/optimizers.json` and managed by `modelglot-optimizers`:

- **Pins** live in `src/modelglot/config/optimizer_pins.py`
  (`RTK_VERSION`, `HEADROOM_VERSION`). The pinned versions are release-owned:
  bump them in the same change that requires the newer component, and update
  the pinned asset digests (`RTK_ASSETS`) together. The current pins are RTK
  `1.2.1` and Headroom `0.46.0`; the installers and smoke expectations use the
  same versions.
- **Ownership** distinguishes `modelglot-managed` (ModelGlot installed the
  artifact and recorded its identity: RTK records a SHA-256, Headroom the uv
  package) from `external` (found on PATH). Updates and removals only touch
  managed artifacts whose live identity still matches the manifest; external
  and drifted installations are preserved.
- **Cua Driver** is installed as a managed component through the official
  installer with `-NoConnect -NoTest -NoAutoStart` (Windows) and
  `--no-connect --no-test` (POSIX). Updates re-run the official installer and
  removal runs the official scoped uninstaller; the component stays on the
  vendor's stable channel instead of a release pin, so no version constant is
  release-owned for it.
- **Uninstall** removes managed components before `uv tool uninstall
  modelglot`; a component-removal failure blocks the purge of `~/.modelglot`
  so the manifest survives for retry. `--keep-optimizers` (`-KeepOptimizers`)
  preserves managed components.
- **Updates** (`modelglot-update`, the tray menu, and the system
  notifications) update the core first in core-only mode
  (`MODELGLOT_INSTALLER_CORE_ONLY=1`), then apply release-owned pins to
  managed components. Component flags are rejected in core-only mode.

### Optimizer pin verification — 2026-12-11

RTK `1.2.1` and Headroom `0.46.0` were requalified against the collector and
lifecycle boundaries:

- All five RTK release archives match the pinned SHA-256 values in
  `RTK_ASSETS`. They contain the executable plus `LICENSE` and
  `LICENSE-ENGINE`. The POSIX installer and updater allow exactly those three
  root files; the Windows installer and updater install only the executable.
  Unexpected entries, duplicates, and directories are rejected where the strict
  layout contract applies.
- On Windows, RTK reports `1.2.1`, passes `rtk verify` with 151/151 tests, and
  its summary/daily reports remain compatible with the ModelGlot parser.
- Headroom's savings report remains compatible and sanitized, and its STDIO
  server returns exactly `headroom_compress`, `headroom_retrieve`, and
  `headroom_stats` during initialize/tools-list.
- Sanitized candidate fixtures cover the observed schemas. POSIX archive
  checksums and extraction layouts are verified, but POSIX execution and shell
  smoke remain a separate required gate on a POSIX host.

## Install manifest and teardown

The installers record every component they touch in
`~/.modelglot/install-manifest.txt`, a tab-separated file with one removal step
per line, and `modelglot-cleanup` replays that plan during the uninstall:

- **Ownership** distinguishes `modelglot-managed` from `external`, with the
  same vocabulary the component lifecycle uses. An in-place upgrade of an
  existing installation stays `external`.
- **Removal kinds** are `delete-path`, `npm-global`, `uv-tool`, and
  `path-entry`. User data is never recorded, and shared directories such as
  `~/.local/bin` and the npm prefix are never removed from PATH.
- **Ordering** follows the setup order recorded in
  `src/modelglot/cli/install_manifest.py` (`COMPONENT_ORDER`); the uninstaller
  replays it in reverse. `modelglot-cleanup run --defer uv` defers the uv
  component to `~/.modelglot/teardown.txt` so that uv can remove the
  `modelglot` tool first.
- **Preserved components** are reported instead of removed: a drifted
  installation and an artifact whose ownership record is missing are both
  preserved and listed by the uninstaller.
- **Docs** for the user-visible behaviour live in `docs/uninstall.md`.

## Release changes to the pipeline

Changes to the release system require focused contract tests and the complete
local CI sequence:

```bash
uv run --locked pytest \
  tests/scripts/test_version_policy.py \
  tests/scripts/test_release_workflow.py \
  tests/scripts/test_publish_release.py \
  tests/scripts/test_release_package.py
```

Then run:

```bash
./scripts/ci.sh
```

```powershell
.\scripts\ci.ps1
```

Do not publish while validating a release-system change. Merge and test the
pipeline change first, then perform the separately authorized release.
