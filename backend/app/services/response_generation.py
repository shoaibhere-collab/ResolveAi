"""AI response generation for support conversations.

Generation is grounded in the retrieved company knowledge from a
ConversationContext. It does not persist messages or touch the frontend.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import httpx

from app.core.config import get_settings
from app.services import conversation_context as context_service


@dataclass
class GeneratedResponse:
    answer: str
    language: str
    intent: str | None
    sources: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    handoff_recommended: bool = False

    def __getitem__(self, key: str) -> Any:
        if key in {"answer", "language", "intent", "sources", "metadata", "handoff_recommended"}:
            return getattr(self, key)
        raise KeyError(key)


def _settings():
    return get_settings()


def _language_name(language: str) -> str:
    if language == "ur":
        return "Urdu or Roman Urdu, matching the user's language"
    return "English"


def _sources_from_context(context) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    for result in getattr(context, "retrieved_chunks", []) or []:
        chunk = getattr(result, "chunk", None) or getattr(result, "chunk", None)
        if chunk is None and hasattr(result, "content"):
            chunk = result
        document = getattr(result, "document", None)
        sources.append(
            {
                "chunk_id": getattr(chunk, "id", None),
                "document_id": getattr(document, "id", None)
                if document is not None
                else getattr(chunk, "document_id", None),
                "title": getattr(document, "title", None) if document is not None else None,
                "score": getattr(result, "score", None),
                "content": getattr(chunk, "content", None) if chunk is not None else None,
            }
        )
    return sources


def _has_grounded_context(context) -> bool:
    chunks = getattr(context, "retrieved_chunks", None) or []
    if not chunks:
        return False
    try:
        min_score = float(_settings().ai_min_grounded_score)
    except Exception:
        min_score = 0.2
    scores = [float(getattr(item, "score", 0.0) or 0.0) for item in chunks]
    return max(scores, default=0.0) >= min_score


def _fallback_answer(language: str) -> str:
    if language == "ur":
        return (
            "Mujhe is sawal ka jawab company knowledge base mein nahi mila. "
            "Main aap ko human agent se connect karta hoon."
        )
    return (
        "I could not find this answer in the company knowledge base. "
        "I will connect you with a human agent."
    )


def _build_prompt(context) -> str:
    chunks = getattr(context, "retrieved_chunks", []) or []
    lines = [
        "You are a customer support assistant.",
        "Answer only using the company knowledge below.",
        "If the answer is not present, say you do not know and recommend human handoff.",
        f"Respond in {_language_name(getattr(context, 'language', 'en'))}.",
        "",
        "Company knowledge:",
    ]
    for index, result in enumerate(chunks, start=1):
        chunk = getattr(result, "chunk", None) or result
        document = getattr(result, "document", None)
        title = getattr(document, "title", None) if document is not None else None
        content = getattr(chunk, "content", "")
        lines.append(f"[{index}] {title or 'Document'}: {content}")
    lines.append("")
    lines.append(f"Customer message: {getattr(context, 'query', '')}")
    return "\n".join(lines)


def _call_provider(prompt: str) -> str:
    """Call the configured provider. Patch this in tests."""
    settings = _settings()
    base = (settings.ai_api_base or "").rstrip("/")
    url = f"{base}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if settings.ai_api_key:
        headers["Authorization"] = f"Bearer {settings.ai_api_key}"
    payload = {
        "model": settings.ai_model,
        "messages": [
            {"role": "system", "content": "You are a helpful support assistant."},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": settings.ai_max_tokens,
        "temperature": settings.ai_temperature,
    }
    with httpx.Client(timeout=settings.ai_timeout_seconds) as client:
        response = client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
    choices = data.get("choices") or []
    if choices:
        return (choices[0].get("message") or {}).get("content", "").strip()
    return ""


def generate_response(context, *, provider_callable=None) -> GeneratedResponse:
    """Generate a response from a ConversationContext."""
    language = getattr(context, "language", "en")
    intent = getattr(getattr(context, "intent", None), "intent", None)
    sources = _sources_from_context(context)

    if not _has_grounded_context(context):
        return GeneratedResponse(
            answer=_fallback_answer(language),
            language=language,
            intent=intent,
            sources=sources,
            metadata={"provider": None, "grounded": False},
            handoff_recommended=True,
        )

    prompt = _build_prompt(context)
    call = provider_callable or _call_provider
    try:
        answer = call(prompt)
    except Exception as exc:
        return GeneratedResponse(
            answer=_fallback_answer(language),
            language=language,
            intent=intent,
            sources=sources,
            metadata={"provider": _settings().ai_provider, "error": str(exc), "grounded": True},
            handoff_recommended=True,
        )

    if not answer:
        answer = _fallback_answer(language)
        handoff = True
    else:
        handoff = False

    return GeneratedResponse(
        answer=answer,
        language=language,
        intent=intent,
        sources=sources,
        metadata={
            "provider": _settings().ai_provider,
            "model": _settings().ai_model,
            "grounded": True,
        },
        handoff_recommended=handoff,
    )


# Compatibility aliases.
generate = generate_response
generate_reply = generate_response
create_response = generate_response
respond = generate_response
