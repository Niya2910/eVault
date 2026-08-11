"""Tests for the Docling-backed PDF extractor, Markdown segmentation, DOCX
extractor, and the extractor factory."""

from io import BytesIO

import pytest
from docx import Document

from app.domain.contracts import DocSupportError
from app.infrastructure.extractors.docling_extractor import segment_markdown
from app.infrastructure.extractors.docx_extractor import (
    SUPPORTED_DOCX_TYPES,
    DocxDocumentTextExtractor,
)
from app.infrastructure.extractors.factory import get_document_text_extractor
from app.infrastructure.extractors.pdf_extractor import PdfDocumentTextExtractor

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def build_docx(paragraphs: list[tuple[str, str]]) -> bytes:
    buffer = BytesIO()
    document = Document()
    for style, text in paragraphs:
        if text:
            document.add_paragraph(text, style=style)
    document.save(buffer)
    return buffer.getvalue()


def test_segment_markdown_preserves_headings_and_tables() -> None:
    markdown = (
        "# Overview\n\nThe tenant filed a claim.\n\n"
        "| Party | Role |\n| --- | --- |\n| Alice | Petitioner |\n\n"
        "## Relief Sought\n\nThree weeks of compensation."
    )
    chunks = segment_markdown(markdown)
    assert [c.page_or_section for c in chunks] == ["Overview", "Relief Sought"]
    assert "| Party | Role |" in chunks[0].text
    assert "tenant filed a claim" in chunks[0].text
    assert "Three weeks of compensation" in chunks[1].text
    assert all(c.source == "markdown" for c in chunks)


def test_segment_markdown_labels_page_breaks_without_headings() -> None:
    markdown = "first page text\n<!-- PageBreak -->\nsecond page text"
    chunks = segment_markdown(markdown)
    assert [c.page_or_section for c in chunks] == ["page 1", "page 2"]
    assert chunks[0].text == "first page text"
    assert chunks[1].text == "second page text"


def test_segment_markdown_drops_docling_artifact_comments() -> None:
    markdown = "# Report\n\nbody text\n<!-- image -->\n<!-- table -->\ncontinued."
    chunks = segment_markdown(markdown)
    assert len(chunks) == 1
    assert "<!--" not in chunks[0].text
    assert "continued." in chunks[0].text


def test_pdf_extractor_uses_docling_markdown(monkeypatch: pytest.MonkeyPatch) -> None:
    markdown = (
        "# Contract Overview\n\nThe term is 12 months.\n\n"
        "| Clause | Value |\n| --- | --- |\n| Term | 12 |"
    )
    monkeypatch.setattr(
        "app.infrastructure.extractors.docling_extractor.convert_bytes",
        lambda content, *, mime_type: markdown,
    )
    chunks = PdfDocumentTextExtractor().extract(
        asset_id="a1", mime_type="application/pdf", bytes_=b"pdf"
    )
    assert [c.page_or_section for c in chunks] == ["Contract Overview"]
    assert "| Clause | Value |" in chunks[0].text
    assert "12 months" in chunks[0].text


def test_pdf_extractor_rejects_unreadable_document(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom(content: bytes, *, mime_type: str) -> str:
        raise RuntimeError("docling parse failure")

    monkeypatch.setattr(
        "app.infrastructure.extractors.docling_extractor.convert_bytes", boom
    )
    with pytest.raises(DocSupportError):
        PdfDocumentTextExtractor().extract(
            asset_id="a1", mime_type="application/pdf", bytes_=b"legal"
        )


def test_docx_extractor_groups_by_heading() -> None:
    docx = build_docx(
        [
            ("Heading 1", "Background"),
            ("Normal", "The tenant filed a claim."),
            ("Heading 1", "Relief Sought"),
            ("Normal", "The respondent requests three weeks."),
        ]
    )
    chunks = DocxDocumentTextExtractor().extract(asset_id="a1", mime_type=DOCX_MIME, bytes_=docx)
    assert [c.page_or_section for c in chunks] == ["Background", "Relief Sought"]
    assert chunks[0].text == "The tenant filed a claim."
    assert chunks[1].text == "The respondent requests three weeks."


def test_docx_extractor_flushes_trailing_paragraphs() -> None:
    docx = build_docx([("Normal", "Only a paragraph, no heading.")])
    chunks = DocxDocumentTextExtractor().extract(asset_id="a1", mime_type=DOCX_MIME, bytes_=docx)
    assert chunks[0].page_or_section == "intro"
    assert chunks[0].text == "Only a paragraph, no heading."


def test_factory_rejects_unsupported_mime() -> None:
    with pytest.raises(DocSupportError):
        get_document_text_extractor("image/png")


def test_factory_returns_pdf_extractor_for_pdf_mime() -> None:
    assert isinstance(get_document_text_extractor("application/pdf"), PdfDocumentTextExtractor)


def test_docx_mime_types_are_supported() -> None:
    assert DOCX_MIME in SUPPORTED_DOCX_TYPES
