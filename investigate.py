from llm_analyzer import analyze_investigation
from safe_fetch import fetch_fixture, validate_fixture_url
from offline_renderer import install_offline_routes
import argparse
from investigation_limits import InvestigationLimits
from page_analysis import collect_page_data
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
    "/evidence.html",
}


def validate_url(url):
    return validate_fixture_url(url)


def now():
    return datetime.now(timezone.utc).isoformat()


def investigate(
    url,
    output_dir="artifacts",
    config=None,
    enable_llm=False,
):
    """Сбор скриншотов и текста тестового ресурса."""

    validate_url(url)

    limits = InvestigationLimits()

    def remaining_timeout(limit=15000):
        return limits.remaining_ms(limit)

    investigation_id = uuid4().hex

    output = Path(output_dir) / investigation_id
    output.mkdir(parents=True, exist_ok=False)

    result = {
        "schema_version": 2,
        "investigation_id": investigation_id,
        "url": url,
        "status": "running",
        "started_at": now(),
        "finished_at": None,
        "scam_type": "",
        "description": "",
        "description_ru": "",
        "description_en": "",
        "model_version": "",
        "llm_mode": "disabled",
        "llm_warning": "",
        "final_url": None,
        "redirects": [],
        "http_status": None,
        "forms": [],
        "standalone_fields": [],
        "requested_data": [],
        "external_domains": [],
        "payment_widgets": [],
        "field_count": 0,
        "pages_visited": 0,
        "requires_review": True,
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
            launch_kwargs = {
                "headless": True,
                "chromium_sandbox": True,
                "timeout": remaining_timeout(20000),
            }
            if Path("/usr/bin/chromium").is_file():
                launch_kwargs["executable_path"] = "/usr/bin/chromium"

            browser = playwright.chromium.launch(**launch_kwargs)

            try:
                for name, profile in profiles.items():
                    remaining_timeout()

                    if result["pages_visited"] >= 10:
                        break

                    context = browser.new_context(
                        **profile,
                        accept_downloads=False,
                        java_script_enabled=False,
                        service_workers="block",
                    )

                    try:
                        fetched = fetch_fixture(url, limits=limits)
                        route_stats = install_offline_routes(
                            context, fetched
                        )
                        result["pages_visited"] = (
                            limits.pages_visited
                        )

                        page = context.new_page()

                        page.set_default_timeout(
                            remaining_timeout(5000)
                        )

                        page.on(
                            "dialog",
                            lambda dialog: dialog.dismiss()
                        )

                        redirect_chain = []

                        def record_response(resp):
                            if (
                                resp.request.is_navigation_request()
                                and 300 <= resp.status < 400
                            ):
                                redirect_chain.append({
                                    "url": resp.url,
                                    "status": resp.status,
                                    "location": resp.headers.get(
                                        "location", ""
                                    ),
                                })

                        page.on("response", record_response)


                        response = page.goto(fetched["final_url"],
                            wait_until="domcontentloaded",
                            timeout=remaining_timeout(15000),
                        )

                        if name == "desktop":
                            result["final_url"] = fetched["final_url"]
                            result["redirects"] = fetched["redirects"]
                            result["http_status"] = (
                                response.status
                                if response else None
                            )

                        if response is None or response.status >= 400:
                            raise RuntimeError(
                                "Страница недоступна"
                            )

                        screenshot_path = output / f"{name}.png"

                        page.screenshot(
                            path=str(screenshot_path),
                            full_page=True,
                            timeout=remaining_timeout(15000),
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
                                .inner_text(timeout=remaining_timeout(5000))[:50000]
                            )

                            result.update(
                                collect_page_data(page)
                            )

                            remaining_timeout()

                            # Дополнительный снимок первого экрана.
                            viewport_path = output / "viewport.png"

                            page.screenshot(
                                path=str(viewport_path),
                                full_page=False,
                                timeout=remaining_timeout(),
                            )

                            result["screenshots"].append({
                                "type": "viewport",
                                "path": viewport_path.name,
                                "viewport": profile["viewport"],
                            })

                            # До трёх дополнительных снимков форм.
                            forms = page.locator("form")

                            for index in range(
                                min(forms.count(), 3)
                            ):
                                form = forms.nth(index)

                                if not form.is_visible():
                                    continue

                                form_path = (
                                    output
                                    / f"form_{index + 1}.png"
                                )

                                try:
                                    form.screenshot(
                                        path=str(form_path),
                                        timeout=remaining_timeout(5000),
                                    )

                                    result["screenshots"].append({
                                        "type": "form",
                                        "path": form_path.name,
                                        "form_index": index,
                                    })

                                except Exception as exc:
                                    result["errors"].append({
                                        "stage": "form_screenshot",
                                        "message": str(exc),
                                    })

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

    screenshot_types = {
        screenshot["type"]
        for screenshot in result["screenshots"]
    }

    if (
        {"desktop", "mobile", "viewport"}
        <= screenshot_types
        and result["text"]
        and not result["errors"]
    ):
        result["status"] = "completed"
    elif result["screenshots"]:
        result["status"] = "partial"
    else:
        result["status"] = "failed"

    if enable_llm and result["status"] in (
        "completed", "partial"
    ):
        try:
            from llm_bridge import analyze_evidence

            analysis = analyze_evidence(
                result,
                output_dir=output,
                config=config,
            )

            result.update(analysis)

        except Exception:
            result["llm_mode"] = "error"
            result["llm_warning"] = (
                "Не удалось выполнить LLM-анализ"
            )
            result["requires_review"] = True

    result["limits"] = limits.snapshot()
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
