"""Unit tests for word-level chunking."""

import pytest

from app.domain.contracts import SourceChunk
from app.services.chunking import split_sources


def make_page(text: str, page: str = "page 1") -> SourceChunk:
    return SourceChunk(source="pdf", page_or_section=page, text=text)


def test_respects_word_boundaries() -> None:
    text = " ".join(f"word_{i}" for i in range(100))
    chunks = split_sources(asset_id="a1", sources=[make_page(text)], chunk_size=30, overlap=5)
    assert chunks
    assert all(len(c.text.split()) <= 30 for c in chunks)


def test_overlap_reappears_between_windows() -> None:
    text = " ".join(f"tok{i}" for i in range(60))
    chunks = split_sources(asset_id="a1", sources=[make_page(text)], chunk_size=30, overlap=5)
    assert len(chunks) >= 2
    assert chunks[0].text.split()[-5:] == chunks[1].text.split()[:5]


def test_chunking_is_deterministic() -> None:
    page = make_page("one two three four five", "page 2")
    first = split_sources(asset_id="a1", sources=[page], chunk_size=4, overlap=1)
    second = split_sources(asset_id="a1", sources=[page], chunk_size=4, overlap=1)
    assert [c.text for c in first] == [c.text for c in second]


def test_skips_empty_sources() -> None:
    chunks = split_sources(asset_id="a1", sources=[make_page("   ")], chunk_size=30, overlap=5)
    assert chunks == []


def test_invalid_geometry_raises() -> None:
    source = make_page("word_a word_b word_c")
    with pytest.raises(ValueError):
        split_sources(asset_id="a1", sources=[source], chunk_size=0, overlap=0)
    with pytest.raises(ValueError):
        split_sources(asset_id="a1", sources=[source], chunk_size=10, overlap=10)


def test_short_text_yields_single_chunk() -> None:
    chunks = split_sources(
        asset_id="a1", sources=[make_page("short text")], chunk_size=100, overlap=10
    )
    assert len(chunks) == 1
    assert chunks[0].text == "short text"
