from public_fetch import fetch_public
from network_guard import parse_network_url
"""Получение и изолированный анализ HTML."""

import argparse
import json
import subprocess
import tempfile

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from safe_fetch import fetch_fixture, validate_fixture_url
from investigation_limits import InvestigationLimits
from evidence_storage import atomic_write_text


ROOT = Path(__file__).resolve().parent


def now():
    return datetime.now(timezone.utc).isoformat()


def investigate_isolated(
    url,
    output_dir="artifacts",
    public=False,
):
    if public:
        parse_network_url(url)
    else:
        validate_fixture_url(url)

    limits = InvestigationLimits()
    investigation_id = uuid4().hex

    output = Path(output_dir).resolve() / investigation_id
    output.mkdir(
        mode=0o700,
        parents=True,
        exist_ok=False,
    )

    result = {
        "schema_version": 2,
        "investigation_id": investigation_id,
        "url": url,
        "final_url": None,
        "status": "running",
        "started_at": now(),
        "finished_at": None,
        "description": "",
        "title": "",
        "text": "",
        "screenshots": [],
        "redirects": [],
        "errors": [],
        "requires_review": True,
        "isolation": "bubblewrap",
        "fetch_mode": "public" if public else "fixture",
        "connected_ip": None,
    }

    stage = "fetch"

    try:
        if public:
            fetched = fetch_public(url, limits=limits)
        else:
            fetched = fetch_fixture(url, limits=limits)

        result["final_url"] = fetched["final_url"]
        result["http_status"] = fetched["http_status"]
        result["redirects"] = fetched["redirects"]
        result["connected_ip"] = fetched.get("connected_ip")

        stage = "render"

        fetched["render_budget_seconds"] = (
            limits.remaining_ms(90000) / 1000
        )

        with tempfile.TemporaryDirectory(
            prefix="reactor-"
        ) as directory:

            input_path = Path(directory) / "input.json"

            input_path.write_text(
                json.dumps(
                    fetched,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            subprocess.run(
                [
                    str(ROOT / "scripts/render_isolated.sh"),
                    str(input_path),
                    str(output),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=limits.remaining_ms(90000) / 1000,
                check=True,
            )

        rendered = json.loads(
            (output / "render_result.json")
            .read_text(encoding="utf-8")
        )

        limits.check_time()

        if rendered["status"] != "completed":
            raise RuntimeError(
                "Изолированный анализ не завершён"
            )

        if not 3 <= len(rendered["screenshots"]) <= 6:
            raise RuntimeError(
                "Недопустимое количество скриншотов"
            )

        allowed_fields = (
            "title",
            "text",
            "screenshots",
            "forms",
            "standalone_fields",
            "requested_data",
            "external_domains",
            "payment_widgets",
            "field_count",
            "network_statistics",
        )

        for field in allowed_fields:
            if field in rendered:
                result[field] = rendered[field]

        result["status"] = "completed"

    except subprocess.TimeoutExpired:
        result["status"] = "failed"
        result["errors"].append({
            "stage": stage,
            "message": "Превышен лимит времени",
        })

    except Exception as exc:
        result["status"] = "failed"
        result["errors"].append({
            "stage": stage,
            "message": str(exc),
        })

    if not public and result["status"] == "completed":
        try:
            validate_fixture_url(result["url"])
            validate_fixture_url(result["final_url"])

            analysis = analyze_local_evidence(
                result,
                output_dir=output,
            )

            # Черновик исследования хранится отдельно
            # от текста жалобы.
            result["llm_analysis"] = analysis

        except Exception:
            result["llm_analysis"] = {
                "llm_mode": "error",
                "llm_warning": "Не удалось выполнить LLM-анализ",
                "requires_review": True,
            }

    result["pages_visited"] = limits.pages_visited
    result["limits"] = limits.snapshot()
    result["finished_at"] = now()

    atomic_write_text(
        output / "page.txt",
        result["text"],
    )

    atomic_write_text(
        output / "investigation.json",
        json.dumps(
            result,
            ensure_ascii=False,
            indent=4,
        ),
    )

    return result


def analyze_local_evidence(result, output_dir, config=None):
    """Формирует черновик описания локального тестового исследования."""

    validate_fixture_url(result["url"])

    if result.get("status") != "completed":
        raise ValueError("Исследование не завершено")

    from llm_bridge import analyze_evidence

    analysis = analyze_evidence(
        result,
        output_dir=output_dir,
        config=config,
    )

    analysis["requires_review"] = True

    return analysis


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("url")
    parser.add_argument(
        "--output",
        default="artifacts",
    )

    parser.add_argument(
        "--public",
        action="store_true",
        help="Разрешить получение публичной HTML-страницы",
    )

    args = parser.parse_args()

    result = investigate_isolated(
        args.url,
        args.output,
        public=args.public,
    )

    print(json.dumps(
        result,
        ensure_ascii=False,
        indent=4,
    ))

    return 0 if result["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
