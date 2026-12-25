# AI Auditor — Windows code signing

AI Auditor supports signing release `.exe` artifacts with a real Windows code-signing certificate.

Do not use a self-signed certificate for public releases. It does not build SmartScreen reputation and usually looks worse to buyers than an unsigned MVP.

## What is needed

- Windows SDK with `signtool.exe`.
- A real code-signing certificate from a trusted CA.
- Either:
  - a local `.pfx` file, or
  - a certificate installed in the Windows certificate store with a known thumbprint.

Use a certificate issued to the real legal seller/publisher name. Confirm CA validation, key custody, renewal, timestamping, and whether the provider requires a hardware token/HSM before purchase. Do not generate a self-signed certificate for customer-facing releases. A real certificate and its protected private key must be supplied by the publisher; this repository intentionally has no certificate.

Secrets are intentionally not committed. `.pfx` and `.p12` files are ignored by Git.

## Option A: sign with PFX

```powershell
cd C:\ai_auditor
$env:AI_AUDITOR_SIGNING_ENABLED = "1"
$env:AI_AUDITOR_SIGNING_PFX = "C:\secure\ai-auditor-code-signing.pfx"
$env:AI_AUDITOR_SIGNING_PASSWORD = "<pfx-password>"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_windows_app.ps1
```

The build signs:

- `dist\AI Auditor.exe`
- `dist\installer\AI-Auditor-Setup-1.0.1.exe`

The build signs the portable EXE first, embeds that already-signed binary into the installer, and signs the installer after packaging. This ensures both the downloaded portable app and the installed application binary have signatures.

## Option B: sign with certificate thumbprint

Install the code-signing certificate into `CurrentUser\My` or `LocalMachine\My`, then find the thumbprint:

```powershell
Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert | Select-Object Subject,Issuer,NotAfter,Thumbprint
```

Build with signing enabled:

```powershell
cd C:\ai_auditor
$env:AI_AUDITOR_SIGNING_ENABLED = "1"
$env:AI_AUDITOR_SIGNING_THUMBPRINT = "<certificate-thumbprint>"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_windows_app.ps1
```

## Sign already built artifacts

```powershell
cd C:\ai_auditor
$env:AI_AUDITOR_SIGNING_PFX = "C:\secure\ai-auditor-code-signing.pfx"
$env:AI_AUDITOR_SIGNING_PASSWORD = "<pfx-password>"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\sign_windows_artifacts.ps1
```

## Verify signatures

```powershell
signtool verify /pa /v "dist\AI Auditor.exe"
signtool verify /pa /v "dist\installer\AI-Auditor-Setup-1.0.1.exe"
```

The signing script runs this verification automatically after signing.

## Fail-closed release builds

Release artifacts must be signed; a release build without a configured certificate **fails** instead of silently shipping an unsigned binary:

- **CI (`windows-build.yml`)**: builds triggered by a release tag (`v*`) run with `AI_AUDITOR_REQUIRE_SIGNING=1`. `scripts/sign_windows_artifacts.ps1` then throws when neither `AI_AUDITOR_SIGNING_PFX` nor `AI_AUDITOR_SIGNING_THUMBPRINT` is configured, and the job goes red before the artifact upload step. Manual `workflow_dispatch` runs keep `AI_AUDITOR_REQUIRE_SIGNING=0`: signing is performed when a certificate is configured, otherwise the script prints a prominent warning and continues (development builds only).
- **Local builds (`scripts/build_windows_app.ps1`)**: set `AI_AUDITOR_REQUIRE_SIGNING=1` for release builds. The build script aborts immediately unless signing is also enabled (`AI_AUDITOR_SIGNING_ENABLED=1`), and the signing script independently refuses to skip when no certificate is configured.

Project policy: **private key material is never stored in GitHub secrets.** Supported ways to sign in CI are Azure Trusted Signing (Microsoft-managed HSM; nothing secret to store - adapt the workflow step to the signtool command generated from your certificate profile) or a self-hosted runner with the certificate in its machine store (key on an HSM token). A thumbprint by itself is not secret, but it is useless on ephemeral GitHub-hosted runners without the certificate installed - that is exactly why tag builds fail closed until one of these setups is in place.

## CI and key custody

- Keep PFX/password or hardware signing credentials in an approved secret store; never commit them or place them in build logs. Never store a `.pfx` private key in GitHub Actions secrets (project policy); use Azure Trusted Signing or a self-hosted runner with an HSM-backed certificate in its machine store instead.
- Restrict release signing to trusted release maintainers and tag-protected CI jobs.
- Prefer a hardware-backed key or managed signing service when available.
- Do not sign artifacts if the expected publisher subject/thumbprint is not verified.
- Keep timestamping enabled so signatures can remain valid after the certificate expires.

No valid code-signing certificate is currently installed/configured for this project. Until the publisher supplies one, local development builds stay unsigned (expect SmartScreen warnings), while CI release-tag builds fail closed instead of uploading unsigned artifacts.

## Release order after signing

After signing, rebuild release checksums because the binary hashes change:

```powershell
Get-FileHash -Algorithm SHA256 "dist\AI Auditor.exe","dist\installer\AI-Auditor-Setup-1.0.1.exe"
```

Then update `release\<release-folder>\checksums.txt`, run `scripts\smoke_test_release.ps1`, commit docs/checksums, push, and refresh GitHub Release assets.
