import hashlib
import json

import pytest

import investigation_api as api
import investigation_evidence as evidence


ID = "a" * 32


@pytest.fixture
def saved_result(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "ARTIFACTS", tmp_path)

    directory = tmp_path / ID
    directory.mkdir()

    result = {
        "investigation_id": ID,
        "status": "completed",
        "url": "http://127.0.0.1:8765/evidence.html",
        "text": "Локальная тестовая страница",
        "requires_review": True,
    }

    (directory / "investigation.json").write_text(
        json.dumps(result),
        encoding="utf-8",
    )

    (directory / "desktop.png").write_bytes(
        b"\x89PNG\r\n\x1a\n" + b"test"
    )

    return directory


def test_collect_evidence(saved_result):
    files = evidence.collect_evidence(ID)

    assert "investigation.json" in files
    assert "page.txt" in files
    assert "screenshots/desktop.png" in files
    assert "manifest.json" in files


def test_manifest_hashes(saved_result):
    files = evidence.collect_evidence(ID)

    manifest = json.loads(files["manifest.json"])

    for entry in manifest["files"]:
        data = files[entry["name"]]

        assert entry["size"] == len(data)

        assert entry["sha256"] == (
            hashlib.sha256(data).hexdigest()
        )


def test_review_required(saved_result):
    files = evidence.collect_evidence(ID)

    manifest = json.loads(files["manifest.json"])

    assert manifest["requires_review"] is True


def test_unrelated_files_excluded(saved_result):
    (saved_result / "private.txt").write_text(
        "Not evidence"
    )

    files = evidence.collect_evidence(ID)

    assert "private.txt" not in files


def test_missing_investigation(saved_result):
    with pytest.raises(ValueError):
        evidence.collect_evidence("b" * 32)


def test_failed_investigation(saved_result):
    path = saved_result / "investigation.json"

    result = json.loads(path.read_text())
    result["status"] = "failed"

    path.write_text(json.dumps(result))

    with pytest.raises(ValueError):
        evidence.collect_evidence(ID)


def test_original_result_unchanged(saved_result):
    path = saved_result / "investigation.json"

    original = path.read_bytes()

    evidence.collect_evidence(ID)

    assert path.read_bytes() == original


def test_invalid_screenshot_excluded(saved_result):
    (saved_result / "mobile.png").write_bytes(
        b"Not a PNG"
    )

    files = evidence.collect_evidence(ID)

    assert "screenshots/mobile.png" not in files


def test_zip_export(saved_result):
    import io
    import zipfile

    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w") as archive:
        contents = evidence.write_evidence(
            archive, ID
        )

    with zipfile.ZipFile(buffer, "r") as archive:
        assert set(archive.namelist()) == set(contents)

        assert "investigation/investigation.json" in contents
        assert "investigation/manifest.json" in contents
        assert "investigation/page.txt" in contents
        assert "investigation/screenshots/desktop.png" in contents

        assert archive.testzip() is None


def test_zip_manifest_integrity(saved_result):
    import io
    import zipfile

    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w") as archive:
        evidence.write_evidence(archive, ID)

    with zipfile.ZipFile(buffer, "r") as archive:
        manifest = json.loads(
            archive.read("investigation/manifest.json")
        )

        for entry in manifest["files"]:
            data = archive.read(
                "investigation/" + entry["name"]
            )

            assert len(data) == entry["size"]

            assert hashlib.sha256(data).hexdigest() == (
                entry["sha256"]
            )


def test_zip_missing_investigation(saved_result):
    import io
    import zipfile

    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w") as archive:
        with pytest.raises(ValueError):
            evidence.write_evidence(
                archive, "b" * 32
            )

        assert archive.namelist() == []
