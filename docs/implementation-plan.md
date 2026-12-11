# Implementation Plan: Architecture Analysis Backlog

Status: active backlog; step statuses revalidated read-only on 2026-12-10
Input: [`architecture-analysis.md`](architecture-analysis.md) (findings F-01 … F-12)
Audience: maintainers and contributors

This plan converts every finding of the architecture analysis into an ordered, reviewable
implementation step. Steps are grouped in waves; waves are sequenced, individual steps inside
a wave are independent and may run in parallel.

## Current Step Status

Status values reflect the committed tree at `3dfac7aa`. **Open** means the acceptance criteria are
not evidenced in this tree; **Partially complete** means a substantial named part exists. The
revalidation was static and read-only: historical test totals are not presented as current
collection results, and each step's acceptance criteria remain authoritative.

| Step | Status | Evidence / remaining work |
| --- | --- | --- |
| S0.1 | Open | Coverage and versioned performance budgets are not recorded. Pytest/Playwright duration artifacts and balanced shards now exist, but they are not a coverage gate or performance baseline. |
| S1.1 | Open | `MODELGLOT_HOST` still defaults to `0.0.0.0` and proxy authentication still defaults to disabled. |
| S1.2 | Open | `pytest-cov` is installed, but coverage is neither configured nor gated. |
| S1.3 | Partially complete | `.github/dependabot.yml` exists; vulnerability scanning, security-focused SAST, dependency review, and release SBOM remain absent. |
| S1.4 | Open | `requires-python` remains pinned to `==3.14.10`, with no secondary Python CI job. |
| S1.5 | Partially complete | The README documents network exposure, proxy authentication, installer options, web-tool egress controls, and Code sessions. `SECURITY.md` and a complete environment reference are still absent. |
| S2.1 | Partially complete | Equivalent transport, admission, history-replay, and Code-session coverage exists, but the four characterization suites named in this step are not present. Current contract-test totals were not recollected. |
| S2.2 | Open | `providers/openai_chat/transport.py` remains a single 958-line module. |
| S2.3 | Open | `providers/admission.py` remains a single 1 165-line module, despite extracted capacity/policy/registry/timing helpers. |
| S2.4 | Open | `application/code_sessions/service.py` (1 196 lines) and `core/history_replay.py` (1 336 lines) remain unsplit. |
| S2.5 | Open | Four HTTP stacks remain. The central classifier still imports concrete `httpx`/`httpx2`/OpenAI exceptions; no neutral `providers/transport` adapter exists. |
| S2.6 | Open | 162 textual `except Exception` sites remain in 65 files and Ruff's `BLE` rule is not enabled. |
| S2.7 | Partially complete | Frozen declarative profile objects, a registry, profile-driven transport, and catalog/profile parity tests exist. Dedicated incomplete/malformed-profile contract coverage remains unproven. |
| S3.1 | Partially complete | Durable request/attempt usage, Admin JSON/CSV reports, and token-optimization reporting exist. `/metrics`, TTFT, latency histograms, and an instrumented smoke latency budget remain absent. |
| S3.2 | Open | No OpenTelemetry dependencies, exporters, instrumentation, trace-context propagation, or `/metrics` route is present. |
| S3.3 | Open | No nightly workflow exists; the live smoke and macOS desktop suites remain local-only. |
| S3.4 | Open | The complete environment reference and failure-to-remediation guide are absent. |
| S3.5 | Open | `grpcio-tools` remains a runtime dependency; `json5` is used in one source module and SQLAlchemy remains in runtime. |

---

## 0. Ground Rules

These apply to every step in this plan.

1. **One finding focus per pull request.** Steps below propose one PR each, except where a
   step explicitly states that a single PR must cover several changes to stay coherent.
2. **PR title prefixes are mandatory** for any change touching `assets/`, `scripts/`, `src/`,
   `pyproject.toml`, or `uv.lock`: exactly one of `patch: `, `minor: `, or `major: ` followed by
   a description. Choose the intent from the release policy in `CONTRIBUTING.md:17-21`; behavior
   or packaging changes are not automatically `minor:`.
3. **CI/local parity.** Any new local check must be mirrored in `scripts/ci.sh`,
   `scripts/ci.ps1`, and `.github/workflows/tests.yml`, and the parity itself must be covered by
   `tests/scripts/test_ci_scripts.py`.
4. **No suppression shortcuts.** `# type: ignore`, `# ty: ignore`, `# pyrefly: ignore`, and
   `from __future__ import annotations` remain banned (`CONTRIBUTING.md:63`).
5. **Tests accompany behavior.** Every step lists the tests it adds. New behavior requires
   focused tests plus edge cases, not only modified existing tests.
6. **Documentation ships with code.** README/CONTRIBUTING updates go in the same PR as the
   code they describe. Maintain these documents with related production changes, or use an
   owner-approved standalone documentation PR under `CONTRIBUTING.md:11-12`.
7. **Contract invariants hold.** New modules must respect the import boundaries asserted by
   `tests/contracts/test_import_boundaries.py` and, where a feature is added, declare a test
   owner in the feature manifest (`tests/contracts/test_feature_manifest.py:28`).
8. **No version edits.** Versions are computed and published by the release pipeline
   (`CONTRIBUTING.md:17`); steps never touch version strings.

Effort estimates are rough developer-days for a contributor already familiar with the
codebase.

---

## Wave 0 — Baseline (before any behavior change)

### S0.1 — Measure the current state

**Goal.** Establish objective baselines so later steps can prove improvement.

**Changes.** No source change. Run and record in `docs/implementation-plan.md` (or a
companion table):

- `uv run pytest --cov=src/modelglot --cov-report=term-missing --cov-report=xml`
  → total coverage and the per-module table for the uncovered modules listed in F-02;
- `uv run pytest --durations=25` → slowest tests (input for the sharding review);
- `uv run ruff check --statistics` and `uv run pyrefly check` → current warning counts;
- `uv pip list --outdated` / `uv lock --upgrade --dry-run` → dependency drift.

**Acceptance.** The coverage number is recorded and becomes the initial `fail_under` in S1.2.
If the total is already high, S1.2 still proceeds: the point is the *measurement*, not the
number.

**Effort.** 0.5 day.

---

## Wave 1 — Security and measurability (priority: highest)

### S1.1 — Fail-closed server binding and authentication default

**Finding.** F-01 (Critical). **Risk addressed.** Unauthenticated network exposure of the
generation API on default installations.

**Design decision to make first.** Two candidate semantics:

- *Option A (recommended):* `HOST` defaults to `127.0.0.1`; the server refuses to start when
  the effective host is not loopback and `PROXY_AUTH_ENABLED` is false, unless an explicit
  opt-out is set.
- *Option B:* keep `0.0.0.0` but always require authentication when the host is not loopback.

Option A is preferred because it is safe by default and still allows deliberate LAN exposure
through explicit configuration.

**Changes.**

- `src/modelglot/config/settings.py` — change the `host` default to `127.0.0.1`.
- `src/modelglot/config/settings.py` — add a model validator that rejects
  the combination "non-loopback host + authentication disabled" unless
  `MODELGLOT_ALLOW_UNAUTHENTICATED_BINDING=1` is present; reject a default token (`modelglot`) when
  authentication is enabled unless the operator explicitly accepts it
  (e.g. `MODELGLOT_ALLOW_DEFAULT_AUTH_TOKEN=1`).
- `src/modelglot/cli/commands.py` — log the effective exposure at startup:
  bind address, whether authentication is enabled, and a warning when the port is reachable
  from non-loopback interfaces.
- `src/modelglot/cli/doctor.py` — extend the diagnostic output with the same three
  facts so `modelglot-doctor` can surface an insecure setup.
- `src/modelglot/config/paths.py` / `config/loader.py` — no change expected; only
  register the new settings if they are not already covered by the managed-config schema.
- `README.md` — new "Network exposure and authentication" section stating the defaults, the
  refusal behavior, and how to opt out.

**Tests.**

- `tests/config/test_config.py` (extend) or new `tests/config/test_server_binding.py`:
  - default settings expose `127.0.0.1`;
  - `HOST=0.0.0.0` with `PROXY_AUTH_ENABLED=false` raises a configuration error;
  - the same combination succeeds with the explicit opt-out;
  - `HOST=127.0.0.1` with authentication disabled is valid;
  - IPv6 loopback (`::1`) is recognized as loopback;
  - `HOST=192.168.1.10` with authentication enabled and a non-default token is valid;
  - the default token with authentication enabled is rejected unless explicitly accepted.
- `tests/cli/` — doctor output includes the exposure summary.

**Acceptance.**

- A fresh install cannot serve `/v1/messages` from another machine without an explicit,
  documented configuration change.
- The failure is a clear configuration error, not a silent bind.
- `modelglot-doctor` reports the effective exposure.
- README documents the contract.

**Risks.** Existing users who rely on LAN exposure will see a startup error. Mitigation: the
error message names the exact environment variables to set. Because this deliberately breaks
existing unauthenticated deployments, the change ships as `major:` with a release-note entry.

**PR title.** `major: Bind the proxy to loopback by default and refuse unauthenticated non-loopback exposure`

**Effort.** 1.5 days.

---

### S1.2 — Coverage measurement and ratcheting gate

**Finding.** F-02 (High).

**Changes.**

- `pyproject.toml` — add:
  ```toml
  [tool.coverage.run]
  source = ["src/modelglot"]
  branch = true
  omit = [
    "*/admin_static/*",
    "*/sqlite_migrations/*",
    "*/version.py",
  ]

  [tool.coverage.report]
  show_missing = true
  skip_covered = true
  fail_under = <value from S0.1>
  exclude_also = [
    "if TYPE_CHECKING:",
    "raise NotImplementedError",
    "\\.\\.\\.",
  ]
  ```
- `scripts/ci.sh` — add a `coverage` check id after `pytest`:
  `uv run pytest --cov=src/modelglot --cov-report=term-missing --cov-report=xml`.
  Update `CHECK_ORDER` (`:4`), the usage text (`:18`–`:26`), `valid_check_id` (`:73`),
  and `run_check` (`:173`–`:188`).
- `scripts/ci.ps1` — mirror the same check id and command; update the id list (`:19`–`:20`),
  usage text, and dispatch table (`:195`).
- `.github/workflows/tests.yml` — add a `coverage` job on Linux (single run, not sharded:
  coverage needs a whole-suite measurement) that uploads `coverage.xml` as an artifact and
  fails when the total drops below `fail_under`.
- `tests/scripts/test_ci_scripts.py` — update the assertions that pin `CHECK_ORDER`
  (`:65`), the PowerShell id list (`:117`, `:227`), and add a case asserting the new
  `coverage` command in both scripts.
- `docs/implementation-plan.md` — record the baseline and the ratchet schedule.

**Tests.** The script-parity tests above; a coverage smoke assertion that
`uv run pytest --cov ... --cov-report=xml` produces `coverage.xml`.

**Acceptance.**

- `pytest-cov` is actually exercised on every CI run and locally.
- A deliberate uncovered branch lowers the total and fails the gate.
- The `fail_under` value is raised in a follow-up commit each time the total improves
  (ratchet: never lower the threshold).

**Follow-up (inside the same wave).** Add direct unit tests for the modules identified as
uncovered in F-02, in this priority order: `messaging/trees/transaction.py`,
`messaging/safe_diagnostics.py`, `api/admin_security.py`, `api/admin_cache.py`,
`providers/endpoint.py`, `providers/openai_client.py`, `messaging/cli_event_constants.py`.
Suggested new files: `tests/messaging/test_tree_transaction.py`,
`tests/messaging/test_safe_diagnostics.py`, `tests/api/test_admin_security.py`,
`tests/providers/test_endpoint.py`.

**Risks.** Coverage can slow the suite: mitigate by measuring only `src/` with `branch = true`
and excluding static assets and migrations; keep the coverage job on one OS to avoid
tripling runtime.

**PR title.** `patch: Measure and gate test coverage in CI and local check scripts`

**Effort.** 1.5 days (0.5 gate + 1.0 targeted tests).

---

### S1.3 — Dependency and static analysis gates

**Finding.** F-03 (High).

**Changes.**

- `.github/workflows/tests.yml` — new job `security`:
  - dependency vulnerability scan: `uvx pip-audit` (or `uvx osv-scanner`) against
    `uv.lock`, failing the PR on high/critical findings;
  - static analysis: `uvx bandit -r src/modelglot -c pyproject.toml` with a
    configuration that matches the project's intentional patterns (FastAPI `Depends`,
    binding to `0.0.0.0` after S1.1, subprocess usage in the CLI layer);
  - optional: GitHub CodeQL for Python on the same workflow.
- `.github/dependabot.yml` — retain and verify the existing daily uv and GitHub Actions
  update schedules; no new Dependabot file is required.
- `.github/workflows/post-merge.yml` — generate an SBOM during publish and attach it to the
  GitHub Release (e.g. `uvx cyclonedx-py` or an equivalent pinned tool).
- `pyproject.toml` — optional `[tool.bandit]` configuration for the accepted exceptions.

**Tests.** The workflow itself is the test: run it once on a branch that intentionally
introduces a known-vulnerable pin to confirm it fails, then revert.

**Acceptance.** A PR that introduces a known-vulnerable dependency fails the `security` job;
the scan runs on every PR; the SBOM is attached to releases.

**Risks.** Third-party scanners can be noisy; pin their versions with `uvx <tool>@<version>`
and configure an explicit allowlist with a comment explaining each entry.

**PR title.** `patch: Add dependency vulnerability scanning, SAST, and release SBOM`

**Effort.** 1 day.

---

### S1.4 — Relax the Python floor to a compatible range

**Finding.** F-04 (High).

**Changes.**

- `pyproject.toml:12` — `requires-python = ">=3.14,<3.15"`.
- `uv.lock` — regenerate (`uv lock`) so `requires-python` matches;
  `tests/contracts/test_uv_policy.py:88`–`:92` asserts this equality and must stay green.
- `scripts/install.sh:1861` and `scripts/install.ps1:2369` — verify the parsing of
  `requires-python` still selects a valid interpreter; add a regression test if the parsing
  assumes an exact pin.
- `.github/workflows/tests.yml` — keep the pinned interpreter for the primary matrix and add
  a secondary job on the latest 3.14.x to catch regressions early.
- `README.md:11` — badge text unchanged (`3.14`), no change required; verify.

**Tests.** Update `test_python_lock_matches_package_requirement` in
`tests/contracts/test_uv_policy.py` to remove the current exact-pin regex assertion and require
both a declared non-exact range and equality with the lock requirement. Update installer
extraction in `scripts/install.sh` and `scripts/install.ps1` accordingly.

**Acceptance.** `pip install modelglot` succeeds on 3.14.x other than 3.14.10;
`uv lock --check` passes; installers still resolve an interpreter.

**Risks.** Low. Widening the range may surface interpreter differences; the extra CI job
contains that risk.

**PR title.** `minor: Support the full Python 3.14 patch range`

**Effort.** 0.5 day.

---

### S1.5 — Security documentation and environment reference

**Finding.** F-01, F-11.

**Changes.**

- New `SECURITY.md` at the repository root: supported versions, exposure model
  (loopback default, authentication, Admin isolation), how to report a vulnerability, and
  the non-supported usage of the proxy as an internet-facing service.
- `README.md` — complete environment-variable reference table (name, default, effect,
  sensitive or not), generated from the `Settings` model where practical, plus the
  "Network exposure and authentication" section introduced in S1.1.
- `docs/architecture-analysis.md` and `docs/implementation-plan.md` land with this step or
  with S1.1, per Ground Rule 6.

**Acceptance.** A user can answer "is my proxy reachable from the network?" by reading the
README alone.

**Effort.** 1 day.

---

## Wave 2 — Structural debt reduction (priority: medium)

### S2.1 — Characterization tests before refactoring

**Goal.** Enable safe refactoring of the largest modules.

**Changes.** New test files, no production change:

- `tests/providers/test_openai_chat_transport_contract.py` — covers stream creation,
  retry corrections, and per-protocol routing (`providers/openai_chat/transport.py`).
- `tests/providers/test_admission_contract.py` — covers backoff bounds, `Retry-After`
  parsing, half-open probe election, and credential isolation
  (`providers/admission.py`, `providers/recovery_policy/timing.py`).
- `tests/core/test_history_replay_contract.py` — covers reasoning replay and history
  negotiation (`core/history_replay.py`).
- `tests/application/test_code_sessions_contract.py` — covers the session lifecycle
  (`application/code_sessions/service.py`).

**Acceptance.** The new tests fail if a behavior in the corresponding module changes
(deliberately mutating a constant in a scratch branch is the recommended verification).

**Effort.** 2 days.

---

### S2.2 — Split `providers/openai_chat/transport.py`

**Finding.** F-05. Target: 958 lines → modules under 600 lines each.

**Proposed layout.**

- `providers/openai_chat/transport/__init__.py` — public surface re-exports.
- `providers/openai_chat/transport/request.py` — request building and body policy.
- `providers/openai_chat/transport/stream.py` — stream creation and lifecycle.
- `providers/openai_chat/transport/retry.py` — retry corrections.
- `providers/openai_chat/transport/output.py` — the Chat presenter.
- `providers/openai_chat/transport/protocols.py` — the per-protocol branches.

**Constraints.** No public import path may change; the existing tests import from the
package, so keep `providers.openai_chat.transport` importable as before. `core/` must not
import provider internals (`CONTRIBUTING.md:118`).

**Acceptance.** All tests green, module sizes reduced, no new `except Exception`, and the
import-boundary contract test still passes.

**PR title.** `patch: Split the OpenAI Chat transport into focused modules`

**Effort.** 3 days.

---

### S2.3 — Split `providers/admission.py`

**Finding.** F-05. Target: 1 165 lines → four modules.

- `providers/admission/controller.py` — `ProviderAdmissionController` orchestration.
- `providers/admission/episode.py` — recovery episode state and half-open probe election.
- `providers/admission/backoff.py` — backoff computation and `Retry-After` parsing.
- `providers/admission/state.py` — `ProviderExecutionState`, `ProviderFailureDecision`.

**Acceptance.** Behavior identical; the admission contract tests from S2.1 pass unchanged.

**Effort.** 2 days.

---

### S2.4 — Split `application/code_sessions/service.py` and `core/history_replay.py`

**Finding.** F-05.

- `application/code_sessions/service.py` (1 196 lines, 66 functions) →
  `service.py` (orchestration), `lifecycle.py`, `permissions.py`, `events.py`.
- `core/history_replay.py` (1 336 lines) → `history_replay/__init__.py`,
  `replay.py`, `negotiation.py`, `opaque.py`.

**Acceptance.** Module sizes under 600 lines; contract tests from S2.1 unchanged.

**Effort.** 3 days.

---

### S2.5 — Unify the HTTP transport error taxonomy

**Finding.** F-06.

**Design.** Introduce a small adapter layer, e.g. `providers/transport/`, that wraps the
HTTP client used by the provider and exposes one exception vocabulary:

- `TransportTimeout`, `TransportNetworkError`, `TransportProtocolError`,
  `TransportStatusError` — mapped from `httpx`, `httpx2`, `aiohttp`, and `requests`.

**Changes.**

- New `providers/transport/errors.py`, `providers/transport/base.py`.
- `providers/failure_classification/classifier.py` and `providers/canonical_failures.py` —
  classify on the new vocabulary.
- `providers/runtime/discovery.py` — use the same neutral exception mapping.
- `providers/openai_client.py`, `providers/openai_chat/client.py`,
  `providers/github_copilot/provider.py` — wrap their clients with the adapter.
- Migration order (one PR per provider family, each independently revertible):
  1. OpenAI Chat/Responses and custom providers (largest usage);
  2. Anthropic Messages transport and passthrough;
  3. Vertex, Gemini, Copilot, Codex, remaining vendor clients.

**Acceptance.** No provider module imports two different HTTP client libraries for the same
concern; `providers/failure_classification/classifier.py` no longer needs to know the concrete
client library; the failure-classification tests (`tests/providers/test_failure_classification.py`)
are extended with one case per transport error type.

**Risks.** Retry classification changes are the dangerous part: the mapping must preserve the
current retryable/non-retryable matrix exactly, verified by the existing policy tests before
any provider migration.

**Effort.** 5 days (1 design + 4 migration).

---

### S2.6 — Ban broad exception handling in the failure-sensitive paths

**Finding.** F-07.

**Changes.**

- `pyproject.toml` — enable ruff's `BLE` rule set; where a broad catch is genuinely needed,
  require an explicit `# noqa: BLE001` plus a reason, and keep the existing
  "no suppressions" ban limited to type-checker suppressions so this does not conflict.
- Migrate the hotspots: `application/code_sessions/service.py` (13),
  `providers/github_copilot/sdk.py` (11), `messaging/workflow.py` (7),
  `providers/openai_chat/transport.py` (1), `runtime/provider_manager.py` (5), and
  `api/admin_routes.py` (5).
  Each broad catch becomes either a typed `ExecutionFailure` (`core/failures.py:23`) or a
  narrow exception tuple.
- `providers/transport` (from S2.5) becomes the canonical place for transport error mapping,
  removing many of the generic catches.

**Acceptance.** `ruff check` fails on a newly introduced broad catch; the migrated modules
contain no unqualified `except Exception`; failure classification tests cover the new
typed failures.

**Effort.** 3 days.

---

### S2.7 — Complete the declarative vendor-profile boundary

**Finding.** F-08.

**Current state.** Frozen `OpenAIChatProfile` and `OpenAIModelListing` objects, the
`OPENAI_CHAT_PROFILES` registry, profile-driven transport, and catalog/profile parity tests are
already implemented. Responses tool adaptation has no vendor dispatch to convert.

**Remaining work.**

- Retain the existing declarative objects and registry; do not create a parallel profile system.
- Add focused malformed/incomplete-profile contract coverage, including parity with
  `config/admin/provider_manifest.py` and the feature manifest.
- Review specialized `OpenAIChatBehavior` subclasses for behavior that should be represented
  declaratively; do not require another shared-transport vendor branch.
- Remove the proposed Responses vendor-dispatch conversion from scope.

**Acceptance.** Malformed or incomplete profiles fail deterministic contract checks; adding a
vendor still requires no shared transport edit.

**Effort.** 1–2 days.

---

## Wave 3 — Operability and documentation (priority: medium/low)

### S3.1 — Prometheus metrics endpoint

**Finding.** F-09.

**Current state.** `application/usage_events.py`, `api/request_outcomes.py`, and
`runtime/usage_events_sqlite.py` already provide durable request/attempt accounting and Admin
JSON/CSV reporting. Do not create a second independent request-attempt registry.

**Remaining changes.**

- New `api/metrics_routes.py` exposing `GET /metrics` in Prometheus text format, restricted
  to loopback callers using the existing helper in `api/admin_security.py`.
- Add a small Prometheus facade over the existing accounting path for requests by protocol and
  provider, retries by reason, fallbacks, failure kinds, and tokens in/out.
- Add TTFT and request-duration histograms at the existing execution/stream boundaries:
  `application/execution.py`, `application/model_fallback/runner.py`, and
  `api/response_streams.py`.
- `api/routes.py` — register the route; `api/app.py` — no change if the router is included the
  same way as the Admin router.

**Tests.** `tests/api/test_metrics_routes.py`: counters increment on a stubbed request, the
endpoint rejects non-loopback callers, the output is valid Prometheus exposition format, and
Admin usage accounting remains the single request/attempt record.

**Acceptance.** A request through the proxy is attributable to provider, model, protocol,
attempts, TTFT, and latency buckets without duplicating the durable usage registry.

**Effort.** 2 days.

---

### S3.2 — Optional distributed tracing

**Finding.** F-09.

**Changes.**

- New optional extra `telemetry = ["opentelemetry-api", "opentelemetry-sdk",
  "opentelemetry-exporter-otlp-proto-http"]` in `pyproject.toml`.
- `core/trace.py` becomes the span factory; the request correlation id
  (`api/request_ids.py`) is used as the trace/span id so logs and traces join.
- Tracing is off unless `OTEL_EXPORTER_OTLP_ENDPOINT` is configured; no behavior change when
  the extra is not installed.

**Acceptance.** With the extra installed and an endpoint configured, one span per request with
provider and model attributes; without it, zero overhead beyond the existing loguru context.

**Effort.** 2 days.

---

### S3.3 — Nightly execution of the live suites

**Finding.** F-10.

**Changes.**

- New workflow `.github/workflows/nightly.yml`: on a schedule and on manual dispatch, run
  `smoke/` on Linux and macOS and the macOS desktop build/test.
- Mark the job `continue-on-error: false` but publish a summary that distinguishes
  "environment failure" (network, missing binary, rate limit) from "code failure" by
  parsing the failure category; the nightly job does not block PR merges.
- `smoke/README.md` — document the nightly schedule and how to reproduce locally.

**Acceptance.** A scheduled run covers the smoke suite and the macOS desktop lifecycle every
night; the result is visible in the Actions tab without affecting PR status.

**Effort.** 2 days.

---

### S3.4 — User-facing diagnostics guide and env reference

**Finding.** F-11.

**Changes.**

- `README.md` — "Diagnosing failures" section mapping the error messages and failure kinds
  emitted by `providers/failure_classification/classifier.py` and `core/failures.py` to concrete
  user actions (missing key, model not found, quota exhausted, context window exceeded,
  provider cooldown).
- `modelglot-doctor` output extended with the same mapping (shared with S1.1 to avoid duplication).

**Effort.** 1 day.

---

### S3.5 — Dependency hygiene

**Finding.** F-12.

**Changes.**

- `pyproject.toml:38` — move `grpcio-tools` to `[dependency-groups].dev` (it has no runtime
  usage).
- Replace `tomlkit` (1 file) and `json5` (2 files) usage with `tomllib` / `json` where the
  used features allow it; otherwise document why they remain.
- Reassess `sqlalchemy` usage in `runtime/sqlite_database.py`: keep it if the pooling and
  migration behavior is required, otherwise reduce to `sqlite3`.

**Acceptance.** The runtime dependency list shrinks, `uv lock` regenerates, all tests pass, and
the install footprint decreases measurably (record the before/after install size).

**Effort.** 1 day.

---

## Traceability Matrix

| Finding | Severity | Steps | Wave |
| --- | --- | --- | --- |
| F-01 Unauthenticated default exposure | Critical | S1.1, S1.5 | 1 |
| F-02 Coverage never measured | High | S0.1, S1.2 | 0–1 |
| F-03 No SAST/dependency gate | High | S1.3 | 1 |
| F-04 Exact Python patch pin | High | S1.4 | 1 |
| F-05 Oversized core modules | Medium | S2.1, S2.2, S2.3, S2.4 | 2 |
| F-06 Four HTTP stacks | Medium | S2.5 | 2 |
| F-07 Broad exception handling | Medium | S2.6 | 2 |
| F-08 Provider-profile completeness and residual specialized behavior | Medium | S2.7 | 2 |
| F-09 Prometheus/TTFT/histogram/OpenTelemetry instrumentation | Medium | S3.1, S3.2 | 3 |
| F-10 Live suites absent from CI | Medium | S3.3 | 3 |
| F-11 Documentation gaps | Low | S1.5, S3.4 | 1, 3 |
| F-12 Dependency hygiene | Low | S3.5 | 3 |

Every finding maps to at least one step; no finding is dropped.

---

## Definition of Done (per step)

A step is complete when:

1. the full local check sequence passes: `./scripts/ci.sh` (Windows: `.\scripts\ci.ps1`);
2. CI is green on the pull request, including the new jobs introduced by the step;
3. focused tests exist for the new behavior and the listed edge cases;
4. documentation shipped in the same pull request;
5. the pull-request title carries the correct release prefix;
6. `tests/contracts/` remains green, including import boundaries and the feature manifest;
7. the step's outcome is recorded in this document (measured numbers where the step defines
   a metric).

---

## Key Performance Indicators

| Indicator | Baseline | Target |
| --- | --- | --- |
| Measured line coverage | unknown (S0.1) | measured, with a rising `fail_under` |
| Non-loopback exposure without auth on a default install | possible | impossible |
| F-05 generation-path modules over 600 lines | 5 (transport, history replay, Code service, admission, provider manager) | 0 |
| Distinct HTTP client stacks used by providers | 4 | 1 |
| Unqualified `except Exception` in provider and application layers | 18 files / 50 sites | 0 in touched modules, BLE enabled |
| Security gates on pull requests | 0 | dependency scan + SAST |
| Live suites executed by automation | 0 | nightly |
| Metrics available for provider/model attribution | Durable Admin JSON/CSV; no Prometheus export | `/metrics` (loopback-only) |

---

## Risk Register

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| S1.1 breaks users relying on LAN exposure | Medium | Medium | Explicit, actionable error; documented opt-out; `major:` release note |
| Coverage gate flakes because of environment-dependent tests | Low | Medium | Exclude the known environment-dependent modules from the gate; `tmp_path_retention_policy = "failed"` already preserves diagnostics |
| S2.5 changes retry classification | Medium | High | Migrate one provider family per PR; keep the existing policy tests green before each migration |
| S2.2–S2.4 refactors introduce subtle regressions | Medium | High | Characterization tests first (S2.1); no public import path changes; migrate behind the existing contract tests |
| SAST/dependency scanners produce noise | Medium | Low | Pin tool versions; explicit allowlist with per-entry rationale |
| Nightly job failures become noise | Medium | Low | Separate scheduled workflow; failure classification in the summary |
| Upstream `httpx2` API churn | Low | Medium | Adapter layer (S2.5) isolates the dependency behind one module |

---

## Sequencing Notes

- **S0.1 must precede S1.2** — the coverage threshold is a measured value, not a guess.
- **S1.1 should merge first among Wave 1 items** — it is the only Critical finding and the
  change alters observable behavior.
- **S1.2 and S1.3 are independent** and can proceed in parallel by different contributors.
- **S2.1 gates S2.2, S2.3, and S2.4** — do not start the splits before the characterization
  tests land.
- **S2.5 and S2.6 interact** — S2.6 removes broad catches that S2.5 would otherwise need to
  preserve; land S2.5 first, then S2.6 against the adapter vocabulary.
- **S3.1 benefits from S2.5** — the metrics taxonomy should use the unified transport error
  vocabulary rather than the current duplicated one.
