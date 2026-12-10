from unittest.mock import Mock

from offline_renderer import install_offline_routes


URL = "http://127.0.0.1:8765/card.html"


def make_route(
    url=URL,
    method="GET",
    resource_type="document",
):
    route = Mock()

    route.request.url = url
    route.request.method = method
    route.request.resource_type = resource_type
    route.request.is_navigation_request.return_value = True

    return route


def setup_renderer():
    context = Mock()

    fetched = {
        "final_url": URL,
        "html": "<html><body>Test</body></html>",
    }

    statistics = install_offline_routes(
        context,
        fetched,
    )

    handler = context.route.call_args.args[1]

    return handler, statistics


def test_render_html():
    handler, statistics = setup_renderer()

    route = make_route()
    handler(route)

    route.fulfill.assert_called_once()
    route.continue_.assert_not_called()

    assert statistics["fulfilled"] == 1
    assert statistics["blocked"] == 0


def test_external_request_blocked():
    handler, statistics = setup_renderer()

    route = make_route(
        url="https://example.invalid/"
    )

    handler(route)

    route.abort.assert_called_once()

    assert statistics["blocked"] == 1


def test_post_blocked():
    handler, statistics = setup_renderer()

    route = make_route(method="POST")
    handler(route)

    route.abort.assert_called_once()

    assert statistics["blocked"] == 1


def test_script_blocked():
    handler, statistics = setup_renderer()

    route = make_route(
        resource_type="script"
    )

    handler(route)

    route.abort.assert_called_once()


def test_duplicate_navigation_blocked():
    handler, statistics = setup_renderer()

    first = make_route()
    second = make_route()

    handler(first)
    handler(second)

    first.fulfill.assert_called_once()
    second.abort.assert_called_once()

    assert statistics["fulfilled"] == 1
    assert statistics["blocked"] == 1


def test_security_policy():
    handler, statistics = setup_renderer()

    route = make_route()
    handler(route)

    headers = route.fulfill.call_args.kwargs[
        "headers"
    ]

    policy = headers["Content-Security-Policy"]

    assert "script-src 'none'" in policy
    assert "form-action 'none'" in policy
    assert "connect-src 'none'" in policy
    assert "frame-src 'none'" in policy
