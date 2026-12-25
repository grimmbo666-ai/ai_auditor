# -*- coding: utf-8 -*-
"""
Генерация тестов из требований
"""

import re
from typing import Dict, List, Any

class TestGenerator:
    """Генерация тест-кейсов"""
    
    def generate_tests(self, requirements: list) -> dict:
        """
        Сгенерировать тесты из требований
        """
        tests = []
        coverage = {
            "total_requirements": len(requirements),
            "testable_requirements": 0,
            "measurable_requirements": 0,
            "partially_testable_requirements": 0,
            "generated_tests": 0,
            "untestable": []
        }

        for req in requirements:
            level = self._classify_testability(req.get("text", ""))
            test_case = self._generate_test_for_requirement(req, level)
            if test_case:
                tests.append(test_case)
                coverage["testable_requirements"] += 1
                if level == "measurable":
                    coverage["measurable_requirements"] += 1
                else:
                    coverage["partially_testable_requirements"] += 1
                coverage["generated_tests"] += 1
            else:
                coverage["untestable"].append({
                    "id": req.get("id", "Unknown"),
                    "reason": "Требование недостаточно конкретное: нет проверяемого действия или критерия"
                })

        total = coverage["total_requirements"]
        weighted = coverage["measurable_requirements"] + 0.5 * coverage["partially_testable_requirements"]
        coverage["testability_percent"] = round((weighted / total * 100) if total > 0 else 0, 2)
        
        return {
            "tests": tests,
            "coverage": coverage
        }
    
    def _classify_testability(self, text: str):
        """Классифицировать тестируемость требования.

        measurable — есть измеримый критерий (числа/пороги/сроки): полный тест.
        draft — есть проверяемое действие, но нет измеримого критерия:
                черновой тест с пометкой о необходимости уточнения приёмки.
        None — фрагмент/заголовок без проверяемого содержания.
        """
        lowered = text.lower()
        measurable = bool(re.search(
            r"\d|не менее|не более|в течение(\s+\d+)?|секунд|минут|процент|%",
            lowered,
        ))
        verifiable = bool(re.search(
            r"должен|должна|должно|должны|обязан|обеспечивает|обеспечивать|"
            r"осуществляет|осуществлять|предназначен|обрабатыва|хранит|предоставля|выполняет",
            lowered,
        )) and len(text.strip()) >= 30
        if measurable and verifiable:
            return "measurable"
        if measurable:
            return "measurable"
        if verifiable:
            return "draft"
        return None

    def _generate_test_for_requirement(self, requirement: Dict, level: str = None) -> Dict:
        """Сгенерировать тест для требования"""
        text = requirement.get("text", "")
        req_type = requirement.get("type", "functional")

        if level is None:
            level = self._classify_testability(text)
        if level is None:
            return None

        is_draft = level == "draft"
        test = {
            "id": f"TEST_{requirement.get('id', 'Unknown')}",
            "requirement_id": requirement.get("id", "Unknown"),
            "title": f"Проверка: {requirement.get('title', 'Требование')}",
            "description": text,
            "type": req_type,
            "coverage_level": level,
            "needs_clarification": is_draft,
            "preconditions": self._extract_preconditions(text),
            "steps": self._generate_steps(text, req_type, is_draft),
            "expected_result": self._generate_expected_result(text, req_type, is_draft),
            "priority": self._determine_priority(text, req_type)
        }

        return test

    def _is_testable(self, text: str) -> bool:
        """Совместимость: есть ли хоть черновой проверяемый тест."""
        return self._classify_testability(text) is not None
    
    def _extract_preconditions(self, text: str) -> List[str]:
        """Извлечь предусловия"""
        preconditions = []
        
        if "при" in text.lower():
            preconditions.append("Система находится в рабочем состоянии")
        else:
            preconditions.append("Система запущена")
        
        return preconditions
    
    def _generate_steps(self, text: str, req_type: str, is_draft: bool = False) -> List[str]:
        """Сгенерировать шаги теста"""
        steps = [
            "Открыть систему",
            "Подготовить данные, соответствующие требованию",
            "Выполнить действие согласно требованию",
            "Зафиксировать фактический результат",
        ]
        if is_draft:
            steps.append("Сформулировать измеримый критерий приёмки и согласовать его до тестирования")
        else:
            steps.append("Сравнить фактический результат с измеримым критерием из требования")
        return steps
    
    def _generate_expected_result(self, text: str, req_type: str, is_draft: bool = False) -> str:
        """Сгенерировать ожидаемый результат"""
        if is_draft:
            return "Поведение соответствует требованию; измеримый критерий приёмки нужно уточнить в ТЗ"
        if req_type == "functional":
            return "Система выполняет требование корректно"
        elif req_type == "performance":
            return "Производительность соответствует требованию"
        elif req_type == "interface":
            return "Интерфейс отображается корректно"
        else:
            return "Требование выполнено"
    
    def _determine_priority(self, text: str, req_type: str) -> str:
        """Определить приоритет теста"""
        critical_words = ["критический", "обязательно", "безопасность"]
        high_words = ["важный", "высокий", "приоритет"]
        
        text_lower = text.lower()
        
        if any(word in text_lower for word in critical_words):
            return "critical"
        elif any(word in text_lower for word in high_words):
            return "high"
        else:
            return "medium"

# Global instance
test_generator = TestGenerator()



