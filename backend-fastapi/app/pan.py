import base64
import hashlib
import os
import re

PAN_PATTERN = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")

def validate_pan(pan: str) -> str:
    cleaned = pan.strip().upper()
    if not PAN_PATTERN.match(cleaned):
        raise ValueError("Invalid PAN format (expected 5 letters + 4 digits + 1 letter)")
    return cleaned

def mask_pan(pan: str) -> str:
    cleaned = validate_pan(pan)
    return f"{cleaned[:5]}****{cleaned[-1]}"

def _get_key_bytes() -> bytes:
    secret = os.getenv("PAN_ENCRYPTION_KEY", os.getenv("JWT_SECRET", "dev_pan_secret_key"))
    return hashlib.sha256(secret.encode("utf-8")).digest()

def encrypt_pan(pan: str) -> str:
    cleaned = validate_pan(pan)
    key = _get_key_bytes()
    data = cleaned.encode("utf-8")
    xored = bytes(b ^ key[i % len(key)] for i, b in enumerate(data))
    return base64.urlsafe_b64encode(xored).decode("ascii")

def decrypt_pan(token: str) -> str:
    key = _get_key_bytes()
    raw = base64.urlsafe_b64decode(token.encode("ascii"))
    plain = bytes(b ^ key[i % len(key)] for i, b in enumerate(raw))
    return plain.decode("utf-8")
