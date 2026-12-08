"""Единая конфигурация целевого бренда Reactor."""

BRAND_ID = "goldapple"
BRAND_NAME = "Золотое Яблоко"
BRAND_DOMAIN = "goldapple.ru"

BRAND_LABEL = f"{BRAND_NAME} ({BRAND_DOMAIN})"

BRAND_KEYWORDS = (
    "goldapple",
    "gold-apple",
    "gold apple",
    "золотое яблоко",
    "золотого яблока",
    "золотому яблоку",
)

OFFICIAL_DOMAINS = (
    "goldapple.ru",
    "goldapple.kz",
    "goldapple.by",
    "goldapple.sa",
    "goldapple.qa",
    "goldapple.ae",
)


def has_brand_hints(text="", url=""):
    """Проверяет наличие признаков целевого бренда."""

    haystack = f"{text or ''} {url or ''}".casefold()

    return any(
        keyword.casefold() in haystack
        for keyword in BRAND_KEYWORDS
    )
