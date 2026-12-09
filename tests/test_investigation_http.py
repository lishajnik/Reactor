import threading
import urllib.request
import urllib.error

import pytest

from http.server import ThreadingHTTPServer

import server
import investigation_api as api


@pytest.fixture
def local_server(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "ARTIFACTS", tmp_path)

    httpd = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        server.Handler,
    )

    thread = threading.Thread(
        target=httpd.serve_forever,
        daemon=True,
    )

    thread.start()

    try:
        yield (
            f"http://127.0.0.1:{httpd.server_port}",
            tmp_path,
        )
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=3)


def test_screenshot_http_route(local_server):
    base, root = local_server

    investigation_id = "a" * 32

    directory = root / investigation_id
    directory.mkdir()

    data = b"\x89PNG\r\n\x1a\n" + b"test"

    (directory / "desktop.png").write_bytes(data)

    url = (
        f"{base}/api/investigation-image/"
        f"{investigation_id}/desktop.png"
    )

    with urllib.request.urlopen(url, timeout=3) as response:
        assert response.status == 200
        assert response.headers.get_content_type() == "image/png"
        assert response.read() == data


def test_missing_screenshot_http_route(local_server):
    base, root = local_server

    url = (
        f"{base}/api/investigation-image/"
        f"{'b' * 32}/desktop.png"
    )

    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(url, timeout=3)

    assert error.value.code == 404


def test_invalid_artifact_http_route(local_server):
    base, root = local_server

    url = (
        f"{base}/api/investigation-image/"
        f"{'a' * 32}/investigation.json"
    )

    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(url, timeout=3)

    assert error.value.code == 404
