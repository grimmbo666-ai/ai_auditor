"""Offline license verification for issuer-signed license files."""

from __future__ import annotations

import base64
import json
from datetime import date
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def canonical_payload(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def verify_license(document: dict[str, Any], public_key_path: Path) -> dict[str, Any]:
    payload = document.get("payload")
    signature = document.get("signature")
    if not isinstance(payload, dict) or not isinstance(signature, str):
        raise ValueError("License file must contain payload and signature fields")
    if not public_key_path.is_file():
        raise FileNotFoundError("The issuer public key is not configured")

    key = serialization.load_pem_public_key(public_key_path.read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("Issuer key must be an Ed25519 public key")
    try:
        key.verify(base64.b64decode(signature, validate=True), canonical_payload(payload))
    except (InvalidSignature, ValueError) as exc:
        raise ValueError("License signature is invalid") from exc

    if payload.get("product") != "AI Auditor":
        raise ValueError("License is for a different product")
    expires_at = payload.get("expires_at")
    if expires_at and date.fromisoformat(expires_at) < date.today():
        raise ValueError("License has expired")
    if not payload.get("license_id") or not payload.get("customer"):
        raise ValueError("License is missing required customer information")
    return payload
