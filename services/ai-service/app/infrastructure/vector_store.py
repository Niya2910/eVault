"""Vector store providers: an in-memory store and a Qdrant-backed store."""

from __future__ import annotations

import uuid
from collections import defaultdict
from typing import cast

from qdrant_client import QdrantClient
from qdrant_client import models as qmodels
from shared.logging import get_logger

from app.domain.contracts import VectorPoint, VectorPointHit, VectorStoreProvider
from app.infrastructure.similarity import cosine_similarity

log = get_logger(__name__)

__all__ = ["InMemoryVectorStore", "QdrantVectorStore"]


def vector_scalar(vector: object) -> list[float]:
    return cast(list[float], vector)


def point_id(chunk_id: str) -> str:
    """Map a free-form chunk id onto a valid Qdrant point id.

    Qdrant only accepts unsigned integers or UUIDs as point ids, so the
    sha256-derived chunk ids are projected onto stable UUIDs. The original
    chunk id is kept in the point payload and restored on retrieval.
    """
    return str(uuid.uuid5(uuid.NAMESPACE_X500, chunk_id))


class InMemoryVectorStore(VectorStoreProvider):
    """Deterministic, dependency-light store for unit tests and local demos."""

    def __init__(self) -> None:
        self._points: dict[str, VectorPoint] = {}
        self._asset_ids: dict[str, set[str]] = defaultdict(set)

    async def upsert(self, point: VectorPoint) -> None:
        self._points[point.chunk_id] = point
        self._asset_ids[point.asset_id].add(point.chunk_id)

    async def search(
        self,
        *,
        embedding: list[float],
        asset_id: str,
        top_k: int,
        min_score: float = -1.0,
    ) -> list[VectorPointHit]:
        candidates = [self._points[cid] for cid in self._asset_ids[asset_id]]
        scored = sorted(
            (
                VectorPointHit(point=point, score=cosine_similarity(embedding, point.embedding))
                for point in candidates
            ),
            key=lambda hit: hit.score,
            reverse=True,
        )
        return [hit for hit in scored if hit.score >= min_score][:top_k]

    async def delete_asset(self, asset_id: str) -> None:
        for chunk_id in self._asset_ids.pop(asset_id, set()):
            self._points.pop(chunk_id, None)


class QdrantVectorStore(VectorStoreProvider):
    """Persistent vector store backed by Qdrant.

    The collection stores chunk text, page/section, and asset id in payload so
    that retrieval can be restricted to a single asset before ranking.
    """

    def __init__(
        self, *, url: str, collection: str, dimensions: int, timeout_seconds: float
    ) -> None:
        self._client = QdrantClient(url=url, timeout=int(timeout_seconds))
        self._collection = collection
        self._dimensions = dimensions

    def _collection_size(self) -> int | None:
        """Return the configured vector size of the existing collection, if any."""
        info = self._client.get_collection(self._collection)
        vectors = info.config.params.vectors
        if isinstance(vectors, dict):
            sizes = [params.size for params in vectors.values()]
            return sizes[0] if sizes else None
        if vectors is None:
            return None
        return vectors.size

    def _ensure_collection(self) -> None:
        """Create the collection, or safely migrate it when its dimension changed.

        Qdrant cannot alter a collection's vector size in place, so a dev
        collection created with a different embedding dimension (e.g. 1536 from
        an OpenAI default) is recreated with the configured dimension (e.g. 768
        for nomic-embed-text) rather than mixing incompatible vectors.
        """
        if self._client.collection_exists(self._collection):
            current_size = self._collection_size()
            if current_size is not None and current_size != self._dimensions:
                log.warning(
                    "collection %s has dimension %s but %s is configured; "
                    "recreating the development collection",
                    self._collection,
                    current_size,
                    self._dimensions,
                )
                self._client.delete_collection(self._collection)
        if not self._client.collection_exists(self._collection):
            self._client.create_collection(
                collection_name=self._collection,
                vectors_config=qmodels.VectorParams(
                    size=self._dimensions,
                    distance=qmodels.Distance.COSINE,
                ),
            )

    async def upsert(self, point: VectorPoint) -> None:
        self._ensure_collection()
        self._client.upsert(
            collection_name=self._collection,
            points=[
                qmodels.PointStruct(
                    id=point_id(point.chunk_id),
                    vector=point.embedding,
                    payload={
                        "asset_id": point.asset_id,
                        "chunk_id": point.chunk_id,
                        "page_or_section": point.page_or_section,
                        "text": point.text,
                    },
                )
            ],
        )

    async def search(
        self,
        *,
        embedding: list[float],
        asset_id: str,
        top_k: int,
        min_score: float = -1.0,
    ) -> list[VectorPointHit]:
        if not self._client.collection_exists(self._collection):
            return []
        self._ensure_collection()
        result = self._client.query_points(
            collection_name=self._collection,
            query=embedding,
            query_filter=qmodels.Filter(
                must=[
                    qmodels.FieldCondition(key="asset_id", match=qmodels.MatchValue(value=asset_id))
                ]
            ),
            limit=top_k,
            with_payload=True,
            score_threshold=min_score,
        )
        hits: list[VectorPointHit] = []
        for scored in result.points:
            payload = scored.payload or {}
            point = VectorPoint(
                chunk_id=str(payload.get("chunk_id", scored.id)),
                asset_id=str(payload.get("asset_id", asset_id)),
                page_or_section=str(payload.get("page_or_section", "")),
                text=str(payload.get("text", "")),
                embedding=vector_scalar(scored.vector),
            )
            hits.append(VectorPointHit(point=point, score=float(scored.score)))
        return hits

    async def delete_asset(self, asset_id: str) -> None:
        if not self._client.collection_exists(self._collection):
            return
        self._client.delete(
            collection_name=self._collection,
            points_selector=qmodels.FilterSelector(
                filter=qmodels.Filter(
                    must=[
                        qmodels.FieldCondition(
                            key="asset_id", match=qmodels.MatchValue(value=asset_id)
                        )
                    ]
                )
            ),
        )
