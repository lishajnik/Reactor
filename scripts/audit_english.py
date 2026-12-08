import re
import csv
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FILES = [
    "ui.html",
    "server.py",
    "status.py",
    "notify.py",
    "sites.py",
    "channels.py",
    "automate.py",
    "intake.py",
]

OUTPUT = ROOT / "docs" / "remaining_english.csv"

rows = []
seen = set()


def add(filename, line, kind, value):
    value = value.strip()

    if not re.search(
        r"[A-Za-z]{2,}\s+[A-Za-z]{2,}",
        value
    ):
        return

    if value.startswith(("http://", "https://")):
        return

    key = (filename, line, value)

    if key in seen:
        return

    seen.add(key)

    rows.append({
        "file": filename,
        "line": line,
        "kind": kind,
        "text": value,
        "translation": "",
        "decision": "review",
    })


for filename in FILES:
    path = ROOT / filename

    if not path.exists():
        continue

    source = path.read_text(encoding="utf-8")

    if path.suffix == ".py":
        tree = ast.parse(source)

        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
            ):
                add(
                    filename,
                    node.lineno,
                    "python_string",
                    node.value,
                )

    else:
        for i, line in enumerate(
            source.splitlines(),
            start=1,
        ):
            # Текст между HTML-тегами.
            for match in re.finditer(
                r">([^<>]+)<",
                line,
            ):
                add(
                    filename,
                    i,
                    "html",
                    match.group(1),
                )

            # Строки JavaScript и атрибуты HTML.
            for match in re.finditer(
                r"""(['"`])(.+?)\1""",
                line,
            ):
                add(
                    filename,
                    i,
                    "string",
                    match.group(2),
                )

with OUTPUT.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "file",
            "line",
            "kind",
            "text",
            "translation",
            "decision",
        ],
        delimiter=";",
        lineterminator="\n",
    )

    writer.writeheader()
    writer.writerows(rows)

print("Найдено кандидатов:", len(rows))
print("Результаты:", OUTPUT)
