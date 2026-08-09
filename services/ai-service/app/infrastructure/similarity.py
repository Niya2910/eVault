"""Vector-space metrics shared by every VectorStoreProvider implementation.

Cosine similarity is small enough to live in one place and to be reasoned about
in tests rather than hidden inside a vector database client.
"""

from __future__ import annotations

import math

__all__ = ["cosine_similarity"]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        raise ValueError("vectors must share the same dimension")
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)
