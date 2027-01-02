# Implementation Plan: Claude Desktop and Claude Code connector restoration

Status: in progress; S0.1–S1.4 and S2.1–S2.2 implemented; S1.5 and S2.4 planned for shared
connector presentation in Admin Integrations and Claude Desktop; S2.3 implemented-path and Desktop
GUI live qualification recorded on Windows, macOS/Linux POSIX gates remain open
Baseline: commit `39aa261d`
Input: [`claude-desktop-connectors-analysis.md`](claude-desktop-connectors-analysis.md)
Related: [`claude-desktop-gateway-login-implementation-plan.md`](claude-desktop-gateway-login-implementation-plan.md), [`component-lifecycle-implementation-plan.md`](component-lifecycle-implementation-plan.md)
Audience: maintainers and contributors

## Goal

Restore local connector functionality by provisioning Cua Driver and Headroom in the ModelGlot-owned
Claude Desktop 3P profile and in standalone Claude Code, while preserving Composio, Microsoft 365,
user-owned configuration, external components, and the existing request path.

Each S-step is one pull request unless explicitly marked as a manual gate. Steps are ordered; a step
is complete only when its acceptance criteria, tests, and documentation are present. Live gates are
recorded separately from deterministic tests.

## 0. Ground rules

1. **No revert.** The mockup connectors were not a merged implementation; do not restore an abandoned
   worktree or invent a compatibility contract.
2. **Opt-in local connectors.** Composio keeps its current new-profile default. Cua Driver and
   Headroom are Recommended but disabled until explicit Enable/Connect.
3. **Read-only startup.** Detection never installs, updates, replaces, or removes anything.
4. **One component manifest.** `modelglot-optimizers` remains authoritative for component ownership
   and versions. Connector journals record configuration mutations, not a second component database.
5. **One writer per target.** ModelGlot writes only its Desktop 3P profile. Standalone Claude Code is
   provisioned through vendor/Claude CLIs, not by directly merging `~/.claude.json`.
6. **Conservative rollback.** Only ModelGlot-created configuration with unchanged identity can be
   removed. Preexisting, external, replaced, or drifted configuration is preserved.
7. **RTK is not MCP.** It remains a command optimizer with separate status and lifecycle actions.
8. **Headroom MCP is on-demand.** No automatic proxy compression is claimed or configured here.
9. **No request-path changes.** Provider routing, inference credentials, fallback, and streaming are
   outside scope. Connector traffic is not proxied through ModelGlot.
10. **Privacy by construction.** Headroom subprocesses receive `HEADROOM_BEACON=off` and
    `HEADROOM_OFFLINE=1`; RTK receives `RTK_TELEMETRY_DISABLED=1`. Admin payloads contain no local
    paths, stderr, secrets, environment dumps, command history, prompts, or ledger contents.
11. **No unsafe vendor flags.** Do not use Cua `--replace`, Headroom `--force`, unrestricted Cua
    permission modes, or bypass-approval flags as defaults.
12. **Release-owned updates.** Update managed components only to tested pins. External and drifted
    installations are preserved; Adopt is explicit.
13. **Playwright is deferred.** It does not block this plan and must not be added incidentally.
14. **Documentation lands with behavior.** README, the Desktop profile guide, and the lifecycle plan
    are updated in the PR that changes their subject.
15. **One presentation identity.** Connector display name, description, and icon come from the
    shared catalog. The Admin Connectors inventory and Admin Integrations surfaces render the same
    icon-description pair. Native clients receive only documented metadata: a Claude Desktop
    connector icon uses the supported `managedMcpServers.icon` data URI; ModelGlot never invents a
    connector-level description field or wraps/proxies a connector solely to inject presentation
    metadata.

## 1. Target contract

### 1.1 Connector matrix

| ID | Kind | Desktop 3P | Claude Code | Default |
| --- | --- | --- | --- | --- |
| `composio` | `remote_oauth` | Existing behavior | Out of scope | Existing new-profile default |
| `microsoft365` | `remote_oauth` | Existing behavior | Out of scope | Opt-in |
| `cua-driver` | `local_mcp` | `ModelGlot Cua Driver` | `cua-driver connect --client claude` | Opt-in |
| `headroom` | `local_mcp` | `ModelGlot Headroom` | `headroom mcp install --agent claude` | Opt-in |
| `rtk` | `command_optimizer` | No MCP entry | `rtk init --global --auto-patch` | Opt-in |

Public states are `not_installed`, `available`, `configured`, `missing`, `disabled`, `drifted`, and
`error`. Availability, configuration, and ownership are separate fields; one boolean must not encode
all three.

### 1.2 Desktop STDIO entries

Use the official `managedMcpServers` shape:

- Cua: absolute path to `cua-driver`, args `["mcp"]`;
- Headroom: absolute path to `headroom`, args `["mcp", "serve"]`, with the two privacy variables in
  the entry's `env` object.

Claude Desktop 3.1623.0 and later accept an optional `icon` on HTTP/SSE and STDIO managed server
entries. It must be a PNG or JPEG encoded as an inline base64 `data:` URI of at most 4,096
characters; a 48-by-48-pixel PNG or smaller is the recommended shape. Local paths, remote URLs,
SVG data, and oversized values are not supported and are ignored with a configuration warning.
Earlier Desktop releases ignore `icon` while continuing to load the connector. The icon is derived
from the same packaged catalog asset shown by ModelGlot's Admin and does not change the connector's
MCP identity, command, authentication, or tool policy.

The current official `managedMcpServers` schema has no connector-level `description` or
`displayName` field. `name` is the functional connector label and match key, so it must not be
repurposed to carry prose. Claude Desktop's Code tab inherits the Desktop-managed MCP servers, but
the Code session receives the resulting tool list rather than Desktop connector presentation
metadata. S2.4 therefore treats native description rendering as a qualification gate: it may be
implemented only when Anthropic documents a supported connector-level surface. ModelGlot must not
write unknown fields, add descriptions to `name`, or wrap connector traffic to manufacture native
presentation.

References:
<https://claude.com/docs/third-party/claude-desktop/configuration#managedmcpservers> and
<https://claude.com/docs/third-party/claude-desktop/code>.

Cua tool discovery is runtime-owned by the MCP client and the coding agent. The Desktop client
must enumerate the live tool names and schemas through MCP `initialize`/`tools/list` whenever it
connects or reconnects; ModelGlot must not persist a static Cua tool inventory, tool count, or
assumed command surface. Cua releases can add or remove tools, and a live connection is not assumed
to refresh automatically after an update: restart the daemon and reconnect or restart the client
before relying on a newly advertised tool.

Keep the Desktop `toolPolicy` version-tolerant. The default contract is `"*": "ask"`, so a tool
introduced by a future Cua release remains discoverable but requires an explicit user approval.
Only separately reviewed exact-name exceptions may use `allow` or `blocked`; never derive an
automatic `allow` solely from MCP annotations such as `readOnlyHint`, which are hints rather than an
authorization boundary. The deny-by-default `"*": "blocked"` plus an exhaustive exact allowlist is
not the discovery contract because it hides tools that the client has not seen yet. Likewise, a Cua
`bounded` capability manifest is deny-by-default and remains an optional defense-in-depth profile,
not the default for version-tolerant discovery.

The reviewed exact-name `allow` exceptions are limited to Cua's read-only maintenance and state
query tools: `check_for_update`, `health_report`, `check_permissions`, `get_config`,
`get_screen_size`, `get_cursor_position`, `get_session`, `list_sessions`, `get_recording_state`,
and `get_agent_cursor_state`. Rationale: none of them drives the computer, captures screen or
window content, reads or writes the clipboard, mutates configuration or sessions, or touches the
network beyond Cua's own update channel check. Renamed or removed tools silently fall back to
`"*": "ask"`, and any tool outside the list — including every action tool, screenshot read, and
clipboard read, plus all tools introduced by future Cua releases — keeps asking. Extending the
list requires updating this paragraph, the harness template, and the focused policy tests in the
same change.

Existing merge semantics remain authoritative:

- unknown profile fields and non-ModelGlot entries survive;
- an existing `managedMcpServers` array, including an empty one, preserves user choices;
- reserved ModelGlot names with an unexpected command/transport are conflicts, not silent rewrites;
- Connect/Refresh is idempotent.

### 1.3 Claude Code and rollback

- Cua uses `cua-driver connect --client claude --dry-run --json` before mutation. `already_connected`
  means reused/external and confers no removal right. Do not pass `--replace` by default.
- Headroom uses `headroom mcp install --agent claude`; removal uses the matching uninstall command.
- Cua has no `disconnect` command in the verified 0.73.0 CLI. A ModelGlot-created, unchanged MCP
  registration may be removed with `claude mcp remove cua-driver --scope user`.
- Cua skill links require their own before/after journal. The unscoped `cua-driver skills uninstall`
  command, especially `--all`, must not be used to roll back a single Claude integration.
- Every mutation records whether it created, reused, or found a conflicting entry. Disable can undo
  only the first case with matching identity.

### 1.4 Admin/API boundary

Add one aggregated read model through the existing runtime port. The API exposes connector IDs,
kinds, target states, ownership, supported/installed versions, and safe messages, but no executable
path or journal location.

The existing Composio/Microsoft 365 endpoint and payload remain backward compatible. Local Desktop
options extend that payload additively; standalone Claude Code uses a separate allowlisted action.
No new endpoint accepts an arbitrary executable, argument vector, environment key, or profile path.

### 1.5 Shared presentation contract

The shared connector catalog is the sole source for connector display name, description, and icon.
The presentation contract is:

| Surface | Icon | Description | Contract |
| --- | --- | --- | --- |
| Admin → Connectors inventory | Canonical packaged icon | Canonical catalog description | Implemented by S1.3 and S1.4 |
| Admin → Integrations → Claude Desktop | Canonical packaged icon | Canonical catalog description | S1.5 |
| Admin → Integrations → standalone Claude Code controls | Canonical packaged icon | Canonical catalog description | S3.3 |
| Claude Desktop 3P connector list | Canonical packaged icon encoded as the documented `managedMcpServers.icon` data URI | No current native connector-level field | S2.4; native description remains a documented qualification gate |
| Claude Code tab inside Claude Desktop | Inherits the Desktop connector icon where the shared connector list is rendered | No independent Code-session description field | S2.4 live qualification |
| Standalone Claude Code client | No native ModelGlot-controlled icon or description field | No native ModelGlot-controlled description field | Vendor-owned configuration; the Admin remains the authoritative presentation surface |

An icon mismatch, description drift, or fallback to initials is a presentation failure. The same
catalog entry and same packaged asset must drive every ModelGlot surface, including narrow Admin
layouts and the future per-target connector controls. RTK remains a command optimizer and is not
presented as an MCP connector.

---

## Wave 0 — Safety and dependency prerequisites

### S0.1 — Disable Headroom telemetry in the runtime collector

Status: implemented 2026-12-11. The regression assertion failed before the fix with a missing
`HEADROOM_BEACON` environment key and passed after it.

**PR title:** `patch: Disable telemetry in external optimization collectors`

**Changes.**

- In `src/modelglot/runtime/token_optimization.py`, add `HEADROOM_BEACON=off` and
  `HEADROOM_OFFLINE=1` to the sanitized environment for Headroom report and version subprocesses.
- Keep the existing allowlist and RTK telemetry setting unchanged.
- Do not pass provider credentials or ModelGlot configuration to either external CLI.

**Tests.**

- Extend `tests/runtime/test_token_optimization_collector.py` to assert both Headroom variables on
  every Headroom invocation and continued absence of secrets.
- Run `tests/application/test_token_optimization.py` and the collector tests serially.

**Acceptance.** Every external optimization subprocess has an explicit privacy boundary; no request
path or report payload changes.

### S0.2 — Qualify and update optimizer pins

Status: implemented on Windows 2026-12-11; POSIX execution gate open. All five release checksums
and archive layouts are verified. The new license entries exposed and fixed a real extraction
compatibility requirement; POSIX execution is still required before calling the step complete.

**PR title:** `patch: Refresh RTK and Headroom component pins`

**Changes.**

- Set Headroom to `0.46.0` and RTK to `1.2.1` in `src/modelglot/config/optimizer_pins.py`,
  `scripts/install.sh`, and `scripts/install.ps1`.
- Replace every current RTK platform checksum with the verified `1.2.1` release checksum.
- Keep the legacy OpenCode `0.44.2` plugin fixture unchanged: it tests migration of an old plugin,
  not the current RTK pin.
- Requalify `mcp install`, `mcp uninstall --agent`, `mcp serve`, savings JSON, RTK init/uninstall,
  and RTK summary/daily JSON. Do not add OpenCode support incidentally.
- Update `docs/releasing.md`, token-optimization evidence, installer smoke expectations, and the
  lifecycle documentation.

**Tests.**

- Add sanitized candidate fixtures without local paths or private ledger content.
- Run optimizer, installer smoke, and release contract suites.
- Execute real Windows verification for both candidates and POSIX qualification before merge.

**Acceptance.** New managed installs use the qualified pins; existing external installs remain
unchanged; failed validation restores the previous managed artifact.

**Deferred candidate.** RTK 1.3.0 is not eligible while `rtk verify` exits 1 on the supported Windows
validation path.

### S0.3 — Qualify Desktop STDIO and Cua rollback in an isolated environment

**Type:** manual gate; no production PR required.

**Status:** implemented on Windows 2026-12-12; POSIX execution gate open. The live evidence below
qualifies Desktop STDIO, direct MCP initialization, tool discovery, Cua permission behavior, and
selective Claude Code rollback. POSIX rows remain explicitly open.

**Steps.**

1. On an isolated Desktop 3P profile, create local Cua and Headroom entries with absolute commands.
2. Run Desktop's Test this connection and direct MCP `initialize`/`tools/list` probes.
3. Confirm Headroom receives the two privacy variables and exposes the three documented tools.
4. Enumerate the live Cua tools and record side-effecting versus read-only metadata; qualify a
   version-tolerant `toolPolicy` that does not persist a version-specific tool inventory or count.
5. Record Cua `connect --dry-run --json` behavior for absent, already-connected, and other-driver
   configurations. Verify no `--replace` occurs.
6. Validate the journal strategy for MCP and skill links, including selective rollback with
   `claude mcp remove --scope user` only for ModelGlot-created entries.
7. Record client versions, OS, results, and allow/deny-list behavior without secrets.

**Acceptance.** STDIO and rollback are demonstrated on at least one real Desktop/Claude Code setup;
POSIX gaps remain explicitly open until executed. Failure blocks S2/S3, not S1 read-only work.

#### S0.3 Windows live evidence (2026-12-12)

**Environment.**

- Windows 11 build `26300`; Claude Desktop `19.9903.1.0`; Claude Code `2.1.341`.
- Cua Driver `0.73.7`; Headroom candidate `0.46.0`; external Headroom `0.40.0` preserved.
- Claude Desktop ran from an isolated qualification profile. Claude Code used isolated `HOME`,
  `USERPROFILE`, and `CLAUDE_CONFIG_DIR` values under the temporary test root. The original Desktop
  `ModelGlot` profile and its Composio entry were restored after the run.

**Desktop STDIO and direct MCP.**

- The Desktop qualification profile contained two absolute-path `managedMcpServers` STDIO entries:
  Cua with args `["mcp"]`, and Headroom with args `["mcp", "serve"]` and env
  `HEADROOM_BEACON=off`, `HEADROOM_OFFLINE=1`.
- Desktop displayed both local managed connectors as `Connected`, enumerated the Cua tools in
  separate read-only and write/delete groups, and displayed the Headroom privacy variables as
  redacted values. Desktop exposed `Prova nella chat` rather than a separate
  `Test this connection` action for these managed entries; the direct MCP probes below therefore
  supplied the connection test.
- Direct Cua MCP probe: initialize succeeded with protocol `2025-06-18`; `tools/list` returned 63
  tools. The Desktop qualification policy covered exactly those 63 tools: 21 `allow`, 35 `ask`,
  and 7 `blocked`, with no missing or extra tool names. This exact map is qualification evidence for
  Cua 0.73.7, not a static tool inventory or a template that S2.2 may persist.
- Direct Headroom MCP probe with both privacy variables set: initialize succeeded with protocol
  `2024-11-05`; `tools/list` returned exactly `headroom_compress`, `headroom_retrieve`, and
  `headroom_stats`. The Desktop profile exposed the same three tools.
- The qualified Cua policy allowed observational reads, required approval for interaction and
  privacy-sensitive reads such as `clipboard_read` and `get_desktop_state`, and blocked destructive
  or configuration operations. No blanket approval was used. `page` remained explicitly allowed in
  the qualification policy despite the server not marking it read-only; S2.2 must resolve this
  mismatch before adopting any exact-name exception.

#### S0.3 Cua tool-discovery follow-up (2026-12-12)

A second live probe against the locally installed Cua Driver 0.73.7 confirmed the discovery and
policy assumptions that S2.2 must implement:

- A real STDIO session completed MCP `initialize` with protocol `2025-06-18` and returned 63 tools
  from `tools/list`. `cua-driver list-tools` returned the same 63 names, with no CLI-only or
  MCP-only difference.
- The live tool metadata contained 22 tools with `readOnlyHint=true`, 41 with the hint false or
  absent, and 19 with `destructiveHint=true`. The `page` tool described itself as read-only but
  advertised `readOnlyHint=false`; annotations therefore cannot be treated as an authorization
  decision.
- The Cua documentation explicitly records that `tools/list` can grow after an upgrade and that
  client allowlists and tool-count checks must accept the new name. This confirms that a persisted
  63-name map or count would become stale.
- S2.2 must use the version-tolerant `toolPolicy` contract in §1.2. The client/agent discovers the
  live catalog; ModelGlot writes only the stable registration and approval policy and never guesses
  tool names or commands.

Sources: <https://cua.ai/docs/cua-driver/guides/operate>,
<https://cua.ai/docs/cua-driver/guides/permissions>,
<https://cua.ai/docs/cua-driver/reference/mcp-tools>, and
<https://claude.com/docs/third-party/claude-desktop/configuration#managedmcpservers>.

**Cua dry-run and conflict behavior.**

- Absent isolated registration: `would_connect`.
- Matching isolated registration: `already_connected`; it confers no removal right.
- Registration naming another Cua Driver binary: `other_driver`; the entry was preserved.
- No qualification mutation used `--replace`.

**Claude Code creation and selective rollback.**

- Cua `connect --client claude` created only the `cua-driver` MCP registration. A separate
  `cua-driver skills install` created only the isolated Claude Code skill link; the existing Hermes
  link was preserved. The scoped Claude Code skill link and local skill copy were removed directly
  during rollback, without `cua-driver skills uninstall` or `--all`.
- `claude mcp remove cua-driver --scope user` removed only the ModelGlot-created Cua registration.
  The unrelated `sentinel-mcp` registration remained.
- `headroom mcp install --agent claude` created only the `headroom` MCP registration.
  `headroom mcp uninstall --agent claude` removed only that registration; `cua-driver` and
  `sentinel-mcp` remained.
- Headroom resolves the command through `PATH`. When the candidate binary was first on the isolated
  `PATH`, the resulting registration used the candidate absolute path. A later qualification run
  without that ordering resolved the external `0.40.0` binary; the candidate was then restored by
  an explicit, scoped re-registration. S3.1 must preserve the resolved managed binary identity in
  its journal and must not assume that invoking a candidate executable fixes the command recorded
  by the vendor CLI.
- The isolated Claude Code configuration returned to only `sentinel-mcp` after rollback. The
  original Desktop profile was restored and the qualification profile removed from the live
  `configLibrary` metadata after Desktop restart.

**Open gates.**

- Repeat this matrix on macOS and Linux before declaring the S0.3 gate cross-platform complete.
- Re-run a live `Prova nella chat` tool call for each Desktop connector when a client-side
  inference route is available; initialize/tools-list and Desktop connection status are qualified,
  but an end-to-end model tool invocation is not recorded here.

---

## Wave 1 — Shared catalog and read-only detection

### S1.1 — Typed connector catalog

Status: implemented 2026-12-12. The immutable catalog covers Composio, Microsoft 365, Cua Driver,
Headroom, and RTK as a separate optimizer category without changing existing remote provisioning or
runtime configuration.

**PR title:** `minor: Add the shared connector catalog`

**Changes.**

- Add `src/modelglot/config/connector_catalog.py` with immutable definitions for the four connector
  IDs and the separate RTK optimizer category.
- Model kind, transport, supported targets, default policy, icon, associated optimizer tool, and
  provisioning owner. Do not encode machine-specific paths in the catalog.
- Keep existing remote template behavior as the compatibility source; do not rewrite Composio or
  Microsoft 365 provisioning during this step.
- Add pure public-state models in `src/modelglot/application/connector_catalog.py` if needed to keep
  API serialization free of runtime details.

**Tests.**

- New `tests/config/test_connector_catalog.py`: unique IDs/names, valid icons and targets, no MCP
  target for RTK, local connectors opt-in, no arbitrary command input.
- `tests/contracts/test_import_boundaries.py` and `tests/contracts/test_feature_manifest.py`.

**Acceptance.** One typed definition drives subsequent detection and UI without changing runtime
configuration.

### S1.2 — Read-only connector detection service

Status: implemented 2026-12-12. The runtime-owned service combines the immutable catalog,
existing optimizer ownership records, Desktop profile inspection, and bounded vendor probes. Its
public payload contains no executable path, command, environment value, or journal location.

**PR title:** `minor: Detect connector availability and configuration`

**Changes.**

- Add a runtime-owned connector service that combines the static catalog, optimizer status, Desktop
  profile state, and vendor read-only status.
- Reuse `OptimizerManager.status()` through the allowed runtime→CLI boundary or extract a shared
  read adapter if that reduces coupling; never create a second ownership manifest.
- Use Cua `connect --dry-run --json` and Headroom `mcp status` only with bounded direct argv and the
  privacy environment. Do not health-start servers merely to render status.
- Sanitize all public results. Distinguish missing executable, available component, configured target,
  explicit opt-out, conflict/drift, and probe error.
- Cache briefly and coalesce concurrent Admin reads; no background mutation.

**Tests.**

- New runtime tests with injected resolver/runner and temporary profiles: absent, available,
  configured, already-connected/external, other-driver conflict, missing binary, malformed status,
  timeout, oversized output, and sanitized payload.
- Existing optimizer tests remain unchanged and green.

**Acceptance.** Detection is side-effect free and reports ownership/configuration accurately without
starting connector actions.

### S1.3 — Read-only Admin connector inventory and icons

Status: implemented and verified 2026-12-12. The Admin now exposes the aggregated connector
inventory through a loopback/no-store endpoint, serves the four packaged connector icons
through an exact allowlist, and renders read-only cards grouped by connectors and token
optimization. Focused API/runtime/contract tests, responsive browser coverage, release
contracts, formatting, lint, type checking, and the complete local CI sequence pass.
Next implementation wave: S3.1 Claude Code provisioning. S2.3 remains a live qualification gate.

**PR title:** `minor: Show detected connectors in the Admin dashboard`

**Changes.**

- Extend `AdminRuntimePort` and `ApplicationRuntime` with the aggregated read model.
- Add a loopback/no-store read endpoint; keep the existing remote connector API unchanged.
- Serve only the four known files under `assets/connectors/` through an exact allowlist; reject
  traversal and unknown names.
- Render compact cards grouped as Connectors and Token optimization. Show Recommended, External,
  Managed, Configured, Missing, and Error only when supported by the read model.
- Declare feature/test ownership in `smoke/features.py`; update README and the Desktop profile guide
  to describe detection as read-only.

**Tests.**

- API contract, loopback/no-store, asset traversal, and payload redaction tests.
- Browser coverage for available/missing/configured/error states at desktop and narrow widths.
- No Enable/Update/Adopt/Remove mutation is visible in this step.

**Acceptance.** Users can see the real connector state without any configuration change.

### S1.4 — Shared connector descriptions across the Admin surfaces

Status: implemented 2026-12-14. Every catalog entry carries one plain-text description that states
what the connector or optimizer provides, separate from the per-target operational message. The
Admin page embeds the catalog as JSON, and the inventory cards, the Claude Desktop integration
dialog, and the token optimization overview render that same text, so the three surfaces can no
longer drift apart. The Composio and Cua Driver descriptions now match the implemented tool
policy: remote Workbench and Bash stay blocked, and only reviewed read-only maintenance and state
tools run without an approval prompt.

**PR title:** `minor: Share connector descriptions across the Admin surfaces`

**Changes.**

- Keep `description` in `ConnectorDefinition`, propagate it through `ConnectorStatus` and the
  inventory payload, and keep it within 512 plain-text characters.
- Serialize the static catalog into the Admin page and render it with `textContent`; do not keep a
  duplicated JavaScript description map.
- Replace the hardcoded guide, connector-choice, and token optimization overview copy with catalog
  bindings.
- Keep native client configuration untouched in S1.4: `managedMcpServers`, Claude Code MCP entries,
  and Codex/OpenCode MCP entries have no connector-level description field. The native Claude
  Desktop icon path is handled separately by S2.4 after the official schema and client-version
  requirements are qualified.

**Tests.**

- Catalog description contract tests, Admin page catalog-embedding tests, and browser coverage that
  asserts the rendered text equals the catalog description.
- `tests/contracts/test_import_boundaries.py` and `tests/contracts/test_feature_manifest.py`.

**Acceptance.** The same catalog text is visible in every ModelGlot surface that describes a
connector, without changing client configuration or detection behavior.

### S1.5 — Shared connector identity in the Admin Integrations surface

Status: planned. The Admin Integrations surface currently renders the shared connector descriptions
but not the corresponding icons. This step closes that presentation gap before the native Desktop
icon work in S2.4.

**PR title:** `minor: Show connector identities in Admin integrations`

**Changes.**

- Render the canonical catalog icon and description together for Composio, Microsoft 365, Cua
  Driver, and Headroom in the Admin Integrations → Claude Desktop card and dialog.
- Reuse the S1.3 exact asset allowlist and the embedded static catalog. Do not add a second
  JavaScript icon map, fetch an external icon, or duplicate connector copy in the Admin.
- Keep the icons decorative but accessible: the adjacent connector name supplies the accessible
  identity, while the description remains visible text rendered with `textContent`.
- Extend the same presentation contract to the standalone Claude Code controls added by S3.3;
  do not conflate Desktop and Claude Code target state.
- Preserve the existing layout, keyboard behavior, and narrow-width presentation. The icon must not
  replace the name or description and must not be the only indicator of connector identity.

**Tests.**

- Browser coverage for every connector choice in the Claude Desktop integration dialog, asserting
  the image source is the allowlisted catalog asset and the visible description exactly matches the
  shared catalog.
- Asset and response tests covering unknown filenames, traversal attempts, missing icons, and
  fallback rendering.
- Responsive and keyboard coverage at desktop and narrow widths, plus the feature-manifest and
  import-boundary contracts.

**Acceptance.** The Admin Connectors inventory and Admin Integrations surface show the same icon
and description for every connector, sourced from the shared catalog, without duplicating
presentation data or changing connector behavior.

---

## Wave 2 — Local connectors in Claude Desktop 3P

### S2.1 — STDIO templates and ownership-safe profile merge

Status: implemented 2026-12-12. The harness now emits the fixed Cua Driver and Headroom STDIO
entries from runtime-resolved absolute component paths, preserves user-owned profile content,
rejects malformed reserved shapes, and removes only selected ModelGlot-owned local entries. The
S2.2 Admin mutation surface now exposes these templates through explicit Enable/Disable and
Refresh actions. Focused connector, API, runtime, and release contract tests passed, as did Ruff
formatting and lint checks, Pyrefly, and the complete local CI sequence. POSIX and live
Desktop/Claude Code gates remain open.

**PR title:** `minor: Provision local MCP connectors in Claude Desktop`

**Changes.**

- Extend `ManagedMcpOptions` with `cua_driver` and `headroom`, both default false.
- Add builders for `ModelGlot Cua Driver` and `ModelGlot Headroom` using runtime-resolved absolute
  commands and the fixed args/env in §1.2.
- Extend identity matching, merge, status, and reserved-name conflict handling. Reject malformed
  mixed remote/local shapes instead of silently repairing user-owned entries.
- Preserve existing remote defaults and empty-array opt-out semantics.
- Return a safe error if a selected executable is absent; never install it implicitly.

**Tests.**

- Extend harness tests for exact STDIO shapes, absolute paths, privacy env, idempotence, unknown
  fields, empty arrays, conflicts, missing executables, and selective removal.
- Verify Composio/Microsoft 365 fixture output is unchanged.

**Acceptance.** A selected local connector produces exactly one valid ModelGlot-owned entry and no
other profile mutation.

### S2.2 — Enable/Disable actions and persistent opt-out

Status: implemented and verified 2026-12-12; cross-platform live qualification remains open. The
Admin offers explicit local connector Enable/Disable and Refresh actions, preserves explicit
opt-out, missing executables, and verbatim remote/user-owned entries on local-only saves, reports
drifted ModelGlot entries without rewriting them, validates MCP initialization and tool discovery
only during explicit Enable/Refresh without persisting the live catalog, writes the
version-tolerant Cua `toolPolicy` (`"*": "ask"` baseline plus the reviewed read-only maintenance
allowlist from §1.2), and keeps startup refresh free of MCP probes. Runtime,
API, browser, and E2E coverage plus the complete local CI sequence pass; the POSIX and Desktop
live matrices below remain separate gates.

**PR title:** `minor: Manage local connectors in the Desktop profile`

**Changes.**

- Extend the existing connector save flow additively with the two local options.
- Run Enable only on explicit user action. Refresh updates only ModelGlot-owned entries whose
  identity still matches; it never re-enables a disabled connector.
- Disable removes only the selected ModelGlot-owned local entry. Other connectors and unknown fields
  remain untouched.
- Expose `missing` when a configured executable disappears; preserve the entry for user decision.
- Add the version-tolerant Cua `toolPolicy` from §1.2. The baseline is `"*": "ask"` with the
  reviewed read-only maintenance allowlist as the only exact `allow` exceptions; do not embed a
  static list of the 63 tools observed in S0.3, a tool-count assertion, or guessed tool commands.
- Treat MCP discovery as client/agent-owned: the Desktop connection enumerates the current tool
  names and schemas through `initialize`/`tools/list`. ModelGlot may perform a bounded validation
  probe only during an explicit Enable or Refresh, but it must not persist that response as an
  authoritative catalog or use it to silently expand authorization.
- Do not automatically allow a tool because its live metadata says `readOnlyHint=true`. Exact
  `allow` or `blocked` exceptions require a separate reviewed allowlist and focused tests. `page`
  must not be auto-allowed: it advertised `readOnlyHint=false` despite its read-only description.
- Preserve a future tool as discoverable but approval-gated. After a Cua update, the client must
  restart/reconnect before it relies on the newly advertised tool surface.

**Tests.**

- API/runtime tests for Enable, repeated Enable, Refresh, Disable, opt-out persistence, conflicts,
  drift, missing binary, and no implicit installation.
- Assert that the Cua entry uses the wildcard approval policy and contains no exhaustive tool-name
  map, fixed tool count, or tool command list.
- Fixture an unknown future tool and prove that it inherits `ask`; prove that a changed tool count
  or schema does not invalidate ownership or require a ModelGlot template update.
- Prove that `page` is not auto-allowed and that annotation metadata alone never changes the
  authorization decision.
- Exercise a bounded MCP `initialize`/`tools/list` validation failure without a partial profile
  mutation and with sanitized diagnostics.
- E2E for selecting, saving, refreshing, and disabling each local connector independently; verify
  the explicit-action payload and that ModelGlot neither persists nor requires a frozen 63-tool
  inventory. Live discovery and rediscovery after client restart belong to the S2.3 live gate.

**Acceptance.** The Desktop profile can be changed without altering remote connectors or user-owned
entries, and ModelGlot contains no static Cua tool inventory that can become stale after an update.
Live discovery, approval of a future tool, and cross-platform reload behavior are S2.3 gates.

### S2.3 — Desktop live qualification and documentation

Status: partially complete. README, the Desktop profile guide, the GATEWAY connector section, and
the component-lifecycle cross-reference are updated. The implemented-path live qualification ran on
Windows on 2026-12-14, and the Desktop GUI live qualification ran on Windows on 2026-12-15 against
the installed Claude Desktop `19.9903.1.0` (evidence below). The implemented-path run validated live
MCP initialize/tools-list for both local connectors and the full Enable/Disable/Refresh cycle on an
isolated profile. The Desktop GUI run confirmed connector-list rendering, connection status, the
version-tolerant tool-policy display, an end-to-end approval-gated tool call, privacy-variable
redaction, and restart rediscovery on the live client, all passing. The macOS/Linux rows remain open
and prevent declaring full cross-platform completion.

**PR title:** included with S2.2 when docs/tests land together; no separate implementation PR.

**Changes.**

- Update `docs/claude-desktop-modelglot-profile.md`, README, and the GATEWAY connector section with
  local STDIO behavior, opt-in defaults, and remaining gateway lifecycle dependencies.
- Correct `docs/component-lifecycle-implementation-plan.md` so Cua's Desktop connector is no longer
  described as already implemented before this wave.

**Live gate.**

- Execute S0.3 on the implemented path for Windows, macOS, and Linux where supported.
- Verify Enable → restart → tool call → Disable → restart, then connect/disconnect/connect without
  duplicates.
- Verify that the Desktop client discovers the current Cua catalog through live
  `initialize`/`tools/list`, that the qualification evidence is not encoded as a fixed tool count,
  and that a tool newly advertised by a Cua release remains visible and approval-gated after the
  daemon and client are restarted/reconnected.
- Verify organization allow/deny policies and that the inference gateway never proxies connector
  traffic or credentials.

**Acceptance.** Deterministic tests are green and each supported live matrix row is recorded. Missing
OS/client rows remain open and prevent declaring full cross-platform completion.

#### S2.3 implemented-path Windows live evidence (2026-12-14)

**Environment.** Windows 11 host without a Claude Desktop installation; Cua Driver `0.73.7`;
external Headroom `0.40.0` (preserved, not managed). All probes and the cycle below used the
implemented code paths only — `resolve_connector_executable`, `validate_connector_mcp`,
`configure`, `configure_managed_mcp`, and `refresh_connected` — against an isolated temporary
`Claude-3p` root. No real profile was touched and no static tool inventory was persisted.

**Live MCP validation (implemented bounded probes).**

- Cua Driver `0.73.7`: resolution succeeded and the implemented validation completed `initialize`
  (protocol `2025-06-18`) and `tools/list` with 63 live tools; 22 tools advertised
  `readOnlyHint=true` and 19 `destructiveHint=true`; all ten reviewed read-only allowlist names
  from §1.2 are present in the live catalog. Evidence only: the catalog was not persisted and no
  tool count is asserted by any template.
- Headroom `0.40.0` (external): resolution succeeded through the optimizer status record; the
  implemented validation completed `initialize` (protocol `2024-11-05`) and `tools/list` returning
  exactly `headroom_compress`, `headroom_retrieve`, and `headroom_stats`, under
  `HEADROOM_BEACON=off` and `HEADROOM_OFFLINE=1`.

**Implemented-path Enable/Disable/Refresh cycle (isolated profile).**

- Connect with the new-profile default created only `ModelGlot Composio`.
- Enable Cua Driver resolved the absolute component command, ran live MCP validation before
  writing, and produced exactly one ModelGlot-owned STDIO entry with `args ["mcp"]` and the
  version-tolerant `toolPolicy` from §1.2; the entry persisted no tool inventory, count, or
  command list, and Composio plus user-owned fields survived.
- Repeated Enable stayed idempotent with no duplicates.
- Refresh rewrote the owned entry without duplicates and did not re-enable a disabled connector.
- Disable removed only the ModelGlot-owned entry and kept Composio.
- Enabling both locals produced Composio plus exactly one Cua and one Headroom entry, the Headroom
  entry carrying `args ["mcp", "serve"]` and both privacy variables; disabling both left only
  Composio with the explicit opt-out preserved.
- An enable → disable → re-enable cycle ended with exactly one Cua entry and no duplicates.
- Enabling with an absent executable failed with the safe error and left the profile unchanged.

**Open rows at the time.** The Desktop GUI rows (client restart, connection status, end-to-end tool
call, client-visible rediscovery, organization policy display, and gateway non-proxy confirmation)
required an installed Claude Desktop and were open; they were qualified on 2026-12-15 in the
subsection below. The macOS and Linux rows remain open.

#### S2.3 Desktop GUI Windows live evidence (2026-12-15)

**Environment.** Windows 11 host with Claude Desktop `19.9903.1.0` installed from the Microsoft
Store and running against the ModelGlot 3P profile (`deploymentMode: 3p`, ModelGlot profile applied).
Cua Driver `0.73.7`; external Headroom `0.40.0` (preserved, not managed). The ModelGlot inference
gateway was running on its loopback address and served the configured model, so Desktop inference
was live. Desktop was unmanaged: no `SOFTWARE\Policies\Claude` key exists in HKLM or HKCU, so
ModelGlot may configure it. Observation used the cua-driver accessibility tree against the live
Desktop window; no profile file was edited during this run and no secret was recorded.

**Connector list rendering.** Settings → Plugin → Connettori renders all three ModelGlot connectors
with the correct identity and type: `ModelGlot Cua Driver` and `ModelGlot Headroom` as "Locale
gestito" / "Server MCP locale", and `ModelGlot Composio` as "Connettore personalizzato"
(`connect.composio.dev`) with a "Connetti" action because its OAuth connection is a pending user
step. Each connector appears exactly once.

**Connection status and live tool discovery.** The Cua Driver detail shows "Connesso" and the client
enumerates 63 tools split into a read-only group and a write/delete group; the Headroom detail shows
"Connesso" and exactly `headroom_compress`, `headroom_retrieve`, and `headroom_stats`. The counts are
client-reported discovery results, not values asserted by any ModelGlot template, so they remain
evidence rather than a persisted inventory.

**Version-tolerant tool policy display.** The Cua Driver "Autorizzazioni" tab enforces the
version-tolerant `toolPolicy` ModelGlot wrote: the reviewed read-only allowlist tools from §1.2
(for example `check_for_update`, `check_permissions`, `get_config`, `get_screen_size`, `get_session`)
render as "Consenti sempre" (allow), while read tools outside that list — for example
`clipboard_read`, `get_desktop_state`, `get_accessibility_tree`, `get_browser_state`, `get_guide`,
and `get_window_state` — render as "Approvazione richiesta" (ask). This confirms the `"*": "ask"`
wildcard governs every tool outside the reviewed allowlist and that no automatic allow is derived
from `readOnlyHint`. The controls are disabled because the entry is organization-managed ("Dalla tua
organizzazione"), so the policy is enforced rather than session-editable. Headroom carries no allow
exceptions and therefore defaults to ask.

**Privacy variables.** The Headroom detail shows `HEADROOM_BEACON` and `HEADROOM_OFFLINE` with
redacted values (`••••••••`), matching the S0.3 redaction behavior.

**End-to-end approval-gated tool call.** "Prova nella chat" opened a session and a prompt asking the
model to call `headroom_stats`. The model requested the tool from "ModelGlot Headroom"; the client
intercepted it with an authorization prompt offering "Consenti una volta". Approving once executed
the tool through the local Headroom STDIO server and the model rendered the session statistics. The
model also noted that the optional Headroom compression proxy on port `8787` was not running, so the
statistics were zero — confirming Headroom MCP is on-demand with no automatic proxy configured
(ground rule 8). The tool call did not require any ModelGlot template change.

**Restart and rediscovery.** Fully quitting and relaunching Desktop left exactly one entry per
connector (no duplicates), and Cua reconnected as "Connesso" with the 63-tool catalog rediscovered
by the client. This confirms the profile persists across restarts and the client re-discovers the
live catalog rather than relying on a stored inventory.

**Gateway non-proxy confirmation.** Inference ran through the ModelGlot loopback gateway (the model
responded), while the connector tool call ran through the local Headroom STDIO server. The gateway
mediated model inference only and did not proxy the connector tool traffic, consistent with the
STDIO local-connector design.

**Open rows.** The macOS and Linux Desktop qualification rows remain open and prevent declaring S2.3
fully complete cross-platform. The Windows Desktop GUI rows recorded above are closed.

### S2.4 — Native connector presentation in Claude Desktop and its Code tab

Status: planned. The official configuration schema was reviewed on 2026-12-15. Claude Desktop
3.1623.0 and later support a connector-level `icon` for HTTP/SSE and STDIO managed servers as an
inline PNG/JPEG base64 data URI of at most 4,096 characters. The current schema has no
connector-level description field, and the Code tab inherits the Desktop-managed servers while the
Code session receives the resulting tool list. This step implements the supported icon path and
keeps native description rendering behind an explicit qualification gate rather than inventing
client configuration.

**PR title:** `minor: Present connector icons in Claude Desktop and Admin integrations`

**Changes.**

- Use the canonical packaged icon referenced by `ConnectorDefinition.icon_filename`. Qualify each
  asset as PNG or JPEG, prefer 48-by-48 pixels or smaller, and require no more than 4,096 characters
  after base64 data-URI encoding. If an existing asset does not qualify, replace it with an optimized
  asset with the same visual identity so the Admin and Desktop use the same file.
- Add the supported `icon` value to ModelGlot-managed HTTP/SSE and STDIO entries for Composio,
  Microsoft 365, Cua Driver, and Headroom. RTK remains a command optimizer and receives no MCP
  entry. Icon metadata must not change transport, command, OAuth, environment, tool policy, or
  connector identity.
- Keep user-owned entries and unknown fields untouched. Refresh may add or update the icon only on
  an exact ModelGlot-owned entry whose MCP identity still matches. A custom icon on a reserved
  entry is presentation drift and must be preserved and reported rather than silently replaced.
- Do not add a `description`, `displayName`, branding object, local path, remote URL, or SVG data
  URI to `managedMcpServers`. The current official schema provides no connector-level description
  field, so the native description requirement remains blocked until Anthropic documents one. When
  such a field becomes available, use the exact shared catalog description and add it in the same
  change as the schema qualification and focused tests.
- For the Code tab, verify that the shared Desktop connector list renders the inherited icon and
  that a Code session receives the expected tools. Do not claim that the Code session displays
  Desktop connector prose when the client supplies only the tool list.
- Keep the Admin Integrations icon and description authoritative and synchronized with the shared
  catalog implemented by S1.5.

**Tests.**

- Catalog and packaging tests for PNG/JPEG format, dimensions, encoded length, exact filename
  mapping, and the absence of local paths or remote icon references.
- Harness tests for exact HTTP/SSE and STDIO entry shapes, idempotent Connect/Refresh, preserved
  user-owned entries and custom icons, presentation-drift reporting, and unchanged OAuth, command,
  environment, and tool-policy fields.
- Negative tests proving that no unknown description or display-name field is written and that a
  missing or invalid packaged asset fails safely without corrupting the profile.
- Browser coverage for the canonical icon and description in Admin Integrations.
- Live Desktop coverage on a supported release for connector-list rendering and Code-tab
  inheritance, plus a legacy-release check that confirms an ignored icon does not prevent the
  connector from loading.

**Live gate.**

- On Claude Desktop 3.1623.0 or later, confirm the canonical icons appear for all four managed
  connectors in the Desktop connector list and in the shared list visible from the Code tab.
- Restart Desktop and confirm the icon survives without duplicate entries and that connector
  authentication, connection state, and tool discovery remain unchanged.
- Record the native connector-description support status for the qualified Desktop and Claude Code
  versions. An unsupported field is recorded as an explicit limitation, not a pass.

**Acceptance.** Every supported Claude Desktop managed connector uses the canonical catalog icon
through the documented data URI, the Code tab inherits that presentation without an independent
metadata contract, and Admin Integrations shows the same icon and description. Native description
rendering is implemented only if an official client surface exists; otherwise the limitation is
documented and no unsupported configuration is written.

---

## Wave 3 — Vendor-assisted Claude Code provisioning

### S3.1 — Cua and Headroom vendor adapters

**PR title:** `minor: Provision local connectors in Claude Code`

**Changes.**

- Add harness adapters with fixed argv, bounded execution, timeout, and sanitized results.
- Cua: dry-run/status first, then `connect --client claude`; never default to `--replace`.
- Headroom: `mcp install --agent claude`; never default to `--force`.
- Reuse the component environment and path checks. Do not write `~/.claude.json` directly.
- Record `claude` in the existing optimizer `configured` record only after confirmed mutation; keep
  `already_connected` ownership external/reused.
- Verify the resulting registration with read-only status and, on explicit validation, bounded MCP
  initialize/tools-list. The live tool list is a validation result for the connected version, not a
  persisted inventory; Claude Code must rediscover it after reconnecting to a Cua update.

**Tests.**

- Fake runner cases for created, already-connected, other-driver conflict, partial failure, timeout,
  malformed JSON, and nonzero exit.
- Assert exact argv and privacy environment; assert no direct JSON writer is called.

**Acceptance.** Vendor configuration succeeds idempotently without claiming preexisting entries.

### S3.2 — Journaled Disable and selective rollback

**PR title:** `minor: Add reversible Claude Code connector rollback`

**Changes.**

- Add a per-action journal containing target, pre-state, post-state, component identity, created
  MCP/skill artifacts, and completion state. Store no secrets or command output.
- Disable Headroom through its agent-scoped uninstall only for a ModelGlot-created registration.
- Disable a ModelGlot-created, unchanged Cua registration with
  `claude mcp remove cua-driver --scope user`; preserve reused/other-driver/drifted entries.
- Roll back only skill links proved created by the Cua action. Do not invoke unscoped
  `cua-driver skills uninstall` or `--all` for this purpose.
- Handle interrupted actions conservatively: resume only from a validated journal; otherwise report
  manual resolution and preserve configuration.

**Tests.**

- Created versus reused entries, identity drift, other Cua installation, preexisting skill links,
  partial failure, interrupted journal, repeated Disable, and preservation sentinels.
- Real CLI dry-run/smoke tests in isolated Claude config directories.

**Acceptance.** Disable reverses only ModelGlot-created effects and cannot delete a preexisting Cua,
Headroom, skill, or unrelated MCP configuration.

### S3.3 — Claude Code Admin actions and live qualification

**PR title:** `minor: Manage Claude Code connectors from the Admin dashboard`

**Changes.**

- Add allowlisted Enable/Disable actions through the runtime port, reusing the S1 read model after
  each mutation.
- Show per-target state so Desktop and standalone Claude Code are not conflated.
- Render the canonical catalog icon and description in the Admin Integrations controls for
  standalone Claude Code, following the S1.5 presentation contract.
- Update README with vendor prerequisites, explicit opt-in, conflict behavior, and rollback limits.

**Live gate.**

- In isolated Claude Code environments, verify connect, actual MCP tool invocation, repeated Enable,
  Disable, and restart for Cua and Headroom.
- Verify an existing Headroom registration and an existing Cua registration remain intact and are not
  removed by ModelGlot.

**Acceptance.** Both targets work independently with deterministic tests and recorded live evidence.

---

## Wave 4 — Unified Admin lifecycle and final qualification

### S4.1 — Unified connector and optimizer presentation

**PR title:** `minor: Unify connector and optimizer status in the Admin dashboard`

**Changes.**

- Use the shared catalog for remote connectors, local connectors, and RTK without presenting RTK as
  MCP.
- Show kind, target, ownership, installed/supported version, configuration, and safe next action.
- Keep Token optimization savings reports separate from connector configuration.
- Serve the existing connector icons through the S1 allowlist and render the same icon-description
  pair in the Connectors inventory and Admin Integrations surfaces; no new marketplace/Playwright
  cards until their own plan exists.

**Tests.** Browser states, keyboard operation, responsive layout, API schema, and no-secret checks.

**Acceptance.** Users can distinguish remote MCP, local MCP, and command optimization without
misleading update or compression claims.

### S4.2 — Explicit component lifecycle controls

**PR title:** `minor: Add ownership-aware component controls to the Admin dashboard`

**Changes.**

- Expose status, Update, Adopt, and Remove by delegating to `OptimizerManager`; never shell out to a
  user-editable command string.
- Update only managed older components to the static supported pin. Preserve external, newer,
  missing, and drifted artifacts using existing lifecycle outcomes.
- Adopt requires an explicit confirmation and the existing stable-path/identity checks.
- Remove uses the existing ownership-aware removal flow and the S3 configuration journal; failure
  leaves actionable state rather than reporting success.
- Vendor-managed Composio, Microsoft 365, and marketplace entries display “managed by vendor”.

**Tests.**

- API authorization and allowlist tests; dry-run/update/adopt/remove outcomes; partial failures;
  external/newer/drifted preservation; no implicit install during update.
- Reuse `tests/cli/test_optimizers.py` fixtures rather than duplicating lifecycle logic in API code.

**Acceptance.** Admin exposes the existing lifecycle without weakening its ownership contract.

### S4.3 — Full verification and release handoff

**PR title:** no standalone release PR; included in the final feature PR.

**Required focused checks.**

```powershell
uv run --locked pytest -n 0 tests/config/test_connector_catalog.py
uv run --locked pytest -n 0 tests/runtime/test_connector_service.py
uv run --locked pytest -n 0 tests/harnesses/test_claude_desktop_integration.py tests/api/test_claude_desktop_integration.py tests/runtime/test_integration_startup.py tests/cli/test_optimizers.py
uv run --locked pytest -n 0 e2e/test_claude_desktop_integration.py e2e/test_connector_inventory_admin.py
uv run --locked ruff format --check
uv run --locked ruff check
uv run --locked pyrefly check
```

Use actual test filenames if the implementation chooses different owners and declare them in
`smoke/features.py` in the same PR.

**Release-path contract suite.**

```powershell
uv run --locked pytest -n 0 tests/scripts/test_version_policy.py tests/scripts/test_release_workflow.py tests/scripts/test_publish_release.py tests/scripts/test_release_package.py
.\scripts\ci.ps1
```

On Windows use `-n 4` for suite-level parallel runs and rerun any suspected parallel startup failure
serially before diagnosing a regression. POSIX smoke qualification must run on a POSIX host.

**Final live matrix.**

- Record OS, Desktop/Claude Code versions, Cua/Headroom/RTK versions, and reload boundary.
- Cover initialize/tools-list, real tool calls, repeated actions, restart, opt-out persistence,
  rollback, conflicts, organization policies, and privacy environment.
- Confirm the canonical connector icon and description in Admin Connectors and Admin Integrations;
  on a supported Desktop release, confirm the same icon in the native connector list and the
  Code-tab connector list.
- Record native connector-description support for the qualified Desktop and Claude Code versions.
  An unsupported or skipped native row remains explicit and cannot be reported as a pass.
- Cover discovery after a Cua version/tool-set change: reconnect or restart the client, confirm the
  live catalog is rediscovered, and confirm a newly advertised tool remains approval-gated without
  requiring a ModelGlot template update.
- A skip or unavailable client is not a pass; unsupported rows remain open.

**Acceptance.** Implementation, tests, docs, quality checks, and the supported live matrix are
complete. Any external publishing action remains separate and explicitly authorized.

---

## 2. Delivery sequence and sizing

| Order | Step | Primary outcome | Rough effort |
| --- | --- | --- | --- |
| 1 | S0.1 | Privacy-safe collector | 0.25 day |
| 2 | S0.2 | Qualified dependency pins | 1–2 days plus POSIX gate |
| 3 | S0.3 | Desktop/rollback evidence | 1–2 days |
| 4 | S1.1–S1.5 | Catalog, detection, and shared Admin presentation | 4–5 days |
| 5 | S2.1–S2.4 | Desktop local connectors and native presentation | 5–6 days plus live matrix |
| 6 | S3.1–S3.3 | Claude Code provisioning and rollback | 4–5 days plus live matrix |
| 7 | S4.1–S4.3 | Unified Admin, lifecycle, final gates | 3–4 days |

S0.3 can run in parallel with Wave 1. Wave 2 must not claim live support before S0.3. S1.5 must
land before the presentation portions of S2.4 and S3.3. Wave 4 starts only after the target-specific
provisioning, rollback, and presentation contracts are stable.

## 3. Principal file map

- `src/modelglot/config/connector_catalog.py`: static typed definitions and shared presentation
  metadata.
- `src/modelglot/application/`: pure public-state and transition models, if needed.
- `src/modelglot/runtime/`: detection, bounded process orchestration, journal, composition, and
  qualified packaged-icon encoding for native client metadata.
- `src/modelglot/runtime/connector_components.py`: runtime resolution of installed component paths.
- `src/modelglot/harnesses/claude_desktop_integration.py`: Desktop HTTP/SSE and STDIO templates,
  presentation metadata, and merge.
- `src/modelglot/harnesses/`: Cua/Headroom/Claude CLI adapters.
- `src/modelglot/cli/optimizers.py`: existing component lifecycle; no duplicate ownership store.
- `src/modelglot/api/ports.py`, `admin_routes.py`, `admin_static/`: runtime port, HTTP, assets, UI.
- `src/modelglot/assets/connectors/`: packaged connector and optimizer icons used by the Admin and
  qualified native Desktop icon data URI.
- `tests/config/`, `tests/runtime/`, `tests/harnesses/`, `tests/api/`, `e2e/`: focused coverage.
- `smoke/features.py`: feature-to-test ownership.
- `README.md`, `docs/claude-desktop-modelglot-profile.md`,
  `docs/component-lifecycle-implementation-plan.md`, and `docs/releasing.md`: behavior-aligned docs.

## 4. Rollback strategy

- **PR-level:** revert only the affected wave; previous read-only or remote connector behavior stays
  intact.
- **Desktop:** remove only the ModelGlot-owned local entry introduced by the wave; preserve unknown
  fields and existing opt-out arrays. Presentation rollback removes only a ModelGlot-owned icon
  while preserving a custom icon and all MCP identity fields.
- **Claude Code:** restore from the validated action journal; never replace the whole configuration
  file or remove external/reused entries.
- **Component update:** retain the existing RTK binary and Headroom package rollback mechanisms.
- **Privacy/pins:** reverting S0.1/S0.2 does not require removing user components or ledgers.

## 5. Explicit non-goals

- Playwright managed installation, Node management, npm integrity, and capability presets.
- Automatic Headroom proxy/wrap routing or ModelGlot request compression.
- New remote service connectors or a generic arbitrary-command connector editor.
- OpenCode/Codex/Grok expansion beyond the existing installer behavior.
- Direct writes to `~/.claude.json` as the primary provisioning mechanism.
- Undocumented Claude Desktop description/display-name fields, MCP wrappers or proxy servers used
  only to inject connector presentation metadata, or remote icon URLs.
- Latest-version auto-update, release publication, or version-string edits.

These items require separate analysis and implementation plans.

## 6. Evidence already recorded during analysis

These checks cover existing code and candidate dependencies, not the proposed implementation:

- Headroom 0.46.0: report JSON accepted by the ModelGlot parser; private fields remain sanitized;
  MCP initialize/tools-list succeeded; install/uninstall help remains agent-compatible.
- RTK 1.2.1: summary/daily reports accepted; Windows `rtk verify` passed 151/151.
- RTK 1.3.0: reports accepted, but Windows `rtk verify` failed 15 CRLF cases with exit 1.
- Focused existing tests: 86 passed across token-optimization application/runtime and optimizer
  lifecycle tests.
- Cua 0.73.0: `connect --client claude --dry-run --json` reported `already_connected`; `mcp` is the
  STDIO invocation; no `disconnect` or per-client `skills uninstall` command was found.
- Cua 0.73.7 follow-up: live MCP `initialize`/`tools/list` and `cua-driver list-tools` exposed the
  same 63 tool names; the set is release-dependent, so it is evidence rather than a persisted
  catalog. See the S0.3 follow-up above.
- Claude Desktop configuration schema reviewed on 2026-12-15: HTTP/SSE and STDIO
  `managedMcpServers` entries accept a PNG/JPEG inline base64 `icon` data URI of at most 4,096
  characters from Desktop 3.1623.0; no connector-level description or display-name field is
  documented. The Code tab inherits the Desktop-managed servers, while the Code session receives
  the resulting tool list.
- Claude Desktop Code documentation reviewed on 2026-12-15: the Desktop 3P profile is translated
  into the Code session configuration, but the Code engine is not given an independent connector
  icon or description contract.

Official presentation references:
<https://claude.com/docs/third-party/claude-desktop/configuration#managedmcpservers> and
<https://claude.com/docs/third-party/claude-desktop/code>.

The S0.3 Windows live evidence is recorded in §Wave 0. Do not mark any later S-step complete from
this evidence alone.
