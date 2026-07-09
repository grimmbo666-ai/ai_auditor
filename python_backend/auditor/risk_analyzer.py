# -*- coding: utf-8 -*-
"""
Анализ рисков проекта
"""

from typing import Dict, List, Any

class RiskAnalyzer:
    """Анализ рисков"""
    
    def analyze_risks(self, requirements: list) -> dict:
        """
        Проанализировать риски по требованиям
        """
        risks = []
        
        for req in requirements:
            req_risks = self._analyze_requirement_risks(req)
            risks.extend(req_risks)
        
        # Считаем общую оценку рисков
        total_risks = len(risks)
        high_risks = len([r for r in risks if r["severity"] == "high"])
        medium_risks = len([r for r in risks if r["severity"] == "medium"])
        low_risks = len([r for r in risks if r["severity"] == "low"])
        
        risk_score = (high_risks * 3 + medium_risks * 2 + low_risks * 1)
        max_score = total_risks * 3 if total_risks > 0 else 1
        risk_level = round((risk_score / max_score) * 100, 2)
        
        return {
            "risks": risks,
            "summary": {
                "total_risks": total_risks,
                "high_risks": high_risks,
                "medium_risks": medium_risks,
                "low_risks": low_risks,
                "risk_score": risk_level,
                "risk_level": self._get_risk_level_name(risk_level)
            }
        }
    
    def _analyze_requirement_risks(self, requirement: Dict) -> list:
        """Анализ рисков для одного требования"""
        risks = []
        text = requirement.get("text", "").lower()
        
        # Риск 1: Неопределённость
        if self._has_ambiguity(text):
            risks.append({
                "id": f"RISK_{requirement.get('id', 'Unknown')}_1",
                "requirement_id": requirement.get("id", "Unknown"),
                "type": "ambiguity",
                "description": "Требование содержит неопределённые формулировки",
                "severity": "medium",
                "impact": "Возможна неверная интерпретация требования",
                "mitigation": "Уточнить формулировку, добавить конкретные критерии"
            })
        
        # Риск 2: Сложность реализации
        if self._is_complex(text):
            risks.append({
                "id": f"RISK_{requirement.get('id', 'Unknown')}_2",
                "requirement_id": requirement.get("id", "Unknown"),
                "type": "complexity",
                "description": "Требование может быть сложным для реализации",
                "severity": "high",
                "impact": "Увеличение сроков и стоимости разработки",
                "mitigation": "Разбить требование на подзадачи, провести оценку"
            })
        
        # Риск 3: Зависимости
        if self._has_dependencies(text):
            risks.append({
                "id": f"RISK_{requirement.get('id', 'Unknown')}_3",
                "requirement_id": requirement.get("id", "Unknown"),
                "type": "dependency",
                "description": "Требование имеет внешние зависимости",
                "severity": "medium",
                "impact": "Риск задержек из-за внешних факторов",
                "mitigation": "Выявить все зависимости, согласовать сроки"
            })
        
        # Риск 4: Тестируемость
        if not self._is_testable(text):
            risks.append({
                "id": f"RISK_{requirement.get('id', 'Unknown')}_4",
                "requirement_id": requirement.get("id", "Unknown"),
                "type": "testability",
                "description": "Требование сложно протестировать",
                "severity": "medium",
                "impact": "Невозможно проверить выполнение требования",
                "mitigation": "Добавить измеримые критерии приёмки"
            })
        
        return risks
    
    def _has_ambiguity(self, text: str) -> bool:
        """Проверить на неопределённость"""
        ambiguous_words = ["быстро", "качественно", "удобно", "оптимально",
                          "современный", "надёжный", "эффективный"]
        return any(word in text for word in ambiguous_words)
    
    def _is_complex(self, text: str) -> bool:
        """Проверить на сложность"""
        complex_words = ["интеграция", "миграция", "автоматически", 
                        "интеллектуальный", "адаптивный"]
        return any(word in text for word in complex_words)
    
    def _has_dependencies(self, text: str) -> bool:
        """Проверить на зависимости"""
        dependency_words = ["внешняя", "сторонняя", "api", "интеграция",
                           "сервис", "библиотека", "фреймворк"]
        return any(word in text for word in dependency_words)
    
    def _is_testable(self, text: str) -> bool:
        """Проверить на тестируемость"""
        testable_words = ["должен", "не менее", "не более", "секунд", 
                         "процентов", "%", "раз", "раз в"]
        return any(word in text for word in testable_words)
    
    def _get_risk_level_name(self, score: float) -> str:
        """Получить название уровня риска"""
        if score >= 70:
            return "critical"
        elif score >= 40:
            return "high"
        elif score >= 20:
            return "medium"
        else:
            return "low"

# Global instance
risk_analyzer = RiskAnalyzer()



