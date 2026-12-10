import pytest

from page_analysis import (
    classify_field,
    normalize_reference,
)


@pytest.mark.parametrize("field,expected", [
    (
        {"placeholder": "Номер карты"},
        "card_number",
    ),
    (
        {"autocomplete": "cc-number"},
        "card_number",
    ),
    (
        {"placeholder": "CVV"},
        "card_security_code",
    ),
    (
        {"placeholder": "Срок действия"},
        "card_expiration",
    ),
    (
        {"type": "password"},
        "password",
    ),
    (
        {"placeholder": "Код подтверждения"},
        "otp",
    ),
    (
        {"type": "email"},
        "email",
    ),
    (
        {"type": "tel"},
        "phone",
    ),
    (
        {"placeholder": "Логин"},
        "username",
    ),
    (
        {"placeholder": "ФИО"},
        "personal_name",
    ),
    (
        {"placeholder": "Адрес доставки"},
        "address",
    ),
    (
        {"name": "unknown"},
        "other",
    ),
])
def test_field_classification(field, expected):
    assert classify_field(field) == expected


@pytest.mark.parametrize("reference,expected", [
    ("/login", "example.invalid"),
    ("https://stripe.com/pay", "stripe.com"),
    ("//cdn.example.invalid/a.js", "cdn.example.invalid"),
    ("javascript:alert(1)", None),
    ("file:///etc/passwd", None),
    ("mailto:test@example.invalid", None),
])
def test_reference_normalization(reference, expected):
    result = normalize_reference(
        "https://example.invalid/",
        reference,
    )

    if expected is None:
        assert result is None
    else:
        assert result["domain"] == expected
