# Implementation Plan: Ownership-aware component lifecycle (RTK, Headroom, Cua Driver)

Status: in progress
Current release-owned pins: RTK `1.2.1`, Headroom `0.46.0` (refreshed 2026-12-11;
historical evidence below retains the versions observed at each step)
Owner: installer/updater lifecycle
Input: installer/uninstaller/updater analysis of 2026-12-02/03 (uncommitted worktree state included)
Related: `docs/releasing.md` (optimizer pins), `README.md` (install/update/uninstall)

## Goal

ModelGlot installs optional components only when explicitly selected, records
**ownership** for every artifact it creates, updates only managed components,
and removes managed components during ModelGlot uninstall while preserving
external installations. The desktop updater updates the core plus managed
components without ever installing new components implicitly, and reports the
outcome through the existing tray and native notification system.

## Ownership contract

| State | Install (flag) | Update | Uninstall |
| --- | --- | --- | --- |
| Absent / unrecorded | Install, record `modelglot-managed` | `not-enabled` / `missing-preserved` | Nothing to remove |
| `external` on PATH | Reuse, record `external` | `external-preserved` | Preserved |
| `modelglot-managed`, version = pin | Reuse, stays managed | `current` | Removed |
| `modelglot-managed`, older | Reuse, stays managed | Updated to pin | Removed |
| `modelglot-managed`, newer (user drift) | Reuse | `newer-preserved` | Preserved (`drifted`) |
| Managed, binary missing | Installer records intent | `missing-preserved`, never implicit reinstall | Record dropped |
| Cua installed by ModelGlot | Recommended step | Refresh via official installer | Official uninstaller, scoped, no purge |

Identity rules:

- RTK: SHA-256 of the installed binary is recorded at registration time; the
  uninstaller compares the live hash before deleting.
- Headroom: uv package identity (`headroom-ai`) plus version and Python are
  recorded; removal uses `uv tool uninstall headroom-ai` only.
- Cua Driver: package home and visible bin directory are recorded; removal
  invokes the official uninstaller with the recorded environment, without
  `--purge` and without `--reset-permissions`.
- Configuration created by ModelGlot (`rtk init` targets, `headroom mcp
  install` agents) is recorded per component and cleaned with the vendor
  ownership-safe uninstall verbs.

## Phase 1 — Ownership-aware RTK/Headroom lifecycle

- [x] 1.1 Schema 2 manifest: identity (RTK SHA-256), configuration record,
      migration from schema 1 (conservative: identity-less records keep
      ownership, removal falls back to version+path match).
- [x] 1.2 Interprocess lock around every manifest transition.
- [x] 1.3 `update()`: managed-missing â†’ `missing-preserved` (no implicit
      reinstall); partial failures keep per-tool results; CLI exits nonzero
      with the JSON payload instead of losing results.
- [x] 1.4 Headroom rollback restores the live previous version, not the
      stale recorded version.
- [x] 1.5 `register --ownership preserve` on a different path yields
      `external` (no silent ownership inheritance).
- [x] 1.6 New `modelglot-optimizers remove` command with ownership-aware
      rules, `--dry-run`, `--json`, and vendor config cleanup.
- [x] 1.7 Installers record SHA-256 (RTK) and configured agents (RTK/Headroom)
      at registration.
- [x] 1.8 Uninstallers run `modelglot-optimizers remove` before
      `uv tool uninstall modelglot`; failure blocks the purge; new
      `--keep-optimizers` / `-KeepOptimizers` escape hatch.
- [x] 1.9 Uninstaller smoke tests updated with ownership sentinels (managed
      removed, external preserved, drift preserved, failure blocks purge).

## Phase 2 — Cua Driver as a managed component

- [x] 2.1 Installer flag `--cua-driver` / `-CuaDriver`, separate recommended
      prompt (default Yes, opt-in unattended), installed after ModelGlot
      verification and before the RTK/Headroom bundle.
- [x] 2.2 Non-invasive install: official installer with `NoConnect`/`NoTest`/
      `NoAutoStart` (Windows) and `--no-connect --no-test` (POSIX); verify
      with `cua-driver --version` only.
- [x] 2.3 PATH discovery for the Cua launcher (Windows known-bin directory,
      `CUA_DRIVER_RS_INSTALL_DIR`, POSIX home overrides).
- [x] 2.4 Ownership record for Cua (`install_method: cua-installer`, home,
      bin path); managed Cua is updated by re-running the official installer
      and removed by the scoped official uninstaller (no purge, no
      permission reset).
- [x] 2.5 Desktop connector stays opt-in in the Admin UI; no automatic
      connector default. The connector implementation is owned by CONNECTORS S2.1–S2.2;
      this checkbox covers the ownership/opt-in contract, while CONNECTORS S2.3
      remains the live qualification gate.
- [x] 2.6 Installer smoke coverage for the Cua step (dry-run, opt-in,
      reuse, failure and retry, release forwarding).

## Phase 3 — Correct updater (core-only + component-aware reporting)

- [x] 3.1 Core-only update mode selected by environment variable
      (`MODELGLOT_INSTALLER_CORE_ONLY=1`) so both the bootstrap installer and
      older release installers tolerate it; skips coding-agent selection,
      optional bundle setup, and plugin migration while keeping uv, package,
      verification, and the macOS desktop launcher refresh.
- [x] 3.2 Update wrappers set core-only mode, forward `--dry-run` to the
      optimizer stage, and resolve `modelglot-optimizers` robustly (next to
      the wrapper or via `uv tool dir --bin`) instead of relying on PATH.
- [x] 3.3 Update wrappers write `~/.modelglot/logs/last-update.json` with
      separate core and component outcomes.
- [x] 3.4 Tray shows a startup notification from `last-update.json`
      (consumed after display) using the existing branded notification stack.
- [x] 3.5 `modelglot-update --dry-run` performs no mutating optimizer action.
- [x] 3.6 Update-wrapper smoke coverage for the core-only environment
      variable (the `real-installer` outcome drives the real installer with
      `MODELGLOT_INSTALLER_CORE_ONLY=1` on both platforms).

## Documentation

- [x] README: installer option table (Cua Driver), recommended prompt,
      update semantics (managed components only), uninstall Removes/Keeps.
- [x] `docs/releasing.md`: component lifecycle section (pins, ownership,
      removal rules, Cua stable channel note).
- [x] This plan kept in sync with completed steps.

## Verification

```powershell
uv run --locked ruff format --check
uv run --locked ruff check
uv run --locked pyrefly check
uv run --locked pytest -n 0 tests/cli/test_optimizers.py tests/cli/test_entrypoints.py
$env:MODELGLOT_LIVE_SMOKE = "1"
uv run --locked pytest -n 0 smoke/installers/test_uninstallers.py smoke/installers/test_update_wrapper.py
Remove-Item Env:MODELGLOT_LIVE_SMOKE
```

Release intent: `minor: ownership-aware component lifecycle for RTK, Headroom and Cua Driver`.

## Known deferred work

- A full `./scripts/ci.ps1` run (including e2e and Playwright shards) before
  opening the pull request.
- POSIX-only smoke suites (the `/bin/sh` installer, uninstaller, and update
  wrapper scenarios) skip on Windows hosts and need one POSIX CI run; their
  answer sequences were updated in lockstep with the PowerShell suites.

## Verification record

- `ruff format --check`, `ruff check`: clean across the repository.
- `pyrefly check`: 0 diagnostics.
- `pytest tests/cli`: 813 passed, 7 skipped.
- `pytest tests/scripts` release contract suite: 95 passed.
- `pytest smoke/installers/test_installers.py
  smoke/installers/test_installer_release.py
  smoke/installers/test_antigravity_installers.py` with
  `MODELGLOT_LIVE_SMOKE=1`: 359 passed, 0 failed.
- `pytest smoke/installers/test_uninstallers.py` with
  `MODELGLOT_LIVE_SMOKE=1`: 37 passed, 0 failed.
- `pytest smoke/installers/test_update_wrapper.py` with
  `MODELGLOT_LIVE_SMOKE=1`: 7 passed, 0 failed.
