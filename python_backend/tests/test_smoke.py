"""Smoke-тесты основного пайплайна: анализ, история, экспорт, ГОСТ, PDF."""
import io
import json

from docx import Document

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def test_health_and_version(client, headers):
    health = client.get("/api/health", headers=headers)
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    version = client.get("/api/version", headers=headers)
    assert version.status_code == 200
    assert version.json()["name"] == "AI Auditor"


def test_analyze_returns_counts_and_saves_issues(client, headers):
    text = (
        "ТЕХНИЧЕСКОЕ ЗАДАНИЕ\n\n"
        "Система должна быстро обрабатывать запросы пользователей системы.\n"
    ).encode("utf-8")
    response = client.post(
        "/api/analyze", headers=headers,
        files={"file": ("tz.txt", io.BytesIO(text), "text/plain")},
    )
    assert response.status_code == 200
    data = response.json()
    # Единая шкала 0-10
    assert 0 <= data["quality_score"] <= 10
    total_counts = data["critical_count"] + data["warning_count"] + data["info_count"]
    assert total_counts == len(data["issues"])

    history = client.get("/api/history", headers=headers).json()
    assert history, "analyze должен сохранять запись в историю"
    latest = history[0]
    assert latest["file_name"] == "tz.txt"
    assert latest["check_type"] == "analyze"
    assert latest["issues"], "история должна хранить issues_json, а не только счётчик"
    assert len(latest["issues"]) == latest["total_issues"]


def test_fake_docx_is_400_not_500(client, headers):
    response = client.post(
        "/api/analyze", headers=headers,
        files={"file": ("fake.docx", io.BytesIO(b"just text"), DOCX_CONTENT_TYPE)},
    )
    assert response.status_code == 400


def test_unsupported_extension_is_400(client, headers):
    response = client.post(
        "/api/analyze", headers=headers,
        files={"file": ("data.xlsx", io.BytesIO(b"x"), "application/octet-stream")},
    )
    assert response.status_code == 400


def test_full_analysis_filters_headings_and_reads_tables(client, headers, docx_bytes):
    response = client.post(
        "/api/analysis/full_from_file", headers=headers,
        files={"file": ("tz.docx", io.BytesIO(docx_bytes), DOCX_CONTENT_TYPE)},
    )
    assert response.status_code == 200
    data = response.json()

    texts = [req["text"] for req in data["requirements"]]
    # Заголовки разделов не должны попадать в требования
    assert not any(text.strip() == "4. Требования к системе" for text in texts)
    assert not any(text.strip() == "ТЕХНИЧЕСКОЕ ЗАДАНИЕ" for text in texts)
    # Таблица DOCX должна парситься
    assert any("1000 запросов" in text for text in texts)
    # ID последовательны
    assert [req["id"] for req in data["requirements"]] == [
        f"REQ_{i}" for i in range(1, len(texts) + 1)
    ]

    # Тестируемость: 2 измеримых + 1 черновое => (2 + 0.5) / 3 * 100 = 83.33
    coverage = data["tests"]["coverage"]
    assert coverage["measurable_requirements"] == 2
    assert coverage["partially_testable_requirements"] == 1
    assert coverage["generated_tests"] >= 3
    assert coverage["testability_percent"] == 83.33
    draft_tests = [t for t in data["tests"]["tests"] if t.get("needs_clarification")]
    assert draft_tests, "черновой тест должен быть помечен needs_clarification"

    # Полный анализ тоже пишет историю
    history = client.get("/api/history", headers=headers).json()
    assert history[0]["check_type"] == "full"


def test_gost_score_is_not_100_for_incomplete_document(client, headers):
    text = "Общие сведения. Система управления документами.\n".encode("utf-8")
    response = client.post(
        "/api/check-gost", headers=headers,
        files={"file": ("tz.txt", io.BytesIO(text), "text/plain")},
        data={"gost_type": "19.201"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["compliance_score"] < 100
    assert data["missing_items"] > 0


def test_history_excel_export(client, headers):
    text = "Система должна быстро обрабатывать запросы пользователей.\n".encode("utf-8")
    client.post(
        "/api/analyze", headers=headers,
        files={"file": ("tz.txt", io.BytesIO(text), "text/plain")},
    )
    response = client.get("/api/history/export/excel", headers=headers)
    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]

    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(response.content))
    sheet = workbook.active
    assert sheet.max_row >= 2  # заголовок + запись
    headers_row = [cell.value for cell in sheet[1]]
    assert "Файл" in headers_row


def test_pdf_export_contains_cyrillic(client, headers, docx_bytes):
    response = client.post(
        "/api/export-pdf", headers=headers,
        files={"file": ("tz.docx", io.BytesIO(docx_bytes), DOCX_CONTENT_TYPE)},
    )
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")

    import pdfplumber

    with pdfplumber.open(io.BytesIO(response.content)) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    assert "Отчёт" in text, "кириллица в PDF не должна превращаться в «nnnn»"


def test_generate_fixed_filename_is_sanitized(client, headers, docx_bytes):
    issues = [{"type": "vague_term", "severity": "warning",
               "description": "Абзац 1: туманно", "suggestion": "Уточните",
               "line_number": 1}]
    response = client.post(
        "/api/generate-fixed", headers=headers,
        files={"file": ("tz.docx", io.BytesIO(docx_bytes), DOCX_CONTENT_TYPE)},
        data={"issues_json": json.dumps(issues, ensure_ascii=False)},
    )
    assert response.status_code == 200
    assert response.content[:2] == b"PK"  # настоящий DOCX
    disposition = response.headers.get("content-disposition", "")
    assert "fixed_tz.docx" in disposition
    assert "tz.docx.docx" not in disposition


def test_parser_reads_cp1251_txt(tmp_path):
    from auditor.parser import DocumentParser

    path = tmp_path / "tz1251.txt"
    path.write_bytes("Система должна обрабатывать запросы быстро и надёжно.".encode("cp1251"))
    result = DocumentParser().parse(str(path))
    assert "Система должна" in result["text"]


def test_parser_reads_docx_tables(tmp_path, docx_bytes):
    from auditor.parser import DocumentParser

    path = tmp_path / "tz.docx"
    path.write_bytes(docx_bytes)
    result = DocumentParser().parse(str(path))
    assert any("1000 запросов" in p for p in result["paragraphs"])



def test_diff_function_classifies_changes():
    from auditor.diff_checker import compare_documents

    changed = compare_documents(
        "Общая строка\nСистема должна быстро работать",
        "Общая строка\nСистема должна обрабатывать запросы за 2 секунды",
    )
    assert changed["stats"] == {
        "total_changes": 1, "added_count": 0, "removed_count": 0, "changed_count": 1,
    }
    assert changed["changed"][0]["before"] == "Система должна быстро работать"
    assert changed["changed"][0]["after"] == "Система должна обрабатывать запросы за 2 секунды"

    added = compare_documents("A\nB\nD", "A\nB\nC\nD")
    assert added["stats"]["added_count"] == 1
    assert added["added"][0]["text"] == "C"

    removed = compare_documents("A\nB\nC\nD", "A\nB\nD")
    assert removed["stats"]["removed_count"] == 1
    assert removed["removed"][0]["text"] == "C"


def test_compare_endpoint(client, headers):
    old = (
        "Заголовок документа\nПервый абзац без изменений\n"
        "Удаляемый абзац\nОбщий якорный абзац\nФинальный абзац\n"
    ).encode("utf-8")
    new = (
        "Заголовок документа\nПервый абзац без изменений\n"
        "Общий якорный абзац\nДобавляемый абзац\nФинальный абзац\n"
    ).encode("utf-8")
    response = client.post(
        "/api/compare",
        headers=headers,
        files={
            "file1": ("v1.txt", io.BytesIO(old), "text/plain"),
            "file2": ("v2.txt", io.BytesIO(new), "text/plain"),
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["stats"]["added_count"] == 1
    assert data["stats"]["removed_count"] == 1
    assert data["added"][0]["text"] == "Добавляемый абзац"
    assert data["removed"][0]["text"] == "Удаляемый абзац"


def test_diagnostics_reports_ollama_status(client, headers):
    response = client.get("/api/diagnostics", headers=headers)
    assert response.status_code == 200
    ollama = response.json()["ollama"]
    assert "available" in ollama and "url" in ollama and "models" in ollama
