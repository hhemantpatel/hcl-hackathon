"""PAN helpers (PS SS-A1, SS-A2): check the pattern, mask it, encrypt it.

Rules: the clear PAN is never stored and never logged. The database keeps two columns:
  pan_encrypted  -> only code with PAN_KEY can turn it back into the PAN
  pan_masked     -> ABCDE****F, the only form any screen or log shows
"""
import base64
import hashlib
import os
import re

from cryptography.fernet import Fernet

PAN_PATTERN = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")  # 5 letters, 4 digits, 1 letter

# Fernet = ready-made, tested encryption (AES) from the "cryptography" library; we never
# write our own. It needs a 32-byte key, so we turn the PAN_KEY secret from .env into one.
_secret = os.getenv("PAN_KEY") or "dev-only-pan-key-change-me-in-env"
_fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(_secret.encode()).digest()))


def is_valid_pan(pan):
    return bool(PAN_PATTERN.match(pan))


def mask_pan(pan):
    return pan[:5] + "****" + pan[-1]  # ABCDE1234F -> ABCDE****F


def encrypt_pan(pan):
    return _fernet.encrypt(pan.encode()).decode()


def decrypt_pan(token):
    return _fernet.decrypt(token.encode()).decode()
