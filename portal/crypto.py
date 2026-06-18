"""
Symmetric encryption for secrets at rest (LLM API keys, SMTP password).

Wraps the Fernet `encryption_key` from settings. This is the only module that
holds the key material; everything else calls encrypt()/decrypt(). The key is
validated at import so a bad key fails fast with a clear message rather than at
first use.
"""
from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from .config import settings


def _build_fernet() -> Fernet:
    try:
        return Fernet(settings.encryption_key.encode())
    except Exception as exc:  # invalid/short key
        raise RuntimeError(
            "ENCRYPTION_KEY is not a valid Fernet key. Generate one with "
            "`python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\"` "
            "and set it in .env."
        ) from exc


_fernet = _build_fernet()


def encrypt(plaintext: str) -> str:
    """Encrypt a UTF-8 string → URL-safe ciphertext token."""
    return _fernet.encrypt(plaintext.encode()).decode()


def decrypt(token: str) -> str:
    """Decrypt a ciphertext token → UTF-8 string. Raises on tampering/bad key."""
    try:
        return _fernet.decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise ValueError("Could not decrypt secret — wrong key or corrupted value.") from exc
