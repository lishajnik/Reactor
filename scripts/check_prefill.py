import json
import sys
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from playwright_compat import configure_playwright

configure_playwright()

from playwright.sync_api import sync_playwright

TEST_URL = "https://example.invalid"
TEST_DOMAIN = "example.invalid"

CHANNELS = {
    "yandex": "https://forms.yandex.ru/surveys/3436/",
    "f6": "https://antiphishing.f6.ru/",
    "antiphishing": "https://paf.occsirt.ru/",
    "tldpatrol": "https://tldpatrol.ru/",
    "drweb": "https://vms.drweb.ru/sendvirus?lng=ru",
}

PARAMETERS = {
    "url": TEST_URL,
    "link": TEST_URL,
    "website": TEST_URL,
    "site": TEST_URL,
    "domain": TEST_DOMAIN,
}

OUTPUT = ROOT / "artifacts" / "channel_checks"
OUTPUT.mkdir(parents=True, exist_ok=True)


def build_url(base, parameter, value):
    parsed = urlsplit(base)

    query = dict(parse_qsl(parsed.query))
    query[parameter] = value

    return urlunsplit((
        parsed.scheme,
        parsed.netloc,
        parsed.path,
        urlencode(query),
        "",
    ))


def inspect_fields(page):
    fields = []

    for frame in page.frames:
        try:
            result = frame.locator(
                'input:not([type="hidden"]):not([type="password"]), textarea'
            ).evaluate_all("""
                elements => elements.map(el => ({
                    tag: el.tagName,
                    name: el.name || "",
                    id: el.id || "",
                    type: el.type || "",
                    placeholder: el.placeholder || "",
                    value: el.value || "",
                    required: el.required,
                    visible: !!el.getClientRects().length
                }))
            """)

            fields.extend(
                field for field in result
                if field["visible"]
            )

        except Exception:
            continue

    return fields


def inspect_page(browser, url, screenshot):
    context = browser.new_context(
        accept_downloads=False,
        service_workers="block",
    )

    # Не допускаем отправку форм методом POST.
    context.route(
        "**/*",
        lambda route: route.continue_()
        if route.request.method in ("GET", "HEAD")
        else route.abort()
    )

    try:
        page = context.new_page()

        response = page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=20000,
        )

        page.wait_for_timeout(2000)

        fields = inspect_fields(page)

        page.screenshot(
            path=str(screenshot),
            full_page=True,
            timeout=10000,
        )

        return {
            "http_status": response.status if response else None,
            "final_url": page.url,
            "title": page.title(),
            "fields": fields,
        }

    except Exception as exc:
        return {"error": str(exc)}

    finally:
        context.close()


def check_channel(browser, name, base):
    print(f"\n=== {name} ===", flush=True)

    result = {
        "organization": name,
        "base_url": base,
        "prefill": "unknown",
        "tests": [],
    }

    baseline = inspect_page(
        browser,
        base,
        OUTPUT / f"{name}_baseline.png",
    )

    result["baseline"] = baseline

    if "error" in baseline:
        print("Ошибка:", baseline["error"])
        return result

    print("HTTP:", baseline["http_status"])
    print("Найдено полей:", len(baseline["fields"]))

    if not baseline["fields"]:
        print("Поля формы не обнаружены")
        return result

    valid_tests = 0

    for parameter, value in PARAMETERS.items():
        url = build_url(base, parameter, value)

        data = inspect_page(
            browser,
            url,
            OUTPUT / f"{name}_{parameter}.png",
        )

        test = {
            "parameter": parameter,
            "url": url,
            "result": data,
        }

        matched = [
            field for field in data.get("fields", [])
            if field.get("value") == value
            and not any(
                old.get("value") == value
                for old in baseline["fields"]
            )
        ]

        test["matched_fields"] = matched
        result["tests"].append(test)

        if (
            "error" not in data
            and data.get("http_status") == 200
            and data.get("fields")
        ):
            valid_tests += 1

        if matched:
            result["prefill"] = "candidate"
            result["working_parameter"] = parameter
            result["template"] = build_url(
                base,
                parameter,
                "PREFILL_VALUE",
            ).replace(
                "PREFILL_VALUE",
                "{domain}" if parameter == "domain"
                else "{qurl}",
            )

            print("Возможный prefill:", parameter)
            print("Шаблон:", result["template"])
            break

        print(parameter, "— совпадений нет", flush=True)

    if result["prefill"] != "candidate" and valid_tests:
        result["prefill"] = "not_detected"

    return result


def main():
    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path="/usr/bin/chromium",
            headless=True,
            chromium_sandbox=True,
        )

        try:
            for name, url in CHANNELS.items():
                results.append(
                    check_channel(browser, name, url)
                )
        finally:
            browser.close()

    output = OUTPUT / "prefill_results.json"

    output.write_text(
        json.dumps(
            results,
            ensure_ascii=False,
            indent=4,
        ),
        encoding="utf-8",
    )

    print("\n=== ИТОГ ===")

    for result in results:
        print(
            result["organization"],
            ":",
            result["prefill"],
        )

    print("\nРезультаты:", output)


if __name__ == "__main__":
    main()
