"""Authentication, Profile Encryption, Argon2 Hashing, and HS256 JWT Utilities."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict, Optional

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_PH = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=1)


def hash_secret(secret: str) -> str:
    """Hash passwords or sensitive IDs using Argon2id."""
    return _PH.hash(secret)


def verify_secret(hashed: str, plain: str) -> bool:
    try:
        return _PH.verify(hashed, plain)
    except VerifyMismatchError:
        return False


def hash_national_id(national_id: str, pepper: str) -> str:
    """Deterministic keyed SHA-256 hash for eligibility lookup without storing raw ID."""
    normalized = national_id.strip().upper()
    return hmac.new(pepper.encode("utf-8"), normalized.encode("utf-8"), hashlib.sha256).hexdigest()


def encrypt_profile_field(plaintext: str, key_material: str) -> str:
    """Authenticated stream cipher (SHA-256 CTR + HMAC-SHA256) for encrypted voter profiles."""
    key_enc = hashlib.sha256(f"ENC|{key_material}".encode("utf-8")).digest()
    key_mac = hashlib.sha256(f"MAC|{key_material}".encode("utf-8")).digest()
    nonce = secrets.token_bytes(16)
    pt_bytes = plaintext.encode("utf-8")

    keystream = bytearray()
    counter = 0
    while len(keystream) < len(pt_bytes):
        block = hashlib.sha256(key_enc + nonce + counter.to_bytes(4, "big")).digest()
        keystream.extend(block)
        counter += 1

    ct = bytes(a ^ b for a, b in zip(pt_bytes, keystream[: len(pt_bytes)]))
    tag = hmac.new(key_mac, nonce + ct, hashlib.sha256).digest()
    blob = nonce + tag + ct
    return base64.urlsafe_b64encode(blob).decode("ascii")


def decrypt_profile_field(token: str, key_material: str) -> str:
    """Decrypt and verify integrity of an encrypted voter profile field."""
    raw = base64.urlsafe_b64decode(token.encode("ascii"))
    if len(raw) < 48:
        raise ValueError("Corrupted encrypted profile")
    nonce, tag, ct = raw[:16], raw[16:48], raw[48:]
    key_enc = hashlib.sha256(f"ENC|{key_material}".encode("utf-8")).digest()
    key_mac = hashlib.sha256(f"MAC|{key_material}".encode("utf-8")).digest()
    expected_tag = hmac.new(key_mac, nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Encrypted profile authentication failed")

    keystream = bytearray()
    counter = 0
    while len(keystream) < len(ct):
        block = hashlib.sha256(key_enc + nonce + counter.to_bytes(4, "big")).digest()
        keystream.extend(block)
        counter += 1

    pt = bytes(a ^ b for a, b in zip(ct, keystream[: len(ct)]))
    return pt.decode("utf-8")


# --- Minimal RFC 7519 HS256 JWT ---

def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + pad).encode("ascii"))


def create_jwt(payload: Dict[str, Any], secret: str, expires_in_seconds: int = 3600) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    body = {**payload, "iat": now, "exp": now + expires_in_seconds}
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(body, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"


def decode_jwt(token: str, secret: str) -> Optional[Dict[str, Any]]:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        h_b64, p_b64, s_b64 = parts
        signing_input = f"{h_b64}.{p_b64}".encode("ascii")
        expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(s_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None
