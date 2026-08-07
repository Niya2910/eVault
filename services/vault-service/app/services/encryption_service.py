"""AES-256-GCM encryption service for the Vault service.

Algorithm: AES-256-GCM with a random 12-byte nonce per encryption. Each encrypted
payload is prefixed with the nonce so the ciphertext is self-contained (nonce +
ciphertext + auth tag).
"""

import base64
import hashlib
import secrets
from dataclasses import dataclass

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ALGORITHM_NAME = "AES-256-GCM"
_NONCE_SIZE = 12
_KEY_BYTES = 32
_HEX_KEY_LENGTH = _KEY_BYTES * 2


@dataclass(frozen=True)
class EncryptedResult:
    algorithm: str
    nonce: bytes
    ciphertext: bytes

    def to_blob(self) -> bytes:
        return self.nonce + self.ciphertext

    @classmethod
    def from_blob(cls, blob: bytes) -> "EncryptedResult":
        if len(blob) < _NONCE_SIZE:
            raise ValueError("encrypted blob too short")
        return cls(
            algorithm=ALGORITHM_NAME,
            nonce=blob[:_NONCE_SIZE],
            ciphertext=blob[_NONCE_SIZE:],
        )


class EncryptionService:
    """Encrypts/decrypts legal asset bytes with AES-256-GCM."""

    def __init__(self, key: bytes) -> None:
        if len(key) != _KEY_BYTES:
            raise ValueError("AES-256 requires a 32-byte key")
        self._key = key
        self.algorithm = ALGORITHM_NAME

    @classmethod
    def from_env_key(cls, key_secret: str) -> "EncryptionService":
        """Derive a 32-byte key from the configured secret string.

        The environment value may be a raw secret or a 64-char hex/B64-encoded
        32-byte key; otherwise a stable SHA-256 digest is used for dev.
        """
        if len(key_secret) == _HEX_KEY_LENGTH:
            try:
                return cls(base64.b16decode(key_secret, casefold=True))
            except Exception:
                pass
        try:
            decoded = base64.b64decode(key_secret.encode("utf-8"), validate=True)
            if len(decoded) == _KEY_BYTES:
                return cls(decoded)
        except Exception:
            pass
        digest = hashlib.sha256(key_secret.encode("utf-8")).digest()
        return cls(digest)

    def encrypt(self, plaintext: bytes) -> EncryptedResult:
        nonce = secrets.token_bytes(_NONCE_SIZE)
        ciphertext = AESGCM(self._key).encrypt(nonce, plaintext, None)
        return EncryptedResult(
            algorithm=self.algorithm,
            nonce=nonce,
            ciphertext=ciphertext,
        )

    def encrypt_to_blob(self, plaintext: bytes) -> bytes:
        return self.encrypt(plaintext).to_blob()

    def decrypt(self, payload: EncryptedResult) -> bytes:
        try:
            return AESGCM(self._key).decrypt(payload.nonce, payload.ciphertext, None)
        except Exception as exc:
            raise ValueError("failed to decrypt blob") from exc

    def decrypt_blob(self, blob: bytes) -> bytes:
        return self.decrypt(EncryptedResult.from_blob(blob))
