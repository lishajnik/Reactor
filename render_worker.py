"""Автономный обработчик предварительно полученного HTML."""

import argparse
import json

from pathlib import Path

from playwright_compat import configure_playwright

configure_playwright()

from playwright.sync_api import sync_playwright
from offline_renderer import install_offline_routes
from page_analysis import collect_page_data
from investigation_limits import InvestigationLimits


def render_document(fetched, output_dir):
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    budget = float(
        fetched.get("render_budget_seconds", 90)
    )

    if not 0 < budget <= 90:
        raise ValueError(
            "Недопустимый бюджет времени отображения"
        )

    limits = InvestigationLimits(
        max_seconds=budget
    )

    result = {
        "final_url": fetched["final_url"],
        "title": "",
        "text": "",
        "screenshots": [],
        "network_statistics": {},
        "errors": [],
    }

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

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path="/usr/bin/chromium",
            headless=True,
            chromium_sandbox=True,
            timeout=limits.remaining_ms(20000),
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
                    stats = install_offline_routes(
                        context,
                        fetched,
                    )

                    page = context.new_page()

                    page.on(
                        "dialog",
                        lambda dialog: dialog.dismiss(),
                    )

                    response = page.goto(
                        fetched["final_url"],
                        wait_until="domcontentloaded",
                        timeout=limits.remaining_ms(),
                    )

                    if response is None or response.status != 200:
                        raise RuntimeError(
                            "Ошибка отображения HTML"
                        )

                    filename = f"{name}.png"

                    page.screenshot(
                        path=str(output / filename),
                        full_page=True,
                        timeout=limits.remaining_ms(),
                    )

                    result["screenshots"].append({
                        "type": name,
                        "path": filename,
                        "viewport": profile["viewport"],
                    })

                    if name == "desktop":
                        result["title"] = page.title()

                        result["text"] = (
                            page.locator("body")
                            .inner_text(
                                timeout=limits.remaining_ms(5000)
                            )[:50000]
                        )

                        result.update(
                            collect_page_data(page)
                        )

                        page.screenshot(
                            path=str(output / "viewport.png"),
                            full_page=False,
                            timeout=limits.remaining_ms(),
                        )

                        result["screenshots"].append({
                            "type": "viewport",
                            "path": "viewport.png",
                        })

                        count = 0

                        for form in page.locator("form").all():
                            if count >= 3:
                                break

                            if not form.is_visible():
                                continue

                            count += 1
                            filename = f"form_{count}.png"

                            form.screenshot(
                                path=str(output / filename),
                                timeout=limits.remaining_ms(),
                            )

                            result["screenshots"].append({
                                "type": "form",
                                "path": filename,
                            })

                    result["network_statistics"][name] = stats

                finally:
                    context.close()

        finally:
            browser.close()

    result["status"] = "completed"

    (output / "render_result.json").write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=4,
        ),
        encoding="utf-8",
    )

    (output / "page.txt").write_text(
        result["text"],
        encoding="utf-8",
    )

    return result


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)

    args = parser.parse_args()

    fetched = json.loads(
        Path(args.input).read_text(encoding="utf-8")
    )

    result = render_document(
        fetched,
        args.output,
    )

    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
