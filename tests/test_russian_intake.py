import pytest

from intake import extract_urls, lures, parse
from brand import BRAND_ID


@pytest.mark.parametrize("zone", [
    "ru", "kz", "by", "sa",
    "ae", "qa", "su", "top", "shop",
])
def test_domain_zones(zone):
    url = f"https://goldapple-test.{zone}/gift"

    assert extract_urls(url) == [url]


@pytest.mark.parametrize("url", [
    "https://золотое-яблоко.рф/",
    "https://example.xn--p1ai/",
])
def test_idn_domains(url):
    assert extract_urls(url) == [url]


@pytest.mark.parametrize("text,expected", [
    (
        "Срочно подтвердите получение подарка",
        "Искусственная срочность",
    ),
    (
        "Подтвердите получение приза",
        "Требование подтверждения",
    ),
    (
        "Ваш аккаунт заблокирован",
        "Угроза блокировки аккаунта",
    ),
    (
        "Вы выиграли бьюти-бокс",
        "Приманка в виде предложения",
    ),
    (
        "Оплатите доставку посылки",
        "Поддельная доставка",
    ),
    (
        "Введите номер банковской карты",
        "Запрос банковских данных",
    ),
    (
        "Пройдите опрос",
        "Предложение пройти опрос",
    ),
    (
        "Распродажа со скидками",
        "Приманка в виде акции",
    ),
])
def test_russian_lures(text, expected):
    assert expected in lures(text)


def test_matching_brand():
    result = parse(
        "Золотое Яблоко: https://goldapple-test.top/",
        allow_touch=False,
    )

    target = result["targets"][0]

    assert target["brand"] == BRAND_ID
    assert target["brand_match"] is True
    assert target["brand_warning"] == ""


def test_unknown_brand():
    result = parse(
        "Получите подарок: https://example.top/",
        allow_touch=False,
    )

    target = result["targets"][0]

    assert target["brand"] == BRAND_ID
    assert target["brand_match"] is False
    assert target["brand_warning"]


def test_unrelated_brand():
    result = parse(
        "Telegram: https://example.top/",
        allow_touch=False,
    )

    target = result["targets"][0]

    assert target["brand"] == BRAND_ID
    assert target["brand_match"] is False
    assert target["brand_warning"]
