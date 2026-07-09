# -*- coding: utf-8 -*-
"""
Ollama AI Analyzer
Локальный AI анализ без интернета
"""

import requests
import json
from typing import Dict, List, Any

class OllamaAnalyzer:
    """AI-анализатор на базе Ollama"""
    
    def __init__(self, model: str = "llama3.2"):
        self.base_url = "http://localhost:11434"
        self.model = model
        print(f"[OLLAMA] Initialized with model: {model}")
    
    def _check_connection(self) -> bool:
        """Проверка подключения к Ollama"""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    def analyze_document(self, text: str) -> dict:
        """
        Расширенный анализ документа
        """
        if not self._check_connection():
            print("[OLLAMA] Not connected, using fallback")
            return self._fallback_analysis(text)
        
        prompt = f"""
Проанализируй техническое задание и найди проблемы:

{text}

Дай ответ в формате JSON:
{{
    "quality_score": число от 0 до 10,
    "issues": [
        {{"type": "тип проблемы", "severity": "critical|warning|info", "description": "описание"}}
    ],
    "recommendations": ["рекомендация 1", "рекомендация 2"],
    "contradictions": ["противоречие 1", "противоречие 2"],
    "missing_sections": ["отсутствующий раздел 1", "раздел 2"]
}}

Найди:
1. Проблемы с требованиями (неизмеримые, неконкретные)
2. Противоречия между разделами
3. Отсутствующие важные разделы
4. Субъективные оценки ("быстро", "качественно")
5. Проблемы с тестируемостью
"""
        
        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json"
                },
                timeout=120
            )
            
            if response.status_code == 200:
                result = json.loads(response.json()["response"])
                result["ollama_enabled"] = True
                return result
        except Exception as e:
            print(f"[OLLAMA] Analysis error: {e}")
        
        return self._fallback_analysis(text)
    
    def check_smart_requirements(self, text: str) -> list:
        """
        Проверка требований по SMART критериям
        """
        if not self._check_connection():
            return []
        
        prompt = f"""
Проверь требования на соответствие SMART критериям:

{text}

Для каждого требования укажи:
- Specific (конкретность)
- Measurable (измеримость)
- Achievable (достижимость)
- Relevant (релевантность)
- Time-bound (ограниченность по времени)

Верни JSON массив:
[
    {{
        "requirement": "текст требования",
        "specific": true/false,
        "measurable": true/false,
        "achievable": true/false,
        "relevant": true/false,
        "time_bound": true/false,
        "issues": ["проблема 1", "проблема 2"]
    }}
]
"""
        
        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json"
                },
                timeout=120
            )
            
            if response.status_code == 200:
                return json.loads(response.json()["response"])
        except Exception as e:
            print(f"[OLLAMA] SMART check error: {e}")
        
        return []
    
    def find_ambiguities(self, text: str) -> List[str]:
        """
        Поиск двусмысленностей
        """
        if not self._check_connection():
            return []
        
        prompt = f"""
Найди все двусмысленные и неопределённые формулировки:

{text}

Верни JSON массив строк с неопределёнными фразами:
["фраза 1", "фраза 2", "фраза 3"]
"""
        
        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json"
                },
                timeout=120
            )
            
            if response.status_code == 200:
                return json.loads(response.json()["response"])
        except Exception as e:
            print(f"[OLLAMA] Ambiguity check error: {e}")
        
        return []
    
    def suggest_improvements(self, text: str, section: str = "") -> str:
        """
        Генерация улучшений
        """
        if not self._check_connection():
            return ""
        
        prompt = f"""
Предложи конкретные улучшения для раздела ТЗ:

{section}

Текущий текст:
{text}

Предложи улучшенные формулировки которые:
1. Конкретные и измеримые
2. Тестируемые
3. Однозначные
4. Соответствуют ГОСТ

Верни улучшенный текст раздела.
"""
        
        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=120
            )
            
            if response.status_code == 200:
                return response.json()["response"]
        except Exception as e:
            print(f"[OLLAMA] Suggestions error: {e}")
        
        return ""
    
    def _fallback_analysis(self, text: str) -> dict:
        """Резервный анализ если Ollama недоступен"""
        return {
            "quality_score": 5.0,
            "issues": [],
            "recommendations": [],
            "contradictions": [],
            "missing_sections": [],
            "ollama_enabled": False,
            "error": "Ollama not available. Start Ollama with: ollama serve"
        }

