"""Docling-backed extraction that turns documents into AI-ready Markdown.

Replaces the legacy per-page PDF reader. Docling natively preserves headings,
tables, lists, and the reading order of multi-column documents in the exported
Markdown. That Markdown is segmented by heading/page into SourceChunk units,
which become the retrieval chunks that feed ``build_summary_prompt`` (and the
grounded QA prompt), giving the summarization model cleaner structured text.

The vault vends decrypted bytes, while Docling converts a path or a URL, so the
bytes are staged in a temporary file before conversion.
"""

from __future__ import annotations

import logging
import re
import tempfile
from pathlib import Path
from threading import Lock

from docling.datamodel.settings import settings as _docling_settings
from docling.document_converter import DocumentConverter

from app.domain.contracts import DocSupportError, DocumentTextExtractor, SourceChunk

logger = logging.getLogger(__name__)

SUPPORTED_DOCLING_TYPES = {
    "application/pdf",
    "application/x-pdf",
    "pdf",
}

_EXTENSION_FOR_MIME = {
    "application/pdf": ".pdf",
    "application/x-pdf": ".pdf",
    "pdf": ".pdf",
}

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_PAGE_BREAK_RE = re.compile(r"<!--\s*PageBreak\s*-->", re.IGNORECASE)
_ARTIFACT_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)

__all__ = [
    "SUPPORTED_DOCLING_TYPES",
    "DoclingDocumentTextExtractor",
    "convert_bytes",
    "extract_ai_ready_markdown",
    "segment_markdown",
]

_DEFAULT_CONVERTER: DocumentConverter | None = None
_CONVERTER_LOCK = Lock()
_APPLIED_SETTINGS = False


def _apply_runtime_settings() -> None:
    """Disable torch.compile so CPU inference needs no C++ toolchain and starts fast.

    Docling's layout model otherwise calls ``torch.compile``, which demands a C++
    compiler (``cl.exe`` on Windows) and JIT-compiles kernels on first use. Both
    are undesirable in the container and on developer machines.
    """
    global _APPLIED_SETTINGS
    if _APPLIED_SETTINGS:
        return
    _docling_settings.inference.compile_torch_models = False
    _APPLIED_SETTINGS = True


def _converter() -> DocumentConverter:
    """Shared DocumentConverter instance (pipeline weights load once)."""
    global _DEFAULT_CONVERTER
    if _DEFAULT_CONVERTER is None:
        with _CONVERTER_LOCK:
            if _DEFAULT_CONVERTER is None:
                _apply_runtime_settings()
                _DEFAULT_CONVERTER = DocumentConverter()
    return _DEFAULT_CONVERTER


def extract_ai_ready_markdown(file_path_or_url: str | Path) -> str:
    """Convert a PDF (local path or URL) into structured Markdown.

    Preserves tables, headings, and lists perfectly for the LLM. Raises the
    underlying Docling exception when parsing fails.
    """
    try:
        result = _converter().convert(str(file_path_or_url))
        return result.document.export_to_markdown()
    except Exception as exc:
        logger.error("Error parsing document with Docling: %s", exc)
        raise


def convert_bytes(content: bytes, *, mime_type: str) -> str:
    """Stage decrypted vault bytes as a temporary file and return its Markdown."""
    extension = _EXTENSION_FOR_MIME.get((mime_type or "").lower(), ".pdf")
    with tempfile.NamedTemporaryFile(suffix=extension, delete=False) as handle:
        handle.write(content)
        handle.flush()
        file_name = handle.name
    try:
        return extract_ai_ready_markdown(file_name)
    finally:
        try:
            Path(file_name).unlink(missing_ok=True)
        except OSError:  # pragma: no cover - best-effort cleanup on Windows
            logger.warning("could not remove temporary file %s", file_name)


def segment_markdown(markdown_text: str) -> list[SourceChunk]:
    """Split Docling Markdown into heading/page-anchored SourceChunk units.

    A new section starts at every ATX heading (``# ...``); Docling page-break
    markers seed ``page N`` labels when no heading is present. Markdown tables
    and list markup are preserved verbatim inside the chunk text.
    """
    chunks: list[SourceChunk] = []
    label = "page 1"
    page = 1
    pending: list[str] = []

    def flush() -> None:
        nonlocal pending
        text = "\n".join(pending).strip()
        if text:
            chunks.append(SourceChunk(source="markdown", page_or_section=label, text=text))
        pending = []

    for raw in markdown_text.splitlines():
        stripped = raw.strip()
        if not stripped:
            continue
        if _PAGE_BREAK_RE.search(stripped):
            page += 1
            flush()
            label = f"page {page}"
            continue
        heading = _HEADING_RE.match(stripped)
        if heading is not None:
            flush()
            label = heading.group(2).strip()
            pending.append(stripped)
            continue
        if _ARTIFACT_COMMENT_RE.search(stripped):
            continue
        pending.append(stripped)

    flush()
    return chunks


class DoclingDocumentTextExtractor(DocumentTextExtractor):
    """Extracts structured Markdown SourceChunks from document bytes via Docling."""

    def extract(self, *, asset_id: str, mime_type: str, bytes_: bytes) -> list[SourceChunk]:
        if (mime_type or "").lower() not in SUPPORTED_DOCLING_TYPES:
            raise ValueError(f"unsupported document mime_type: {mime_type!r}")
        if not bytes_:
            raise ValueError("empty document payload")
        try:
            markdown_text = convert_bytes(bytes_, mime_type=mime_type)
        except Exception as exc:
            raise DocSupportError("This document could not be read for AI intelligence.") from exc
        chunks = segment_markdown(markdown_text)
        if not chunks:
            raise DocSupportError("This document contains no extractable text.")
        return chunks
