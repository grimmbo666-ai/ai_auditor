# AI Auditor

AI Auditor — локальное Windows-приложение для быстрой проверки технических требований.

## Что умеет

- Загружать PDF, DOCX, TXT, Excel/CSV-совместимые файлы через веб-интерфейс.
- Находить риски, слабые требования, неоднозначности и пробелы.
- Классифицировать требования и объяснять, почему найденные проблемы важны.
- Строить матрицу трассировки и набор тестов.
- Экспортировать отчёты в HTML, PDF через печать, DOC-compatible HTML, CSV/Excel-compatible матрицу и CSV тесты.
- Сохранять историю проверок в браузере и сравнивать последние версии.

## Обычный запуск для разработки

```powershell
cd C:\ai_auditor\python_backend
.\venv\Scripts\Activate.ps1
python -m uvicorn main:app --host 127.0.0.1 --port 8010
```

Откройте: `http://127.0.0.1:8010/?variant=b`

## Сборка Windows-приложения

Сборка создаёт полноценный desktop `.exe`, который сам запускает локальный backend и открывает Variant B.

```powershell
cd C:\ai_auditor
.\scripts\build_windows_app.ps1
```

Результат:

- portable executable: `dist\AI Auditor.exe`
- installer: `dist\installer\AI-Auditor-Setup-1.0.0.exe`

Если установлен Inno Setup 6, будет собран классический Windows installer: установка в `Program Files`, запись в Apps & Features, publisher/version metadata и стандартный uninstall.
Если Inno Setup не установлен, скрипт автоматически соберёт резервный per-user установщик через встроенный Windows IExpress.

Для подписанных релизов настройте настоящий code-signing сертификат и включите optional signing hook. См. `docs\CODE_SIGNING.md`.

## Runtime-данные

Приложение хранит локальную историю backend в профиле пользователя:

`%LOCALAPPDATA%\AI Auditor\auditor_history.db`

Это важно для установленной версии: даже при установке в `Program Files` приложение не пытается писать runtime-данные внутрь installation directory.

## Структура

- `python_backend/main.py` — FastAPI API и production Variant B route.
- `python_backend/desktop_app.py` — entrypoint для Windows `.exe`.
- `python_backend/auditor/` — модули анализа.
- `python_backend/static/` — выбранный тёмный Variant B интерфейс.
- `packaging/` — PyInstaller/Inno Setup конфигурация.
