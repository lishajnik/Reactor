"""Экспорт сохранённых локальных доказательств."""

import hashlib
import json

import investigation_api as api

ALLOWED_SCREENSHOTS = (
    "desktop.png",
    "mobile.png",
    "viewport.png",
    "form_1.png",
    "form_2.png",
    "form_3.png",
)


def collect_evidence(investigation_id):
    """Подготавливает файлы завершённого исследования."""

    result = api.read_investigation(investigation_id)

    if result is None:
        raise ValueError("Исследование не найдено")

    if result.get("status") != "completed":
        raise ValueError("Исследование не завершено")

    files = {}

    files["investigation.json"] = json.dumps(
        result,
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")

    files["page.txt"] = (
        result.get("text") or ""
    ).encode("utf-8")

    for name in ALLOWED_SCREENSHOTS:
        data = api.read_screenshot(
            investigation_id, name
        )

        if data is not None:
            files[f"screenshots/{name}"] = data

    manifest = {
        "investigation_id": investigation_id,
        "url": result.get("url"),
        "final_url": result.get("final_url"),
        "finished_at": result.get("finished_at"),
        "requires_review": True,
        "files": [
            {
                "name": name,
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
            for name, data in files.items()
        ],
    }

    files["manifest.json"] = json.dumps(
        manifest,
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")

    return files


def write_evidence(archive, investigation_id):
    """Добавляет локальные доказательства в открытый ZIP."""

    files = collect_evidence(investigation_id)
    contents = []

    for name, data in files.items():
        archive_name = f"investigation/{name}"

        archive.writestr(archive_name, data)
        contents.append(archive_name)

    return contents


def validate_evidence_url(investigation_id, expected_url):
    """Проверяет соответствие доказательств исследуемому URL."""

    result = api.read_investigation(investigation_id)

    if result is None:
        raise ValueError("Исследование не найдено")

    if result.get("status") != "completed":
        raise ValueError("Исследование не завершено")

    if not isinstance(expected_url, str):
        raise ValueError("Некорректный URL")

    if result.get("url") != expected_url.strip():
        raise ValueError(
            "Доказательства относятся к другому URL"
        )

    return result
