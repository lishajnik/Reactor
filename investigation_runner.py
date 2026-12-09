"""Управление временем жизни исследовательского процесса."""

import os
import signal
import subprocess
import sys

from pathlib import Path


ROOT = Path(__file__).resolve().parent

MAX_INVESTIGATION_SECONDS = 90


def run_limited(command, timeout=90):
    """Запускает процесс с ограничением времени."""

    if not 0 < timeout <= MAX_INVESTIGATION_SECONDS:
        raise ValueError("Недопустимый лимит времени")

    process = subprocess.Popen(
        command,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )

    try:
        stdout, stderr = process.communicate(
            timeout=timeout
        )

        return {
            "status": (
                "completed"
                if process.returncode == 0
                else "failed"
            ),
            "returncode": process.returncode,
            "stdout": stdout,
            "stderr": stderr,
            "timed_out": False,
        }

    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

        stdout, stderr = process.communicate(
            timeout=5
        )

        return {
            "status": "timeout",
            "returncode": process.returncode,
            "stdout": stdout,
            "stderr": stderr,
            "timed_out": True,
        }


def run_investigation(url, output_dir="artifacts"):
    """Запускает существующий исследовательский модуль."""

    command = [
        sys.executable,
        str(ROOT / "investigate.py"),
        url,
        "--output",
        str(output_dir),
    ]

    return run_limited(
        command,
        timeout=MAX_INVESTIGATION_SECONDS,
    )


def run_isolated_investigation(
    url,
    output_dir="artifacts",
    public=False,
):
    """Запускает исследование в изолированном режиме."""

    command = [
        sys.executable,
        str(ROOT / "isolated_investigation.py"),
        url,
        "--output",
        str(output_dir),
    ]

    if public:
        command.append("--public")

    return run_limited(
        command,
        timeout=MAX_INVESTIGATION_SECONDS,
    )
