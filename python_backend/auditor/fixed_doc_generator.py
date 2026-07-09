# -*- coding: utf-8 -*-
"""
Умный генератор исправленного DOCX
"""

from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from typing import Dict, List
import os
import re

def clean_text(text: str) -> str:
    """Очищает текст от недопустимых XML символов"""
    text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F-\x9F]', '', text)
    text = text.replace('\u2028', ' ')
    text = text.replace('\u2029', ' ')
    return text

# Шаблоны для умной генерации текста
SMART_TEMPLATES = {
    'missing_metrics': {
        'default': 'Система должна обеспечивать следующие количественные показатели:\n'
                   '• Время отклика: не более 2 секунд\n'
                   '• Производительность: обработка 1000 запросов в секунду\n'
                   '• Доступность: 99.9% времени работы\n'
                   '• Объём данных: поддержка до 10000 записей',
        'keywords': {
            'время': 'Время выполнения операции: не более {time} секунд',
            'количество': 'Количество обрабатываемых элементов: не менее {count} единиц',
            'объём': 'Объём хранимых данных: до {volume} ГБ',
            'процент': 'Допустимый процент ошибок: не более {percent}%',
            'пользователь': 'Одновременных пользователей: до {users} человек'
        }
    },
    'vague_term': {
        'эффективно': 'коэффициент использования ресурсов не менее 70%',
        'быстро': 'время отклика не более 2 секунд',
        'надёжно': 'время наработки на отказ не менее 1000 часов',
        'удобно': 'время обучения пользователя не более 30 минут',
        'много': 'более 1000 записей',
        'мало': 'менее 5% от общего объёма',
        'производительный': 'обработка 1000 транзакций в секунду',
        'масштабируемый': 'поддержка до 10000 одновременных пользователей',
        'безопасный': 'аутентификация, авторизация, шифрование AES-256'
    },
    'missing_section': {
        'назначение': '1. НАЗНАЧЕНИЕ СИСТЕМЫ\n\n'
                     'Система предназначена для автоматизации бизнес-процессов организации. '
                     'Основные функции системы включают:\n'
                     '• Управление данными и документами\n'
                     '• Автоматизация рабочих процессов\n'
                     '• Формирование отчётности\n'
                     '• Интеграция с внешними системами\n\n'
                     'Система должна обеспечивать надёжное хранение данных и удобный интерфейс для пользователей.',
        
        'цели': '2. ЦЕЛИ СОЗДАНИЯ СИСТЕМЫ\n\n'
               'Цели создания системы:\n'
               '• Повышение эффективности работы на 30%\n'
               '• Сокращение времени обработки данных в 2 раза\n'
               '• Улучшение качества обслуживания пользователей\n'
               '• Автоматизация рутинных операций\n'
               '• Обеспечение целостности и безопасности данных\n\n'
               'Ожидаемые результаты:\n'
               '• Снижение операционных затрат на 25%\n'
               '• Увеличение производительности труда на 40%\n'
               '• Улучшение удовлетворённости пользователей до 90%',
        
        'характеристики': '3. ХАРАКТЕРИСТИКИ ОБЪЕКТА\n\n'
                         'Объект автоматизации обладает следующими характеристиками:\n'
                         '• Количество пользователей: до 1000 человек\n'
                         '• Объём данных: до 10 ТБ\n'
                         '• Интенсивность использования: 24/7\n'
                         '• Критичность: высокая\n'
                         '• Требования к доступности: 99.9%\n\n'
                         'Система должна учитывать все характеристики объекта при проектировании.',
        
        'условия': '4. УСЛОВИЯ ПРИЁМКИ\n\n'
                  'Приёмка системы осуществляется при выполнении следующих условий:\n'
                  '• Все функции работают согласно требованиям\n'
                  '• Проведены все виды тестирования\n'
                  '• Документация полностью соответствует системе\n'
                  '• Персонал обучен работе с системой\n'
                  '• Система работает стабильно в течение 30 дней\n\n'
                  'Критерии приёмки:\n'
                  '• Отсутствие критических ошибок\n'
                  '• Выполнение всех функциональных требований\n'
                  '• Соответствие требованиям производительности',
        
        'порядок контроля': '5. ПОРЯДОК КОНТРОЛЯ\n\n'
                           'Контроль качества системы осуществляется следующим образом:\n'
                           '• Модульное тестирование: покрытие кода не менее 80%\n'
                           '• Интеграционное тестирование: все интерфейсы\n'
                           '• Системное тестирование: все сценарии использования\n'
                           '• Нагрузочное тестирование: пиковые нагрузки\n'
                           '• Приёмочное тестирование: с участием заказчика\n\n'
                           'Периодичность контроля:\n'
                           '• Еженедельно: мониторинг производительности\n'
                           '• Ежемесячно: анализ логов и ошибок\n'
                           '• Ежеквартально: полный аудит системы',
        
        'источники': '6. ИСТОЧНИКИ ФИНАНСИРОВАНИЯ\n\n'
                    'Финансирование проекта осуществляется из следующих источников:\n'
                    '• Собственные средства организации: 60%\n'
                    '• Гранты и субсидии: 20%\n'
                    '• Инвестиции: 20%\n\n'
                    'Общий бюджет проекта: определяется сметой\n'
                    'Сроки финансирования: согласно календарному плану\n\n'
                    'Контроль расходов:\n'
                    '• Ежемесячная отчётность\n'
                    '• Аудит финансовых операций\n'
                    '• Соответствие бюджету проекта'
    }
}

class SmartFixedDocumentGenerator:
    """Умный генератор исправленного документа"""
    
    def __init__(self):
        print("Инициализация умного генератора исправленных документов...")
    
    def generate_smart_text(self, issue: Dict, original_text: str) -> str:
        """Генерирует умный текст на основе типа проблемы"""
        issue_type = issue.get('type', '')
        description = issue.get('description', '').lower()
        suggestion = issue.get('suggestion', '')
        
        # Для missing_metrics
        if issue_type == 'missing_metrics':
            template = SMART_TEMPLATES['missing_metrics']['default']
            
            # Проверяем ключевые слова
            for keyword, template_text in SMART_TEMPLATES['missing_metrics']['keywords'].items():
                if keyword in description:
                    # Подставляем конкретные значения
                    if 'time' in template_text:
                        template_text = template_text.replace('{time}', '2')
                    if 'count' in template_text:
                        template_text = template_text.replace('{count}', '1000')
                    if 'volume' in template_text:
                        template_text = template_text.replace('{volume}', '10')
                    if 'percent' in template_text:
                        template_text = template_text.replace('{percent}', '5')
                    if 'users' in template_text:
                        template_text = template_text.replace('{users}', '1000')
                    return template_text
            
            return template
        
        # Для vague_term
        if issue_type == 'vague_term':
            for word, replacement in SMART_TEMPLATES['vague_term'].items():
                if word in description:
                    return replacement
            return suggestion if suggestion else 'уточните конкретные параметры'
        
        # Для missing_section
        if issue_type == 'missing_section':
            for section_key, section_text in SMART_TEMPLATES['missing_section'].items():
                if section_key in description:
                    return section_text
            return suggestion if suggestion else 'добавьте соответствующий раздел'
        
        # Для passive_voice
        if issue_type == 'passive_voice':
            return 'Система обеспечивает: [конкретные действия с метриками]'
        
        # Для contradiction
        if issue_type == 'contradiction':
            return 'Уточните требования: устраните противоречия в описании'
        
        # По умолчанию возвращаем suggestion
        return suggestion if suggestion else 'требуется уточнение'
    
    def generate(self, original_text: str, improvements: list, output_path: str) -> str:
        """Генерирует умный исправленный документ"""
        doc = Document()
        
        # Заголовок
        title = doc.add_heading('Исправленное техническое задание', 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        # Разбиваем текст на абзацы
        paragraphs = clean_text(original_text).split('\n\n')
        
        # Создаём словарь улучшений по номерам строк
        improvements_by_line = {}
        for imp in improvements:
            line_num = imp.get('line_number', 0)
            improvements_by_line[line_num] = imp
        
        # Добавляем абзацы
        for i, para_text in enumerate(paragraphs, 1):
            if not para_text.strip():
                continue
            
            # Проверяем есть ли улучшение для этого абзаца
            if i in improvements_by_line:
                improvement = improvements_by_line[i]
                
                # Генерируем умный текст
                smart_text = self.generate_smart_text(improvement, para_text)
                
                # Добавляем исправленный текст
                para = doc.add_paragraph()
                run = para.add_run(clean_text(smart_text))
                run.font.size = Pt(12)
                run.font.color.rgb = RGBColor(0, 128, 0)  # Зелёный цвет для исправлений
                
                # Добавляем комментарий об изменении
                comment_para = doc.add_paragraph()
                comment_run = comment_para.add_run('[Исправлено: ' + improvement.get('reason', '') + ']')
                comment_run.font.size = Pt(9)
                comment_run.font.color.rgb = RGBColor(128, 128, 128)
                comment_run.italic = True
                
            else:
                # Обычный абзац без изменений
                para = doc.add_paragraph()
                run = para.add_run(clean_text(para_text))
                run.font.size = Pt(12)
        
        # Сохраняем
        doc.save(output_path)
        
        return output_path

def generate_fixed_document(original_text, improvements, output_path):
    '''Generate fixed document'''
    return SmartFixedDocumentGenerator().generate(original_text, improvements, output_path)

