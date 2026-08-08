"""SHA-256 hashing service for content integrity anchoring."""

import hashlib

ALGORITHM_NAME = "SHA-256"


class HashService:
    """Computes a canonical content hash over the original (unencrypted) bytes.

    The hash MUST be computed before AES-256-GCM encryption so the ledger
    anchors the original plaintext, never the ciphertext.
    """

    algorithm = ALGORITHM_NAME

    def sha256_hex(self, data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def verify(self, data: bytes, expected_hex: str) -> bool:
        return self.sha256_hex(data) == expected_hex.lower()


__all__ = ["ALGORITHM_NAME", "HashService"]
