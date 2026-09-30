"""API regression checks for legal routes, offline licensing, and update fallback."""

from __future__ import annotations

import base64
import json
import sys
import tempfile
import ssl
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "python_backend"))

import main  # noqa: E402
from auditor.licensing import canonical_payload  # noqa: E402


def main_test() -> None:
    client = TestClient(main.app, base_url="http://127.0.0.1")
    assert client.get("/api/health").status_code == 200
    previous_path, previous_which = main.os.environ.get("AI_AUDITOR_TESSERACT_PATH"), main.shutil.which
    main.os.environ["AI_AUDITOR_TESSERACT_PATH"] = "C:/mock/tesseract.exe"
    main.shutil.which = lambda _name: None
    original_run = main.subprocess.run
    original_is_file = Path.is_file
    Path.is_file = lambda self: str(self) == "C:\\mock\\tesseract.exe" or original_is_file(self)
    main.subprocess.run = lambda *_args, **_kwargs: type("Result", (), {"returncode": 0, "stdout": "List of available languages (2):\neng\nosd\n", "stderr": ""})()
    try:
        ocr = main.get_ocr_status()
        assert ocr["available"] is True
        assert ocr["installed_languages"] == ["eng", "osd"]
        assert ocr["missing_languages"] == ["rus"]
    finally:
        main.subprocess.run = original_run
        main.shutil.which = previous_which
        Path.is_file = original_is_file
        if previous_path is None:
            main.os.environ.pop("AI_AUDITOR_TESSERACT_PATH", None)
        else:
            main.os.environ["AI_AUDITOR_TESSERACT_PATH"] = previous_path
    print("[ok] OCR diagnostics report missing language packs")

    for route in ("/legal/eula", "/legal/privacy", "/legal/third-party"):
        response = client.get(route)
        assert response.status_code == 200 and "<!doctype html>" in response.text.lower()
    assert client.get("/legal/unknown").status_code == 404
    print("[ok] local legal document routes")

    with tempfile.TemporaryDirectory(prefix="ai-auditor-commercial-") as temp_dir:
        temp = Path(temp_dir)
        private_key = Ed25519PrivateKey.generate()
        public_key_path = temp / "issuer_public_key.pem"
        public_key_path.write_bytes(private_key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        ))
        license_path = temp / "user-license.json"
        previous_key, previous_license = main.LICENSE_PUBLIC_KEY_PATH, main.LICENSE_PATH
        main.LICENSE_PUBLIC_KEY_PATH, main.LICENSE_PATH = public_key_path, license_path
        try:
            assert client.get("/api/license").json()["status"] == "unlicensed"
            payload = {
                "product": "AI Auditor",
                "license_id": "API-TEST-01",
                "customer": "API QA",
                "issued_at": date.today().isoformat(),
                "expires_at": (date.today() + timedelta(days=7)).isoformat(),
                "edition": "commercial",
            }
            signature = private_key.sign(canonical_payload(payload))
            license_json = json.dumps({"payload": payload, "signature": base64.b64encode(signature).decode("ascii")})
            response = client.post("/api/license/import", files={"file": ("qa.license", license_json, "application/json")})
            assert response.status_code == 200, response.text
            assert client.get("/api/license").json()["status"] == "valid"
            tampered = json.loads(license_json)
            tampered["payload"]["customer"] = "Tampered"
            response = client.post("/api/license/import", files={"file": ("bad.license", json.dumps(tampered), "application/json")})
            assert response.status_code == 422
        finally:
            main.LICENSE_PUBLIC_KEY_PATH, main.LICENSE_PATH = previous_key, previous_license
    print("[ok] license import and status API")

    previous_fetch = main.fetch_latest_github_release
    main.fetch_latest_github_release = lambda **_kwargs: (_ for _ in ()).throw(OSError("offline"))
    try:
        response = client.get("/api/updates/check")
        assert response.status_code == 200 and response.json()["status"] == "unavailable"
        assert response.json()["release_url"].endswith("/releases/tag/v1.0.1-preview.2")
    finally:
        main.fetch_latest_github_release = previous_fetch
    print("[ok] update check degrades safely offline")

    previous_urlopen = main.urllib.request.urlopen
    captured = {}

    def fake_urlopen(request, timeout, context):
        captured["request"] = request
        captured["timeout"] = timeout
        captured["context"] = context
        return type("Response", (), {
            "__enter__": lambda self: self,
            "__exit__": lambda self, *_args: None,
            "read": lambda self: b'[{"tag_name":"v1.0.1-preview.2","draft":false,"prerelease":true}]',
        })()

    main.urllib.request.urlopen = fake_urlopen
    try:
        main.fetch_latest_github_release(allow_prerelease=True)
        assert isinstance(captured["context"], ssl.SSLContext)
        assert captured["timeout"] == 8
    finally:
        main.urllib.request.urlopen = previous_urlopen
    print("[ok] update check uses a certificate-verifying SSL context")

    previous_fetch = main.fetch_latest_github_release
    main.fetch_latest_github_release = lambda **_kwargs: {
        "tag_name": "v1.0.0-mvp",
        "name": "AI Auditor MVP",
        "html_url": "https://github.com/grimmbo666-ai/ai_auditor_releases/releases/tag/v1.0.0-mvp",
        "assets": [
            {"name": "AI-Auditor-Setup-1.0.0.exe", "size": 100, "browser_download_url": "https://example.invalid/old.exe"},
            {"name": "AI-Auditor-Setup-1.2.3.exe", "size": 200, "browser_download_url": "https://example.invalid/new.exe"},
            {"name": "AI-Auditor-Setup-1.2.3-rc.1.exe", "size": 300, "browser_download_url": "https://example.invalid/rc.exe"},
            {"name": "checksums.txt", "size": 50, "browser_download_url": "https://example.invalid/checksums.txt"},
        ],
    }
    try:
        response = client.get("/api/updates/check")
        assert response.status_code == 200
        asset_names = {asset["name"] for asset in response.json()["assets"]}
        assert "AI-Auditor-Setup-1.2.3.exe" in asset_names
        assert "AI-Auditor-Setup-1.2.3-rc.1.exe" in asset_names
        assert "AI-Auditor-Setup-1.0.0.exe" in asset_names
    finally:
        main.fetch_latest_github_release = previous_fetch
    print("[ok] update check accepts versioned installer names")

    previous_fetch = main.fetch_latest_github_release
    main.fetch_latest_github_release = lambda: [
        {"tag_name": "v9.0.0-beta", "draft": False, "prerelease": True},
        {"tag_name": "v1.0.0-mvp", "draft": False, "prerelease": False},
    ]
    try:
        selected = main.select_stable_release(main.fetch_latest_github_release(), allow_prerelease=False)
        assert selected["tag_name"] == "v1.0.0-mvp"
        preview = main.select_stable_release(main.fetch_latest_github_release(), allow_prerelease=True)
        assert preview["tag_name"] == "v9.0.0-beta"
    finally:
        main.fetch_latest_github_release = previous_fetch
    print("[ok] stable release selection skips prereleases")
    print("[ok] commercial feature API checks passed")


if __name__ == "__main__":
    main_test()
