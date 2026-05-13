from __future__ import annotations

import plistlib
import subprocess
import sys
from pathlib import Path

import screenshots_to_notes


ROOT = Path(__file__).resolve().parents[1]


def test_main_runs_one_scan(tmp_path: Path) -> None:
    assert (
        screenshots_to_notes.main(["--cache-path", str(tmp_path / "cache.sqlite3")])
        == 0
    )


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


def test_launchd_plist_runs_watch_mode() -> None:
    plist_path = ROOT / "launchd" / "com.example.screenshots-to-notes.plist"
    with plist_path.open("rb") as file:
        plist = plistlib.load(file)

    assert plist["Label"] == "com.example.screenshots-to-notes"
    assert plist["RunAtLoad"] is True
    assert plist["WorkingDirectory"].endswith("/iwalk2")
    assert plist["ProgramArguments"][1].endswith("/screenshots_to_notes.py")
    assert "--watch" in plist["ProgramArguments"]
    assert "--interval-minutes" in plist["ProgramArguments"]
