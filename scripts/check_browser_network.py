from playwright_compat import configure_playwright

configure_playwright()

from playwright.sync_api import (
    sync_playwright,
    Error,
)


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path="/usr/bin/chromium",
            headless=True,
            chromium_sandbox=True,
            timeout=15000,
        )

        try:
            page = browser.new_page()

            try:
                page.goto(
                    "http://127.0.0.1:8766/",
                    timeout=3000,
                )

            except Error as exc:
                message = str(exc)

                if not any(code in message for code in (
                    "ERR_CONNECTION_REFUSED",
                    "ERR_ADDRESS_UNREACHABLE",
                    "ERR_NETWORK_UNREACHABLE",
                )):
                    raise

                print("Browser network isolation: OK")
                print(message)
                return

            raise RuntimeError(
                "FAIL: браузер получил доступ к серверу"
            )

        finally:
            browser.close()


if __name__ == "__main__":
    main()
