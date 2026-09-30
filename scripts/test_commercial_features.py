"""API regression checks for legal routes, offline licensing, and update fallback."""

from __future__ import annotations

import base64
import json
import sys
import tempfile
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
    main.fetch_latest_github_release = lambda: (_ for _ in ()).throw(OSError("offline"))
    try:
        response = client.get("/api/updates/check")
        assert response.status_code == 200 and response.json()["status"] == "unavailable"
    finally:
        main.fetch_latest_github_release = previous_fetch
    print("[ok] update check degrades safely offline")
    print("[ok] commercial feature API checks passed")


if __name__ == "__main__":
    main_test()
