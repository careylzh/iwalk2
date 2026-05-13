from __future__ import annotations

import os
from pathlib import Path

import pytest

import screenshots_to_notes


NOW = 1_800_000_000.0


def touch_at(path: Path, timestamp: float) -> Path:
    path.write_bytes(b"image")
    os.utime(path, (timestamp, timestamp))
    return path


def test_discover_screenshots_filters_supported_extensions(tmp_path: Path) -> None:
    desktop = tmp_path / "Desktop"
    documents = tmp_path / "Documents"
    desktop.mkdir()
    documents.mkdir()

    png = touch_at(desktop / "recent.PNG", NOW)
    jpg = touch_at(documents / "recent.jpg", NOW)
    jpeg = touch_at(desktop / "recent.jpeg", NOW)
    webp = touch_at(documents / "recent.webp", NOW)
    touch_at(desktop / "notes.txt", NOW)
    (desktop / "folder.png").mkdir()

    discovered = screenshots_to_notes.discover_screenshots(
        search_roots=(desktop, documents),
        now=NOW,
    )

    assert discovered == sorted([png, jpeg, jpg, webp])


def test_discover_screenshots_filters_by_age(tmp_path: Path) -> None:
    desktop = tmp_path / "Desktop"
    documents = tmp_path / "Documents"
    desktop.mkdir()
    documents.mkdir()

    recent = touch_at(desktop / "recent.png", NOW - (59 * 60))
    touch_at(documents / "old.png", NOW - (61 * 60))

    assert screenshots_to_notes.discover_screenshots(
        search_roots=(desktop, documents),
        now=NOW,
    ) == [recent]

    assert screenshots_to_notes.discover_screenshots(
        lookback_minutes=120,
        search_roots=(desktop, documents),
        now=NOW,
    ) == sorted([recent, documents / "old.png"])


def test_discover_screenshots_skips_unreadable_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    desktop = tmp_path / "Desktop"
    documents = tmp_path / "Documents"
    desktop.mkdir()
    documents.mkdir()

    unreadable = touch_at(desktop / "unreadable.png", NOW)
    readable = touch_at(documents / "readable.png", NOW)
    original_open = Path.open

    def fake_open(path: Path, *args: object, **kwargs: object):  # noqa: ANN202
        if path == unreadable:
            raise PermissionError("permission denied")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", fake_open)

    assert screenshots_to_notes.discover_screenshots(
        search_roots=(desktop, documents),
        now=NOW,
    ) == [readable]


def test_main_passes_lookback_minutes_to_scan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen_lookbacks: list[float] = []

    def fake_run_once(*, lookback_minutes: float, cache_path: Path) -> int:
        seen_lookbacks.append(lookback_minutes)
        return 0

    monkeypatch.setattr(screenshots_to_notes, "run_once", fake_run_once)

    assert screenshots_to_notes.main(["--lookback-minutes", "15"]) == 0
    assert seen_lookbacks == [15.0]
