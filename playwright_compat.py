import shutil
from pathlib import Path


def configure_playwright():
    root = Path(__file__).resolve().parent

    cli = (
        root
        / ".playwright-driver"
        / "node_modules"
        / "playwright-core"
        / "cli.js"
    )

    node = shutil.which("node")

    if not cli.is_file() or not node:
        return False

    import playwright._impl._driver as driver
    import playwright._impl._transport as transport

    def compute_driver_executable():
        return node, str(cli)

    driver.compute_driver_executable = compute_driver_executable
    transport.compute_driver_executable = compute_driver_executable

    return True
