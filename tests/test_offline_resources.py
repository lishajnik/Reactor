import base64
from unittest.mock import Mock

import pytest

import offline_renderer as renderer


def make_resource(body, resource_type, content_type):
    return {
        "body_base64": base64.b64encode(body).decode("ascii"),
        "resource_type": resource_type,
        "content_type": content_type,
    }


def test_prepare_css():
    url = "https://example.invalid/style.css"

    result = renderer.prepare_resources({
        url: make_resource(
            b"body { color: red; }",
            "stylesheet",
            "text/css",
        )
    })

    assert result[url]["body"] == b"body { color: red; }"


def test_prepare_image():
    url = "https://example.invalid/image.png"

    result = renderer.prepare_resources({
        url: make_resource(
            b"test-image",
            "image",
            "image/png",
        )
    })

    assert result[url]["body"] == b"test-image"


@pytest.mark.parametrize("resource_type,content_type", [
    ("script", "application/javascript"),
    ("document", "text/html"),
    ("image", "image/svg+xml"),
    ("image", "text/html"),
    ("stylesheet", "application/javascript"),
])
def test_forbidden_resource(resource_type, content_type):
    result = renderer.prepare_resources({
        "https://example.invalid/resource": make_resource(
            b"test",
            resource_type,
            content_type,
        )
    })

    assert result == {}


def test_invalid_base64():
    result = renderer.prepare_resources({
        "https://example.invalid/style.css": {
            "body_base64": "!!!invalid!!!",
            "resource_type": "stylesheet",
            "content_type": "text/css",
        }
    })

    assert result == {}


def test_resource_size_limit(monkeypatch):
    monkeypatch.setattr(
        renderer,
        "MAX_RESOURCE_SIZE",
        8,
    )

    result = renderer.prepare_resources({
        "https://example.invalid/style.css": make_resource(
            b"0123456789",
            "stylesheet",
            "text/css",
        )
    })

    assert result == {}


def test_resource_count_limit(monkeypatch):
    monkeypatch.setattr(
        renderer,
        "MAX_RESOURCES",
        2,
    )

    resources = {
        f"https://example.invalid/{i}.css": make_resource(
            b"body {}",
            "stylesheet",
            "text/css",
        )
        for i in range(5)
    }

    assert len(renderer.prepare_resources(resources)) == 2


def test_total_size_limit(monkeypatch):
    monkeypatch.setattr(
        renderer,
        "MAX_TOTAL_SIZE",
        10,
    )

    resources = {
        f"https://example.invalid/{i}.css": make_resource(
            b"123456",
            "stylesheet",
            "text/css",
        )
        for i in range(3)
    }

    assert len(renderer.prepare_resources(resources)) == 1


def test_offline_resource_route():
    context = Mock()

    url = "https://example.invalid/"
    css_url = url + "style.css"

    statistics = renderer.install_offline_routes(
        context,
        {
            "final_url": url,
            "html": "<html>Test</html>",
            "resources": {
                css_url: make_resource(
                    b"body {}",
                    "stylesheet",
                    "text/css",
                )
            },
        },
    )

    handler = context.route.call_args.args[1]

    document = Mock()

    document.request.url = url
    document.request.method = "GET"
    document.request.resource_type = "document"
    document.request.is_navigation_request.return_value = True

    handler(document)

    document.fulfill.assert_called_once()

    css = Mock()

    css.request.url = css_url
    css.request.method = "GET"
    css.request.resource_type = "stylesheet"

    handler(css)

    css.fulfill.assert_called_once()

    unknown = Mock()

    unknown.request.url = url + "unknown.css"
    unknown.request.method = "GET"
    unknown.request.resource_type = "stylesheet"

    handler(unknown)

    unknown.abort.assert_called_once()

    assert statistics == {
        "fulfilled": 2,
        "blocked": 1,
    }
