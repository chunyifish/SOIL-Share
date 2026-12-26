"""
Zero-dependency portable setup code encoder/decoder for SOIL Share.
Supports:
  - Plain portable code:     SOILSHARE1.<base64url(json)>
  - Encrypted portable code: SOILSHARE1E.<base64url(ver + salt + nonce + mac + ciphertext)>
    (PBKDF2-HMAC-SHA256 + HMAC-SHA256 CTR stream cipher + Encrypt-then-MAC)
  - Raw JSON fallback:       {"account_id": ..., "bucket": ..., ...}
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from typing import Any

SETUP_FIELDS = ("account_id", "bucket", "access_key_id", "secret_access_key", "public_base_url")
PLAIN_PREFIX = "SOILSHARE1."
ENC_PREFIX = "SOILSHARE1E."
ENC_VERSION = b"\x01"
PBKDF2_ITERATIONS = 200_000


class SetupCodeError(Exception):
    """Raised when encoding or decoding a SOIL Share setup code fails."""

    def __init__(self, message: str, needs_passphrase: bool = False):
        super().__init__(message)
        self.needs_passphrase = needs_passphrase


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode(text + pad)


def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(enc_key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def _normalize_config(config: dict[str, Any]) -> dict[str, str]:
    cleaned: dict[str, str] = {}
    for key in SETUP_FIELDS:
        val = config.get(key, "")
        cleaned[key] = str(val).strip() if val is not None else ""
    if not cleaned["account_id"] or not cleaned["bucket"] or not cleaned["access_key_id"] or not cleaned["secret_access_key"]:
        raise SetupCodeError("請先填妥 Account ID、儲存桶名稱、Access Key ID 與 Secret Access Key。")
    return cleaned


def encode_setup_code(config: dict[str, Any], passphrase: str = "") -> str:
    """Encode R2 connection fields into a single copy-pasteable setup code."""
    payload_dict = _normalize_config(config)
    plaintext = json.dumps(payload_dict, ensure_ascii=True, separators=(",", ":")).encode("utf-8")

    pw = passphrase.strip()
    if not pw:
        return PLAIN_PREFIX + _b64u_encode(plaintext)

    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, PBKDF2_ITERATIONS, dklen=64)
    enc_key, mac_key = dk[:32], dk[32:]
    ks = _keystream(enc_key, nonce, len(plaintext))
    ciphertext = bytes(a ^ b for a, b in zip(plaintext, ks))
    header = ENC_VERSION + salt + nonce
    tag = hmac.new(mac_key, header + ciphertext, hashlib.sha256).digest()
    return ENC_PREFIX + _b64u_encode(header + tag + ciphertext)


def decode_setup_code(code: str, passphrase: str = "") -> dict[str, str]:
    """Decode a plain/encrypted setup code (or raw config JSON) into R2 fields."""
    raw = (code or "").strip()
    if not raw:
        raise SetupCodeError("請貼上設定碼。")

    # Remove accidental whitespace/newlines from chat copy-paste
    compact = "".join(raw.split())

    if compact.startswith(ENC_PREFIX):
        pw = passphrase.strip()
        if not pw:
            raise SetupCodeError("此設定碼已加密，請輸入保護密碼。", needs_passphrase=True)
        try:
            blob = _b64u_decode(compact[len(ENC_PREFIX):])
        except Exception as exc:
            raise SetupCodeError("設定碼格式不正確。") from exc
        # 1 (ver) + 16 (salt) + 16 (nonce) + 32 (mac) = 65 bytes minimum
        if len(blob) < 66 or blob[:1] != ENC_VERSION:
            raise SetupCodeError("設定碼格式不正確或版本不支援。")
        salt = blob[1:17]
        nonce = blob[17:33]
        tag = blob[33:65]
        ciphertext = blob[65:]
        dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, PBKDF2_ITERATIONS, dklen=64)
        enc_key, mac_key = dk[:32], dk[32:]
        expected_tag = hmac.new(mac_key, blob[:33] + ciphertext, hashlib.sha256).digest()
        if not hmac.compare_digest(tag, expected_tag):
            raise SetupCodeError("保護密碼錯誤，或設定碼已損毀。")
        ks = _keystream(enc_key, nonce, len(ciphertext))
        plaintext = bytes(a ^ b for a, b in zip(ciphertext, ks))
        try:
            parsed = json.loads(plaintext.decode("utf-8"))
        except Exception as exc:
            raise SetupCodeError("設定碼內容解析失敗。") from exc
    elif compact.startswith(PLAIN_PREFIX):
        try:
            parsed = json.loads(_b64u_decode(compact[len(PLAIN_PREFIX):]).decode("utf-8"))
        except Exception as exc:
            raise SetupCodeError("設定碼格式不正確或已損毀。") from exc
    elif raw.startswith("{"):
        try:
            parsed = json.loads(raw)
        except Exception as exc:
            raise SetupCodeError("JSON 格式不正確。") from exc
    else:
        raise SetupCodeError("無法辨識的設定碼格式（應以 SOILSHARE1. 或 SOILSHARE1E. 開頭）。")

    if not isinstance(parsed, dict):
        raise SetupCodeError("設定碼內容格式不正確。")
    return _normalize_config(parsed)
