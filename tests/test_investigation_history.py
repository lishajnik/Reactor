import json

import pytest

import investigation_api as api


@pytest.fixture(autouse=True)
def isolated_history(monkeypatch, tmp_path):
    monkeypatch.setattr(
        api, "ARTIFACTS", tmp_path
    )


def create_result(
    investigation_id="a" * 32,
    started_at="2026-12-10T00:00:00+00:00",
    status="completed",
):
    directory = api.ARTIFACTS / investigation_id
    directory.mkdir()

    result = {
        "investigation_id": investigation_id,
        "url": "http://127.0.0.1:8765/evidence.html",
        "status": status,
        "started_at": started_at,
        "forms": [{}, {}],
        "field_count": 3,
        "screenshots": [
            {"path": "desktop.png"}
        ],
        "requires_review": True,
    }

    (directory / "investigation.json").write_text(
        json.dumps(result),
        encoding="utf-8",
    )

    return result


def test_empty_history():
    assert api.list_investigations() == []


def test_read_saved_result():
    result = create_result()

    assert api.read_investigation(
        result["investigation_id"]
    ) == result


def test_history_summary():
    create_result()

    items = api.list_investigations()

    assert len(items) == 1
    assert items[0]["forms_count"] == 2
    assert items[0]["field_count"] == 3
    assert items[0]["screenshots_count"] == 1


def test_history_sorting():
    create_result(
        "a" * 32,
        "2026-12-09T00:00:00+00:00",
    )

    create_result(
        "b" * 32,
        "2026-12-10T00:00:00+00:00",
    )

    items = api.list_investigations()

    assert items[0]["investigation_id"] == "b" * 32


@pytest.mark.parametrize("value", [
    "../config.json",
    "../../server.py",
    "",
    "invalid",
    None,
])
def test_invalid_id(value):
    assert api.read_investigation(value) is None


def test_missing_result():
    assert api.read_investigation("a" * 32) is None


def test_corrupted_json():
    directory = api.ARTIFACTS / ("a" * 32)
    directory.mkdir()

    (directory / "investigation.json").write_text(
        "{invalid json"
    )

    assert api.read_investigation("a" * 32) is None


def test_unfinished_result():
    create_result(status="running")

    assert api.list_investigations() == []


def test_failed_result_preserved():
    create_result(status="failed")

    assert api.list_investigations()[0]["status"] == "failed"


def test_history_limit(monkeypatch):
    monkeypatch.setattr(
        api, "MAX_HISTORY_ITEMS", 1
    )

    create_result("a" * 32)
    create_result("b" * 32)

    assert len(api.list_investigations()) == 1


def test_symlink_directory_rejected(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()

    link = api.ARTIFACTS / ("a" * 32)
    link.symlink_to(outside, target_is_directory=True)

    assert api.read_investigation("a" * 32) is None
