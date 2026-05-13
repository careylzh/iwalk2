from __future__ import annotations

from pathlib import Path

import screenshots_to_notes


def write_image(path: Path, content: bytes) -> Path:
    path.write_bytes(content)
    return path


def test_unprocessed_screenshots_includes_first_time_file(tmp_path: Path) -> None:
    screenshot = write_image(tmp_path / "shot.png", b"first")

    with screenshots_to_notes.ProcessedFileCache(tmp_path / "cache.sqlite3") as cache:
        candidates = screenshots_to_notes.unprocessed_screenshots([screenshot], cache)

    assert candidates == [
        screenshots_to_notes.ScreenshotCandidate(
            path=screenshot,
            checksum=screenshots_to_notes.checksum_file(screenshot),
        ),
    ]


def test_unprocessed_screenshots_skips_same_checksum(
    tmp_path: Path,
    caplog,
) -> None:
    screenshot = write_image(tmp_path / "shot.png", b"same")
    caplog.set_level("INFO", logger=screenshots_to_notes.LOGGER.name)

    with screenshots_to_notes.ProcessedFileCache(tmp_path / "cache.sqlite3") as cache:
        checksum = screenshots_to_notes.checksum_file(screenshot)
        cache.mark_processed(screenshot, checksum, processed_at=1.0)

        assert screenshots_to_notes.unprocessed_screenshots([screenshot], cache) == []

    assert "Skipping duplicate screenshot" in caplog.text


def test_unprocessed_screenshots_reprocesses_changed_file(tmp_path: Path) -> None:
    screenshot = write_image(tmp_path / "shot.png", b"old")

    with screenshots_to_notes.ProcessedFileCache(tmp_path / "cache.sqlite3") as cache:
        cache.mark_processed(
            screenshot,
            screenshots_to_notes.checksum_file(screenshot),
            processed_at=1.0,
        )
        write_image(screenshot, b"new")

        candidates = screenshots_to_notes.unprocessed_screenshots([screenshot], cache)

    assert candidates == [
        screenshots_to_notes.ScreenshotCandidate(
            path=screenshot,
            checksum=screenshots_to_notes.checksum_file(screenshot),
        ),
    ]


def test_main_passes_cache_path_to_scan(
    tmp_path: Path,
    monkeypatch,
) -> None:
    seen_cache_paths: list[Path] = []

    def fake_run_once(*, lookback_minutes: float, cache_path: Path) -> int:
        seen_cache_paths.append(cache_path)
        return 0

    monkeypatch.setattr(screenshots_to_notes, "run_once", fake_run_once)

    cache_path = tmp_path / "custom.sqlite3"
    assert screenshots_to_notes.main(["--cache-path", str(cache_path)]) == 0
    assert seen_cache_paths == [cache_path]
