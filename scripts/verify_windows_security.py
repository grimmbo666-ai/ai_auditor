"""Windows security verification for AI Auditor (run via verify_windows_security.ps1).

Exercises the pieces that cannot be fully tested on Linux CI:
- DPAPI-wrapped history key (real Windows code path in auditor.data_protection)
- session-token middleware end to end (file-issued token, 401/403 semantics)
- docs endpoints disabled by default

Everything runs against a throwaway profile under the system temp dir
(LOCALAPPDATA is redirected before importing the backend), so the real
%LOCALAPPDATA%\\AI Auditor data is never touched. Prints PASS/FAIL per
check and exits non-zero on any failure. Secrets are never printed.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "python_backend"
sys.path.insert(0, str(BACKEND_DIR))

SANDBOX = Path(tempfile.mkdtemp(prefix="ai_auditor_verify_"))
os.environ["LOCALAPPDATA"] = str(SANDBOX)
os.environ.pop("AI_AUDITOR_SESSION_TOKEN", None)
os.environ.pop("AI_AUDITOR_DATA_KEY_PATH", None)  # DPAPI must stay enabled on Windows
os.environ.pop("AI_AUDITOR_DEV_NO_AUTH", None)

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(ok), detail))
    suffix = f" -- {detail}" if detail and not ok else ""
    print(f"[{'PASS' if ok else 'FAIL'}] {name}{suffix}")


print(f"Python {sys.version.split()[0]} on {sys.platform}")
print(f"Sandbox profile: {SANDBOX}")

# --- 1. Data protection (DPAPI on Windows) -----------------------------------
try:
    from auditor.data_protection import PREFIX, decrypt_text, encrypt_text

    key_dir = SANDBOX / "AI Auditor"
    sample = (
        '{"issues":[{"title":"SECRET-MARKER-12345",'
        '"note":"\u041f\u0440\u0438\u0432\u0435\u0442 \u043c\u0438\u0440"}]}'
    )
    enc1 = encrypt_text(sample, key_dir)
    enc2 = encrypt_text(sample, key_dir)  # second call loads the key from disk

    check("encryption produces enc:v1: ciphertext", enc1.startswith(PREFIX))
    check("plaintext marker not present in ciphertext", "SECRET-MARKER-12345" not in enc1)
    check("decrypt(encrypt(x)) == x (fresh key)", decrypt_text(enc1, key_dir) == sample)
    check("decrypt works with key loaded from disk", decrypt_text(enc2, key_dir) == sample)
    check("encryption is randomized (nonce)", enc1 != enc2)
    check("legacy plaintext passes through", decrypt_text("legacy-plain-value", key_dir) == "legacy-plain-value")

    flip_at = 20
    tampered = enc1[:flip_at] + ("A" if enc1[flip_at] != "A" else "B") + enc1[flip_at + 1:]
    check("tampered ciphertext is rejected", decrypt_text(tampered, key_dir) == "")

    if sys.platform.startswith("win"):
        key_file = key_dir / "history.key.dpapi"
        check("DPAPI key file created", key_file.is_file())
        if key_file.is_file():
            blob = key_file.read_bytes()
            check("key stored DPAPI-wrapped (not raw 32 bytes)", len(blob) != 32, f"size={len(blob)}")
            print(f"       key file: history.key.dpapi, {len(blob)} bytes (DPAPI blob)")
    else:
        key_file = key_dir / "history.key"
        check("key file created (non-Windows fallback)", key_file.is_file())
        print("       NOTE: non-Windows platform - DPAPI path NOT exercised here")
except Exception as exc:  # noqa: BLE001
    check("data protection section completed", False, repr(exc))

# --- 2. HTTP security semantics ----------------------------------------------
try:
    import main
    from fastapi.testclient import TestClient

    main.DB_PATH = SANDBOX / "auditor_history.db"
    main.init_db()
    client = TestClient(main.app)
    host = {"host": "127.0.0.1:8010"}
    good = {**host, "x-ai-auditor-session": main.SESSION_TOKEN}
    bad = {**host, "x-ai-auditor-session": "definitely-wrong-token"}

    r = client.get("/api/health", headers=host)
    check("GET /api/health without token -> 200", r.status_code == 200, f"got {r.status_code}")
    r = client.get("/api/history", headers=host)
    check("GET /api/history without token -> 401", r.status_code == 401, f"got {r.status_code}")
    r = client.get("/api/history", headers=bad)
    check("GET /api/history with wrong token -> 401", r.status_code == 401, f"got {r.status_code}")
    r = client.get("/api/history", headers=good)
    check("GET /api/history with session token -> 200", r.status_code == 200, f"got {r.status_code}")
    r = client.get("/api/history", headers={**good, "origin": "https://evil.example"})
    check("foreign Origin with valid token -> 403", r.status_code == 403, f"got {r.status_code}")
    r = client.get("/openapi.json", headers=good)
    check("GET /openapi.json disabled by default -> 404", r.status_code == 404, f"got {r.status_code}")

    token_file = SANDBOX / "AI Auditor" / "session_token.txt"
    check("session token file issued in profile", token_file.is_file())
    if token_file.is_file():
        stored = token_file.read_text(encoding="utf-8").strip()
        check("stored token matches SESSION_TOKEN", stored == main.SESSION_TOKEN)
        check("token length sane (>= 32 chars)", len(stored) >= 32, f"len={len(stored)}")
except Exception as exc:  # noqa: BLE001
    check("http security section completed", False, repr(exc))

passed = sum(1 for _, ok, _ in RESULTS if ok)
failed = len(RESULTS) - passed
print(f"\n{passed} passed, {failed} failed")
print(f"Sandbox left at {SANDBOX} (safe to delete)")
sys.exit(1 if failed else 0)
