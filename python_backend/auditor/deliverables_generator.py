# -*- coding: utf-8 -*-
"""Generate safe release deliverables from an AI Auditor analysis result.

The generator intentionally avoids inventing business values. When a metric is
missing, it uses placeholders that a BA/PM must fill in.
"""

from __future__ import annotations

import csv
import json
import re
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, List

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor


def clean_text(value: Any) -> str:
    text = str(value or "")
    text = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F-\x9F]", "", text)
    return text.replace("\u2028", " ").replace("\u2029", " ").strip()


def safe_filename(value: str, fallback: str = "document") -> str:
    name = Path(value or fallback).stem
    name = re.sub(r"[^\w\-.а-яА-ЯёЁ ]+", "_", name, flags=re.UNICODE).strip(" ._")
    return name or fallback


def get_findings(analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
    return list(analysis.get("audit", {}).get("findings") or analysis.get("issues") or [])


def get_requirements(analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
    return list(analysis.get("requirements") or analysis.get("traceability", {}).get("requirements") or [])


def get_tests(analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
    return list(analysis.get("tests", {}).get("tests") or [])


def get_risks(analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
    return list(analysis.get("risks", {}).get("risks") or [])


class SafeDeliverablesGenerator:
    """Build corrected DOCX and ZIP audit package without fake metrics."""

    def build_corrected_docx(self, original_text: str, analysis: Dict[str, Any], output_path: Path) -> Path:
        findings = get_findings(analysis)
        requirements = get_requirements(analysis)
        summary = analysis.get("summary", {})

        doc = Document()
        title = doc.add_heading("Рабочая редакция ТЗ после аудита", 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        subtitle = doc.add_paragraph()
        subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
        subtitle.add_run("Сформировано AI Auditor. Значения в квадратных скобках требуют уточнения ответственным аналитиком.").italic = True

        doc.add_heading("1. Резюме аудита", level=1)
        self._add_bullet(doc, f"Индекс качества: {summary.get('quality_score', analysis.get('audit', {}).get('quality_score', '—'))}")
        self._add_bullet(doc, f"Требований найдено: {len(requirements)}")
        self._add_bullet(doc, f"Замечаний найдено: {len(findings)}")
        self._add_bullet(doc, f"Риски: {len(get_risks(analysis))}")
        self._add_bullet(doc, f"Тест-кейсы: {len(get_tests(analysis))}")

        doc.add_heading("2. Исходный текст", level=1)
        paragraphs = [item.strip() for item in re.split(r"\n{2,}", clean_text(original_text)) if item.strip()]
        if not paragraphs:
            paragraphs = [clean_text(original_text) or "Текст документа не извлечён."]
        for paragraph in paragraphs:
            doc.add_paragraph(paragraph)

        doc.add_heading("3. Рекомендованные исправления", level=1)
        if not findings:
            doc.add_paragraph("Критичных исправлений по результатам аудита не требуется.")
        for index, finding in enumerate(findings, 1):
            doc.add_heading(f"3.{index}. {clean_text(finding.get('type') or 'Замечание')}", level=2)
            doc.add_paragraph(f"Проблема: {clean_text(finding.get('description'))}")
            doc.add_paragraph(f"Рекомендация: {clean_text(finding.get('suggestion') or finding.get('recommendation') or 'Уточнить формулировку требования.')}")
            improved = doc.add_paragraph()
            run = improved.add_run(f"Безопасная рабочая формулировка: {self._safe_rewrite(finding)}")
            run.font.color.rgb = RGBColor(0, 128, 96)
            run.font.size = Pt(11)

        doc.add_heading("4. Критерии приёмки, требующие заполнения", level=1)
        acceptance_items = self._acceptance_placeholders(findings, requirements)
        for item in acceptance_items:
            self._add_bullet(doc, item)

        doc.add_heading("5. Контрольный список перед передачей в разработку", level=1)
        for item in self._next_actions(analysis):
            self._add_bullet(doc, item)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(output_path)
        return output_path

    def build_package(self, original_text: str, analysis: Dict[str, Any], output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        base_name = safe_filename(analysis.get("file_name", "AI_Auditor"), "AI_Auditor")
        work_dir = output_path.parent / f"{base_name}_deliverables"
        work_dir.mkdir(parents=True, exist_ok=True)

        corrected_docx = self.build_corrected_docx(original_text, analysis, work_dir / "01_corrected_requirements.docx")
        report_md = self._write_markdown_report(analysis, work_dir / "02_audit_summary.md")
        matrix_csv = self._write_matrix_csv(analysis, work_dir / "03_traceability_matrix.csv")
        tests_csv = self._write_tests_csv(analysis, work_dir / "04_test_cases.csv")
        metrics_json = self._write_metrics_json(analysis, work_dir / "05_metrics.json")
        actions_docx = self._write_actions_docx(analysis, work_dir / "06_action_plan.docx")

        with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for file_path in [corrected_docx, report_md, matrix_csv, tests_csv, metrics_json, actions_docx]:
                archive.write(file_path, file_path.name)
        return output_path

    def _safe_rewrite(self, finding: Dict[str, Any]) -> str:
        description = clean_text(finding.get("description")).lower()
        suggestion = clean_text(finding.get("suggestion") or finding.get("recommendation"))
        if any(word in description for word in ["быстро", "скор", "время"]):
            return "Система должна выполнять [ОПЕРАЦИЯ] за время не более [УКАЖИТЕ ЗНАЧЕНИЕ] секунд при [УКАЖИТЕ УСЛОВИЯ НАГРУЗКИ]."
        if any(word in description for word in ["удоб", "понят", "современ"]):
            return "Интерфейс должен позволять пользователю [РОЛЬ] выполнить [СЦЕНАРИЙ] не более чем за [УКАЖИТЕ ЧИСЛО] действий без обращения к инструкции."
        if any(word in description for word in ["эффектив", "производ", "нагруз"]):
            return "Система должна обеспечивать [УКАЖИТЕ МЕТРИКУ] не ниже [УКАЖИТЕ ЗНАЧЕНИЕ] при [УКАЖИТЕ УСЛОВИЯ]."
        if "раздел" in description or "отсутств" in description:
            return "Добавить раздел с назначением, ответственным владельцем, ограничениями, критериями приёмки и открытыми вопросами."
        return suggestion or "Уточнить требование: добавить измеримый критерий, условия проверки и ожидаемый результат."

    def _acceptance_placeholders(self, findings: List[Dict[str, Any]], requirements: List[Dict[str, Any]]) -> List[str]:
        items = [
            "Для каждого ключевого требования указать проверяемый ожидаемый результат.",
            "Для производительности указать: операция, максимальное время, профиль нагрузки, объём данных.",
            "Для интеграций указать: внешний сервис, протокол, таймауты, ошибки и повторные попытки.",
            "Для безопасности указать: роли, права доступа, аудит действий и требования к хранению данных.",
        ]
        if findings or requirements:
            items.append("После заполнения плейсхолдеров повторить аудит и сравнить индекс качества с текущей версией.")
        return items

    def _next_actions(self, analysis: Dict[str, Any]) -> List[str]:
        summary = analysis.get("summary", {})
        findings = get_findings(analysis)
        tests = get_tests(analysis)
        requirements = get_requirements(analysis)
        actions = []
        if findings:
            actions.append(f"Разобрать замечания аудита: {len(findings)} шт.")
        if requirements and len(tests) < max(1, len(requirements) // 2):
            actions.append("Повысить тестируемость: добавить критерии для требований без тест-кейсов.")
        if float(summary.get("traceability_coverage") or 0) < 70:
            actions.append("Связать изолированные требования с целями, рисками или тестами.")
        actions.append("Заполнить все значения в квадратных скобках и согласовать их с владельцем продукта.")
        actions.append("Повторно загрузить исправленное ТЗ в AI Auditor и сравнить динамику качества.")
        return actions[:5]

    def _write_markdown_report(self, analysis: Dict[str, Any], output_path: Path) -> Path:
        findings = get_findings(analysis)
        risks = get_risks(analysis)
        summary = analysis.get("summary", {})
        lines = [
            "# AI Auditor — рабочий отчёт аудита",
            "",
            f"Документ: {analysis.get('file_name', 'Документ')}",
            f"Индекс качества: {summary.get('quality_score', analysis.get('audit', {}).get('quality_score', '—'))}",
            f"Покрытие трассировки: {summary.get('traceability_coverage', '—')}%",
            f"Тестируемость: {summary.get('testability_percent', '—')}%",
            f"Уровень риска: {summary.get('risk_level', '—')}",
            "",
            "## Замечания",
        ]
        lines.extend(f"- {clean_text(item.get('description'))} — {clean_text(item.get('suggestion'))}" for item in findings[:30])
        lines.append("\n## Риски")
        lines.extend(f"- {clean_text(item.get('description'))}: {clean_text(item.get('mitigation'))}" for item in risks[:30])
        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path

    def _write_matrix_csv(self, analysis: Dict[str, Any], output_path: Path) -> Path:
        requirements = get_requirements(analysis)
        findings = get_findings(analysis)
        risks = get_risks(analysis)
        tests = get_tests(analysis)
        with output_path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(["ID", "Требование", "Тип", "Замечания", "Риски", "Тесты", "Статус"])
            for req in requirements:
                req_id = clean_text(req.get("id"))
                req_findings = [item for item in findings if req_id and req_id in json.dumps(item, ensure_ascii=False)]
                req_risks = [item for item in risks if item.get("requirement_id") == req_id]
                req_tests = [item for item in tests if item.get("requirement_id") == req_id]
                writer.writerow([req_id, clean_text(req.get("text")), clean_text(req.get("type")), len(req_findings), len(req_risks), len(req_tests), "Нужна доработка" if req_findings or req_risks else "OK"])
        return output_path

    def _write_tests_csv(self, analysis: Dict[str, Any], output_path: Path) -> Path:
        with output_path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(["ID", "Requirement ID", "Название", "Описание", "Ожидаемый результат", "Приоритет"])
            for test in get_tests(analysis):
                writer.writerow([test.get("id"), test.get("requirement_id"), test.get("title"), test.get("description"), test.get("expected_result"), test.get("priority")])
        return output_path

    def _write_metrics_json(self, analysis: Dict[str, Any], output_path: Path) -> Path:
        metrics = {
            "file_name": analysis.get("file_name"),
            "summary": analysis.get("summary", {}),
            "requirements": len(get_requirements(analysis)),
            "findings": len(get_findings(analysis)),
            "risks": len(get_risks(analysis)),
            "tests": len(get_tests(analysis)),
        }
        output_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
        return output_path

    def _write_actions_docx(self, analysis: Dict[str, Any], output_path: Path) -> Path:
        doc = Document()
        doc.add_heading("План доработки требований", 0)
        for action in self._next_actions(analysis):
            self._add_bullet(doc, action)
        doc.save(output_path)
        return output_path

    def _add_bullet(self, doc: Document, text: str) -> None:
        doc.add_paragraph(clean_text(text), style="List Bullet")


deliverables_generator = SafeDeliverablesGenerator()
