import math

import pytest

from app.core.config import get_settings
from app.models import Company, KnowledgeChunk, KnowledgeDocument
from app.services import embeddings as emb
from app.services import knowledge_search as ks


def _make_company(session, name, slug):
    company = Company(name=name, slug=slug)
    session.add(company)
    session.flush()
    return company


def _add_chunks(session, company, texts):
    document = KnowledgeDocument(title="FAQ", content=None, company=company)
    session.add(document)
    session.flush()
    vectors = emb.embed_documents(texts)
    for position, (text, vector) in enumerate(zip(texts, vectors)):
        session.add(
            KnowledgeChunk(
                company_id=company.id,
                document_id=document.id,
                position=position,
                content=text,
                char_count=len(text),
                embedding=vector,
                embedding_model=get_settings().embedding_model,
                content_hash=__import__("hashlib").sha256(text.encode()).hexdigest(),
            )
        )
    session.flush()
    return document


@pytest.fixture
def two_tenants(session):
    company_a = _make_company(session, "Acme", "acme")
    company_b = _make_company(session, "Globex", "globex")

    refund_texts = [
        "Refunds are available within 30 days of purchase. Contact support with your order ID to request a refund.",
        "To get your money back, submit a refund request within 30 days and we will process it.",
        "ریفنڈ 30 دنوں کے اندر دستیاب ہے۔ آرڈر آئی ڈی کے ساتھ سپورٹ سے رابطہ کریں۔",
        "Refund 30 dinon ke andar available hai. Order ID ke sath support se contact karein.",
    ]
    unrelated_texts = [
        "Shipping takes three working days. Track your order online.",
        "Password reset: use the forgot password link on the login page.",
    ]
    _add_chunks(session, company_a, refund_texts + unrelated_texts)

    # Company B has different refund policy to test isolation.
    _add_chunks(
        session,
        company_b,
        ["Globex does not offer refunds after 30 days. All sales are final."],
    )
    return company_a, company_b


def test_realistic_search(session, two_tenants, capsys):
    company_a, company_b = two_tenants

    queries = [
        "I want my refund",
        "I want my money back",
        "Please return my payment",
        "mujhe refund chahiye",
        "مجھے ریفنڈ چاہیے",
        "paisa wapas do",
        "How do I reset my password?",
        "When will my order arrive?",
    ]

    with capsys.disabled():
        print("\n=== Semantic search scores (Company A) ===")
    for query in queries:
        results = ks.search_documents(session, company_a.id, query, limit=3, min_score=0.0)
        with capsys.disabled():
            print(f"\nQuery: {query}")
            for result in results:
                print(f"  score={result.score:.4f} :: {result.content[:80]}")
        if "refund" in query.lower() or "money" in query.lower() or "payment" in query.lower() or "refund" in query or "paisa" in query.lower() or "mujhe" in query.lower():
            assert results, f"Expected results for {query}"
            assert results[0].score >= 0.25
        else:
            # unrelated may still return something; just ensure no crash
            pass

    # Threshold behavior: very high threshold should return nothing.
    high = ks.search_documents(session, company_a.id, "I want my refund", min_score=0.99)
    assert high == []

    # Cross-company isolation: company B only sees its own chunk.
    b_results = ks.search_documents(session, company_b.id, "I want my refund", limit=3, min_score=0.0)
    assert b_results
    assert all(r.company_id == company_b.id for r in b_results)
    assert all("Globex" in r.content or "refunds" in r.content.lower() for r in b_results)
    assert "Acme" not in " ".join(r.content for r in b_results)
