"""Generate an Ed25519 issuer key pair for offline AI Auditor licenses."""

from __future__ import annotations

import argparse
from getpass import getpass
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-key", required=True, type=Path)
    parser.add_argument("--public-key", required=True, type=Path)
    args = parser.parse_args()
    if args.private_key.exists() or args.public_key.exists():
        raise SystemExit("Refusing to overwrite an existing key file")

    key = Ed25519PrivateKey.generate()
    password = getpass("Private key passphrase (minimum 16 characters): ")
    if len(password) < 16:
        raise SystemExit("Passphrase must contain at least 16 characters")
    args.private_key.parent.mkdir(parents=True, exist_ok=True)
    args.public_key.parent.mkdir(parents=True, exist_ok=True)
    args.private_key.write_bytes(key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(password.encode("utf-8")),
    ))
    args.public_key.write_bytes(key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ))
    try:
        args.private_key.chmod(0o600)
    except OSError:
        pass
    print(f"Public key: {args.public_key}")
    print(f"PRIVATE KEY (keep offline and never commit): {args.private_key}")


if __name__ == "__main__":
    main()
