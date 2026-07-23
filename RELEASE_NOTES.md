# AI Auditor 1.0.0 MVP

Дата: 2026-07-23

## Статус

Это первая рабочая MVP-версия AI Auditor для локального запуска на Windows.

## Что входит в MVP

- Тёмный production UI Variant B.
- Локальный запуск без отправки документов во внешний сервис.
- Загрузка PDF, DOCX и TXT.
- Анализ требований, замечаний и рисков.
- Классификация требований и объяснение важности замечаний.
- Матрица трассировки и генерация тестов.
- История проверок в браузере.
- Сравнение последних версий анализа.
- Экспорт JSON, HTML-отчёта, печать/PDF, DOC-compatible отчёта, CSV/Excel-compatible матрицы и CSV тестов.
- Portable `AI Auditor.exe`.
- Windows installer `AI-Auditor-Setup-1.0.0.exe`.
- Уникальная иконка приложения A + check.

## Проверено локально

- Приложение запускается из ярлыка Windows.
- Открывается Variant B.
- Новый значок отображается.
- Файл загружается и анализируется.
- PDF export работает через печать/PDF.
- Packaged `AI Auditor.exe` отвечает на `/api/health`.

## Известные ограничения MVP

- `.exe` не подписан code-signing сертификатом, поэтому Windows может показывать предупреждение неизвестного издателя.
- Проверка на полностью чистой Windows-машине ещё нужна перед публичной раздачей.
- Автообновления пока нет; обновление выполняется установкой новой версии поверх старой.
- История frontend хранится в браузере, backend history хранится в `%LOCALAPPDATA%\AI Auditor`.

## Основные файлы сборки

- Portable app: `dist\AI Auditor.exe`
- Installer: `dist\installer\AI-Auditor-Setup-1.0.0.exe`
- Build script: `scripts\build_windows_app.ps1`
- Version metadata: `version.json`
