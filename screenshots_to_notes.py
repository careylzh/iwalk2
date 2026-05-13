"""Command line entrypoint for Screenshots to Notes."""

from __future__ import annotations

import argparse
import logging
import time
from collections.abc import Sequence
from pathlib import Path


LOGGER = logging.getLogger("screenshots_to_notes")
DEFAULT_LOOKBACK_MINUTES = 60.0
SUPPORTED_IMAGE_EXTENSIONS = frozenset({".jpeg", ".jpg", ".png", ".webp"})


def positive_float(value: str) -> float:
    """Parse a positive float for minute-based CLI options."""
    try:
        parsed = float(value)
    except ValueError as exc:
        msg = f"expected a number of minutes, got {value!r}"
        raise argparse.ArgumentTypeError(msg) from exc

    if parsed <= 0:
        msg = "value must be greater than 0"
        raise argparse.ArgumentTypeError(msg)
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extract text from recent screenshots and append it to Apple Notes.",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="run repeatedly until interrupted",
    )
    parser.add_argument(
        "--interval-minutes",
        type=positive_float,
        default=5.0,
        help="minutes between watch-mode scans (default: 5)",
    )
    parser.add_argument(
        "--lookback-minutes",
        type=positive_float,
        default=DEFAULT_LOOKBACK_MINUTES,
        help="only scan screenshots changed in the last N minutes (default: 60)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"),
        help="logging verbosity (default: INFO)",
    )
    return parser


def configure_logging(level: str) -> None:
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        level=getattr(logging, level),
    )


def default_search_roots() -> tuple[Path, Path]:
    """Return the user directories scanned for screenshots."""
    home = Path.home()
    return (home / "Desktop", home / "Documents")


def recent_activity_time(path: Path) -> float:
    """Return the newest creation/modification timestamp for a path."""
    stat_result = path.stat()
    created_at = getattr(stat_result, "st_birthtime", stat_result.st_mtime)
    return max(created_at, stat_result.st_mtime)


def is_readable_file(path: Path) -> bool:
    """Return whether a file can be opened for reading without raising."""
    try:
        with path.open("rb") as file:
            file.read(1)
    except OSError as exc:
        LOGGER.warning("Skipping unreadable file %s: %s", path, exc)
        return False
    return True


def discover_screenshots(
    *,
    lookback_minutes: float = DEFAULT_LOOKBACK_MINUTES,
    search_roots: Sequence[Path] | None = None,
    now: float | None = None,
) -> list[Path]:
    """Find recent image files in the configured screenshot search roots."""
    roots = tuple(search_roots) if search_roots is not None else default_search_roots()
    newest_allowed_age_seconds = lookback_minutes * 60
    current_time = time.time() if now is None else now
    discovered: list[Path] = []

    for root in roots:
        try:
            entries = tuple(root.iterdir())
        except OSError as exc:
            LOGGER.warning("Skipping unreadable directory %s: %s", root, exc)
            continue

        for path in entries:
            if path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
                continue

            try:
                if not path.is_file():
                    continue
                last_changed_at = recent_activity_time(path)
            except OSError as exc:
                LOGGER.warning("Skipping inaccessible file %s: %s", path, exc)
                continue

            if current_time - last_changed_at > newest_allowed_age_seconds:
                continue

            if is_readable_file(path):
                discovered.append(path)

    return sorted(discovered)


def run_once(*, lookback_minutes: float = DEFAULT_LOOKBACK_MINUTES) -> int:
    """Run one scan cycle.

    OCR, duplicate protection, and Apple Notes integration are implemented in
    later user stories. Discovery is wired here so future processing can consume
    the same scan cycle.
    """
    LOGGER.info("Starting scan cycle")
    screenshots = discover_screenshots(lookback_minutes=lookback_minutes)
    LOGGER.info("Discovered %d recent screenshot(s)", len(screenshots))
    LOGGER.info("Finished scan cycle")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_logging(args.log_level)

    if not args.watch:
        return run_once(lookback_minutes=args.lookback_minutes)

    LOGGER.info("Starting watch mode with %.2f minute interval", args.interval_minutes)
    try:
        while True:
            run_once(lookback_minutes=args.lookback_minutes)
            time.sleep(args.interval_minutes * 60)
    except KeyboardInterrupt:
        LOGGER.info("Watch mode stopped")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
