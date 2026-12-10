from playwright_compat import configure_playwright

configure_playwright()

from playwright.sync_api import sync_playwright


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path="/usr/bin/chromium",
            headless=True,
            chromium_sandbox=True,
            timeout=15000,
        )

        try:
            context = browser.new_context(
                accept_downloads=False,
                java_script_enabled=False,
                service_workers="block",
            )

            context.route(
                "**/*",
                lambda route: route.abort()
            )

            page = context.new_page()

            page.set_content(
                "<html>"
                "<head><title>Reactor Sandbox</title></head>"
                "<body><h1>Sandbox OK</h1></body>"
                "</html>"
            )

            assert page.title() == "Reactor Sandbox"

            print("Chromium: OK")
            print("Playwright: OK")
            print("HTML analysis: OK")

            context.close()

        finally:
            browser.close()


if __name__ == "__main__":
    main()
