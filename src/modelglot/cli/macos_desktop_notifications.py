"""Native macOS UserNotifications backend for the ModelGlot desktop shell."""

import importlib
import threading
import uuid
from typing import Protocol, cast

from loguru import logger

from modelglot.cli.desktop_notifications import (
    DesktopIcon,
    DesktopNotification,
    PystrayDesktopNotifier,
    notification_title,
)

_AUTHORIZATION_TIMEOUT_SECONDS = 10.0
_AUTHORIZATION_NOT_DETERMINED = 0
_AUTHORIZATION_DENIED = 1
_AUTHORIZATION_OPTION_ALERT = 1


class _NotificationSettings(Protocol):
    @property
    def authorizationStatus(self) -> int: ...


class _NotificationCenter(Protocol):
    def notificationSettings(self) -> _NotificationSettings: ...

    def requestAuthorizationWithOptions_options_completionHandler_(
        self,
        options: int,
        options_: object,
        handler: object,
    ) -> None: ...

    def addNotificationRequest_withCompletionHandler_(
        self,
        request: object,
        handler: object,
    ) -> None: ...


class _MutableNotificationContent(Protocol):
    def init(self) -> _MutableNotificationContent: ...

    def setTitle_(self, title: str) -> None: ...

    def setMessage_(self, message: str) -> None: ...


class _NotificationContentFactory(Protocol):
    def alloc(self) -> _MutableNotificationContent: ...


class _NotificationRequestFactory(Protocol):
    def requestWithIdentifier_content_trigger_(
        self,
        identifier: str,
        content: object,
        trigger: object,
    ) -> object: ...


class _UserNotificationCenterClass(Protocol):
    def currentNotificationCenter(self) -> object: ...


class _UserNotificationsModule(Protocol):
    UNMutableNotificationContent: _NotificationContentFactory
    UNNotificationRequest: _NotificationRequestFactory
    UNUserNotificationCenter: _UserNotificationCenterClass


class MacOSDesktopNotifier:
    """Show branded macOS notifications through UNUserNotificationCenter."""

    def __init__(
        self,
        icon: DesktopIcon,
        *,
        center: object | None = None,
        module: object | None = None,
    ) -> None:
        self._fallback = PystrayDesktopNotifier(icon)
        self._lock = threading.Lock()
        self._authorized: bool | None = None
        self._module = cast(_UserNotificationsModule | None, module)
        self._center = cast(_NotificationCenter | None, center)
        if self._center is None:
            self._center = self._load_center()

    @property
    def supports_actions(self) -> bool:
        """Return whether native macOS action buttons can be rendered."""

        return False

    def notify(self, notification: DesktopNotification) -> None:
        center = self._center
        if center is None:
            self._fallback.notify(notification)
            return
        try:
            if not self._ensure_authorized(center):
                logger.warning(
                    "macOS notifications are not authorized for ModelGlot; "
                    "the request was skipped"
                )
                return
            self._add_request(center, notification)
        except Exception:
            logger.warning(
                "Could not display the native macOS notification; using the portable fallback",
                exc_info=True,
            )
            self._fallback.notify(notification)

    def close(self) -> None:
        return None

    def _load_center(self) -> _NotificationCenter | None:
        try:
            module = cast(
                _UserNotificationsModule,
                importlib.import_module("UserNotifications"),
            )
        except ImportError:
            logger.warning(
                "Native macOS notifications are unavailable; using the portable fallback"
            )
            return None
        self._module = module
        try:
            center = cast(
                _NotificationCenter,
                module.UNUserNotificationCenter.currentNotificationCenter(),
            )
        except Exception:
            logger.warning(
                "Native macOS notifications require the ModelGlot app bundle; "
                "using the portable fallback",
                exc_info=True,
            )
            return None
        return center

    def _ensure_authorized(self, center: _NotificationCenter) -> bool:
        with self._lock:
            if self._authorized is not None:
                return self._authorized
            status = self._authorization_status(center)
            if status == _AUTHORIZATION_DENIED:
                self._authorized = False
                return False
            if status == _AUTHORIZATION_NOT_DETERMINED:
                self._authorized = self._request_authorization(center)
                return self._authorized
            self._authorized = True
            return True

    def _authorization_status(self, center: _NotificationCenter) -> int:
        try:
            settings = center.notificationSettings()
            return settings.authorizationStatus
        except Exception:
            logger.warning(
                "Could not read the macOS notification authorization state",
                exc_info=True,
            )
            return _AUTHORIZATION_DENIED

    def _request_authorization(self, center: _NotificationCenter) -> bool:
        finished = threading.Event()
        outcome: list[bool] = []

        def handler(granted: bool, _error: object) -> None:
            outcome.append(granted)
            finished.set()

        try:
            center.requestAuthorizationWithOptions_options_completionHandler_(
                _AUTHORIZATION_OPTION_ALERT,
                None,
                handler,
            )
        except Exception:
            logger.warning(
                "Could not request the macOS notification authorization",
                exc_info=True,
            )
            return False
        if not finished.wait(_AUTHORIZATION_TIMEOUT_SECONDS):
            logger.warning("The macOS notification authorization did not complete")
            return False
        return bool(outcome and outcome[0])

    def _add_request(
        self,
        center: _NotificationCenter,
        notification: DesktopNotification,
    ) -> None:
        module = self._module
        if module is None:
            raise RuntimeError("The macOS notification framework is unavailable")
        content = module.UNMutableNotificationContent.alloc().init()
        content.setTitle_(notification_title(notification))
        content.setMessage_(notification.message)
        request = module.UNNotificationRequest.requestWithIdentifier_content_trigger_(
            str(uuid.uuid4()),
            content,
            None,
        )
        center.addNotificationRequest_withCompletionHandler_(request, None)
