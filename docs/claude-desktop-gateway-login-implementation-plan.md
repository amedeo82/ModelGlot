# Implementation Plan: Reversible Claude Desktop Gateway Integration

Status: proposed; reversible lifecycle not implemented on `main`
Index: [`implementation-plan-index.md`](implementation-plan-index.md)
Date: 2026-11-12; revalidated on 2026-11-30; connector research added on 2026-11-27
Input: [`claude-desktop-gateway-login-analysis.md`](claude-desktop-gateway-login-analysis.md)
Audience: maintainers and contributors

This plan converts the Claude Desktop gateway/login analysis into an ordered, reviewable
implementation. The target behavior is a reversible modelglot-owned Desktop configuration that
routes inference through ModelGlot when selected without removing normal Claude.ai sign-in or
destroying the native login/bootstrap state.

The plan does not attempt to make standard Claude.ai identity and 3P gateway identity
simultaneous. Anthropic documents them as alternative deployment modes.

## Current Step Status

Historical baseline: `main` at commit `35aa22e3`. The current local connector status was updated on
2026-12-12 and is owned by the CONNECTORS plan; the lifecycle rows below continue to describe the
reversible gateway work that remains open.

| Step | Status | Evidence / remaining work |
| --- | --- | --- |
| S0.1 | Partially complete | Focused Desktop unit, API, runtime, cleanup, and E2E tests exist, but the recorded baseline is not part of this document. |
| S0.2 | Open | No live cross-version Claude Desktop compatibility matrix is recorded. |
| S0.3 | Open | The default deployment policy remains undecided. |
| S1.1 | Open | No restore journal exists. |
| S1.2 | Open | Native state capture and restoration helpers do not exist. |
| S1.3 | Open | Connected state still requires `deploymentMode == "3p"` and absent `hybridPointer`. |
| S2.1 | Open | Connect still removes `hybridPointer` and forces `deploymentMode: "3p"`. |
| S2.2 | Open | Disconnect still selects the Default profile and forces `deploymentMode: "1p"`. |
| S2.3 | Partially complete | Refresh/disconnect preserve a later external selection and regression tests cover it; the pre-Connect journal and complete conflict policy remain absent. |
| S2.4 | Open | Legacy `3p`-state migration is not implemented. |
| S3.1 | Open | The integration status does not expose chooser or restoration state. |
| S3.2 | Open | The Admin integration card does not describe reversible mode selection. |
| S3.3 | Partially complete | README documents the current destructive lifecycle, standard/3P limits, and lack of native-profile restoration; the target reversible lifecycle remains undocumented. |
| S4.1 | Partially complete | The existing Desktop E2E test covers the current destructive lifecycle, not the reversible contract. |
| S4.2 | Open | The reversible implementation does not yet have a quality-gate result. |
| S4.3 | Open | No manual acceptance matrix for the reversible lifecycle is recorded. |
| S4.4 | Open | No release note or rollback guidance for the reversible lifecycle exists. |

A step marked **Open** has not satisfied this plan's acceptance criteria. **Partially
complete** means a named part exists but the step still requires further work.

---

## 0. Ground Rules

These apply to every implementation step.

1. **One behavioral concern per pull request.** Steps below propose one PR per step unless a
   step explicitly requires otherwise.
2. **PR title prefixes are mandatory.** Changes under `src/`, `tests/`, `e2e/`, `README.md`,
   or `pyproject.toml` use exactly one of `patch: `, `minor: `, or `major: ` followed by a
   description. This is a user-visible behavioral change and therefore uses `minor: `.
3. **Do not modify unrelated working-tree changes.** The current checkout already contains
   unrelated modified or untracked documentation. Implementation must stage only files owned by
   the relevant step.
4. **Tests accompany behavior.** Every change to the Desktop lifecycle adds focused unit
   tests and relevant API, runtime, cleanup, or end-to-end coverage.
5. **Preserve ownership boundaries.** ModelGlot may modify only the modelglot-owned profile and fields it
   explicitly owns. It must not rewrite unknown user fields or the native credential store.
6. **Preserve `hybridPointer`.** Do not synthesize, normalize, or delete the undocumented
   value. Preserve it exactly when present and continue working when it is absent.
7. **Preserve idempotency and rollback.** Connect, refresh, and disconnect must remain safe
   to retry after interruption.
8. **No credential leakage.** Do not write proxy tokens, Anthropic tokens, or other secrets to
   logs, diagnostics, exception messages, or new plaintext state files.
9. **No version edits.** Versions are managed by the release pipeline.
10. **Documentation ships with code.** README and user-facing behavior updates must be in the
    same PR as the code they describe.

Effort estimates are rough developer-days for a maintainer already familiar with the project.

---

## 1. Target State

### 1.1 Behavioral contract

After the implementation:

- Connect creates or updates the modelglot-owned gateway profile.
- Connect selects that profile.
- Connect preserves `hybridPointer` if it exists.
- Connect does not force the deployment chooser away from Claude.ai.
- Connect preserves the selected native profile and its pointer in a recoverable journal.
- Refresh rotates only modelglot-owned gateway fields.
- Disconnect restores the previous profile, pointer, and deployment state.
- If safe restoration is impossible, the Desktop configuration remains valid and standard
  sign-in remains reachable.
- ModelGlot never revokes Anthropic credentials and never explicitly disables skills, plugins, or
  connectors.

### 1.2 Explicit non-goals

The implementation must not:

- proxy Anthropic-hosted connectors;
- reproduce or modify Claude.ai account content;
- emulate Claude.ai identity inside a 3P session;
- patch Claude Desktop binaries or private JavaScript bundles;
- write to the Claude Desktop credential store;
- guarantee that account-synchronized skills and plugins are present in 3P;
- poll private Claude.ai endpoints or reuse Anthropic account credentials to emulate
  continuous synchronization;
- add gateway-only mode in the first implementation wave.

---

## 2. State Model

Introduce an explicit persisted journal for the reversible lifecycle. The journal must be
modelglot-owned, local, atomic, and sufficient to reconstruct the user's pre-Connect state.

Recommended record shape:

```json
{
  "version": 1,
  "root": "<resolved Claude-3p root>",
  "previous_applied_id": "<native profile id or null>",
  "previous_hybrid_pointer": "<preserved value or null>",
  "previous_deployment_mode": "any | 3p | 1p | null",
  "fingerprint": "<hash of previous profile selection state>"
}
```

Requirements:

- Store it in an modelglot-owned state directory, not inside Claude Desktop's `configLibrary`.
- Use the same atomic-write helper used by the existing Desktop integration.
- Do not store tokens, credentials, model definitions, or profile contents in the journal.
- Treat `null` and an absent value as distinct only where that distinction is required to
  restore the original state exactly.
- Version the schema so future changes can migrate or discard it safely.
- Delete the journal only after restoration is complete and verified.

---

## 3. Waves

### Wave 0 — Baseline and compatibility discovery

### S0.1 — Capture the current Desktop integration baseline

**Goal.** Establish the exact behavior and test baseline before changing the lifecycle.

**Changes.**

- No production source changes.
- Record the results of the focused test suite and the current lint/type-check baseline.
- Add a test inventory to the implementation branch or implementation notes, covering:
  - connect;
  - refresh;
  - disconnect;
  - pending disconnect;
  - unrelated selected profile;
  - managed-policy rejection;
  - Windows legacy-root migration.

**Commands.**

```powershell
uv run pytest tests/harnesses/test_claude_desktop_integration.py tests/api/test_claude_desktop_integration.py tests/runtime/test_integration_startup.py tests/harnesses/test_integration_cleanup.py
uv run ruff check src/modelglot/harnesses/claude_desktop_integration.py tests/harnesses/test_claude_desktop_integration.py tests/api/test_claude_desktop_integration.py
uv run ty check
```

**Acceptance.**

- The focused suite passes before implementation.
- Existing failures, if any, are recorded separately and are not attributed to the new work.
- The exact commands and results are available in the PR description.

**Effort.** 0.25 day.

---

### S0.2 — Build a live Desktop compatibility matrix

**Goal.** Validate the assumptions that depend on undocumented `configLibrary` behavior.

**Changes.**

- No production source changes.
- On disposable test profiles or a dedicated OS account, capture before-and-after snapshots of:
  - `configLibrary/_meta.json`;
  - `configLibrary/<selected-profile>.json`;
  - `claude_desktop_config.json`;
  - the Claude Desktop diagnostic report;
  - the login-screen choices;
  - `main.log` configuration and mode events.
- Exercise at least:
  1. a Desktop release that supports `deploymentMode`;
  2. the oldest release still supported by the project;
  3. a machine with no prior `Claude-3p` directory;
  4. a machine with a native profile and `hybridPointer`;
  5. a machine with a native profile without `hybridPointer`.
- Verify whether `deploymentMode: "any"` leaves the Claude.ai sign-in choice available.
- Verify that removing `hybridPointer` is what suppresses the native choice in the affected
  releases.

**Acceptance.**

- The matrix records the Desktop version and effective result for every case.
- The implementation chooses a compatibility policy based on observed behavior rather than
  assumptions about the private pointer.
- If no second release can be tested, the PR records that limitation and the implementation
  keeps the behavior conservative by default.

**Effort.** 1 day.

---

### S0.3 — Decide the default deployment policy

**Goal.** Record the maintainer decision before changing behavior.

**Decision.**

Recommended default:

- use `deploymentMode: "any"`;
- preserve `hybridPointer`;
- leave an explicit gateway-only mode out of scope.

Alternative, rejected for the first release:

- continue forcing `3p`.

**Acceptance.**

- The decision, rationale, and rollback path are recorded in the PR description.
- The README wording in later steps uses the approved semantics.

**Effort.** 0.25 day.

---

### Wave 1 — Reversible state and pure configuration helpers

### S1.1 — Add the Desktop restore journal

**Goal.** Persist the minimum information required to restore the user's previous Desktop
configuration without storing credentials or profile contents.

**Changes.**

- `src/modelglot/config/paths.py` — add a dedicated path for the Desktop restore
  journal under the modelglot-owned state directory.
- `src/modelglot/harnesses/claude_desktop_integration.py`:
  - add a typed journal structure;
  - add strict parsing and validation;
  - add atomic create, read, replace, and remove operations;
  - reject unknown schema versions with a recoverable error;
  - keep the journal separate from the pending-disconnect marker because it describes the
    desired restoration target, not an in-progress cleanup.
- `src/modelglot/runtime/integration_service.py` — pass the journal path to the Desktop
  integration without changing startup behavior.

**Tests.**

Add focused cases in `tests/harnesses/test_claude_desktop_integration.py`:

- journal is created atomically with the expected schema;
- an existing valid journal round-trips;
- missing optional previous values round-trip as `null`;
- unknown versions are rejected;
- malformed JSON is rejected without overwriting the original;
- a journal for a different root is rejected;
- the journal contains no API key or profile payload;
- write failure leaves the prior journal intact.

**Acceptance.**

- The journal can survive process termination between every connect mutation.
- No secret is present in the journal.
- Existing connect and disconnect tests remain green before lifecycle behavior changes.

**PR title.** `minor: Persist a recoverable Claude Desktop restoration journal`

**Effort.** 1 day.

---

### S1.2 — Separate native state capture from restoration

**Goal.** Make the current-state capture logic pure and independently testable.

**Changes.**

- `src/modelglot/harnesses/claude_desktop_integration.py`:
  - introduce a helper that captures the selected profile ID, `hybridPointer`, and
    `deploymentMode` from a loaded library;
  - make it preserve the distinction between an absent pointer and a present pointer;
  - introduce a helper that validates a candidate previous profile before it can be restored;
  - do not mutate Claude Desktop state in these helpers.
- Keep `_Library` as the owner of parsed configuration state.

**Tests.**

- selected native profile is captured;
- absent `hybridPointer` is captured correctly;
- present `hybridPointer` is preserved exactly, including nested JSON types;
- absent, `any`, `3p`, and `1p` deployment modes are distinguished;
- a previous profile ID that no longer exists is identified as unrestorable;
- the helper does not write files.

**Acceptance.**

- Capture and validation behavior is fully covered without filesystem mutation.
- The implementation does not yet change the user-visible lifecycle.

**Effort.** 0.75 day.

---

### S1.3 — Define and validate the effective active state

**Goal.** Replace the current `hybridPointer`-absence requirement with a model that reflects
the new reversible contract.

**Changes.**

- `src/modelglot/harnesses/claude_desktop_integration.py`:
  - split the current `active` concept into:
    - `gateway_configured`: the ModelGlot profile is selected and contains valid modelglot-owned gateway
      fields;
    - `native_login_available`: the Desktop metadata retains a valid native profile or
      pointer state and the deployment chooser has not been forced off;
    - `connected`: the public integration status reported to the Admin UI.
  - keep `_current()` responsible for validating the gateway URL, credential, model-discovery
    setting, and ModelGlot ownership header;
  - never infer that standard login is unavailable merely because `hybridPointer` is absent;
  - treat `deploymentMode: "3p"` as gateway-only configuration, while `any` or an absent mode
    remains chooser-enabled.

**Tests.**

- gateway profile selected with `any` is configured but chooser-enabled;
- gateway profile selected with `3p` is gateway-only;
- gateway profile selected with `1p` is reported as a conflict rather than silently claiming
  the gateway is active;
- a valid native profile remains selected after the ModelGlot profile is registered but not
  applied;
- `hybridPointer` absence does not itself mean login was destroyed;
- a modified ModelGlot URL or token causes the current-state check to fail;
- a non-ModelGlot profile with the same ID is rejected.

**Acceptance.**

- The new state model expresses configuration, mode, and connection status independently.
- Existing API response semantics remain backward compatible or receive an explicit versioned
  update in S3.2.

**Effort.** 1 day.

---

### Wave 2 — Reversible connect and disconnect

### S2.1 — Make Connect preserve native login state

**Goal.** Change Connect so it no longer removes `hybridPointer` and no longer forces the
Desktop into gateway-only mode by default.

**Changes.**

- `src/modelglot/harnesses/claude_desktop_integration.py`, `configure()`:
  - capture the previous selected profile, `hybridPointer`, and deployment mode before any
    mutation;
  - write the restore journal before mutating `_meta.json` or `claude_desktop_config.json`;
  - register and select the ModelGlot profile without deleting `hybridPointer`;
  - set `deploymentMode` to `any` when the file previously had no effective mode or had `any`;
  - preserve an existing user-selected mode unless it conflicts with the gateway profile;
  - if the existing mode is `1p`, report a conflict or require explicit user choice rather
    than silently overwriting it;
  - keep all existing profile-field merging, URL validation, egress preservation, and model
    preservation behavior.
- Do not add a `3p` compatibility fallback that again removes native state. If a release does
  not support `any`, report the effective incompatibility and leave native state intact.

**Tests.**

Extend `tests/harnesses/test_claude_desktop_integration.py`:

- Connect preserves an existing `hybridPointer` exactly;
- Connect preserves a native profile entry;
- Connect writes `deploymentMode: "any"` when no mode was present;
- Connect does not change an existing compatible mode;
- Connect refuses to replace an incompatible `1p` mode without explicit intent;
- the journal exists before the first metadata mutation;
- existing `inferenceModels`, custom headers, and egress fields remain unchanged;
- unknown top-level profile fields remain unchanged;
- a failed metadata write leaves the journal available for retry;
- a failed mode write can be retried without losing the previous state.

**Acceptance.**

- No Connect path removes or synthesizes `hybridPointer`.
- The standard sign-in choice remains available on supported Desktop versions.
- Existing gateway configuration and model discovery behavior remain intact.

**PR title.** `minor: Preserve native Claude Desktop sign-in when connecting the gateway`

**Effort.** 1.5 days.

---

### S2.2 — Implement profile restoration on Disconnect

**Goal.** Restore the user's previous Desktop profile instead of selecting an empty Default
profile and forcing `1p`.

**Changes.**

- `src/modelglot/harnesses/claude_desktop_integration.py`, `_disconnect()`:
  - load and validate the restore journal;
  - verify that the journal still belongs to the current root and ModelGlot ownership state;
  - if the recorded previous profile exists and remains valid, restore it as `appliedId`;
  - restore the recorded `hybridPointer` exactly when it was present;
  - remove the pointer only when the journal proves ModelGlot added it, which the new Connect path
    never does;
  - restore the previous deployment mode, mapping an absent value to removal of the modelglot-owned
    key or an explicit `any` according to the approved compatibility policy;
  - remove the ModelGlot profile and ModelGlot library entry;
  - verify the final state before deleting the journal;
  - remove the journal only after successful verification;
  - if restoration fails, keep the pending-disconnect marker and journal for a later retry.
- Retain the existing empty Default profile only as a last-resort fallback when no previous
  profile can be restored.
- Do not delete a native profile or user-owned profile.

**Tests.**

- Disconnect restores the previous profile ID.
- Disconnect restores the exact previous `hybridPointer`.
- Disconnect restores the previous deployment mode.
- Disconnect removes the ModelGlot profile and ModelGlot entry.
- Disconnect leaves a native profile and its fields untouched.
- Disconnect works when the journal has no previous profile.
- Disconnect uses the safe fallback when the recorded profile no longer exists.
- Disconnect refuses to overwrite a newer user-owned selection that conflicts with the
  journal.
- interruption at every write boundary leaves a retryable state;
- the journal is deleted only after verified restoration;
- the pending-disconnect marker continues to block a conflicting new Connect until cleanup
  completes.

**Acceptance.**

- Connect → native profile → Disconnect returns the Desktop configuration to the captured
  pre-Connect state.
- No native profile is deleted or recreated.
- Interrupted cleanup is resumable.

**Effort.** 2 days.

---

### S2.3 — Preserve the native profile when the user selects it manually

**Goal.** Handle the case where the user chooses Claude.ai after ModelGlot has applied its profile.

**Changes.**

- `src/modelglot/harnesses/claude_desktop_integration.py`:
  - refresh must not reactivate the ModelGlot profile if another profile is now selected;
  - Disconnect must not restore an obsolete profile over a deliberate newer user selection;
  - define the conflict rule explicitly in code and document it;
  - retain the ModelGlot profile and journal until the user explicitly disconnects or the journal
    can be safely superseded.
- If the native profile ID cannot be determined from the current metadata, do not guess.

**Tests.**

- Refresh does not reselect the ModelGlot profile after the user selects another profile.
- Disconnect recognizes a deliberate newer selection and does not overwrite it.
- Refresh remains idempotent when the ModelGlot profile is still selected.
- A stale journal cannot force restoration over a newer selection.

**Acceptance.**

- The user can switch to Claude.ai after connecting without ModelGlot switching the profile back
  on the next server refresh.
- The integration status truthfully reports that the ModelGlot gateway profile is configured but
  not currently selected.

**Effort.** 1 day.

---

### S2.4 — Define a safe migration from the existing destructive behavior

**Goal.** Make installations created by the old Connect flow recoverable.

**Changes.**

- On startup or Connect, detect an existing ModelGlot installation whose metadata lacks
  `hybridPointer` and whose mode is `3p`.
- Do not infer the original native pointer or profile automatically.
- Surface a migration status that tells the user that native sign-in state cannot be recovered
  automatically and that Claude Desktop may need to be relaunched to recreate its chooser.
- Provide a recovery path that:
  - leaves the existing gateway profile available;
  - does not delete any native profile;
  - changes the mode to `any` only after explicit user confirmation;
  - does not fabricate `hybridPointer`.
- Ensure the old pending-disconnect marker and new restore journal can coexist safely.

**Tests.**

- legacy ModelGlot state is detected;
- detection does not mutate state;
- explicit migration changes `3p` to `any` and preserves profiles;
- migration does not create a fake pointer;
- a legacy pending disconnect is completed before migration;
- migration is idempotent.

**Acceptance.**

- Existing users can adopt the new reversible behavior without losing their gateway setup.
- No migration can overwrite an unknown native state.

**Effort.** 1 day.

---

### Wave 3 — API, Admin UI, and user documentation

### S3.1 — Extend the integration status response

**Goal.** Expose chooser and restoration state to the Admin UI and diagnostics without
exposing secrets.

**Changes.**

- `src/modelglot/api/admin_routes.py` — extend the Desktop integration status model
  with non-secret fields such as:
  - `gateway_profile_configured`;
  - `gateway_profile_selected`;
  - `deployment_mode`;
  - `deployment_chooser_enabled`;
  - `native_login_state`;
  - `restore_pending`;
  - `legacy_migration_available`.
- Keep the existing `connected` field backward compatible.
- Add an explicit `mode` or `state` enum if needed to avoid ambiguous booleans.
- Never expose `hybridPointer`, profile contents, proxy tokens, or journal paths that reveal
  sensitive data.

**Tests.**

- status distinguishes configured-but-not-selected from selected and connected;
- status reports `any`, `3p`, `1p`, or absent deployment mode;
- status reports legacy migration availability;
- response contains no token or pointer value;
- existing consumers continue to receive a valid `connected` boolean.

**Acceptance.**

- The API reports the new lifecycle accurately and without sensitive values.
- API schemas and validation tests pass.

**Effort.** 1 day.

---

### S3.2 — Update the Admin integration card

**Goal.** Make the reversible behavior visible and understandable in the product UI.

**Changes.**

- `src/modelglot/api/admin_static/index.html` — update the Claude Desktop integration
  copy to explain:
  - the gateway profile is applied;
  - standard Claude.ai sign-in remains available;
  - account-hosted Anthropic connectors remain exclusive to standard Desktop.
- `src/modelglot/api/admin_static/admin.js` — render the new status fields and offer
  clear actions for:
  - Connect;
  - Disconnect;
  - Restore/confirm legacy migration where applicable.
- Do not add an automatic destructive migration action.
- Preserve accessibility and existing UI test conventions.

**Tests.**

- Admin API/UI tests verify the new status values.
- The card remains usable when the deployment mode is absent.
- The UI does not claim that Claude.ai account content synchronizes into 3P.
- Existing E2E integration flow remains functional.

**Acceptance.**

- A user can understand why standard login is still offered and how to return to it.
- No UI wording promises unsupported simultaneous identity behavior.

**Effort.** 1 day.

---

### S3.3 — Update README and user documentation

**Goal.** Document the final behavior and its limitations accurately.

**Changes.**

- `README.md`, “Connect Your Client” section:
  - state that Claude Desktop on 3P supports MCP connectors, skills, and plugins;
  - state that user-added and account-backed extensions are different models;
  - state that connectors hosted by Anthropic require standard Claude Desktop;
  - if the one-time import option is implemented, state that it is history-only and
    must be explicitly enabled;
  - explain the standard/3P choice on the Claude Desktop sign-in screen;
  - explain that Disconnect restores the previously selected Desktop configuration;
  - retain the instruction to fully quit Desktop before connect or disconnect.
- Update the integration status wording in any Admin documentation.
- Link the analysis and implementation-plan documents if repository policy permits internal
  engineering documents to be linked from user documentation.

**Acceptance.**

- README instructions match the implemented lifecycle.
- No statement implies that `ANTHROPIC_BASE_URL` configures the Desktop application.
- The documented limitations match the vendor behavior.

**Effort.** 0.5 day.

---

### Wave 4 — End-to-end validation and release readiness

### S4.1 — Extend the Desktop integration end-to-end suite

**Goal.** Verify the complete lifecycle through the Admin API and, where available, the
Desktop UI.

**Changes.**

- `e2e/test_claude_desktop_integration.py`:
  - connect from the Admin UI;
  - verify the gateway profile and chooser-enabled mode;
  - refresh without changing login state;
  - disconnect and verify the previous profile and pointer are restored;
  - verify a second connect is idempotent.
- Add a fixture for a pre-existing native profile with `hybridPointer`.
- Add a fixture for a native profile without `hybridPointer`.
- Keep platform-specific behavior behind the existing platform checks.

**Acceptance.**

- The E2E lifecycle passes on the supported CI platforms.
- The E2E test does not require or modify a real user's Anthropic session.
- A failure produces a diagnostic artifact containing the before/after Desktop metadata.

**Effort.** 1.5 days.

---

### S4.2 — Run the complete quality gate

**Goal.** Verify that the implementation does not regress the wider project.

**Commands.**

```powershell
uv run pytest tests/harnesses/test_claude_desktop_integration.py tests/api/test_claude_desktop_integration.py tests/runtime/test_integration_startup.py tests/harnesses/test_integration_cleanup.py
uv run pytest tests/contracts
uv run ruff check .
uv run ty check
```

If the repository's CI wrapper is the canonical full-suite command, run the relevant wrapper
check for the supported platform as well:

```powershell
./scripts/ci.ps1
```

**Acceptance.**

- Focused Desktop tests pass.
- Contract tests pass.
- Ruff and type checks pass.
- The full CI-equivalent suite passes, or any unrelated failure is identified with evidence
  and approved by a maintainer.
- No test writes to a real `%LOCALAPPDATA%\Claude-3p` or user `~/.claude` directory.

**Effort.** 0.5 day.

---

### S4.3 — Perform a manual acceptance matrix

**Goal.** Validate the behavior against real Claude Desktop releases after automated tests
pass.

**Matrix.**

| Scenario | Expected result |
| --- | --- |
| Fresh install, no native profile | Gateway profile is selectable; standard sign-in choice is not destroyed |
| Existing native profile with pointer | Connect preserves pointer and profile; Disconnect restores both |
| Existing native profile without pointer | Connect and Disconnect succeed without fabricating a pointer |
| User selects Claude.ai after Connect | Refresh does not switch back; Disconnect does not overwrite the newer choice |
| Gateway restart with token rotation | Gateway fields update; profile selection and pointer do not change |
| Interruption during Disconnect | Retry completes restoration and removes the pending marker |
| Legacy ModelGlot state from the old implementation | Migration is detected and requires explicit confirmation |
| MDM-managed Desktop | Connect fails safely and leaves managed configuration untouched |

**Acceptance.**

- Each expected result is confirmed on at least one supported Desktop release.
- Screenshots or diagnostic excerpts are attached to the PR without exposing secrets.
- Known unsupported releases are documented.

**Effort.** 1 day.

---

### S4.4 — Prepare release notes and rollback guidance

**Goal.** Make the behavior change safe for users to adopt.

**Changes.**

- Add a release-note entry describing:
  - Connect no longer removes native sign-in state;
  - the Desktop application may show both the provider-configuration and Claude.ai choices;
  - Disconnect restores the previously selected profile;
  - existing users may require a one-time explicit migration from legacy `3p` state.
- Document how to roll back to the previous release and how to manually restore the gateway
  profile if the new flow is problematic.

**Acceptance.**

- The release note contains no secrets.
- Rollback instructions identify which files ModelGlot owns and which files the user must not edit
  by hand unless necessary.

**Effort.** 0.5 day.

---

## 4. Dependency Map

| Step | Depends on | Produces |
| --- | --- | --- |
| S0.1 | none | Baseline test and quality results |
| S0.2 | none | Desktop compatibility matrix |
| S0.3 | S0.2 | Approved deployment policy |
| S1.1 | S0.3 | Restore journal and path |
| S1.2 | S0.3 | Pure state-capture helpers |
| S1.3 | S1.2 | New active-state model |
| S2.1 | S1.1, S1.3 | Non-destructive Connect |
| S2.2 | S2.1 | Restoring Disconnect |
| S2.3 | S2.1 | User-selection conflict rules |
| S2.4 | S2.1, S2.2 | Legacy migration path |
| S3.1 | S2.2, S2.3, S2.4 | Extended integration status API |
| S3.2 | S3.1 | Updated Admin UI |
| S3.3 | S2.1–S2.4 | Accurate README |
| S4.1 | S2.1–S3.3 | Expanded E2E coverage |
| S4.2 | S4.1 | Full quality-gate result |
| S4.3 | S4.2 | Real Desktop acceptance evidence |
| S4.4 | S4.3 | Release note and rollback guidance |

Steps S1.1 and S1.2 may proceed in parallel after S0.3. S2.2, S2.3, and S2.4 may proceed in
parallel after S2.1, provided they agree on the shared state and journal helpers.

---

## 5. Proposed Pull Requests

### PR 1 — Reversible Desktop state foundation

- S1.1, S1.2, S1.3
- Title: `minor: Add reversible Claude Desktop gateway state management`
- No user-visible lifecycle change.

### PR 2 — Preserve native sign-in and restore on disconnect

- S2.1, S2.2, S2.3, S2.4
- Title: `minor: Preserve native Claude Desktop sign-in around the gateway`
- Primary behavioral change.
- Includes the legacy migration path.

### PR 3 — Expose the new lifecycle in the Admin UI

- S3.1, S3.2, S3.3
- Title: `minor: Explain Claude Desktop gateway and sign-in modes in the Admin UI`
- Includes README documentation.

### PR 4 — End-to-end validation and release readiness

- S4.1, S4.2, S4.3, S4.4
- Title: `patch: Validate the reversible Claude Desktop gateway lifecycle`
- Test expansion and release documentation; may be folded into PR 2 if the project prefers
  fewer pull requests.

---

## 6. Final Acceptance Checklist

- [ ] No production Connect path removes `hybridPointer`.
- [ ] No production Connect path silently forces `deploymentMode: "3p"`.
- [ ] A native profile remains restorable after a gateway connection.
- [ ] Disconnect restores the previous profile and pointer.
- [ ] Refresh changes only modelglot-owned gateway fields.
- [ ] A deliberate user selection is not overwritten by refresh or disconnect.
- [ ] The journal contains no secrets and uses atomic writes.
- [ ] Interrupted connect or disconnect operations are retryable.
- [ ] Legacy ModelGlot state has an explicit, non-destructive migration path.
- [ ] MDM-managed installations remain protected.
- [ ] The Admin API and UI describe the effective mode accurately.
- [ ] README documents the standard/3P distinction and Anthropic-hosted connector limitation.
- [ ] Focused tests, contract tests, Ruff, type checking, and CI-equivalent checks pass.
- [ ] At least one real Claude Desktop release passes the manual acceptance matrix.

---

## 7. Managed Connector Provisioning — Microsoft 365, Composio, and local connectors

Status: C2 implemented; C1 and C4 partially complete; remote C0 and C3 open as of the historical
`main@35aa22e3` baseline (2026-11-30). The local Cua Driver and Headroom actions are implemented by S2.2 in
[`claude-desktop-connectors-implementation-plan.md`](claude-desktop-connectors-implementation-plan.md#s22--enabledisable-actions-and-persistent-opt-out);
cross-platform live qualification remains open.
Scope: the modelglot-owned Claude Desktop 3P profile, including Composio Connect, the
remote Microsoft 365 entry shown under **Add server → Remote templates**, and opt-in
local Cua Driver and Headroom STDIO entries.

| Step | Status | Evidence / remaining work |
| --- | --- | --- |
| C0 | Open | No recorded live remote OAuth or Microsoft 365 workflow validation. Local STDIO evidence does not qualify the remote connector paths. |
| C1 | Partially complete | Template builders, idempotent merge, status, and secret-redaction tests exist. Remote entries without `transport` and built-in entries mixed with `url`/`transport`/`command` are not rejected as required. |
| C2 | Complete | Connector payloads, `PUT /admin/api/integrations/claude-desktop/connectors`, runtime configuration, and Admin controls are present with API and E2E coverage. |
| C3 | Open; conditional | No credential-helper packaging exists. It is required only for the Composio consumer-key fallback, not for the OAuth path. |
| C4 | Partially complete | Unit/API/E2E tests and user documentation exist; negative C1 cases and the live C0/section 7.6 matrix remain open. |

**Recommended deployment strategy: Composio first.** Composio's `MICROSOFT_365` toolkit
covers Outlook, OneDrive, OneNote, Teams, SharePoint, Excel, Word, PowerPoint, To Do, and
Bookings through Microsoft Graph, alongside the other app toolkits available through the same
MCP connection. For broad personal-productivity use cases, one Composio connector therefore
covers the principal Microsoft 365 workflows without a second Microsoft-specific MCP server.
Each upstream account still needs its own OAuth grant and the required operations and scopes
must be validated before rollout.

The direct Microsoft 365 connector remains an optional specialist alternative when the
deployment needs Anthropic's documented Graph tools, tenant-specific consent and tool
policies, the built-in local data path, or brokered device-based Conditional Access. Do not
enable Composio and a direct Microsoft 365 connector by default on the same profile: duplicate
capabilities create unnecessary OAuth grants and ambiguous tool selection.

### 7.1 Supported configuration path and current ModelGlot behavior

Claude Desktop on 3P reads managed connectors from the `managedMcpServers` array in the
applied configuration. Entries can describe a remote HTTP/SSE server, a local stdio command,
or a server bundled with Desktop. Managed entries appear automatically in the user's connector
list, cannot be removed by the user, and support per-tool `allow`, `ask`, and `blocked`
policies. Remote entries use `transport`, not the `type` field used by a plugin's `.mcp.json`.

The inference gateway does not proxy these connectors. Claude Desktop connects to each remote
MCP server from the device, and connector OAuth tokens are stored by Desktop in the operating
system's secure storage. ModelGlot must not route connector traffic through its inference
proxy, collect connector tokens, or copy them between profiles or devices.

The current `_update_profile()` merge in
`src/modelglot/harnesses/claude_desktop_integration.py` preserves unknown profile fields.
Consequently, a `managedMcpServers` array saved in the ModelGlot profile through Desktop's
in-app configuration window survives Connect and Refresh. ModelGlot now also provides
connector-specific templates, merge/status helpers, Admin API payloads, and UI controls.
Cua Driver and Headroom are local opt-in entries: Enable resolves an already-installed
absolute executable, performs a bounded MCP `initialize`/`tools/list` validation, and
never persists the discovered catalog. Disable removes only an unchanged
ModelGlot-owned entry; refresh never re-enables an explicit local opt-out, and a
configured entry whose executable disappears remains present as `missing`.
Cua uses the version-tolerant `toolPolicy` with the `"*": "ask"` baseline and the reviewed
read-only maintenance allowlist, so future tools remain
approval-gated without a static tool-name map or count.
Credential helpers remain unimplemented. Validation does not yet reject every malformed mixed
shape required by C1, specifically remote entries without `transport` and built-in entries that
also carry `url`, `transport`, or `command`. Disconnect currently deletes the ModelGlot profile,
so its connector entries must be exported or recreated before a later reconnect; ModelGlot does
not revoke the separate connector OAuth sessions.

Use **Developer → Configure Third-Party Inference… → Connectors** to build and validate an
entry. **Test this connection** performs MCP `initialize` and `tools/list`, then save the entry
in the selected ModelGlot profile. An exported **JSON config** can contain the inference API
key in plaintext: handle it as a secret and never commit or attach an unredacted export. Do
not copy `configLibrary/` between devices or OS users: the inference key may be sealed to the
original user's secure storage.

Official references:

- <https://claude.com/docs/third-party/claude-desktop/extensions#managed-mcp-servers-admin>
- <https://claude.com/docs/third-party/claude-desktop/configuration#managedmcpservers>
- <https://claude.com/docs/third-party/claude-desktop/in-app-configuration>
- <https://claude.com/docs/third-party/claude-desktop/data-storage#credentials>

### 7.2 Optional Microsoft 365 remote connector — the screenshot's template

Use this section only when the direct connector is required instead of, or after a deliberate
comparison with, Composio's Microsoft 365 toolkit. This is the entry under **Add server →
Remote templates → Microsoft 365**. It is a
3P-specific managed deployment, not the built-in local server or the account-backed
Microsoft 365 directory connector used by standard Desktop. The remote service is hosted by
Anthropic; Microsoft 365 data in transit passes through Anthropic's US-based infrastructure
without being stored there. The hosted server has not been evaluated for HIPAA compliance.
Use the local alternative in section 7.3 when that data path is not acceptable.

Prerequisites: a Microsoft 365 tenant and a Global Administrator or Cloud Application
Administrator. Setup also requires an Anthropic allowlist entry, normally completed in two to
three business days.

1. In Microsoft Entra, grant tenant admin consent to Anthropic's multi-tenant connector app
   `07c030f6-5743-41b7-ba00-0a6e85f37c17` by opening this URL after replacing the placeholder:

   ```text
   https://login.microsoftonline.com/YOUR_TENANT_ID/adminconsent?client_id=07c030f6-5743-41b7-ba00-0a6e85f37c17
   ```

   Review the requested delegated Graph permissions. The consent list can include write
   scopes such as `Mail.Send` and `Files.ReadWrite.All`; revoke unwanted write scopes before
   rollout rather than treating the default consent as read-only.
2. In **Entra admin center → App registrations → New registration**, create a separate public
   client for Desktop. Select **Accounts in this organizational directory only** and add
   `http://127.0.0.1/callback` under the **Mobile and desktop applications** platform, not
   **Web**. Record its Application (client) ID and Directory (tenant) ID.
3. In that registration, add the Anthropic connector application's delegated
   `access_as_user` permission and grant admin consent for it.
4. Send the tenant ID and Desktop client ID to the Anthropic representative or support for
   allowlisting. Sign-in can succeed before this step finishes, but calls then fail with
   `Client application is not authorized for this resource`.
5. In Desktop's **Connectors** section choose **Add server → Microsoft 365**, enter the tenant
   ID, client ID, and the scope below, then test and save. The resulting non-secret profile
   fragment is:

   ```json
   {
     "managedMcpServers": [
       {
         "name": "m365",
         "url": "https://microsoft365.mcp.claude.com/mcp",
         "transport": "http",
         "oauth": {
           "clientId": "APPLICATION_CLIENT_ID",
           "tenantId": "DIRECTORY_TENANT_ID",
           "scope": "api://07c030f6-5743-41b7-ba00-0a6e85f37c17/access_as_user offline_access"
         }
       }
     ]
   }
   ```

6. Allow outbound HTTPS from each device to `login.microsoftonline.com` and
   `microsoft365.mcp.claude.com`. The remote service, not the device, calls Microsoft Graph.
   Also allow MCP traffic if the secure web gateway classifies it separately.
7. Each user opens **Customize → Connectors**, selects **Connect** next to Microsoft 365, and
   signs in through their own tenant account. Changing the URL or OAuth scopes requires a new
   sign-in.

Keep Microsoft Entra consent as the primary authorization boundary. Add `toolPolicy` blocks
for unwanted write tools as a second, device-side boundary; a block does not revoke Graph
scopes, and revoking a scope does not remove the corresponding tool from Desktop's catalog.

Official guide and security details:

- <https://claude.com/docs/third-party/claude-desktop/connectors-m365#remote-connector>
- <https://claude.com/docs/third-party/claude-desktop/mcp-sign-in>
- <https://support.claude.com/en/articles/12684923-microsoft-365-connector-security-guide>

### 7.3 Microsoft 365 built-in local alternative

The built-in server under **Add server → Built-in → Microsoft 365** runs on the user's device
and calls Microsoft Graph directly. No Microsoft 365 data or tokens pass through Anthropic's
infrastructure, and no Anthropic allowlist is required. Device-based Conditional Access is
supported through brokered sign-in on suitably managed Windows and macOS devices.

Register a **different** public client dedicated to local mode; do not reuse the remote
connector's Desktop client. Configure **Mobile and desktop applications** with
`http://localhost`, set **Allow public client flows** to **Yes**, add the required delegated
Microsoft Graph permissions, and grant admin consent. Add the platform broker redirect URIs
when brokered sign-in is required. The default scope set is read-only; any explicit `scope`
string replaces that set and must remain aligned with the permissions consented in Entra.

The minimal built-in entry is:

```json
{
  "managedMcpServers": [
    {
      "name": "Microsoft 365",
      "server": "microsoft365",
      "tenantId": "DIRECTORY_TENANT_ID",
      "clientId": "LOCAL_MODE_APPLICATION_CLIENT_ID"
    }
  ]
}
```

Do not add `url`, `transport`, or `command` to this entry. Devices need HTTPS access to
`login.microsoftonline.com`, `graph.microsoft.com`, and the tenant's SharePoint and OneDrive
hosts. Use **Test this connection** to confirm that the installed Desktop version includes the
built-in server, then have each user select **Connect**. Do not deploy remote and local
variants with the same display name.

Official references:

- <https://claude.com/docs/third-party/claude-desktop/built-in-connectors>
- <https://claude.com/docs/third-party/claude-desktop/connectors-m365#local-connector>
- <https://claude.com/docs/third-party/claude-desktop/entra-broker>

### 7.4 Composio Connect remote MCP server

Composio Connect is the recommended first connector and the supported shared MCP endpoint for
an existing MCP client:

```text
https://connect.composio.dev/mcp
```

Its Microsoft 365 toolkit provides managed OAuth and broad Graph coverage for Outlook mail and
calendar, OneDrive, OneNote, Teams, SharePoint, Excel, Word, PowerPoint, To Do, and Bookings.
Connecting Composio does not silently grant every upstream app: the user authorizes Composio,
then authorizes Microsoft 365 or another toolkit on first use. Composio exposes seven
meta-tools for discovery, connection management, execution, and remote work. Validate the
specific operations required by the deployment rather than assuming feature or permission
parity with Anthropic's direct connector.

Preferred Desktop 3P OAuth setup:

1. Create or identify the user's Composio For You/Connect account.
2. In Desktop's **Connectors** section choose **Add server → Blank** (shown as **Vuoto** in the
   Italian UI). Set the name to `Composio`, transport to **Streamable HTTP**, and URL to the
   endpoint above. Select OAuth **Auto-register (dynamic client registration)** and no static
   authentication headers.
3. Select **Test this connection**, save, and then select **Customize → Connectors → Connect**.
   Complete the Composio sign-in and organization selection in the system browser. Desktop's
   managed-server OAuth callback is `http://127.0.0.1:53280/callback` if the provider asks for
   it; dynamic registration should not require a pre-registered client.
4. Ask Claude to discover tools for a low-risk use case. On first use of an app, complete the
   short-lived Composio authorization link and retry discovery or execution.

The corresponding entry, with a conservative initial policy, is:

```json
{
  "managedMcpServers": [
    {
      "name": "composio",
      "transport": "http",
      "url": "https://connect.composio.dev/mcp",
      "oauth": true,
      "toolPolicy": {
        "COMPOSIO_SEARCH_TOOLS": "allow",
        "COMPOSIO_GET_TOOL_SCHEMAS": "allow",
        "COMPOSIO_WAIT_FOR_CONNECTIONS": "allow",
        "COMPOSIO_MULTI_EXECUTE_TOOL": "ask",
        "COMPOSIO_MANAGE_CONNECTIONS": "ask",
        "COMPOSIO_REMOTE_WORKBENCH": "blocked",
        "COMPOSIO_REMOTE_BASH_TOOL": "blocked"
      }
    }
  ]
}
```

This policy is a starting point, not a claim that every upstream operation is read-only.
Review it against the actual Composio account and enable remote execution only when required.
Allow HTTPS to `connect.composio.dev` and use Desktop's **Egress** export to capture any
additional authorization-server hosts for the deployed configuration.

Composio's consumer and developer projects are separate. Connections created in a developer
project are not automatically available to Connect MCP, and ordinary For You connections
belong to the member who authorized them rather than being shared with the whole workspace.

If OAuth cannot be used, Composio documents a consumer key (`ck_*`) in the
`x-consumer-api-key` header. Obtain it from **For You/Connect → Settings → Sessions & API
Key**, not from a Platform Project `ak_*` key. Do not combine this fallback with `oauth`.
For managed automation, store only a `headersHelper` path in the profile and have that
executable print `{"x-consumer-api-key":"…"}` from an OS-approved secret store. Do not put
the key in ModelGlot settings, source control, logs, helper arguments, or diagnostics. Static
`headers` are plaintext configuration and are acceptable only for a deliberate local
evaluation, not a shared template. Rotating the consumer key immediately invalidates the old
one and requires updating every client.

#### Claude Code terminal path — separate from the Desktop 3P profile

For terminal-based Claude Code, Composio recommends its native CLI/agent-plugin path unless
the user explicitly chose MCP. The official prompt to give the coding agent is:

```text
Install the Composio CLI: curl -fsSL https://composio.dev/install | sh, then run composio login.
```

This installs and signs in the CLI; it does not create a `managedMcpServers` entry and does
not replace the Desktop 3P setup above. The CLI/plugin lets Claude Code search tools, connect
accounts, and execute actions through `composio search`, `composio link`, and
`composio execute`.

The supplied Bash prompt is suitable for Linux, macOS, or the fully supported Windows path
inside WSL. Do not paste its `curl … | sh` pipeline into PowerShell. For native Windows x64,
Composio currently marks support as experimental and documents this installer instead:

```powershell
irm https://raw.githubusercontent.com/ComposioHQ/composio/next/install.ps1 | iex
composio --version
composio login
composio setup --target claude
```

Open a new terminal after installation if PATH has not refreshed. Windows ARM64 is not
supported by the native installer. The installer verifies the release checksum and requires
no administrator rights; `composio setup --target claude` configures only Claude Code when
other supported coding agents are present.

Official references:

- <https://docs.composio.dev/toolkits/microsoft_365>
- <https://composio.dev/toolkits/microsoft_365/framework/claude-cowork>
- <https://composio.dev/claude>
- <https://docs.composio.dev/docs/composio-connect>
- <https://docs.composio.dev/docs/cli/installation>
- <https://docs.composio.dev/docs/agent-plugins>
- <https://docs.composio.dev/kb/guide/consumer-project-boundaries-and-auth-selection>
- <https://claude.com/docs/third-party/claude-desktop/extensions#oauth-sign-in>
- <https://claude.com/docs/third-party/claude-desktop/extensions#short-lived-credentials-with-a-headers-helper>

### 7.5 ModelGlot implementation sequence

Show connector choices before the first Connect and apply the selected values in that
operation. Composio is selected by default and can be disabled explicitly. Direct
Microsoft 365 support is limited to the Anthropic-hosted remote
server with browser OAuth; ModelGlot does not request or persist Entra tenant/client IDs and
does not offer the local built-in variant. Subsequent connector changes use the separate
save action, and duplicate Microsoft 365 coverage remains an explicit user choice.

| Step | Changes | Acceptance |
| --- | --- | --- |
| C0 — Live validation | Validate Composio first, including one Microsoft 365 read workflow, on a supported Windows Desktop release. Add the selected direct Microsoft 365 variant only if its specialist capabilities are required. Record app version, redacted JSON, egress, and test results. | MCP `initialize` and `tools/list` pass; user OAuth and the selected Microsoft 365 workflow succeed; Refresh preserves the configured entries without duplication. |
| C1 — Safe template merge | Add connector-specific template builders and `managedMcpServers` validation/merge helpers in `claude_desktop_integration.py`. Use fixed Composio and remote Microsoft OAuth templates without tenant/client inputs, plus approved tool policies; defer helper paths to C3. | Existing entries and unrelated fields survive; managed entries are idempotent; invalid mixed built-in/remote shapes and secret-bearing inputs are rejected before writing. |
| C2 — Admin API and UI | Add connector choices before Connect and a separate post-connect save action to the existing Desktop integration API/card. Present Composio as the broad-coverage default and Microsoft 365 as an optional remote-only browser OAuth connector. | Connect applies the displayed choices atomically. No token or consumer key enters API payloads, browser storage, logs, or diagnostics. Disable removes only the ModelGlot-owned entry and does not claim to revoke vendor access. |
| C3 — Credential-helper packaging | Only if the Composio key fallback is required, provide a per-user helper integration that reads from OS-approved secret storage. | Profile contains only an absolute helper path and non-secret TTL settings; helper output is never logged; rotation and failure behavior are tested. |
| C4 — Tests and user docs | Add unit/API tests, redacted E2E fixtures, README setup guidance, and links to the official vendor guides. | Refresh/reconnect behavior is deterministic; no real user credential store is touched by automated tests; documentation distinguishes current manual setup from automation. |

C0 can be completed without production changes. C1 and C2 form the first backwards-compatible
feature PR (`minor: Provision managed MCP connectors for Claude Desktop`). C3 remains a
separate feature because it introduces executable credential handling. C4 accompanies every
release-path change rather than being deferred to a documentation-only PR.

Focused automated coverage must include malformed arrays, duplicate names, remote entries
without `transport`, built-in entries mixed with `url`/`transport`/`command`, preservation of
user-managed servers, idempotent Refresh, Disconnect semantics, API redaction, and rejection
of `x-consumer-api-key` values submitted to ModelGlot. Run the Desktop integration tests,
contract tests, static checks, and `scripts/ci.ps1` before the feature PR.

### 7.6 Manual acceptance matrix

| Scenario | Expected result |
| --- | --- |
| Microsoft 365 remote selected before gateway Connect | The gateway Connect writes the remote HTTP entry with `oauth: true` and no tenant/client fields. |
| Microsoft 365 browser authorization | The user completes Connect in Claude Desktop; organization-side Microsoft/Anthropic authorization remains external to ModelGlot. |
| Legacy Microsoft 365 local entry | The next connector save removes the ModelGlot-owned local entry and, when selected, replaces it with the remote template. |
| Write action with restrictive policy | The tool is blocked or asks for approval as configured; Entra scopes remain independently visible for review. |
| Composio first connection | OAuth opens in the browser and the seven documented meta-tools are discoverable. |
| Composio Microsoft 365 workflow | The user authorizes the Microsoft 365 toolkit and completes a validated Outlook, OneDrive, Teams, or other required workflow without deploying the direct connector. |
| Composio first use of an upstream app | Composio presents a fresh app-authorization link; the connection belongs to the authorizing member. |
| Composio execution and remote tools | Execution asks for approval; remote workbench and Bash stay blocked until explicitly enabled. |
| Claude Code terminal setup | The CLI/plugin path works in its supported shell and is not represented as a Desktop `managedMcpServers` entry. |
| Duplicate Microsoft coverage | Composio and the direct connector are not both enabled by default; any deliberate coexistence has documented non-overlapping use cases. |
| ModelGlot Refresh | Connector entries, policies, and user-owned fields are preserved exactly without new secrets in logs. |
| ModelGlot Disconnect/Reconnect | Current profile deletion is reported accurately; non-secret templates can be reapplied and users can reconnect OAuth. |
| Redirect, firewall, or OAuth failure | Diagnostics identify the failing host or configuration reason without exposing tokens; no redirect-following workaround is added. |

---

## 8. Deferred Follow-Ups

These are intentionally outside the first implementation:

1. **Explicit gateway-only mode.** Add a separate opt-in action that sets `deploymentMode:
   "3p"` without deleting native state, with a clear confirmation prompt.
2. **Gateway credential helper.** Replace the static proxy token with the Desktop-supported
   helper-script flow if per-user attribution or token rotation becomes necessary.
3. **Residual connector hardening and plugin provisioning.** Connector templates, Admin API/UI,
   and official marketplaces are already present, so this item is only partially deferred. Complete
   C0/C1/C4 and, only if required, C3 in section 7. Project-level organization plugin directories
   and managed marketplace policies remain future work; the per-user ModelGlot profile already
   registers the official Anthropic marketplaces (see
   `docs/claude-desktop-1m-context-and-official-marketplace.md`).
4. **Claude.ai one-time import.** Research completed on 2026-11-17. The supported path is
   the Desktop `claudeAiImport.enabled` setting, which exposes a one-time history import
   and does not synchronize the account's plugin, connector, extension, or OAuth state.
   The follow-up implementation should make the import an explicit opt-in, preserve an
   administrator-provided `allowedOrganizationUuids` allowlist, avoid enabling
   `automatic3pImport` or `exportEnabled` implicitly, and keep OAuth inside Claude
   Desktop. The detailed design and tests are in
   `docs/claude-desktop-1m-context-and-official-marketplace.md`.
5. **Cross-platform release matrix.** Expand the manual matrix to every supported macOS and
   Linux version after the Windows path is stable.
6. **Telemetry.** Add aggregate, non-content diagnostics for deployment-mode selection and
   restoration failures only if the project has an approved telemetry policy.
