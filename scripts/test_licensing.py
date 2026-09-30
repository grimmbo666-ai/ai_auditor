"""Regression tests for signed, offline license verification."""

from __future__ import annotations

import base64
import json
import tempfile
from datetime import date, timedelta
from pathlib import Path
import sys

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "python_backend"))

from auditor.licensing import canonical_payload, verify_license  # noqa: E402


def make_license(private_key: Ed25519PrivateKey, payload: dict) -> dict:
    signature = private_key.sign(canonical_payload(payload))
    return {"payload": payload, "signature": base64.b64encode(signature).decode("ascii")}


def expect_error(callback, expected: str) -> None:
    try:
        callback()
    except ValueError as exc:
        assert expected in str(exc), str(exc)
    else:
        raise AssertionError(f"Expected ValueError containing {expected!r}")


def main() -> None:
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    payload = {
        "product": "AI Auditor",
        "license_id": "TEST-001",
        "customer": "QA Customer",
        "issued_at": date.today().isoformat(),
        "expires_at": (date.today() + timedelta(days=30)).isoformat(),
        "edition": "commercial",
    }

    with tempfile.TemporaryDirectory(prefix="ai-auditor-license-") as temp_dir:
        key_path = Path(temp_dir) / "issuer_public_key.pem"
        key_path.write_bytes(public_key.public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        ))

        verified = verify_license(make_license(private_key, payload), key_path)
        assert verified["license_id"] == "TEST-001"
        print("[ok] valid signed license")

        tampered = make_license(private_key, payload)
        tampered["payload"]["customer"] = "Tampered"
        expect_error(lambda: verify_license(tampered, key_path), "signature is invalid")
        print("[ok] tampered license rejected")

        expired = {**payload, "expires_at": (date.today() - timedelta(days=1)).isoformat()}
        expect_error(lambda: verify_license(make_license(private_key, expired), key_path), "expired")
        print("[ok] expired license rejected")

        wrong_product = {**payload, "product": "Other Product"}
        expect_error(lambda: verify_license(make_license(private_key, wrong_product), key_path), "different product")
        print("[ok] license for another product rejected")

    print("[ok] Offline license regression checks passed")


if __name__ == "__main__":
    main()
