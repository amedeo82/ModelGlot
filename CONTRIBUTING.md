# Contributing

Thanks for helping improve ModelGlot. Keep changes focused, test the behavior you change, and preserve the public Claude Code and Codex workflows.

## Coding Agents

Coding agents and other automated contributors working in this repository must follow the root [`AGENTS.md`](AGENTS.md). It defines the project invariants, change classification, testing requirements, release-intent rules, and boundaries around publication and other external side effects.

## Before Opening A Pull Request

- Standalone documentation PRs are reserved for the repository owner.
- Include relevant README and other documentation updates with production code changes. These accompanying updates do not require a separate issue.
- Do not open Docker integration pull requests.
- For bugs, include every model mapping, the active model when the failure occurred, the complete error, and reproducible steps.
- Add focused tests for behavior changes and relevant edge cases.

## Pull Request Titles

Changes to `assets/`, `scripts/`, `src/`, `pyproject.toml`, or `uv.lock` require a title starting with `patch: `, `minor: `, or `major: ` followed by a description. Use exactly one space after the colon.

PRs without changes to those paths must not use a release prefix. Do not edit version numbers. Publishing calculates the version after merge, creates its Git tag, and publishes to PyPI and GitHub Releases. Maintainers should follow the complete bootstrap, release, retry, and recovery procedure in [`docs/releasing.md`](docs/releasing.md).

## Development Setup

Install [uv](https://docs.astral.sh/uv/), then run directly from the checkout. uv automatically installs the Python version required by the project.

```bash
git clone --branch main https://github.com/amedeo82/ModelGlot.git
cd ModelGlot
uv run modelglot-server
```

Use `uv run` for Python commands. Do not run the project with a global Python interpreter.

## Quality Checks

Run the complete local CI sequence before opening a pull request:

```bash
./scripts/ci.sh
```

```powershell
.\scripts\ci.ps1
```

Useful iteration flags are `--only`, `--skip`, and `--dry-run` on macOS/Linux, or `-Only`, `-Skip`, and `-DryRun` in PowerShell.

Before repeating a full local-CI diagnosis, consult [`docs/local-ci-troubleshooting.md`](docs/local-ci-troubleshooting.md). It records the known Windows Playwright parallel-startup failure, a fast triage procedure, controlled-worker commands, CI shard replay, and artifact cleanup.

On Windows, pytest-xdist automatically runs at most four workers in every test tree, so `-n auto` cannot exhaust the machine. Use `-n 0` for focused runs and for verifying that a parallel failure is not a real regression.

Individual repair and test commands:

```bash
uv run ruff format
uv run ruff check --fix
uv run pyrefly check
uv run pytest -v --tb=short
uv run pytest <path> -n 0 -v --tb=short
```

Pyrefly warnings fail the check. GitHub CI runs Ruff in check-only mode and also bans `# type: ignore`, `# ty: ignore`, `# pyrefly: ignore`, and legacy annotation workarounds. Fix underlying typing and import-boundary problems instead of suppressing them.

## Project Documentation

### Architecture and backlog

- [`docs/implementation-plan-index.md`](docs/implementation-plan-index.md) is the master index for implementation status, remaining work, dependencies, and delivery order across all active plans.
- [`docs/architecture-analysis.md`](docs/architecture-analysis.md) records the architecture map, quality findings, and the measurement snapshot.
- [`docs/implementation-plan.md`](docs/implementation-plan.md) converts those findings into ordered implementation steps with current status, acceptance criteria, and traceability.
- [`docs/component-lifecycle-implementation-plan.md`](docs/component-lifecycle-implementation-plan.md) tracks the ownership-aware lifecycle of RTK, Headroom, Cua Driver, and the installation components.

### Release management

- [`docs/releasing.md`](docs/releasing.md) documents release prerequisites, version intent, the initial ModelGlot bootstrap, ordinary releases, retries, recovery, and verification.
- [`docs/uninstall.md`](docs/uninstall.md) documents the ownership rules and reversible teardown used by the installers, uninstallers, and `modelglot-cleanup`.

### CI and testing

- [`docs/local-ci-troubleshooting.md`](docs/local-ci-troubleshooting.md) documents fast diagnosis of local CI failures, the known Windows Playwright startup contention pattern, CI shard replay, and generated-artifact cleanup.

### Model discovery and pickers

- [`docs/model-display-names-analysis.md`](docs/model-display-names-analysis.md) and [`docs/model-display-names-implementation-plan.md`](docs/model-display-names-implementation-plan.md) document the implemented shared Terminal/Desktop descriptive-title path.
- [`docs/claude-terminal-model-display-names-analysis.md`](docs/claude-terminal-model-display-names-analysis.md) and [`docs/claude-terminal-model-display-names-implementation-plan.md`](docs/claude-terminal-model-display-names-implementation-plan.md) cover the remaining Terminal discovery compatibility and verification work.
- [`docs/model-picker-metadata-research.md`](docs/model-picker-metadata-research.md) records the proposed picker metadata enrichment.
- [`docs/model-picker-info-enrichments.md`](docs/model-picker-info-enrichments.md) summarizes the candidate model information and its presentation constraints.
- [`docs/admin-model-picker-enrichment-analysis.md`](docs/admin-model-picker-enrichment-analysis.md) records the implemented Admin model-picker enrichment design.
- [`docs/admin-model-picker-enrichment-implementation-plan.md`](docs/admin-model-picker-enrichment-implementation-plan.md) tracks the implementation, verification results, and the approved catalog-metadata contract.
- [`docs/hot-to-use-models.dev.md`](docs/hot-to-use-models.dev.md) documents the models.dev endpoints and usage.

### Admin provider catalog

- [`docs/admin-provider-classification-implementation-plan.md`](docs/admin-provider-classification-implementation-plan.md) tracks the proposed provider classification, badges, search, and filters for the Admin provider catalog.

### Token optimization and usage

- [`docs/token-optimization-admin-analysis.md`](docs/token-optimization-admin-analysis.md) records the original measurement analysis and the shipped persistence/Admin deltas.
- [`docs/token-optimization-admin-implementation-plan.md`](docs/token-optimization-admin-implementation-plan.md) tracks the implemented S0–S4.2 dashboard, usage, trends, and export work; S4.3 approximate cost estimation remains deliberately disabled.

### Code sessions and web tools

- [`docs/code-sessions.md`](docs/code-sessions.md) documents the implemented browser Code-session workflow, Admin API, persistence model, and current limitations.
- [`docs/web-tools.md`](docs/web-tools.md) documents the implemented web-search/web-fetch contract, Admin controls, and SSRF egress policy.

### Desktop integrations

- [`docs/claude-desktop-modelglot-profile.md`](docs/claude-desktop-modelglot-profile.md) documents the implemented ModelGlot-owned Claude Desktop 3P profile, its user-visible improvements and optional Composio/Microsoft 365 MCP provisioning.
- [`docs/chatgpt-desktop-codex-desktop-integration-analysis.md`](docs/chatgpt-desktop-codex-desktop-integration-analysis.md) and [`docs/chatgpt-desktop-codex-desktop-integration-implementation-plan.md`](docs/chatgpt-desktop-codex-desktop-integration-implementation-plan.md) cover the shared Codex CLI/Codex IDE extension/ChatGPT desktop app integration, its implemented deltas, and the remaining live qualification work.
- [`docs/claude-desktop-gateway-login-analysis.md`](docs/claude-desktop-gateway-login-analysis.md) and [`docs/claude-desktop-gateway-login-implementation-plan.md`](docs/claude-desktop-gateway-login-implementation-plan.md) cover the proposed reversible Claude Desktop gateway/login lifecycle and the implemented managed-connector configuration.
- [`docs/claude-desktop-1m-context-and-official-marketplace.md`](docs/claude-desktop-1m-context-and-official-marketplace.md) records the implemented Desktop 3P 1M-context preference and official marketplace configuration, and the verified design for one-time Claude.ai import.
- [`docs/claude-desktop-connectors-analysis.md`](docs/claude-desktop-connectors-analysis.md) and [`docs/claude-desktop-connectors-implementation-plan.md`](docs/claude-desktop-connectors-implementation-plan.md) define the consolidated local-connector restoration contract, delivery waves, ownership-safe rollback, and live qualification gates.
- [`docs/desktop-client-integration-gaps-implementation-plan.md`](docs/desktop-client-integration-gaps-implementation-plan.md) tracks the live Codex qualification, reversible Claude Desktop lifecycle, Antigravity Admin/smoke/catalog gaps, and centralized client version requirements without duplicating the specialist plans.
- [`docs/Anthropic marketplace vs Composio.html`](docs/Anthropic%20marketplace%20vs%20Composio.html) provides the visual comparison of the Anthropic plugin marketplaces and the managed Composio connector.
- [`docs/desktop-branded-notifications-analysis.md`](docs/desktop-branded-notifications-analysis.md) records the implemented Windows and macOS notification paths and the remaining live acceptance work.
- [`docs/windows-launcher-interrupt-cleanup.md`](docs/windows-launcher-interrupt-cleanup.md) records the resolved Windows native-client `Ctrl+C` cleanup contract.

Read the relevant project documents before proposing changes to the request path, provider layer, desktop integrations, model pickers, or CI configuration.

## Project Standards

- Target Python 3.14 and rely on native lazy annotations; do not add `from __future__ import annotations`.
- Python 3.14 supports multiple exception types without parentheses, such as `except TypeError, ValueError:`.
- Keep shared Anthropic protocol behavior under `src/modelglot/core/anthropic/` rather than importing utilities from another provider.
- Keep provider-specific configuration in the provider that owns it.
- Remove dead compatibility code when completing migrations unless preserving a published interface is explicitly required.
