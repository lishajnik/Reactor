import csv
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "channels_ru.csv"



from urllib.parse import urlsplit, urlunsplit, quote


def normalize_url(url):
    parsed = urlsplit(url)

    if parsed.scheme not in ("http", "https"):
        raise ValueError("Недопустимый протокол")

    if not parsed.hostname:
        raise ValueError("Домен не указан")

    if parsed.username or parsed.password:
        raise ValueError("Недопустимые данные в URL")

    host = parsed.hostname.encode("idna").decode("ascii")

    if ":" in host:
        host = "[" + host + "]"

    if parsed.port:
        host += ":" + str(parsed.port)

    return urlunsplit((
        parsed.scheme,
        host,
        quote(parsed.path, safe="/%"),
        quote(parsed.query, safe="=&%+/?"),
        "",
    ))


def check_url(url):
    try:
        url = normalize_url(url)
    except (ValueError, UnicodeError) as exc:
        return "ERROR", str(exc)


    request = Request(
        url,
        headers={
            "User-Agent": "Reactor-Channel-Verification/1.0"
        },
        method="GET",
    )

    try:
        with urlopen(request, timeout=15) as response:
            return str(response.status), response.geturl()

    except HTTPError as exc:
        return str(exc.code), exc.geturl()

    except (URLError, TimeoutError, ValueError) as exc:
        return "ERROR", str(exc)


def check_email(address):
    pattern = r"[^@\s]+@[^@\s]+\.[^@\s]+"

    if not re.fullmatch(pattern, address):
        return "INVALID_FORMAT"

    return "FORMAT_OK"


def main():
    if not SOURCE.exists():
        raise SystemExit(
            f"Таблица не найдена: {SOURCE}"
        )

    with SOURCE.open(encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=";")
        rows = list(reader)
        fields = list(reader.fieldnames or [])

    extra_fields = [
        "technical_status",
        "technical_checked_at",
        "final_url",
        "technical_details",
    ]

    for field in extra_fields:
        if field not in fields:
            fields.append(field)

    for row in rows:
        kind = row.get("kind", "")
        target = row.get("target", "")

        print("\nОрганизация:", row["organization"])
        print("Адрес:", target)

        if kind == "form":
            status, details = check_url(target)

            row["http_status"] = status
            row["technical_status"] = status
            row["technical_details"] = details

            if status != "ERROR":
                row["final_url"] = details

        elif kind == "email":
            status = check_email(target)

            row["technical_status"] = status
            row["technical_details"] = (
                "Проверен только формат адреса. "
                "Актуальность ящика не подтверждена."
            )

        else:
            status = "MANUAL_CHECK"
            row["technical_status"] = status

        row["technical_checked_at"] = (
            datetime.now(timezone.utc).isoformat()
        )

        print("Результат:", status)

    with SOURCE.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=fields,
            delimiter=";", lineterminator="\n",
        )

        writer.writeheader()
        writer.writerows(rows)

    print("\nРезультаты сохранены:", SOURCE)


if __name__ == "__main__":
    main()
