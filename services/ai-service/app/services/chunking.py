"""Deterministic word-conscious splitting of extracted sources into chunks.

Chunking operates on the SourceChunk units produced by an extractor and emits
(text, page_or_section) fragments sized for embedding. Boundaries are kept on
word edges (never inside a token) and an overlap is re-introduced so that
context does not vanish at the seams.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.contracts import SourceChunk

__all__ = ["PreChunk", "split_sources"]


@dataclass(frozen=True, slots=True)
class PreChunk:
    asset_id: str
    source: str
    page_or_section: str
    text: str


def split_sources(
    *, asset_id: str, sources: list[SourceChunk], chunk_size: int, overlap: int
) -> list[PreChunk]:
    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must satisfy 0 <= overlap < chunk_size")

    chunks: list[PreChunk] = []
    for source in sources:
        tokens = source.text.split()
        if not tokens:
            continue
        step = chunk_size - overlap
        num_windows = max(1, (len(tokens) + step - 1) // step)
        for window_index in range(num_windows):
            start = window_index * step
            end = min(start + chunk_size, len(tokens))
            if start >= len(tokens):
                break
            text = " ".join(tokens[start:end])
            chunks.append(
                PreChunk(
                    asset_id=asset_id,
                    source=source.source,
                    page_or_section=source.page_or_section,
                    text=text,
                )
            )
    return chunks
