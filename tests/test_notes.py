from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

import screenshots_to_notes


class FakeOCREngine:
    def __init__(self, text: str) -> None:
        self.text = text

    def extract_text(self, path: Path) -> str:
        return self.text


class FakeNotesAppender:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.entries: list[str] = []

    def append_entry(self, entry_text: str) -> None:
        self.entries.append(entry_text)
        if self.error is not None:
            raise self.error


def test_format_note_entry_includes_required_metadata(tmp_path: Path) -> None:
    screenshot_path = tmp_path / "Screenshot 2026-05-13.png"
    timestamp = datetime(2026, 5, 13, 9, 8, 7, tzinfo=timezone.utc)

    entry = screenshots_to_notes.format_note_entry(
        screenshot_path=screenshot_path,
        ocr_text=" first   line \n\n second line ",
        topic_tags=("receipt", "travel"),
        timestamp=timestamp,
    )

    assert entry == "\n".join(
        (
            screenshots_to_notes.ENTRY_DIVIDER,
            "Timestamp: 2026-05-13T09:08:07+00:00",
            "Filename: Screenshot 2026-05-13.png",
            "Topic Tags: receipt, travel",
            "",
            "OCR Text:",
            "first line\n\nsecond line",
            screenshots_to_notes.ENTRY_DIVIDER,
        ),
    )


def test_apple_notes_adapter_invokes_osascript_with_note_and_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, object]] = []

    def fake_run(
        command: list[str],
        *,
        check: bool,
        capture_output: bool,
        text: bool,
    ) -> None:
        calls.append(
            {
                "command": command,
                "check": check,
                "capture_output": capture_output,
                "text": text,
            },
        )

    monkeypatch.setattr(screenshots_to_notes.subprocess, "run", fake_run)

    screenshots_to_notes.append_to_apple_notes(
        "payload with \"quotes\"",
        note_name="Screenshotted Notes",
    )

    assert calls == [
        {
            "command": [
                "osascript",
                "-e",
                screenshots_to_notes.AppleScriptNotesAppender.APPLESCRIPT,
                "Screenshotted Notes",
                "payload with \"quotes\"",
            ],
            "check": True,
            "capture_output": True,
            "text": True,
        },
    ]


def test_run_once_appends_ocr_text_before_marking_processed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    screenshot_path = tmp_path / "shot.png"
    screenshot_path.write_bytes(b"image")
    checksum = screenshots_to_notes.checksum_file(screenshot_path)
    appender = FakeNotesAppender()

    monkeypatch.setattr(
        screenshots_to_notes,
        "discover_screenshots",
        lambda *, lookback_minutes: [screenshot_path],
    )

    cache_path = tmp_path / "cache.sqlite3"
    screenshots_to_notes.run_once(
        cache_path=cache_path,
        ocr_engine=FakeOCREngine("captured text"),
        notes_appender=appender,
    )

    assert len(appender.entries) == 1
    assert "Filename: shot.png" in appender.entries[0]
    assert "Topic Tags: (none)" in appender.entries[0]
    assert "captured text" in appender.entries[0]

    with screenshots_to_notes.ProcessedFileCache(cache_path) as cache:
        assert cache.has_processed(screenshot_path, checksum)


def test_run_once_logs_notes_failure_without_marking_processed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    screenshot_path = tmp_path / "shot.png"
    screenshot_path.write_bytes(b"image")
    checksum = screenshots_to_notes.checksum_file(screenshot_path)

    monkeypatch.setattr(
        screenshots_to_notes,
        "discover_screenshots",
        lambda *, lookback_minutes: [screenshot_path],
    )

    cache_path = tmp_path / "cache.sqlite3"
    screenshots_to_notes.run_once(
        cache_path=cache_path,
        ocr_engine=FakeOCREngine("captured text"),
        notes_appender=FakeNotesAppender(error=RuntimeError("notes failed")),
    )

    assert "Apple Notes append failed" in caplog.text
    with screenshots_to_notes.ProcessedFileCache(cache_path) as cache:
        assert not cache.has_processed(screenshot_path, checksum)
