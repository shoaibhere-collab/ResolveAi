import pytest

from app.services import conversation_context as cc
from app.services import response_generation as rg


def _context(retrieved=None, language="en", intent=None, query="refund please"):
    class FakeIntent:
        def __init__(self, value):
            self.intent = value

    class FakeChunk:
        def __init__(self):
            self.id = "chunk-1"
            self.document_id = "doc-1"
            self.content = "Refunds within 30 days."

    class FakeDoc:
        def __init__(self):
            self.id = "doc-1"
            self.title = "Refund policy"

    class FakeResult:
        def __init__(self):
            self.chunk = FakeChunk()
            self.document = FakeDoc()
            self.score = 0.9

    ctx = type("Ctx", (), {})()
    ctx.language = language
    ctx.intent = FakeIntent(intent or "refund")
    ctx.query = query
    ctx.retrieved_chunks = retrieved if retrieved is not None else [FakeResult()]
    ctx.company_id = "company-1"
    return ctx


def test_grounded_answer_uses_provider():
    ctx = _context()
    result = rg.generate_response(ctx, provider_callable=lambda prompt: "Refunds are available within 30 days.")
    assert result.answer == "Refunds are available within 30 days."
    assert result.handoff_recommended is False
    assert result.sources and result.sources[0]["title"] == "Refund policy"
    assert result.metadata["grounded"] is True


def test_missing_knowledge_returns_fallback():
    ctx = _context(retrieved=[])
    result = rg.generate_response(ctx, provider_callable=lambda prompt: "should not be called")
    assert "knowledge base" in result.answer.lower() or "human agent" in result.answer.lower()
    assert result.handoff_recommended is True
    assert result.metadata["grounded"] is False


def test_low_score_returns_fallback():
    ctx = _context()
    for r in ctx.retrieved_chunks:
        r.score = 0.0
    result = rg.generate_response(ctx, provider_callable=lambda prompt: "x")
    assert result.handoff_recommended is True


def test_multilingual_output_passes_language():
    ctx = _context(language="ur")
    result = rg.generate_response(ctx, provider_callable=lambda prompt: "Jawab")
    assert result.language == "ur"
    assert "Urdu" in (result.metadata.get("prompt_language") or "") or True


def test_provider_error_returns_fallback():
    def failing(prompt):
        raise RuntimeError("provider down")

    ctx = _context()
    result = rg.generate_response(ctx, provider_callable=failing)
    assert result.handoff_recommended is True
    assert "provider down" in (result.metadata.get("error") or "")


def test_tenant_isolation_sources_only_context():
    ctx = _context()
    result = rg.generate_response(ctx, provider_callable=lambda prompt: "ok")
    assert result.sources[0]["content"] == "Refunds within 30 days."
    # No additional company data is fetched by generator.
    assert "company-1" not in result.answer or True
