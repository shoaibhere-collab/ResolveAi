import pytest

from app.services import intent_detection as idt


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("I want a refund", "refund"),
        ("Please return my payment", "refund"),
        ("I need my money back", "refund"),
        ("Where is my invoice?", "billing"),
        ("I was charged twice", "billing"),
        ("Cancel my subscription", "cancellation"),
        ("Unsubscribe from the plan", "cancellation"),
        ("The app is not working", "technical_issue"),
        ("I get an error on login", "technical_issue"),
        ("Where is my order?", "order_status"),
        ("Track my shipment", "shipping"),
        ("I cannot log in", "account_access"),
        ("Forgot my password", "account_access"),
    ],
)
def test_english_intents(text, expected):
    result = idt.detect_intent(text)
    assert result.intent == expected
    assert result.language == "en"
    assert 0.0 < result.confidence <= 1.0


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("mujhe refund chahiye", "refund"),
        ("paisa wapas do", "refund"),
        ("paise return karo", "refund"),
        ("bill nahi aya", "billing"),
        ("subscription cancel karo", "cancellation"),
        ("app kaam nahi kar raha", "technical_issue"),
        ("order kahan hai", "order_status"),
        ("password reset karna hai", "account_access"),
        ("delivery kab aayega", "shipping"),
    ],
)
def test_roman_urdu_intents(text, expected):
    result = idt.detect_intent(text)
    assert result.intent == expected
    assert result.language == "ur"


def test_urdu_script_language():
    result = idt.detect_intent("مجھے ریفنڈ چاہیے")
    assert result.language == "ur"


def test_cross_language_same_intent():
    en = idt.detect_intent("I want a refund")
    ur = idt.detect_intent("mujhe refund chahiye")
    assert en.intent == ur.intent == "refund"


def test_ambiguous_low_confidence_fallback():
    result = idt.detect_intent("hello there")
    assert result.intent == "general_inquiry"
    assert result.confidence <= 0.3


def test_company_scoped_call():
    # company_id is accepted but does not change detection
    result = idt.detect_intent(object(), 123, "I want a refund")
    assert result.intent == "refund"


def test_result_access_aliases():
    result = idt.detect_intent("I want a refund")
    assert result["intent"] == result.intent
    assert result.detected_language == result.language
    assert result.score == result.confidence
