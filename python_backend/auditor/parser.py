"""
Парсер документов (Word, PDF, TXT)
Извлекает текст из документов
"""

from pathlib import Path
from typing import Dict, List
import docx
import pdfplumber
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile


class DocumentParseError(ValueError):
    """User-facing document parsing error."""

    def __init__(self, message: str, code: str = "document_parse_error"):
        super().__init__(message)
        self.code = code


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "") or default)
    except (TypeError, ValueError):
        return default


class DocumentParser:
    """Парсер для извлечения текста из документов.

    Основной метод parse() делегирует разбор дочернему процессу
    (auditor.parser_worker) с таймаутом: нативные парсеры PDF/DOCX
    изолированы от основного процесса приложения. Прямой вызов
    _parse_local() — только внутри воркера и в dev-режиме
    (AI_AUDITOR_PARSE_INPROCESS=1).
    """
    
    def parse(self, file_path: str) -> Dict:
        """Парсит документ в изолированном подпроцессе с таймаутом."""
        if os.environ.get("AI_AUDITOR_IN_PARSE_WORKER") == "1" or os.environ.get("AI_AUDITOR_PARSE_INPROCESS") == "1":
            return self._parse_local(file_path)

        timeout_seconds = _env_int("AI_AUDITOR_PARSE_TIMEOUT_SECONDS", 60)
        backend_dir = Path(__file__).resolve().parent.parent
        env = os.environ.copy()
        env["AI_AUDITOR_IN_PARSE_WORKER"] = "1"
        if getattr(sys, "frozen", False):
            command = [sys.executable, "--ai-auditor-parse-worker", str(file_path)]
        else:
            existing = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = str(backend_dir) + (os.pathsep + existing if existing else "")
            command = [sys.executable, "-m", "auditor.parser_worker", str(file_path)]

        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                timeout=timeout_seconds,
                env=env,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise DocumentParseError(
                "Превышено время разбора документа. Возможно, файл повреждён или слишком сложен для анализа.",
                "parse_timeout",
            ) from exc
        except OSError as exc:
            print(f"[PARSER] Worker start failed ({exc}); falling back to in-process parse")
            return self._parse_local(file_path)

        if completed.returncode == 4:
            try:
                import json as _json

                payload = _json.loads(completed.stdout.decode("utf-8")).get("__parse_error__", {})
                raise DocumentParseError(
                    str(payload.get("message") or "Не удалось разобрать документ."),
                    str(payload.get("code") or "document_parse_error"),
                )
            except DocumentParseError:
                raise
            except Exception:
                pass

        if completed.returncode != 0:
            stderr_text = completed.stderr.decode("utf-8", errors="replace")
            if "No module named" in stderr_text:
                print("[PARSER] Parse worker module unavailable; falling back to in-process parse")
                return self._parse_local(file_path)
            print(f"[PARSER] Worker failed rc={completed.returncode}: {stderr_text[-2000:]}")
            raise DocumentParseError(
                "Не удалось разобрать документ. Возможно, файл повреждён или имеет неподдерживаемую внутреннюю структуру.",
                "parse_worker_failed",
            )

        try:
            import json as _json

            return _json.loads(completed.stdout.decode("utf-8"))
        except Exception as exc:
            raise DocumentParseError(
                "Не удалось получить результат разбора документа.",
                "parse_worker_failed",
            ) from exc

    def _validate_docx_zip(self, file_path: Path) -> None:
        """Защита от zip-bomb внутри DOCX до передачи в python-docx."""
        max_entries = _env_int("AI_AUDITOR_DOCX_MAX_ENTRIES", 2000)
        max_entry_bytes = _env_int("AI_AUDITOR_DOCX_MAX_ENTRY_BYTES", 50 * 1024 * 1024)
        max_total_bytes = _env_int("AI_AUDITOR_DOCX_MAX_UNCOMPRESSED_BYTES", 200 * 1024 * 1024)
        too_large = DocumentParseError(
            "DOCX-документ слишком большой после распаковки (возможная zip-bomb). Анализ отменён ради безопасности.",
            "document_too_large",
        )
        try:
            archive = zipfile.ZipFile(file_path)
        except (zipfile.BadZipFile, OSError) as exc:
            raise DocumentParseError(
                "Не удалось прочитать DOCX-документ. Возможно, файл повреждён или не является настоящим .docx.",
                "invalid_docx",
            ) from exc
        with archive:
            infos = archive.infolist()
            if len(infos) > max_entries:
                raise too_large
            total = 0
            for info in infos:
                total += info.file_size
                if info.file_size > max_entry_bytes or total > max_total_bytes:
                    raise too_large

    def _check_limits(self, full_text: str, paragraphs) -> None:
        max_chars = _env_int("AI_AUDITOR_MAX_EXTRACTED_CHARS", 10_000_000)
        max_paragraphs = _env_int("AI_AUDITOR_MAX_PARAGRAPHS", 100_000)
        if len(full_text) > max_chars or len(paragraphs) > max_paragraphs:
            raise DocumentParseError(
                "Документ слишком большой для анализа: извлечённый текст превышает безопасные лимиты. Разделите документ на части.",
                "document_too_large",
            )

    def _parse_local(self, file_path: str) -> Dict:
        """Парсит документ и возвращает текст (внутренняя реализация)."""
        print(f"📂 Парсинг файла: {file_path}")
        
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"Файл не найден: {file_path}")
        
        file_type = file_path.suffix.lower()
        
        if file_type == '.docx':
            return self._parse_docx(file_path)
        elif file_type == '.pdf':
            return self._parse_pdf(file_path)
        elif file_type == '.txt':
            return self._parse_txt(file_path)
        else:
            raise ValueError(f"Неподдерживаемый формат: {file_type}")
    
    def _parse_docx(self, file_path: Path) -> Dict:
        """Парсинг Word документа (абзацы + таблицы)"""
        print("  📄 Парсинг DOCX...")
        self._validate_docx_zip(file_path)
        try:
            doc = docx.Document(file_path)
        except Exception as exc:
            raise DocumentParseError(
                "Не удалось прочитать DOCX-документ. Возможно, файл повреждён или не является настоящим .docx.",
                "invalid_docx",
            ) from exc

        paragraphs = []
        for para in doc.paragraphs:
            if para.text.strip():
                paragraphs.append(para.text.strip())

        # Таблицы: требования в ТЗ часто оформлены таблицей — не теряем их молча
        for table in doc.tables:
            for row in table.rows:
                cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                cells = [cell for cell in cells if cell]
                if cells:
                    paragraphs.append(" | ".join(cells))
        
        full_text = '\n\n'.join(paragraphs)
        self._ensure_text(full_text, "docx")
        self._check_limits(full_text, paragraphs)
        
        print(f"  ✅ Извлечено {len(paragraphs)} абзацев")
        
        return {
            'text': full_text,
            'paragraphs': paragraphs,
            'file_type': 'docx',
            'file_name': file_path.name,
            'num_paragraphs': len(paragraphs)
        }
    
    def _parse_pdf(self, file_path: Path) -> Dict:
        """Парсинг PDF документа"""
        print("  📄 Парсинг PDF...")
        paragraphs = []
        
        with pdfplumber.open(file_path) as pdf:
            print(f"  📑 Страниц: {len(pdf.pages)}")
            max_pages = _env_int("AI_AUDITOR_PDF_MAX_PAGES", 500)
            if len(pdf.pages) > max_pages:
                raise DocumentParseError(
                    f"PDF содержит слишком много страниц (лимит {max_pages}). Разделите документ на части.",
                    "pdf_too_many_pages",
                )
            for page_num, page in enumerate(pdf.pages, 1):
                text = page.extract_text()
                if text:
                    page_paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
                    paragraphs.extend(page_paragraphs)

        ocr_used = False
        if not paragraphs:
            print("  🔎 Текстовый слой не найден, пробую локальный OCR...")
            paragraphs = self._parse_pdf_with_ocr(file_path)
            ocr_used = bool(paragraphs)

        full_text = '\n\n'.join(paragraphs)
        self._ensure_text(full_text, "pdf")
        self._check_limits(full_text, paragraphs)

        print(f"  ✅ Извлечено {len(paragraphs)} абзацев")

        return {
            'text': full_text,
            'paragraphs': paragraphs,
            'file_type': 'pdf',
            'file_name': file_path.name,
            'num_paragraphs': len(paragraphs),
            'ocr_used': ocr_used
        }

    def _parse_pdf_with_ocr(self, file_path: Path) -> List[str]:
        tesseract_path = self._find_tesseract()
        if not tesseract_path:
            print("  ⚠️ Tesseract OCR не найден")
            return []

        try:
            import pypdfium2 as pdfium
        except Exception as exc:
            print(f"  ⚠️ pypdfium2 недоступен для OCR: {exc}")
            return []

        language = os.environ.get("AI_AUDITOR_OCR_LANG", "rus+eng")
        max_pages = int(os.environ.get("AI_AUDITOR_OCR_MAX_PAGES", "20"))
        timeout_seconds = int(os.environ.get("AI_AUDITOR_OCR_PAGE_TIMEOUT", "60"))
        paragraphs: List[str] = []

        with tempfile.TemporaryDirectory(prefix="ai-auditor-ocr-") as temp_dir:
            pdf = pdfium.PdfDocument(str(file_path))
            try:
                page_count = min(len(pdf), max_pages)
                print(f"  🔎 OCR страниц: {page_count} из {len(pdf)}")
                for page_index in range(page_count):
                    page = pdf[page_index]
                    try:
                        bitmap = page.render(scale=2.2).to_pil()
                        try:
                            image_path = Path(temp_dir) / f"page-{page_index + 1}.png"
                            bitmap.save(image_path)
                        finally:
                            bitmap.close()
                    finally:
                        page.close()

                    text = self._run_tesseract(tesseract_path, image_path, language, timeout_seconds)
                    if not text and language != "eng":
                        text = self._run_tesseract(tesseract_path, image_path, "eng", timeout_seconds)

                    if text:
                        paragraphs.extend([line.strip() for line in text.splitlines() if line.strip()])
            finally:
                pdf.close()

        return paragraphs

    def _run_tesseract(self, tesseract_path: str, image_path: Path, language: str, timeout_seconds: int) -> str:
        command = [tesseract_path, str(image_path), "stdout", "-l", language, "--psm", "6"]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=timeout_seconds, check=False)
        except Exception as exc:
            print(f"  ⚠️ OCR failed for {image_path.name}: {exc}")
            return ""

        if result.returncode != 0:
            print(f"  ⚠️ Tesseract returned {result.returncode}: {result.stderr.strip()}")
            return ""
        return result.stdout.strip()

    def _find_tesseract(self) -> str | None:
        configured = os.environ.get("AI_AUDITOR_TESSERACT_PATH")
        if configured and Path(configured).exists():
            return configured

        discovered = shutil.which("tesseract")
        if discovered:
            return discovered

        common_paths = [
            Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Tesseract-OCR" / "tesseract.exe",
            Path(os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")) / "Tesseract-OCR" / "tesseract.exe",
        ]
        for path in common_paths:
            if path.exists():
                return str(path)
        return None
    
    def _parse_txt(self, file_path: Path) -> Dict:
        """Парсинг текстового файла"""
        print("  📄 Парсинг TXT...")
        
        raw = file_path.read_bytes()
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = raw.decode('cp1251')  # частый случай для старых русских .txt
         
        paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
        self._ensure_text(text, "txt")
        self._check_limits(text, paragraphs)
        
        print(f"  ✅ Извлечено {len(paragraphs)} абзацев")
        
        return {
            'text': text,
            'paragraphs': paragraphs,
            'file_type': 'txt',
            'file_name': file_path.name,
            'num_paragraphs': len(paragraphs)
        }

    def _ensure_text(self, text: str, file_type: str) -> None:
        if text and text.strip():
            return

        if file_type == "pdf":
            raise DocumentParseError(
                "PDF не содержит извлекаемого текста. Если это скан, установите Tesseract OCR с русским языком или сохраните текстовую версию в DOCX/TXT.",
                "pdf_no_text_layer",
            )

        raise DocumentParseError(
            "В документе не найден текст для анализа. Проверьте содержимое файла или сохраните его как DOCX/TXT.",
            "empty_document",
        )
# Обёртка для совместимости с main.py
def parse_document(file_path):
    '''Parse document and return dict with text and metadata'''
    parser = DocumentParser()
    return parser.parse(file_path)
