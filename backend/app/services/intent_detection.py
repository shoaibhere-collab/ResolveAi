"""Lightweight multilingual intent detection.

No paid API and no local model is used. Detection is based on keyword and
phrase matching for English and Roman Urdu. The company id keeps calls scoped
to one tenant, even though detection itself does not read tenant data.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID


INTENTS = (
    "refund",
    "cancellation",
    "technical_issue",
    "account_access",
    "shipping",
    "order_status",
    "billing",
    "general_inquiry",
)

ROMAN_URDU_MARKERS = {
    "mujhe",
    "mujhay",
    "chahye",
    "chahiye",
    "kro",
    "kardo",
    "kaam",
    "hai",
    "hain",
    "karna",
    "karo",
    "nahi",
    "nahin",
    "chahiye",
    "wapas",
    "paisa",
    "paise",
    "kahan",
    "kab",
    "kya",
    "masla",
    "kharab",
    "band",
    "dena",
    "aayega",
    "ka",
    "ke",
    "ki",
    "se",
    "ko",
    "ne",
    "bhi",
    "aur",
    "ho",
    "raha",
    "rahi",
    "nahi",
}

URDU_SCRIPT_RANGE = ("\u0600", "\u06ff")

KEYWORDS: dict[str, dict[str, list[str]]] = {
    "refund": {
        "en": [
            "refund",
            "money back",
            "return payment",
            "return my payment",
            "return my money",
            "reimburse",
            "chargeback",
            "get my money",
        ],
        "ur": [
            "refund",
            "paisa wapas",
            "paise wapas",
            "wapas karo",
            "refund chahiye",
            "refund dena",
            "payment wapas",
            "paise return",
            "paisa return",
        ],
    },
    "billing": {
        "en": [
            "bill",
            "invoice",
            "charge",
            "payment",
            "subscription",
            "pricing",
            "price",
            "plan",
            "upgrade",
            "downgrade",
            "receipt",
        ],
        "ur": [
            "bill",
            "invoice",
            "charge",
            "payment",
            "subscription",
            "price",
            "plan",
            "paisa",
            "fees",
            "charges",
        ],
    },
    "cancellation": {
        "en": [
            "cancel",
            "cancellation",
            "unsubscribe",
            "unsubscribe from",
            "cancel my subscription",
            "stop service",
            "terminate",
            "end subscription",
        ],
        "ur": [
            "cancel",
            "cancel karna",
            "band karo",
            "subscription band",
            "service band",
            "rukwa",
            "band kardo",
        ],
    },
    "technical_issue": {
        "en": [
            "error",
            "bug",
            "not working",
            "broken",
            "crash",
            "issue",
            "problem",
            "failed",
            "down",
            "outage",
            "glitch",
            "does not work",
        ],
        "ur": [
            "error",
            "kaam nahi",
            "nahi chal",
            "problem",
            "issue",
            "down",
            "crash",
            "kharab",
            "masla",
            "nahi ho raha",
        ],
    },
    "order_status": {
        "en": [
            "order status",
            "track",
            "tracking",
            "where is my order",
            "delivery status",
            "shipment status",
        ],
        "ur": [
            "order status",
            "track",
            "tracking",
            "order kahan",
            "delivery",
            "shipment",
            "order ka status",
            "order kab aayega",
        ],
    },
    "account_access": {
        "en": [
            "login",
            "log in",
            "sign in",
            "password",
            "sign in",
            "access",
            "account",
            "locked",
            "reset password",
            "forgot password",
        ],
        "ur": [
            "login",
            "log in",
            "sign in",
            "password",
            "sign in",
            "account",
            "lock",
            "reset password",
            "forgot password",
        ],
    },
    "shipping": {
        "en": [
            "shipping",
            "delivery",
            "courier",
            "dispatch",
            "shipped",
            "shipment",
            "my shipment",
            "arrive",
            "arrival",
        ],
        "ur": [
            "shipping",
            "delivery",
            "courier",
            "dispatch",
            "shipped",
            "aana",
            "kab aayega",
        ],
    },
}


@dataclass
class IntentResult:
    intent: str
    confidence: float
    language: str

    @property
    def detected_language(self) -> str:
        return self.language

    @property
    def score(self) -> float:
        return self.confidence

    def __getitem__(self, key: str) -> Any:
        if key in {"intent", "confidence", "language", "detected_language", "score"}:
            return getattr(self, key)
        raise KeyError(key)


def detect_language(text: str) -> str:
    """Return ``en`` or ``ur`` for English or Urdu/Roman Urdu text."""
    value = text or ""
    if any("\u0600" <= char <= "\u06ff" for char in value):
        return "ur"
    tokens = {token.strip(".,!?").lower() for token in value.split()}
    if tokens & ROMAN_URDU_MARKERS:
        return "ur"
    return "en"


def _score_intent(text: str, intent: str, language: str) -> int:
    lowered = (text or "").lower()
    lang = "ur" if language == "ur" else "en"
    total = 0
    for keyword in KEYWORDS[intent][lang]:
        if keyword in lowered:
            total += 2 if " " in keyword else 1
    # Also check the other language's keywords for mixed input.
    other = "en" if lang == "ur" else "ur"
    for keyword in KEYWORDS[intent][other]:
        if keyword in lowered:
            total += 2 if " " in keyword else 1

    # Domain-specific precedence keeps overlapping intents apart: an explicit
    # action or object word beats a generic shared word on a tie.
    if intent == "order_status" and "order" in lowered:
        total += 5
    if intent == "shipping" and any(
        word in lowered for word in ("ship", "shipping", "shipment", "delivery", "courier", "dispatch")
    ):
        total += 5
    if intent == "cancellation" and any(
        word in lowered for word in ("cancel", "unsubscribe", "terminate", "band")
    ):
        total += 5
    if intent == "refund" and any(
        word in lowered for word in ("refund", "wapas", "money back", "return")
    ):
        total += 5
    return total


def detect_intent(first, company_id=None, text=None, **kwargs) -> IntentResult:
    """Detect one support intent.

    Accepts either ``detect_intent(text)`` or
    ``detect_intent(session, company_id, text)``.
    """
    if isinstance(first, str):
        query = first
    elif isinstance(text, str):
        query = text
    elif isinstance(company_id, str):
        query = company_id
    else:
        query = ""

    language = detect_language(query)
    scores = {
        intent: _score_intent(query, intent, language) for intent in INTENTS if intent != "general_inquiry"
    }
    best_intent = max(scores, key=scores.get) if scores else "general_inquiry"
    best_score = scores.get(best_intent, 0)

    if best_score <= 0:
        return IntentResult(
            intent="general_inquiry", confidence=0.2, language=language
        )

    confidence = min(0.95, 0.8 + 0.05 * min(best_score - 1, 3))
    return IntentResult(intent=best_intent, confidence=confidence, language=language)


# Compatibility aliases.
classify_intent = detect_intent
get_intent = detect_intent
predict_intent = detect_intent


def detect_intent_for_company(session, company_id, text, **kwargs) -> IntentResult:
    return detect_intent(session, company_id, text, **kwargs)
