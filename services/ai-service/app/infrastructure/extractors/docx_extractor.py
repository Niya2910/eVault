"""DOCX document text extractor backed by python-docx."""

from __future__ import annotations

from io import BytesIO

from docx import Document

from app.domain.contracts import DocumentTextExtractor, SourceChunk

__all__ = ["DocxDocumentTextExtractor"]

SUPPORTED_DOCX_TYPES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document.macrosenabled",
    "application/docx",
    "docx",
}


class DocxDocumentTextExtractor(DocumentTextExtractor):
    """Batches DOCX body paragraphs into section-anchored SourceChunk units."""

    def extract(self, *, asset_id: str, mime_type: str, bytes_: bytes) -> list[SourceChunk]:
        if mime_type not in SUPPORTED_DOCX_TYPES:
            raise ValueError(f"unsupported docx mime_type: {mime_type!r}")
        if not bytes_:
            raise ValueError("empty DOCX payload")

        document = Document(BytesIO(bytes_))
        sources: list[SourceChunk] = []
        current_section = "intro"
        current_text: list[str] = []

        def flush() -> None:
            text = " ".join(current_text).strip()
            if text:
                sources.append(
                    SourceChunk(
                        source="docx",
                        page_or_section=current_section,
                        text=text,
                    )
                )

        for paragraph in document.paragraphs:
            style = paragraph.style.name if paragraph.style is not None else ""
            style_name = style.strip().lower()
            text = paragraph.text.strip()
            if not text:
                continue
            if style_name.startswith("heading"):
                flush()
                current_section = text
                current_text = []
            else:
                current_text.append(text)

        flush()
        if not sources:  # pragma: no cover - defensive for empty documents
            raise ValueError("document contains no text")
        return sources
