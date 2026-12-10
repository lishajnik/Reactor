import json

import pytest

import investigation_api as api


@pytest.fixture(autouse=True)
def reset_state(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "ARTIFACTS", tmp_path)

    api.STATE.update(
        running=False,
        status="idle",
        result=None,
        error="",
    )


@pytest.mark.parametrize("payload", [
    {},
    None,
    [],
    {"url": 123},
    {"url": "https://example.com/"},
    {"url": "http://127.0.0.1:9999/"},
])
def test_invalid_target(payload):
    code, result = api.start_investigation(payload)

    assert code == 400
    assert "error" in result


def test_parallel_investigation_blocked(monkeypatch):
    monkeypatch.setattr(
        api,
        "parse_network_url",
        lambda url: None,
    )

    api.STATE["running"] = True

    code, result = api.start_investigation({
        "url": "http://127.0.0.1:8765/card.html"
    })

    assert code == 409
    assert "error" in result


def test_worker_result(monkeypatch):
    result = {
        "status": "completed",
        "title": "Test",
        "requires_review": True,
    }

    monkeypatch.setattr(
        api,
        "run_isolated_investigation",
        lambda *args, **kwargs: {
            "timed_out": False,
            "stdout": json.dumps(result),
        },
    )

    api.worker(
        "http://127.0.0.1:8765/card.html"
    )

    state = api.get_status()

    assert state["status"] == "completed"
    assert state["result"] == result
    assert state["running"] is False


def test_worker_timeout(monkeypatch):
    monkeypatch.setattr(
        api,
        "run_isolated_investigation",
        lambda *args, **kwargs: {
            "timed_out": True,
        },
    )

    api.worker(
        "http://127.0.0.1:8765/card.html"
    )

    assert api.get_status()["status"] == "failed"
    assert not api.get_status()["running"]


@pytest.mark.parametrize("filename", [
    "../config.json",
    "../../server.py",
    "investigation.json",
    "page.txt",
    "test.html",
])
def test_forbidden_artifacts(filename):
    assert api.read_screenshot(
        "a" * 32,
        filename,
    ) is None


def test_read_screenshot(tmp_path):
    directory = tmp_path / ("a" * 32)
    directory.mkdir()

    data = b"\x89PNG\r\n\x1a\n" + b"test"

    (directory / "desktop.png").write_bytes(data)

    assert api.read_screenshot(
        "a" * 32,
        "desktop.png",
    ) == data


def test_invalid_image(tmp_path):
    directory = tmp_path / ("a" * 32)
    directory.mkdir()

    (directory / "desktop.png").write_text(
        "<script>test</script>"
    )

    assert api.read_screenshot(
        "a" * 32,
        "desktop.png",
    ) is None


def test_worker_description_result(monkeypatch):
    result = {
        "status": "completed",
        "url": "http://127.0.0.1:8765/evidence.html",
        "title": "Учебная страница",
        "description_ru": "Синтетическая тестовая страница.",
        "description_en": "Synthetic test page.",
        "model_version": "test-model",
        "llm_mode": "llm",
        "requires_review": True,
    }

    monkeypatch.setattr(
        api,
        "run_isolated_investigation",
        lambda *args, **kwargs: {
            "timed_out": False,
            "stdout": json.dumps(result),
        },
    )

    api.worker(result["url"])

    state = api.get_status()
    data = state["result"]

    assert state["status"] == "completed"
    assert data["description_ru"] == result["description_ru"]
    assert data["description_en"] == result["description_en"]
    assert data["model_version"] == "test-model"
    assert data["requires_review"] is True
    assert state["running"] is False
