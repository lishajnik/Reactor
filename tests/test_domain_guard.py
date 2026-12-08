import pytest

import reactor
import automate

from domain_guard import (
    extract_host,
    is_legit_domain,
    ensure_report_allowed,
    ProtectedDomainError,
)


@pytest.mark.parametrize("url", [
    "https://goldapple.ru/",
    "https://goldapple.kz/",
    "https://goldapple.by/",
    "https://goldapple.sa/",
    "https://goldapple.qa/",
    "https://goldapple.ae/",
    "https://www.goldapple.ru/",
    "https://shop.goldapple.kz/",
    "https://a.b.goldapple.by/",
    "https://GOLDAPPLE.RU/",
    "https://goldapple.ru./",
    "https://goldapple.ru:443/catalog",
])
def test_official_domains(url):
    assert is_legit_domain(url)

    with pytest.raises(ProtectedDomainError):
        ensure_report_allowed(url)


@pytest.mark.parametrize("url", [
    "https://goldapple.ru.fake-site.invalid/",
    "https://fake-goldapple.ru/",
    "https://notgoldapple.ru/",
    "https://goldapple-prize.invalid/",
    "https://example.invalid/goldapple.ru",
    "https://example.invalid/?brand=goldapple.ru",
])
def test_imitation_domains(url):
    assert not is_legit_domain(url)
    assert ensure_report_allowed(url)


@pytest.mark.parametrize("url", [
    "file:///etc/passwd",
    "javascript:alert(1)",
    "ftp://goldapple.ru/",
    "https://",
    "https://fake.invalid@goldapple.ru/",
    "https://goldapple.ru@fake.invalid/",
    "https://goldapple.ru%2e/",
])
def test_invalid_urls(url):
    with pytest.raises(ValueError):
        extract_host(url)


def test_recon_is_blocked():
    with pytest.raises(ProtectedDomainError):
        reactor.recon("https://goldapple.ru/")


def test_cli_is_blocked(tmp_path):
    with pytest.raises(ProtectedDomainError):
        reactor.run(
            "https://goldapple.ru/",
            False,
            tmp_path,
        )


def test_email_is_blocked(tmp_path):
    with pytest.raises(ProtectedDomainError):
        reactor.build_emls(
            {"url": "https://goldapple.ru/"},
            tmp_path,
        )


def test_forms_are_blocked():
    with pytest.raises(ProtectedDomainError):
        reactor.manual_forms({
            "url": "https://goldapple.ru/"
        })


@pytest.mark.parametrize("fn,args", [
    (
        reactor.submit_netcraft,
        ("https://goldapple.ru/", "test@example.invalid"),
    ),
    (
        reactor.submit_urlscan,
        ("https://goldapple.ru/",),
    ),
    (
        reactor.submit_virustotal,
        ("https://goldapple.ru/",),
    ),
])
def test_api_is_blocked(fn, args):
    with pytest.raises(ProtectedDomainError):
        fn(*args)


def test_browser_is_blocked():
    with pytest.raises(ProtectedDomainError):
        automate.run(
            "https://goldapple.ru/",
            {},
        )
