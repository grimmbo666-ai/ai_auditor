# -*- coding: utf-8 -*-
"""
Улучшенный AI-анализатор технических заданий
"""

from typing import Dict, List
import re

class AIAnalyzer:
    """AI-анализатор качества ТЗ"""
    
    def __init__(self):
        print("Инициализация улучшенного анализатора...")
        print("Загрузка правил и паттернов...")
    
    def analyze(self, text: str) -> Dict:
        """Полный анализ документа"""
        print("\nНачинаю детальный анализ...")
        issues = []
        
        # Разбиваем на абзацы
        paragraphs = text.split('\n\n')
        print(f"Найдено абзацев: {len(paragraphs)}")
        
        # Анализируем каждый абзац
        for i, para in enumerate(paragraphs, 1):
            para_issues = self._analyze_paragraph(para, i)
            issues.extend(para_issues)
        
        # Проверки на уровне документа
        issues.extend(self._document_level_checks(text, paragraphs))
        
        # Убираем дубликаты
        seen = set()
        unique_issues = []
        for issue in issues:
            key = f"{issue.get('description', '')[:50]}_{issue.get('line_number', 0)}"
            if key not in seen:
                seen.add(key)
                unique_issues.append(issue)
        
        print(f"Найдено {len(unique_issues)} уникальных проблем")
        quality_score = self._calculate_score(len(unique_issues), len(text.split()))
        
        return {
            'issues': unique_issues,
            'quality_score': quality_score,
            'stats': {
                'paragraphs': len(paragraphs),
                'words': len(text.split()),
                'issues_count': len(unique_issues)
            }
        }
    
    def _analyze_paragraph(self, paragraph: str, line_num: int) -> list:
        """Анализ одного абзаца"""
        issues = []
        para_lower = paragraph.lower().strip()
        
        if not para_lower or len(para_lower) < 10:
            return issues
        
        # 1. Поиск нечётких формулировок (УЛУЧШЕНО!)
        vague_words = {
            'эффективно': 'Замените на конкретный показатель: «коэффициент использования ресурсов не менее 70%»',
            'быстро': 'Укажите конкретное время: «время отклика не более 2 секунд»',
            'надёжно': 'Определите метрики надёжности: «время наработки на отказ не менее 1000 часов»',
            'удобно': 'Опишите критерии удобства: «время обучения пользователя не более 30 минут»',
            'современный': 'Укажите конкретные технологии: «использование REST API, OAuth 2.0, JWT»',
            'много': 'Укажите число: «более 1000 записей»',
            'мало': 'Укажите число: «менее 5% от общего объёма»',
            'хороший': 'Замените на измеримый критерий: «оценка удовлетворённости не менее 8 из 10»',
            'качественный': 'Определите критерии качества: «соответствие ГОСТ, отсутствие критических ошибок»',
            'оптимальный': 'Укажите параметры оптимизации: «минимизация затрат на 15% при сохранении качества»',
            'гибкий': 'Опишите конкретные возможности: «поддержка настройки параметров без перекомпиляции»',
            'масштабируемый': 'Укажите параметры: «поддержка до 10000 одновременных пользователей»',
            'безопасный': 'Перечислите меры: «аутентификация, авторизация, шифрование AES-256»',
            'производительный': 'Добавьте метрики: «обработка 1000 транзакций в секунду»',
            'доступный': 'Укажите uptime: «доступность системы не менее 99.9%»',
            'интуитивный': 'Добавьте критерии: «новый пользователь начинает работу без инструкции»',
            'универсальный': 'Опишите поддерживаемые форматы: «поддержка PDF, DOCX, XLSX, CSV»',
            'интегрированный': 'Перечислите системы: «интеграция с 1С, SAP, Oracle через API»',
            'автоматический': 'Укажите степень: «полная автоматизация 80% рутинных операций»',
            'интеллектуальный': 'Опишите функции: «анализ данных, прогнозирование, рекомендации»'
        }
        
        for word, fix in vague_words.items():
            if word in para_lower:
                sentences = re.split(r'[.!?]', paragraph)
                for sent in sentences:
                    if word in sent.lower():
                        issues.append({
                            'type': 'vague_term',
                            'severity': 'warning',
                            'description': f"Абзац {line_num}: Нечёткая формулировка '{word}'",
                            'location': sent.strip(),
                            'suggestion': fix,
                            'line_number': line_num
                        })
                break
        
        # 2. Проверка на отсутствие конкретики (УЛУЧШЕНО!)
        if any(x in para_lower for x in ['система должна', 'необходимо обеспечить', 'требуется']):
            numbers = re.findall(r'\d+', paragraph)
            if len(numbers) == 0 and len(paragraph) > 30:
                issues.append({
                    'type': 'missing_metrics',
                    'severity': 'info',
                    'description': f"Абзац {line_num}: Нет конкретных метрик",
                    'location': paragraph[:100].strip() + '...' if len(paragraph) > 100 else paragraph.strip(),
                    'suggestion': 'Добавьте конкретные числа: время, количество, объём, проценты',
                    'line_number': line_num
                })
        
        # 3. Проверка на пассивный залог
        if re.search(r'\b(должен|необходимо|требуется|следует)\b', para_lower):
            if not re.search(r'\d+(\s*(секунд|минут|часов|процент|пользователей|записей))?', para_lower):
                issues.append({
                    'type': 'passive_voice',
                    'severity': 'info',
                    'description': f"Абзац {line_num}: Пассивный залог без метрик",
                    'location': paragraph[:80].strip(),
                    'suggestion': 'Добавьте измеримые критерии или замените на активный залог',
                    'line_number': line_num
                })
        
        # 4. Проверка на противоречия
        if 'не более' in para_lower and 'не менее' in para_lower:
            issues.append({
                'type': 'contradiction',
                'severity': 'critical',
                'description': f"Абзац {line_num}: Возможное противоречие",
                'location': paragraph.strip(),
                'suggestion': 'Проверьте: одновременно "не более" и "не менее" могут конфликтовать',
                'line_number': line_num
            })
        
        return issues
    
    def _document_level_checks(self, text: str, paragraphs: List[str]) -> list:
        """Проверки на уровне всего документа"""
        issues = []
        text_lower = text.lower()
        
        # 1. Проверка обязательных разделов (УЛУЧШЕНО!)
        required_sections = {
            'назначение': ('Раздел "Назначение"', 'Добавьте раздел с описанием назначения системы'),
            'цели': ('Раздел "Цели"', 'Добавьте раздел с целями создания системы'),
            'требования': ('Раздел "Требования"', 'Добавьте раздел с требованиями к системе'),
            'характеристики': ('Раздел "Характеристики"', 'Добавьте раздел с характеристиками объекта'),
            'условия': ('Раздел "Условия"', 'Добавьте раздел с условиями приёмки'),
            'порядок': ('Раздел "Порядок контроля"', 'Добавьте раздел с порядком контроля и приёмки'),
            'источники': ('Раздел "Источники"', 'Добавьте раздел с источниками финансирования')
        }
        
        for keyword, (section_name, recommendation) in required_sections.items():
            if keyword not in text_lower:
                issues.append({
                    'type': 'missing_section',
                    'severity': 'info',
                    'description': f"Отсутствует: {section_name}",
                    'location': 'Весь документ',
                    'suggestion': recommendation,
                    'line_number': 0
                })
        
        # 2. Проверка на противоречия валют
        if 'руб' in text_lower and ('usd' in text_lower or 'доллар' in text_lower or 'usd' in text):
            issues.append({
                'type': 'contradiction',
                'severity': 'critical',
                'description': 'Смешение валют: рубли и USD',
                'location': 'Весь документ',
                'suggestion': 'Укажите одну валюту или курс конвертации (RUB/USD)',
                'line_number': 0
            })
        
        # 3. Проверка наличия количественных показателей
        if 'техническое задание' in text_lower or 'тз' in text_lower:
            if not re.search(r'\d+\s*(секунд|минут|часов|пользователей|записей|процент|%)', text_lower):
                issues.append({
                    'type': 'missing_metrics',
                    'severity': 'warning',
                    'description': 'Отсутствуют количественные показатели',
                    'location': 'Весь документ',
                    'suggestion': 'Добавьте метрики: время отклика, количество пользователей, объём данных',
                    'line_number': 0
                })
        
        # 4. Проверка сроков
        if any(x in text_lower for x in ['срок', 'этап', 'календарный план']):
            if not re.search(r'\d+\s*(день|дней|месяц|месяцев|неделя|недель)', text_lower):
                issues.append({
                    'type': 'missing_deadlines',
                    'severity': 'warning',
                    'description': 'Отсутствуют конкретные сроки',
                    'location': 'Раздел "Сроки"',
                    'suggestion': 'Добавьте сроки: «Этап 1: 2 месяца», «Этап 2: 14 дней»',
                    'line_number': 0
                })
        
        # 5. Проверка на наличие чисел в большом документе
        all_numbers = re.findall(r'\d+', text)
        if len(all_numbers) < 5 and len(text.split()) > 200:
            issues.append({
                'type': 'missing_metrics',
                'severity': 'critical',
                'description': 'Критически мало количественных показателей',
                'location': 'Весь документ',
                'suggestion': 'Добавьте минимум 10 количественных показателей: метрики, сроки, объёмы',
                'line_number': 0
            })
        
        # 6. Проверка полноты описания
        total_words = len(text.split())
        if total_words < 500:
            issues.append({
                'type': 'too_short',
                'severity': 'warning',
                'description': 'Документ слишком короткий',
                'location': 'Весь документ',
                'suggestion': f'Объём {total_words} слов. Рекомендуется минимум 1000 слов для полноценного ТЗ',
                'line_number': 0
            })
        
        # 7. Проверка наличия приложений
        if 'приложени' not in text_lower and total_words > 1000:
            issues.append({
                'type': 'missing_appendices',
                'severity': 'info',
                'description': 'Отсутствуют приложения',
                'location': 'Весь документ',
                'suggestion': 'Добавьте приложения: глоссарий, схемы, таблицы, примеры',
                'line_number': 0
            })
        
        return issues
    
    def _calculate_score(self, num_issues: int, num_words: int) -> float:
        """Расчёт оценки качества (УЛУЧШЕНО!)"""
        base_score = 10.0
        
        # Штраф за проблемы (более гибкий)
        critical_penalty = num_issues * 0.5  # Увеличен штраф
        
        # Бонус за объём (но не слишком большой)
        if num_words > 500:
            base_score += 0.5
        if num_words > 1000:
            base_score += 0.5
        if num_words > 2000:
            base_score += 0.5
        
        # Штраф за слишком короткий текст
        if num_words < 300:
            base_score -= 1.0
        
        score = max(0, base_score - critical_penalty)
        return round(min(score, 10), 1)

def analyze_quality(text):
    '''Анализ качества текста'''
    return AIAnalyzer().analyze(text)

