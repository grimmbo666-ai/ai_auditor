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
import tempfile


class DocumentParseError(ValueError):
    """User-facing document parsing error."""

    def __init__(self, message: str, code: str = "document_parse_error"):
        super().__init__(message)
        self.code = code


class DocumentParser:
    """Парсер для извлечения текста из документов"""
    
    def parse(self, file_path: str) -> Dict:
        """Парсит документ и возвращает текст"""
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
