"""
Парсер документов (Word, PDF, TXT)
Извлекает текст из документов
"""

from pathlib import Path
from typing import Dict, List
import docx
import PyPDF2
import pdfplumber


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
        """Парсинг Word документа"""
        print("  📄 Парсинг DOCX...")
        doc = docx.Document(file_path)
        
        paragraphs = []
        for para in doc.paragraphs:
            if para.text.strip():
                paragraphs.append(para.text.strip())
        
        full_text = '\n\n'.join(paragraphs)
        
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
        
        full_text = '\n\n'.join(paragraphs)
        
        print(f"  ✅ Извлечено {len(paragraphs)} абзацев")
        
        return {
            'text': full_text,
            'paragraphs': paragraphs,
            'file_type': 'pdf',
            'file_name': file_path.name,
            'num_paragraphs': len(paragraphs)
        }
    
    def _parse_txt(self, file_path: Path) -> Dict:
        """Парсинг текстового файла"""
        print("  📄 Парсинг TXT...")
        
        with open(file_path, 'r', encoding='utf-8') as f:
            text = f.read()
        
        paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
        
        print(f"  ✅ Извлечено {len(paragraphs)} абзацев")
        
        return {
            'text': text,
            'paragraphs': paragraphs,
            'file_type': 'txt',
            'file_name': file_path.name,
            'num_paragraphs': len(paragraphs)
        }
# Обёртка для совместимости с main.py
def parse_document(file_path):
    '''Parse document and return dict with text and metadata'''
    parser = DocumentParser()
    return parser.parse(file_path)
