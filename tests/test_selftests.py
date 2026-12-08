import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("command", [
    ["reactor.py", "--selftest"],
    ["automate.py"],
    ["intake.py"],
    ["channels.py"],
    ["casefile.py"],
])
def test_selftest(command):
    result = subprocess.run(
        [sys.executable, *command],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert result.returncode == 0, (
        f"Ошибка: {' '.join(command)}\n"
        f"{result.stdout}\n"
        f"{result.stderr}"
    )

    assert "selftest OK" in result.stdout
