import sys

import pytest

from investigation_runner import run_limited


def test_successful_process():
    result = run_limited([
        sys.executable,
        "-c",
        "print('OK')",
    ], timeout=5)

    assert result["status"] == "completed"
    assert result["returncode"] == 0
    assert result["stdout"].strip() == "OK"
    assert result["timed_out"] is False


def test_failed_process():
    result = run_limited([
        sys.executable,
        "-c",
        "raise SystemExit(2)",
    ], timeout=5)

    assert result["status"] == "failed"
    assert result["returncode"] == 2


def test_process_timeout():
    result = run_limited([
        sys.executable,
        "-c",
        "import time; time.sleep(10)",
    ], timeout=1)

    assert result["status"] == "timeout"
    assert result["timed_out"] is True
    assert result["returncode"] != 0


@pytest.mark.parametrize("timeout", [
    0,
    -1,
    91,
    120,
])
def test_invalid_timeout(timeout):
    with pytest.raises(ValueError):
        run_limited([
            sys.executable,
            "-c",
            "print('test')",
        ], timeout=timeout)
