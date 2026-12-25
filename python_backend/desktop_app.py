"""Windows desktop entry point for the packaged AI Auditor application.

The packaged app runs the existing FastAPI backend locally and shows the
production Variant B interface in a native window (pywebview/WebView2,
with the WinForms backend as fallback inside pywebview). If the native
window cannot be created at all, it falls back to the default browser.
Keeping this entry point separate avoids changing the development
server workflow.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
import socket
import sys
import threading
import time
import traceback
import webbrowser

import uvicorn

# Изолированный воркер парсинга: тот же exe, отдельный режим без сервера.
if "--ai-auditor-parse-worker" in sys.argv:
    from auditor.parser_worker import worker_main

    raise SystemExit(worker_main(sys.argv[sys.argv.index("--ai-auditor-parse-worker") + 1]))

import main as backend_module
from main import app, get_user_data_dir


HOST = "127.0.0.1"
DEFAULT_PORT = 8010
APP_URL = f"http://{HOST}:{DEFAULT_PORT}/?variant=b"


def app_url_with_token() -> str:
    """URL UI с токеном сессии во фрагменте (не попадает в логи/Referer)."""
    token = getattr(backend_module, "SESSION_TOKEN", "")
    return f"{APP_URL}#token={token}" if token else APP_URL


class LoggerWriter:
    def __init__(self, level: int) -> None:
        self.level = level
        self.logger = logging.getLogger("desktop.stdout")

    def write(self, message: str) -> None:
        message = message.strip()
        if message:
            self.logger.log(self.level, message)

    def flush(self) -> None:
        pass


def configure_logging() -> None:
    log_dir = get_user_data_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=str(log_dir / "ai_auditor.log"),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    sys.stdout = LoggerWriter(logging.INFO)
    sys.stderr = LoggerWriter(logging.ERROR)



def is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.3)
        return sock.connect_ex((host, port)) == 0


def wait_until_ready(timeout_seconds: float = 15.0) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if is_port_open(HOST, DEFAULT_PORT):
            return True
        time.sleep(0.25)
    return False


def _open_native_window(url: str) -> bool:
    """Открыть UI в нативном окне pywebview. False = нужен фолбэк в браузер.

    Импорт pywebview ленивый: отсутствие GUI-библиотек (или их сбой в
    замороженном exe) не должно ломать запуск приложения.
    """
    try:
        import webview
    except Exception:
        logging.warning("pywebview недоступен, использую браузер")
        return False
    try:
        webview.create_window(
            title="AI Auditor",
            url=url,
            width=1280,
            height=800,
            min_size=(900, 600),
        )
        webview.start()
        return True
    except Exception:
        logging.exception("Не удалось открыть нативное окно, использую браузер")
        return False


def _open_ui(url: str) -> None:
    """Нативное окно, если не запретили env; иначе браузер."""
    if os.environ.get("AI_AUDITOR_OPEN_BROWSER") != "1" and _open_native_window(url):
        return
    webbrowser.open(url)


def main() -> None:
    configure_logging()
    os.environ.setdefault("AI_AUDITOR_DESKTOP", "1")
    startup_error_log = get_user_data_dir() / "logs" / "ai_auditor_startup_error.log"
    if startup_error_log.exists():
        startup_error_log.unlink()

    if is_port_open(HOST, DEFAULT_PORT):
        logging.info("AI Auditor is already running, opening existing instance")
        _open_ui(app_url_with_token())
        return

    config = uvicorn.Config(
        app,
        host=HOST,
        port=DEFAULT_PORT,
        log_level="info",
        access_log=False,
        log_config=None,
    )
    server = uvicorn.Server(config)
    server_thread = threading.Thread(target=server.run, name="backend", daemon=True)
    server_thread.start()

    try:
        if not wait_until_ready():
            logging.error("AI Auditor backend did not become available on %s", APP_URL)
            return
        _open_ui(app_url_with_token())
    finally:
        server.should_exit = True
        server_thread.join(timeout=10)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        error_log = get_user_data_dir() / "logs" / "ai_auditor_startup_error.log"
        error_log.parent.mkdir(parents=True, exist_ok=True)
        error_log.write_text(traceback.format_exc(), encoding="utf-8")
        raise
