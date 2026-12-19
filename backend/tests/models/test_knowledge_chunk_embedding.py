"""Tests for pgvector storage columns on KnowledgeChunk."""

import uuid

import pytest
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import Company, KnowledgeChunk, KnowledgeDocument


def _make_tenant(session: Session) -> Company:
    company = Company(name="Acme", slug="acme")
    session.add(company)
    session.flush()
    return company


def test_chunk_embedding_columns_nullable(session: Session) -> None:
    company = _make_tenant(session)
    document = KnowledgeDocument(title="Policy", content="Text", company=company)
    session.add(document)
    session.flush()

    chunk = KnowledgeChunk(
        company_id=company.id,
        document_id=document.id,
        position=0,
        content="Refunds within 30 days.",
        char_count=22,
    )
    session.add(chunk)
    session.flush()

    assert chunk.embedding is None
    assert chunk.embedding_model is None
    assert chunk.content_hash is None


def test_chunk_stores_384_vector(session: Session) -> None:
    company = _make_tenant(session)
    document = KnowledgeDocument(title="Policy", content="Text", company=company)
    session.add(document)
    session.flush()

    vector = [0.1] * 384
    chunk = KnowledgeChunk(
        company_id=company.id,
        document_id=document.id,
        position=0,
        content="Refunds within 30 days.",
        char_count=22,
        embedding=vector,
        embedding_model="hotchpotch/bekko-embedding-v1-a8m",
        content_hash="a" * 64,
    )
    session.add(chunk)
    session.flush()
    session.refresh(chunk)

    assert chunk.embedding is not None
    assert len(chunk.embedding) == 384
    assert chunk.embedding_model == "hotchpotch/bekko-embedding-v1-a8m"
    assert chunk.content_hash == "a" * 64
    assert isinstance(chunk.id, uuid.UUID)


def test_pgvector_columns_present_in_schema(session: Session) -> None:
    inspector = inspect(session.bind)
    columns = {c["name"] for c in inspector.get_columns("knowledge_chunks")}
    assert "embedding" in columns
    assert "embedding_model" in columns
    assert "content_hash" in columns
