import json
import subprocess

from unittest.mock import Mock

import pytest

import isolated_investigation as ii

from network_guard import UnsafeURLError


URL = "http://127.0.0.1:8765/evidence.html"


def fake_fetch(url, limits):
    limits.register_page()

    return {
        "url": url,
        "final_url": url,
        "http_status": 200,
        "redirects": [],
        "html": "<html><body>Test</body></html>",
    }


def test_fetch_failure(monkeypatch, tmp_path):
    fetch = Mock(
        side_effect=UnsafeURLError(
            "Запрещённое перенаправление"
        )
    )

    runner = Mock()

    monkeypatch.setattr(ii, "fetch_fixture", fetch)
    monkeypatch.setattr(ii.subprocess, "run", runner)

    result = ii.investigate_isolated(URL, tmp_path)

    assert result["status"] == "failed"
    assert result["errors"][0]["stage"] == "fetch"
    assert result["screenshots"] == []

    runner.assert_not_called()


def test_render_timeout(monkeypatch, tmp_path):
    monkeypatch.setattr(
        ii, "fetch_fixture", fake_fetch
    )

    monkeypatch.setattr(
        ii.subprocess,
        "run",
        Mock(
            side_effect=subprocess.TimeoutExpired(
                cmd="render_isolated.sh",
                timeout=90,
            )
        ),
    )

    result = ii.investigate_isolated(URL, tmp_path)

    assert result["status"] == "failed"
    assert result["errors"][0]["stage"] == "render"
    assert "лимит времени" in (
        result["errors"][0]["message"]
    )


def test_sandbox_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(
        ii, "fetch_fixture", fake_fetch
    )

    monkeypatch.setattr(
        ii.subprocess,
        "run",
        Mock(
            side_effect=subprocess.CalledProcessError(
                returncode=1,
                cmd="render_isolated.sh",
            )
        ),
    )

    result = ii.investigate_isolated(URL, tmp_path)

    assert result["status"] == "failed"
    assert result["errors"][0]["stage"] == "render"
    assert result["screenshots"] == []


def test_failure_artifacts(monkeypatch, tmp_path):
    monkeypatch.setattr(
        ii,
        "fetch_fixture",
        Mock(side_effect=RuntimeError("HTTP error")),
    )

    result = ii.investigate_isolated(URL, tmp_path)

    directory = tmp_path / result["investigation_id"]

    saved = json.loads(
        (directory / "investigation.json")
        .read_text(encoding="utf-8")
    )

    assert saved == result
    assert saved["status"] == "failed"
    assert saved["requires_review"] is True
    assert saved["finished_at"] is not None


@pytest.mark.parametrize("url", [
    "https://example.invalid/",
    "http://192.168.1.1/",
    "http://169.254.169.254/",
    "http://127.0.0.1:9999/",
    "file:///etc/passwd",
    "javascript:alert(1)",
])
def test_forbidden_url(url, monkeypatch, tmp_path):
    fetch = Mock()
    runner = Mock()

    monkeypatch.setattr(ii, "fetch_fixture", fetch)
    monkeypatch.setattr(ii.subprocess, "run", runner)

    with pytest.raises(UnsafeURLError):
        ii.investigate_isolated(url, tmp_path)

    fetch.assert_not_called()
    runner.assert_not_called()


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/",
    "http://192.168.1.1/",
    "http://10.0.0.1/",
    "http://169.254.169.254/",
    "http://[::1]/",
])
def test_public_private_address_blocked(
    url,
    monkeypatch,
    tmp_path,
):
    import network_guard as ng

    monkeypatch.setattr(
        ng,
        "resolve_addresses",
        lambda host, port: [host],
    )

    runner = Mock()

    monkeypatch.setattr(
        ii.subprocess,
        "run",
        runner,
    )

    result = ii.investigate_isolated(
        url,
        output_dir=tmp_path,
        public=True,
    )

    assert result["status"] == "failed"
    assert result["fetch_mode"] == "public"
    assert result["errors"][0]["stage"] == "fetch"

    runner.assert_not_called()


def test_public_fetch_failure(monkeypatch, tmp_path):
    fetch = Mock(
        side_effect=RuntimeError(
            "HTTPS connection failed"
        )
    )

    renderer = Mock()

    monkeypatch.setattr(
        ii,
        "fetch_public",
        fetch,
    )

    monkeypatch.setattr(
        ii.subprocess,
        "run",
        renderer,
    )

    result = ii.investigate_isolated(
        "https://example.invalid/",
        output_dir=tmp_path,
        public=True,
    )

    assert result["status"] == "failed"
    assert result["fetch_mode"] == "public"

    fetch.assert_called_once()
    renderer.assert_not_called()
