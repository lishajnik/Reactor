import json
import zipfile

import pytest

import bundle
import investigation_api as api
import investigation_evidence as evidence


ID = "a" * 32
URL = "http://127.0.0.1:8765/evidence.html"


@pytest.fixture
def prepared_case(monkeypatch, tmp_path):
    reports = tmp_path / "reports"
    artifacts = tmp_path / "artifacts"

    host = "127.0.0.1"

    case_dir = reports / host
    case_dir.mkdir(parents=True)

    result_dir = artifacts / ID
    result_dir.mkdir(parents=True)

    monkeypatch.setattr(
        bundle, "REPORTS", str(reports)
    )

    monkeypatch.setattr(
        api, "ARTIFACTS", artifacts
    )

    case = {
        "host": host,
        "url": URL,
        "apis": {},
        "emails": {},
        "vendors": {},
    }

    (case_dir / "case.json").write_text(
        json.dumps(case),
        encoding="utf-8",
    )

    result = {
        "investigation_id": ID,
        "url": URL,
        "status": "completed",
        "text": "Test fixture",
        "requires_review": True,
    }

    (result_dir / "investigation.json").write_text(
        json.dumps(result),
        encoding="utf-8",
    )

    (result_dir / "desktop.png").write_bytes(
        b"\x89PNG\r\n\x1a\n" + b"test"
    )

    return host


def test_matching_url(prepared_case):
    result = evidence.validate_evidence_url(
        ID, URL
    )

    assert result["url"] == URL


def test_different_url_rejected(prepared_case):
    with pytest.raises(ValueError):
        evidence.validate_evidence_url(
            ID,
            "http://127.0.0.1:8765/login.html",
        )


def test_missing_result_rejected(prepared_case):
    with pytest.raises(ValueError):
        evidence.validate_evidence_url(
            "b" * 32, URL
        )


def test_bundle_with_investigation(prepared_case):
    path, contents = bundle.build(
        prepared_case,
        fetch_screenshot=False,
        investigation_id=ID,
    )

    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None

        assert (
            "investigation/investigation.json"
            in archive.namelist()
        )

        assert (
            "investigation/screenshots/desktop.png"
            in archive.namelist()
        )

        assert "case.json" in archive.namelist()

        assert set(contents) == set(
            archive.namelist()
        )


def test_legacy_bundle(prepared_case):
    path, contents = bundle.build(
        prepared_case,
        fetch_screenshot=False,
    )

    assert "case.json" in contents

    assert not any(
        name.startswith("investigation/")
        for name in contents
    )


def test_wrong_investigation_rejected(prepared_case):
    with pytest.raises(ValueError):
        bundle.build(
            prepared_case,
            fetch_screenshot=False,
            investigation_id="b" * 32,
        )


def test_bundle_rejects_mismatched_url(prepared_case):
    path = (
        api.ARTIFACTS / ID / "investigation.json"
    )

    result = json.loads(path.read_text())
    result["url"] = (
        "http://127.0.0.1:8765/login.html"
    )

    path.write_text(
        json.dumps(result),
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        bundle.build(
            prepared_case,
            fetch_screenshot=False,
            investigation_id=ID,
        )


def test_bundle_without_network(
    prepared_case, monkeypatch
):
    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected network request")

    monkeypatch.setattr(
        bundle, "_get_bytes", forbidden
    )

    path, contents = bundle.build(
        prepared_case,
        fetch_screenshot=False,
        investigation_id=ID,
    )

    assert "investigation/manifest.json" in contents

    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None


@pytest.fixture
def case_storage(prepared_case, monkeypatch):
    import casefile

    monkeypatch.setattr(
        casefile, "REPORTS", bundle.REPORTS
    )

    return casefile


def test_attach_investigation(case_storage):
    case = case_storage.attach_investigation(
        "127.0.0.1", ID
    )

    assert case["investigation"]["investigation_id"] == ID
    assert case["investigation"]["url"] == URL
    assert case["investigation"]["requires_review"] is True

    saved = case_storage.load("127.0.0.1")

    assert saved["investigation"] == case["investigation"]


def test_attach_preserves_report_status(case_storage):
    before = case_storage.load("127.0.0.1")

    after = case_storage.attach_investigation(
        "127.0.0.1", ID
    )

    for field in ("apis", "emails", "vendors"):
        assert before[field] == after[field]

    assert before.get("first_reported") == (
        after.get("first_reported")
    )


def test_attach_wrong_url(case_storage):
    case = case_storage.load("127.0.0.1")

    case["url"] = (
        "http://127.0.0.1:8765/login.html"
    )

    case_storage.save(case)

    with pytest.raises(ValueError):
        case_storage.attach_investigation(
            "127.0.0.1", ID
        )

    assert "investigation" not in (
        case_storage.load("127.0.0.1")
    )


def test_attach_unknown_investigation(case_storage):
    with pytest.raises(ValueError):
        case_storage.attach_investigation(
            "127.0.0.1", "b" * 32
        )


def test_attach_does_not_create_case(case_storage):
    from pathlib import Path

    path = Path(
        case_storage.case_path("127.0.0.1")
    )

    path.unlink()

    with pytest.raises(ValueError):
        case_storage.attach_investigation(
            "127.0.0.1", ID
        )

    assert not path.exists()


def test_attach_external_host_rejected(case_storage):
    with pytest.raises(ValueError):
        case_storage.attach_investigation(
            "example.invalid", ID
        )


def test_bundle_uses_saved_investigation(case_storage):
    case_storage.attach_investigation(
        "127.0.0.1", ID
    )

    path, contents = bundle.build(
        "127.0.0.1",
        fetch_screenshot=False,
    )

    assert "investigation/manifest.json" in contents
    assert "investigation/investigation.json" in contents

    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None

        case = json.loads(
            archive.read("case.json")
        )

        assert (
            case["investigation"]["investigation_id"]
            == ID
        )
