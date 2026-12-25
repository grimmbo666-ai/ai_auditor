import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pytest
from fastapi.testclient import TestClient

import main

HOST_HEADERS = {"host": "127.0.0.1:8010", "x-ai-auditor-session": main.SESSION_TOKEN}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "auditor_history.db"
    monkeypatch.setattr(main, "DB_PATH", db_path)
    monkeypatch.setenv("AI_AUDITOR_DATA_KEY_PATH", str(tmp_path / "history.key"))
    main.init_db()
    return TestClient(main.app)


@pytest.fixture()
def headers():
    return HOST_HEADERS


def make_docx_bytes() -> bytes:
    """Настоящий DOCX: заголовки разделов + требования + таблица с требованием."""
    import io

    from docx import Document

    doc = Document()
    doc.add_paragraph("ТЕХНИЧЕСКОЕ ЗАДАНИЕ")
    doc.add_paragraph("4. Требования к системе")
    doc.add_paragraph(
        "Система должна обеспечивать хранение и поиск документов пользователей системы."
    )
    doc.add_paragraph(
        "Время отклика системы должно составлять не более 2 секунд при пиковой нагрузке."
    )
    table = doc.add_table(rows=2, cols=2)
    table.style = "Table Grid"
    table.cell(0, 0).text = "ID"
    table.cell(0, 1).text = "Требование"
    table.cell(1, 0).text = "REQ-1"
    table.cell(1, 1).text = "Система должна обрабатывать не менее 1000 запросов в секунду."
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


@pytest.fixture()
def docx_bytes() -> bytes:
    return make_docx_bytes()
