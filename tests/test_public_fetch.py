from unittest.mock import Mock, patch

import pytest

import public_fetch as pf

from network_guard import UnsafeURLError


TARGET = {
    "host": "example.invalid",
    "port": 443,
    "scheme": "https",
    "connect_ip": "8.8.8.8",
}


def test_pinned_connection():
    sock = Mock()

    sock.getpeername.return_value = (
        "8.8.8.8", 443
    )

    with patch.object(
        pf.socket,
        "socket",
        return_value=sock,
    ):
        result = pf.connect_pinned(TARGET, 5)

    sock.connect.assert_called_once_with(
        ("8.8.8.8", 443)
    )

    assert result is sock


@pytest.mark.parametrize("address", [
    "127.0.0.1",
    "192.168.1.1",
    "10.0.0.1",
    "169.254.169.254",
    "::1",
])
def test_private_connection_blocked(address):
    target = {
        **TARGET,
        "connect_ip": address,
    }

    with patch.object(
        pf.socket,
        "socket",
    ) as factory:

        with pytest.raises(UnsafeURLError):
            pf.connect_pinned(target, 5)

        factory.assert_not_called()


def test_peer_mismatch():
    sock = Mock()

    sock.getpeername.return_value = (
        "1.1.1.1", 443
    )

    with patch.object(
        pf.socket,
        "socket",
        return_value=sock,
    ):
        with pytest.raises(UnsafeURLError):
            pf.connect_pinned(TARGET, 5)

    sock.close.assert_called_once()


def test_tls_hostname_preserved():
    raw_socket = Mock()
    tls_socket = Mock()
    context = Mock()

    context.wrap_socket.return_value = tls_socket

    connection = pf.PinnedConnection(TARGET, 5)

    with patch.object(
        pf,
        "connect_pinned",
        return_value=raw_socket,
    ), patch.object(
        pf.ssl,
        "create_default_context",
        return_value=context,
    ):
        connection.connect()

    context.wrap_socket.assert_called_once_with(
        raw_socket,
        server_hostname="example.invalid",
    )

    assert connection.sock is tls_socket


def test_tls_failure():
    raw_socket = Mock()
    context = Mock()

    context.wrap_socket.side_effect = (
        pf.ssl.SSLError("Invalid certificate")
    )

    connection = pf.PinnedConnection(TARGET, 5)

    with patch.object(
        pf,
        "connect_pinned",
        return_value=raw_socket,
    ), patch.object(
        pf.ssl,
        "create_default_context",
        return_value=context,
    ):
        with pytest.raises(pf.ssl.SSLError):
            connection.connect()

    raw_socket.close.assert_called_once()


def test_fetch_html(monkeypatch):
    monkeypatch.setattr(
        pf,
        "prepare_connection",
        lambda url: TARGET,
    )

    response = Mock()
    response.status = 200

    headers = {
        "Content-Type": "text/html",
        "Content-Encoding": "identity",
    }

    response.getheader.side_effect = (
        lambda key, default=None:
        headers.get(key, default)
    )

    response.read1.side_effect = [
        b"<html>Test</html>",
        b"",
    ]

    connection = Mock()

    connection.getresponse.return_value = response

    monkeypatch.setattr(
        pf,
        "PinnedConnection",
        lambda target, timeout: connection,
    )

    result = pf.fetch_public(
        "https://example.invalid/"
    )

    assert result["http_status"] == 200
    assert result["html"] == "<html>Test</html>"
    assert result["connected_ip"] == "8.8.8.8"
    assert result["limits"]["pages_visited"] == 1

    connection.close.assert_called_once()


@pytest.mark.parametrize("encoding", [
    "utf-8",
    "windows-1251",
    "koi8-r",
    "iso-8859-5",
    "cp866",
])
def test_html_header_charset(encoding):
    text = "<html>Золотое Яблоко</html>"

    body = text.encode(encoding)

    result, charset = pf.decode_html(
        body,
        f"text/html; charset={encoding}",
    )

    assert result == text


def test_html_meta_charset():
    text = (
        '<meta charset="windows-1251">'
        '<h1>Золотое Яблоко</h1>'
    )

    result, charset = pf.decode_html(
        text.encode("cp1251"),
        "text/html",
    )

    assert result == text
    assert charset == "cp1251"


def test_html_utf8_bom():
    text = "<html>Привет</html>"

    result, charset = pf.decode_html(
        text.encode("utf-8-sig")
    )

    assert result == text
    assert charset == "utf-8-sig"


def test_html_unknown_charset():
    result, charset = pf.decode_html(
        b"<html>Test</html>",
        "text/html; charset=unknown",
    )

    assert result == "<html>Test</html>"
    assert charset == "utf-8"


def test_html_utf16_bom():
    text = "<html>Привет</html>"

    result, charset = pf.decode_html(
        text.encode("utf-16")
    )

    assert result == text
    assert charset == "utf-16"
