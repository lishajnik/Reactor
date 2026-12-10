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
    assert 3 <= len(result["screenshots"]) <= 6

    assert result["schema_version"] == 2
    assert result["final_url"] == url
    assert result["http_status"] == 200
    assert result["requires_review"] is True
    assert result["pages_visited"] == 2

    assert isinstance(result["forms"], list)
    assert isinstance(result["standalone_fields"], list)
    assert isinstance(result["requested_data"], list)

    categories = set(result["requested_data"])

    if page == "card":
        assert {
            "card_number",
            "card_expiration",
            "card_security_code",
        } <= categories, categories

    elif page == "login":
        assert "password" in categories
        assert categories & {
            "phone",
            "username",
            "email",
        }, categories

    assert isinstance(result["external_domains"], list)
    assert isinstance(result["payment_widgets"], list)
    assert isinstance(result["redirects"], list)

    for screenshot in result["screenshots"]:
        image_path = (
            tmp_path
            / result["investigation_id"]
            / screenshot["path"]
        )

        assert image_path.is_file()
        assert image_path.stat().st_size > 0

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


@pytest.fixture(scope="module")
def evidence_result(fixture_server, tmp_path_factory):
    output = tmp_path_factory.mktemp("evidence")

    return investigate(
        f"{fixture_server}/evidence.html",
        output,
    )


def test_evidence_status(evidence_result):
    assert evidence_result["status"] == "completed", (
        evidence_result["errors"]
    )
    assert evidence_result["http_status"] == 200


def test_evidence_forms(evidence_result):
    assert len(evidence_result["forms"]) == 2
    assert evidence_result["field_count"] == 3

    assert len(
        evidence_result["forms"][0]["fields"]
    ) == 2

    assert len(
        evidence_result["forms"][1]["fields"]
    ) == 1


def test_evidence_requested_data(evidence_result):
    assert {
        "email",
        "phone",
        "address",
    } <= set(evidence_result["requested_data"])


def test_evidence_external_domains(evidence_result):
    assert {
        "cdn.example.invalid",
        "api.example.invalid",
        "stripe.com",
    } <= set(evidence_result["external_domains"])


def test_evidence_payment_reference(evidence_result):
    providers = {
        item["provider"]: item
        for item in evidence_result["payment_widgets"]
    }

    assert "stripe.com" in providers

    assert providers["stripe.com"]["confirmed"] is False
    assert providers["stripe.com"]["source"] == "a"


def test_evidence_screenshots(evidence_result):
    screenshots = evidence_result["screenshots"]

    assert len(screenshots) == 5

    assert sum(
        item["type"] == "form"
        for item in screenshots
    ) == 2


def test_evidence_fields_disabled(evidence_result):
    for form in evidence_result["forms"]:
        for field in form["fields"]:
            assert field["disabled"] is True
            assert "value" not in field


def test_investigation_via_runner(
    fixture_server,
    tmp_path,
):
    from investigation_runner import run_investigation

    url = f"{fixture_server}/card.html"

    execution = run_investigation(
        url,
        output_dir=tmp_path,
    )

    assert execution["status"] == "completed", (
        execution["stderr"]
    )

    assert execution["timed_out"] is False
    assert execution["returncode"] == 0

    result = json.loads(execution["stdout"])

    assert result["status"] == "completed"

    assert {
        "card_number",
        "card_expiration",
        "card_security_code",
    } <= set(result["requested_data"])

    output = tmp_path / result["investigation_id"]

    assert (output / "investigation.json").is_file()
    assert (output / "desktop.png").is_file()
    assert (output / "mobile.png").is_file()


def test_investigation_limits_metadata(evidence_result):
    limits = evidence_result["limits"]

    assert limits["max_pages"] == 10
    assert limits["max_seconds"] == 90

    assert 0 < limits["pages_visited"] <= 10

    assert limits["pages_visited"] == (
        evidence_result["pages_visited"]
    )

    assert 0 <= limits["elapsed_seconds"] <= 90


def test_investigation_screenshot_limit(evidence_result):
    screenshots = evidence_result["screenshots"]

    assert 3 <= len(screenshots) <= 6

    filenames = [
        item["path"]
        for item in screenshots
    ]

    assert len(filenames) == len(set(filenames))


def test_investigation_review_required(evidence_result):
    assert evidence_result["requires_review"] is True

    assert evidence_result["description"] == ""


@pytest.fixture(scope="module")
def isolated_result(
    fixture_server,
    tmp_path_factory,
):
    from investigation_runner import (
        run_isolated_investigation,
    )

    output = tmp_path_factory.mktemp(
        "isolated_investigation"
    )

    execution = run_isolated_investigation(
        fixture_server + "/evidence.html",
        output_dir=output,
    )

    assert execution["status"] == "completed", (
        execution["stderr"],
        execution["stdout"],
    )

    return json.loads(execution["stdout"]), output


def test_isolated_status(isolated_result):
    result, output = isolated_result

    assert result["status"] == "completed"
    assert result["isolation"] == "bubblewrap"
    assert result["errors"] == []


def test_isolated_screenshots(isolated_result):
    result, output = isolated_result

    directory = output / result["investigation_id"]

    assert len(result["screenshots"]) == 5

    for screenshot in result["screenshots"]:
        assert (directory / screenshot["path"]).is_file()


def test_isolated_forms(isolated_result):
    result, output = isolated_result

    assert len(result["forms"]) == 2

    assert {"address", "email", "phone"} <= set(
        result["requested_data"]
    )


def test_isolated_network(isolated_result):
    result, output = isolated_result

    statistics = result["network_statistics"]

    assert statistics["desktop"]["fulfilled"] == 1
    assert statistics["mobile"]["fulfilled"] == 1


def test_isolated_limits(isolated_result):
    result, output = isolated_result

    assert result["pages_visited"] == 1
    assert result["limits"]["max_pages"] == 10
    assert result["limits"]["max_seconds"] == 90
    assert result["limits"]["elapsed_seconds"] <= 90


def test_isolated_artifacts(isolated_result):
    result, output = isolated_result

    directory = output / result["investigation_id"]

    saved = json.loads(
        (directory / "investigation.json")
        .read_text(encoding="utf-8")
    )

    assert saved == result
    assert (directory / "page.txt").is_file()
    assert result["requires_review"] is True
