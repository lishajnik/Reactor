"""Защита официальных доменов от ошибочных жалоб."""

import json
from pathlib import Path
from urllib.parse import urlsplit

from brand import OFFICIAL_DOMAINS


ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "config.json"


class ProtectedDomainError(ValueError):
    """Попытка пожаловаться на официальный ресурс."""


def normalize_host(host):
    host = host.strip().rstrip(".").lower()

    return host.encode("idna").decode("ascii")


def load_legit_domains():
    # Обязательные домены защищены даже при отсутствии config.json.
    domains = set(OFFICIAL_DOMAINS)

    if CONFIG.exists():
        config = json.loads(
            CONFIG.read_text(encoding="utf-8")
        )

        extra = config.get("legit_domains", [])

        if not isinstance(extra, list):
            raise ValueError(
                "legit_domains должен быть списком"
            )

        domains.update(extra)

    return {
        normalize_host(domain)
        for domain in domains
    }


def extract_host(url):
    url = url.strip()

    if any(ch.isspace() for ch in url):
        raise ValueError("Недопустимый пробел в URL")

    if "\\" in url:
        raise ValueError("Недопустимый символ в URL")

    parsed = urlsplit(url)

    if parsed.scheme not in ("http", "https"):
        raise ValueError("Допустимы только HTTP и HTTPS")

    if not parsed.hostname:
        raise ValueError("Домен не указан")

    if parsed.username is not None:
        raise ValueError(
            "URL не должен содержать данные авторизации"
        )

    if "%" in parsed.hostname:
        raise ValueError("Недопустимое имя домена")

    return normalize_host(parsed.hostname)


def is_legit_domain(url):
    host = extract_host(url)

    return any(
        host == domain or host.endswith("." + domain)
        for domain in load_legit_domains()
    )


def ensure_report_allowed(url):
    if is_legit_domain(url):
        host = extract_host(url)

        raise ProtectedDomainError(
            f"Отправка жалобы запрещена: "
            f"{host} является официальным доменом "
            f"«Золотого Яблока»."
        )

    return True


def ensure_investigation_allowed(url):
    """Защита официальных ресурсов от ошибочного исследования."""

    if is_legit_domain(url):
        host = extract_host(url)

        raise ProtectedDomainError(
            f"Исследование запрещено: "
            f"{host} является защищённым доменом."
        )

    return True
