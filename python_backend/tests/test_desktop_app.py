"""Тесты лаунчера desktop_app: нативное окно pywebview и фолбэк в браузер.

GUI не требуется: модуль webview подменяется фейком через sys.modules.
"""

import sys
import types

import desktop_app


class FakeWebview(types.ModuleType):
    def __init__(self, fail: bool = False) -> None:
        super().__init__("webview")
        self.fail = fail
        self.windows = []
        self.started = False

    def create_window(self, **kwargs):
        self.windows.append(kwargs)

    def start(self, **kwargs):
        self.started = True
        if self.fail:
            raise RuntimeError("no GUI available")


def test_native_window_success(monkeypatch):
    fake = FakeWebview()
    monkeypatch.setitem(sys.modules, "webview", fake)
    assert desktop_app._open_native_window("http://127.0.0.1:8010/?variant=b#token=t") is True
    assert fake.started
    assert fake.windows and fake.windows[0]["url"].endswith("#token=t")
    assert fake.windows[0]["title"] == "AI Auditor"


def test_native_window_failure_returns_false(monkeypatch):
    monkeypatch.setitem(sys.modules, "webview", FakeWebview(fail=True))
    assert desktop_app._open_native_window("http://example.invalid") is False


def test_native_window_missing_module_returns_false(monkeypatch):
    monkeypatch.setitem(sys.modules, "webview", None)
    assert desktop_app._open_native_window("http://example.invalid") is False


def test_open_ui_env_forces_browser(monkeypatch):
    fake = FakeWebview()
    monkeypatch.setitem(sys.modules, "webview", fake)
    monkeypatch.setenv("AI_AUDITOR_OPEN_BROWSER", "1")
    opened = []
    monkeypatch.setattr(desktop_app.webbrowser, "open", lambda url: opened.append(url))
    desktop_app._open_ui("http://127.0.0.1:8010/#token=t")
    assert opened == ["http://127.0.0.1:8010/#token=t"]
    assert not fake.windows


def test_open_ui_falls_back_to_browser(monkeypatch):
    monkeypatch.setitem(sys.modules, "webview", FakeWebview(fail=True))
    monkeypatch.delenv("AI_AUDITOR_OPEN_BROWSER", raising=False)
    opened = []
    monkeypatch.setattr(desktop_app.webbrowser, "open", lambda url: opened.append(url))
    desktop_app._open_ui("http://127.0.0.1:8010/#token=t")
    assert opened == ["http://127.0.0.1:8010/#token=t"]


def test_app_url_with_token_has_fragment():
    url = desktop_app.app_url_with_token()
    assert url.startswith(desktop_app.APP_URL + "#token=")
    assert len(url) > len(desktop_app.APP_URL) + 10
