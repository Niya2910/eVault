"""Tests for the PDF / DOCX text extractors and the extractor factory."""

from io import BytesIO

import pytest
from docx import Document

from app.domain.contracts import DocSupportError
from app.infrastructure.extractors.docx_extractor import (
    SUPPORTED_DOCX_TYPES,
    DocxDocumentTextExtractor,
)
from app.infrastructure.extractors.factory import get_document_text_extractor
from app.infrastructure.extractors.pdf_extractor import PdfDocumentTextExtractor

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def build_tiny_pdf(pages: list[str]) -> bytes:
    """Build a minimal single-font PDF whose text content streams are explicit."""
    parts: list[bytes] = [b"%PDF-1.4\n", b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"]
    kids: list[str] = []
    streams: list[bytes] = []
    font_no = 3 + 2 * len(pages)
    for index, text in enumerate(pages):
        page_no = 3 + 2 * index
        content_no = 4 + 2 * index
        kids.append(f"{page_no} 0 R")
        stream = f"BT /F1 18 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
        page_header = (
            f"{page_no} 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]"
            f"/Contents {content_no} 0 R/Resources<</Font<</F1 {font_no} 0 R>>>>>>endobj\n"
        ).encode()
        streams.append(page_header)
        streams.append(
            f"{content_no} 0 obj<</Length {len(stream)}>>stream\n"
            f"{stream}\nendstream\nendobj\n".encode()
        )
    pages_obj = f"2 0 obj<</Type/Pages/Kids[{' '.join(kids)}]/Count {len(pages)}>>endobj\n".encode()
    font_obj = f"{font_no} 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n".encode()
    parts += [pages_obj, *streams, font_obj]

    offsets: list[int] = []
    body = b""
    for chunk in parts[1:]:
        offsets.append(len(body))
        body += chunk

    xref = (
        b"xref\n0 "
        + str(len(parts)).encode()
        + b"\n0000000000 65535 f \n"
        + b"".join(f"{off:010d} 00000 n \n".encode() for off in offsets)
    )
    data = parts[0] + body + xref
    data += b"trailer<</Size " + str(len(parts)).encode() + b"/Root 1 0 R>>\n"
    data += b"startxref\n" + b"%d\n" % len(data) + b"%%EOF\n"
    return data


def build_docx(paragraphs: list[tuple[str, str]]) -> bytes:
    buffer = BytesIO()
    document = Document()
    for style, text in paragraphs:
        if text:
            document.add_paragraph(text, style=style)
    document.save(buffer)
    return buffer.getvalue()


def test_pdf_extractor_returns_one_source_per_page() -> None:
    pdf = build_tiny_pdf(["HELLO PETITIONER", "SECOND PAGE CLAUSE"])
    chunks = PdfDocumentTextExtractor().extract(
        asset_id="a1", mime_type="application/pdf", bytes_=pdf
    )
    assert len(chunks) == 2
    assert chunks[0].page_or_section == "page 1"
    assert chunks[0].text == "HELLO PETITIONER"
    assert chunks[1].page_or_section == "page 2"
    assert chunks[1].text == "SECOND PAGE CLAUSE"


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
