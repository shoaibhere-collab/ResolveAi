import pytest

from app.services import intent_detection as idt


@pytest.mark.parametrize(
    ("text", "expected_language"),
    [
        ("mujhay refund chahye", "ur"),
        ("paisa wapas kro", "ur"),
        ("mujhe paisa wapas chahiye", "ur"),
        ("logn nahi ho raha", "ur"),
        ("delivry kab aayegi", "ur"),
        ("cancle my subscription", "en"),
        ("eror in app", "en"),
    ],
)
def test_roman_urdu_typos_do_not_crash(text, expected_language):
    result = idt.detect_intent(text)
    assert result.intent in idt.INTENTS
    assert result.language == expected_language
    assert 0.0 <= result.confidence <= 1.0


def test_mixed_languages():
    result = idt.detect_intent("I want a refund, mera account bhi lock hai")
    assert result.intent in {"refund", "account_access"}
    assert result.language == "ur"


def test_multiple_intents_returns_one():
    result = idt.detect_intent("Cancel my subscription and there is a billing issue")
    assert result.intent in {"cancellation", "billing", "technical_issue"}


def test_context_dependent_missing_keywords():
    assert idt.detect_intent("It is not working").intent == "technical_issue"
    assert idt.detect_intent("I need help").intent == "general_inquiry"
    assert idt.detect_intent("Something is wrong").intent in {"technical_issue", "general_inquiry"}


def test_similar_wording_different_meaning():
    assert idt.detect_intent("I want to cancel my order").intent == "cancellation"
    assert idt.detect_intent("Where is my order?").intent in {"order_status", "shipping"}


def test_confidence_clear_vs_ambiguous():
    clear = idt.detect_intent("I want a refund for my order")
    ambiguous = idt.detect_intent("maybe something")
    assert clear.confidence >= 0.8
    assert ambiguous.confidence <= 0.3
    assert ambiguous.intent == "general_inquiry"


def test_tenant_isolation_no_state_leak():
    r1 = idt.detect_intent(object(), 1, "I want a refund")
    r2 = idt.detect_intent(object(), 2, "I want a refund")
    r3 = idt.detect_intent(object(), 1, "cancel my subscription")
    assert r1.intent == r2.intent == "refund"
    assert r3.intent == "cancellation"
    assert r1.confidence == r2.confidence
