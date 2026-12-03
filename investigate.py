import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from playwright_compat import configure_playwright

configure_playwright()

from playwright.sync_api import sync_playwright


TEST_ORIGIN = "http://127.0.0.1:8765"

TEST_PATHS = {
    "/giveaway.html",
    "/card.html",
    "/login.html",
}


def validate_url(url):
    """На этапе прототипа разрешены только тестовые заглушки."""

    parsed = urlsplit(url)

    if (
        parsed.scheme != "http"
        or parsed.netloc != "127.0.0.1:8765"
        or parsed.path not in TEST_PATHS
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "Прототип поддерживает только локальные "
            "тестовые страницы Reactor."
        )

    return url


def now():
    return datetime.now(timezone.utc).isoformat()


def investigate(url, output_dir="artifacts"):
    """Сбор скриншотов и текста тестового ресурса."""

    validate_url(url)

    investigation_id = uuid4().hex

    output = Path(output_dir) / investigation_id
    output.mkdir(parents=True, exist_ok=False)

    result = {
        "schema_version": 1,
        "investigation_id": investigation_id,
        "url": url,
        "status": "running",
        "started_at": now(),
        "finished_at": None,
        "description": "",
        "title": "",
        "text": "",
        "screenshots": [],
        "errors": [],
    }

    def restrict_request(route):
        if route.request.url == url:
            route.continue_()
        else:
            route.abort()

    profiles = {
        "desktop": {
            "viewport": {
                "width": 1440,
                "height": 900,
            },
        },
        "mobile": {
            "viewport": {
                "width": 390,
                "height": 844,
            },
            "is_mobile": True,
            "has_touch": True,
            "device_scale_factor": 2,
        },
    }

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path='/usr/bin/chromium',
                headless=True,
                chromium_sandbox=True,
            )

            try:
                for name, profile in profiles.items():
                    context = browser.new_context(
                        **profile,
                        accept_downloads=False,
                        java_script_enabled=False,
                        service_workers="block",
                    )

                    try:
                        context.route("**/*", restrict_request)

                        page = context.new_page()

                        response = page.goto(
                            url,
                            wait_until="domcontentloaded",
                            timeout=15000,
                        )

                        if response is None or response.status >= 400:
                            raise RuntimeError(
                                "Страница недоступна"
                            )

                        screenshot_path = output / f"{name}.png"

                        page.screenshot(
                            path=str(screenshot_path),
                            full_page=True,
                            timeout=15000,
                        )

                        result["screenshots"].append({
                            "type": name,
                            "path": screenshot_path.name,
                            "viewport": profile["viewport"],
                        })

                        if name == "desktop":
                            result["title"] = page.title()
                            result["text"] = (
                                page.locator("body")
                                .inner_text(timeout=5000)[:50000]
                            )

                    except Exception as exc:
                        result["errors"].append({
                            "stage": name,
                            "message": str(exc),
                        })

                    finally:
                        context.close()

            finally:
                browser.close()

    except Exception as exc:
        result["errors"].append({
            "stage": "browser",
            "message": str(exc),
        })

    if len(result["screenshots"]) == 2 and result["text"]:
        result["status"] = "completed"
    elif result["screenshots"]:
        result["status"] = "partial"
    else:
        result["status"] = "failed"

    result["finished_at"] = now()

    (output / "page.txt").write_text(
        result["text"],
        encoding="utf-8",
    )

    (output / "investigation.json").write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=4,
        ),
        encoding="utf-8",
    )

    return result


def main():
    parser = argparse.ArgumentParser(
        description="Reactor: прототип исследования ресурса"
    )

    parser.add_argument("url")
    parser.add_argument("--output", default="artifacts")

    args = parser.parse_args()

    try:
        result = investigate(args.url, args.output)
    except ValueError as exc:
        parser.error(str(exc))

    print(json.dumps(
        result,
        ensure_ascii=False,
        indent=4,
    ))

    return 0 if result["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
