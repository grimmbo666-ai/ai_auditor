# AI Auditor

AI Auditor — локальное Windows-приложение для быстрой проверки технических требований.

## Что умеет

- Загружать PDF, DOCX, TXT, Excel/CSV-совместимые файлы через веб-интерфейс.
- Находить риски, слабые требования, неоднозначности и пробелы.
- Классифицировать требования и объяснять, почему найденные проблемы важны.
- Строить матрицу трассировки и набор тестов.
- Экспортировать отчёты в HTML, Markdown, PDF через печать, DOC-compatible HTML, CSV/Excel-compatible матрицу и CSV тесты.
- Сохранять историю проверок в браузере и сравнивать последние версии.
- Пробовать локальный OCR для PDF-сканов, если установлен Tesseract OCR.
- Проверять наличие обновлений через GitHub Release и открывать ручную установку новой версии.

## OCR для PDF-сканов

AI Auditor сначала извлекает текстовый слой PDF. Если текста нет, приложение пробует локальный OCR через установленный Tesseract OCR. Документ не отправляется во внешний сервис.

Для русскоязычных сканов установите Tesseract OCR и Russian language data (`rus.traineddata`). По умолчанию используется язык `rus+eng`, максимум первые 20 страниц скана.

Полезные переменные окружения:

- `AI_AUDITOR_TESSERACT_PATH` — полный путь к `tesseract.exe`, если он не найден автоматически.
- `AI_AUDITOR_OCR_LANG` — язык OCR, например `rus+eng` или `eng`.
- `AI_AUDITOR_OCR_MAX_PAGES` — лимит страниц OCR.
- `AI_AUDITOR_OCR_PAGE_TIMEOUT` — timeout распознавания одной страницы в секундах.

## Обновления

Кнопка `Обновления` в интерфейсе безопасно проверяет GitHub Release и показывает ссылку на ручную установку. Приложение не заменяет `.exe` без явного действия пользователя и не загружает пользовательские документы наружу.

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
