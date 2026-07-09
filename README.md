# AI Auditor

Система анализа требований.

## Что умеет:
- Загружать файлы (PDF, DOCX, TXT)
- Извлекать требования
- Строить матрицу трассировки
- Генерировать тесты
- Анализировать риски

## Как запустить:
cd C:\ai_auditor\python_backend
.\venv\Scripts\Activate.ps1
python -m uvicorn main:app --host 0.0.0.0 --port 8000

Открой в браузере: http://localhost:8000

## Структура:
- python_backend/main.py - главный файл
- python_backend/auditor/ - модули анализа
- python_backend/static/ - web интерфейс

## API:
- POST /api/analysis/full_from_file - анализ файла
- GET /api/health - проверка
