"""Шифрование чувствительных полей истории (issues_json) в покое.

Ключ хранится в пользовательской папке данных приложения:
- Windows: ключ обёрнут DPAPI (привязан к текущему пользователю Windows);
- прочие ОС (дев/CI): файл ключа 0600 в той же папке.

Формат: "enc:v1:<base64(nonce || ciphertext)>" (AES-256-GCM). Строки без
префикса считаются legacy-plaintext и читаются как есть (миграция ленивая:
новые записи всегда шифруются).
"""

from __future__ import annotations

import base64
import ctypes
import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PREFIX = "enc:v1:"
_KEY_BYTES = 32


def _key_path(key_dir: Path) -> Path:
    override = os.environ.get("AI_AUDITOR_DATA_KEY_PATH")
    if override:
        return Path(override)
    if sys.platform.startswith("win"):
        return key_dir / "history.key.dpapi"
    return key_dir / "history.key"


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.c_ulong),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
    ]


def _dpapi_protect(data: bytes) -> bytes:
    crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
    blob_in = _DataBlob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_ubyte)))
    blob_out = _DataBlob()
    if not crypt32.CryptProtectData(ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
        raise OSError("CryptProtectData failed")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob_out.pbData)  # type: ignore[attr-defined]


def _dpapi_unprotect(data: bytes) -> bytes:
    crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
    blob_in = _DataBlob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_ubyte)))
    blob_out = _DataBlob()
    if not crypt32.CryptUnprotectData(ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
        raise OSError("CryptUnprotectData failed")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob_out.pbData)  # type: ignore[attr-defined]


def _load_or_create_key(key_dir: Path) -> bytes:
    path = _key_path(key_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    use_dpapi = sys.platform.startswith("win") and not os.environ.get("AI_AUDITOR_DATA_KEY_PATH")
    if path.is_file():
        stored = path.read_bytes()
        key = _dpapi_unprotect(stored) if use_dpapi else stored
        if len(key) != _KEY_BYTES:
            raise ValueError("Data protection key has unexpected length")
        return key
    key = os.urandom(_KEY_BYTES)
    payload = _dpapi_protect(key) if use_dpapi else key
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_bytes(payload)
    if not use_dpapi:
        try:
            tmp_path.chmod(0o600)
        except OSError:
            pass
    tmp_path.replace(path)
    return key


def encrypt_text(plaintext: str, key_dir: Path) -> str:
    key = _load_or_create_key(key_dir)
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), None)
    return PREFIX + base64.b64encode(nonce + ciphertext).decode("ascii")


def decrypt_text(stored: str | None, key_dir: Path) -> str:
    if not stored:
        return ""
    if not stored.startswith(PREFIX):
        return stored  # legacy plaintext
    try:
        raw = base64.b64decode(stored[len(PREFIX):], validate=True)
        nonce, ciphertext = raw[:12], raw[12:]
        key = _load_or_create_key(key_dir)
        return AESGCM(key).decrypt(nonce, ciphertext, None).decode("utf-8")
    except Exception as exc:
        print(f"[DATA-PROTECTION] Failed to decrypt stored value (key missing/corrupt?): {exc}")
        return ""
