from __future__ import annotations

from pathlib import Path

import pytest

import screenshots_to_notes


def test_default_mode_runs_one_scan_and_exits(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[float, Path]] = []

    def fake_run_once(*, lookback_minutes: float, cache_path: Path) -> int:
        calls.append((lookback_minutes, cache_path))
        return 0

    monkeypatch.setattr(screenshots_to_notes, "run_once", fake_run_once)

    cache_path = tmp_path / "cache.sqlite3"
    assert screenshots_to_notes.main(["--cache-path", str(cache_path)]) == 0
    assert calls == [(screenshots_to_notes.DEFAULT_LOOKBACK_MINUTES, cache_path)]


def test_watch_mode_repeats_with_interval_until_interrupted(
    tmp_path: Path,
) -> None:
    calls: list[tuple[float, Path]] = []
    sleeps: list[float] = []
    cache_path = tmp_path / "cache.sqlite3"

    def fake_scan(*, lookback_minutes: float, cache_path: Path) -> int:
        calls.append((lookback_minutes, cache_path))
        return 0

    def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        if len(sleeps) == 2:
            raise KeyboardInterrupt

    assert (
        screenshots_to_notes.run_watch(
            interval_minutes=0.25,
            lookback_minutes=15.0,
            cache_path=cache_path,
            scan=fake_scan,
            sleep=fake_sleep,
        )
        == 0
    )
    assert calls == [(15.0, cache_path), (15.0, cache_path)]
    assert sleeps == [15.0, 15.0]


def test_main_passes_watch_options_to_watch_loop(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[float, float, Path]] = []

    def fake_run_watch(
        *,
        interval_minutes: float,
        lookback_minutes: float,
        cache_path: Path,
    ) -> int:
        calls.append((interval_minutes, lookback_minutes, cache_path))
        return 0

    monkeypatch.setattr(screenshots_to_notes, "run_watch", fake_run_watch)

    cache_path = tmp_path / "cache.sqlite3"
    assert (
        screenshots_to_notes.main(
            [
                "--watch",
                "--interval-minutes",
                "2.5",
                "--lookback-minutes",
                "30",
                "--cache-path",
                str(cache_path),
            ],
        )
        == 0
    )
    assert calls == [(2.5, 30.0, cache_path)]


def test_invalid_interval_fails_clearly(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        screenshots_to_notes.main(["--watch", "--interval-minutes", "0"])

    assert exc_info.value.code == 2
    assert "argument --interval-minutes: value must be greater than 0" in (
        capsys.readouterr().err
    )


def test_log_level_option_accepts_lowercase(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[float, Path]] = []

    def fake_run_once(*, lookback_minutes: float, cache_path: Path) -> int:
        calls.append((lookback_minutes, cache_path))
        return 0

    monkeypatch.setattr(screenshots_to_notes, "run_once", fake_run_once)

    cache_path = tmp_path / "cache.sqlite3"
    assert (
        screenshots_to_notes.main(
            ["--log-level", "debug", "--cache-path", str(cache_path)],
        )
        == 0
    )
    assert calls == [(screenshots_to_notes.DEFAULT_LOOKBACK_MINUTES, cache_path)]


def test_scan_cycle_logs_start_and_finish(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(
        screenshots_to_notes,
        "discover_screenshots",
        lambda *, lookback_minutes: [],
    )
    caplog.set_level("INFO", logger=screenshots_to_notes.LOGGER.name)

    screenshots_to_notes.run_once(cache_path=tmp_path / "cache.sqlite3")

    assert "Starting scan cycle" in caplog.text
    assert "Finished scan cycle" in caplog.text


def test_watch_mode_logs_clean_keyboard_interruption(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("INFO", logger=screenshots_to_notes.LOGGER.name)

    def interrupt_sleep(seconds: float) -> None:
        raise KeyboardInterrupt

    assert (
        screenshots_to_notes.run_watch(
            interval_minutes=1.0,
            cache_path=tmp_path / "cache.sqlite3",
            scan=lambda **kwargs: 0,
            sleep=interrupt_sleep,
        )
        == 0
    )

    assert "Watch mode stopped" in caplog.text
