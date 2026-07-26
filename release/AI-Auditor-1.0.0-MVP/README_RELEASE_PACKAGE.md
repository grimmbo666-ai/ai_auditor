# AI Auditor 1.0.0 MVP — release package

Эта папка содержит метаданные релизного пакета. Сами `.exe`-артефакты не коммитятся в Git, потому что они исключены через `.gitignore` и должны прикладываться к GitHub Release отдельно.

## Локальные артефакты сборки

```text
C:\ai_auditor\dist\AI Auditor.exe
C:\ai_auditor\dist\installer\AI-Auditor-Setup-1.0.0.exe
```

## Локальная smoke-проверка

Перед обновлением GitHub Release запустить из корня репозитория:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_test_release.ps1
```

Script проверяет локальные release artifacts, SHA256 из `checksums.txt`, portable launch, `/api/health`, `/api/diagnostics`, OCR-статус, CORS/Host hardening и upload validation. Он тестирует portable `dist\AI Auditor.exe` и не запускает installer.

OCR для PDF-сканов работает только при установленном Tesseract OCR. Для русскоязычных сканов нужен Russian language data (`rus.traineddata`). Кнопка `Обновления` в приложении выполняет безопасную проверку GitHub Release и открывает ручную установку новой версии; silent self-update в MVP не используется.

Если release artifacts подписываются code-signing сертификатом, сначала подписать `.exe`, затем пересчитать `checksums.txt`, и только после этого запускать smoke-test. Инструкция: `docs\CODE_SIGNING.md`.

Для проверки скачанных GitHub Release assets можно передать явные пути:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_test_release.ps1 -PortableExePath C:\Temp\ai-auditor-release\AI.Auditor.exe -InstallerExePath C:\Temp\ai-auditor-release\AI-Auditor-Setup-1.0.0.exe -ChecksumsFilePath C:\Temp\ai-auditor-release\checksums.txt
```

## Что приложить к GitHub Release

- `AI.Auditor.exe`
- `AI-Auditor-Setup-1.0.0.exe`
- `checksums.txt`
- `RELEASE_NOTES.md`
- `RELEASE_QA_CHECKLIST.md`

## Рекомендуемый tag

```text
v1.0.0-mvp
```
