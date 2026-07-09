# -*- coding: utf-8 -*-
"""
Матрица трассировки требований
"""

from typing import Dict, List, Any

class TraceabilityMatrix:
    """Управление матрицей трассировки"""
    
    def __init__(self):
        self.matrix = {}
    
    def create_matrix(self, requirements: list) -> dict:
        """
        Создать матрицу трассировки
        """
        matrix = {
            "requirements": [],
            "connections": [],
            "coverage": 0.0,
            "orphans": [],
            "statistics": {}
        }
        
        # Анализируем требования
        for req in requirements:
            req_id = req.get("id", f"REQ_{len(matrix['requirements'])}")
            matrix["requirements"].append({
                "id": req_id,
                "text": req.get("text", ""),
                "type": self._detect_type(req.get("text", "")),
                "section": req.get("section", "Unknown"),
                "linked_to": [],
                "linked_from": []
            })
        
        # Находим связи
        matrix["connections"] = self._find_connections(matrix["requirements"])
        
        # Считаем покрытие
        total_req = len(matrix["requirements"])
        connected_req = len(set([c["from"] for c in matrix["connections"]] + 
                                [c["to"] for c in matrix["connections"]]))
        matrix["coverage"] = (connected_req / total_req * 100) if total_req > 0 else 0
        
        # Находим сирот (не связанные требования)
        connected_ids = set([c["from"] for c in matrix["connections"]] + 
                           [c["to"] for c in matrix["connections"]])
        matrix["orphans"] = [r["id"] for r in matrix["requirements"] 
                            if r["id"] not in connected_ids]
        
        # Статистика
        matrix["statistics"] = {
            "total_requirements": total_req,
            "connected_requirements": connected_req,
            "orphan_requirements": total_req - connected_req,
            "total_connections": len(matrix["connections"]),
            "coverage_percent": round(matrix["coverage"], 2)
        }
        
        return matrix
    
    def _detect_type(self, text: str) -> str:
        """Определить тип требования"""
        text_lower = text.lower()
        
        if any(word in text_lower for word in ["функционал", "функция", "должен"]):
            return "functional"
        elif any(word in text_lower for word in ["производительность", "скорость", "время"]):
            return "performance"
        elif any(word in text_lower for word in ["интерфейс", "экран", "кнопка"]):
            return "interface"
        elif any(word in text_lower for word in ["безопасность", "защита", "доступ"]):
            return "security"
        else:
            return "other"
    
    def _find_connections(self, requirements: list) -> list:
        """Найти связи между требованиями"""
        connections = []
        
        for i, req1 in enumerate(requirements):
            for j, req2 in enumerate(requirements):
                if i >= j:
                    continue
                
                # Ищем ссылки по ID
                if req2["id"] in req1["text"]:
                    connections.append({
                        "from": req1["id"],
                        "to": req2["id"],
                        "type": "references"
                    })
                
                # Ищем связи по ключевым словам
                if self._are_related(req1["text"], req2["text"]):
                    connections.append({
                        "from": req1["id"],
                        "to": req2["id"],
                        "type": "related"
                    })
        
        return connections
    
    def _are_related(self, text1: str, text2: str) -> bool:
        """Проверить связаны ли требования"""
        # Простая эвристика - общие слова
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        common_words = words1.intersection(words2)
        important_words = {w for w in common_words if len(w) > 4}
        
        return len(important_words) >= 2

# Global instance
traceability_matrix = TraceabilityMatrix()



