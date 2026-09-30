"""Issue an offline AI Auditor license using the private issuer key."""

from __future__ import annotations

import argparse
import base64
import json
from getpass import getpass
from datetime import date
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def canonical_payload(payload: dict) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-key", required=True, type=Path)
    parser.add_argument("--license-id", required=True)
    parser.add_argument("--customer", required=True)
    parser.add_argument("--expires", help="Optional expiry date in YYYY-MM-DD format")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    password = getpass("Private key passphrase: ")
    private_key = serialization.load_pem_private_key(args.private_key.read_bytes(), password=password.encode("utf-8"))
    if not isinstance(private_key, Ed25519PrivateKey):
        raise SystemExit("Issuer private key must use Ed25519")
    if args.expires:
        date.fromisoformat(args.expires)

    payload = {
        "product": "AI Auditor",
        "license_id": args.license_id,
        "customer": args.customer,
        "issued_at": date.today().isoformat(),
        "expires_at": args.expires,
        "edition": "commercial",
    }
    signature = private_key.sign(canonical_payload(payload))
    args.output.write_text(
        json.dumps({"payload": payload, "signature": base64.b64encode(signature).decode("ascii")}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"License written to {args.output}")


if __name__ == "__main__":
    main()
