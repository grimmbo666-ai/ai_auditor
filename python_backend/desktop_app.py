"""Windows desktop entry point for the packaged AI Auditor application.

The packaged app runs the existing FastAPI backend locally and opens the
production Variant B interface in the user's default browser. Keeping this
entry point separate avoids changing the development server workflow.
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


def open_browser_when_ready() -> None:
    for _ in range(60):
        if is_port_open(HOST, DEFAULT_PORT):
            webbrowser.open(app_url_with_token())
            return
        time.sleep(0.25)
    logging.error("AI Auditor backend did not become available on %s", APP_URL)


def main() -> None:
    configure_logging()
    os.environ.setdefault("AI_AUDITOR_DESKTOP", "1")
    startup_error_log = get_user_data_dir() / "logs" / "ai_auditor_startup_error.log"
    if startup_error_log.exists():
        startup_error_log.unlink()

    if is_port_open(HOST, DEFAULT_PORT):
        logging.info("AI Auditor is already running, opening existing instance")
        webbrowser.open(app_url_with_token())
        return

    threading.Thread(target=open_browser_when_ready, daemon=True).start()
    config = uvicorn.Config(
        app,
        host=HOST,
        port=DEFAULT_PORT,
        log_level="info",
        access_log=False,
        log_config=None,
    )
    uvicorn.Server(config).run()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        error_log = get_user_data_dir() / "logs" / "ai_auditor_startup_error.log"
        error_log.parent.mkdir(parents=True, exist_ok=True)
        error_log.write_text(traceback.format_exc(), encoding="utf-8")
        raise
