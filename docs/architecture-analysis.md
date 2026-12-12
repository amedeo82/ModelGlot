# Architecture Analysis and Improvement Backlog

Status: internal engineering document; baseline findings revalidated against the current tree
Scope: `modelglot` at commit `3dfac7aa`, re-aligned on 2026-12-10
Audience: maintainers and contributors

This document preserves the static analysis that produced the architecture backlog and
records which findings remain open on `main`. It is the input to
[`implementation-plan.md`](implementation-plan.md), which turns every open finding into an
ordered implementation step. The revalidation was static and read-only; test totals and
runtime claims require a separate collection or CI run.

Related: [`../CONTRIBUTING.md`](../CONTRIBUTING.md) for the quality gate that every change in
this backlog must satisfy.

---

## 1. Method

The analysis was performed read-only against the checkout, using:

- static reading of `src/`, `tests/`, `e2e/`, `smoke/`, `scripts/`, `.github/workflows/`;
- file and function size measurements over `src/modelglot`;
- dependency-usage cross-checks between `pyproject.toml` and the actual imports;
- inspection of the CI check inventory and of its local mirror (`scripts/ci.sh`, `scripts/ci.ps1`).

Not covered by this pass: live provider traffic, the desktop GUI on Windows/macOS, the
`smoke/` live suite (installer downloads, native binary lifecycle), and runtime profiling.
Those are explicitly listed as gaps in §7.

---

## 2. System Overview

ModelGlot is a local ASGI application that exposes the Anthropic Messages, OpenAI
Chat Completions, OpenAI Responses, and Gemini GenerateContent wire protocols on one port and
routes each request to a configured upstream provider, translating protocols and tool calls in
both directions. The same runtime also owns a loopback Admin UI, local web server tools,
persistent browser-based Code sessions, messaging integrations, and desktop lifecycle
management.

### 2.1 Layers

| Layer | Package | Responsibility | Current size |
| --- | --- | --- | --- |
| HTTP surface | `src/modelglot/api/` | FastAPI app, auth, request validation, public SSE framing, Admin API | 32 modules |
| Use cases | `src/modelglot/application/` | Model routing, primary→fallback→recovery loop, web tools, code sessions, usage events | 29 modules |
| Providers | `src/modelglot/providers/` | Upstream clients, admission control, retry/cooldown, per-vendor transports | 139 modules |
| Protocol core | `src/modelglot/core/` | Wire models, protocol translation, tool-call buffering, failure model | 100 modules |
| Runtime | `src/modelglot/runtime/` | Composition root, resource ownership, SQLite/usage persistence, web-tool egress, integration state | 35 modules |
| Configuration | `src/modelglot/config/` | Validated settings, managed `.env`, provider catalog, Admin model | 31 modules |
| Client integration | `src/modelglot/cli/`, `harnesses/` | Server supervisor, launchers, per-client config patching | 73 modules |
| Messaging | `src/modelglot/messaging/` | Telegram/Discord front ends, transcript rendering, conversation trees | 54 modules |
| Updates | `src/modelglot/updater/` | Stable-release checks and native desktop update/reopen handling | 3 modules |

The totals include the package-root `__init__.py`. The composition root is single and explicit:
`runtime/bootstrap.py:50` (`build_asgi_app`).

Dependency direction is enforced by tests, not only by convention:
`tests/contracts/test_import_boundaries.py` asserts import boundaries, acyclicity, and unique
ownership of wire fields across the tree.

### 2.2 Request lifecycle

1. **Entry** — `cli/entrypoints.py:11` → `cli/commands.py` (`serve`) → `ServerSupervisor`.
   The host/port socket is reserved before the app is built (`cli/commands.py:305`), and
   uvicorn binds `settings.host` / `settings.port` (`cli/commands.py:334-337`).
2. **Routing** — `api/routes.py` dispatches per protocol
   (Gemini `:69`, Chat `:139`, Messages `:286`, Responses `:307`).
   `api/dependencies.py` authenticates (Bearer `:58`, Anthropic `x-api-key` `:84`,
   Gemini `:123`) with a constant-time comparison (`:152-168`).
3. **Lease** — every generative route acquires a runtime lease so provider configuration stays
   consistent for the whole response (`api/routes.py:179`, `:256`, `:146`, `:110`;
   implementation in `runtime/provider_manager.py:492`).
4. **Model resolution** — `application/routing.py` maps the requested model to an ordered
   list of provider/model candidates.
5. **Execution** — `application/execution.py:393-486` runs the shared execution loop:
   open candidate → stream → classify failure → retry, correct, fall back, or stop.
   Fallback decisions and execution are owned by `application/model_fallback/decision.py`
   and `application/model_fallback/runner.py`.
6. **Upstream** — provider transports issue the HTTP call. The OpenAI SDK is created with
   `max_retries=0` (`providers/openai_chat/client.py`) so that retry policy lives in one
   place (`providers/admission.py`).
7. **Delivery** — provider code emits neutral frames (`core/stream_output.py`); the API
   layer renders them in the client's protocol (`api/response_streams.py`). The first chunk
   is prefetched so upstream failures that occur before the first byte can still become a
   normal JSON error response.

### 2.3 Protocol translation

| From → To | Implementation |
| --- | --- |
| Messages → Chat | `core/anthropic/conversion.py` (including the tool-call reorder ledger) |
| Chat → Messages | `core/chat_completions/request.py` |
| Chat → Responses | `core/chat_completions/request.py` |
| Responses → Chat | `core/openai_responses/chat_request.py` |
| Responses → Messages | `core/openai_responses/messages_request.py` |
| Gemini → Chat/Messages/Responses | `core/gemini/request.py` |
| Native Messages stream → Chat/Responses/Gemini | `core/chat_completions/messages_stream.py`, `core/openai_responses/messages_stream.py`, `core/gemini/messages_stream.py` |
| Chat source → public protocols | `providers/openai_chat/stream_output.py` |

Tool calls are buffered until complete and valid: `core/tool_call_buffer.py`
(bounded to 16 MiB / 65 536 records), `core/anthropic/tool_calls.py`,
`core/chat_completions/tool_calls.py`.

### 2.4 Failure, retry, and recovery

- Retry classification is centralized in `providers/failure_classification/classifier.py`
  and `providers/canonical_failures.py`. Auth, bad request, and context-window overflow are
  not retryable.
- Admission controller: `providers/admission.py:506`, up to 5 total upstream tries per model
  by default (`config/constants.py`, `config/settings.py`), exponential backoff with jitter,
  and `Retry-After` parsing in `providers/recovery_policy/timing.py`.
- Coordinated recovery episode with a single half-open probe leader: `providers/admission.py`.
- A retry is only allowed while nothing has been delivered to the client:
  `providers/stream_recovery.py`. After delivery the recovery decision becomes
  `RESTART` / `CONTINUE` / `HANDOFF` / `STOP` (`core/stream_recovery.py`).
- Model/provider fallback is configured through `MODEL_FALLBACKS`
  (`config/model_refs.py:31-44`) and consumed by the application execution/fallback runners.

### 2.5 Observability and durable usage today

- Structured JSON logging via Loguru (`config/logging_config.py`), with explicit privacy
  switches for raw payloads, raw SSE events, messaging content, and error tracebacks
  (`config/settings.py`).
- Correlation identifiers and request lifecycle middleware (`api/request_ids.py`,
  `api/request_lifetime.py`).
- Health, root, models, token-count, and stop endpoints (`api/routes.py`).
- `RequestOutcomeMiddleware` finalizes one logical usage event per request and physical events
  for provider attempts (`api/request_outcomes.py`, `application/usage_events.py`). Records
  carry protocol, provider/model, execution/attempt identity, outcome, duration, failure
  category, and normalized token usage.
- SQLite migration v6 creates the durable usage schema with 30-day retention and a 50,000-row
  cap (`runtime/sqlite_migrations/v0006_usage_events.py`, `runtime/usage_events_sqlite.py`).
  Loopback Admin exposes usage JSON, CSV export, context occupancy, and separate RTK/Headroom
  summaries (`api/admin_routes.py:203-285`, `runtime/token_optimization.py`).
- Structured trace events exist (`core/trace.py`), but there is still **no Prometheus
  registry/export, `/metrics` route, TTFT/latency histogram, or OpenTelemetry export**.

### 2.6 Local web tools and Code sessions

The runtime contains two additional local application flows:

```mermaid
flowchart LR
    client[Claude Code] --> messages[/v1/messages]
    messages --> webtools[Web tool recognizer]
    webtools --> egress[SSRF-protected egress]
    egress --> public[(Public web)]

    admin[Loopback Admin UI] --> codeapi[/admin/api/code]
    codeapi --> code[Code session service]
    code --> sqlite[(SQLite)]
    code --> codex[Codex harness]
    codex --> events[SSE event feed]
    events --> admin
```

The web-tool path recognizes only the Anthropic server-tool shapes implemented by ModelGlot and
enforces scheme, DNS, private-address, redirect, and response-size limits. Automatic web search
can preserve ordinary custom tools alongside `web_search_20250305`. The Code-session path owns
session metadata and transcript state in SQLite, delegates execution to the Codex harness, and
projects live events to the browser over SSE. The user-facing contracts are documented in
[`code-sessions.md`](code-sessions.md) and [`web-tools.md`](web-tools.md).

### 2.7 Catalog presentation, integrations, and native updates

The optional models.dev source validates and atomically caches reduced titles, descriptions,
and provider-scoped presentation metadata (`providers/model_catalog_source.py`).
`ModelCatalogMetadata` carries canonical model identity, capabilities, modalities, limits,
release state, freshness, and open-weight facts (`config/model_catalog_metadata.py`).
Application title resolution applies curated overrides, cached titles, deterministic
heuristics, and duplicate disambiguation (`application/model_titles.py`). Provider logos reuse
packaged assets; only lab logos are downloaded and validated from models.dev.

`IntegrationService` owns asynchronous state and refresh workflows for VS Code, Claude VS
Code/Desktop, DeepSeek Harness Desktop, Codex, and JetBrains integrations (`runtime/integration_service.py`).
Harness-specific modules implement managed configuration and native onboarding under
`harnesses/`. The Claude Desktop profile can also merge explicit, opt-in Composio and Microsoft
365 managed-connector templates without storing OAuth tokens or Composio API keys. Native update
code validates the latest stable GitHub/PyPI release, requests confirmation, performs a detached
update, and reopens the desktop application (`updater/check.py`, `updater/desktop.py`).

---

## 3. Strengths to Preserve

These are quality assets; the backlog below must not regress them.

1. **Architecture is tested, not just documented.** `tests/contracts/` asserts import
   boundaries, graph acyclicity, wire-field ownership, and that every feature in the manifest
   has a declared test owner (`tests/contracts/test_feature_manifest.py`). The earlier total of
   404 collected contract tests is a historical baseline, not a current count.
2. **CI is unusually disciplined.** Multi-OS pytest and Playwright sharding uses measured
   durations, records missing timings, and publishes run-attempt duration inventories
   (`scripts/ci_shards.py`, `scripts/ci_timings.py`, `.github/workflows/tests.yml`). These are
   scheduling artifacts, not a coverage gate or a versioned performance budget. CI also retains
   Playwright traces, SHA-pins actions, sets `UV_MALWARE_CHECK=1` and
   `permissions: contents: read`, runs Pyrefly, and bans type-checker suppressions and legacy
   annotations. The local mirror `scripts/ci.sh` / `scripts/ci.ps1` is itself covered by
   `tests/scripts/test_ci_scripts.py`.
3. **Warning hygiene.** `filterwarnings = ["error"]` (`pyproject.toml`) with one narrowly
   scoped exemption.
4. **Security work already present.** SSRF guard with DNS pinning
   (`runtime/web_tools/egress.py`), loopback-only Admin with host/origin validation
   (`api/admin_security.py`), constant-time token comparison (`api/dependencies.py`), and
   `0600`/`0700` permissions for credentials, config, and SQLite
   (`config/env_migrations.py`, `runtime/sqlite_database.py`).
5. **Streaming correctness.** Bounded tool-call buffering, delivery tracking
   (`core/stream_delivery.py:11`), and a first-chunk prefetch that preserves error semantics.
6. **No leftover markers.** Zero `TODO`/`FIXME`/`HACK`/`XXX` occurrences in `src/`.

---

## 4. Findings

Severity scale: **Critical** (exploitable or data-loss risk in default configuration),
**High** (missing verification or blocks correct distribution), **Medium** (structural
maintenance cost or partial blind spots), **Low** (hygiene and documentation).

### F-01 — Critical — Default configuration exposes an unauthenticated proxy on all interfaces

`config/settings.py:371` sets `host` default `"0.0.0.0"`; `config/settings.py:376-379` sets
`proxy_auth_enabled` default `False`; `config/settings.py:380-383` sets the token default to the
well-known value `"modelglot"`. The binding is applied at `cli/commands.py:348-349` and the
socket is reserved at `cli/commands.py:317`.

Result: on a default installation, every generative endpoint — `POST /v1/messages`
(`api/routes.py:286`), `POST /v1/responses` (`api/routes.py:307`),
`POST /v1/chat/completions` (`api/routes.py:139`), Gemini generate/stream
(`api/routes.py:69`) — is reachable from the whole local network without authentication, and
the configured upstream API keys are spendable through it. The Admin UI is correctly
loopback-only (`api/admin_security.py`), which shows the boundary was considered for the
admin surface but not for the generation surface.

The README now explicitly discloses the exposure (`README.md:241-246`): it states the default
bind, disabled Proxy Authentication, and the risk to configured provider credentials. This
warning improves disclosure but does not change the unsafe fail-open default.

### F-02 — High — Test coverage is never measured

`pytest-cov` is a declared dev dependency (`pyproject.toml`) but no invocation of
`--cov` exists, there is no `[tool.coverage]` section, and no CI job uploads or gates a
coverage report. The earlier totals of 11 658 pytest tests, 311 Playwright E2E tests, and
914 smoke tests are historical baselines, not recollected current values; a regression that
removes coverage from a module remains invisible.

Modules with no direct test import (reached only through their consumers) include:
`api/admin_cache.py`, `api/admin_security.py`, `api/classifier_projection.py`,
`api/stream_frames.py`, `messaging/safe_diagnostics.py`, `messaging/ui_updates.py`,
`messaging/cli_event_constants.py`, `messaging/trees/transaction.py`, and
`providers/endpoint.py`. `providers/openai_client.py` now has a direct test import and was
removed from this list.

`messaging/trees/transaction.py` (commit/rollback of persistent state) and
`messaging/safe_diagnostics.py` (sanitization before logging) are the two where a silent
coverage gap could cause data-integrity issues or secret leakage.

### F-03 — High — No security-focused static analysis or dependency vulnerability gate

`.github/workflows/tests.yml` runs Ruff lint/format checks and Pyrefly type checking, and
`.github/dependabot.yml` schedules dependency updates. These checks are valuable but are not
security-focused analysis. The remaining supply-chain protection is uv's malware check.
There is no `pip-audit`/OSV scan, dependency review, security-focused SAST, or SBOM for
published artifacts (`.github/workflows/post-merge.yml` publishes without one).

The runtime dependency set is large (34 direct dependencies), which raises the practical
value of automated vulnerability scanning and security-focused static analysis.

### F-04 — High — `requires-python` pins an exact patch release

`pyproject.toml:12` declares `requires-python = "==3.14.10"`. The exact pin excludes every
other Python patch release by packaging policy; compatibility with those releases is not
established by the current tests. `tests/contracts/test_uv_policy.py` asserts the exact-pin
policy and that `uv.lock` mirrors the requirement, so the lock file and test must be updated in
lockstep. `scripts/install.sh` and `scripts/install.ps1` parse `requires-python` and therefore
also need verification after the change.

### F-05 — Medium — Three files exceed 1 100 lines in the generation path

| File | Current lines |
| --- | --- |
| `core/history_replay.py` | 1 336 |
| `application/code_sessions/service.py` | 1 196 |
| `providers/admission.py` | 1 165 |

`runtime/provider_manager.py` is the next largest generation-path file at 991 lines and
remains below the 1 100-line threshold. `providers/openai_chat/transport.py` has 958 lines,
`providers/openai_chat/profiles.py` has 872 lines and
`core/openai_responses/tool_adaptation.py` has 761.

These files hold most of the request-critical logic: reasoning
replay (`core/history_replay.py`), Code-session orchestration
(`application/code_sessions/service.py`), and admission and cooldown
(`providers/admission.py`). The size inflates merge conflicts, review cost, and the
probability of context-sensitive defects.

### F-06 — Medium — Concrete HTTP exception coupling at classification boundaries

Four HTTP client stacks remain. Failure classification is now centralized in
`providers/failure_classification/classifier.py`, but that central classifier still imports
`httpx`, `httpx2`, and OpenAI SDK exception classes directly, and discovery contains additional
concrete exception-chain handling (`providers/runtime/discovery.py`,
`providers/canonical_failures.py`). The remaining problem is concrete transport coupling at
classification boundaries, not the absence of a canonical failure vocabulary or a requirement
for every consumer to handle every hierarchy.

### F-07 — Medium — Broad exception handling without a typed mapping

There are currently 162 textual `except Exception` sites in 65 source files. Notable
concentrations are `cli/desktop_tray.py` (13), `application/code_sessions/service.py` (13),
`providers/github_copilot/sdk.py` (11), `messaging/workflow.py` (7),
`runtime/provider_manager.py` (5), and `api/admin_routes.py` (5). The project already has a
protocol-neutral failure model (`core/failures.py`, `FailureKind` / `ExecutionFailure`) but it
is not consistently used where it matters most, which weakens failure classification, retry
decisions, and log quality.

### F-08 — Medium — Provider-profile completeness and residual specialized behavior

OpenAI Chat vendor behavior is already represented by frozen `OpenAIChatProfile` and
`OpenAIModelListing` objects in `providers/openai_chat/profiles.py`, registered in
`OPENAI_CHAT_PROFILES` and consumed by the shared transport rather than vendor-name branches.
A contract test requires every declared vendor to have a profile, and Responses tool adaptation
has no equivalent vendor dispatch.

Residual work is narrower: specialized behavior subclasses and imperative helpers still exist
in `providers/openai_chat/behavior.py` and vendor modules, and no dedicated contract test
demonstrating rejection of an incomplete or malformed profile was found. The old claim that
profiles are primarily imperative branches in shared transport is stale.

### F-09 — Medium — No Prometheus, TTFT/histogram, or OpenTelemetry instrumentation

Durable usage accounting is implemented. The application records provider/model attribution,
request and attempt outcomes, duration, failure category, tokens, and retry/fallback outcomes;
loopback Admin exposes aggregate JSON and CSV reports plus separate token-optimization summaries
(`application/usage_events.py`, `api/request_outcomes.py`, `runtime/usage_events_sqlite.py`,
`api/admin_routes.py:203-285`).

The remaining gap is external operational instrumentation: no Prometheus registry or `/metrics`
route, no request-duration histogram or TTFT metric, and no OpenTelemetry export was found. The
old statement that provider, retry, latency, or token-usage attribution is available only through
logs is stale.

### F-10 — Medium — The fragile suites never run in CI

`pyproject.toml` sets `testpaths = ["tests"]`, so `smoke/` is excluded from the default run.
That suite contains isolated installer simulations, live prerequisite checks, live product
scenarios, and macOS desktop lifecycle coverage; installer simulations explicitly do not install
real tools (`smoke/README.md`). The earlier total of 914 cases is a historical baseline, and they
must not all be characterized as live real-installer tests. The macOS desktop build/test is only
reachable with `--only macos-desktop` (`scripts/ci.sh`, `scripts/ci.ps1`). Both areas remain a
manual responsibility of the maintainer, executed only before a release.

### F-11 — Low — Documentation gaps around the security model

There is no `SECURITY.md`, no threat model, and no complete reference of the environment
contract. The README now states the default bind address, authentication state, and the
principal web-tool egress controls, but there is still no user-facing mapping from failure
messages to remediation steps.

### F-12 — Low — Dependency hygiene

`grpcio-tools` remains a runtime dependency (`pyproject.toml`) with no usage found in `src/`,
`tests/`, `scripts/`, or CI. `tomlkit` and `json5` are each used in one source module:
`harnesses/config_file.py` and `harnesses/dsh_config.py` respectively. SQLAlchemy is used by
`runtime/sqlite_database.py` and two test modules. These dependencies inflate install size and
attack surface and should be reassessed rather than removed mechanically.

---

## 5. What Is Already Solid

For completeness, the following areas were examined and produced no actionable finding:

- SSRF protection for `web_fetch`, including DNS pinning and private-range rejection
  (`runtime/web_tools/egress.py`);
- Admin authentication and origin checks (`api/admin_security.py`);
- constant-time token comparison and per-protocol auth schemes (`api/dependencies.py`);
- file permissions for secrets, config, SQLite, and harness resources (`0600`/`0700`);
- shutdown and cleanup paths (`runtime/lifecycle.py`, `api/response_streams.py:59`–`:191`);
- retry/backoff correctness and `Retry-After` handling (`providers/admission.py`);
- tool-call buffering bounds and ordering (`core/tool_call_buffer.py`);
- test isolation and determinism (`tests/conftest.py:31`–`:55`).

---

## 6. Measurement Snapshot

| Metric | Current value |
| --- | --- |
| Python modules under `src/modelglot` | 497 |
| Catalog providers | 61 |
| Direct runtime dependencies | 34 |
| Pytest tests collected under `tests/` | Not recollected; 11 658 was the 2026-11-17 baseline |
| Playwright E2E tests collected | Not recollected; 23 test modules |
| Smoke tests collected (excluded from CI) | Not recollected; 37 test modules |
| Contract tests collected | Not recollected; 25 test modules |
| `TODO`/`FIXME` in `src/` | 0 |
| Measured line coverage | Not measured |
| Generation-path files > 1 100 lines | 3 |
| Textual `except Exception` sites | 162 in 65 files |
| Broad catches in provider + application layers | 50 in 18 files |
| Concurrent HTTP client stacks | 4 |
| CI operating systems | Linux, Windows, macOS |

---

## 7. Known Gaps in This Analysis

- Runtime behavior under real provider load was not exercised; retry storms, backpressure,
  and concurrency behavior under many parallel clients are unverified.
- The `smoke/` suite, the desktop GUI, and the macOS launcher were not executed.
- No dependency CVE scan was run locally; F-03 is based on the absence of a CI gate, not on
  the presence of known vulnerabilities.
- Log volume and cost were not measured, so the observability recommendations
  (F-09) are qualitative.
- The `messages/`, `api/admin_static/`, and `smoke/` front-end code was reviewed at the
  structural level only, not line by line.

---

## 8. Relationship to the Implementation Plan

Every finding maps to at least one numbered step in
[`implementation-plan.md`](implementation-plan.md). The mapping is maintained there as a
traceability matrix so that no finding is silently dropped.
