"""pystray adapter for the Windows tray and macOS menu bar."""

import importlib
import json
import sys
import threading
import time
from collections.abc import Callable
from functools import cache
from typing import Protocol, cast

from loguru import logger
from PIL import Image
from pystray import Icon, Menu, MenuItem

from modelglot.cli.commands import ServerStatus
from modelglot.cli.desktop import (
    DesktopController,
    launch_desktop,
)
from modelglot.cli.desktop_actions import (
    LATER_ACTION,
    OPEN_LOGS_ACTION,
    UPDATE_NOW_ACTION,
    consume_actions,
)
from modelglot.cli.desktop_links import open_in_file_manager
from modelglot.cli.desktop_notifications import (
    DesktopNotification,
    DesktopNotificationAction,
    NotificationLevel,
    create_desktop_notifier,
)
from modelglot.cli.desktop_tray_icon import (
    TRANSIENT_STATES as _TRANSIENT_TRAY_STATES,
)
from modelglot.cli.desktop_tray_icon import (
    TrayIconState,
    render_tray_icon,
    state_color,
    status_indicator,
)
from modelglot.cli.windows_desktop_menu import (
    MenuIcon,
    MenuIconSpec,
    apply_menu_icons,
    menu_icon_size,
    supports_menu_icons,
)
from modelglot.cli.windows_desktop_theme import (
    enable_system_theme_menu,
    flush_menu_themes,
)
from modelglot.config.loader import get_settings
from modelglot.config.paths import MODELGLOT_LOGS_DIRNAME, config_dir_path
from modelglot.config.server_urls import local_admin_url
from modelglot.core.version import package_version
from modelglot.updater.check import (
    UpdateCheckResult,
    UpdateStatus,
    check_for_updates,
)
from modelglot.updater.desktop import confirm_update, launch_update

_PULSE_INTERVAL_SECONDS = 0.5
_ACTION_POLL_INTERVAL_SECONDS = 0.25
_MENU_GLYPHS: dict[str, str] = {
    "brand": "◆",
    "open_admin": "⌂",
    "check_status": "⟳",
    "restart": "⇄",
    "check_updates": "↓",
    "open_logs": "≡",
    "quit": "⏻",
}
_MENU_ICON_COLOR = "#ffffff"
_MENU_ICON_DIM_COLOR = "#a6a6a6"


class _MacOSOperationQueue(Protocol):
    def addOperationWithBlock_(self, operation: Callable[[], None]) -> None: ...


class _MacOSOperationQueueFactory(Protocol):
    def mainQueue(self) -> _MacOSOperationQueue: ...


class _AppKit(Protocol):
    NSOperationQueue: _MacOSOperationQueueFactory


def _noop_action(_icon: Icon, _item: MenuItem) -> None:
    return None


@cache
def _use_menu_icons() -> bool:
    """Return whether the native menu draws the branded icons itself."""

    return supports_menu_icons()


def _menu_text(key: str, text: str) -> str:
    """Return the label of one menu entry, with its glyph when needed."""

    if _use_menu_icons():
        return text
    return f"{_MENU_GLYPHS[key]} {text}"


def _status_text(indicator: str, message: str) -> str:
    """Return the status row, with its colored indicator when needed."""

    if _use_menu_icons():
        return message
    return f"{indicator} {message}"


def _menu_icon_specs(state: TrayIconState) -> tuple[MenuIconSpec, ...]:
    """Return the icon rendered next to every tray menu entry."""

    return (
        MenuIconSpec(
            "ModelGlot",
            MenuIcon(glyph=_MENU_GLYPHS["brand"], color=_MENU_ICON_DIM_COLOR),
        ),
        MenuIconSpec("Server", MenuIcon(color=state_color(state), filled=True)),
        MenuIconSpec("Open Admin", MenuIcon(glyph=_MENU_GLYPHS["open_admin"])),
        MenuIconSpec(
            "Check Server Status", MenuIcon(glyph=_MENU_GLYPHS["check_status"])
        ),
        MenuIconSpec("Restart", MenuIcon(glyph=_MENU_GLYPHS["restart"])),
        MenuIconSpec(
            "Check for Updates", MenuIcon(glyph=_MENU_GLYPHS["check_updates"])
        ),
        MenuIconSpec("Open Logs", MenuIcon(glyph=_MENU_GLYPHS["open_logs"])),
        MenuIconSpec("Quit", MenuIcon(glyph=_MENU_GLYPHS["quit"])),
    )


class PystrayDesktopTray:
    """Render desktop lifecycle actions through the native status area."""

    def __init__(self, controller: DesktopController) -> None:
        self._controller = controller
        self._update_lock = threading.RLock()
        self._update_check_active = False
        self._update_check_enabled = True
        self._update_check_completed = False
        self._update_available = False
        self._update_status_label = ""
        self._server_status_label = _server_status_text(controller.status)
        self._tray_state = _tray_icon_state(controller.status)
        self._pulse_phase = False
        self._closed = False
        self._restart_active = False
        self._update_result: UpdateCheckResult | None = None
        self._update_thread: threading.Thread | None = None
        self._restart_thread: threading.Thread | None = None
        self._status_thread: threading.Thread | None = None
        self._action_thread: threading.Thread | None = None

        def brand_text(_item: MenuItem) -> str:
            return _brand_label()

        def server_status_text(_item: MenuItem) -> str:
            return self._server_status_label

        def update_status_text(_item: MenuItem) -> str:
            return self._update_status_label

        def update_status_visible(_item: MenuItem) -> bool:
            return self._update_check_completed or self._update_check_active

        def restart_text(_item: MenuItem) -> str:
            label = "Restarting Server…" if self._restart_active else "Restart Server"
            return _menu_text("restart", label)

        def update_check_enabled(_item: MenuItem) -> bool:
            return self._update_check_enabled

        def restart_enabled(_item: MenuItem) -> bool:
            return not self._restart_active

        self._brand_item = MenuItem(
            brand_text,
            _noop_action,
            enabled=False,
        )
        self._server_status_item = MenuItem(
            server_status_text,
            _noop_action,
            enabled=True,
        )
        self._update_check_item = MenuItem(
            _menu_text("check_updates", "Check for Updates"),
            self._check_updates,
            enabled=update_check_enabled,
        )
        self._update_status_item = MenuItem(
            update_status_text,
            _noop_action,
            enabled=False,
            visible=update_status_visible,
        )
        self._restart_item = MenuItem(
            restart_text,
            self._restart_server,
            enabled=restart_enabled,
        )
        self._icon: Icon = Icon(
            "modelglot",
            _create_icon(self._tray_state),
            "ModelGlot",
            self._build_menu(),
        )
        self._update_native_menu: Callable[[], None] = self._icon.update_menu
        self._icon.update_menu = self._update_menu_and_icons
        self._notifier = create_desktop_notifier(self._icon)

    def _build_menu(self) -> Menu:
        return Menu(
            self._brand_item,
            self._server_status_item,
            Menu.SEPARATOR,
            MenuItem(
                _menu_text("open_admin", "Open Admin"), self._open_admin, default=True
            ),
            Menu.SEPARATOR,
            MenuItem(
                _menu_text("check_status", "Check Server Status"),
                self._check_status,
            ),
            self._restart_item,
            Menu.SEPARATOR,
            self._update_check_item,
            self._update_status_item,
            Menu.SEPARATOR,
            MenuItem(_menu_text("open_logs", "Open Logs"), self._open_logs),
            Menu.SEPARATOR,
            MenuItem(_menu_text("quit", "Quit"), self._quit),
        )

    def run(self, setup: Callable[[], None]) -> None:
        with self._update_lock:
            self._server_status_label = (
                f"{status_indicator(TrayIconState.STARTING)} Server starting…"
            )
            self._tray_state = TrayIconState.STARTING
        self._refresh_icon()

        def ready(icon: Icon) -> None:
            self._apply_native_menu_theme(icon)
            self._apply_menu_icons()
            icon.visible = True
            setup()
            self._report_last_update()
            self._start_status_watcher()
            self._start_action_watcher()

        self._icon.run(setup=ready)

    def _apply_native_menu_theme(self, icon: Icon) -> None:
        """Let the native tray menu follow the system light or dark theme."""

        handle = _tray_menu_handle(icon)
        if handle is None:
            logger.warning("Could not resolve the native ModelGlot tray menu window")
            return
        try:
            applied = enable_system_theme_menu(handle)
        except Exception:
            logger.exception(
                "Could not apply the system theme to the ModelGlot tray menu"
            )
            return
        if not applied:
            logger.debug(
                "The ModelGlot tray menu could not follow the system light or dark theme"
            )

    def _report_last_update(self) -> None:
        """Surface the summary written by modelglot-update, then consume it."""

        summary_path = config_dir_path() / "logs" / "last-update.json"
        try:
            parsed: object = json.loads(summary_path.read_text(encoding="utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError("update summary is not an object")
            payload = cast(dict[str, object], parsed)
            core = str(payload.get("core", ""))
            components = str(payload.get("components", ""))
        except OSError, ValueError:
            return
        version = _display_version(package_version())
        if core == "ok" and components == "ok":
            self._notify(
                f"Updated to {version} — all components current.",
            )
        elif core == "ok":
            self._notify(
                f"Updated to {version}, but an optional component update failed. "
                "Run modelglot-optimizers update --json for details.",
                level=NotificationLevel.WARNING,
            )
        else:
            self._notify(
                "The last ModelGlot update did not finish. "
                "Run modelglot-update from a terminal for details.",
                level=NotificationLevel.ERROR,
            )
        try:
            summary_path.unlink()
        except OSError:
            logger.warning("Could not consume the ModelGlot update summary")

    def stop(self) -> None:
        with self._update_lock:
            if self._closed:
                return
            self._closed = True
        self._icon.stop()
        self._notifier.close()

    def _start_status_watcher(self) -> None:
        with self._update_lock:
            if self._closed or self._status_thread is not None:
                return
            thread = threading.Thread(
                target=self._watch_server_status,
                name="modelglot-server-status",
                daemon=True,
            )
            self._status_thread = thread
        try:
            thread.start()
        except RuntimeError as exc:
            logger.error("Could not start the ModelGlot server status watcher: {}", exc)
            with self._update_lock:
                self._status_thread = None

    def _start_action_watcher(self) -> None:
        with self._update_lock:
            if self._closed or self._action_thread is not None:
                return
            thread = threading.Thread(
                target=self._watch_desktop_actions,
                name="modelglot-desktop-actions",
                daemon=True,
            )
            self._action_thread = thread
        try:
            thread.start()
        except RuntimeError as exc:
            logger.error(
                "Could not start the ModelGlot desktop action watcher: {}", exc
            )
            with self._update_lock:
                self._action_thread = None

    def _watch_desktop_actions(self) -> None:
        while True:
            with self._update_lock:
                if self._closed:
                    return
            try:
                actions = consume_actions()
            except OSError:
                logger.warning("Could not read the queued ModelGlot desktop actions")
                actions: list[str] = []
            for action in actions:
                self._handle_desktop_action(action)
            time.sleep(_ACTION_POLL_INTERVAL_SECONDS)

    def _handle_desktop_action(self, action: str) -> None:
        if action == UPDATE_NOW_ACTION:
            self._install_pending_update()
            return
        if action == LATER_ACTION:
            logger.info("The ModelGlot update offer was deferred")
            return
        if action == OPEN_LOGS_ACTION:
            self._open_logs(self._icon, self._server_status_item)
            return
        logger.warning("Ignored an unknown ModelGlot desktop action: {}", action)

    def _watch_server_status(self) -> None:
        while True:
            with self._update_lock:
                if self._closed:
                    return
            self._sync_server_status()
            time.sleep(0.25)

    def _sync_server_status(self) -> None:
        with self._update_lock:
            if self._closed or self._restart_active:
                return
        label = _server_status_text(self._controller.status)
        state = _tray_icon_state(self._controller.status)
        pulse = _pulse_phase(state)
        with self._update_lock:
            if self._closed or self._restart_active:
                return
            menu_changed = self._server_status_label != label
            icon_changed = self._tray_state != state or self._pulse_phase != pulse
            self._server_status_label = label
            self._tray_state = state
            self._pulse_phase = pulse
        if menu_changed:
            self._refresh_menu()
        if icon_changed:
            self._refresh_icon()

    def _open_admin(self, _icon: Icon, _item: MenuItem) -> None:
        self._controller.open_admin()
        self._notify(
            "Opening the ModelGlot Admin UI…",
            level=NotificationLevel.INFO,
        )

    def _open_logs(self, _icon: Icon, _item: MenuItem) -> None:
        logs_path = config_dir_path() / MODELGLOT_LOGS_DIRNAME
        try:
            logs_path.mkdir(parents=True, exist_ok=True)
            open_in_file_manager(logs_path)
        except OSError:
            logger.exception("Could not open the ModelGlot logs folder")
            self._notify(
                "Could not open the ModelGlot logs folder.",
                level=NotificationLevel.ERROR,
            )
            return
        self._notify(
            "Opening the ModelGlot logs folder…",
            level=NotificationLevel.INFO,
        )

    def _check_status(self, _icon: Icon, _item: MenuItem) -> None:
        status = self._controller.status
        self._set_server_status(_server_status_text(status))
        level = {
            ServerStatus.RUNNING: NotificationLevel.SUCCESS,
            ServerStatus.STOPPED: NotificationLevel.WARNING,
        }.get(status, NotificationLevel.INFO)
        self._notify(_server_status_message(status, _admin_url()), level=level)

    def _check_updates(self, _icon: Icon, _item: MenuItem) -> None:
        with self._update_lock:
            if self._closed or self._update_check_active:
                return
            known = self._update_result
        if known is not None and known.status is UpdateStatus.AVAILABLE:
            self._offer_update(known)
            return
        with self._update_lock:
            if self._closed:
                return
            self._update_check_active = True
            self._update_check_enabled = False
            self._update_status_label = "Checking for updates…"
        self._refresh_menu()
        thread = threading.Thread(
            target=self._run_update_check,
            name="modelglot-update-check",
            daemon=True,
        )
        start_error: RuntimeError | None = None
        with self._update_lock:
            if self._closed:
                self._update_check_active = False
                self._update_check_enabled = True
                return
            self._update_thread = thread
            try:
                thread.start()
            except RuntimeError as exc:
                start_error = exc
        if start_error is not None:
            logger.error("Could not start the ModelGlot update check: {}", start_error)
            self._update_thread = None
            self._finish_update_check(
                UpdateCheckResult(
                    status=UpdateStatus.FAILED,
                    message="Could not check for ModelGlot updates. Please retry.",
                    detail=str(start_error),
                )
            )

    def _run_update_check(self) -> None:
        try:
            result = check_for_updates()
        except Exception as exc:
            logger.exception("Unexpected ModelGlot update check failure")
            result = UpdateCheckResult(
                status=UpdateStatus.FAILED,
                message="Could not check for ModelGlot updates. Please retry.",
                detail=str(exc),
            )
        self._finish_update_check(result)

    def _finish_update_check(self, result: UpdateCheckResult) -> None:
        offer_update = result.status is UpdateStatus.AVAILABLE
        with self._update_lock:
            self._update_check_active = False
            self._update_check_enabled = True
            self._update_check_completed = True
            icon_changed = self._update_available != offer_update
            self._update_available = offer_update
            self._update_result = result if offer_update else None
            if self._closed:
                return
            self._update_status_label = _update_status_text(result)
        self._refresh_menu()
        if icon_changed:
            self._refresh_icon()
        if result.status is UpdateStatus.FAILED:
            logger.error(
                "ModelGlot update check failed: {}",
                result.detail or result.message,
            )
            self._notify(
                "Update check failed — retry from the tray menu.",
                level=NotificationLevel.ERROR,
            )
            return
        if offer_update:
            self._announce_update_offer(result)
            return
        level = {
            UpdateStatus.UP_TO_DATE: NotificationLevel.SUCCESS,
            UpdateStatus.LOCAL_NEWER: NotificationLevel.WARNING,
        }[result.status]
        self._notify(result.message, level=level)

    def _announce_update_offer(self, result: UpdateCheckResult) -> None:
        """Offer an available release through native action buttons."""

        latest = result.latest
        actions: tuple[DesktopNotificationAction, ...] = ()
        if self._notifier.supports_actions:
            actions = (
                DesktopNotificationAction(UPDATE_NOW_ACTION, "Update now"),
                DesktopNotificationAction(LATER_ACTION, "Later"),
            )
        message = f"ModelGlot {latest} available." if latest else result.message
        self._notify(message, level=NotificationLevel.INFO, actions=actions)
        if actions:
            return
        self._offer_update(result)

    def _install_pending_update(self) -> None:
        """Install the offered release after the user asked for it."""

        with self._update_lock:
            if self._closed:
                return
            result = self._update_result
        if result is None or result.status is not UpdateStatus.AVAILABLE:
            self._check_updates(self._icon, self._update_check_item)
            return
        self._install_update(result)

    def _offer_update(self, result: UpdateCheckResult) -> None:
        with self._update_lock:
            if self._closed:
                return
        latest = result.latest
        if latest is None:
            logger.error("ModelGlot update result has no release to install")
            self._finish_update_offer()
            self._notify(
                "Could not start the ModelGlot update. Run modelglot-update from a terminal.",
                level=NotificationLevel.ERROR,
            )
            return
        try:
            confirmed = confirm_update(latest)
        except Exception:
            logger.exception("Could not display the ModelGlot update confirmation")
            self._finish_update_offer()
            self._notify(
                "Could not display the update confirmation. Please retry.",
                level=NotificationLevel.ERROR,
            )
            return
        if not confirmed:
            self._finish_update_offer()
            return
        self._install_update(result)

    def _install_update(self, result: UpdateCheckResult) -> None:
        with self._update_lock:
            if self._closed:
                return
            latest = result.latest
        if latest is None:
            logger.error("ModelGlot update result has no release to install")
            self._finish_update_offer()
            self._notify(
                "Could not start the ModelGlot update. Run modelglot-update from a terminal.",
                level=NotificationLevel.ERROR,
            )
            return
        with self._update_lock:
            if self._closed:
                return
            self._update_status_label = f"Installing {latest}…"
            self._update_available = False
            self._update_result = None
            self._update_check_active = True
            self._update_check_enabled = False
        self._refresh_menu()
        self._refresh_icon()
        try:
            log_path = launch_update(latest, config_dir_path() / "logs")
        except Exception:
            logger.exception("Could not launch the ModelGlot update installer")
            with self._update_lock:
                if not self._closed:
                    self._update_status_label = _update_status_text(result)
                    self._update_available = True
                    self._update_result = result
            self._finish_update_offer()
            self._notify(
                "Could not start the ModelGlot update. Run modelglot-update from a terminal.",
                level=NotificationLevel.ERROR,
            )
            return
        logger.info("ModelGlot desktop updater started; output: {}", log_path)
        self._notify(
            f"Installing ModelGlot {latest}. ModelGlot will close and reopen when it finishes.",
            level=NotificationLevel.INFO,
        )
        self._controller.quit()

    def _finish_update_offer(self) -> None:
        with self._update_lock:
            self._update_check_active = False
            self._update_check_enabled = True
            if self._closed:
                return
        self._refresh_menu()

    def _notify(
        self,
        message: str,
        *,
        level: NotificationLevel = NotificationLevel.INFO,
        actions: tuple[DesktopNotificationAction, ...] = (),
    ) -> None:
        with self._update_lock:
            if self._closed:
                return
        try:
            self._notifier.notify(
                DesktopNotification(
                    title="ModelGlot",
                    message=message,
                    level=level,
                    actions=actions,
                )
            )
        except Exception:
            logger.exception("Could not display the ModelGlot desktop notification")

    def _set_server_status(self, label: str) -> None:
        with self._update_lock:
            if self._closed:
                return
            self._server_status_label = label
        self._refresh_menu()

    def _refresh_menu(self) -> None:
        with self._update_lock:
            if self._closed:
                return
        try:
            if sys.platform == "darwin":
                appkit = cast(_AppKit, importlib.import_module("AppKit"))
                appkit.NSOperationQueue.mainQueue().addOperationWithBlock_(
                    self._update_menu_on_main_thread
                )
            else:
                self._icon.update_menu()
        except Exception:
            logger.exception("Could not refresh the ModelGlot tray menu")

    def _update_menu_and_icons(self) -> None:
        """Reapply the bitmaps after pystray recreates the native menu."""

        self._update_native_menu()
        flush_menu_themes()
        self._apply_menu_icons()

    def _apply_menu_icons(self) -> None:
        """Render the colored status LED and the branded menu glyphs."""

        if not _use_menu_icons():
            return
        with self._update_lock:
            state = self._tray_state
        try:
            handle = _tray_menu_handle(self._icon)
            size = menu_icon_size(handle or 0)
            apply_menu_icons(self._icon, _menu_icon_specs(state), size)
        except Exception:
            logger.exception("Could not render the ModelGlot tray menu icons")

    def _update_menu_on_main_thread(self) -> None:
        with self._update_lock:
            if self._closed:
                return
        try:
            self._icon.update_menu()
        except Exception:
            logger.exception("Could not refresh the ModelGlot tray menu")

    def _refresh_icon(self) -> None:
        with self._update_lock:
            if self._closed:
                return
            state = self._tray_state
            pulse = self._pulse_phase
            update_available = self._update_available
        try:
            image = render_tray_icon(
                state,
                pulse=pulse,
                update_available=update_available,
            )
        except Exception:
            logger.exception("Could not render the ModelGlot tray icon")
            return
        self._apply_icon_image(image)

    def _apply_icon_image(self, image: Image.Image) -> None:
        try:
            if sys.platform == "darwin":
                appkit = cast(_AppKit, importlib.import_module("AppKit"))
                appkit.NSOperationQueue.mainQueue().addOperationWithBlock_(
                    lambda: self._set_icon_image(image)
                )
            else:
                self._set_icon_image(image)
        except Exception:
            logger.exception("Could not refresh the ModelGlot tray icon")

    def _set_icon_image(self, image: Image.Image) -> None:
        with self._update_lock:
            if self._closed:
                return
        try:
            self._icon.icon = image
        except Exception:
            logger.exception("Could not apply the ModelGlot tray icon")

    def _restart_server(self, _icon: Icon, _item: MenuItem) -> None:
        with self._update_lock:
            if self._closed or self._restart_active:
                return
            self._restart_active = True
            self._tray_state = TrayIconState.RESTARTING
            self._pulse_phase = _pulse_phase(TrayIconState.RESTARTING)
        self._set_server_status(
            f"{status_indicator(TrayIconState.RESTARTING)} Server restarting…"
        )
        self._refresh_icon()
        self._notify(
            "Restarting the ModelGlot server…",
            level=NotificationLevel.INFO,
        )
        try:
            self._controller.restart_server()
        except Exception:
            logger.exception("Could not restart the ModelGlot server")
            self._finish_restart(
                f"{status_indicator(TrayIconState.STOPPED)} Server stopped",
                "Restart failed — open logs for details.",
                NotificationLevel.ERROR,
                actions=(DesktopNotificationAction(OPEN_LOGS_ACTION, "Open Logs"),),
            )
            return
        thread = threading.Thread(
            target=self._wait_for_restart,
            name="modelglot-restart-status",
            daemon=True,
        )
        with self._update_lock:
            self._restart_thread = thread
        try:
            thread.start()
        except RuntimeError as exc:
            logger.error("Could not start the ModelGlot restart watcher: {}", exc)
            self._finish_restart(
                f"{status_indicator(TrayIconState.STOPPED)} Server stopped",
                "Restart failed — open logs for details.",
                NotificationLevel.ERROR,
                actions=(DesktopNotificationAction(OPEN_LOGS_ACTION, "Open Logs"),),
            )

    def _finish_restart(
        self,
        status_label: str,
        message: str,
        level: NotificationLevel,
        *,
        actions: tuple[DesktopNotificationAction, ...] = (),
    ) -> None:
        with self._update_lock:
            if self._closed:
                return
            self._restart_active = False
            self._server_status_label = status_label
            self._tray_state = _tray_icon_state(self._controller.status)
            self._pulse_phase = _pulse_phase(self._tray_state)
        self._refresh_menu()
        self._refresh_icon()
        self._notify(message, level=level, actions=actions)

    def _wait_for_restart(self) -> None:
        deadline = time.monotonic() + 60.0
        while time.monotonic() < deadline:
            with self._update_lock:
                if self._closed:
                    return
            status = self._controller.status
            if status is ServerStatus.RUNNING:
                self._finish_restart(
                    _server_status_text(status),
                    f"Server restarted{_restart_suffix()}.",
                    NotificationLevel.SUCCESS,
                )
                return
            if status is ServerStatus.STOPPED:
                self._finish_restart(
                    _server_status_text(status),
                    "The ModelGlot server stopped during the restart.",
                    NotificationLevel.ERROR,
                )
                return
            time.sleep(0.25)
        self._finish_restart(
            f"{status_indicator(TrayIconState.UNKNOWN)} Server status unknown",
            "The ModelGlot server did not restart in time.",
            NotificationLevel.WARNING,
        )

    def _quit(self, _icon: Icon, _item: MenuItem) -> None:
        self._controller.quit()


def _brand_label() -> str:
    """Return the compact brand row shown at the top of the tray menu."""

    return _menu_text("brand", f"ModelGlot v{_display_version(package_version())}")


def _display_version(version: str) -> str:
    """Return a compact version label without local build metadata."""

    release = version.split("+", 1)[0]
    if ".dev" in release:
        return f"{release.split('.dev', 1)[0]} (dev)"
    return release


def _update_status_text(result: UpdateCheckResult) -> str:
    installed = result.installed or "unknown"
    if result.status is UpdateStatus.AVAILABLE:
        return f"Update available: {installed} → {result.latest}"
    if result.status is UpdateStatus.UP_TO_DATE:
        return f"Up to date: {installed}"
    if result.status is UpdateStatus.LOCAL_NEWER:
        return f"Installed version is newer: {installed}"
    return "Update check failed"


def _server_status_text(status: ServerStatus) -> str:
    indicator = status_indicator(_tray_icon_state(status))
    if status is ServerStatus.RUNNING:
        return _status_text(indicator, "Server running")
    if status is ServerStatus.STARTING:
        return _status_text(indicator, "Server starting…")
    if status is ServerStatus.STOPPING:
        return _status_text(indicator, "Server stopping…")
    if status is ServerStatus.STOPPED:
        return _status_text(indicator, "Server stopped")
    return _status_text(indicator, "Server status unknown")


def _server_status_message(status: ServerStatus, admin_url: str | None) -> str:
    if status is ServerStatus.RUNNING:
        if admin_url is None:
            return "Server running — the ModelGlot Admin UI is available."
        return f"Server running — Admin on {admin_url}"
    if status is ServerStatus.STARTING:
        return "The ModelGlot server is starting."
    if status is ServerStatus.STOPPING:
        return "The ModelGlot server is stopping."
    if status is ServerStatus.STOPPED:
        return "Server stopped — use Restart Server to bring it back."
    return "The ModelGlot server status is unknown."


def _tray_icon_state(status: ServerStatus) -> TrayIconState:
    if status is ServerStatus.RUNNING:
        return TrayIconState.RUNNING
    if status is ServerStatus.STARTING:
        return TrayIconState.STARTING
    if status is ServerStatus.STOPPING:
        return TrayIconState.STOPPING
    if status is ServerStatus.STOPPED:
        return TrayIconState.STOPPED
    return TrayIconState.UNKNOWN


def _pulse_phase(state: TrayIconState) -> bool:
    """Return the animation phase used by transient tray states."""

    if state not in _TRANSIENT_TRAY_STATES:
        return False
    return int(time.monotonic() / _PULSE_INTERVAL_SECONDS) % 2 == 1


def _admin_url() -> str | None:
    """Return the local Admin URL, or None when it cannot be resolved."""

    try:
        settings = get_settings()
    except Exception:
        logger.warning("Could not resolve the ModelGlot Admin URL", exc_info=True)
        return None
    return local_admin_url(settings)


def _restart_suffix() -> str:
    """Return the trailing Admin hint used after a successful restart."""

    url = _admin_url()
    if url is None:
        return ""
    return f" — back on {url}"


def _tray_menu_handle(icon: Icon) -> int | None:
    """Return the native window that owns the tray menu, when available."""

    for attribute in ("_menu_hwnd", "_hwnd"):
        value = getattr(icon, attribute, None)
        if isinstance(value, int) and value > 0:
            return value
    return None


def _create_icon(state: TrayIconState) -> Image.Image:
    """Load the branded artwork used by native desktop launchers."""

    return render_tray_icon(state)


def launch(*, auto_started: bool = False) -> None:
    """Launch the supported native tray adapter."""

    launch_desktop(PystrayDesktopTray, auto_started=auto_started)
