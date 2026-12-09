import pytest

from redirect_guard import RedirectGuard
from network_guard import UnsafeURLError


BASE = "https://example.invalid/"


def local_validator(url):
    allowed = {
        BASE,
        BASE + "first",
        BASE + "second",
        BASE + "third",
    }

    if url not in allowed:
        raise UnsafeURLError("Адрес запрещён")


@pytest.fixture
def guard():
    instance = RedirectGuard(local_validator)
    instance.start(BASE)
    return instance


def test_relative_redirect(guard):
    result = guard.follow(BASE, "/first")
    assert result == BASE + "first"


def test_absolute_redirect(guard):
    result = guard.follow(BASE, BASE + "second")
    assert result == BASE + "second"


def test_redirect_history(guard):
    guard.follow(BASE, "/first")

    assert guard.history == [{
        "from": BASE,
        "to": BASE + "first",
    }]


def test_redirect_loop(guard):
    guard.follow(BASE, "/first")

    with pytest.raises(UnsafeURLError):
        guard.follow(BASE + "first", BASE)


def test_redirect_limit():
    guard = RedirectGuard(
        local_validator,
        max_redirects=1,
    )

    guard.start(BASE)
    guard.follow(BASE, "/first")

    with pytest.raises(UnsafeURLError):
        guard.follow(BASE + "first", "/second")


@pytest.mark.parametrize("location", [
    "http://127.0.0.1/",
    "http://192.168.1.1/",
    "http://169.254.169.254/",
    "http://[::1]/",
    "file:///etc/passwd",
    "javascript:alert(1)",
    "ftp://example.invalid/",
    "//localhost/",
    "",
    " ",
])
def test_forbidden_redirect(guard, location):
    with pytest.raises(UnsafeURLError):
        guard.follow(BASE, location)

    assert guard.history == []


@pytest.mark.parametrize("limit", [-1, 6, 100])
def test_invalid_limit(limit):
    with pytest.raises(ValueError):
        RedirectGuard(
            local_validator,
            max_redirects=limit,
        )


def test_restart(guard):
    guard.follow(BASE, "/first")
    guard.start(BASE)

    assert guard.history == []
    assert guard.visited == {BASE}


def test_fragment_loop(guard):
    with pytest.raises(UnsafeURLError):
        guard.follow(BASE, "#section")
