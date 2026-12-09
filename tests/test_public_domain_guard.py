import json
from unittest.mock import Mock

import pytest

import domain_guard as dg
import public_fetch as pf


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch, tmp_path):
    monkeypatch.setattr(
        dg,
        "CONFIG",
        tmp_path / "config.json",
    )


@pytest.mark.parametrize("url", [
    "https://goldapple.ru/",
    "https://goldapple.kz/",
    "https://goldapple.by/",
    "https://goldapple.sa/",
    "https://goldapple.qa/",
    "https://goldapple.ae/",
    "https://shop.goldapple.ru/",
    "https://a.b.goldapple.ru/",
    "https://GOLDAPPLE.RU/",
    "https://goldapple.ru./",
    "http://goldapple.ru/",
    "https://goldapple.ru:443/",
])
def test_protected_domain_blocked(url, monkeypatch):
    prepare = Mock()
    connection = Mock()

    monkeypatch.setattr(
        pf,
        "prepare_connection",
        prepare,
    )

    monkeypatch.setattr(
        pf,
        "PinnedConnection",
        connection,
    )

    with pytest.raises(dg.ProtectedDomainError):
        pf.fetch_public(url)

    prepare.assert_not_called()
    connection.assert_not_called()


@pytest.mark.parametrize("url", [
    "https://goldapple.ru.fake-site.invalid/",
    "https://fake-goldapple.ru/",
    "https://notgoldapple.ru/",
    "https://example.invalid/goldapple.ru",
])
def test_unrelated_domain_not_blocked(url):
    result = pf.validate_investigation_url(url)

    assert result["host"]


def test_custom_protected_domain():
    dg.CONFIG.write_text(
        json.dumps({
            "legit_domains": ["example.org"],
        }),
        encoding="utf-8",
    )

    with pytest.raises(dg.ProtectedDomainError):
        pf.validate_investigation_url(
            "https://shop.example.org/"
        )


def test_official_domains_remain_protected():
    dg.CONFIG.write_text(
        json.dumps({
            "legit_domains": [],
        }),
        encoding="utf-8",
    )

    with pytest.raises(dg.ProtectedDomainError):
        pf.validate_investigation_url(
            "https://goldapple.ru/"
        )


@pytest.mark.parametrize("location", [
    "https://goldapple.ru/",
    "https://shop.goldapple.kz/",
    "//goldapple.by/",
])
def test_redirect_to_protected_domain(
    location,
    monkeypatch,
):
    target = {
        "host": "example.invalid",
        "port": 443,
        "scheme": "https",
        "connect_ip": "8.8.8.8",
    }

    prepare = Mock(return_value=target)

    response = Mock()
    response.status = 302

    response.getheader.return_value = location

    connection = Mock()
    connection.getresponse.return_value = response

    factory = Mock(return_value=connection)

    monkeypatch.setattr(
        pf,
        "prepare_connection",
        prepare,
    )

    monkeypatch.setattr(
        pf,
        "PinnedConnection",
        factory,
    )

    with pytest.raises(dg.ProtectedDomainError):
        pf.fetch_public(
            "https://example.invalid/"
        )

    prepare.assert_called_once_with(
        "https://example.invalid/"
    )

    factory.assert_called_once()
    connection.close.assert_called_once()
