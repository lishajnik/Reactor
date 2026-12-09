import sys
import time
from pathlib import Path

from investigation_runner import run_limited


def process_running(pid):
    path = Path(f"/proc/{pid}/status")

    try:
        status = path.read_text()
    except FileNotFoundError:
        return False

    for line in status.splitlines():
        if line.startswith("State:"):
            return line.split()[1] not in ("Z", "X")

    return False


def test_child_process_cleanup(tmp_path):
    pid_file = tmp_path / "child.pid"

    code = """
import subprocess
import sys
import time
from pathlib import Path

child = subprocess.Popen([
    sys.executable,
    "-c",
    "import time; time.sleep(30)",
])

Path(sys.argv[1]).write_text(str(child.pid))

time.sleep(30)
"""

    started = time.monotonic()

    result = run_limited(
        [
            sys.executable,
            "-c",
            code,
            str(pid_file),
        ],
        timeout=2,
    )

    elapsed = time.monotonic() - started

    assert result["status"] == "timeout"
    assert result["timed_out"] is True
    assert elapsed < 4
    assert pid_file.exists()

    pid = int(pid_file.read_text())

    for _ in range(20):
        if not process_running(pid):
            break

        time.sleep(0.05)

    assert not process_running(pid)
