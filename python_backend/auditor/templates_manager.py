# -*- coding: utf-8 -*-
"""
Менеджер шаблонов ТЗ
"""

import json
import os
import sys
import tempfile
from typing import Dict, List
from docx import Document
from pathlib import Path

def get_templates_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "templates"
    return Path(__file__).parent.parent / "templates"


TEMPLATES_DIR = get_templates_dir()

class TemplatesManager:
    """Управление шаблонами ТЗ"""
    
    def __init__(self):
        self.templates_dir = TEMPLATES_DIR
        if not getattr(sys, "frozen", False):
            self.templates_dir.mkdir(exist_ok=True)
        print(f"Templates directory: {self.templates_dir}")
    
    def get_all_templates(self) -> list:
        """Получить все шаблоны"""
        templates = []
        
        # Встроенные шаблоны
        built_in = [
            {
                "id": "standard_tz",
                "name": "Стандартное ТЗ",
                "description": "Базовый шаблон технического задания по ГОСТ",
                "category": "general"
            },
            {
                "id": "software_tz",
                "name": "ТЗ на разработку ПО",
                "description": "Шаблон для программного обеспечения",
                "category": "software"
            },
            {
                "id": "integration_tz",
                "name": "ТЗ на интеграцию",
                "description": "Шаблон для интеграционных проектов",
                "category": "integration"
            }
        ]
        
        templates.extend(built_in)
        
        # Пользовательские шаблоны из файлов
        if self.templates_dir.exists():
            for template_file in self.templates_dir.glob("*.json"):
                try:
                    with open(template_file, 'r', encoding='utf-8') as f:
                        template_data = json.load(f)
                        templates.append(template_data)
                except Exception as e:
                    print(f"Error loading template {template_file}: {e}")
        
        return templates
    
    def get_template(self, template_id: str) -> Dict:
        """Получить шаблон по ID"""
        templates = self.get_all_templates()
        for template in templates:
            if template.get("id") == template_id:
                return template
        raise ValueError(f"Template {template_id} not found")
    
    def generate_from_template(self, template_id: str) -> bytes:
        """Сгенерировать документ из шаблона"""
        template = self.get_template(template_id)
        
        doc = Document()
        
        # Заголовок
        doc.add_heading('ТЕХНИЧЕСКОЕ ЗАДАНИЕ', 0)
        
        # Название
        doc.add_heading(template.get('name', 'Техническое задание'), 1)
        
        # Описание
        if template.get('description'):
            doc.add_paragraph(template['description'])
        
        # Разделы
        doc.add_heading('1. ОБЩИЕ ПОЛОЖЕНИЯ', level=1)
        doc.add_paragraph('1.1. Наименование проекта: ' + template.get('name', ''))
        doc.add_paragraph('1.2. Основание для разработки: договор/контракт')
        doc.add_paragraph('1.3. Наименование заказчика: ___________________')
        
        doc.add_heading('2. НАЗНАЧЕНИЕ И ЦЕЛИ', level=1)
        doc.add_paragraph('2.1. Наименование объекта автоматизации')
        doc.add_paragraph('2.2. Краткая характеристика объекта')
        doc.add_paragraph('2.3. Цели создания системы')
        
        doc.add_heading('3. ХАРАКТЕРИСТИКА ОБЪЕКТА', level=1)
        doc.add_paragraph('3.1. Условия функцирования')
        doc.add_paragraph('3.2. Эксплуатационные требования')
        
        doc.add_heading('4. ТРЕБОВАНИЯ К СИСТЕМЕ', level=1)
        doc.add_paragraph('4.1. Требования к структуре и функционированию')
        doc.add_paragraph('4.2. Требования к численности персонала')
        doc.add_paragraph('4.3. Требования к надежности')
        
        doc.add_heading('5. СОСТАВ И СОДЕРЖАНИЕ РАБОТ', level=1)
        doc.add_paragraph('5.1. Этапы создания системы')
        doc.add_paragraph('5.2. Содержание работ по этапам')
        
        doc.add_heading('6. ПОРЯДОК КОНТРОЛЯ И ПРИЕМКИ', level=1)
        doc.add_paragraph('6.1. Виды испытаний')
        doc.add_paragraph('6.2. Общие требования к приемке')
        
        doc.add_heading('7. ТРЕБОВАНИЯ К СОСТАВУ И СОДЕРЖАНИЮ РАБОТ', level=1)
        doc.add_paragraph('7.1. Порядок разработки')
        doc.add_paragraph('7.2. Порядок приемки')
        
        # Сохраняем во временный файл и правильно читаем
        tmp_path = None
        try:
            # Создаем временный файл
            tmp_path = tempfile.mktemp(suffix='.docx')
            doc.save(tmp_path)
            
            # Читаем байты
            with open(tmp_path, 'rb') as f:
                doc_bytes = f.read()
            
            return doc_bytes
        finally:
            # Удаляем временный файл
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except:
                    pass

# Global instance
templates_manager = TemplatesManager()
