"""Domain model records for the AI vertical slice.

These are plain data objects describing what the intelligence pipeline
produces: citations, answers, status changes, and what the tracker records.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

__all__ = [
    "AIAnswer",
    "AIStatus",
    "AIStatusRecord",
    "Citation",
    "Confidence",
]


class AIStatus(StrEnum):
    NOT_INDEXED = "NOT_INDEXED"
    INDEXED = "INDEXED"
    INDEXING = "INDEXING"
    INDEX_FAILED = "INDEX_FAILED"

    @classmethod
    def display(cls, value: AIStatus | str | None) -> str:
        if value is None:
            return "Not indexed"
        return " ".join(part.capitalize() for part in str(value).split("_"))


class Confidence(StrEnum):
    SUPPORTED = "SUPPORTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


@dataclass(frozen=True, slots=True)
class Citation:
    chunk_id: str
    page_or_section: str
    text: str

    def to_dict(self) -> dict[str, str]:
        return {
            "chunk_id": self.chunk_id,
            "page_or_section": self.page_or_section,
            "text": self.text,
        }


@dataclass(frozen=True, slots=True)
class AIAnswer:
    asset_id: str
    answer: str
    citations: list[Citation]
    confidence: Confidence

    def to_dict(self) -> dict[str, object]:
        return {
            "asset_id": self.asset_id,
            "answer": self.answer,
            "citations": [c.to_dict() for c in self.citations],
            "confidence": self.confidence.value,
        }


@dataclass(frozen=True, slots=True)
class AIStatusRecord:
    """Recorded status plus the human-readable expectation set for an asset."""

    asset_id: str
    status: AIStatus
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "asset_id": self.asset_id,
            "ai_status": self.status.value,
            "ai_error": self.error,
        }
