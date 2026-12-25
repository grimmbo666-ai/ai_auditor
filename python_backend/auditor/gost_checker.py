# -*- coding: utf-8 -*-
"""
Модуль проверки по ГОСТ
ГОСТ 19.201-78 - Требования к ТЗ
ГОСТ 34.602-89 - ТЗ на создание АС
"""

GOST_19_201_SECTIONS = {
    'Общие сведения': {
        'required': True,
        'description': 'Раздел 1. Общие сведения',
        'items': [
            'Полное наименование системы',
            'Краткое наименование системы',
            'Организация разработчик',
            'Основание для разработки'
        ]
    },
    'Назначение и цели': {
        'required': True,
        'description': 'Раздел 2. Назначение и цели',
        'items': [
            'Назначение системы',
            'Цели создания системы',
            'Характеристика объектов автоматизации'
        ]
    },
    'Характеристика объектов': {
        'required': True,
        'description': 'Раздел 3. Характеристика объектов',
        'items': [
            'Краткое описание объектов',
            'Оценка эффективности'
        ]
    },
    'Требования к системе': {
        'required': True,
        'description': 'Раздел 4. Требования к системе',
        'items': [
            'Требования к функциям',
            'Требования к надёжности',
            'Требования к безопасности',
            'Требования к эргономике',
            'Требования к транспортировке',
            'Требования к маркировке и упаковке'
        ]
    },
    'Состав и содержание работ': {
        'required': True,
        'description': 'Раздел 5. Состав и содержание работ',
        'items': [
            'Перечень работ',
            'Организация работ',
            'Сроки выполнения'
        ]
    },
    'Порядок контроля': {
        'required': True,
        'description': 'Раздел 6. Порядок контроля',
        'items': [
            'Виды испытаний',
            'Общие требования к контролю',
            'Состав испытаний',
            'Сроки испытаний'
        ]
    },
    'Требования к документации': {
        'required': False,
        'description': 'Раздел 8. Требования к документации',
        'items': [
            'Перечень документов',
            'Требования к оформлению'
        ]
    }
}

GOST_34_602_SECTIONS = {
    'Общие сведения': {
        'required': True,
        'description': 'Раздел 1. Общие сведения',
        'items': [
            'Полное наименование системы',
            'Краткое наименование',
            'Планируемые сроки начала и окончания работ',
            'Основание для разработки',
            'Плановый срок ввода в эксплуатацию'
        ]
    },
    'Назначение и цели': {
        'required': True,
        'description': 'Раздел 2. Назначение и цели',
        'items': [
            'Наименование и краткая характеристика объекта',
            'Назначение системы',
            'Цели создания системы',
            'Характеристика объектов автоматизации'
        ]
    },
    'Характеристика объектов': {
        'required': True,
        'description': 'Раздел 3. Характеристика объектов',
        'items': [
            'Краткое описание объектов',
            'Оценка эффективности',
            'Требования к системе'
        ]
    },
    'Требования к системе': {
        'required': True,
        'description': 'Раздел 4. Требования к системе',
        'items': [
            'Требования к функциям',
            'Требования к численности и квалификации',
            'Требования к надёжности',
            'Требования к безопасности',
            'Требования к эргономике',
            'Требования к транспортировке',
            'Требования к эксплуатации',
            'Требования к сохранности',
            'Требования к патентам и лицензиям'
        ]
    },
    'Состав и содержание работ': {
        'required': True,
        'description': 'Раздел 5. Состав и содержание работ',
        'items': [
            'Перечень этапов работ',
            'Содержание работ',
            'Виды испытаний'
        ]
    },
    'Порядок контроля': {
        'required': True,
        'description': 'Раздел 6. Порядок контроля',
        'items': [
            'Виды испытаний',
            'Общие требования к контролю',
            'Состав испытаний'
        ]
    },
    'Требования к подготовке объекта': {
        'required': True,
        'description': 'Раздел 7. Требования к подготовке объекта',
        'items': [
            'Требования к персоналу',
            'Требования к помещению',
            'Требования к оборудованию'
        ]
    },
    'Требования к документации': {
        'required': False,
        'description': 'Раздел 8. Требования к документации',
        'items': [
            'Перечень документов',
            'Требования к оформлению'
        ]
    }
}

def check_gost_compliance(text: str, gost_type: str = '19.201') -> dict:
    """
    Проверка соответствия текста требованиям ГОСТ
    
    Args:
        text: Текст документа
        gost_type: '19.201' или '34.602'
    
    Returns:
        Словарь с результатами проверки
    """
    if gost_type == '34.602':
        sections = GOST_34_602_SECTIONS
    else:
        sections = GOST_19_201_SECTIONS
    
    text_lower = text.lower()
    issues = []
    found_sections = []
    missing_sections = []
    total_required_items = 0
    found_required_items = 0
    
    # Проверяем наличие разделов
    for key, section_data in sections.items():
        keywords = key.split()
        found = False
        
        for keyword in keywords:
            if keyword.lower() in text_lower:
                found = True
                break
        
        if found:
            found_sections.append(section_data['description'])
            
            # Проверяем наличие подразделов
            if section_data['required']:
                total_required_items += len(section_data['items'])
            for item in section_data['items']:
                item_lower = item.lower()
                item_keywords = item_lower.split()[:2]
                
                item_found = False
                for kw in item_keywords:
                    if kw in text_lower:
                        item_found = True
                        break
                
                if item_found and section_data['required']:
                    found_required_items += 1
                elif not item_found and section_data['required']:
                    issues.append({
                        'type': 'gost_missing_item',
                        'severity': 'warning',
                        'description': f"Отсутствует: {section_data['description']}: {item}",
                        'location': f"Раздел {section_data['description']}",
                        'suggestion': f"Добавить: {item}",
                        'gost': f"ГОСТ {gost_type}",
                        'line_number': 0
                    })
        else:
            if section_data['required']:
                missing_sections.append(section_data['description'])
                issues.append({
                    'type': 'gost_missing_section',
                    'severity': 'critical',
                    'description': f"Отсутствует обязательный раздел: {section_data['description']}",
                    'location': 'Весь документ',
                    'suggestion': f"Добавить раздел {section_data['description']} согласно ГОСТ {gost_type}",
                    'gost': f"ГОСТ {gost_type}",
                    'line_number': 0
                })
    
    # Проверяем специфические требования ГОСТ
    gost_issues = _check_gost_specific_requirements(text_lower, gost_type)
    issues.extend(gost_issues)
    
    missing_items = total_required_items - found_required_items
    section_ratio = len(found_sections) / len(sections) if sections else 0
    item_ratio = found_required_items / total_required_items if total_required_items else 0
    # 100% — только если найдены и все разделы, и все обязательные пункты разделов
    compliance_score = round((0.6 * section_ratio + 0.4 * item_ratio) * 100, 1)

    return {
        'gost_type': gost_type,
        'total_sections': len(sections),
        'found_sections': len(found_sections),
        'missing_sections': len(missing_sections),
        'found_section_names': found_sections,
        'missing_section_names': missing_sections,
        'total_items': total_required_items,
        'found_items': found_required_items,
        'missing_items': missing_items,
        'issues': issues,
        'compliance_score': compliance_score
    }

def _check_gost_specific_requirements(text_lower: str, gost_type: str) -> list:
    """Проверяет специфические требования ГОСТ"""
    issues = []
    
    import re
    
    # Проверка наличия количественных показателей
    if not re.search(r'\d+\s*(процентов|процента|процент|%)', text_lower):
        issues.append({
            'type': 'gost_requirement',
            'severity': 'warning',
            'description': 'Отсутствуют количественные показатели (проценты)',
            'location': 'Раздел Требования к системе',
            'suggestion': 'Добавить количественные показатели не менее 30 процентов',
            'gost': f'ГОСТ {gost_type}',
            'line_number': 0
        })
    
    # Проверка наличия сроков
    if 'срок' not in text_lower and 'дата' not in text_lower:
        issues.append({
            'type': 'gost_requirement',
            'severity': 'warning',
            'description': 'Отсутствуют сроки выполнения',
            'location': 'Раздел Состав и содержание работ',
            'suggestion': 'Добавить сроки выполнения не позднее 1000 дней',
            'gost': f'ГОСТ {gost_type}',
            'line_number': 0
        })
    
    # Проверка наличия требований к надёжности
    if 'надёжност' not in text_lower and 'надежност' not in text_lower:
        issues.append({
            'type': 'gost_requirement',
            'severity': 'critical',
            'description': 'Отсутствуют требования к надёжности',
            'location': 'Раздел Требования к системе',
            'suggestion': 'Добавить требования к надёжности системы',
            'gost': f'ГОСТ {gost_type}',
            'line_number': 0
        })
    
    # Проверка наличия требований к безопасности
    if 'безопасност' not in text_lower and 'защищенност' not in text_lower:
        issues.append({
            'type': 'gost_requirement',
            'severity': 'info',
            'description': 'Отсутствуют требования к безопасности',
            'location': 'Раздел Требования к системе',
            'suggestion': 'Добавить требования к безопасности системы',
            'gost': f'ГОСТ {gost_type}',
            'line_number': 0
        })
    
    return issues

def check_compliance(text, gost_type='19.201'):
    '''Check GOST compliance'''
    return check_gost_compliance(text, gost_type)
