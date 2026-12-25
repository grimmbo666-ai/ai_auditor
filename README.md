# AI Auditor

AI Auditor — локальное Windows-приложение для быстрой проверки технических требований.

## Что умеет

- Загружать PDF, DOCX, TXT до 25 МБ через веб-интерфейс.
- Находить риски, слабые требования, неоднозначности и пробелы.
- Классифицировать требования и объяснять, почему найденные проблемы важны.
- Строить матрицу трассировки и набор тестов.
- Экспортировать отчёты в HTML, Markdown, PDF через печать, DOC-compatible HTML, CSV/Excel-compatible матрицу и CSV тесты.
- Сохранять историю проверок в локальной базе backend (SQLite) и сравнивать последние версии.
- Пробовать локальный OCR для PDF-сканов, если установлен Tesseract OCR.
- Проверять наличие обновлений через GitHub Release и открывать ручную установку новой версии.

## Статус компонентов

- **Production**: веб-интерфейс Variant B (`python_backend/static/variant-b.html`) + backend `python_backend/main.py` на `127.0.0.1:8010`. Именно эту конфигурацию собирает Windows `.exe` (`packaging/ai_auditor_windows.spec`).
- **Flutter** (`lib/`): экспериментальная обёртка с тем же backend. Адрес задаётся одним `ApiConfig.baseUrl` в `lib/services/api_service.dart` (по умолчанию `http://127.0.0.1:8010`, переопределение: `--dart-define=API_BASE_URL=...`). В Windows-релиз Flutter не входит.
- **Анализатор — rule-based.** Локальная LLM (Ollama) доступна как опциональные endpoints `/api/ollama/*` при запущенном Ollama и в основной пайплайн по умолчанию не подключена. Доступность Ollama видна в `GET /api/diagnostics` (поле `ollama`).
- **Версия**: единственный источник — `version.json`. После его изменения выполните `python scripts/sync_version.py` (синхронизирует `VERSION`, `pubspec.yaml`, installer и ссылки на релиз).
- **Тесты**: `python -m pytest python_backend/tests -q` и `flutter test`. CI: GitHub Actions (backend-тесты, Flutter analyze/test, ручная сборка Windows exe по тегу).

## OCR для PDF-сканов

AI Auditor сначала извлекает текстовый слой PDF. Если текста нет, приложение пробует локальный OCR через установленный Tesseract OCR. Документ не отправляется во внешний сервис.

Для русскоязычных сканов установите Tesseract OCR и Russian language data (`rus.traineddata`). По умолчанию используется язык `rus+eng`, максимум первые 20 страниц скана.

Полезные переменные окружения:

- `AI_AUDITOR_TESSERACT_PATH` — полный путь к `tesseract.exe`, если он не найден автоматически.
- `AI_AUDITOR_OCR_LANG` — язык OCR, например `rus+eng` или `eng`.
- `AI_AUDITOR_OCR_MAX_PAGES` — лимит страниц OCR.
- `AI_AUDITOR_OCR_PAGE_TIMEOUT` — timeout распознавания одной страницы в секундах.

## Обновления

Кнопка `Обновления` проверяет GitHub Release в фоне при запуске и показывает ссылку на ручную установку. Приложение не заменяет `.exe` без явного действия пользователя и не загружает пользовательские документы наружу.

## Лицензия, поддержка и юридическая информация

- Панель `О программе` показывает версию, лицензию и OCR-статус; поддерживает импорт подписанного офлайн license file.
- Выпуск лицензий требует приватного ключа издателя, который нельзя коммитить. См. `docs/OFFLINE_LICENSING.md`.
- Юридические файлы в `legal/` — шаблоны, требующие заполнения и проверки юристом до продажи.
- Установка: `docs/INSTALLATION_GUIDE.md`.
- Страница продукта: `site/index.html`. До публикации замените placeholders на реквизиты/условия продавца.

## Обычный запуск для разработки

```powershell
cd C:\ai_auditor\python_backend
.\venv\Scripts\Activate.ps1
python -m uvicorn main:app --host 127.0.0.1 --port 8010
```

Откройте UI с токеном сессии (токен создаётся при первом запуске и лежит в `%LOCALAPPDATA%\AI Auditor\session_token.txt`):

`http://127.0.0.1:8010/?variant=b#token=<token>`

Desktop-сборка (`AI Auditor.exe`) открывает этот URL автоматически. Без токена API отвечает 401 — это намеренно.

## Сборка Windows-приложения

Сборка создаёт полноценный desktop `.exe`, который сам запускает локальный backend и открывает Variant B.

```powershell
cd C:\ai_auditor
.\scripts\build_windows_app.ps1
```

Результат:

- portable executable: `dist\AI Auditor.exe`
- installer: `dist\installer\AI-Auditor-Setup-1.0.1.exe`

Если установлен Inno Setup 6, будет собран классический Windows installer: per-user установка в `%LOCALAPPDATA%\Programs` (без администратора), запись в Apps & Features, publisher/version metadata и стандартный uninstall.
Если Inno Setup не установлен, скрипт автоматически соберёт резервный per-user установщик через встроенный Windows IExpress.

Релизные сборки требуют настоящую код-подпись: без настроенного сертификата сборка падает (fail-closed), а не выпускает неподписанный артефакт. См. `docs\CODE_SIGNING.md`.

## Безопасность

- Локальный API требует токен сессии (`X-AI-Auditor-Session`); без него — 401. Токен хранится в `%LOCALAPPDATA%\AI Auditor\session_token.txt` (удаление файла = ротация). Для dev-автоматизации можно задать `AI_AUDITOR_SESSION_TOKEN`, для локальной отладки без UI — `AI_AUDITOR_DEV_NO_AUTH=1` (не для продакшна).
- Строгая проверка `Origin` (только свои `127.0.0.1:8010`/`localhost:8010`), security-заголовки (CSP, nosniff, frame-ancestors 'none'), `Cache-Control: no-store` на API. Документация FastAPI (`/docs`, `/openapi.json`) выключена, если не задан `AI_AUDITOR_ENABLE_DOCS=1`.
- Загружаемые документы проверяются по сигнатуре, лимит 25 МБ; парсинг PDF/DOCX выполняется в отдельном процессе с таймаутом и лимитами на страницы/текст/записи zip. `issues_json` в истории шифруется (AES-GCM; ключ обёрнут DPAPI на Windows). Автоочистка истории: `AI_AUDITOR_HISTORY_RETENTION_DAYS=N`.
- Исходящая сеть: только проверка обновлений GitHub; отключается `AI_AUDITOR_DISABLE_UPDATE_CHECK=1`. Ollama — опционально и только на localhost.
- Зависимости устанавливаются из `requirements.lock` с проверкой хешей: `pip install --require-hashes -r python_backend/requirements.lock`. CI проверяет lock через pip-audit; lock еженедельно перегенерирует workflow `update-lock.yml` (через Dependabot обновляются только GitHub Actions).
- Installer — per-user (без администратора). Релизные артефакты подписываются код-подписью (`scripts/sign_windows_artifacts.ps1`, см. `docs/CODE_SIGNING.md`); релизная сборка без сертификата завершается с ошибкой.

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
- `legal/` — проекты EULA, Privacy Policy и сторонних уведомлений.
- `site/` — статическая landing page.
