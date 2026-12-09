import threading

from http.server import (
    BaseHTTPRequestHandler,
    HTTPServer,
)

import pytest

from safe_fetch import fetch_fixture
from network_guard import UnsafeURLError

from investigation_limits import (
    InvestigationLimits,
    InvestigationLimitError,
)


BASE = "http://127.0.0.1:8765"


class Handler(BaseHTTPRequestHandler):

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/redirect-ok":
            self.send_response(302)
            self.send_header(
                "Location",
                "/card.html"
            )
            self.end_headers()

        elif self.path == "/redirect-blocked":
            self.send_response(302)
            self.send_header(
                "Location",
                "http://127.0.0.1:9999/private"
            )
            self.end_headers()

        elif self.path == "/redirect-loop":
            self.send_response(302)
            self.send_header(
                "Location",
                "/redirect-loop"
            )
            self.end_headers()

        elif self.path == "/card.html":
            body = b"<html><body>Test card</body></html>"

            self.send_response(200)
            self.send_header(
                "Content-Type",
                "text/html"
            )
            self.send_header(
                "Content-Length",
                str(len(body))
            )
            self.end_headers()
            self.wfile.write(body)

        else:
            self.send_response(404)
            self.end_headers()


@pytest.fixture(scope="module")
def fetch_server():
    server = HTTPServer(
        ("127.0.0.1", 8765),
        Handler,
    )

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
        thread.join()


def test_fetch_html(fetch_server):
    result = fetch_fixture(
        fetch_server + "/card.html"
    )

    assert result["http_status"] == 200
    assert "Test card" in result["html"]
    assert result["redirects"] == []


def test_successful_redirect(fetch_server):
    result = fetch_fixture(
        fetch_server + "/redirect-ok"
    )

    assert result["final_url"] == (
        BASE + "/card.html"
    )

    assert len(result["redirects"]) == 1

    assert result["limits"]["pages_visited"] == 2


def test_blocked_redirect(fetch_server):
    with pytest.raises(UnsafeURLError):
        fetch_fixture(
            fetch_server + "/redirect-blocked"
        )


def test_redirect_loop(fetch_server):
    with pytest.raises(UnsafeURLError):
        fetch_fixture(
            fetch_server + "/redirect-loop"
        )


def test_page_limit_during_redirect(fetch_server):
    limits = InvestigationLimits(max_pages=1)

    with pytest.raises(InvestigationLimitError):
        fetch_fixture(
            fetch_server + "/redirect-ok",
            limits=limits,
        )


def test_http_error(fetch_server):
    with pytest.raises(RuntimeError):
        fetch_fixture(
            fetch_server + "/login.html"
        )


@pytest.mark.parametrize("url", [
    "https://example.invalid/",
    "http://127.0.0.1:9999/",
    "http://192.168.1.1/",
    "file:///etc/passwd",
    BASE + "/unknown",
])
def test_forbidden_initial_url(url):
    with pytest.raises(UnsafeURLError):
        fetch_fixture(url)
