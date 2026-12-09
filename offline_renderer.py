"""Отображение предварительно полученного HTML."""

from urllib.parse import urldefrag


def install_offline_routes(context, fetched):
    """Запрещает сетевые запросы и подставляет HTML."""

    final_url = fetched["final_url"]

    statistics = {
        "fulfilled": 0,
        "blocked": 0,
    }

    def handle_route(route):
        request = route.request

        request_url, _ = urldefrag(request.url)

        if (
            request_url == final_url
            and request.method == "GET"
            and request.resource_type == "document"
            and request.is_navigation_request()
            and statistics["fulfilled"] == 0
        ):
            statistics["fulfilled"] += 1

            route.fulfill(
                status=200,
                content_type="text/html; charset=utf-8",
                headers={
                    "Cache-Control": "no-store",
                    "Content-Security-Policy": (
                        "default-src 'none'; "
                        "script-src 'none'; "
                        "style-src 'unsafe-inline'; "
                        "img-src data:; "
                        "connect-src 'none'; "
                        "frame-src 'none'; "
                        "object-src 'none'; "
                        "form-action 'none'; "
                        "base-uri 'none'"
                    ),
                    "X-Content-Type-Options": "nosniff",
                },
                body=fetched["html"],
            )

        else:
            statistics["blocked"] += 1
            route.abort()

    context.route("**/*", handle_route)

    return statistics
