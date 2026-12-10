import json
import threading

from http.server import (
    BaseHTTPRequestHandler,
    HTTPServer,
)

import pytest

from investigate import investigate


BASE = "http://127.0.0.1:8765"


class Handler(BaseHTTPRequestHandler):

    def log_message(self, *args):
        pass

    def redirect(self, target):
        self.send_response(302)
        self.send_header("Location", target)
        self.end_headers()

    def do_GET(self):
        if self.path == "/redirect-ok":
            self.redirect("/card.html")

        elif self.path == "/redirect-blocked":
            self.redirect(
                "http://127.0.0.1:9999/private"
            )

        elif self.path == "/redirect-loop":
            self.redirect("/redirect-loop")

        elif self.path == "/card.html":
            html = """
            <html>
            <head>
                <title>Reactor redirect test</title>
            </head>
            <body>
                <h1>Redirect successful</h1>
                <form>
                    <label>Номер карты</label>
                    <input
                        name="card_number"
                        autocomplete="cc-number"
                        disabled
                    >
                </form>
            </body>
            </html>
            """

            body = html.encode("utf-8")

            self.send_response(200)
            self.send_header(
                "Content-Type",
                "text/html; charset=utf-8",
            )
            self.send_header(
                "Content-Length",
                str(len(body)),
            )
            self.end_headers()
            self.wfile.write(body)

        else:
            self.send_response(404)
            self.end_headers()


@pytest.fixture(scope="module")
def redirect_server():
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


@pytest.fixture(scope="module")
def redirect_result(
    redirect_server,
    tmp_path_factory,
):
    output = tmp_path_factory.mktemp(
        "redirect_investigation"
    )

    result = investigate(
        redirect_server + "/redirect-ok",
        output_dir=output,
    )

    return result, output


def test_redirect_investigation_completed(
    redirect_result,
):
    result, output = redirect_result

    assert result["status"] == "completed", (
        result["errors"]
    )

    assert result["http_status"] == 200


def test_redirect_final_url(redirect_result):
    result, output = redirect_result

    assert result["final_url"] == (
        BASE + "/card.html"
    )


def test_redirect_history(redirect_result):
    result, output = redirect_result

    assert result["redirects"] == [{
        "from": BASE + "/redirect-ok",
        "to": BASE + "/card.html",
    }]


def test_redirect_page_limit(redirect_result):
    result, output = redirect_result

    assert result["pages_visited"] == 4

    assert result["limits"]["pages_visited"] == 4


def test_redirect_evidence(redirect_result):
    result, output = redirect_result

    assert "Redirect successful" in result["text"]

    assert "card_number" in result["requested_data"]

    assert 3 <= len(result["screenshots"]) <= 6


def test_redirect_artifacts(redirect_result):
    result, output = redirect_result

    directory = (
        output / result["investigation_id"]
    )

    saved = json.loads(
        (directory / "investigation.json")
        .read_text(encoding="utf-8")
    )

    assert saved == result


def test_blocked_redirect(
    redirect_server,
    tmp_path,
):
    result = investigate(
        redirect_server + "/redirect-blocked",
        output_dir=tmp_path,
    )

    assert result["status"] == "failed"
    assert result["errors"]
    assert result["screenshots"] == []


def test_cyclic_redirect(
    redirect_server,
    tmp_path,
):
    result = investigate(
        redirect_server + "/redirect-loop",
        output_dir=tmp_path,
    )

    assert result["status"] == "failed"
    assert result["errors"]
    assert result["screenshots"] == []


def test_blocked_destination_not_contacted(
    redirect_server,
    tmp_path,
):
    requests_received = []

    class ForbiddenHandler(BaseHTTPRequestHandler):

        def do_GET(self):
            requests_received.append(self.path)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(
        ("127.0.0.1", 9999),
        ForbiddenHandler,
    )

    thread = threading.Thread(
        target=server.serve_forever,
        daemon=True,
    )

    thread.start()

    try:
        result = investigate(
            redirect_server + "/redirect-blocked",
            output_dir=tmp_path,
        )

        assert result["status"] == "failed"
        assert requests_received == []

    finally:
        server.shutdown()
        server.server_close()
        thread.join()
