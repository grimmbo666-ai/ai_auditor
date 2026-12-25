# Security Policy

## Supported versions

Only the latest published release is supported. Older preview builds do
not receive security fixes.

## Reporting a vulnerability

Please do **not** open a public GitHub issue for security problems.

Use GitHub private vulnerability reporting (**Security → Report a
vulnerability** on this repository; maintainers: enable it under
Settings → Security → Code security) or contact the maintainer privately.

Please include:

- affected version and platform;
- steps to reproduce, ideally with a minimal sample document;
- whether exploitation requires a local attacker, a malicious document
  opened by the victim, or network access;
- the impact you observed.

## Security model in brief

AI Auditor is a local desktop application. The backend binds to loopback
(`127.0.0.1`) only, every `/api/*` endpoint requires a per-user session
token, uploaded documents are parsed in an isolated subprocess with size
and timeout limits, and history stored on disk is encrypted at rest
(AES-256-GCM with a DPAPI-protected key on Windows). Dependencies are
installed from a hash-pinned lockfile and audited in CI. See the
"Безопасность" section of `README.md` for details.

This policy describes the intended model; it is not a guarantee that the
software is free of vulnerabilities.
