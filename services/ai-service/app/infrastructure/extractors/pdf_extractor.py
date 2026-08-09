"""PDF document text extractor backed by pypdf."""

from __future__ import annotations

from io import BytesIO

from pypdf import PdfReader

from app.domain.contracts import DocumentTextExtractor, SourceChunk

__all__ = ["PdfDocumentTextExtractor"]

SUPPORTED_PDF_TYPES = {"application/pdf", "application/x-pdf", "pdf"}


class PdfDocumentTextExtractor(DocumentTextExtractor):
    """Extracts one SourceChunk per physical page of a PDF."""

    def extract(self, *, asset_id: str, mime_type: str, bytes_: bytes) -> list[SourceChunk]:
        if mime_type not in SUPPORTED_PDF_TYPES:
            raise ValueError(f"unsupported pdf mime_type: {mime_type!r}")
        if not bytes_:
            raise ValueError("empty PDF payload")

        reader = PdfReader(BytesIO(bytes_))
        chunks: list[SourceChunk] = []
        for index, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text:
                text = "[page with no readable text]"
            chunks.append(
                SourceChunk(
                    source="pdf",
                    page_or_section=f"page {index}",
                    text=text,
                )
            )
        return chunks
