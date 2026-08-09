"""Extractor factory that maps a vault-vended MIME type to an implementation."""

from __future__ import annotations

from app.domain.contracts import DocSupportError, DocumentTextExtractor
from app.infrastructure.extractors.docx_extractor import (
    SUPPORTED_DOCX_TYPES,
    DocxDocumentTextExtractor,
)
from app.infrastructure.extractors.pdf_extractor import (
    SUPPORTED_PDF_TYPES,
    PdfDocumentTextExtractor,
)

__all__ = ["SUPPORTED_MIME_TYPES", "get_document_text_extractor"]

SUPPORTED_MIME_TYPES = SUPPORTED_PDF_TYPES | SUPPORTED_DOCX_TYPES


def get_document_text_extractor(mime_type: str | None) -> DocumentTextExtractor:
    mime = (mime_type or "").lower()
    if mime in SUPPORTED_PDF_TYPES:
        return PdfDocumentTextExtractor()
    if mime in SUPPORTED_DOCX_TYPES:
        return DocxDocumentTextExtractor()
    raise DocSupportError(
        "This file type is not supported for AI intelligence. Supported types are PDF and DOCX."
    )
