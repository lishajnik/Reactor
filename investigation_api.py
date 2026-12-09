"""Локальный API изолированного исследования."""

import json
import re
import threading

from pathlib import Path

from investigation_runner import run_isolated_investigation
from safe_fetch import validate_fixture_url


ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT / "artifacts" / "ui_investigations"

LOCK = threading.Lock()

STATE = {
    "running": False,
    "status": "idle",
    "result": None,
    "error": "",
}


def get_status():
    with LOCK:
        return dict(STATE)


def worker(url):
    try:
        execution = run_isolated_investigation(
            url,
            output_dir=ARTIFACTS,
            public=False,
        )

        if execution["timed_out"]:
            raise RuntimeError(
                "Превышено время исследования"
            )

        try:
            result = json.loads(execution["stdout"])
        except (ValueError, TypeError):
            raise RuntimeError(
                "Не удалось получить результаты исследования"
            )

        status = result.get("status", "failed")

        with LOCK:
            STATE.update(
                status=status,
                result=result,
                error="",
            )

    except Exception:
        with LOCK:
            STATE.update(
                status="failed",
                error="Исследование не завершено",
            )

    finally:
        with LOCK:
            STATE["running"] = False


def start_investigation(payload):
    if not isinstance(payload, dict):
        return 400, {"error": "Некорректный запрос"}

    url = payload.get("url")

    if not isinstance(url, str):
        return 400, {"error": "Укажите URL"}

    try:
        validate_fixture_url(url)
    except ValueError:
        return 400, {
            "error": (
                "Пока доступны только локальные "
                "тестовые страницы"
            )
        }

    with LOCK:
        if STATE["running"]:
            return 409, {
                "error": "Исследование уже выполняется"
            }

        STATE.update(
            running=True,
            status="running",
            result=None,
            error="",
        )

    try:
        threading.Thread(
            target=worker,
            args=(url,),
            daemon=True,
        ).start()

    except Exception:
        with LOCK:
            STATE.update(
                running=False,
                status="failed",
                error="Не удалось запустить исследование",
            )

        return 500, get_status()

    return 202, {
        "status": "running",
        "running": True,
    }


def read_screenshot(investigation_id, filename):
    """Возвращает только разрешённые PNG-файлы."""

    if not re.fullmatch(
        r"[0-9a-f]{32}", investigation_id
    ):
        return None

    if not re.fullmatch(
        r"(desktop|mobile|viewport|form_[1-3])\.png",
        filename,
    ):
        return None

    root = ARTIFACTS.resolve()

    directory = (
        root / investigation_id
    ).resolve()

    if directory.parent != root:
        return None

    path = (directory / filename).resolve()

    if path.parent != directory:
        return None

    try:
        if not path.is_file():
            return None

        with path.open("rb") as file:
            data = file.read(
                20 * 1024 * 1024 + 1
            )

        if len(data) > 20 * 1024 * 1024:
            return None

        if not data.startswith(
            b"\x89PNG\r\n\x1a\n"
        ):
            return None

        return data

    except OSError:
        return None


MAX_HISTORY_ITEMS = 100
MAX_RESULT_SIZE = 4 * 1024 * 1024


def read_investigation(investigation_id):
    """Читает сохранённый результат исследования."""

    if not isinstance(investigation_id, str):
        return None

    if not re.fullmatch(
        r"[0-9a-f]{32}", investigation_id
    ):
        return None

    root = ARTIFACTS.resolve()

    directory = root / investigation_id

    try:
        if directory.is_symlink():
            return None

        directory = directory.resolve()

        if directory.parent != root:
            return None

        path = directory / "investigation.json"

        if path.is_symlink() or not path.is_file():
            return None

        with path.open("rb") as file:
            raw = file.read(MAX_RESULT_SIZE + 1)

        if len(raw) > MAX_RESULT_SIZE:
            return None

        result = json.loads(raw)

        if not isinstance(result, dict):
            return None

        if result.get("investigation_id") != investigation_id:
            return None

        if result.get("status") not in (
            "completed", "partial", "failed"
        ):
            return None

        return result

    except (OSError, ValueError, RuntimeError):
        return None


def list_investigations():
    """Возвращает историю сохранённых исследований."""

    items = []

    if not ARTIFACTS.is_dir():
        return items

    for directory in ARTIFACTS.iterdir():

        result = read_investigation(directory.name)

        if result is None:
            continue

        items.append({
            "investigation_id": result["investigation_id"],
            "url": result.get("url"),
            "final_url": result.get("final_url"),
            "title": result.get("title", ""),
            "status": result.get("status"),
            "started_at": result.get("started_at"),
            "finished_at": result.get("finished_at"),
            "http_status": result.get("http_status"),
            "forms_count": len(result.get("forms") or []),
            "field_count": result.get("field_count", 0),
            "screenshots_count": len(
                result.get("screenshots") or []
            ),
            "requires_review": True,
        })

    items.sort(
        key=lambda item: item.get("started_at") or "",
        reverse=True,
    )

    return items[:MAX_HISTORY_ITEMS]
