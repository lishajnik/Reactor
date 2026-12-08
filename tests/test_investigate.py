import json
import threading
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

import pytest

from investigate import investigate, validate_url


FIXTURES = Path(__file__).resolve().parent / "fixtures"
BASE = "http://127.0.0.1:8765"


@pytest.fixture(scope="module")
def fixture_server():
    handler = partial(
        SimpleHTTPRequestHandler,
        directory=str(FIXTURES),
    )

    server = HTTPServer(("127.0.0.1", 8765), handler)

    thread = threading.Thread(
        target=server.serve_forever,
        daemon=True,
    )

    thread.start()

    try:
        yield BASE
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.mark.parametrize("page, expected", [
    ("giveaway", "бьюти-бокс"),
    ("card", "CVV"),
    ("login", "Личный кабинет"),
])
def test_investigation(
    fixture_server,
    tmp_path,
    page,
    expected,
):
    url = f"{fixture_server}/{page}.html"

    result = investigate(url, tmp_path)

    assert result["status"] == "completed", result["errors"]

    assert expected.lower() in result["text"].lower()
    assert len(result["screenshots"]) >= 2

    output = tmp_path / result["investigation_id"]

    for filename in (
        "desktop.png",
        "mobile.png",
        "page.txt",
        "investigation.json",
    ):
        path = output / filename

        assert path.is_file()
        assert path.stat().st_size > 0

    saved = json.loads(
        (output / "investigation.json").read_text(
            encoding="utf-8"
        )
    )

    assert saved == result


@pytest.mark.parametrize("url", [
    "file:///etc/passwd",
    "javascript:alert(1)",
    "ftp://example.invalid/",
    "http://192.168.1.1/",
    "http://169.254.169.254/",
    "http://127.0.0.1:8765/unknown.html",
])
def test_invalid_url(url):
    with pytest.raises(ValueError):
        validate_url(url)
