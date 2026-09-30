# AI Auditor — release QA checklist

Версия: `commercial-readiness (work in progress)`

Этот checklist нужен для повторяемой проверки MVP-релиза перед передачей пользователю или публикацией следующей версии.

## 1. Подготовка чистой среды

- Использовать Windows Sandbox, чистую VM или отдельную Windows-машину.
- Проверить окружение без Python, Git, Node.js, Tesseract и developer tools.
- Убедиться, что на машине нет предыдущей установки AI Auditor.
- Если старая версия была установлена, удалить:

```text
%LOCALAPPDATA%\Programs\AI Auditor
%LOCALAPPDATA%\AI Auditor
%USERPROFILE%\Desktop\AI Auditor.lnk
%APPDATA%\Microsoft\Windows\Start Menu\Programs\AI Auditor
```

## 2. Проверка release assets

- Скачать assets из GitHub Release `v1.0.0-mvp`:
  - `AI-Auditor-Setup-1.0.0.exe`
  - `AI.Auditor.exe`
  - `checksums.txt`
  - `RELEASE_NOTES.md`
- Если релиз подписан code-signing сертификатом, проверить подпись:

```powershell
signtool verify /pa /v .\AI.Auditor.exe
signtool verify /pa /v .\AI-Auditor-Setup-1.0.0.exe
```

- Проверить SHA256:

```powershell
Get-FileHash .\AI-Auditor-Setup-1.0.0.exe -Algorithm SHA256
Get-FileHash .\AI.Auditor.exe -Algorithm SHA256
```

- Сравнить результат с `checksums.txt`.

Для локальной проверки уже собранных release artifacts перед обновлением GitHub Release запустить smoke-test из корня репозитория:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_test_release.ps1
```

Smoke-test проверяет SHA256, запуск portable `.exe`, `/api/health`, `/api/diagnostics`, CORS/Host hardening и upload validation. Перед запуском закрыть уже работающий AI Auditor на порту `8010`, чтобы script мог остановить только тот процесс, который запустил сам.

Для OCR QA на PDF-сканах отдельно установить Tesseract OCR. Для русскоязычных документов нужен Russian language data (`rus.traineddata`); без него OCR может работать только по английскому языку или давать низкое качество.

Для проверки уже опубликованных GitHub Release assets скачать `AI.Auditor.exe`, `AI-Auditor-Setup-1.0.0.exe` и `checksums.txt` в одну временную папку и запустить:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_test_release.ps1 -PortableExePath C:\Temp\ai-auditor-release\AI.Auditor.exe -InstallerExePath C:\Temp\ai-auditor-release\AI-Auditor-Setup-1.0.0.exe -ChecksumsFilePath C:\Temp\ai-auditor-release\checksums.txt
```

## 3. Проверка установки через installer

- Запустить `AI-Auditor-Setup-1.0.0.exe`.
- Если релиз не подписан и Windows показывает предупреждение неизвестного издателя, выбрать `Подробнее` -> `Выполнить в любом случае`.
- Если релиз подписан, убедиться, что Windows показывает ожидаемого издателя сертификата.
- Для Inno Setup installer убедиться, что появилась папка:

```text
%ProgramFiles%\AI Auditor
```

- Для резервного IExpress installer убедиться, что появилась папка:

```text
%LOCALAPPDATA%\Programs\AI Auditor
```

- Убедиться, что приложение отображается в Windows Settings -> Apps -> Installed apps / Apps & Features как `AI Auditor` с версией `1.0.0` и publisher `AI Auditor`.
- Убедиться, что uninstall из Apps & Features удаляет installation directory и ярлыки.

- Убедиться, что созданы ярлыки:

```text
%USERPROFILE%\Desktop\AI Auditor.lnk или текущая Windows Desktop folder, например %USERPROFILE%\OneDrive\Desktop\AI Auditor.lnk
%ProgramData%\Microsoft\Windows\Start Menu\Programs\AI Auditor\AI Auditor.lnk для Inno Setup installer
%APPDATA%\Microsoft\Windows\Start Menu\Programs\AI Auditor\AI Auditor.lnk
```

## 4. Проверка запуска

- Запустить AI Auditor через ярлык на рабочем столе.
- Убедиться, что открывается локальный адрес:

```text
http://127.0.0.1:8010/?variant=b
```

- Убедиться, что открыт тёмный Variant B UI.
- Нажать `Быстрый старт` в верхней панели и убедиться, что отображаются:
  - поддерживаемые форматы PDF/DOCX/TXT и лимит 25 МБ;
  - пояснение, что PDF-сканы распознаются локально через Tesseract OCR, если он установлен;
  - локальная конфиденциальность;
  - список доступных экспортов и подсказка по диагностике.
- Нажать `Обновления` в верхней панели:
  - панель открывается без перезагрузки приложения;
  - отображается текущая версия;
  - при доступном GitHub Release показывается статус версии и ссылка на установку;
  - при недоступном GitHub API показывается ручная ссылка на release, а приложение не падает.
- Проверить панель `О программе`:
  - версия и OCR-статус отображаются;
  - без настроенного issuer key отображается, что лицензирование не настроено, а локальный аудит продолжает работать;
  - корректно подписанная лицензия импортируется, изменённая/истёкшая/чужая лицензия отклоняется;
  - копирование support data не содержит текста документа.
- Открыть EULA, Privacy Policy и Third-party notices. В опубликованной коммерческой сборке не должно оставаться незаполненных юридических placeholders.
- Проверить backend health вручную:

```text
http://127.0.0.1:8010/api/health
```

Ожидаемый ответ:

```json
{"status":"ok"}
```

## 5. Проверка основного сценария

- Загрузить тестовый PDF, DOCX или TXT.
- Нажать `Скачать шаблон ТЗ` и убедиться, что скачивается Word-compatible файл с разделами цели, ролей, требований, интеграций и критериев готовности.
- Нажать `Запустить аудит`.
- Убедиться, что после анализа заполнены основные разделы:
  - `Отчёт`
  - `Замечания`
  - `Требования`
  - `Риски`
  - `Тесты`
  - `Матрица`
- Проверить, что история проверки сохраняется в браузере.
- Нажать `Скопировать резюме` после анализа и убедиться, что текст содержит статус, метрики и топ действий, но не содержит полный текст исходного документа.
- Проверить backend validation:
  - файл с неподдерживаемым расширением возвращает HTTP 400;
  - файл больше 25 МБ возвращает HTTP 413.
- Проверить document readability validation:
  - пустой TXT/DOCX возвращает понятную ошибку HTTP 422;
  - PDF без текстового слоя и без доступного/успешного OCR возвращает понятную ошибку HTTP 422 с рекомендацией установить Tesseract OCR или сохранить DOCX/TXT;
  - image-only PDF со сканом распознаётся локально, если Tesseract OCR установлен и доступны нужные языки.
- Нажать `Диагностика` в верхней панели:
  - отображаются версия, режим запуска, папки данных и логов;
  - отображается OCR-статус: доступность Tesseract, путь, язык и лимит страниц;
  - `Скопировать` копирует JSON без содержимого документов.

## 6. Проверка экспортов

- Проверить `Печать / PDF` через `Microsoft Print to PDF`.
- Проверить `Отчёт MD`:
  - файл скачивается;
  - содержит summary, метрики, действия, риски, замечания, улучшения, требования и тест-кейсы.
- Проверить `Исправленное ТЗ`:
  - файл скачивается;
  - открывается как DOCX;
  - содержит плейсхолдеры вместо выдуманных бизнес-метрик.
- Проверить `План доработок MD`:
  - файл скачивается;
  - содержит метрики, приоритетные действия, замечания и высокие риски;
  - не содержит полный текст исходного документа.
- Проверить `Пакет аудита ZIP`:
  - ZIP скачивается;
  - внутри есть файлы:
    - `01_corrected_requirements.docx`
    - `02_audit_summary.md`
    - `03_traceability_matrix.csv`
    - `04_test_cases.csv`
    - `05_metrics.json`
    - `06_action_plan.docx`

## 7. Проверка portable app

- Запустить `AI.Auditor.exe`, скачанный из GitHub Release.
- Повторить проверку запуска и backend health.

Примечание: локальный build artifact называется `AI Auditor.exe`, но GitHub Release asset опубликован как `AI.Auditor.exe`.

## 8. Проверка удаления MVP

Текущий fallback installer на IExpress не добавляет полноценный uninstall entry в Windows Apps & Features, но создаёт Start Menu helper `Uninstall AI Auditor`.

- Закрыть AI Auditor и браузерные вкладки приложения.
- В меню Пуск открыть папку `AI Auditor`.
- Запустить `Uninstall AI Auditor`.
- Проверить, что удалены:

```text
%LOCALAPPDATA%\Programs\AI Auditor
%USERPROFILE%\Desktop\AI Auditor.lnk или текущая Windows Desktop folder, например %USERPROFILE%\OneDrive\Desktop\AI Auditor.lnk
%APPDATA%\Microsoft\Windows\Start Menu\Programs\AI Auditor
```

- Runtime-данные по умолчанию сохраняются. Если нужно удалить историю, логи и runtime-данные, запустить uninstall helper из установленной папки с параметром `--remove-data` перед удалением приложения или удалить вручную:

```text
%LOCALAPPDATA%\AI Auditor
```

## 9. Что считать блокером релиза

- Приложение не запускается после установки.
- Не открывается `http://127.0.0.1:8010/?variant=b`.
- `/api/health` не возвращает `{"status":"ok"}`.
- Кнопка `Быстрый старт` не открывает встроенную инструкцию или инструкция противоречит ограничениям MVP.
- `/api/diagnostics` не возвращает `{"status":"ok"}` или содержит содержимое загруженного документа.
- Кнопка `Диагностика` не показывает/не копирует данные поддержки или включает содержимое документа.
- Кнопка `Обновления` не открывает панель проверки версии или ломает запуск приложения при недоступном интернете/GitHub API.
- `О программе` блокирует аудит из-за отсутствующей лицензии или выдаёт valid для неподписанного файла.
- После запуска packaged app не создаётся `%LOCALAPPDATA%\AI Auditor\logs\ai_auditor.log`.
- Локальный origin `http://127.0.0.1:8010` не получает CORS header `access-control-allow-origin`.
- Внешний origin получает CORS header `access-control-allow-origin`.
- Нелокальный `Host` header не отклоняется с HTTP 400.
- Неподдерживаемое расширение не отклоняется с HTTP 400.
- Файл больше 25 МБ не отклоняется с HTTP 413.
- `Скачать шаблон ТЗ` не скачивает файл или шаблон не содержит базовые разделы для подготовки требований.
- Пустой документ или PDF без текстового слоя и без успешного OCR не отклоняется с понятной HTTP 422 ошибкой.
- Не загружается валидный DOCX/TXT/PDF с текстовым слоем.
- `Скопировать резюме` не работает после анализа или копирует полный текст исходного документа.
- `План доработок MD` не скачивается после анализа или включает полный текст исходного документа.
- `Отчёт MD` не скачивается после анализа или не содержит ключевые разделы отчёта.
- Не генерируются `Исправленное ТЗ` или `Пакет аудита ZIP`.
- ZIP-пакет не содержит все 6 рабочих артефактов.
- Installer не копирует приложение в ожидаемую installation directory (`%ProgramFiles%\AI Auditor` для Inno Setup или `%LOCALAPPDATA%\Programs\AI Auditor` для fallback IExpress).

## 10. Известные ограничения, не блокирующие MVP

- `.exe` не подписан code-signing сертификатом.
- Windows SmartScreen может показывать предупреждение неизвестного издателя.
- Нет полностью автоматической самозамены `.exe`; есть безопасная проверка обновлений и ручная установка.
- Нет полноценного uninstall entry в Windows Apps & Features для fallback IExpress installer.
- OCR для PDF-сканов требует установленный Tesseract OCR; для русского языка нужен `rus.traineddata`.
