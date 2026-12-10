"""Контролируемое получение тестовых HTML-страниц."""

from http.client import HTTPConnection
from urllib.parse import urlsplit

from redirect_guard import RedirectGuard
from investigation_limits import InvestigationLimits
from network_guard import UnsafeURLError


MAX_BODY_SIZE = 5 * 1024 * 1024

REDIRECT_STATUSES = {
    301, 302, 303, 307, 308
}


def validate_fixture_url(url):
    parsed = urlsplit(url)

    if (
        parsed.scheme != "http"
        or parsed.netloc != "127.0.0.1:8765"
        or parsed.query
        or parsed.fragment
    ):
        raise UnsafeURLError(
            "Разрешены только локальные заглушки Reactor"
        )

    allowed_paths = {
        "/giveaway.html",
        "/card.html",
        "/login.html",
        "/evidence.html",
        "/redirect-ok",
        "/redirect-blocked",
        "/redirect-loop",
    }

    if parsed.path not in allowed_paths:
        raise UnsafeURLError(
            "Тестовый путь не разрешён"
        )

    return url


def fetch_fixture(url, limits=None):
    if limits is None:
        limits = InvestigationLimits()

    guard = RedirectGuard(validate_fixture_url)

    current_url = guard.start(url)

    while True:
        limits.register_page()

        parsed = urlsplit(current_url)

        timeout = limits.remaining_ms(10000) / 1000

        connection = HTTPConnection(
            "127.0.0.1",
            8765,
            timeout=timeout,
        )

        try:
            connection.request(
                "GET",
                parsed.path,
                headers={
                    "User-Agent": "Reactor-Test/1.0",
                    "Accept": "text/html",
                    "Connection": "close",
                },
            )

            response = connection.getresponse()

            status = response.status

            if status in REDIRECT_STATUSES:
                location = response.getheader("Location")

                current_url = guard.follow(
                    current_url,
                    location,
                )

                continue

            content_type = response.getheader(
                "Content-Type", ""
            )

            if status != 200:
                raise RuntimeError(
                    f"HTTP error: {status}"
                )

            if content_type.split(";")[0].strip().lower() != "text/html":
                raise RuntimeError(
                    "Недопустимый тип содержимого"
                )

            body = response.read(MAX_BODY_SIZE + 1)

            limits.check_time()

            if len(body) > MAX_BODY_SIZE:
                raise RuntimeError(
                    "Превышен размер HTML-страницы"
                )

            return {
                "url": url,
                "final_url": current_url,
                "http_status": status,
                "redirects": list(guard.history),
                "content_type": content_type,
                "html": body.decode(
                    "utf-8", errors="replace"
                ),
                "limits": limits.snapshot(),
            }

        finally:
            connection.close()
