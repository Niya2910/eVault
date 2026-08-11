"""PDF document text extractor backed by IBM Docling (structured Markdown).

The legacy per-page ``pypdf`` reader is replaced by Docling, which preserves
headings, tables, and multi-column reading order in the exported Markdown. Each
heading/page segment becomes a SourceChunk that feeds the RAG chunks consumed by
the summarization and grounded-QA prompts.
"""

from __future__ import annotations

from app.infrastructure.extractors.docling_extractor import (
    SUPPORTED_DOCLING_TYPES,
    DoclingDocumentTextExtractor,
    extract_ai_ready_markdown,
)

__all__ = ["SUPPORTED_PDF_TYPES", "PdfDocumentTextExtractor", "extract_ai_ready_markdown"]

SUPPORTED_PDF_TYPES = SUPPORTED_DOCLING_TYPES


class PdfDocumentTextExtractor(DoclingDocumentTextExtractor):
    """Docling-backed PDF extractor; returns one SourceChunk per heading/page."""
