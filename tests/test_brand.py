import pytest

import intake
import reactor

from brand import (
    BRAND_ID,
    BRAND_NAME,
    BRAND_LABEL,
    has_brand_hints,
)


@pytest.mark.parametrize("text,url", [
    ("Золотое Яблоко дарит подарки", ""),
    ("Вы выиграли подарок от Золотого Яблока", ""),
    ("GoldApple giveaway", ""),
    ("", "https://goldapple-prize.invalid/"),
    ("", "https://gold-apple-sale.invalid/"),
])
def test_brand_detection(text, url):
    assert has_brand_hints(text, url)
    assert intake.guess_brand(text, url) == BRAND_ID


@pytest.mark.parametrize("text", [
    "",
    "Telegram Security Alert",
    "WhatsApp login",
    "Обычное сообщение",
])
def test_unrelated_brand(text):
    assert not has_brand_hints(text)
    assert intake.guess_brand(text) is None


@pytest.mark.parametrize("brand", [
    None,
    "telegram",
    "whatsapp",
    "apple",
    "goldapple",
])
def test_fixed_target_brand(brand):
    info = {
        "url": "https://example.invalid/",
        "host": "example.invalid",
        "brand": brand,
    }

    assert reactor.guess_brand(info) == (BRAND_ID, "")


def test_brand_label():
    assert BRAND_NAME == "Золотое Яблоко"
    assert BRAND_LABEL == "Золотое Яблоко (goldapple.ru)"


def test_no_brand_abuse_mailboxes():
    assert reactor.BRAND_ABUSE == {}
