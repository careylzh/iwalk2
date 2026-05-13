from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import screenshots_to_notes


ROOT = Path(__file__).resolve().parents[1]


def test_main_runs_one_scan(tmp_path: Path) -> None:
    assert screenshots_to_notes.main(["--cache-path", str(tmp_path / "cache.sqlite3")]) == 0


def test_script_is_runnable_with_python3(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "screenshots_to_notes.py"),
            "--cache-path",
            str(tmp_path / "cache.sqlite3"),
        ],
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0
