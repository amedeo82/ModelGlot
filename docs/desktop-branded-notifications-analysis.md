# Desktop Branded Notifications Analysis

Status: implemented for Windows and macOS
Date: 2026-11-15; aligned with `custom/main` on 2026-11-16; completed on 2026-12-08
Scope: `modelglot` on branch `custom/main`
Audience: maintainers and contributors

This document preserves the original analysis of desktop notification branding and records
which parts are now implemented. The Windows path is implemented, including native toast
action buttons; the macOS-specific `UNUserNotificationCenter` backend and its
authorization flow are implemented as well.

The Windows implementation uses the shared semantic notifier contract, a WinRT toast backend
with a branded Win32 balloon fallback, a stable application identity, and tray-owned
notification state. macOS uses the native `UNUserNotificationCenter` backend with the
bundle identity and falls back to the portable `pystray` notifier only when the native
framework or the app bundle is unavailable.

Related: [`../CONTRIBUTING.md`](../CONTRIBUTING.md) for the quality gate that any
implementation of this analysis must satisfy.

---

## 1. Executive Summary

ModelGlot owns valid branded artwork for its desktop shell. The packaged PNG is 1024×1024, the
ICO contains frames from 16 through 256 pixels, and the macOS bundle uses the packaged
ICNS. The Windows installer exports the packaged assets to `%USERPROFILE%\.modelglot` and assigns
the icon to the desktop and Start-menu shortcuts.

The current Windows implementation no longer sends notifications directly through
`pystray.Icon.notify()`:

- `src/modelglot/cli/desktop_notifications.py` defines the semantic
  `DesktopNotifier` contract, notification levels, optional native action buttons, and the
  portable fallback;
- `src/modelglot/cli/windows_desktop_notifications.py` implements WinRT toasts with
  the branded logo, native action buttons, a Win32 balloon fallback with `hBalloonIcon` and
  native severity flags, and registration of the stable application identity;
- `src/modelglot/cli/macos_desktop_notifications.py` implements the native
  `UNUserNotificationCenter` backend with explicit authorization handling;
- `src/modelglot/cli/desktop_actions.py` routes notification actions to the running
  desktop instance across processes;
- `src/modelglot/cli/desktop_tray.py` owns notification state and maps server,
  version, update, and restart outcomes to semantic levels;
- the Windows installer writes the stable application identity to both shortcuts.

macOS notifications now use `UNUserNotificationCenter`, request notification authorization
explicitly and in context, and use the ModelGlot bundle identity. When PyObjC or the app
bundle is unavailable, the portable `pystray` fallback keeps the same wording.

The mutable-`MenuItem` issue reported in the original analysis is resolved: the tray reads
dynamic text and enabled state through constructor callables and refreshes its modelglot-owned
menu state. The remaining work is platform-specific acceptance coverage on real hardware.

---

## 2. Method and Evidence

The analysis combined repository inspection, local execution, inspection of the
installed dependency source, and current vendor documentation.

### 2.1 Repository inspection

The following areas were inspected read-only:

- `src/modelglot/cli/desktop_tray.py`;
- `src/modelglot/cli/desktop_assets.py`;
- `src/modelglot/cli/desktop_entrypoint.py`;
- `src/modelglot/cli/macos_app.py`;
- `src/modelglot/updater/check.py`;
- `scripts/install.ps1`;
- `pyproject.toml`;
- `tests/cli/test_desktop_tray.py`;
- `tests/cli/test_desktop_assets.py`;
- `tests/cli/test_macos_app.py`;
- `tests/contracts/test_import_boundaries.py`;
- `CONTRIBUTING.md` and the existing analysis/implementation-plan document pairs.

### 2.2 Local verification snapshot

The verification was performed on 2026-11-15 against commit `c6455410` with the existing
uncommitted update-check changes.

| Check | Result |
| --- | --- |
| `uv run pytest tests/cli/test_desktop_tray.py tests/cli/test_update_check.py -q --tb=short` | 50 passed |
| `uv run ty check` | passed; 0 diagnostics |
| `Get-StartApps` | `ModelGlot` maps to `C:\Users\...\ .local\bin\modelglot-desktop.exe` |
| Installed executable version resources | no `FileDescription`, `ProductName`, or `CompanyName` |

The current checkout therefore has a green focused baseline. This does not invalidate the
previously reported 6-failure/9-pass snapshot; it means the mutable-`MenuItem` regression
was corrected in the working tree before this document was finalized.

### 2.3 Relationship to the reported failing baseline

The investigation that initiated this document reported a different local state:

- 6 failed and 9 passed tests;
- 6 `ty` diagnostics;
- assignments to `pystray.MenuItem.enabled` and `pystray.MenuItem.text` failing before
  the notification was reached.

That snapshot is not the current working tree. The current update-check implementation
already constructs the two dynamic items as follows:

- `src/modelglot/cli/desktop_tray.py:32` uses a callable for the update action's
  enabled state;
- `src/modelglot/cli/desktop_tray.py:37` uses a callable for the status label's
  text;
- `src/modelglot/cli/desktop_tray.py:86` and
  `src/modelglot/cli/desktop_tray.py:122` mutate modelglot-owned state and then ask the
  backend to rebuild the menu.

The remaining implementation work therefore treats the immutable-`MenuItem` finding as a
regression that must be locked down with tests, not as a defect that still reproduces in
the current checkout.

### 2.4 Vendor and dependency sources reviewed

- Win32 notification structure and balloon flags:
  <https://learn.microsoft.com/en-us/windows/win32/api/shellapi/ns-shellapi-notifyicondataw>
- Desktop toast AUMID registration:
  <https://learn.microsoft.com/en-us/windows/win32/shell/enable-desktop-toast-with-appusermodelid>
- Desktop toast quickstart:
  <https://learn.microsoft.com/en-us/windows/win32/shell/quickstart-sending-desktop-toast>
- Current Windows notification API guidance:
  <https://learn.microsoft.com/en-us/windows/apps/develop/notifications/>
- Apple UserNotifications framework:
  <https://developer.apple.com/documentation/usernotifications>
- Apple notification authorization:
  <https://developer.apple.com/documentation/usernotifications/asking-permission-to-use-notifications>
- Apple local notifications:
  <https://developer.apple.com/documentation/usernotifications/scheduling-a-notification-locally-from-your-app>
- `pystray` 0.19.5 reference:
  <https://pystray.readthedocs.io/en/latest/reference.html>
- `pystray` usage guidance:
  <https://pystray.readthedocs.io/en/latest/usage.html>

---

## 3. Original Baseline and Current Desktop Architecture

Sections 3.1 through 3.6 describe the baseline observed before the Windows notification
adapter was implemented. The current implementation is summarized as follows:

| Area | Current behavior |
| --- | --- |
| Shared contract | `DesktopNotifier`, `DesktopNotification`, and four semantic levels in `cli/desktop_notifications.py` |
| Windows primary path | WinRT toast with the packaged logo and stable application identity |
| Windows fallback path | Branded Win32 balloon, then the portable `pystray` fallback |
| macOS path | Native `UNUserNotificationCenter` notifications with the ModelGlot bundle identity, then the portable `pystray` fallback when the native framework or the app bundle is unavailable |
| Tray integration | Server, version, update, restart, and shutdown outcomes use semantic levels |
| Dynamic menu state | `pystray.MenuItem` properties remain immutable and are read through callables |

### 3.1 Packaged assets

`src/modelglot/cli/desktop_assets.py:6` maps native suffixes to packaged assets:

| Suffix | Packaged file | Consumer |
| --- | --- | --- |
| `.png` | `app-icon.png` | `pystray` tray image and Windows toast image source |
| `.ico` | `app-icon.ico` | Windows shortcut and `HICON` loading |
| `.icns` | `app-icon.icns` | macOS application bundle |

`app_icon_bytes()` reads through `importlib.resources`, so the assets remain available
from an installed wheel. `export_app_icon()` writes the exact packaged bytes to an
installer-owned destination.

The contract tests verify the PNG dimensions, ICO directory header, and ICNS container
header at `tests/cli/test_desktop_assets.py:14`. The ICO test currently proves that it
contains at least eight frames; it does not assert the complete 16–256-pixel frame set.
The remaining implementation work should strengthen that assertion.

### 3.2 Tray and menu

`PystrayDesktopTray` creates a `pystray.Icon` with the branded PNG at
`src/modelglot/cli/desktop_tray.py:68`. The same PNG is loaded from package data
by `_create_icon()` at `src/modelglot/cli/desktop_tray.py:337`.

The menu currently contains:

- a compact brand row with the installed version;
- a dynamic server-status row;
- Open Admin;
- Check Server Status;
- Restart Server;
- Check for Updates;
- a dynamic update-status row, visible after the first update check;
- Open Logs;
- Quit.

Menu changes are performed by changing modelglot-owned state and calling
`Icon.update_menu()`. On macOS, `_refresh_menu()` dispatches the rebuild to the main
queue at `src/modelglot/cli/desktop_tray.py:131`, which is required because
`pystray` creates native AppKit menu state. The current implementation uses the semantic
notifier contract and no longer calls `Icon.notify()` directly.

Because every supported tray backend renders text-only menu items, the colored status
indicator lives in the tray image itself. `src/modelglot/cli/desktop_tray_icon.py` renders
the branded artwork with a status badge in the lower-right corner — green for running,
amber for starting, stopping, and restarting, red for stopped, gray for unknown — and a
cyan dot while an update is available. `PystrayDesktopTray` repaints the icon whenever
the observed status changes, and the same macOS main-queue dispatch protects the icon
update.

The tray menu is a native menu drawn by the operating system, so it follows the system
light or dark choice rather than the ModelGlot dark theme. On Windows the shell only
draws a dark menu when the process selected the dark app mode and the window owning the
menu is theme aware, so `src/modelglot/cli/windows_desktop_theme.py` opts the tray window
in at startup and flushes the cached menu themes after every menu rebuild. Windows 11
24H2 and later no longer export the `uxtheme` dark-mode entry points by name, so the
module resolves them by their stable ordinals (`SetPreferredAppMode` 135,
`AllowDarkModeForWindow` 133, `FlushMenuThemes` 136) and falls back to the documented
`DWMWA_USE_IMMERSIVE_DARK_MODE` window attribute. On macOS the menu bar follows the
system appearance natively. The ModelGlot dark theme therefore stays on the surfaces
ModelGlot draws itself: the tray image, the Admin UI, and the branded notifications.

### 3.3 Original notification path

At the original baseline, the only notification calls in the desktop tray were:

- server status at `src/modelglot/cli/desktop_tray.py:74`;
- update result at `src/modelglot/cli/desktop_tray.py:118`.

Both delegate to `Icon.notify(message, title)`. The API has no parameter for an icon,
severity, identifier, activation data, or platform-specific native payload.

This made the original path text-only. It also coupled business events to `pystray`,
even though `pystray` is intended primarily as a tray/menu library and does not expose
the native notification features required by ModelGlot.

### 3.4 Update-check integration state

The shipped update-check integration introduces a useful semantic boundary in
`src/modelglot/updater/check.py`:

- `UpdateStatus.AVAILABLE`;
- `UpdateStatus.UP_TO_DATE`;
- `UpdateStatus.LOCAL_NEWER`;
- `UpdateStatus.FAILED`.

`UpdateCheckResult` also separates the public `message` from diagnostic `detail`. The
tray currently uses the public message and logs the detail for failures. That separation
should be preserved when notifications are introduced.

The update check runs on a daemon worker thread. The worker updates state under an
`RLock`, refreshes the menu, and then emits the notification. Native notifier calls must
therefore be safe from a worker thread and must not block the tray event loop.

### 3.5 Windows installer and application identity

The Windows installer now:

1. exports the packaged ICO to `%USERPROFILE%\.modelglot\app-icon.ico` at
   `scripts/install.ps1:1899`;
2. creates desktop and Start-menu shortcuts through
   `Install-ModelGlotDesktopShortcuts` at `scripts/install.ps1:2168`;
3. sets the shortcut target to `modelglot-desktop.exe`;
4. sets the shortcut icon to the exported ICO;
5. writes the explicit `System.AppUserModel.ID` to the shortcuts at
   `scripts/install.ps1:2115`-`:2116` and `:2215`.

The shortcut is therefore visually branded and has the stable identity required by desktop
toasts. The Windows notifier uses the same AUMID when creating its toast notifier and when
setting the current-process identity.

The executable is produced by `uv` as a GUI-script launcher. Its PE resources are not an
modelglot-owned packaging surface and may be replaced during upgrades. The implementation
therefore does not depend on embedding version resources into `modelglot-desktop.exe`.

### 3.6 macOS bundle identity

The macOS bundle already establishes the required native identity:

- `BUNDLE_ID` is the stable ModelGlot application bundle identifier declared in
  `src/modelglot/cli/macos_app.py:19`;
- `AppIcon.icns` is copied into `Contents/Resources` at
  `src/modelglot/cli/macos_app.py:99`;
- `CFBundleIdentifier` and `CFBundleIconFile` are written at
  `src/modelglot/cli/macos_app.py:108`;
- the bundle is ad-hoc signed at `src/modelglot/cli/macos_app.py:118`.

This is a stronger foundation than the current Windows identity. The notification backend
must, however, verify that the running process is launched from the ModelGlot bundle. A raw
`modelglot-desktop` process does not inherit the bundle identifier and cannot be assumed to
produce bundle-branded notifications.

---

## 4. Original Root Causes and Remaining Gaps

### 4.1 Original tray/notification coupling — resolved

At the original baseline, `PystrayDesktopTray` invoked `Icon.notify()` directly. The
current implementation instead depends on the semantic `DesktopNotifier` contract, allowing
the Windows adapter to select a native toast or balloon backend and the macOS adapter to
select the native `UNUserNotificationCenter` backend, with the portable fallback retained
for unavailable native frameworks or bundles.

### 4.2 Original Windows balloon gap — resolved

The Windows adapter now uses `NOTIFYICONDATAW` to provide:

- `hBalloonIcon` as the customized notification icon;
- `NIIF_USER` to select that customized icon;
- `NIIF_INFO`, `NIIF_WARNING`, and `NIIF_ERROR` for native notification styles;
- `NIIF_LARGE_ICON` for the large icon variant.

This behavior is implemented in `cli/windows_desktop_notifications.py` and is used as the
fallback when the WinRT toast path is unavailable.

### 4.3 Original Windows identity gap — resolved

The installer now writes the explicit ModelGlot AUMID to the Start-menu shortcut, and the Windows
notification backend uses that same identity for `CreateToastNotifier(AUMID)` and
`SetCurrentProcessExplicitAppUserModelID(AUMID)`. The identity is no longer dependent on
the `uv` launcher path.

### 4.4 macOS now uses the native notification framework — resolved

The installed `pystray` 0.19.5 Darwin backend does implement `_notify()`. It shells out
to `osascript -e 'display notification ...'`. Therefore, the claim that macOS calls
necessarily terminate with `NotImplementedError` is not correct for the installed
dependency; the source contains a concrete `_notify()` implementation and no
`NotImplementedError` in that backend.

The real limitations of that path were:

- it is not `UNUserNotificationCenter`;
- it does not use the ModelGlot bundle identity or bundle icon;
- it introduces a subprocess for every notification;
- it inherits AppleScript display-notification behavior rather than modelglot-controlled
  notification content;
- it does not provide modelglot-controlled authorization-state handling.

`src/modelglot/cli/macos_desktop_notifications.py` resolves them. The backend requests
`UNAuthorizationOptionAlert` only when the authorization state is still undetermined,
adds a `UNMutableNotificationContent` request to the shared notification center, and
uses the ModelGlot bundle identity and icon. A denied authorization is logged and
skipped instead of being bypassed through AppleScript, and the portable fallback is
used only when PyObjC or the app bundle is unavailable.

### 4.5 `pystray.MenuItem` is immutable

The installed `pystray` source documents `MenuItem` as immutable. Its `text`, `enabled`,
`visible`, `checked`, and similar attributes are properties calculated from constructor
arguments. Assignment to those properties is not supported.

The correct dynamic pattern is:

```python
MenuItem(
    lambda _item: current_label,
    action,
    enabled=lambda _item: current_enabled,
)
```

The current working tree follows this pattern for the update items. It must be protected
by regression tests because replacing the lambdas with direct assignments recreates the
reported pre-notification failure.

---

## 5. Platform Capability Assessment

| Capability | Windows current path | Windows native option | macOS current path | macOS native option |
| --- | --- | --- | --- | --- |
| Branded notification icon | Yes: WinRT logo or `hBalloonIcon` | Yes | Yes: bundle identity/icon | Yes: bundle identity/icon |
| Stable application identity | Yes: explicit AUMID | Yes | Bundle only when launched from `.app` | Yes: bundle identifier |
| Informative severity | Exact with Win32 balloon; approximate with WinRT toast | Yes | Application-level mapping | Application-level mapping |
| Notification Center history | Yes through WinRT toast | Yes | Yes through `UNUserNotificationCenter` | Yes |
| Permission/policy handling | OS-managed plus notifier state | Yes | Explicit `UNAuthorizationStatus` | Explicit `UNAuthorizationStatus` |
| Works without `pystray` | Yes for the notifier adapter | Yes | Yes for the native backend | Yes |
| Additional runtime dependency | WinRT projections on Windows | WinRT projections on Windows | `pyobjc-framework-UserNotifications` | `pyobjc-framework-UserNotifications` |

### 5.1 Windows WinRT toast

A WinRT desktop toast can provide:

- a stable AUMID bound to the installed Start-menu shortcut;
- the shortcut's branded icon as the application logo;
- an optional local PNG override from `file:///...`;
- Notification Center history;
- Windows-managed sound and Focus Assist behavior.

The implementation uses the AUMID overload of `CreateToastNotifier`. The current
process also sets its explicit AUMID with
`SetCurrentProcessExplicitAppUserModelID` for consistent identity.

Toast actions are rendered as `<action activationType="protocol">` buttons. The
per-user `modelglot://` protocol is registered at runtime by
`src/modelglot/cli/windows_desktop_protocol.py`, and Windows launches the
installed `modelglot-desktop` command with the action URI. The entrypoint forwards
the action to the running instance through the mailbox in
`src/modelglot/cli/desktop_actions.py` and exits without starting a second tray.

Microsoft's 2026 API guidance prefers `AppNotificationManager` for new unpackaged Win32
applications. That API is delivered through the native Windows App SDK and is not a
natural fit for a Python GUI-script launcher. For this project, WinRT
`Windows.UI.Notifications` remains the most practical native toast path; the
implementation includes a Win32 fallback rather than assuming the projection works in
every supported environment.

### 5.2 Windows Win32 balloon fallback

`NOTIFYICONDATAW` remains useful as a fallback because it:

- works without WinRT projection packages;
- supports ModelGlot's exact icon;
- supports native `NIIF_INFO`, `NIIF_WARNING`, and `NIIF_ERROR` styles.

The dedicated adapter owns a small notification-anchor window and uses
`Shell_NotifyIcon(NIM_MODIFY, NIF_INFO)`. It does not depend on `pystray` private
attributes such as `_hwnd` or `_icon_handle`, because those are implementation details
of the installed backend.

The fallback is less modern than a toast and does not provide the same Notification
Center behavior. It should be a compatibility path, not the primary branding mechanism.

### 5.3 macOS UserNotifications

`UNUserNotificationCenter` supports local notifications through:

1. obtaining the shared notification center;
2. checking or requesting authorization;
3. creating `UNMutableNotificationContent`;
4. creating a `UNNotificationRequest`;
5. adding the request to the center.

Apple requires explicit user authorization for alerts, sound, or badge interactions. ModelGlot
does not need badge behavior. It requests only `alert`.

The permission prompt occurs in context, when the first notification is needed, rather
than automatically at application startup. A denied or disabled notification setting does
not break the tray action; the menu status still updates and the failure is logged without
exposing sensitive details. The macOS backend does not use native action buttons: the
`UNUserNotificationCenter` response delegate would have to own the AppKit run loop, so the
action buttons remain a Windows-only capability.

---

## 6. Recommended Design

### 6.1 Separate the tray from notifications — implemented

The desktop CLI layer now owns this semantic notification contract:

```python
class NotificationLevel(StrEnum):
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"


class DesktopNotificationAction(NamedTuple):
    id: str
    label: str


class DesktopNotification(NamedTuple):
    title: str
    message: str
    level: NotificationLevel = NotificationLevel.INFO
    actions: tuple[DesktopNotificationAction, ...] = ()


class DesktopNotifier(Protocol):
    @property
    def supports_actions(self) -> bool: ...

    def notify(self, notification: DesktopNotification) -> None: ...

    def close(self) -> None: ...
```

The exact module layout should preserve import-boundary rules and avoid importing
Windows or macOS frameworks on the other platform.

Recommended responsibilities:

| Component | Responsibility |
| --- | --- |
| `desktop_tray.py` | tray/menu lifecycle and update-check orchestration |
| shared notification module | semantic levels, payloads, platform factory, fallback behavior |
| Windows adapter | AUMID, WinRT toast, toast actions, Win32 balloon fallback, icon lifetime |
| macOS adapter | authorization, `UNUserNotificationCenter`, bundle identity validation |
| `desktop_actions.py` | action identifiers, action URIs, cross-process action mailbox |
| `desktop_assets.py` | packaged asset access and stable exported asset paths |

### 6.2 Keep `pystray` for the tray only — implemented for Windows and macOS

The current Windows and macOS paths satisfy this contract:

- `Icon.notify()` is not called by production code outside the portable fallback;
- `Icon.HAS_NOTIFICATION` is not used as a platform capability gate;
- the tray receives a notifier through constructor injection;
- a no-op or logging-only notifier is used when native notifications cannot initialize;
- notification failure never prevents a menu refresh or terminates the tray.

This also avoids platform-specific notification behavior leaking into the update-check
business logic.

### 6.3 Preserve the update-check state model

`pystray.MenuItem` must remain immutable. modelglot-owned state may change, but the items must
read that state through constructor callables.

The implementation should expose or test the following transitions:

| Event | Update action enabled | Status label |
| --- | --- | --- |
| initial | true | `Update status: not checked` |
| check running | false | `Update status: checking...` |
| check complete | true | result-specific label |

The current state machine already follows these transitions. Tests should assert them
without assigning to `MenuItem` properties.

### 6.4 Map semantic levels explicitly

Recommended application-level mapping:

| Event | Level |
| --- | --- |
| server status | `INFO` |
| update available | `INFO` |
| update already current | `SUCCESS` |
| installed version newer than published | `WARNING` |
| update check failed | `ERROR` |

The adapter owns the native rendering of each level. Not every platform exposes an exact
equivalent for every level. In particular:

- the Win32 fallback can render all four levels exactly;
- a WinRT toast has no direct success/warning/error severity field, so the adapter must
  use an approved textual or sound convention rather than inventing an unsupported API;
- macOS UserNotifications has no stock severity field, so warning/error semantics need an
  explicit, tested presentation convention.

### 6.5 Make Windows branding independent of the launcher executable

The Windows implementation must not rely on `modelglot-desktop.exe` containing a branded PE
resource. Instead:

1. export the ICO to the installer-owned `.modelglot` directory;
2. export a PNG for a toast logo override if the WinRT rendering requires it;
3. assign the ICO to the Start-menu shortcut;
4. write `System.AppUserModel.ID` to the Start-menu shortcut;
5. call `CreateToastNotifier(AUMID)` with that exact AUMID;
6. call `SetCurrentProcessExplicitAppUserModelID(AUMID)` at desktop startup.

The explicit shortcut identity remains correct if the `uv` tool launcher is replaced.

### 6.6 Make macOS bundle identity a precondition

The macOS native adapter should check `NSBundle.mainBundle().bundleIdentifier()` before
using the bundle-backed notification path. If the application is not running from the
ModelGlot bundle, it should use an explicitly documented fallback or report that native
branding is unavailable. It must not silently claim bundle branding.

### 6.7 Treat authorization and OS policy as normal outcomes

Notification delivery can be denied or suppressed by the user, Focus Assist, quiet
hours, or application-notification policy. These are not exceptional program crashes.

The adapter should:

- expose an availability/authorization state for diagnostics;
- avoid repeated authorization prompts;
- log one clear warning per state transition;
- keep the tray action successful from the user's perspective even if the OS suppresses
  the banner.

---

## 7. Expected User Experience

After implementation:

1. The user launches ModelGlot from the branded shortcut.
2. The tray icon remains branded on Windows and macOS.
3. Selecting “Check Server Status” or “Check for Updates” produces a native notification
   carrying the ModelGlot application identity and icon.
4. Update failures are visibly distinguishable from ordinary status information.
5. On macOS, the first user-initiated notification action may request notification
   permission in context.
6. If notifications are denied or unavailable, the menu still updates and ModelGlot remains
   fully usable.
7. On Windows, `Get-StartApps` identifies ModelGlot by the explicit AUMID rather
   than only by the `uv` launcher path.
8. Reinstalling or upgrading ModelGlot preserves the same Windows application identity and
   macOS bundle identifier.

---

## 8. Risks and Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| WinRT toast is unavailable because the Start-menu AUMID is missing or stale | No toast is displayed | Make AUMID registration idempotent, verify it during installation, and retain the Win32 balloon fallback |
| WinRT projections are incompatible with a supported Python/runtime combination | Desktop startup or notifications fail | Isolate imports, run a compatibility spike before adoption, and lazy-load the backend with a tested fallback |
| Notification code blocks the tray or update worker | Frozen tray UI | Keep native calls bounded, dispatch off the tray event loop, and add timeout/failure tests |
| macOS authorization is denied | No banner is shown | Treat denial as a normal state, update the menu anyway, and expose the state in diagnostics |
| macOS runs outside the installed bundle | Incorrect or missing application icon | Verify the main bundle identifier and use a documented fallback |
| Direct `MenuItem` assignment is reintroduced | Update UI breaks before notification | Keep constructor callables and add regression tests for all state transitions |
| Notification titles or messages contain XML-sensitive characters | Malformed toast or injection into toast XML | Build XML with WinRT DOM APIs and set text nodes, never by string interpolation |
| Installer changes the launcher path | Windows identity appears to regress | Bind to an explicit AUMID rather than the executable path |
| Native dependencies increase package size or install complexity | Platform packaging regressions | Add platform markers, verify wheel contents, and run separate Windows/macOS packaging tests |
| `pystray` and native backends both attempt to own notification state | Duplicate or conflicting notifications | Remove production calls to `Icon.notify()` after the native adapter is active |
| Severity conventions differ across platforms | Inconsistent user meaning | Keep a semantic level in ModelGlot and document the platform-specific rendering explicitly |

---

## 9. Success Criteria

The analysis is implemented successfully when:

- all branded desktop assets remain valid and packaged;
- the Windows shortcut carries the stable ModelGlot AUMID;
- `Get-StartApps` resolves the registered ModelGlot identity consistently;
- Windows notifications display the ModelGlot icon through the primary native path;
- the Win32 balloon fallback displays the ModelGlot icon and native severity flags;
- Windows toast action buttons reach the running desktop instance through the
  `modelglot://` protocol and the cross-process action mailbox;
- macOS bundle notifications use `UNUserNotificationCenter` and the ModelGlot bundle identity;
- macOS notification authorization is requested only in a user-visible context;
- update and server-status notifications use semantic levels;
- the tray never calls `pystray.Icon.notify()` directly outside the portable fallback;
- notification failures never terminate the tray or discard menu state;
- `pystray.MenuItem` remains immutable in code and tests;
- the focused tests, `ruff`, `ty`, and the complete local CI sequence pass.

---

## 10. Open Decisions

The Windows and macOS decisions from the original analysis are implemented. The remaining
maintainer decisions are:

1. **macOS request timing.** The authorization request now happens on the first
   notification that needs it, not at startup.
2. **macOS sound.** Only `alert` authorization is requested, and notifications stay quiet.
   Audible update results remain an explicit product decision.
3. **Non-bundle macOS execution.** The portable `pystray`/`osascript` behavior is retained
   as an explicitly non-branded fallback when PyObjC or the bundle is unavailable.
4. **macOS action buttons.** Native macOS action buttons are not implemented: they would
   require a `UNUserNotificationCenter` response delegate inside the AppKit run loop.
5. **Executable version resources.** Do not modify the `uv` launcher; rely on AUMID,
   shortcut branding, and notification-owned icon data instead.
