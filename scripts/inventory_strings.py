
import ast
import csv
import re
from pathlib import Path

from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]

FILES = [
    "ui.html",
    "server.py",
    "status.py",
    "notify.py",
    "sites.py",
    "channels.py",
]

EXCEPTIONS = {
    "Netcraft",
    "Google Safe Browsing",
    "SKIP",
    "FAIL",
    "confirmed",
}

RESULT = []


def add_string(filename, line, text, category):
    text = " ".join(text.split())

    if not text:
        return

    if not re.search(r"[A-Za-z]{2,}", text):
        return

    if text.startswith(("https://", "http://")):
        return

    status = (
        "keep"
        if text in EXCEPTIONS
        else "review"
    )

    RESULT.append({
        "file": filename,
        "line": line,
        "category": category,
        "original": text,
        "translation": "",
        "status": status,
    })


def scan_python(path):
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)

    for node in ast.walk(tree):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                add_string(
                    path.name,
                    node.lineno,
                    node.value,
                    "python_string",
                )


def scan_html(path):
    source = path.read_text(encoding="utf-8")
    soup = BeautifulSoup(source, "html.parser")

    for tag in soup.find_all(True):
        if tag.name in {"script", "style"}:
            continue

        for attr in (
            "placeholder",
            "title",
            "aria-label",
            "alt",
        ):
            if tag.get(attr):
                add_string(
                    path.name,
                    tag.sourceline or 0,
                    tag[attr],
                    attr,
                )

        for value in tag.find_all(
            string=True,
            recursive=False,
        ):
            add_string(
                path.name,
                tag.sourceline or 0,
                str(value),
                "html_text",
            )

    # Кандидаты на перевод внутри JavaScript.
    pattern = re.compile(
        r"""(["'`])((?:\\.|(?!\1)[^\\\n])*)\1"""
    )

    for script in soup.find_all("script"):
        content = script.get_text()

        for match in pattern.finditer(content):
            line = (
                (script.sourceline or 1)
                + content[:match.start()].count("\n")
            )

            add_string(
                path.name,
                line,
                match.group(2),
                "javascript_candidate",
            )


def main():
    for filename in FILES:
        path = ROOT / filename

        if not path.exists():
            print(f"Пропущен: {filename}")
            continue

        if path.suffix == ".py":
            scan_python(path)

        elif path.suffix == ".html":
            scan_html(path)

    output = ROOT / "docs" / "localization.csv"

    output.parent.mkdir(exist_ok=True)

    fields = [
        "file",
        "line",
        "category",
        "original",
        "translation",
        "status",
    ]

    unique = {
        (
            row["file"],
            row["line"],
            row["category"],
            row["original"],
        ): row
        for row in RESULT
    }

    rows = sorted(
        unique.values(),
        key=lambda row: (
            row["file"],
            row["line"],
        ),
    )

    with output.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fields,
            delimiter=";",
        )

        writer.writeheader()
        writer.writerows(rows)

    print(f"Найдено строк: {len(rows)}")
    print(f"Результат: {output}")


if __name__ == "__main__":
    main()
