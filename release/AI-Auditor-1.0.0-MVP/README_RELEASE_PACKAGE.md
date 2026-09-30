# AI Auditor 1.0.1 Preview 1 — preview package

Эта папка содержит метаданные публичной предварительной сборки. Сами `.exe`-артефакты не коммитятся в Git, потому что они исключены через `.gitignore` и загружаются в отдельный публичный репозиторий релизов.

Перед публикацией прочитайте `PREVIEW_NOTES.md`. Эта сборка неподписана, не проверена на чистой Windows и не предназначена для коммерческого распространения.

## Локальные артефакты сборки

```text
C:\ai_auditor\dist\AI Auditor.exe
C:\ai_auditor\dist\installer\AI-Auditor-Setup-1.0.1.exe
```

## Локальная smoke-проверка

Перед загрузкой файлов в публичный GitHub Release запустить из корня исходного репозитория:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_test_release.ps1
```

Script проверяет локальные release artifacts, SHA256 из `checksums.txt`, portable launch, `/api/health`, `/api/diagnostics`, OCR-статус, CORS/Host hardening и upload validation. Он тестирует portable `dist\AI Auditor.exe` и не запускает installer.

OCR для PDF-сканов работает только при установленном Tesseract OCR. Для русскоязычных сканов нужен Russian language data (`rus.traineddata`). Кнопка `Обновления` в приложении выполняет безопасную проверку GitHub Release и открывает ручную установку новой версии; silent self-update в MVP не используется.

Если release artifacts подписываются code-signing сертификатом, сначала подписать `.exe`, затем пересчитать `checksums.txt`, и только после этого запускать smoke-test. Инструкция: `docs\CODE_SIGNING.md`.

Для проверки скачанных GitHub Release assets можно передать явные пути:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_test_release.ps1 -PortableExePath C:\Temp\ai-auditor-release\AI.Auditor.exe -InstallerExePath C:\Temp\ai-auditor-release\AI-Auditor-Setup-1.0.1.exe -ChecksumsFilePath C:\Temp\ai-auditor-release\checksums.txt
```

## Что приложить к публичному GitHub Release в `grimmbo666-ai/ai_auditor_releases`

- `AI.Auditor.exe`
- `AI-Auditor-Setup-1.0.1.exe`
- `checksums.txt`
- `RELEASE_NOTES.md`
- `RELEASE_QA_CHECKLIST.md`
- `INSTALLATION_GUIDE.md`
- `PREVIEW_NOTES.md`

## Рекомендуемый tag

```text
v1.0.1-preview.1
```
