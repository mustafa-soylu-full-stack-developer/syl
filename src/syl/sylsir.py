"""SYLSIR cryptography adapter backed by authenticated AES-GCM."""

from __future__ import annotations

import os
from typing import Callable

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError as error:  # pragma: no cover - dependency setup is tested separately
    AESGCM = None
    _IMPORT_ERROR = error
else:
    _IMPORT_ERROR = None


class SylsirError(Exception):
    pass


class SylsirMotoru:
    def __init__(self, key: bytes):
        if AESGCM is None:
            raise SylsirError("SYLSIR requires the cryptography package")
        if len(key) not in (16, 24, 32):
            raise SylsirError("SYLSIR key must be 16, 24, or 32 bytes")
        self.key = key

    @classmethod
    def from_bytes(cls, key: bytes) -> "SylsirMotoru":
        return cls(key)

    def encrypt(self, plaintext: bytes) -> bytes:
        if not isinstance(plaintext, bytes):
            raise SylsirError("SYLSIR plaintext must be bytes")
        nonce = os.urandom(12)
        ciphertext = AESGCM(self.key).encrypt(nonce, plaintext, None)
        return nonce + ciphertext

    def decrypt(self, encrypted: bytes) -> bytes:
        if not isinstance(encrypted, bytes) or len(encrypted) < 28:
            raise SylsirError("Invalid SYLSIR payload")
        try:
            return AESGCM(self.key).decrypt(encrypted[:12], encrypted[12:], None)
        except Exception as error:
            raise SylsirError("SYLSIR authentication or key validation failed") from error
