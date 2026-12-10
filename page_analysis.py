"""Сбор структурированных признаков исследуемой страницы."""

import re
from urllib.parse import urlsplit, urljoin


PAYMENT_PROVIDERS = (
    "stripe.com",
    "paypal.com",
    "yookassa.ru",
    "yoomoney.ru",
    "cloudpayments.ru",
    "robokassa.ru",
    "paykeeper.ru",
    "unitpay.ru",
)


def classify_field(field):
    """Определяет предполагаемое назначение поля."""

    text = " ".join(
        str(field.get(key) or "")
        for key in (
            "name", "id", "type",
            "placeholder", "autocomplete", "label", "aria_label", "title", "context"
        )
    ).casefold()

    rules = [
        (
            "card_security_code",
            r"cvv|cvc|cc-csc|security.code"
        ),
        (
            "card_expiration",
            r"expiry|expiration|cc-exp|срок действия|мм/гг|mm/yy"
        ),
        (
            "card_number",
            r"cc-number|card.number|номер карты|номер банковской карты"
        ),
        (
            "otp",
            r"\botp\b|one.time.code|код подтверждения"
        ),
        (
            "password",
            r"password|парол"
        ),
        (
            "email",
            r"email|e-mail|электронная почта"
        ),
        (
            "phone",
            r"phone|telephone|\btel\b|телефон|мобильный номер|номер телефона"
        ),
        (
            "username",
            r"username|login|логин"
        ),
        (
            "address",
            r"address|адрес|street"
        ),
        (
            "personal_name",
            r"full.name|given.name|family.name|фио|имя"
        ),
    ]

    for category, pattern in rules:
        if re.search(pattern, text):
            return category

    return "other"


def normalize_reference(base_url, reference):
    """Разбирает ссылку без выполнения сетевого запроса."""

    try:
        url = urljoin(base_url, reference)
        parsed = urlsplit(url)

        if parsed.scheme not in ("http", "https"):
            return None

        if not parsed.hostname:
            return None

        return {
            "url": url,
            "domain": parsed.hostname.lower(),
        }

    except (ValueError, UnicodeError):
        return None


def collect_page_data(page):
    """Получает структуру HTML без чтения значений полей."""

    raw = page.evaluate("""
        () => {
            const fieldInfo = el => ({
                tag: el.tagName.toLowerCase(),
                type: el.getAttribute('type') || '',
                name: el.getAttribute('name') || '',
                id: el.id || '',
                placeholder: el.getAttribute('placeholder') || '',
                autocomplete: el.getAttribute('autocomplete') || '',
                label: Array.from(el.labels || [])
                    .map(x => x.innerText || '')
                    .join(' '),
                aria_label: el.getAttribute('aria-label') || '',
                title: el.getAttribute('title') || '',
                context: (
                    el.previousElementSibling?.innerText || ''
                ).slice(0, 200),
                required: el.required === true,
                disabled: el.disabled === true,
                visible: el.getClientRects().length > 0
                    && getComputedStyle(el).visibility !== 'hidden'
            });

            const selector =
                'input:not([type="hidden"]), textarea, select';

            return {
                forms: Array.from(document.forms)
                    .slice(0, 100)
                    .map(form => ({
                        action: form.getAttribute('action') || '',
                        method: form.method || 'get',
                        fields: Array.from(
                            form.querySelectorAll(selector)
                        ).slice(0, 100).map(fieldInfo)
                    })),

                standalone_fields: Array.from(
                    document.querySelectorAll(selector)
                ).filter(el => !el.form)
                    .slice(0, 100).map(fieldInfo),

                references: Array.from(
                    document.querySelectorAll(
                        'a[href], script[src], iframe[src], ' +
                        'img[src], link[href], form[action]'
                    )
                ).slice(0, 2000).map(el => ({
                    tag: el.tagName.toLowerCase(),
                    reference: el.getAttribute('src')
                        || el.getAttribute('href')
                        || el.getAttribute('action')
                        || ''
                }))
            };
        }
    """)

    fields = list(raw["standalone_fields"])

    for form in raw["forms"]:
        fields.extend(form["fields"])

    for field in fields:
        field["category"] = classify_field(field)

    current_host = urlsplit(page.url).hostname

    external_domains = set()
    payment_widgets = []
    detected_providers = set()

    for item in raw["references"]:
        ref = normalize_reference(
            page.url,
            item["reference"]
        )

        if not ref:
            continue

        domain = ref["domain"]

        if domain != current_host:
            external_domains.add(domain)

        for provider in PAYMENT_PROVIDERS:
            if (
                domain == provider
                or domain.endswith("." + provider)
            ):
                if provider not in detected_providers:
                    payment_widgets.append({
                        "provider": provider,
                        "source": item["tag"],
                        "domain": domain,
                        "confirmed": False,
                    })

                    detected_providers.add(provider)

    requested_data = sorted({
        field["category"]
        for field in fields
        if field["category"] != "other"
        and field["visible"]
    })

    return {
        "forms": raw["forms"],
        "standalone_fields": raw["standalone_fields"],
        "requested_data": requested_data,
        "external_domains": sorted(external_domains),
        "payment_widgets": payment_widgets,
        "field_count": len(fields),
    }
