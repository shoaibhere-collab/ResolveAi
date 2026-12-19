"""Knowledge document service tests, including tenant isolation."""

import uuid

import pytest

from app.schemas.knowledge_document import (
    DocumentStatus,
    KnowledgeDocumentCreate,
    KnowledgeDocumentUpdate,
)
from app.services import knowledge_document as service
from app.services.errors import ConflictError, NotFoundError


def test_create_and_get_document(session, make_company) -> None:
    company = make_company()

    document = service.create_document(
        session,
        company.id,
        KnowledgeDocumentCreate(
            title="Refund policy",
            content="Refunds within 30 days.",
            source_url="https://acme.test/refunds",
        ),
    )

    assert document.company_id == company.id
    assert document.status == "pending"
    assert service.get_document(session, company.id, document.id) is document


def test_duplicate_title_is_rejected(session, make_company) -> None:
    company = make_company()
    service.create_document(
        session, company.id, KnowledgeDocumentCreate(title="Policy", content="One")
    )

    with pytest.raises(ConflictError):
        service.create_document(
            session,
            company.id,
            KnowledgeDocumentCreate(title="Policy", content="Two"),
        )


def test_list_documents_filters_by_status(session, make_company) -> None:
    company = make_company()
    service.create_document(
        session, company.id, KnowledgeDocumentCreate(title="Pending", content="Text")
    )
    indexed = service.create_document(
        session,
        company.id,
        KnowledgeDocumentCreate(
            title="Indexed", content="Text", status=DocumentStatus.INDEXED
        ),
    )

    documents = service.list_documents(
        session, company.id, status=DocumentStatus.INDEXED
    )

    assert [document.id for document in documents] == [indexed.id]


def test_update_document(session, make_company) -> None:
    company = make_company()
    document = service.create_document(
        session,
        company.id,
        KnowledgeDocumentCreate(title="Policy", content="Text"),
    )

    updated = service.update_document(
        session,
        company.id,
        document.id,
        KnowledgeDocumentUpdate(
            title="New policy", status=DocumentStatus.INDEXED, source_url=None
        ),
    )

    assert updated.title == "New policy"
    assert updated.status == "indexed"
    assert updated.source_url is None


def test_delete_document(session, make_company) -> None:
    company = make_company()
    document = service.create_document(
        session, company.id, KnowledgeDocumentCreate(title="Policy", content="Text")
    )

    service.delete_document(session, company.id, document.id)

    with pytest.raises(NotFoundError):
        service.get_document(session, company.id, document.id)


def test_cross_tenant_access_is_denied(session, make_company) -> None:
    company_a = make_company("acme")
    company_b = make_company("globex")
    document_b = service.create_document(
        session, company_b.id, KnowledgeDocumentCreate(title="B", content="Text")
    )

    with pytest.raises(NotFoundError):
        service.get_document(session, company_a.id, document_b.id)

    with pytest.raises(NotFoundError):
        service.update_document(
            session,
            company_a.id,
            document_b.id,
            KnowledgeDocumentUpdate(title="Hijacked"),
        )

    with pytest.raises(NotFoundError):
        service.delete_document(session, company_a.id, document_b.id)

    assert service.list_documents(session, company_a.id) == []


def test_missing_document_raises(session, make_company) -> None:
    company = make_company()

    with pytest.raises(NotFoundError):
        service.get_document(session, company.id, uuid.uuid4())
