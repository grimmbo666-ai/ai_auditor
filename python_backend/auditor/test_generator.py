# -*- coding: utf-8 -*-
"""
Генерация тестов из требований
"""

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
            "generated_tests": 0,
            "untestable": []
        }
        
        for req in requirements:
            test_case = self._generate_test_for_requirement(req)
            if test_case:
                tests.append(test_case)
                coverage["testable_requirements"] += 1
                coverage["generated_tests"] += 1
            else:
                coverage["untestable"].append({
                    "id": req.get("id", "Unknown"),
                    "reason": "Требование недостаточно конкретное"
                })
        
        coverage["testability_percent"] = round(
            (coverage["testable_requirements"] / coverage["total_requirements"] * 100) 
            if coverage["total_requirements"] > 0 else 0, 2
        )
        
        return {
            "tests": tests,
            "coverage": coverage
        }
    
    def _generate_test_for_requirement(self, requirement: Dict) -> Dict:
        """Сгенерировать тест для требования"""
        text = requirement.get("text", "")
        req_type = requirement.get("type", "functional")
        
        # Проверяем тестируемость
        if not self._is_testable(text):
            return None
        
        test = {
            "id": f"TEST_{requirement.get('id', 'Unknown')}",
            "requirement_id": requirement.get("id", "Unknown"),
            "title": f"Проверка: {requirement.get('title', 'Требование')}",
            "description": text,
            "type": req_type,
            "preconditions": self._extract_preconditions(text),
            "steps": self._generate_steps(text, req_type),
            "expected_result": self._generate_expected_result(text, req_type),
            "priority": self._determine_priority(text, req_type)
        }
        
        return test
    
    def _is_testable(self, text: str) -> bool:
        """Проверить можно ли протестировать требование"""
        # Проверяем на наличие измеримых критериев
        measurable_words = ["должен", "не менее", "не более", "в течение", 
                           "секунд", "минут", "процентов", "%"]
        
        return any(word in text.lower() for word in measurable_words)
    
    def _extract_preconditions(self, text: str) -> List[str]:
        """Извлечь предусловия"""
        preconditions = []
        
        if "при" in text.lower():
            preconditions.append("Система находится в рабочем состоянии")
        else:
            preconditions.append("Система запущена")
        
        return preconditions
    
    def _generate_steps(self, text: str, req_type: str) -> List[str]:
        """Сгенерировать шаги теста"""
        steps = [
            "Открыть систему",
            "Перейти к соответствующему разделу",
            "Выполнить действие согласно требованию",
            "Проверить результат"
        ]
        
        return steps
    
    def _generate_expected_result(self, text: str, req_type: str) -> str:
        """Сгенерировать ожидаемый результат"""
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



