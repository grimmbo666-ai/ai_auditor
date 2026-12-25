from fastapi.staticfiles import StaticFiles
from fastapi import BackgroundTasks, FastAPI, Request, UploadFile, File, HTTPException, Form, Body
from fastapi.responses import FileResponse, StreamingResponse, Response, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
import uvicorn
import tempfile
import os
import sqlite3
from pathlib import Path
import json
import io
import sys
import zipfile
import re
import shutil
import subprocess
import secrets
import hmac
import traceback
import ssl
import urllib.error
import urllib.request
from html import escape
from typing import Dict, List

from auditor.parser import DocumentParseError, DocumentParser
from auditor.analyzer import AIAnalyzer
from auditor.gost_checker import check_compliance
from auditor.diff_checker import compare_documents
from auditor.report_generator import PDFReportGenerator
from auditor.templates_manager import templates_manager
from auditor.fixed_doc_generator import SmartFixedDocumentGenerator
from auditor.deliverables_generator import deliverables_generator, safe_filename
from auditor.licensing import verify_license
from auditor.data_protection import decrypt_text, encrypt_text

try:
    import certifi
except ImportError:
    certifi = None

def get_resource_dir() -> Path:
    """Return the directory that contains bundled/static backend resources."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def get_user_data_dir() -> Path:
    """Return a writable per-user directory for runtime data."""
    app_data = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if app_data:
        data_dir = Path(app_data) / "AI Auditor"
    else:
        data_dir = Path.home() / ".ai_auditor"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


BASE_DIR = get_resource_dir()
USER_DATA_DIR = get_user_data_dir()
PROJECT_ROOT = BASE_DIR.parent if BASE_DIR.name == "python_backend" else BASE_DIR
VERSION_PATH = PROJECT_ROOT / "version.json"
GITHUB_RELEASE_API_URL = "https://api.github.com/repos/grimmbo666-ai/ai_auditor_releases/releases?per_page=10"
GITHUB_RELEASE_URL = "https://github.com/grimmbo666-ai/ai_auditor_releases/releases/latest"
GITHUB_PREVIEW_RELEASE_URL = "https://github.com/grimmbo666-ai/ai_auditor_releases/releases/tag/v1.0.1-preview.3"
LICENSE_PATH = USER_DATA_DIR / "license.json"
LICENSE_PUBLIC_KEY_PATH = Path(os.environ.get("AI_AUDITOR_LICENSE_PUBLIC_KEY", str(PROJECT_ROOT / "licensing" / "issuer_public_key.pem")))


def get_app_version() -> Dict[str, str]:
    default_version = {
        "name": "AI Auditor",
        "version": "1.0.1-preview.3",
        "channel": "preview",
        "release_date": "2026-09-30",
        "ui": "Variant B",
    }
    if VERSION_PATH.exists():
        try:
            return {**default_version, **json.loads(VERSION_PATH.read_text(encoding="utf-8-sig"))}
        except Exception as exc:
            print(f"[VERSION] Failed to read {VERSION_PATH}: {exc}")
    return default_version


_PRERELEASE_RANKS = {"dev": 0, "alpha": 1, "a": 1, "beta": 2, "b": 2, "preview": 3, "pre": 3, "rc": 4}
_STABLE_RANK = 5


def version_key(value: str) -> tuple:
    """Sortable key that understands pre-release suffixes.

    1.0.1-preview.2 < 1.0.1-preview.3 < 1.0.1-rc.1 < 1.0.1
    """
    match = re.match(r"\s*v?(\d+(?:\.\d+)*)(?:[-+.]?([A-Za-z]+)[.-]?(\d*))?", value or "")
    if not match:
        return ((0, 0, 0), _STABLE_RANK, 0)
    numbers = [int(part) for part in match.group(1).split(".")][:3]
    numbers += [0] * (3 - len(numbers))
    label = (match.group(2) or "").lower()
    if not label:
        return (tuple(numbers), _STABLE_RANK, 0)
    rank = _PRERELEASE_RANKS.get(label, 3)
    return (tuple(numbers), rank, int(match.group(3) or 0))


def remove_files(*paths) -> None:
    """Best-effort removal of temporary files."""
    for path in paths:
        if path and os.path.exists(path):
            try:
                os.unlink(path)
            except OSError as exc:
                print(f"[CLEANUP] Failed to remove {path}: {exc}")


def get_ollama_status() -> Dict[str, object]:
    """Статус опционального локального Ollama (основной анализ без него работает)."""
    base_url = os.environ.get("AI_AUDITOR_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    try:
        request = urllib.request.Request(
            f"{base_url}/api/tags",
            headers={"User-Agent": "AI-Auditor-Diagnostics"},
        )
        with urllib.request.urlopen(request, timeout=1.5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = [
            model.get("name")
            for model in payload.get("models", [])
            if isinstance(model, dict) and model.get("name")
        ]
        return {"available": True, "url": base_url, "models": models}
    except Exception as exc:
        return {
            "available": False,
            "url": base_url,
            "models": [],
            "error": str(exc),
            "hint": "Локальная LLM необязательна: основной анализ работает без Ollama.",
        }


def get_ocr_status() -> Dict[str, object]:
    configured = os.environ.get("AI_AUDITOR_TESSERACT_PATH")
    candidates = [configured] if configured else []
    discovered = shutil.which("tesseract")
    if discovered:
        candidates.append(discovered)
    candidates.extend([
        str(Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Tesseract-OCR" / "tesseract.exe"),
        str(Path(os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")) / "Tesseract-OCR" / "tesseract.exe"),
    ])
    path = next((item for item in candidates if item and Path(item).is_file()), "")
    requested_language = os.environ.get("AI_AUDITOR_OCR_LANG", "rus+eng")
    installed_languages: List[str] = []
    if path:
        try:
            result = subprocess.run([path, "--list-langs"], capture_output=True, text=True, timeout=5, check=False)
            if result.returncode == 0:
                installed_languages = [line.strip() for line in result.stdout.splitlines()[1:] if line.strip()]
        except (OSError, subprocess.SubprocessError):
            pass
    requested_languages = [language.strip() for language in requested_language.split("+") if language.strip()]
    missing_languages = [language for language in requested_languages if language not in installed_languages]
    return {
        "available": bool(path),
        "engine": "tesseract" if path else "none",
        "path": Path(path).name if path else "",
        "language": requested_language,
        "installed_languages": installed_languages,
        "missing_languages": missing_languages,
        "max_pages": int(os.environ.get("AI_AUDITOR_OCR_MAX_PAGES", "20")),
    }


def get_license_status() -> Dict[str, object]:
    if not LICENSE_PUBLIC_KEY_PATH.is_file():
        return {"configured": False, "licensed": False, "status": "not_configured", "message": "Лицензирование пока не настроено издателем."}
    if not LICENSE_PATH.is_file():
        return {"configured": True, "licensed": False, "status": "unlicensed", "message": "Лицензия не установлена."}
    try:
        payload = verify_license(json.loads(LICENSE_PATH.read_text(encoding="utf-8")), LICENSE_PUBLIC_KEY_PATH)
        return {
            "configured": True,
            "licensed": True,
            "status": "valid",
            "license_id": payload["license_id"],
            "customer": payload["customer"],
            "expires_at": payload.get("expires_at"),
            "edition": payload.get("edition", "commercial"),
        }
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {"configured": True, "licensed": False, "status": "invalid", "message": str(exc)}


def fetch_latest_github_release(allow_prerelease: bool = False) -> Dict:
    request = urllib.request.Request(
        GITHUB_RELEASE_API_URL,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "AI-Auditor-Update-Check"},
    )
    ssl_context = ssl.create_default_context(cafile=certifi.where()) if certifi else ssl.create_default_context()
    with urllib.request.urlopen(request, timeout=8, context=ssl_context) as response:
        releases = json.loads(response.read().decode("utf-8"))

    if not isinstance(releases, list):
        raise ValueError("GitHub releases response is not a list")

    release = select_stable_release(releases, allow_prerelease=allow_prerelease)
    if not release:
        raise ValueError("No published GitHub releases found")
    return release


def select_stable_release(releases: List[Dict], allow_prerelease: bool = False) -> Dict | None:
    if allow_prerelease:
        return next((item for item in releases if not item.get("draft")), None)
    return next((item for item in releases if not item.get("draft") and not item.get("prerelease")), None)


MAX_JSON_FORM_CHARS = 2_000_000


def parse_json_form(value: str, default: Dict | None = None, max_chars: int = MAX_JSON_FORM_CHARS) -> Dict:
    if not value:
        return default or {}
    if len(value) > max_chars:
        raise HTTPException(status_code=413, detail="Поле формы превышает допустимый размер.")
    parsed = json.loads(value.lstrip("\ufeff"))
    if not isinstance(parsed, dict):
        raise HTTPException(status_code=422, detail="Ожидался JSON-объект в поле формы.")
    return parsed


def parse_json_list_form(value: str, max_chars: int = MAX_JSON_FORM_CHARS) -> List:
    if not value:
        return []
    if len(value) > max_chars:
        raise HTTPException(status_code=413, detail="Поле формы превышает допустимый размер.")
    parsed = json.loads(value.lstrip("\ufeff"))
    if not isinstance(parsed, list):
        raise HTTPException(status_code=422, detail="Ожидался JSON-массив в поле формы.")
    return parsed


def document_parse_http_error(exc: DocumentParseError) -> HTTPException:
    return HTTPException(
        status_code=422,
        detail={
            "code": exc.code,
            "message": str(exc),
        },
    )


def server_error(exc: Exception, context: str = "API") -> HTTPException:
    """Единый ответ 500: детали — только в локальный журнал, не пользователю."""
    print(f"[ERROR] {context}: {exc}")
    traceback.print_exc()
    return HTTPException(
        status_code=500,
        detail="Внутренняя ошибка сервера. Подробности записаны в локальный журнал приложения.",
    )


MAX_UPLOAD_BYTES = 25 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 1024 * 1024
ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".docx", ".txt"}


def validate_upload_signature(path: str, suffix: str) -> None:
    """Reject files whose content does not match the declared extension (400, not 500)."""
    with open(path, "rb") as fh:
        head = fh.read(8192)
    if suffix == ".docx" and not head.startswith(b"PK\x03\x04"):
        raise HTTPException(status_code=400, detail="Файл с расширением .docx не является валидным DOCX-документом (ожидается ZIP-архив). Пересохраните документ в Word или загрузите настоящий .docx.")
    if suffix == ".pdf" and not head.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Файл с расширением .pdf не является валидным PDF-документом.")
    if suffix == ".txt":
        if b"\x00" in head:
            raise HTTPException(status_code=400, detail="Файл с расширением .txt содержит бинарные данные.")
        try:
            head.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                head.decode("cp1251")
            except UnicodeDecodeError as exc:
                raise HTTPException(status_code=400, detail="Не удалось прочитать текстовый файл ни в UTF-8, ни в Windows-1251.") from exc


async def save_upload_to_temp(file: UploadFile) -> str:
    filename = file.filename or "document.txt"
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_UPLOAD_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_UPLOAD_EXTENSIONS))
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {suffix or 'none'}. Allowed: {allowed}")

    tmp_path = None
    total_size = 0
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp_path = tmp.name
            while chunk := await file.read(UPLOAD_CHUNK_BYTES):
                total_size += len(chunk)
                if total_size > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="File is too large. Maximum size is 25 MB.")
                tmp.write(chunk)
        validate_upload_signature(tmp_path, suffix)
        return tmp_path
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


_ENABLE_DOCS = os.environ.get("AI_AUDITOR_ENABLE_DOCS") == "1"
app = FastAPI(
    title="AI Auditor API",
    version=get_app_version().get("version", "1.0.0"),
    docs_url="/docs" if _ENABLE_DOCS else None,
    redoc_url="/redoc" if _ENABLE_DOCS else None,
    openapi_url="/openapi.json" if _ENABLE_DOCS else None,
)

# Монтируем статику
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


LOCAL_ORIGINS = [
    "http://127.0.0.1:8010",
    "http://localhost:8010",
]


app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["127.0.0.1", "localhost"],
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=LOCAL_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-AI-Auditor-Session"],
)

# Токен сессии: генерируется на каждый запуск процесса. Desktop-лаунчер
# передаёт его UI фрагментом URL (#token=...); Flutter — dart-define.
# Dev-обход только явной переменной AI_AUDITOR_DEV_NO_AUTH=1 (не для прода).
def _load_or_create_session_token() -> str:
    """Токен сессии локального API.

    Приоритет: env AI_AUDITOR_SESSION_TOKEN -> файл в пользовательской папке
    приложения (0600; на Windows — ACL профиля пользователя). Файл позволяет
    второму запуску desktop-приложения открыть UI того же процесса с верным
    токеном. Удаление файла = ротация токена.
    """
    configured = os.environ.get("AI_AUDITOR_SESSION_TOKEN")
    if configured:
        return configured
    token_path = USER_DATA_DIR / "session_token.txt"
    if token_path.is_file():
        existing = token_path.read_text(encoding="utf-8").strip()
        if len(existing) >= 32:
            return existing
    token = secrets.token_urlsafe(32)
    tmp_path = token_path.with_suffix(".tmp")
    tmp_path.write_text(token, encoding="utf-8")
    try:
        tmp_path.chmod(0o600)
    except OSError:
        pass
    tmp_path.replace(token_path)
    return token


SESSION_TOKEN = _load_or_create_session_token()
SESSION_TOKEN_HEADER = "x-ai-auditor-session"
AUTH_BYPASS_DEV = os.environ.get("AI_AUDITOR_DEV_NO_AUTH") == "1"
if AUTH_BYPASS_DEV:
    print("[SECURITY] WARNING: AI_AUDITOR_DEV_NO_AUTH=1 — аутентификация локального API отключена (dev-only).")
MAX_REQUEST_BYTES = 32 * 1024 * 1024
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    path = request.url.path
    origin = request.headers.get("origin")
    if path.startswith("/api/") and origin is not None and origin not in LOCAL_ORIGINS:
        response = JSONResponse({"detail": "Недопустимый Origin"}, status_code=403)
    elif path.startswith("/api/") and (request.headers.get("content-length") or "").isdigit() and int(request.headers["content-length"]) > MAX_REQUEST_BYTES:
        response = JSONResponse({"detail": "Запрос превышает допустимый размер."}, status_code=413)
    elif path.startswith("/api/") and path != "/api/health" and not AUTH_BYPASS_DEV:
        token = request.headers.get(SESSION_TOKEN_HEADER)
        if token is None or not hmac.compare_digest(token, SESSION_TOKEN):
            response = JSONResponse(
                {"detail": "Требуется токен сессии. Откройте приложение через desktop-лаунчер."},
                status_code=401,
            )
        else:
            response = await call_next(request)
    else:
        response = await call_next(request)

    for header_name, header_value in SECURITY_HEADERS.items():
        response.headers[header_name] = header_value
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response

DB_PATH = USER_DATA_DIR / "auditor_history.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""CREATE TABLE IF NOT EXISTS checks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_name TEXT,
        quality_score REAL,
        issues_count INTEGER,
        check_type TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        issues_json TEXT
    )""")
    # Миграция существующих БД: issues_json может отсутствовать
    columns = {row[1] for row in cursor.execute("PRAGMA table_info(checks)").fetchall()}
    if "issues_json" not in columns:
        cursor.execute("ALTER TABLE checks ADD COLUMN issues_json TEXT")
    # Опциональная автоочистка истории по сроку хранения (0 = выключено)
    try:
        retention_days = int(os.environ.get("AI_AUDITOR_HISTORY_RETENTION_DAYS", "0") or 0)
    except ValueError:
        retention_days = 0
    if retention_days > 0:
        cursor.execute(
            "DELETE FROM checks WHERE created_at < datetime('now', '-' || ? || ' days')",
            (str(retention_days),),
        )
    conn.commit()
    conn.close()


def severity_counts(issues) -> Dict[str, int]:
    """Единые счётчики severity: critical / warning / info."""
    counts = {"critical_count": 0, "warning_count": 0, "info_count": 0}
    aliases = {"error": "critical", "warn": "warning"}
    for issue in issues or []:
        severity = str(issue.get("severity", "info")).lower()
        severity = aliases.get(severity, severity)
        key = severity + "_count"
        if key not in counts:
            key = "info_count"
        counts[key] += 1
    return counts


def _encode_issues(issues) -> str:
    raw = json.dumps(issues or [], ensure_ascii=False)
    try:
        return encrypt_text(raw, USER_DATA_DIR)
    except Exception as exc:
        print(f"[DATA-PROTECTION] Encryption unavailable, storing plaintext: {exc}")
        return raw


def _decode_issues(stored) -> List:
    raw = decrypt_text(stored or "", USER_DATA_DIR)
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return []
    return parsed if isinstance(parsed, list) else []


def save_check(file_name, quality_score, issues, check_type) -> None:
    """Сохранить проверку в историю вместе с полным списком замечаний."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO checks (file_name, quality_score, issues_count, check_type, issues_json) VALUES (?, ?, ?, ?, ?)",
            (file_name, quality_score, len(issues or []), check_type, _encode_issues(issues)),
        )
        conn.commit()
        conn.close()
    except Exception as exc:  # история не должна ронять анализ
        print(f"[HISTORY] Failed to save check: {exc}")

init_db()

@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.get("/api/version")
def version_check():
    return get_app_version()


@app.get("/api/license")
def license_status():
    return get_license_status()


@app.post("/api/license/import")
async def import_license(file: UploadFile = File(...)):
    if not LICENSE_PUBLIC_KEY_PATH.is_file():
        raise HTTPException(status_code=503, detail="Лицензирование ещё не настроено издателем.")
    if Path(file.filename or "").suffix.lower() not in {".json", ".license"}:
        raise HTTPException(status_code=400, detail="Выберите файл лицензии .license или .json.")
    raw = await file.read(64 * 1024 + 1)
    if len(raw) > 64 * 1024:
        raise HTTPException(status_code=413, detail="Файл лицензии превышает 64 КБ.")
    try:
        document = json.loads(raw.decode("utf-8-sig"))
        payload = verify_license(document, LICENSE_PUBLIC_KEY_PATH)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, OSError) as exc:
        raise HTTPException(status_code=422, detail="Лицензия не принята. Проверьте файл лицензии или обратитесь к издателю.") from exc
    temp_path = LICENSE_PATH.with_suffix(".tmp")
    temp_path.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    temp_path.replace(LICENSE_PATH)
    return {"status": "valid", "license_id": payload["license_id"], "customer": payload["customer"]}


@app.get("/api/updates/check")
def updates_check():
    current = get_app_version()
    if os.environ.get("AI_AUDITOR_DISABLE_UPDATE_CHECK") == "1":
        return {
            "status": "unavailable",
            "message": "Проверка обновлений отключена настройкой безопасности (AI_AUDITOR_DISABLE_UPDATE_CHECK=1).",
            "current_version": current.get("version"),
            "latest_version": "unknown",
            "latest_name": "GitHub Release",
            "latest_tag": "unknown",
            "update_available": False,
            "published_at": None,
            "release_url": GITHUB_PREVIEW_RELEASE_URL if current.get("channel") in {"mvp", "preview", "beta"} else GITHUB_RELEASE_URL,
            "assets": [],
            "manual_update_required": True,
            "error": "update_check_disabled",
        }
    try:
        release = fetch_latest_github_release(allow_prerelease=current.get("channel") in {"mvp", "preview", "beta"})
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError) as exc:
        return {
            "status": "unavailable",
            "message": "Автопроверка обновлений недоступна. Откройте страницу релиза вручную и сравните версию/checksums.",
            "current_version": current.get("version"),
            "latest_version": "unknown",
            "latest_name": "GitHub Release",
            "latest_tag": "unknown",
            "update_available": False,
            "published_at": None,
            "release_url": GITHUB_PREVIEW_RELEASE_URL if current.get("channel") in {"mvp", "preview", "beta"} else GITHUB_RELEASE_URL,
            "assets": [],
            "manual_update_required": True,
            "error": str(exc),
        }

    latest_tag = release.get("tag_name") or ""
    latest_name = release.get("name") or latest_tag
    latest_version = latest_tag.lstrip("v")
    update_available = version_key(latest_version) > version_key(current.get("version", ""))
    assets = [
        {
            "name": asset.get("name"),
            "size": asset.get("size"),
            "download_url": asset.get("browser_download_url"),
        }
        for asset in release.get("assets", [])
        if asset.get("name") == "AI.Auditor.exe"
        or re.fullmatch(r"AI-Auditor-Setup-[0-9]+(?:\.[0-9]+){1,2}(?:-[A-Za-z0-9.-]+)?\.exe", asset.get("name", ""))
        or asset.get("name") == "checksums.txt"
    ]
    return {
        "status": "ok",
        "current_version": current.get("version"),
        "latest_version": latest_version,
        "latest_name": latest_name,
        "latest_tag": latest_tag,
        "update_available": update_available,
        "published_at": release.get("published_at"),
        "release_url": release.get("html_url") or GITHUB_RELEASE_URL,
        "assets": assets,
        "manual_update_required": True,
        "message": "Скачайте новый installer из GitHub Release и установите поверх текущей версии." if update_available else "Установлена актуальная версия.",
    }


@app.get("/api/diagnostics")
def diagnostics_check():
    log_dir = USER_DATA_DIR / "logs"
    exports_dir = USER_DATA_DIR / "exports"
    return {
        "status": "ok",
        "version": get_app_version(),
        "desktop_mode": os.environ.get("AI_AUDITOR_DESKTOP") == "1",
        "resource_dir": BASE_DIR.name,
        "user_data_dir": "%LOCALAPPDATA%\\AI Auditor" if os.environ.get("LOCALAPPDATA") else "~/.ai_auditor",
        "log_dir": str(log_dir),
        "database": {
            "path": "auditor_history.db",
            "exists": DB_PATH.exists(),
        },
        "exports_dir": {
            "path": "exports",
            "exists": exports_dir.exists(),
        },
        "ocr": get_ocr_status(),
        "ollama": get_ollama_status(),
        "license": get_license_status(),
        "cors_allowed_origins": LOCAL_ORIGINS,
        "trusted_hosts": ["127.0.0.1", "localhost"],
    }

@app.post("/api/analyze")
async def analyze_document(file: UploadFile = File(...)):
    print(f"[ANALYZE] File: {file.filename}")
    tmp_path = None
    try:
        tmp_path = await save_upload_to_temp(file)
        
        parser = DocumentParser()
        doc_data = parser.parse(tmp_path)
        text = doc_data["text"]
        
        analyzer = AIAnalyzer()
        analysis = analyzer.analyze(text)
        
        issues = analysis.get("issues", [])
        save_check(file.filename, analysis.get("quality_score", 0), issues, "analyze")

        return {
            "file_name": file.filename,
            "quality_score": analysis.get("quality_score", 0),
            "issues": issues,
            **severity_counts(issues),
            "stats": analysis.get("stats", {})
        }
    except HTTPException:
        raise
    except DocumentParseError as e:
        raise document_parse_http_error(e)
    except Exception as e:
        print(f"[ANALYZE] Error: {e}")
        import traceback
        traceback.print_exc()
        raise server_error(e, "API")
    finally:
        remove_files(tmp_path)

@app.post("/api/check-gost")
async def check_gost(file: UploadFile = File(...), gost_type: str = "19.201"):
    print(f"[GOST] Check: {file.filename}, type: {gost_type}")
    tmp_path = None
    try:
        tmp_path = await save_upload_to_temp(file)
        
        parser = DocumentParser()
        doc_data = parser.parse(tmp_path)
        text = doc_data["text"]
        
        result = check_compliance(text, gost_type)
        
        gost_issues = result.get("issues", [])
        # В истории храним оценку в единой шкале 0-10 (compliance_score в ответе — 0-100)
        save_check(file.filename, round(result.get("compliance_score", 0) / 10, 2), gost_issues, "gost")

        return {
            "file_name": file.filename,
            "gost_type": gost_type,
            "compliance_score": result.get("compliance_score", 0),
            "found_sections": result.get("found_sections", 0),
            "missing_sections": result.get("missing_sections", 0),
            "missing_items": result.get("missing_items", 0),
            "issues": gost_issues,
            **severity_counts(gost_issues),
        }
    except HTTPException:
        raise
    except DocumentParseError as e:
        raise document_parse_http_error(e)
    except Exception as e:
        print(f"[GOST] Error: {e}")
        raise server_error(e, "API")
    finally:
        remove_files(tmp_path)

@app.post("/api/compare")
async def compare_documents_endpoint(file1: UploadFile = File(...), file2: UploadFile = File(...)):
    print(f"[COMPARE] {file1.filename} vs {file2.filename}")
    tmp1_path = None
    tmp2_path = None
    try:
        tmp1_path = await save_upload_to_temp(file1)
        tmp2_path = await save_upload_to_temp(file2)
        
        parser = DocumentParser()
        doc1 = parser.parse(tmp1_path)
        doc2 = parser.parse(tmp2_path)
        
        diff_result = compare_documents(doc1["text"], doc2["text"])
        
        return {
            "file1_name": file1.filename,
            "file2_name": file2.filename,
            "stats": diff_result.get("stats", {}),
            "added": diff_result.get("added", []),
            "removed": diff_result.get("removed", []),
            "changed": diff_result.get("changed", [])
        }
    except HTTPException:
        raise
    except DocumentParseError as e:
        raise document_parse_http_error(e)
    except Exception as e:
        print(f"[COMPARE] Error: {e}")
        raise server_error(e, "API")
    finally:
        remove_files(tmp1_path, tmp2_path)

@app.post("/api/improve")
async def improve_document(file: UploadFile = File(...), issues_json: str = Form("")):
    print(f"[IMPROVE] File: {file.filename}")
    tmp_path = None
    try:
        tmp_path = await save_upload_to_temp(file)
        issues = parse_json_list_form(issues_json)
        print(f"[IMPROVE] Issues received: {len(issues)}")
        
        improvements = []
        for idx, issue in enumerate(issues):
            suggestion = issue.get("suggestion", "")
            desc = issue.get("description", "")
            
            if suggestion:
                improvements.append({
                    "line_number": idx + 1,
                    "original": desc,
                    "improved": suggestion,
                    "reason": desc
                })
        
        print(f"[IMPROVE] Generated improvements: {len(improvements)}")
        
        return {
            "file_name": file.filename,
            "improvements": improvements,
            "total_improvements": len(improvements)
        }
    except HTTPException:
        raise
    except DocumentParseError as e:
        raise document_parse_http_error(e)
    except Exception as e:
        print(f"[IMPROVE] Error: {e}")
        raise server_error(e, "API")
    finally:
        remove_files(tmp_path)

@app.get("/api/history")
async def get_history():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, file_name, quality_score, issues_count, check_type, created_at, issues_json "
            "FROM checks ORDER BY created_at DESC, id DESC LIMIT 50"
        )
        rows = cursor.fetchall()
        conn.close()

        history = []
        for r in rows:
            issues = _decode_issues(r[6])
            history.append({
                "id": r[0], "file_name": r[1], "quality_score": r[2],
                "total_issues": r[3], "check_type": r[4], "created_at": r[5],
                "issues": issues, **severity_counts(issues),
            })
        return history
    except Exception as e:
        print(f"[HISTORY] Error: {e}")
        return []


@app.delete("/api/history")
async def clear_history():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM checks")
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    return {"status": "ok", "deleted": deleted}


@app.get("/api/history/export/excel")
async def export_history_excel():
    """Экспорт истории проверок в XLSX (нужен openpyxl, см. requirements.txt)."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise HTTPException(status_code=503, detail="Экспорт в Excel недоступен: установите openpyxl (pip install openpyxl).")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, file_name, quality_score, issues_count, check_type, created_at, issues_json "
        "FROM checks ORDER BY created_at DESC, id DESC LIMIT 1000"
    )
    rows = cursor.fetchall()
    conn.close()

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "История проверок"
    headers = ["ID", "Файл", "Оценка (0-10)", "Всего замечаний", "Critical", "Warning", "Info", "Тип проверки", "Дата"]
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    def _safe_excel_cell(value):
        # Защита от formula injection: строки, начинающиеся с = + - @, Excel выполнит как формулу
        if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
            return "'" + value
        return value

    for r in rows:
        issues = _decode_issues(r[6])
        counts = severity_counts(issues)
        sheet.append([r[0], _safe_excel_cell(r[1]), r[2], r[3], counts["critical_count"], counts["warning_count"], counts["info_count"], _safe_excel_cell(r[4]), r[5]])
    for column in sheet.columns:
        sheet.column_dimensions[get_column_letter(column[0].column)].width = max(12, min(50, max(len(str(c.value or "")) for c in column) + 2))
    sheet.freeze_panes = "A2"

    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="ai_auditor_history.xlsx"'},
    )


@app.post("/api/generate-fixed")
async def generate_fixed_document(background_tasks: BackgroundTasks, file: UploadFile = File(...), issues_json: str = Form("")):
    print(f"[FIXED] Generating fixed document for: {file.filename}")
    tmp_path = None
    try:
        tmp_path = await save_upload_to_temp(file)
        
        parser = DocumentParser()
        doc_data = parser.parse(tmp_path)
        original_text = doc_data["text"]
        
        issues = parse_json_list_form(issues_json)
        print(f"[FIXED] Issues received: {len(issues)}")
        
        # Создаём улучшения - используем issues напрямую
        improvements = []
        for idx, issue in enumerate(issues):
            suggestion = issue.get("suggestion", "")
            desc = issue.get("description", "")
            issue_type = issue.get("type", "")
            
            if suggestion:
                improvements.append({
                    "line_number": issue.get("line_number", idx + 1),
                    "original": desc,
                    "improved": suggestion,
                    "reason": desc,
                    "type": issue_type
                })
        
        print(f"[FIXED] Generated improvements: {len(improvements)}")
        
        # Генерируем DOCX в каталоге экспорта с безопасным именем файла
        export_dir = USER_DATA_DIR / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        base_name = safe_filename(file.filename, "requirements")
        output_path = export_dir / f"fixed_{base_name}.docx"
        generator = SmartFixedDocumentGenerator()
        generator.generate(original_text, improvements, str(output_path))

        background_tasks.add_task(remove_files, str(output_path))
        return FileResponse(output_path, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", filename=output_path.name, background=background_tasks)
    except HTTPException:
        raise
    except DocumentParseError as e:
        raise document_parse_http_error(e)
    except Exception as e:
        print(f"[FIXED] Error: {e}")
        import traceback
        traceback.print_exc()
        raise server_error(e, "API")
    finally:
        remove_files(tmp_path)


@app.post("/api/deliverables/corrected-docx")
async def generate_corrected_docx(background_tasks: BackgroundTasks, file: UploadFile = File(...), analysis_json: str = Form("")):
    print(f"[DELIVERABLES] Generating corrected DOCX for: {file.filename}")
    tmp_path = None
    try:
        analysis = parse_json_form(analysis_json, {"file_name": file.filename})
        analysis.setdefault("file_name", file.filename)

        tmp_path = await save_upload_to_temp(file)

        parser = DocumentParser()
        doc_data = parser.parse(tmp_path)
        original_text = doc_data.get("text", "")

        export_dir = USER_DATA_DIR / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        base_name = safe_filename(file.filename, "requirements")
        output_path = export_dir / f"{base_name}_corrected_ai_auditor.docx"
        deliverables_generator.build_corrected_docx(original_text, analysis, output_path)

        background_tasks.add_task(remove_files, str(output_path))
        return FileResponse(
            output_path,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=output_path.name,
            background=background_tasks,
        )
    except HTTPException:
        raise
    except DocumentParseError as e:
        raise document_parse_http_error(e)
    except Exception as e:
        print(f"[DELIVERABLES] Corrected DOCX error: {e}")
        raise server_error(e, "API")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@app.post("/api/deliverables/package")
async def generate_deliverables_package(background_tasks: BackgroundTasks, file: UploadFile = File(...), analysis_json: str = Form("")):
    print(f"[DELIVERABLES] Generating ZIP package for: {file.filename}")
    tmp_path = None
    try:
        analysis = parse_json_form(analysis_json, {"file_name": file.filename})
        analysis.setdefault("file_name", file.filename)

        tmp_path = await save_upload_to_temp(file)

        parser = DocumentParser()
        doc_data = parser.parse(tmp_path)
        original_text = doc_data.get("text", "")

        export_dir = USER_DATA_DIR / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        base_name = safe_filename(file.filename, "requirements")
        output_path = export_dir / f"{base_name}_ai_auditor_package.zip"
        deliverables_generator.build_package(original_text, analysis, output_path)

        background_tasks.add_task(remove_files, str(output_path))
        return FileResponse(output_path, media_type="application/zip", filename=output_path.name, background=background_tasks)
    except HTTPException:
        raise
    except DocumentParseError as e:
        raise document_parse_http_error(e)
    except Exception as e:
        print(f"[DELIVERABLES] ZIP package error: {e}")
        raise server_error(e, "API")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)

@app.post('/api/export-pdf')
async def export_pdf(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    print(f"[EXPORT] Generating PDF for: {file.filename}")
    tmp_path = None
    try:
        tmp_path = await save_upload_to_temp(file)
        
        parser = DocumentParser()
        doc_data = parser.parse(tmp_path)
        text = doc_data["text"]
        
        analyzer = AIAnalyzer()
        analysis = analyzer.analyze(text)
        
        report = {
            "file_name": file.filename,
            "quality_score": analysis.get("quality_score", 0),
            "issues": analysis.get("issues", []),
            "stats": analysis.get("stats", {})
        }
        
        export_dir = USER_DATA_DIR / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        base_name = safe_filename(file.filename, "requirements")
        output_path = export_dir / f"report_{base_name}.pdf"
        generator = PDFReportGenerator()
        generator.generate(report, str(output_path))

        background_tasks.add_task(remove_files, str(output_path))
        return FileResponse(output_path, media_type="application/pdf", filename=output_path.name, background=background_tasks)
    except HTTPException:
        raise
    except DocumentParseError as e:
        raise document_parse_http_error(e)
    except Exception as e:
        print(f"[EXPORT] Error: {e}")
        raise server_error(e, "API")
    finally:
        remove_files(tmp_path)


# Ollama endpoints
@app.post("/api/ollama/analyze")
async def ollama_analyze(text: str = Form(...)):
    print("[OLLAMA] Analyzing document")
    try:
        from auditor.ollama_analyzer import OllamaAnalyzer
        analyzer = OllamaAnalyzer()
        results = analyzer.analyze_document(text)
        return results
    except Exception as e:
        print(f"[OLLAMA] Error: {e}")
        raise server_error(e, "API")

@app.post("/api/ollama/smart-check")
async def ollama_smart_check(text: str = Form(...)):
    print("[OLLAMA] SMART check")
    try:
        from auditor.ollama_analyzer import OllamaAnalyzer
        analyzer = OllamaAnalyzer()
        results = analyzer.check_smart_requirements(text)
        return {"smart_checks": results}
    except Exception as e:
        print(f"[OLLAMA] Error: {e}")
        raise server_error(e, "API")

@app.post("/api/ollama/improvements")
async def ollama_improvements(text: str = Form(...), section: str = Form("")):
    print("[OLLAMA] Generating improvements")
    try:
        from auditor.ollama_analyzer import OllamaAnalyzer
        analyzer = OllamaAnalyzer()
        suggestions = analyzer.suggest_improvements(text, section)
        return {"suggestions": suggestions}
    except Exception as e:
        print(f"[OLLAMA] Error: {e}")
        raise server_error(e, "API")


# ===== ФАЗА 1: Новые endpoints =====

# Матрица трассировки
@app.post("/api/traceability/analyze")
async def analyze_traceability(requirements: List[Dict]):
    print("[TRACEABILITY] Analyzing requirements")
    try:
        from auditor.traceability_matrix import traceability_matrix
        matrix = traceability_matrix.create_matrix(requirements)
        return matrix
    except Exception as e:
        print(f"[TRACEABILITY] Error: {e}")
        raise server_error(e, "API")

@app.get("/api/traceability/visualize")
async def visualize_traceability():
    print("[TRACEABILITY] Getting visualization")
    try:
        # Возвращаем базовую структуру для визуализации
        return {
            "nodes": [],
            "edges": [],
            "stats": {}
        }
    except Exception as e:
        print(f"[TRACEABILITY] Error: {e}")
        raise server_error(e, "API")

# Генерация тестов
@app.post("/api/tests/generate")
async def generate_tests(requirements: List[Dict]):
    print("[TESTS] Generating test cases")
    try:
        from auditor.test_generator import test_generator
        result = test_generator.generate_tests(requirements)
        return result
    except Exception as e:
        print(f"[TESTS] Error: {e}")
        raise server_error(e, "API")

@app.post("/api/tests/export")
async def export_tests(tests: List[Dict]):
    print("[TESTS] Exporting tests")
    try:
        # Генерация тестов в формате для импорта
        return {
            "format": "test_cases",
            "tests": tests,
            "exported_at": "now"
        }
    except Exception as e:
        print(f"[TESTS] Error: {e}")
        raise server_error(e, "API")

# Анализ рисков
@app.post("/api/risks/analyze")
async def analyze_risks(requirements: List[Dict]):
    print("[RISKS] Analyzing risks")
    try:
        from auditor.risk_analyzer import risk_analyzer
        result = risk_analyzer.analyze_risks(requirements)
        return result
    except Exception as e:
        print(f"[RISKS] Error: {e}")
        raise server_error(e, "API")

@app.get("/api/risks/mitigation/{risk_id}")
async def get_mitigation_strategies(risk_id: str):
    print(f"[RISKS] Getting mitigation for {risk_id}")
    try:
        return {
            "risk_id": risk_id,
            "strategies": [
                "Уточнить требования",
                "Провести дополнительный анализ",
                "Добавить буфер времени"
            ]
        }
    except Exception as e:
        print(f"[RISKS] Error: {e}")
        raise server_error(e, "API")

# Комплексный анализ (все три вместе)
@app.post("/api/analysis/full")
async def full_analysis(requirements: list[dict]):
    print("[ANALYSIS] Running full analysis")
    try:
        from auditor.traceability_matrix import traceability_matrix
        from auditor.test_generator import test_generator
        from auditor.risk_analyzer import risk_analyzer
        
        traceability = traceability_matrix.create_matrix(requirements)
        tests = test_generator.generate_tests(requirements)
        risks = risk_analyzer.analyze_risks(requirements)
        
        return {
            "traceability": traceability,
            "tests": tests,
            "risks": risks,
            "summary": {
                "total_requirements": len(requirements),
                "traceability_coverage": traceability.get("statistics", {}).get("coverage_percent", 0),
                "testability_percent": tests.get("coverage", {}).get("testability_percent", 0),
                "risk_level": risks.get("summary", {}).get("risk_level", "unknown")
            }
        }
    except HTTPException:
        raise
    except DocumentParseError as e:
        raise document_parse_http_error(e)
    except Exception as e:
        print(f"[ANALYSIS] Error: {e}")
        raise server_error(e, "API")

@app.delete("/api/history/{check_id}")
async def delete_history(check_id: int):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM checks WHERE id = ?", (check_id,))
        conn.commit()
        conn.close()
        return {"status": "ok"}
    except Exception as e:
        raise server_error(e, "API")


# Templates endpoints
@app.get("/api/templates")
async def get_templates():
    print("[TEMPLATES] Getting all templates")
    try:
        templates = templates_manager.get_all_templates()
        return templates
    except Exception as e:
        print(f"[TEMPLATES] Error: {e}")
        raise server_error(e, "API")

@app.post("/api/templates/{template_id}/use")
async def use_template(template_id: str):
    print(f"[TEMPLATES] Generating template: {template_id}")
    try:
        document = templates_manager.generate_from_template(template_id)
        return StreamingResponse(
            io.BytesIO(document),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{template_id}.docx"'},
        )
    except Exception as e:
        print(f"[TEMPLATES] Error: {e}")
        raise server_error(e, "API")

_HEADING_NUMBER_RE = re.compile(r"^\d+(?:\.\d+)*\.?\s+\S")
_REQUIREMENT_WORDS_RE = re.compile(
    r"должен|должна|должно|должны|обязан|обеспечива|осуществля|предназначен|не менее|не более",
    re.IGNORECASE,
)


def is_section_heading(text: str) -> bool:
    """Заголовок раздела — не требование: нумерованный заголовок без глагола требования
    или короткое название документа капсом. Предложения-требования не отсекаются."""
    stripped = text.strip()
    if len(stripped) > 90:
        return False
    if stripped.isupper() and len(stripped.split()) <= 8 and not stripped[0].isdigit():
        return True
    if _HEADING_NUMBER_RE.match(stripped) and not _REQUIREMENT_WORDS_RE.search(stripped):
        # Нумерованное предложение-требование обычно заканчивается точкой
        if not stripped.endswith("."):
            return True
        # Короткая нумерованная строка с точкой, но без сказуемого-требования — тоже заголовок
        if len(stripped.split()) <= 6:
            return True
    return False


@app.post("/api/analysis/full_from_file")
async def full_analysis_from_file(file: UploadFile = File(...)):
    print(f"[ANALYSIS] File: {file.filename}")
    tmp_path = None

    try:
        tmp_path = await save_upload_to_temp(file)

        parser = DocumentParser()
        doc_data = parser.parse(tmp_path)
        text = doc_data.get("text", "")
        paragraphs = doc_data.get("paragraphs") or [line.strip() for line in text.splitlines() if line.strip()]

        requirements = []
        for paragraph in paragraphs:
            if len(paragraph) >= 20 and not is_section_heading(paragraph):
                requirements.append({
                    "id": f"REQ_{len(requirements) + 1}",
                    "text": paragraph,
                    "section": doc_data.get("file_name", file.filename or "File"),
                })

        from auditor.traceability_matrix import TraceabilityMatrix
        from auditor.test_generator import TestGenerator
        from auditor.risk_analyzer import RiskAnalyzer

        traceability = TraceabilityMatrix().create_matrix(requirements)
        tests = TestGenerator().generate_tests(requirements)
        risks = RiskAnalyzer().analyze_risks(requirements)
        quality = AIAnalyzer().analyze(text)

        findings = quality.get("issues", [])
        save_check(file.filename, quality.get("quality_score", 0), findings, "full")

        return {
            "file_name": file.filename,
            "requirements": requirements,
            "traceability": traceability,
            "tests": tests,
            "risks": risks,
            "audit": {
                "quality_score": quality.get("quality_score", 0),
                "findings": findings,
                **severity_counts(findings),
                "stats": quality.get("stats", {}),
            },
            "summary": {
                "total_requirements": len(requirements),
                "traceability_coverage": traceability.get("statistics", {}).get("coverage_percent", 0),
                "testability_percent": tests.get("coverage", {}).get("testability_percent", 0),
                "risk_level": risks.get("summary", {}).get("risk_level", "unknown"),
                "quality_score": quality.get("quality_score", 0),
            },
        }
    except DocumentParseError as e:
        raise document_parse_http_error(e)
    except Exception as e:
        print(f"[ANALYSIS] Error: {e}")
        raise server_error(e, "API")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)



@app.get("/")
async def root():
    return FileResponse(BASE_DIR / "static" / "variant-b.html")


@app.get("/legal/{document}")
async def legal_document(document: str):
    documents = {
        "eula": ("EULA.md", "Лицензионное соглашение"),
        "privacy": ("PRIVACY_POLICY.md", "Политика конфиденциальности"),
        "third-party": ("THIRD_PARTY_NOTICES.md", "Сторонние компоненты"),
    }
    entry = documents.get(document)
    if not entry:
        raise HTTPException(status_code=404, detail="Legal document not found")
    path = PROJECT_ROOT / "legal" / entry[0]
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Legal document is not bundled")
    content = escape(path.read_text(encoding="utf-8"))
    return Response(
        f"<!doctype html><html lang='ru'><meta charset='utf-8'><meta name='viewport' content='width=device-width'><title>{entry[1]}</title><body style='max-width:900px;margin:40px auto;padding:0 20px;font:16px/1.6 Segoe UI,Arial,sans-serif'><h1>{entry[1]}</h1><pre style='white-space:pre-wrap;font:inherit'>{content}</pre></body></html>",
        media_type="text/html; charset=utf-8",
    )


@app.get("/variants/{variant_id}")
async def frontend_variant(variant_id: str):
    variants = {
        "b": "variant-b.html",
    }
    file_name = variants.get(variant_id.lower())
    if not file_name:
        raise HTTPException(status_code=404, detail="Only the production audit console is available")
    return FileResponse(BASE_DIR / "static" / file_name)
