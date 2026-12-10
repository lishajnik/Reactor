"""Проверка безопасности сетевых адресов."""

import ipaddress
import socket
from urllib.parse import urlsplit


class UnsafeURLError(ValueError):
    """Небезопасный сетевой адрес."""


def is_public_ip(address):
    """Проверяет допустимость публичного IP-адреса."""

    ip = ipaddress.ip_address(address)

    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped

    if isinstance(ip, ipaddress.IPv6Address):
        blocked_networks = (
            ipaddress.ip_network("2002::/16"),
            ipaddress.ip_network("2001::/32"),
            ipaddress.ip_network("64:ff9b::/96"),
            ipaddress.ip_network("64:ff9b:1::/48"),
        )

        if any(ip in net for net in blocked_networks):
            return False

    return (
        ip.is_global
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_multicast
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def parse_network_url(url):
    """Проверяет синтаксис сетевого адреса."""

    if not isinstance(url, str) or not url:
        raise UnsafeURLError("Пустой URL")

    if "\\" in url or any(
        c.isspace() or ord(c) < 32 or ord(c) == 127
        for c in url
    ):
        raise UnsafeURLError(
            "Недопустимые символы в URL"
        )

    try:
        parsed = urlsplit(url)

        if parsed.scheme not in ("http", "https"):
            raise UnsafeURLError(
                "Разрешены только HTTP и HTTPS"
            )

        if not parsed.hostname:
            raise UnsafeURLError("Домен не указан")

        if parsed.username is not None:
            raise UnsafeURLError(
                "Данные авторизации в URL запрещены"
            )

        host = parsed.hostname.rstrip(".").lower()
        port = parsed.port

        expected_port = (
            443 if parsed.scheme == "https" else 80
        )

        if port is not None and port != expected_port:
            raise UnsafeURLError(
                "Нестандартный сетевой порт запрещён"
            )

        if "%" in host:
            raise UnsafeURLError(
                "Недопустимое имя хоста"
            )

        if (
            host == "localhost"
            or host.endswith(".localhost")
            or host.endswith(".local")
            or host.endswith(".internal")
        ):
            raise UnsafeURLError(
                "Локальные имена запрещены"
            )

    except ValueError as exc:
        raise UnsafeURLError(str(exc)) from exc

    return {
        "host": host,
        "port": port or (
            443 if parsed.scheme == "https" else 80
        ),
        "scheme": parsed.scheme,
    }


def resolve_addresses(host, port):
    """Получает IPv4 и IPv6 адреса хоста."""

    try:
        addresses = socket.getaddrinfo(
            host,
            port,
            type=socket.SOCK_STREAM,
        )
    except OSError as exc:
        raise UnsafeURLError(
            "Не удалось разрешить имя хоста"
        ) from exc

    return sorted({
        item[4][0]
        for item in addresses
    })


def validate_public_url(url):
    """Предварительная проверка публичного URL."""

    target = parse_network_url(url)

    addresses = resolve_addresses(
        target["host"],
        target["port"],
    )

    if not addresses:
        raise UnsafeURLError(
            "Не найдены IP-адреса"
        )

    for address in addresses:
        if not is_public_ip(address):
            raise UnsafeURLError(
                f"Запрещённый IP-адрес: {address}"
            )

    return {
        **target,
        "addresses": addresses,
    }


def prepare_connection(url):
    """Подготавливает проверенные параметры соединения."""

    target = validate_public_url(url)

    addresses = tuple(target["addresses"])

    if not addresses:
        raise UnsafeURLError(
            "Нет разрешённых адресов"
        )

    for address in addresses:
        if not is_public_ip(address):
            raise UnsafeURLError(
                "Обнаружен запрещённый IP"
            )

    return {
        "host": target["host"],
        "port": target["port"],
        "scheme": target["scheme"],
        "addresses": addresses,
        "connect_ip": addresses[0],
    }


def verify_peer_address(expected_ip, actual_ip):
    """Проверяет соответствие адреса удалённого узла."""

    try:
        expected = ipaddress.ip_address(expected_ip)
        actual = ipaddress.ip_address(actual_ip)

        if isinstance(expected, ipaddress.IPv6Address):
            expected = expected.ipv4_mapped or expected

        if isinstance(actual, ipaddress.IPv6Address):
            actual = actual.ipv4_mapped or actual

    except ValueError as exc:
        raise UnsafeURLError(
            "Некорректный IP-адрес соединения"
        ) from exc

    if not is_public_ip(str(actual)):
        raise UnsafeURLError(
            "Соединение с запрещённым IP"
        )

    if actual != expected:
        raise UnsafeURLError(
            "IP соединения не совпадает с проверенным"
        )

    return True
