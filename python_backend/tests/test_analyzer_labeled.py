"""Мини-корпус размеченных примеров для rule-based анализатора.

Каждый случай — абзац с ожидаемыми типами замечаний. Набор намеренно
маленький и честный: он фиксирует текущее поведение правил и не даёт
анализатору молча деградировать. Расширяйте корпус реальными (обезличенными)
фрагментами ТЗ вместе с ожидаемыми типами.
"""
import pytest

from auditor.analyzer import AIAnalyzer


@pytest.fixture(scope="module")
def analyzer():
    return AIAnalyzer()


def types_of(issues):
    return {issue["type"] for issue in issues}


@pytest.mark.parametrize(
    "paragraph,expected_types",
    [
        # Нечёткий термин «быстро» без измеримого времени
        ("Система должна быстро обрабатывать запросы пользователей.", {"vague_term", "missing_metrics"}),
        # Нечёткий термин «современный»
        (
            "Система должна использовать современный интерфейс для ежедневной работы пользователей.",
            {"vague_term", "missing_metrics"},
        ),
        # Нет ни одного числа при «система должна» и длине > 30
        (
            "Система должна обеспечивать хранение документов в течение длительного времени без указания сроков и объёмов хранения вообще.",
            {"missing_metrics"},
        ),
        # Прямое противоречие порогов
        (
            "Время отклика должно быть не более 2 секунд и не менее 5 секунд одновременно.",
            {"contradiction"},
        ),
    ],
)
def test_paragraph_rules_on_labeled_cases(analyzer, paragraph, expected_types):
    issues = analyzer._analyze_paragraph(paragraph, 1)
    assert types_of(issues) == expected_types


def test_clean_measurable_requirement_has_no_paragraph_issues(analyzer):
    paragraph = "Система должна обрабатывать не менее 1000 запросов в секунду."
    assert analyzer._analyze_paragraph(paragraph, 1) == []


def test_document_level_checks_on_sparse_text(analyzer):
    result = analyzer.analyze("Система работает.")
    found_types = types_of(result["issues"])
    # Нет разделов «Назначение», «Цели» и т.д., документ слишком короткий
    assert "missing_section" in found_types
    assert "too_short" in found_types
    assert 0 <= result["quality_score"] <= 10
