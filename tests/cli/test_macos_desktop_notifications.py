"""Native macOS UserNotifications backend."""

from collections.abc import Callable

import pytest

from modelglot.cli import macos_desktop_notifications
from modelglot.cli.desktop_notifications import (
    DesktopIcon,
    DesktopNotification,
    NotificationLevel,
)
from modelglot.cli.macos_desktop_notifications import MacOSDesktopNotifier


class FakeContent:
    def __init__(self) -> None:
        self.title = ""
        self.message = ""

    def init(self) -> FakeContent:
        return self

    def setTitle_(self, title: str) -> None:
        self.title = title

    def setMessage_(self, message: str) -> None:
        self.message = message


class FakeContentFactory:
    def __init__(self) -> None:
        self.contents: list[FakeContent] = []

    def alloc(self) -> FakeContent:
        content = FakeContent()
        self.contents.append(content)
        return content


class FakeRequestFactory:
    def __init__(self) -> None:
        self.requests: list[tuple[str, object, object]] = []

    def requestWithIdentifier_content_trigger_(
        self, identifier: str, content: object, trigger: object
    ) -> str:
        self.requests.append((identifier, content, trigger))
        return identifier


class FakeUserNotifications:
    def __init__(self) -> None:
        self.content = FakeContentFactory()
        self.requests = FakeRequestFactory()
        self.UNMutableNotificationContent = self.content
        self.UNNotificationRequest = self.requests


class FakeSettings:
    def __init__(self, status: int) -> None:
        self.authorizationStatus = status


class FakeCenter:
    def __init__(
        self, status: int = 2, granted: bool = True, fail_add: bool = False
    ) -> None:
        self.status = status
        self.granted = granted
        self.fail_add = fail_add
        self.settings = FakeSettings(status)
        self.authorization_requests: list[int] = []
        self.added: list[object] = []

    def notificationSettings(self) -> FakeSettings:
        return self.settings

    def requestAuthorizationWithOptions_options_completionHandler_(
        self,
        options: int,
        _options: object,
        handler: Callable[[bool, object], None],
    ) -> None:
        self.authorization_requests.append(options)
        handler(self.granted, None)

    def addNotificationRequest_withCompletionHandler_(
        self, request: object, _handler: object
    ) -> None:
        if self.fail_add:
            raise RuntimeError("notification center unavailable")
        self.added.append(request)


class FakeIcon(DesktopIcon):
    def __init__(self) -> None:
        self.notifications: list[tuple[str, str]] = []

    def notify(self, message: str, title: str) -> None:
        self.notifications.append((message, title))


def test_native_notification_uses_the_authorized_center() -> None:
    icon = FakeIcon()
    center = FakeCenter(status=2)
    module = FakeUserNotifications()
    notifier = MacOSDesktopNotifier(icon, center=center, module=module)

    notifier.notify(
        DesktopNotification(
            title="ModelGlot",
            message="Server running.",
            level=NotificationLevel.SUCCESS,
        )
    )

    assert center.authorization_requests == []
    assert len(center.added) == 1
    content = module.content.contents[0]
    assert content.title == "ModelGlot — Success"
    assert content.message == "Server running."
    assert icon.notifications == []


def test_undetermined_authorization_is_requested_once() -> None:
    icon = FakeIcon()
    center = FakeCenter(status=0, granted=True)
    notifier = MacOSDesktopNotifier(icon, center=center, module=FakeUserNotifications())

    notifier.notify(
        DesktopNotification(title="ModelGlot", message="First notification.")
    )
    notifier.notify(
        DesktopNotification(title="ModelGlot", message="Second notification.")
    )

    assert center.authorization_requests == [1]
    assert len(center.added) == 2


def test_denied_authorization_skips_the_notification() -> None:
    icon = FakeIcon()
    center = FakeCenter(status=1)
    notifier = MacOSDesktopNotifier(icon, center=center, module=FakeUserNotifications())

    notifier.notify(DesktopNotification(title="ModelGlot", message="Server running."))

    assert center.added == []
    assert icon.notifications == []


def test_missing_native_backend_uses_the_portable_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    icon = FakeIcon()

    def missing(_name: str) -> object:
        raise ImportError("UserNotifications is unavailable")

    monkeypatch.setattr(macos_desktop_notifications.importlib, "import_module", missing)
    notifier = MacOSDesktopNotifier(icon)

    notifier.notify(DesktopNotification(title="ModelGlot", message="Server running."))

    assert icon.notifications == [("Server running.", "ModelGlot")]


def test_native_failure_uses_the_portable_fallback() -> None:
    icon = FakeIcon()
    center = FakeCenter(status=2, fail_add=True)
    notifier = MacOSDesktopNotifier(icon, center=center, module=FakeUserNotifications())

    notifier.notify(DesktopNotification(title="ModelGlot", message="Server running."))

    assert icon.notifications == [("Server running.", "ModelGlot")]


def test_macos_notifier_does_not_claim_action_support() -> None:
    notifier = MacOSDesktopNotifier(FakeIcon(), center=FakeCenter())

    assert notifier.supports_actions is False
