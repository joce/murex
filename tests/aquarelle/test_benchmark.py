"""Run the quarter-sheet benchmark with and without per-wash memory reporting."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).parents[2] / "tools" / "aquarelle" / "benchmark.py"


@pytest.mark.parametrize("memory", [False, True])
def test_two_drops_benchmark(memory):
    # The two small drops dry quickly. Use the real CLI so --memory also
    # exercises the child process and the host's peak resident memory counter.
    command = [sys.executable, str(TOOL), "two", "--threads", "1"]
    if memory:
        command.append("--memory")
    ran = subprocess.run(command, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    heading, row = ran.stdout.splitlines()
    assert heading.startswith("1 thread")
    assert row.startswith("two drops") and "steps" in row and "dry after" in row
    if memory:
        assert re.search(r"peak +[1-9]\d* MB$", row), ran.stdout
    else:
        assert "peak" not in row
