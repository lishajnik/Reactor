from domain_guard import ensure_investigation_allowed
"""Контролируемое получение публичных HTML-страниц."""

import codecs
import re
import http.client
import ipaddress
import socket
import ssl

from urllib.parse import urlsplit, quote

from network_guard import (
    prepare_connection,
    verify_peer_address,
    parse_network_url,
    is_public_ip,
    UnsafeURLError,
)

from redirect_guard import RedirectGuard
from investigation_limits import InvestigationLimits


MAX_BODY_SIZE = 5 * 1024 * 1024

REDIRECT_STATUSES = {
    301, 302, 303, 307, 308
}


def connect_pinned(target, timeout):
    """Соединение с проверенным IP без повторного DNS."""

    address = ipaddress.ip_address(
        target["connect_ip"]
    )

    if not is_public_ip(str(address)):
        raise UnsafeURLError(
            "Запрещённый адрес соединения"
        )

    family = (
        socket.AF_INET6
        if address.version == 6
        else socket.AF_INET
    )

    sock = socket.socket(
        family,
        socket.SOCK_STREAM,
    )

    try:
        sock.settimeout(timeout)

        sock.connect((
            str(address),
            target["port"],
        ))

        verify_peer_address(
            str(address),
            sock.getpeername()[0],
        )

        return sock

    except BaseException:
        sock.close()
        raise


class PinnedConnection(http.client.HTTPConnection):

    def __init__(self, target, timeout):
        self.target = target

        super().__init__(
            target["host"],
            target["port"],
            timeout=timeout,
        )

    def connect(self):
        sock = connect_pinned(
            self.target,
            self.timeout,
        )

        try:
            if self.target["scheme"] == "https":
                context = ssl.create_default_context()

                sock = context.wrap_socket(
                    sock,
                    server_hostname=self.target["host"],
                )

            self.sock = sock

        except BaseException:
            sock.close()
            raise


def decode_html(body, content_type=""):
    """Декодирует HTML с учётом заявленной кодировки."""

    raw = bytes(body)

    if raw.startswith(codecs.BOM_UTF8):
        return raw.decode("utf-8-sig"), "utf-8-sig"

    if raw.startswith((
        codecs.BOM_UTF16_LE,
        codecs.BOM_UTF16_BE,
    )):
        return raw.decode(
            "utf-16", errors="replace"
        ), "utf-16"

    allowed = {
        "utf-8",
        "cp1251",
        "koi8-r",
        "iso8859-5",
        "cp866",
        "cp1252",
        "iso8859-1",
    }

    candidates = []

    for value in (
        content_type,
        raw[:4096].decode("ascii", errors="ignore"),
    ):
        match = re.search(
            r"""charset\s*=\s*["']?([a-zA-Z0-9._-]+)""",
            value,
            re.IGNORECASE,
        )

        if match:
            candidates.append(match.group(1))

    for candidate in candidates:
        try:
            encoding = codecs.lookup(candidate).name

            if encoding in allowed:
                return raw.decode(
                    encoding,
                    errors="replace",
                ), encoding

        except LookupError:
            continue

    try:
        return raw.decode("utf-8"), "utf-8"

    except UnicodeDecodeError:
        return raw.decode(
            "utf-8",
            errors="replace",
        ), "utf-8"


def normalize_url(value):
    parts = urlsplit(value)
    return parts._replace(
        path=parts.path or "/",
        fragment="",
    ).geturl()

def validate_investigation_url(url):
    """Проверяет сетевые ограничения и защищённые домены."""

    target = parse_network_url(url)

    ensure_investigation_allowed(url)

    return target


def fetch_public(url, limits=None):
    """Получает HTML с контролем каждого перехода."""

    if limits is None:
        limits = InvestigationLimits()

    guard = RedirectGuard(validate_investigation_url)

    current_url = guard.start(url)

    while True:
        limits.register_page()

        target = prepare_connection(current_url)

        timeout = limits.remaining_ms(10000) / 1000

        parsed = urlsplit(current_url)

        path = quote(
            parsed.path or "/",
            safe="/%:@!$&'()*+,;=-._~",
        )

        if parsed.query:
            path += "?" + quote(
                parsed.query,
                safe="/%?:@!$&'()*+,;=-._~",
            )

        connection = PinnedConnection(
            target,
            timeout,
        )

        try:
            connection.request(
                "GET",
                path,
                headers={
                    "User-Agent": "Reactor-Investigate/1.0",
                    "Accept": "text/html",
                    "Accept-Encoding": "identity",
                    "Connection": "close",
                },
            )

            response = connection.getresponse()

            status = response.status

            if status in REDIRECT_STATUSES:
                current_url = guard.follow(
                    current_url,
                    response.getheader("Location"),
                )

                continue

            if status != 200:
                raise RuntimeError(
                    f"HTTP error: {status}"
                )

            content_type = response.getheader(
                "Content-Type", ""
            )

            if (
                content_type.split(";")[0]
                .strip().lower() != "text/html"
            ):
                raise RuntimeError(
                    "Недопустимый тип содержимого"
                )

            encoding = response.getheader(
                "Content-Encoding", "identity"
            )

            if encoding.lower() != "identity":
                raise RuntimeError(
                    "Сжатое содержимое не поддерживается"
                )

            body = bytearray()

            while True:
                limits.check_time()

                chunk = response.read1(65536)

                if not chunk:
                    break

                body.extend(chunk)

                if len(body) > MAX_BODY_SIZE:
                    raise RuntimeError(
                        "Превышен размер HTML"
                    )

            limits.check_time()

            html, charset = decode_html(
                body, content_type
            )

            return {
                "url": url,
                "final_url": normalize_url(current_url),
                "http_status": status,
                "redirects": list(guard.history),
                "content_type": content_type,
                "connected_ip": target["connect_ip"],
                "html": html,
                "charset": charset,
                "limits": limits.snapshot(),
            }

        finally:
            connection.close()
