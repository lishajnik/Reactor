import stat

import pytest

import evidence_storage as storage


def test_atomic_write(tmp_path):
    path = tmp_path / "result.json"

    storage.atomic_write_text(
        path, '{"status": "completed"}'
    )

    assert path.read_text() == (
        '{"status": "completed"}'
    )


def test_file_permissions(tmp_path):
    path = tmp_path / "result.json"

    storage.atomic_write_text(path, "{}")

    assert stat.S_IMODE(
        path.stat().st_mode
    ) == 0o600


def test_replace_existing_file(tmp_path):
    path = tmp_path / "result.json"

    storage.atomic_write_text(path, "old")
    storage.atomic_write_text(path, "new")

    assert path.read_text() == "new"


def test_utf8_content(tmp_path):
    path = tmp_path / "page.txt"

    storage.atomic_write_text(
        path, "Тестовое исследование"
    )

    assert path.read_text(
        encoding="utf-8"
    ) == "Тестовое исследование"


def test_no_temporary_files(tmp_path):
    path = tmp_path / "result.json"

    storage.atomic_write_text(path, "{}")

    assert list(tmp_path.iterdir()) == [path]


def test_failed_replace_preserves_original(
    tmp_path, monkeypatch
):
    path = tmp_path / "result.json"

    storage.atomic_write_text(path, "original")

    def fail(*args):
        raise OSError("Simulated write error")

    monkeypatch.setattr(
        storage.os, "replace", fail
    )

    with pytest.raises(OSError):
        storage.atomic_write_text(path, "new")

    assert path.read_text() == "original"
    assert list(tmp_path.iterdir()) == [path]


def test_investigation_storage_permissions(
    tmp_path, monkeypatch
):
    import isolated_investigation as module

    def fake_fetch(url, limits=None):
        raise RuntimeError("Simulated local fetch error")

    monkeypatch.setattr(
        module, "fetch_fixture", fake_fetch
    )

    result = module.investigate_isolated(
        "http://127.0.0.1:8765/evidence.html",
        output_dir=tmp_path,
    )

    directory = (
        tmp_path / result["investigation_id"]
    )

    assert result["status"] == "failed"

    assert stat.S_IMODE(
        directory.stat().st_mode
    ) == 0o700

    for name in (
        "investigation.json",
        "page.txt",
    ):
        path = directory / name

        assert path.is_file()

        assert stat.S_IMODE(
            path.stat().st_mode
        ) == 0o600


def test_investigation_storage_permissions(
    tmp_path, monkeypatch
):
    import isolated_investigation as module

    def fake_fetch(url, limits=None):
        raise RuntimeError("Simulated local fetch error")

    monkeypatch.setattr(
        module, "fetch_fixture", fake_fetch
    )

    result = module.investigate_isolated(
        "http://127.0.0.1:8765/evidence.html",
        output_dir=tmp_path,
    )

    directory = (
        tmp_path / result["investigation_id"]
    )

    assert result["status"] == "failed"

    assert stat.S_IMODE(
        directory.stat().st_mode
    ) == 0o700

    for name in (
        "investigation.json",
        "page.txt",
    ):
        path = directory / name

        assert path.is_file()

        assert stat.S_IMODE(
            path.stat().st_mode
        ) == 0o600
