"""HTTP tests for the knowledge base endpoints.

Covers upload, extraction, listing, viewing, deletion, file validation, role
permissions and cross-tenant isolation.
"""

from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import create_access_token
from app.models import KnowledgeChunk, KnowledgeDocument
from tests.support.files import make_pdf, text_file

DOCUMENTS_URL = "/api/v1/knowledge-documents"


def _headers(user) -> dict[str, str]:
    token, _ = create_access_token(
        user_id=user.id, company_id=user.company_id, role=user.role
    )
    return {"Authorization": f"Bearer {token}"}


def _upload(
    client,
    headers,
    data: bytes,
    *,
    filename: str = "notes.txt",
    content_type: str = "text/plain",
    title: str | None = None,
    source_url: str | None = None,
):
    form: dict[str, str] = {}
    if title is not None:
        form["title"] = title
    if source_url is not None:
        form["source_url"] = source_url
    return client.post(
        DOCUMENTS_URL,
        files={"file": (filename, data, content_type)},
        data=form,
        headers=headers,
    )


@pytest.fixture
def knowledge_settings(client, tmp_path):
    """Point the API at a throw-away storage directory for one test."""
    settings = get_settings().model_copy(
        update={"knowledge_storage_dir": str(tmp_path / "knowledge")}
    )
    client.app.dependency_overrides[get_settings] = lambda: settings
    try:
        yield settings
    finally:
        client.app.dependency_overrides.pop(get_settings, None)


@pytest.fixture
def acme(session, make_company, make_user):
    """Company A with one user per role."""
    company = make_company("acme")
    owner = make_user(company, email="owner@acme.test", role="owner")
    admin = make_user(company, email="admin@acme.test", role="admin")
    agent = make_user(company, email="agent@acme.test", role="agent")
    viewer = make_user(company, email="viewer@acme.test", role="viewer")
    return {
        "company": company,
        "owner": owner,
        "admin": admin,
        "agent": agent,
        "viewer": viewer,
        "owner_headers": _headers(owner),
        "admin_headers": _headers(admin),
        "agent_headers": _headers(agent),
        "viewer_headers": _headers(viewer),
    }


@pytest.fixture
def globex(make_company, make_user):
    """A second tenant with an owner."""
    company = make_company("globex")
    owner = make_user(company, email="owner@globex.test", role="owner")
    return {"company": company, "owner": owner, "headers": _headers(owner)}


def test_upload_requires_authentication(client, knowledge_settings) -> None:
    response = client.post(
        DOCUMENTS_URL, files={"file": ("notes.txt", b"Text", "text/plain")}
    )

    assert response.status_code == 401


def test_owner_uploads_txt_and_chunks_are_stored(
    client, session, knowledge_settings, acme
) -> None:
    content = (
        "Refund policy. A customer can ask for a refund within 30 days. "
        "The support team checks the order and replies within two days."
    )

    response = _upload(
        client, acme["owner_headers"], text_file(content), title="Refund policy"
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Refund policy"
    assert body["status"] == "indexed"
    assert body["content"] is None
    assert body["original_filename"] == "notes.txt"
    assert body["content_type"] == "text/plain"
    assert body["file_size"] == len(text_file(content))
    assert body["chunk_count"] >= 1
    assert body["error_message"] is None
    assert body["company_id"] == str(acme["company"].id)

    document = session.get(KnowledgeDocument, UUID(body["id"]))
    assert document is not None
    assert document.storage_path is not None
    stored = knowledge_settings.knowledge_storage_path / document.storage_path
    assert stored.is_file()
    assert stored.read_bytes() == text_file(content)

    chunks = session.scalars(
        select(KnowledgeChunk)
        .where(KnowledgeChunk.document_id == document.id)
        .order_by(KnowledgeChunk.position)
    ).all()
    assert len(chunks) == body["chunk_count"]
    assert "Refund policy" in chunks[0].content
    assert all(chunk.company_id == acme["company"].id for chunk in chunks)


def test_owner_uploads_pdf_and_text_is_extracted(
    client, session, knowledge_settings, acme
) -> None:
    response = _upload(
        client,
        acme["owner_headers"],
        make_pdf("Shipping takes three working days."),
        filename="shipping.pdf",
        content_type="application/pdf",
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "indexed"
    assert body["original_filename"] == "shipping.pdf"
    assert body["content_type"] == "application/pdf"
    assert body["chunk_count"] == 1

    chunk = session.scalars(
        select(KnowledgeChunk).where(
            KnowledgeChunk.document_id == UUID(body["id"])
        )
    ).one()
    assert "Shipping takes three working days." in chunk.content


def test_admin_can_upload(client, knowledge_settings, acme) -> None:
    response = _upload(
        client, acme["admin_headers"], b"Admin note.", title="Admin note"
    )

    assert response.status_code == 201


def test_agent_and_viewer_cannot_upload(
    client, knowledge_settings, acme
) -> None:
    agent = _upload(client, acme["agent_headers"], b"Agent note.")
    viewer = _upload(client, acme["viewer_headers"], b"Viewer note.")

    assert agent.status_code == 403
    assert viewer.status_code == 403


def test_viewer_can_read_documents(client, knowledge_settings, acme) -> None:
    created = _upload(
        client, acme["owner_headers"], b"Readable text.", title="Readable"
    )

    listing = client.get(DOCUMENTS_URL, headers=acme["viewer_headers"])
    detail = client.get(
        f"{DOCUMENTS_URL}/{created.json()['id']}",
        headers=acme["viewer_headers"],
    )

    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert detail.status_code == 200
    assert detail.json()["title"] == "Readable"


def test_agent_cannot_delete(client, knowledge_settings, acme) -> None:
    created = _upload(
        client, acme["owner_headers"], b"Protected text.", title="Protected"
    )

    response = client.delete(
        f"{DOCUMENTS_URL}/{created.json()['id']}", headers=acme["agent_headers"]
    )

    assert response.status_code == 403


def test_list_filters_by_status_and_title(
    client, knowledge_settings, acme
) -> None:
    _upload(
        client,
        acme["owner_headers"],
        b"Refund rules.",
        filename="refund.txt",
        title="Refund policy",
    )
    _upload(
        client,
        acme["owner_headers"],
        b"Shipping rules.",
        filename="shipping.txt",
        title="Shipping policy",
    )
    _upload(
        client,
        acme["owner_headers"],
        b"%PDF-1.4 broken",
        filename="broken.pdf",
        content_type="application/pdf",
        title="Broken scan",
    )

    search = client.get(
        DOCUMENTS_URL,
        params={"search": "REFUND"},
        headers=acme["owner_headers"],
    )
    failed = client.get(
        DOCUMENTS_URL,
        params={"status": "failed"},
        headers=acme["owner_headers"],
    )
    indexed = client.get(
        DOCUMENTS_URL,
        params={"status": "indexed"},
        headers=acme["owner_headers"],
    )

    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["title"] == "Refund policy"
    assert failed.status_code == 200
    assert failed.json()["total"] == 1
    assert failed.json()["items"][0]["status"] == "failed"
    assert indexed.status_code == 200
    assert indexed.json()["total"] == 2


def test_list_rejects_invalid_status_filter(
    client, knowledge_settings, acme
) -> None:
    response = client.get(
        DOCUMENTS_URL, params={"status": "ready"}, headers=acme["owner_headers"]
    )

    assert response.status_code == 422


def test_unknown_document_returns_404(
    client, knowledge_settings, acme
) -> None:
    response = client.get(
        f"{DOCUMENTS_URL}/{uuid4()}", headers=acme["owner_headers"]
    )

    assert response.status_code == 404


def test_cross_tenant_document_is_not_visible(
    client, session, knowledge_settings, acme, globex
) -> None:
    foreign = _upload(
        client, globex["headers"], b"Globex secret.", title="Secret"
    )
    foreign_id = foreign.json()["id"]
    stored_path = session.get(KnowledgeDocument, UUID(foreign_id)).storage_path

    listing = client.get(DOCUMENTS_URL, headers=acme["owner_headers"])
    detail = client.get(
        f"{DOCUMENTS_URL}/{foreign_id}", headers=acme["owner_headers"]
    )
    deleted = client.delete(
        f"{DOCUMENTS_URL}/{foreign_id}", headers=acme["owner_headers"]
    )

    assert listing.status_code == 200
    assert listing.json()["total"] == 0
    assert detail.status_code == 404
    assert deleted.status_code == 404
    # A failed cross-tenant delete must not remove the owner's file.
    assert (knowledge_settings.knowledge_storage_path / stored_path).is_file()


@pytest.mark.parametrize(
    ("filename", "content_type", "data"),
    [
        ("notes.docx", "application/msword", b"Not supported"),
        ("notes.txt", "application/pdf", b"Plain text"),
        ("notes.pdf", "text/plain", b"%PDF-1.4 valid enough"),
        ("notes.pdf", "application/pdf", b"Not a real PDF"),
        ("notes.txt", "text/plain", b""),
        ("notes.txt", "text/plain", b"   \n\t  "),
    ],
)
def test_invalid_upload_is_rejected(
    client, knowledge_settings, acme, filename, content_type, data
) -> None:
    response = _upload(
        client, acme["owner_headers"], data, filename=filename, content_type=content_type
    )

    assert response.status_code == 422


def test_file_above_the_size_limit_is_rejected(
    client, knowledge_settings, acme
) -> None:
    knowledge_settings.knowledge_max_file_size_bytes = 20

    response = _upload(
        client, acme["owner_headers"], b"x" * 21, title="Too large"
    )

    assert response.status_code == 413


def test_duplicate_title_is_rejected(
    client, knowledge_settings, acme
) -> None:
    first = _upload(
        client, acme["owner_headers"], b"First body", title="Policy"
    )
    second = _upload(
        client, acme["owner_headers"], b"Second body", title="Policy"
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_invalid_source_url_is_rejected(
    client, knowledge_settings, acme
) -> None:
    response = _upload(
        client,
        acme["owner_headers"],
        b"Policy text",
        title="Policy",
        source_url="not-a-url",
    )

    assert response.status_code == 422


def test_corrupt_pdf_is_recorded_as_failed(
    client, session, knowledge_settings, acme
) -> None:
    response = _upload(
        client,
        acme["owner_headers"],
        b"%PDF-1.4 broken",
        filename="broken.pdf",
        content_type="application/pdf",
        title="Broken scan",
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "failed"
    assert body["error_message"]
    assert body["chunk_count"] == 0

    document = session.get(KnowledgeDocument, UUID(body["id"]))
    stored = knowledge_settings.knowledge_storage_path / document.storage_path
    assert stored.is_file()


def test_delete_removes_file_and_chunks(
    client, session, knowledge_settings, acme
) -> None:
    created = _upload(
        client, acme["owner_headers"], b"Temporary body", title="Temporary"
    )
    document_id = UUID(created.json()["id"])
    document = session.get(KnowledgeDocument, document_id)
    stored = knowledge_settings.knowledge_storage_path / document.storage_path
    assert stored.is_file()

    response = client.delete(
        f"{DOCUMENTS_URL}/{document_id}", headers=acme["owner_headers"]
    )

    assert response.status_code == 204
    assert not stored.exists()
    assert session.get(KnowledgeDocument, document_id) is None
    assert (
        session.scalars(
            select(KnowledgeChunk).where(
                KnowledgeChunk.document_id == document_id
            )
        ).all()
        == []
    )


def test_file_name_cannot_choose_a_storage_path(
    client, session, knowledge_settings, acme
) -> None:
    response = _upload(
        client,
        acme["owner_headers"],
        b"Safe path",
        filename="../../escape.txt",
        title="Safe path",
    )

    assert response.status_code == 201
    body = response.json()
    assert body["original_filename"] == "escape.txt"

    document = session.get(KnowledgeDocument, UUID(body["id"]))
    root = Path(knowledge_settings.knowledge_storage_path).resolve()
    stored = (root / document.storage_path).resolve()
    assert stored.is_file()
    assert root in stored.parents
    assert not (root.parent / "escape.txt").exists()


import hashlib
import math


def test_upload_stores_embeddings(client, session, knowledge_settings, acme, monkeypatch) -> None:
    vector = [1.0 / math.sqrt(384)] * 384

    def fake_embed(texts):
        return [list(vector) for _ in texts]

    monkeypatch.setattr("app.services.knowledge_document.embed_documents", fake_embed)

    content = "Refund policy. Customers can request a refund within 30 days."
    response = _upload(
        client, acme["owner_headers"], text_file(content), title="Embeddings"
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "indexed"
    assert body["chunk_count"] >= 1

    from app.core.config import get_settings

    model_name = get_settings().embedding_model
    chunks = session.scalars(
        select(KnowledgeChunk).where(
            KnowledgeChunk.document_id == UUID(body["id"])
        )
    ).all()
    assert len(chunks) == body["chunk_count"]
    for chunk in chunks:
        assert chunk.embedding is not None
        assert len(chunk.embedding) == 384
        assert chunk.embedding_model == model_name
        assert chunk.content_hash == hashlib.sha256(
            chunk.content.encode("utf-8")
        ).hexdigest()


def test_upload_embeds_in_bounded_batches(
    client, session, knowledge_settings, acme, monkeypatch
) -> None:
    vector = [1.0 / math.sqrt(384)] * 384
    calls: list[int] = []

    def fake_embed(texts):
        calls.append(len(texts))
        return [list(vector) for _ in texts]

    monkeypatch.setattr("app.services.knowledge_document.embed_documents", fake_embed)
    monkeypatch.setattr(
        "app.services.knowledge_document.split_into_chunks",
        lambda text, chunk_size, overlap: [f"chunk {index}" for index in range(20)],
    )

    response = _upload(
        client, acme["owner_headers"], b"placeholder text", title="Batched"
    )

    assert response.status_code == 201
    assert calls
    assert max(calls) <= 16
    assert sum(calls) == 20


def test_upload_records_embedding_failure(
    client, session, knowledge_settings, acme, monkeypatch
) -> None:
    def fail(texts):
        raise RuntimeError("embedding boom")

    monkeypatch.setattr("app.services.knowledge_document.embed_documents", fail)

    response = _upload(
        client, acme["owner_headers"], text_file("Some text."), title="Broken embeddings"
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "failed"
    assert body["chunk_count"] == 0
    assert "embedding boom" in (body["error_message"] or "")

    chunks = session.scalars(
        select(KnowledgeChunk).where(
            KnowledgeChunk.document_id == UUID(body["id"])
        )
    ).all()
    assert chunks == []

def test_knowledge_storage_dir_custom_and_missing(
    client, knowledge_settings, acme, tmp_path
) -> None:
    """Verify the storage directory can be customized and is created when missing."""
    # The knowledge_settings fixture already uses a temporary directory
    custom_dir = knowledge_settings.knowledge_storage_path
    assert not custom_dir.exists()  # Should be missing initially

    # Upload a file; the directory should be created automatically
    response = _upload(
        client,
        acme["owner_headers"],
        b"Custom storage test content",
        title="Custom storage",
    )

    assert response.status_code == 201
    body = response.json()
    # Verify the directory was created
    assert custom_dir.exists()
    # Verify the file exists under the custom directory
    from pathlib import Path
    relative = Path(str(acme["company"].id)) / f"{body['id']}.txt"
    target = custom_dir / relative
    assert target.is_file()
