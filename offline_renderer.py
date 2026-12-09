"""Автономное отображение HTML и подготовленных ресурсов."""

import base64
import binascii

from urllib.parse import urldefrag


MAX_RESOURCE_SIZE = 2 * 1024 * 1024
MAX_RESOURCES = 20
MAX_TOTAL_SIZE = 10 * 1024 * 1024

ALLOWED_TYPES = {
    "stylesheet": {"text/css"},
    "image": {
        "image/png",
        "image/jpeg",
        "image/webp",
        "image/gif",
    },
}


def prepare_resources(resources):
    """Проверяет заранее подготовленные ресурсы."""

    prepared = {}
    total_size = 0

    for url, resource in list(resources.items())[:MAX_RESOURCES]:

        if not isinstance(resource, dict):
            continue

        resource_type = resource.get("resource_type")
        content_type = resource.get("content_type")
        encoded = resource.get("body_base64")

        if content_type not in ALLOWED_TYPES.get(
            resource_type, set()
        ):
            continue

        if not isinstance(encoded, str):
            continue

        if len(encoded) > MAX_RESOURCE_SIZE * 2:
            continue

        try:
            body = base64.b64decode(
                encoded,
                validate=True,
            )

        except (ValueError, binascii.Error):
            continue

        if len(body) > MAX_RESOURCE_SIZE:
            continue

        if total_size + len(body) > MAX_TOTAL_SIZE:
            break

        total_size += len(body)

        prepared[url] = {
            "resource_type": resource_type,
            "content_type": content_type,
            "body": body,
        }

    return prepared


def install_offline_routes(context, fetched):
    """Подставляет HTML и локальные ресурсы без сети."""

    final_url = fetched["final_url"]

    resources = prepare_resources(
        fetched.get("resources", {})
    )

    statistics = {
        "fulfilled": 0,
        "blocked": 0,
    }

    document_loaded = False

    def handle_route(route):
        nonlocal document_loaded

        request = route.request

        request_url, _ = urldefrag(request.url)

        if (
            request_url == final_url
            and request.method == "GET"
            and request.resource_type == "document"
            and request.is_navigation_request()
            and not document_loaded
        ):
            document_loaded = True
            statistics["fulfilled"] += 1

            route.fulfill(
                status=200,
                content_type="text/html; charset=utf-8",
                headers={
                    "Cache-Control": "no-store",
                    "Content-Security-Policy": (
                        "default-src 'none'; "
                        "script-src 'none'; "
                        "style-src 'self' 'unsafe-inline'; "
                        "img-src 'self' data:; "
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

            return

        resource = resources.get(request_url)

        if (
            document_loaded
            and resource is not None
            and request.method == "GET"
            and request.resource_type
            == resource["resource_type"]
        ):
            statistics["fulfilled"] += 1

            route.fulfill(
                status=200,
                content_type=resource["content_type"],
                headers={
                    "Cache-Control": "no-store",
                    "X-Content-Type-Options": "nosniff",
                },
                body=resource["body"],
            )

            return

        statistics["blocked"] += 1

        route.abort()

    context.route("**/*", handle_route)

    return statistics
