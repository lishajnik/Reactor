import pytest

import network_guard as ng


@pytest.mark.parametrize("address", [
    "127.0.0.1",
    "127.0.0.2",
    "0.0.0.0",
    "10.0.0.1",
    "192.168.1.1",
    "172.16.0.1",
    "172.31.255.255",
    "169.254.169.254",
    "100.64.0.1",
    "224.0.0.1",
    "255.255.255.255",
    "::1",
    "::",
    "fc00::1",
    "fe80::1",
    "::ffff:127.0.0.1",
    "::ffff:192.168.1.1",
])
def test_blocked_ip(address):
    assert not ng.is_public_ip(address)


@pytest.mark.parametrize("address", [
    "8.8.8.8",
    "1.1.1.1",
    "9.9.9.9",
    "2606:4700:4700::1111",
])
def test_public_ip(address):
    assert ng.is_public_ip(address)


@pytest.mark.parametrize("url", [
    "",
    "file:///etc/passwd",
    "javascript:alert(1)",
    "ftp://example.invalid/",
    "https://",
    "https://localhost/",
    "http://test.local/",
    "http://server.internal/",
    "https://user:pass@example.invalid/",
    "https://example.invalid:99999/",
    "https://example.invalid/a b",
])
def test_invalid_network_url(url):
    with pytest.raises(ng.UnsafeURLError):
        ng.parse_network_url(url)


def test_public_dns(monkeypatch):
    monkeypatch.setattr(
        ng,
        "resolve_addresses",
        lambda host, port: ["8.8.8.8"],
    )

    result = ng.validate_public_url(
        "https://example.invalid/"
    )

    assert result["addresses"] == ["8.8.8.8"]
    assert result["port"] == 443


def test_private_dns(monkeypatch):
    monkeypatch.setattr(
        ng,
        "resolve_addresses",
        lambda host, port: ["192.168.1.1"],
    )

    with pytest.raises(ng.UnsafeURLError):
        ng.validate_public_url(
            "https://example.invalid/"
        )


def test_mixed_dns(monkeypatch):
    monkeypatch.setattr(
        ng,
        "resolve_addresses",
        lambda host, port: [
            "8.8.8.8",
            "127.0.0.1",
        ],
    )

    with pytest.raises(ng.UnsafeURLError):
        ng.validate_public_url(
            "https://example.invalid/"
        )


def test_empty_dns(monkeypatch):
    monkeypatch.setattr(
        ng,
        "resolve_addresses",
        lambda host, port: [],
    )

    with pytest.raises(ng.UnsafeURLError):
        ng.validate_public_url(
            "https://example.invalid/"
        )


@pytest.mark.parametrize("destination", [
    "http://127.0.0.1/",
    "http://192.168.1.1/",
    "http://10.0.0.1/",
    "http://169.254.169.254/",
    "http://172.16.0.1/",
    "http://[::1]/",
    "http://[fc00::1]/",
])
def test_unsafe_redirect(destination, monkeypatch):
    monkeypatch.setattr(
        ng,
        "resolve_addresses",
        lambda host, port: [host],
    )

    with pytest.raises(ng.UnsafeURLError):
        ng.validate_public_url(destination)


def test_dns_address_changed(monkeypatch):
    responses = iter([
        ["8.8.8.8"],
        ["127.0.0.1"],
    ])

    monkeypatch.setattr(
        ng,
        "resolve_addresses",
        lambda host, port: next(responses),
    )

    url = "https://example.invalid/"

    assert ng.validate_public_url(url)

    with pytest.raises(ng.UnsafeURLError):
        ng.validate_public_url(url)


@pytest.mark.parametrize("url", [
    "http://2130706433/",
    "http://0x7f000001/",
    "http://127.1/",
])
def test_alternative_loopback(url):
    with pytest.raises(ng.UnsafeURLError):
        ng.validate_public_url(url)
