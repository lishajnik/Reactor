import csv
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


SOURCE = Path("docs/channels_ru.csv")


def check_url(url):
    request = Request(
        url,
        headers={
            "User-Agent": "Reactor-Channel-Verification/1.0"
        },
        method="GET",
    )

    try:
        with urlopen(request, timeout=15) as response:
            return response.status, response.geturl()

    except HTTPError as exc:
        return exc.code, exc.geturl()

    except (URLError, TimeoutError, ValueError) as exc:
        return "ERROR", str(exc)


def main():
    with SOURCE.open(encoding="utf-8-sig") as file:
        reader = csv.DictReader(file, delimiter=";")
        rows = list(reader)
        fields = reader.fieldnames

    for row in rows:
        status, details = check_url(row["target"])

        row["http_status"] = status

        row["checked_at"] = datetime.now(
            timezone.utc
        ).isoformat()

        row["verification_method"] = "HTTP GET"

        row["comment"] = details

        print(
            row["organization"],
            status,
            details,
        )

    with SOURCE.open(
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


if __name__ == "__main__":
    main()
