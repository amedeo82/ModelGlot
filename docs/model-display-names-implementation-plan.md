# Implementation Plan: Descriptive Model Names

Status: Waves 0–4 implemented; Wave 5 proposed for universal cross-harness catalog publication
Input: [`model-display-names-analysis.md`](model-display-names-analysis.md)
Audience: maintainers and contributors

Waves 0–4 are complete. The shipped behavior uses a curated override layer, a reduced 24-hour
models.dev cache refreshed outside the request path, a deterministic model-ID heuristic, and the
original provider/model reference as the final fallback. Model IDs, routing candidates, fallback
order, capability facts, and provider requests remain unchanged. Wave 5 is not implemented by this
planning update.

The waves below are retained as the implementation record and acceptance contract. Each
step is one pull request except where a step states that a single pull request covers
several changes to stay coherent. The plan changes presentation only: no advertised model
id, routing decision, fallback order, capability fact, or provider request changes.

---

## 0. Ground Rules

These apply to every step in this plan.

1. **One finding focus per pull request.** Steps below propose one pull request each, except
   where a step explicitly states that a single pull request must cover several changes to
   stay coherent.
2. **Pull request title prefixes are mandatory** for any change touching `assets/`, `scripts/`,
   `src/`, `pyproject.toml`, or `uv.lock`: exactly one of `patch: `, `minor: `, `major: `
   followed by a description (`CONTRIBUTING.md:15`). Behavioral and packaging changes use
   `minor: `.
3. **CI/local parity.** Any new local check must be mirrored in `scripts/ci.sh`,
   `scripts/ci.ps1`, and `.github/workflows/tests.yml`, and the parity itself must be covered
   by `tests/scripts/test_ci_scripts.py`.
4. **No suppression shortcuts.** `# type: ignore`, `# ty: ignore`, and
   `from __future__ import annotations` remain banned (`CONTRIBUTING.md:54`).
5. **Tests accompany behavior.** Every step lists the tests it adds. New behavior requires
   focused tests plus edge cases, not only modified existing tests.
6. **Documentation ships with code.** README/CONTRIBUTING updates go in the same pull request
   as the code they describe. A standalone documentation pull request is reserved for the
   repository owner (`CONTRIBUTING.md:7`): the two documents in `docs/` land bundled with
   the first code pull request of Wave 1 (step S1.1), or as an owner-approved documentation
   pull request.
7. **Contract invariants hold.** New modules must respect the import boundaries asserted by
   `tests/contracts/test_import_boundaries.py` and, where a feature is added, declare a test
   owner in the feature manifest (`tests/contracts/test_feature_manifest.py:28`).
8. **No version edits.** Versions are computed and published by the release pipeline
   (`CONTRIBUTING.md:17`); steps never touch version strings.
9. **Presentation-only scope.** No step in this plan may change an advertised model id, the
   provider/model reference, the routing candidate list, the fallback order, or the
   capability facts reported to clients. Any such change is a separate, explicitly approved
   proposal.

Effort estimates are rough developer-days for a contributor already familiar with the
codebase.

---

## Wave 0 — Baseline (before any behavior change)

### S0.1 — Record the current labels

**Goal.** Establish the exact baseline that later steps must improve, so a reviewer can
prove that ids and routing stayed untouched.

**Changes.** No source change. Record in the pull request description:

- `GET /v1/models` output for a configuration containing one NVIDIA NIM model, one MiniMax
  model, one custom provider model, and one native Anthropic model, for the `claude`,
  `claude-desktop`, `messages`, and `responses` views;
- the Admin API payload of `GET /admin/api/models`, including `model_labels`;
- the generated `~/.modelglot/codex-model-catalog.json`.

**Acceptance.** The baseline shows `display_name` equal to the provider/model reference for
every provider-backed row, and shows the ids that must remain stable.

**Effort.** 0.5 day.

---

## Wave 1 — Resolution in the application layer

### S1.1 — Carry a descriptive title and a provider description in the catalog

**Goal.** Give the application inventory two distinct presentation facts: a title and a
provider attribution, without touching ids or routing.

**Changes.**

- `src/modelglot/application/model_metadata.py:10`–`:20` — `ProviderModelInfo`
  carries optional `display_name` and `description` fields as metadata only.
- `src/modelglot/application/model_catalog.py:31`–`:43` — `CatalogModel` carries an
  optional `description` field next to `display_name`.
- `src/modelglot/application/model_catalog.py:145`–`:164` — `_catalog_model` resolves
  the title through the resolver of step S1.3 and keeps the raw reference as the final
  fallback.
- `src/modelglot/application/model_catalog.py:88`–`:102` — the custom provider branch keeps
  its current `<custom display name>/<model id>` shape when no curated title exists and adds
  the provider attribution as description.
- New module `src/modelglot/application/model_titles.py` — the single owner of title
  resolution: curated overrides, catalog lookup, id heuristic, raw reference. It must not
  import from `providers/` or `api/`.

**Tests.**

- `tests/application/test_model_catalog.py` (extend):
  - a model without a curated title keeps `display_name` equal to the provider/model
    reference;
  - a model with a curated title uses it and keeps `provider_model_ref` and `wire_slug`
    unchanged;
  - the ` (no thinking)` suffix is still appended to the resolved title and is still the
    only difference between the reasoning and no-reasoning rows;
  - the description carries the provider display name.
- New `tests/application/test_model_titles.py`:
  - curated override wins over catalog and heuristic;
  - the heuristic transforms known id shapes deterministically
    (`nvidia/nemotron-3-ultra-550b-a55b` → `Nemotron 3 Ultra 550B A55B`);
  - an unknown id returns the reference unchanged;
  - two models of the same provider that resolve to the same title get a disambiguated
    second title.

**Acceptance.**

- `CatalogModel.provider_model_ref` and `CatalogModel.wire_slug` are byte-identical to the
  baseline for every row.
- The resolver is a pure function of its inputs, with no I/O and no clock.

**Effort.** 1.5 days.

### S1.2 — Curated title table for the flagship models

**Goal.** Guarantee a good title for the models ModelGlot advertises most, independent of any
external catalog.

**Changes.**

- New module `src/modelglot/config/model_title_overrides.py` — a frozen mapping from
  `(provider_id, model_id)` to a title and an optional description. Seed it with the NVIDIA
  NIM Nemotron family and the MiniMax family, using the wording verified in the analysis
  (for example `Nemotron 3 Ultra 550B A55B`, `MiniMax-M3.1-Flash`).
- `src/modelglot/application/model_titles.py` — consult the curated table first.
- README — a short section listing the models with curated titles and explaining that other
  models derive their title from the shared catalog.

**Tests.**

- New `tests/config/test_model_title_overrides.py`: every override key is a syntactically
  valid provider/model pair; the provider exists in `PROVIDER_CATALOG`; no duplicate keys;
  titles are non-empty and trimmed.
- `tests/application/test_model_titles.py` (extend): the curated table takes precedence over
  the heuristic for the seeded models.

**Acceptance.** The flagship models have a curated title whether or not any external
catalog is reachable.

**Effort.** 1 day.

### S1.3 — Heuristic title derivation from the model id

**Goal.** Produce a readable title for every model, including models no catalog knows, using
a deterministic transformation of the id.

**Changes.**

- `src/modelglot/application/model_titles.py` — add the heuristic step: drop a known
  vendor prefix segment, split the remaining segments on `-`, `_`, `.`, and `/`, capitalize
  each token, preserve numeric tokens and known unit tokens (`550B`, `A55B`, `M3.1`), and
  keep the vendor prefix when it is the only meaningful part.
- The heuristic must be total: any string input yields a non-empty result.

**Tests.**

- `tests/application/test_model_titles.py` (extend): table-driven cases covering
  `vendor/model` ids, bare ids, ids with version suffixes, ids with underscores, ids with
  mixed case, empty input, and ids consisting only of separators.

**Acceptance.** No model is ever shown with an empty title, and the transformation is
reproducible across runs and platforms.

**Effort.** 1 day.

---

## Wave 2 — The external catalog as an optional, cached source

### S2.1 — Catalog client and reduced local cache

**Goal.** Obtain titles and descriptions from models.dev without ever blocking a request.

**Changes.**

- New module `src/modelglot/providers/model_catalog_source.py` — the single owner of
  the external catalog access: fetch `https://models.dev/api.json`, validate the payload
  shape, and reduce it to a map of `(models.dev provider id, model key) -> (name,
  description)` for the mapped providers only.
- New module `src/modelglot/config/model_catalog_paths.py` (or an addition to
  `config/paths.py:114`–`:118`) — the cache file path under `~/.modelglot`, for example
  `models-dev-catalog.json`.
- The writer reuses the atomic publish pattern of `runtime/codex_catalog.py:43`–`:62`
  (temporary file plus `replace`).
- The cache stores the reduced map plus the fetch timestamp, not the full payload.
- No call site of this module may sit on the request path. The module exposes an explicit
  `refresh()` that the runtime schedules in the background.

**Design decision to make first.** Two candidate semantics for freshness:

- *Option A (recommended):* the cache is refreshed at most once every 24 hours, in the
  background, and a stale cache is still served.
- *Option B:* the cache is refreshed on every model-list refresh request, with a hard
  timeout and a failure budget.

Option A is preferred: the catalog response carries
`cache-control: public, max-age=0, must-revalidate`, so HTTP caching does not help, and a
title is presentation only, so daily freshness is sufficient.

**Tests.**

- New `tests/providers/test_model_catalog_source.py`:
  - a valid payload is reduced to the expected map for the mapped providers;
  - an unrelated provider is dropped;
  - a malformed payload raises a typed error and never produces partial data;
  - the network call is never made from a catalog read path.
- New `tests/providers/test_model_catalog_cache.py`:
  - a fresh cache is read without network access;
  - an expired cache is still readable and is marked stale;
  - writing is atomic and a failed write leaves the previous cache intact.

**Acceptance.**

- With the network disabled, the title resolution path still returns the curated title, the
  heuristic title, or the raw reference.
- The cache file contains only the reduced map.

**Effort.** 2 days.

### S2.2 — Provider-id mapping and catalog integration

**Goal.** Join the catalog to ModelGlot provider/model references without guessing.

**Changes.**

- New module `src/modelglot/config/model_catalog_mapping.py` — an explicit, frozen
  mapping from ModelGlot provider ids to models.dev provider ids, based on the table in the
  analysis (`nvidia_nim` → `nvidia`, `open_router` → `openrouter`, `together` →
  `togetherai`, `gemini` → `google`, `novita` → `novita-ai`, `fireworks` → `fireworks-ai`,
  `github_copilot` → `github-copilot`, `azure_openai` → `azure`, `alibaba_cloud` →
  `alibaba`, `opencode_zen` and `opencode_go` → `opencode`, plus the direct matches).
- `src/modelglot/application/model_titles.py` — accept an optional catalog snapshot
  and use it between the curated table and the heuristic.
- `src/modelglot/runtime/provider_manager.py:273`–`:313` — schedule the background catalog
  refresh next to the existing model-list refresh pass, so the refresh never runs inside a
  request.
- `src/modelglot/runtime/bootstrap.py:70` — wire the catalog source into the runtime
  construction.

**Tests.**

- New `tests/config/test_model_catalog_mapping.py`: every mapped ModelGlot provider id exists in
  `PROVIDER_CATALOG`; every models.dev provider id is a known catalog provider id; no
  provider maps to two different catalog providers.
- `tests/application/test_model_titles.py` (extend): the catalog title is used when the
  curated table has no entry; the mapping is applied per provider; two different providers
  exposing the same model id get their own titles.
- `tests/runtime/` (extend): the background refresh does not delay the first model-list
  response.

**Acceptance.**

- A model title never comes from a catalog entry belonging to a different provider.
- A catalog outage changes nothing observable except the title source.

**Effort.** 2 days.

### S2.3 — Settings and operational controls

**Goal.** Give operators control over the external catalog access.

**Changes.**

- `src/modelglot/config/settings.py` — add settings with the project prefix:
  - `MODELGLOT_MODEL_CATALOG_SOURCE` (default `models.dev`, allowed values `models.dev` and
    `none`): `none` disables the external catalog entirely and leaves curated plus
    heuristic titles;
  - `MODELGLOT_MODEL_CATALOG_URL` (default `https://models.dev/api.json`): the catalog endpoint.
- The CLI doctor output (`cli/doctor.py`) reports the effective source, the cache path, the
  cache age, and the last refresh outcome.
- README — a "Model display names" section explaining the resolution order, the cache, the
  TTL, and the `none` escape hatch.

**Tests.**

- `tests/config/` (extend): the settings parse, validate, and default correctly; an invalid
  source value raises a configuration error; `none` disables the external lookup.
- `tests/cli/` (extend): the doctor output contains the effective source and the cache age.

**Acceptance.** An operator can disable all external catalog traffic with one setting, and
the doctor command states whether the descriptive titles are complete, degraded, or absent.

**Effort.** 1 day.

---

## Wave 3 — Client-visible presentation

### S3.1 — Advertise the provider attribution as a description

**Goal.** Give the flat Claude Code picker the provider context that it cannot group.

**Changes.**

- `src/modelglot/api/model_catalog.py:57` — add an optional `description` field to
  `ModelResponse`.
- `src/modelglot/api/model_catalog.py:172`–`:210` — populate `description` for the
  provider-backed rows in the `claude` and `claude-desktop` views with the provider display
  name, and keep the existing no-thinking wording consistent with the title.
- `src/modelglot/api/model_catalog.py:213`–`:269` — populate `description` in the
  `messages` and `responses` views.
- `src/modelglot/api/model_catalog.py:148`–`:169` — keep the Muse envelope consistent
  with the new description.
- Native Anthropic passthrough rows keep their current label and description.

**Tests.**

- `tests/api/test_model_listing.py` (extend):
  - each provider-backed row carries a description naming its provider;
  - the description is absent for native passthrough rows if none is defined;
  - `response_model_exclude_none` still omits the field when it is empty;
  - the ids of every row are identical to the Wave 0 baseline.
- `tests/core/test_desktop_model_ids.py` (extend): the Desktop view ids are unchanged and
  carry the same descriptions as the Claude view.

**Acceptance.**

- The Claude Code picker shows `Nemotron 3 Ultra 550B A55B` with the provider underneath,
  and `NVIDIA NIM` identifies the provider.
- No advertised id changed relative to the baseline.

**Effort.** 1.5 days.

### S3.2 — Claude Desktop label handling

**Goal.** Ensure the Desktop picker shows the descriptive title and never fights the user.

**Changes.**

- `src/modelglot/harnesses/claude_desktop_integration.py:285` — keep preserving the
  user-authored `inferenceModels` array unchanged, including `labelOverride` entries.
- Confirm that the Desktop profile receives the descriptive title through model discovery
  (`modelDiscoveryEnabled: True` at `:263`) rather than through a rewritten
  `inferenceModels` array; no rewrite of user pins is introduced.
- If the Desktop client is found to ignore discovery titles, add an explicit, opt-in
  `labelOverride` only for models ModelGlot itself pinned, never for user entries.

**Tests.**

- `tests/harnesses/test_claude_desktop_integration.py` (extend): a profile with user
  `inferenceModels` and `labelOverride` entries is unchanged after refresh, reconnect, and
  credential rotation.
- `tests/runtime/test_integration_startup.py` (extend): the same guarantee through runtime
  startup.

**Acceptance.** User-owned Desktop pins survive every refresh cycle unchanged.

**Effort.** 1 day.

### S3.3 — Admin UI and Codex catalog consistency

**Goal.** Make every ModelGlot surface show the same descriptive titles.

**Changes.**

- `src/modelglot/api/admin_routes.py:517`–`:525` — the Admin API already publishes
  `model_labels` from the application inventory; confirm no change is needed and add a test
  that the labels carry the descriptive titles.
- `src/modelglot/api/admin_static/admin.js:1792` — no change expected; the selector
  consumes `model_labels` as-is. Adjust only if the longer titles overflow, and only with a
  layout change.
- `src/modelglot/runtime/codex_catalog.py:23` — the Codex catalog inherits the title
  from the inventory; confirm the generated file carries the descriptive titles.

**Tests.**

- `tests/api/test_admin.py` (extend): `model_labels` values are the descriptive titles.
- `tests/runtime/test_codex_catalog.py` (extend): the generated catalog carries the
  descriptive titles and unchanged model ids.

**Acceptance.** The Admin selector, the Codex catalog, and the client pickers show the same
titles for the same models.

**Effort.** 1 day.

---

## Wave 4 — Hardening and release

### S4.1 — Failure-mode coverage and contract declaration

**Goal.** Prove the feature cannot degrade routing, and register it in the feature manifest.

**Changes.**

- `smoke/features.py` — declare the feature and its contract test owners, as required by
  `tests/contracts/test_feature_manifest.py:28`.
- `tests/contracts/test_import_boundaries.py` — assert the new modules do not create a cycle
  and that the catalog source stays inside `providers/` while the resolver stays inside
  `application/`.
- Add a contract test asserting that no title ever reaches a routing decision: the routing
  candidate list for a given configuration is identical with the catalog source present,
  absent, and stale.

**Tests.**

- The feature manifest test passes with the new entry.
- The routing-invariance test fails if any step leaks a title into an id or a candidate
  list.

**Acceptance.** The feature is declared, the boundaries hold, and routing invariance is
enforced by a test rather than by review.

**Effort.** 1 day.

### S4.2 — Documentation and release notes

**Goal.** Publish the contract of the feature.

**Changes.**

- `README.md` — the "Model display names" section from S2.3, extended with the resolution
  order, the examples for the flagship models, and the behavior when the catalog is
  unreachable.
- `docs/model-display-names-analysis.md` and `docs/model-display-names-implementation-plan.md`
  — updated to reflect the shipped behavior, and referenced from `CONTRIBUTING.md` under
  "Project Documentation" (`:56`–`:59`).

**Acceptance.** A reader can predict the label of any model without reading the source.

**Effort.** 0.5 day.

---

## Terminal Discovery Follow-up

The shipped implementation already exposes the same descriptive titles and provider
descriptions to Claude Code Terminal and Claude Desktop through the shared `claude` model
projection. Follow-up work for Terminal discovery authentication, the client-owned cache,
real-client verification, and operator guidance is tracked separately in
[`claude-terminal-model-display-names-analysis.md`](claude-terminal-model-display-names-analysis.md)
and
[`claude-terminal-model-display-names-implementation-plan.md`](claude-terminal-model-display-names-implementation-plan.md).

---

## Traceability Matrix

| Analysis finding | Plan step |
| --- | --- |
| Label defaults to the raw reference (§2.1) | S1.1, S1.3 |
| Two facts needed: title and provider (§5.2) | S1.1, S3.1 |
| Ids and routing are invariant (§2.3) | S0.1, S1.1, S3.1, S4.1 |
| Claude Code picker is flat, no groups (§3.1) | S3.1 (provider in `description`) |
| Desktop delivers titles through discovery (§3.2) | S3.2 |
| Upstream listings give ids only (§4.1) | not used as a title source |
| Curated table is a fallback, not the primary (§4.2) | S1.2 |
| models.dev schema and coverage (§4.3) | S2.1, S2.2 |
| Catalog license check open (§4.3) | S2.1 (runtime consumption), S2.3 (opt-out) |
| Resolution order (§6) | S1.1, S1.2, S2.2, S1.3 |
| Risks and mitigations (§7) | S2.1, S2.3, S4.1 |
| Admin and Codex inherit the label (§2.4) | S3.3 |

## Effort Summary

| Wave | Steps | Estimate (days) |
| --- | --- | --- |
| 0 — Baseline | S0.1 | 0.5 |
| 1 — Application resolution | S1.1, S1.2, S1.3 | 3.5 |
| 2 — External catalog | S2.1, S2.2, S2.3 | 5 |
| 3 — Client presentation | S3.1, S3.2, S3.3 | 3.5 |
| 4 — Hardening | S4.1, S4.2 | 1.5 |
| **Total** | 10 steps | **14** |

---

## Wave 5 — Universal Cross-Harness Catalog Publication (Proposed)

Status: proposed from the read-only review on 2026-11-27. Nothing in this wave is implemented by this
planning update. Provider resolution, source-cache identity, and asynchronous fencing are owned by
[`admin-model-picker-enrichment-implementation-plan.md`](admin-model-picker-enrichment-implementation-plan.md)
Wave 6. This wave owns the single enriched snapshot, its revision/publication semantics, and proof
that every harness receives the correct supported projection.

### 5.1 Verified publication gap and definitive contract

S3.3 correctly required Admin, Codex, and client pickers to inherit the same application title, but
the current manager-to-publisher path does not satisfy that contract:

- `ProviderRuntimeManager.catalog_snapshot()` adds `title_catalog` and `catalog_metadata`;
- `_ProviderGeneration.snapshot()` contains only settings and model infos;
- `_publish_catalog()` passes the latter to `CodexModelCatalogPublisher`;
- `_catalog_revision` advances for model-info changes but not for an effective title/catalog-only
  refresh;
- `tests/runtime/test_codex_catalog.py` verifies a fake runtime that is already enriched, bypassing
  the defective manager-to-publisher boundary.

Consequently, Codex can retain heuristic titles or a pre-enrichment publication while Admin and API
consumers already see newer data. Any additional file publisher or long-lived harness would be
exposed to the same class of defect if it consumed the raw generation snapshot.

The complete harness review found these additional contract gaps:

- the persistent Codex schema already has `description`, but its builder emits a generic ModelGlot
  sentence instead of `model_description`/provider attribution; Pi receives Messages `displayName`
  but writes the raw `provider_model_ref` into its native `name`;
- `_catalog_model()` currently drops explicit `ProviderModelInfo.display_name` and `description`,
  losing adapter/provider-native presentation metadata before every projection;
- Admin Model Config composes live reads rather than one pinned snapshot, Admin Code bootstrap reads
  catalog and revision separately, and Muse/Grok can acquire launcher/default and native catalog in
  two uncorrelated responses;
- DSH Desktop and VS Code Chat use complete snapshots and refresh callbacks, but title-only changes
  are not represented by the current revision tests;
- several serializers turn unknown reasoning/modalities into optimistic support or supply output
  defaults. Where a native schema requires such a default it is a client policy, not a provider fact;
  optional API fields must not advertise unknown as `true`;
- Codex ephemeral launchers and native Code sessions already consume complete Responses/snapshots,
  so they require coherence and projection tests rather than the persistent-publisher fix;
- there is no downstream Gemini models.list view, no explicit `view=openai`, and no Kilo client
  harness. Antigravity uses a native Gemini settings file, while Kilo is only an upstream provider.

The definitive contract is:

1. **One application inventory.** Every consumer derives from `read_model_catalog()` over one
   immutable, complete `ModelCatalogSnapshot`; no harness performs provider mapping, title lookup,
   canonical-lab inference, or external I/O.
2. **One pinned internal revision per read.** A single API response or generated file contains one
   coherent combination of settings, model infos, titles, descriptions, runtime facts, and catalog
   metadata. The revision/digest is internal diagnostic evidence and is serialized only where the
   existing consumer schema supports it; tests correlate other clients through expected content and
   non-secret diagnostics, not by inventing a wire field.
3. **Observable changes are publishable.** Add/remove/model-info changes, effective title or metadata
   changes, source changes, and a valid transition to `none` advance the catalog revision exactly
   once. Fetch timestamps, ordering-only changes, and no-op refreshes do not. Compare a canonical
   digest of sorted model identity and all observable facts/presentation/source state, excluding
   fetch timestamps. Revisions are process-local and monotonic; after restart the first snapshot is
   always published, while the canonical content digest remains comparable across restarts and
   A -> B -> A transitions.
4. **Commit before notification.** Source candidates become visible to snapshots only after Wave 6's
   source/epoch/sequence checks and atomic cache commit. Consumer notification follows the completed
   snapshot replacement.
5. **Protocol-specific projection only.** Each harness receives all correct information its
   documented schema supports, and nothing its schema cannot represent. Catalog declarations never
   become runtime capabilities merely because a client has a similarly named field.
6. **Client reload is explicit.** Immediate server-side coherence does not imply that an already
   running client reloads instantly. Each consumer documents whether it observes a new revision on
   the next request, next session, catalog refresh, or restart.

### S5.1 — Publish the complete enriched snapshot through the real manager boundary

**Goal.** Remove the raw-generation shortcut and make every metadata-only change publishable.

**Changes.**

- `src/modelglot/runtime/provider_manager.py`:
  - build the publisher input with the same enriched title/catalog mappings returned by
    `catalog_snapshot()`; do not pass a bare `_ProviderGeneration.snapshot()` to any catalog
    publisher;
  - pin the complete snapshot and its revision before invoking synchronous or asynchronous
    publishers, so a concurrent refresh cannot mix two revisions in one file;
  - advance `_catalog_revision` for every effective change to titles, descriptions, structured
    metadata, source-active state, model inventory, or runtime model facts;
  - compare effective snapshot content rather than `fetched_at`, so no-op refreshes and timestamp-only
    changes do not cause publication loops;
  - preserve existing atomic last-known-good publisher behavior and prevent an older publish from
    overwriting a newer revision. A source-disable clears only external enrichment, not routable model
    inventory. A projection with zero routable models remains invalid and retains the previous valid
    file; Wave 5 does not introduce a publishable empty catalog.
- `src/modelglot/runtime/codex_catalog.py`:
  - continue consuming only `ModelCatalogPort` and `read_model_catalog()`; do not add a Codex-specific
    resolver or cache.
- `src/modelglot/api/admin_routes.py` and `api/code_sessions_routes.py`:
  - construct each response from one pinned enriched snapshot and its matching revision/status;
  - Admin Code bootstrap must not combine catalog N with revision N+1;
  - preserve additive response fields and avoid network/discovery work in the read path.
- Audit DSH Desktop, VS Code Chat, native Code sessions, and every current/future file publisher
  against the same boundary. Title/metadata-only revision changes must trigger their existing sync
  and callback paths without requiring a model-info change or reconnection after disconnect. Register
  each consumer in the matrix below before adding another snapshot path.
- For Muse and Grok, correlate launcher/default acquisition and native catalog acquisition with an
  explicit revision policy: retry/realign the default or reject a selection absent from the native
  catalog; never silently accept incompatible allowlist/default and visible inventory revisions.

**Tests.**

- Start the real manager with an external cache and verify the generated Codex file contains the
  enriched title/description with unchanged slugs.
- Publish first without enrichment, then commit a metadata-only refresh without changing model infos;
  the second publication contains the new revision and presentation.
- Source disable publishes one external-metadata-cleared/fallback snapshot with the same routable
  inventory; delayed pre-disable results produce no further publication. Every zero-routable-model
  projection preserves last-known-good.
- Model add/remove, runtime facts, effective metadata, source A/B/A, no-op, restart, concurrent and
  out-of-order publication cases have exact canonical-digest, revision, and file-content assertions.
- Existing empty-projection protection leaves the previous valid file untouched.

**Acceptance.** The real manager-to-publisher test fails if any enriched field is omitted or if an
observable metadata-only update is skipped.

**PR title.** `patch: Publish enriched model catalog snapshots to every harness`

### S5.2 — Keep every client projection on the shared inventory

**Goal.** Deliver correct model information to every harness without exceeding its protocol.

**Shared projection rules.**

- `CatalogModel.provider_model_ref` and `wire_slug` remain routing-owned and are never replaced by a
  title or models.dev `canonical_model_id`.
- Titles and model-purpose descriptions use curated override -> exact hosted catalog -> explicit
  `ProviderModelInfo.display_name`/`description` -> heuristic -> raw reference. The currently dropped
  provider-native fields are bounded, sanitized presentation input, not routing identity or proof of
  availability. Hosting-provider attribution still comes from the provider/custom definition.
- Hosting-provider attribution comes from the ModelGlot provider/custom definition; lab attribution
  comes only from the canonical ID of an exact hosting-row match.
- Context, output, reasoning, modalities, tools, structured output, search, and similar operational
  fields are populated from explicit provider/ModelGlot facts only. models.dev may supply attributed
  editorial text and explicitly labeled catalog declarations, never silent runtime backfill.
- Formatters are pure projections of `CatalogModel`; they do not mutate shared objects or add
  provider-specific lookups. Unknown fields are omitted or `null` whenever the schema permits.
  Unknown must not become optimistic `true` in additive API fields. If a native client requires a
  boolean/default, the serializer documents a conservative client policy and its tests do not label
  that value provider-reported; zero cost, default output budgets, and fallback modalities are not
  external model facts.

| Consumer/harness | Existing delivery boundary | Required projection and coherence/reload verification |
| --- | --- | --- |
| Admin Model Config | `/admin/api/models` | One pinned snapshot; additive `model_details`, actual source/host/lab, exact unknown/empty semantics, canonical Apply, Wave 6 provider qualification. |
| Admin Code bootstrap | `/admin/api/code/bootstrap` | `CodeModel.id` stays canonical; catalog and startup/revision come from the same pinned snapshot. Browser selection and refresh have separate coverage. |
| Native Code sessions | `CodexHarnessFactory.prepare()` and temporary Codex catalog | Retain the already-complete snapshot; title/capabilities and selected default refer to one revision, including during refresh. |
| Claude Code Terminal | `GET /v1/models`, `claude` view | Only documented `id`, `display_name`, `description` and no-thinking identity; real isolated cache test and documented reload boundary. |
| Claude Desktop | `claude-desktop` discovery | Same pre-personalization facts as Terminal, hex IDs and `supports_1m`; user pins/`labelOverride` remain unchanged and visually authoritative. Live discovery/reload is explicit. |
| Claude Code in VS Code and Claude Agent in JetBrains (ACP) | Existing connection configuration plus Claude discovery | Reuse Claude discovery without another projection; verify the integration does not cache or rewrite separate model metadata. |
| Persistent Codex CLI/Codex IDE extension/ChatGPT desktop app | `~/.modelglot/codex-model-catalog.json` | Complete manager snapshot, existing slugs/aliases/capabilities, and `description = model_description` with provider-attribution fallback instead of generic text. One validated file/reload contract for all three surfaces. |
| Ephemeral `modelglot-codex` | Responses HTTP -> process-local catalog | Keep complete Responses acquisition and cleanup; observe the file during the real process and verify title/capability/default coherence. |
| Messages API | `/v1/models?view=messages` | Preserve native Anthropic passthrough, aliases, provider attribution, runtime fields, and omitted unknowns; add model-purpose text only in an existing supported field. |
| Responses API | `/v1/models?view=responses` | Preserve existing backend/retry fields; unknown reasoning must not become advertised `supportsReasoningEffort=true` with every level. Add no catalog backfill. |
| Muse Code | Launcher Responses + `/muse-code/models` native envelope/cache | Keep required Muse envelope and visibility; correlate the two acquisitions, and extend real cache assertions to title/provider/runtime facts. |
| OpenCode CLI | Responses -> process-local `opencode.json`/overlay | Preserve `name = display_name`, tools/modalities/limits supported by the schema; derived output budgets remain documented client defaults. Verify the native model list where available. |
| Cline | Responses -> temporary provider/model/hub JSON | Preserve native names and supported fields; unknown reasoning cannot be presented as provider-confirmed `supportsReasoning=true`. Use a documented conservative native default if omission is invalid. |
| DeepSeek Harness CLI | Responses -> temporary patch/credentials | Preserve IDs and supported runtime fields with exact unknown policy; no second metadata source. |
| DeepSeek Harness Desktop | Shared snapshot/revision -> `cordis.patch.yml` | Title-only revision triggers sync; file/status converge after the write and disconnect remains disconnected. |
| Aider | Messages -> model settings/metadata files | Bare and `anthropic/` aliases resolve to the same canonical model; project only supported runtime limits/capabilities and no invented display/description field. |
| Hermes | Responses -> managed `config.yaml` | Preserve the native model map keyed by `wire_slug`; no title/description/capability field is invented without a documented Hermes schema. |
| Antigravity CLI/Gemini | Responses -> native `settings.json` | Preserve `ModelGlot: <display_name>` and `modelName` routing identity; unknown images/thinking do not become optimistic provider support, and unsupported output limits remain omitted. |
| Pi | Messages -> `pi.registerProvider()` | Set native `name` from Messages `displayName` while preserving `id`/`provider_model_ref`; use conservative unknown reasoning/modality/output policy and keep zero cost explicitly a client placeholder. |
| Grok Build | Launcher Responses + native live Responses catalog | Correlate default/allowlist and second fetch by revision policy; verify the native client's parsed fields rather than only HTTP 200. |
| VS Code Chat | Shared snapshot/revision -> `chatLanguageModels.json` | Preserve canonical `family`, title, native runtime fields and conservative unknown policy; title-only revision updates the file without reconnecting disconnected state. |
| Gemini generation, generic OpenAI callers, Kilo | Existing inference routes/default `/v1/models` behavior | No Gemini models.list, explicit `view=openai`, or Kilo harness is invented. Negative tests document these absences; Kilo remains an upstream provider only. |

The implementation baseline must confirm this inventory against `api/model_catalog.py`,
`api/routes.py`, `runtime/codex_catalog.py`, `cli/launchers/`, and `harnesses/` before coding. A newly
discovered consumer is added to the same contract rather than given a parallel metadata path.

**Tests.**

- Golden fixtures assert both supported fields and the absence of unsupported fields for every view.
- Terminal and Desktop receive equal shared presentation facts before client personalization, with
  their different documented routing IDs. A Desktop `labelOverride` may intentionally change the final
  visible title and must remain user-owned and visually authoritative.
- Codex schema/capability validation remains conservative for each supported client version; the
  persistent file carries the actual model-purpose/provider description and Pi carries `displayName`.
- DeepSeek Harness Desktop and VS Code Chat receive a title-only update through their real sync path; Admin Code
  catalog/status are barrier-tested against mixed revisions.
- Muse and Grok receive different A/B responses across their two acquisitions and must apply the
  chosen retry/realign/reject policy rather than silently mixing default and visible inventory.
- Every serializer has explicit unknown reasoning/modality/limit assertions. Optional additive fields
  omit unknown; mandatory native defaults are named client policies, never provider facts.
- Muse and Responses cannot diverge in shared model facts; Admin and API projections agree on title,
  host, runtime facts, and canonical identity.

**Acceptance.** Every harness receives the correct available information through its existing
supported contract, without routing or user-owned-state changes.

**PR title.** `minor: Project enriched model metadata consistently across harnesses`

### S5.3 — Add one shared provider fixture bundle and a cross-harness contract suite

**Goal.** Make provider and consumer coverage deterministic, reviewable, and reusable.

**Fixture bundle.**

- first-party provider with an exact direct mapping;
- explicit renamed provider mapping;
- NVIDIA-hosted MoonshotAI, StepFun, MistralAI, MiniMax, Gemma, and NVIDIA-owned rows;
- the same upstream ID on multiple hosts with conflicting titles, limits, and capabilities;
- canonical lab different from the hosted upstream prefix;
- missing canonical ID, curated exact alias, ambiguous alias, and missing hosting row;
- deliberately unmapped built-in, custom, local, OAuth, offline, and malformed-metadata cases;
- source A/B/none, legacy cache, cold/warm/stale cache, no-op refresh, and out-of-order completion.

The expected fixture output has two layers: an enriched application snapshot containing the ModelGlot
routing ref, upstream ID, host, canonical lab when eligible, title, description, runtime facts,
catalog declarations, and internal source/revision; and separate per-projection golden outputs with
negative assertions for unsupported fields. Tests consume this bundle rather than copying slightly
different partner values into each harness suite.

**Contract matrix.**

- Unit/provider tests prove exact source+host+model lookup and no cross-provider fallback.
- Application tests prove field-level authority, unknown semantics, and routing invariance.
- API and native-builder tests cover every projection in S5.2 and their complete key sets/negative
  fields, including OpenCode CLI, Cline CLI, DeepSeek Harness CLI, Aider, Hermes Agent CLI, Antigravity CLI, Pi CLI, Grok Build TUI, and VS Code Chat.
- The real manager-to-Codex-publisher test covers initial and metadata-only publication; DeepSeek Harness Desktop,
  VS Code Chat, Admin Code, Muse, and Grok have their own revision-race regressions.
- Admin Model Config browser tests cover partner details, canonical Apply/reload, and provider
  qualification; separate Code-session tests cover model selection and session creation.
- Claude Terminal/Desktop tests cover shared presentation and client-owned cache reload boundaries;
  Desktop also verifies final user-label precedence.
- Codex CLI/Codex IDE extension/ChatGPT desktop app validation covers the same generated file and supported client schema.

**Acceptance.** Changing one fixture's host-specific fact exposes any cross-host fallback or consumer
 divergence; all deterministic harness suites pass before live qualification.

**PR title.** `minor: Add cross-harness model catalog enrichment contracts`

### S5.4 — Qualify real clients and close the integrated release gate

**Goal.** Verify receipt, reload, and persistence at the actual harness boundary.

**Changes and verification.**

- Complete the isolated real Claude Code scenario in
  [`claude-terminal-model-display-names-implementation-plan.md`](claude-terminal-model-display-names-implementation-plan.md)
  S2.3 using the shared hosted-partner and unmapped fixtures.
- Complete Codex CLI/Codex IDE extension/ChatGPT desktop app catalog validation in
  [`chatgpt-desktop-codex-desktop-integration-implementation-plan.md`](chatgpt-desktop-codex-desktop-integration-implementation-plan.md)
  S08/S11 using the same generated revision.
- Verify Claude Desktop discovery and preservation of user-owned `inferenceModels`/`labelOverride`.
- Extend the isolated product smoke/manual matrix to persistent and ephemeral Codex, Muse, OpenCode,
  Cline CLI, DeepSeek Harness CLI/Desktop, Aider, Hermes Agent CLI, Antigravity CLI, Pi CLI, Grok Build TUI, VS Code Chat, Claude Code in VS Code, and
  Claude Agent in JetBrains (ACP). Use each client's actual model-list/picker/cache output where available; a client
  without a documented display field is checked for canonical inventory and absence of invented
  metadata, not forced to show a title.
- The required live set is the finite list above plus Claude Terminal/Desktop and persistent Codex
  CLI/Codex IDE extension/ChatGPT desktop app. Messages/Responses are protocol projections verified at their API boundary,
  not a claim to test every arbitrary SDK. Gemini generation and Kilo require only the documented
  negative contract because no corresponding downstream discovery/harness exists.
- Before executing each live scenario, record the client/version-specific reload contract: cold load,
  next request, new session, Refresh, and restart are separate scenarios. Stale content is permitted
  before the documented boundary but must be replaced afterward; a restart-only test cannot be used
  to claim hot reload.
- Run focused provider/application/API/runtime/harness suites, relevant Playwright tests, and
  `.\scripts\ci.ps1` (or `./scripts/ci.sh`). Record actual results separately from historical Waves
  0–4 results.
- Update README and the related analysis documents with source precedence, safe unmapped behavior,
  cache migration/rollback, and per-harness reload semantics.

**Acceptance and Definition of Done.**

- All Wave 6 source/lifecycle criteria and all Wave 5 snapshot/projection criteria pass together.
- Every harness in the S5.2 matrix has deterministic coverage. Every member of the finite live set in
  S5.4 has an automated smoke result or recorded version-specific manual evidence. A missing binary,
  skipped prerequisite, or absent manual qualification leaves the integrated feature unqualified;
  protocol-only and negative-contract rows follow their explicitly narrower gate.
- No routing ID, fallback order, credential association, provider request, or user-owned client pin
  changes in any fixture, live run, or persisted before/after refresh and restart state.
- No consumer owns a second enrichment resolver, external cache, or provider mapping.
- Wave 5 and Wave 6 may record individual local steps, but neither is marked implemented until this
  integrated gate is green and the results are recorded.

**Rollback.** Revert publishers/projections as coherent units while retaining routing and the last
valid generated file. Disabling external enrichment must fence outstanding work and return every
consumer to curated/runtime/heuristic presentation; client-specific rollback includes the documented
reload/restart and never deletes user-owned configuration.

**Dependencies and effort.** S5.1 depends on Wave 6 S6.3; S5.2 and S5.3 may be prepared in parallel
but merge against the S5.1 snapshot contract; S5.4 is last. Estimated effort: 8–12 developer-days
plus real-client qualification across the finite live matrix.
