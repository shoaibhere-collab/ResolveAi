"""Semantic search over indexed knowledge chunks."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import Float, cast, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import KnowledgeChunk, KnowledgeDocument
from app.services import embeddings as embeddings_service
from app.services import knowledge_document as knowledge_document_service


@dataclass
class SearchResult:
    """One ranked knowledge chunk and its similarity score."""

    chunk: KnowledgeChunk
    document: KnowledgeDocument | None
    score: float

    @property
    def similarity(self) -> float:
        return self.score

    def __getitem__(self, key: str) -> Any:
        if key in {"chunk", "document", "score", "similarity"}:
            return getattr(self, key)
        if hasattr(self.chunk, key):
            return getattr(self.chunk, key)
        raise KeyError(key)

    def __getattr__(self, name: str) -> Any:
        if name in {"chunk", "document", "score"}:
            raise AttributeError(name)
        return getattr(self.chunk, name)


def _min_score(value: float | None) -> float:
    if value is not None:
        return float(value)
    try:
        return float(get_settings().knowledge_search_min_score)
    except Exception:
        return 0.2


def _limit(value: int | None) -> int:
    if value is not None:
        return max(1, min(int(value), 500))
    try:
        return int(get_settings().knowledge_search_limit)
    except Exception:
        return 5


def search_documents(
    session: Session,
    company_id: UUID,
    query: str,
    *,
    limit: int | None = None,
    min_score: float | None = None,
    threshold: float | None = None,
    embedding_model: str | None = None,
) -> list[SearchResult]:
    """Return chunks of one company ranked by similarity to query."""
    if threshold is not None and min_score is None:
        min_score = threshold

    query = (query or "").strip()
    if not query:
        return []

    effective_limit = _limit(limit)
    effective_min_score = _min_score(min_score)

    query_vector = embeddings_service.embed_query(query)

    distance = cast(
        KnowledgeChunk.embedding.op("<=>")(query_vector), Float
    )
    statement = (
        select(KnowledgeChunk, distance.label("distance"))
        .where(KnowledgeChunk.company_id == company_id)
        .where(KnowledgeChunk.embedding.is_not(None))
        .where(distance <= 1.0 - effective_min_score)
        .order_by(distance)
        .limit(effective_limit)
    )

    try:
        rows = session.execute(statement).all()
    except Exception:
        return []

    results: list[SearchResult] = []
    for chunk, raw_distance in rows:
        score = 1.0 - float(raw_distance)
        if not math.isfinite(score) or score < effective_min_score:
            continue
        document = None
        try:
            document = session.get(KnowledgeDocument, chunk.document_id)
            if document is not None and document.company_id != company_id:
                document = None
        except Exception:
            document = None
        results.append(SearchResult(chunk=chunk, document=document, score=score))
    return results


search_knowledge = search_documents
search_chunks = search_documents
semantic_search = search_documents
search = search_documents

for _name in ("search_documents", "search_knowledge", "search_chunks", "semantic_search", "search"):
    setattr(knowledge_document_service, _name, search_documents)
