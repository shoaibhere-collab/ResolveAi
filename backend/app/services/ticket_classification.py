"""AI-assisted ticket classification.

Classifies support text or an existing ticket/conversation into a category,
priority and intent. Classification is deterministic and local: it uses
keyword and phrase signals for English, Urdu script and Roman Urdu.

The service is read-only. It never changes a ticket's status, priority or
assignee. A low-confidence result is marked for human review and stays
unassigned.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import Ticket
from app.services import conversation as conversation_service
from app.services import intent_detection as intent_service
from app.services import ticket as ticket_service
from app.services.message import list_messages

TICKET_CATEGORIES = (
    "refund",
    "billing",
    "cancellation",
    "technical_issue",
    "account_access",
    "order_status",
    "shipping",
    "general_inquiry",
)

TICKET_PRIORITIES = ("low", "normal", "high", "urgent")

CONFIDENCE_THRESHOLD = 0.55

# Each keyword is matched case-insensitively. Multi-word entries score higher.
CATEGORY_KEYWORDS: dict[str, dict[str, tuple[str, ...]]] = {
    "refund": {
        "en": (
            "refund", "money back", "return my payment", "return my money",
            "reimburse", "chargeback", "duplicate charge", "charged twice",
            "double charge", "extra charge", "credit my account",
        ),
        "roman_urdu": (
            "refund", "paisa wapas", "paise wapas", "wapas karo", "paisa return",
            "paise return", "refund chahiye", "refund dena", "payment wapas",
            "double charge", "do baar charge", "extra charge",
        ),
        "urdu": (
            "ریفنڈ", "رقم واپس", "پیسے واپس", "واپس کریں", "واپس کرو",
            "ڈبل چارج", "دو بار چارج", "ادائیگی واپس", "پیسے لوٹائیں",
        ),
    },
    "billing": {
        "en": (
            "bill", "billing", "invoice", "charge", "payment", "subscription",
            "pricing", "price", "plan", "upgrade", "downgrade", "receipt",
            "seat count", "billing address", "annual invoice",
        ),
        "roman_urdu": (
            "bill", "billing", "invoice", "charge", "payment", "subscription",
            "plan", "price", "paisa", "fees", "charges", "billing",
        ),
        "urdu": (
            "بل", "بلنگ", "انوائس", "چارج", "ادائیگی", "سبسکرپشن", "پلان",
            "قیمت", "رسید", "فیس", "رقم",
        ),
    },
    "cancellation": {
        "en": (
            "cancel", "cancellation", "unsubscribe", "terminate", "stop service",
            "end subscription", "close my account", "delete my account",
        ),
        "roman_urdu": (
            "cancel", "cancel karna", "band karo", "subscription band",
            "service band", "rukwa", "band kardo", "khatam karo",
        ),
        "urdu": (
            "منسوخ", "کینسل", "بند کریں", "سبسکرپشن بند", "سروس بند",
            "ختم کریں", "رکوا",
        ),
    },
    "technical_issue": {
        "en": (
            "error", "bug", "not working", "broken", "crash", "issue", "problem",
            "failed", "failure", "down", "outage", "glitch", "stuck", "stalls",
            "does not work", "cannot upload", "cannot export",
        ),
        "roman_urdu": (
            "error", "kaam nahi", "nahi chal", "problem", "issue", "down",
            "crash", "kharab", "masla", "nahi ho raha", "band ho gaya",
            "chal nahi raha",
        ),
        "urdu": (
            "خرابی", "مسئلہ", "کام نہیں", "بند", "کریش", "غلطی", "ناکام",
            "چل نہیں رہا", "رک گیا", "بگ",
        ),
    },
    "account_access": {
        "en": (
            "login", "log in", "sign in", "signin", "password", "access",
            "locked", "locked out", "reset password", "forgot password",
            "two-factor", "2fa", "one-time code", "verification code", "otp",
            "sso", "saml",
        ),
        "roman_urdu": (
            "login", "log in", "sign in", "password", "account", "lock",
            "locked", "code nahi", "otp nahi", "reset password",
            "password reset", "account lock", "login nahi",
        ),
        "urdu": (
            "لاگ ان", "پاس ورڈ", "اکاؤنٹ", "لاک", "کوڈ", "او ٹی پی",
            "تصدیق", "لاگن", "لاک ہو گیا",
        ),
    },
    "shipping": {
        "en": (
            "shipping", "delivery", "courier", "dispatch", "shipped",
            "shipment", "arrive", "arrival", "tracking", "track",
        ),
        "roman_urdu": (
            "shipping", "delivery", "courier", "dispatch", "shipped",
            "kab aayega", "kab aayegi", "tracking", "track",
        ),
        "urdu": (
            "ڈیلیوری", "شپنگ", "کورئیر", "روانگی", "پہنچے", "ٹریک",
            "کب آئے گا", "کب آئے گی",
        ),
    },
    "order_status": {
        "en": (
            "order status", "where is my order", "track my order",
            "track order", "delivery status", "shipment status",
            "order number", "my order", "order delayed",
        ),
        "roman_urdu": (
            "order status", "order kahan", "order ka status", "order kab aayega",
            "order kab aayegi", "mera order", "order track",
        ),
        "urdu": (
            "آرڈر کی حالت", "آرڈر کہاں", "آرڈر کب", "میرا آرڈر", "آرڈر",
        ),
    },
    "general_inquiry": {
        "en": (
            "hello", "hi", "help", "question", "information", "how do i",
            "how can i", "tell me", "inquiry", "general question",
        ),
        "roman_urdu": (
            "hello", "salam", "assalam", "madad", "sawal", "maloomat",
            "kya hai", "kaise", "help",
        ),
        "urdu": (
            "سلام", "مدد", "سوال", "معلومات", "کیسے", "کیا ہے", "رہنمائی",
        ),
    },
}

URGENT_KEYWORDS = (
    "urgent", "asap", "immediately", "emergency", "outage", "production down",
    "down", "stopped", "cannot access", "locked out", "fraud", "unauthorized",
    "security breach", "data loss", "critical", "failing", "foran", "jaldi",
    "emergency", "turant", "فوری", "ایمرجنسی", "بند ہو گیا", "چوری",
    "دھوکہ", "خطرہ", "جانچ",
)

HIGH_KEYWORDS = (
    "refund", "duplicate", "charged twice", "double charge", "billing error",
    "unable to login", "cannot login", "cannot log in", "blocked", "failed",
    "not working", "broken", "angry", "unacceptable", "escalate", "complaint",
    "shikayat", "naraz", "wapsi", "paisa wapas", "ری", "ریفنڈ", "شکایت",
    "ناراض", "مسئلہ",
)

LOW_KEYWORDS = (
    "hello", "hi", "thanks", "thank you", "feedback", "suggestion",
    "question", "information", "general inquiry", "no rush", "whenever",
    "salam", "shukriya", "maloomat", "شکریہ", "سلام", "معلومات", "تجویز",
)


@dataclass(frozen=True)
class TicketClassification:
    """Result of classifying support content or an existing ticket."""

    category: str
    priority: str
    intent: str
    confidence: float
    reasoning: str
    language: str = "en"
    language_variant: str = "english"
    needs_human_review: bool = False
    assigned_to_user_id: UUID | None = None
    ticket_id: UUID | None = None
    ticket_priority: str | None = None
    conversation_id: UUID | None = None
    matched_signals: tuple[str, ...] = field(default_factory=tuple)

    @property
    def requires_human_review(self) -> bool:
        return self.needs_human_review

    @property
    def base_priority(self) -> str | None:
        return self.ticket_priority

    @property
    def current_priority(self) -> str | None:
        return self.ticket_priority

    @property
    def original_priority(self) -> str | None:
        return self.ticket_priority

    @property
    def requires_review(self) -> bool:
        return self.needs_human_review

    @property
    def reasoning_summary(self) -> str:
        return self.reasoning

    @property
    def explanation(self) -> str:
        return self.reasoning

    @property
    def assigned_to(self) -> UUID | None:
        return self.assigned_to_user_id

    @property
    def score(self) -> float:
        return self.confidence

    @property
    def detected_language(self) -> str:
        return self.language

    def __getitem__(self, key: str) -> Any:
        aliases = {
            "category": self.category,
            "priority": self.priority,
            "intent": self.intent,
            "confidence": self.confidence,
            "reasoning": self.reasoning,
            "reasoning_summary": self.reasoning,
            "explanation": self.reasoning,
            "summary": self.reasoning,
            "reason": self.reasoning,
            "language": self.language,
            "detected_language": self.language,
            "language_variant": self.language_variant,
            "needs_human_review": self.needs_human_review,
            "requires_human_review": self.needs_human_review,
            "requires_review": self.needs_human_review,
            "assigned_to_user_id": self.assigned_to_user_id,
            "ticket_id": self.ticket_id,
            "ticket_priority": self.ticket_priority,
            "base_priority": self.ticket_priority,
            "current_priority": self.ticket_priority,
            "original_priority": self.ticket_priority,
            "classified_priority": self.ticket_priority,
            "conversation_id": self.conversation_id,
            "matched_signals": self.matched_signals,
            "score": self.confidence,
        }
        if key not in aliases:
            raise KeyError(key)
        return aliases[key]

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "priority": self.priority,
            "intent": self.intent,
            "confidence": self.confidence,
            "reasoning": self.reasoning,
            "language": self.language,
            "language_variant": self.language_variant,
            "needs_human_review": self.needs_human_review,
            "requires_human_review": self.needs_human_review,
            "requires_review": self.needs_human_review,
            "assigned_to_user_id": self.assigned_to_user_id,
            "ticket_id": self.ticket_id,
            "ticket_priority": self.ticket_priority,
            "base_priority": self.ticket_priority,
            "current_priority": self.ticket_priority,
            "original_priority": self.ticket_priority,
            "classified_priority": self.ticket_priority,
            "conversation_id": self.conversation_id,
            "matched_signals": list(self.matched_signals),
        }


def _normalize(text: str) -> str:
    return " ".join((text or "").lower().split())


def _matches(text: str, term: str) -> bool:
    """Match a keyword as a whole word or phrase, not inside another word."""
    term = _normalize(term)
    if not term:
        return False
    if " " in term:
        return term in text
    return f" {term} " in f" {text} "


def _language_variant(text: str) -> tuple[str, str]:
    value = text or ""
    if any("\u0600" <= char <= "\u06ff" for char in value):
        return "ur", "urdu"
    language = intent_service.detect_language(value)
    if language == "ur":
        return "ur", "roman_urdu"
    return "en", "english"


def _matched_terms(text: str, terms: tuple[str, ...]) -> list[str]:
    return [term for term in terms if _matches(text, term)]


def _score_categories(text: str) -> tuple[dict[str, int], dict[str, list[str]]]:
    scores: dict[str, int] = {}
    signals: dict[str, list[str]] = {}
    for category in TICKET_CATEGORIES:
        terms_by_language = CATEGORY_KEYWORDS[category]
        matched: list[str] = []
        score = 0
        for language_terms in terms_by_language.values():
            for term in language_terms:
                if _matches(text, term):
                    weight = 2 if " " in term else 1
                    score += weight
                    matched.append(term)
        scores[category] = score
        signals[category] = matched

    # Domain-specific boosts resolve overlapping phrases such as "order status"
    # versus generic "order", and "cancel order" versus "shipping".
    if scores.get("order_status", 0) and any(
        _matches(text, term) for term in ("order", "آرڈر")
    ):
        scores["order_status"] += 2
    if scores.get("refund", 0) and any(
        _matches(text, term)
        for term in ("refund", "money back", "wapas", "paisa wapas", "ریفنڈ")
    ):
        scores["refund"] += 2
    if scores.get("cancellation", 0) and any(
        _matches(text, term)
        for term in ("cancel", "unsubscribe", "terminate", "band", "منسوخ")
    ):
        scores["cancellation"] += 2
    if scores.get("shipping", 0) and any(
        _matches(text, term)
        for term in ("ship", "shipping", "shipment", "delivery", "courier", "dispatch")
    ):
        scores["shipping"] += 1
    if scores.get("account_access", 0) and any(
        _matches(text, term)
        for term in ("login", "log in", "sign in", "password", "locked", "لاگ ان", "پاس ورڈ")
    ):
        scores["account_access"] += 1
    return scores, signals


def _priority(text: str, category: str) -> str:
    urgent = _matched_terms(text, URGENT_KEYWORDS)
    high = _matched_terms(text, HIGH_KEYWORDS)
    low = _matched_terms(text, LOW_KEYWORDS)

    urgent_score = len(urgent) * 2
    if category in {"technical_issue", "account_access"}:
        urgent_score += 1 if urgent or high else 0
    high_score = len(high)

    if urgent_score >= 2 or (urgent and high):
        return "urgent"
    if urgent_score >= 1 or high_score >= 1:
        return "high"
    if low and category == "general_inquiry":
        return "low"
    if category == "general_inquiry":
        return "low"
    return "normal"


def _reasoning(
    category: str,
    priority: str,
    matched: list[str],
    *,
    needs_human_review: bool,
) -> str:
    if needs_human_review:
        if matched:
            return (
                f"Weak category signals ({', '.join(matched[:2])}); sent to human "
                "review without assignment."
            )
        return "No strong category signals found; sent to human review without assignment."

    signals = ", ".join(matched[:2]) if matched else "general wording"
    sentence = f"Matched {signals} signals under {category}; priority set to {priority}."
    return sentence[:180]


def classify_text(
    first: object = None,
    company_id: UUID | None = None,
    text: str | None = None,
    *,
    session: Session | None = None,
    ticket_id: UUID | None = None,
    conversation_id: UUID | None = None,
    ticket_priority: str | None = None,
) -> TicketClassification:
    """Classify free text into a ticket category, priority and intent.

    ``company_id`` and ``session`` are accepted for company-scoped callers. The
    classifier does not read another tenant's records.
    """
    if isinstance(first, str):
        query = first
    elif isinstance(text, str):
        query = text
    elif isinstance(company_id, str):
        query = company_id
        company_id = None
    else:
        query = ""

    normalized = _normalize(query)
    language, variant = _language_variant(query)

    if not normalized:
        return TicketClassification(
            category="general_inquiry",
            priority="normal",
            intent="general_inquiry",
            confidence=0.2,
            reasoning="No text was provided; sent to human review without assignment.",
            language=language,
            language_variant=variant,
            needs_human_review=True,
            assigned_to_user_id=None,
            ticket_id=ticket_id,
            conversation_id=conversation_id,
            ticket_priority=ticket_priority,
        )

    scores, signals = _score_categories(normalized)
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    best_category, best_score = ranked[0] if ranked else ("general_inquiry", 0)
    second_score = ranked[1][1] if len(ranked) > 1 else 0

    if best_score <= 0:
        best_category = "general_inquiry"
        best_score = 0
        confidence = 0.2
        matched: list[str] = []
    else:
        confidence = min(0.95, 0.6 + 0.1 * best_score)
        if second_score >= best_score:
            confidence = min(confidence, 0.5)
        elif best_score - second_score == 1:
            confidence = min(confidence, 0.65)
        # Align with the existing intent detector when it finds a clear signal.
        detected = intent_service.detect_intent(query)
        if detected.intent != "general_inquiry" and scores.get(detected.intent, 0) > 0:
            best_category = detected.intent
            matched = signals.get(best_category, [])
        else:
            matched = signals.get(best_category, [])

    if second_score >= best_score and best_score > 0:
        # Ambiguous input is intentionally low confidence for human review.
        confidence = min(confidence, 0.5)
    if best_category == "general_inquiry":
        # Greetings and general questions carry weak routing signals.
        confidence = min(confidence, 0.3)

    confidence = max(0.0, min(1.0, round(confidence, 2)))
    needs_human_review = confidence < CONFIDENCE_THRESHOLD
    priority = _priority(normalized, best_category)
    intent = best_category if best_category in intent_service.INTENTS else "general_inquiry"
    reasoning = _reasoning(
        best_category,
        priority,
        matched,
        needs_human_review=needs_human_review,
    )

    return TicketClassification(
        category=best_category,
        priority=priority,
        intent=intent,
        confidence=confidence,
        reasoning=reasoning,
        language=language,
        language_variant=variant,
        needs_human_review=needs_human_review,
        assigned_to_user_id=None,
        ticket_id=ticket_id,
        conversation_id=conversation_id,
        ticket_priority=ticket_priority,
        matched_signals=tuple(matched),
    )


def _message_text(session: Session, company_id: UUID, conversation_id: UUID) -> str:
    try:
        page = list_messages(
            session,
            company_id,
            conversation_id,
            limit=100,
            offset=0,
        )
    except Exception:
        return ""
    lines = [getattr(message, "content", "") or "" for message in page]
    return " ".join(line for line in lines if line.strip())


def classify_conversation(
    session: Session,
    company_id: UUID,
    conversation_id: UUID,
    *,
    query: str | None = None,
) -> TicketClassification:
    """Classify one conversation of a company.

    The company scoping check is done before any content is read. A
    conversation from another company raises ``NotFoundError``.
    """
    conversation = conversation_service.get_conversation(
        session, company_id, conversation_id
    )
    parts = [query or "", conversation.title or ""]
    body = _message_text(session, company_id, conversation_id)
    if body:
        parts.append(body)
    text = "\n".join(part for part in parts if part and part.strip())
    result = classify_text(
        text,
        company_id=company_id,
        session=session,
        conversation_id=conversation.id,
    )
    return result


def classify_ticket(
    session: Session,
    company_id: UUID,
    ticket_id: UUID,
    *,
    include_conversation: bool = True,
    text: str | None = None,
) -> TicketClassification:
    """Classify an existing ticket of one company without mutating it.

    The ticket is loaded with the company-scoped ticket service. A ticket from
    another company raises ``NotFoundError``. The returned classification never
    sets an assignee or changes the ticket status.
    """
    ticket = ticket_service.get_ticket(session, company_id, ticket_id)
    parts = [text or "", ticket.subject or "", ticket.description or ""]
    if include_conversation and ticket.conversation_id is not None:
        body = _message_text(session, company_id, ticket.conversation_id)
        if body:
            parts.append(body)
    combined = "\n".join(part for part in parts if part and part.strip())
    result = classify_text(
        combined,
        company_id=company_id,
        session=session,
        ticket_id=ticket.id,
        conversation_id=ticket.conversation_id,
        ticket_priority=getattr(ticket, "priority", None),
    )
    return result


def classify_ticket_content(ticket: Ticket) -> TicketClassification:
    """Classify a ticket object's subject and description without database IO."""
    text = "\n".join(
        part for part in (ticket.subject or "", ticket.description or "") if part
    )
    return classify_text(
        text,
        company_id=getattr(ticket, "company_id", None),
        ticket_id=getattr(ticket, "id", None),
        conversation_id=getattr(ticket, "conversation_id", None),
        ticket_priority=getattr(ticket, "priority", None),
    )


# Compatibility aliases.
classify = classify_text
classify_ticket_text = classify_text
classify_conversation_for_company = classify_conversation
classify_ticket_for_company = classify_ticket


def classify_for_company(
    session: Session,
    company_id: UUID,
    *,
    ticket_id: UUID | None = None,
    conversation_id: UUID | None = None,
    text: str | None = None,
) -> TicketClassification:
    """Classify a ticket, conversation or text inside one company."""
    if ticket_id is not None:
        return classify_ticket(session, company_id, ticket_id, text=text)
    if conversation_id is not None:
        return classify_conversation(
            session, company_id, conversation_id, query=text
        )
    return classify_text(text or "", company_id=company_id, session=session)
