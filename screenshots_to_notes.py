"""Command line entrypoint for Screenshots to Notes."""

from __future__ import annotations

import argparse
import hashlib
import logging
import sqlite3
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path


LOGGER = logging.getLogger("screenshots_to_notes")
DEFAULT_LOOKBACK_MINUTES = 60.0
DEFAULT_CACHE_PATH = Path.home() / ".screenshots-to-notes" / "processed.sqlite3"
SUPPORTED_IMAGE_EXTENSIONS = frozenset({".jpeg", ".jpg", ".png", ".webp"})
CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True)
class ScreenshotCandidate:
    """A screenshot ready for processing with its content identity."""

    path: Path
    checksum: str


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
        "--cache-path",
        type=Path,
        default=DEFAULT_CACHE_PATH,
        help=f"SQLite processed-file cache path (default: {DEFAULT_CACHE_PATH})",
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


def checksum_file(path: Path) -> str:
    """Return a stable SHA-256 checksum for a file's current contents."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ProcessedFileCache:
    """Persistent record of screenshot files already processed."""

    def __init__(self, db_path: Path = DEFAULT_CACHE_PATH) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.db_path)
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS processed_files (
                path TEXT PRIMARY KEY,
                checksum TEXT NOT NULL,
                processed_at REAL NOT NULL
            )
            """,
        )
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> ProcessedFileCache:
        return self

    def __exit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        self.close()

    def has_processed(self, path: Path, checksum: str) -> bool:
        row = self.connection.execute(
            "SELECT checksum FROM processed_files WHERE path = ?",
            (str(path.resolve()),),
        ).fetchone()
        return row is not None and row[0] == checksum

    def mark_processed(
        self,
        path: Path,
        checksum: str,
        *,
        processed_at: float | None = None,
    ) -> None:
        timestamp = time.time() if processed_at is None else processed_at
        self.connection.execute(
            """
            INSERT INTO processed_files (path, checksum, processed_at)
            VALUES (?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET
                checksum = excluded.checksum,
                processed_at = excluded.processed_at
            """,
            (str(path.resolve()), checksum, timestamp),
        )
        self.connection.commit()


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


def unprocessed_screenshots(
    paths: Sequence[Path],
    cache: ProcessedFileCache,
) -> list[ScreenshotCandidate]:
    """Return discovered screenshots that do not match the processed cache."""
    candidates: list[ScreenshotCandidate] = []
    for path in paths:
        try:
            checksum = checksum_file(path)
        except OSError as exc:
            LOGGER.warning("Skipping unreadable file %s: %s", path, exc)
            continue

        if cache.has_processed(path, checksum):
            LOGGER.info("Skipping already processed screenshot %s", path)
            continue

        candidates.append(ScreenshotCandidate(path=path, checksum=checksum))

    return candidates


def run_once(
    *,
    lookback_minutes: float = DEFAULT_LOOKBACK_MINUTES,
    cache_path: Path = DEFAULT_CACHE_PATH,
) -> int:
    """Run one scan cycle.

    OCR and Apple Notes integration are implemented in later user stories.
    The processed-file cache is already wired here so each discovered screenshot
    is processed only once for the same file contents.
    """
    LOGGER.info("Starting scan cycle")
    screenshots = discover_screenshots(lookback_minutes=lookback_minutes)
    LOGGER.info("Discovered %d recent screenshot(s)", len(screenshots))
    with ProcessedFileCache(cache_path) as cache:
        pending = unprocessed_screenshots(screenshots, cache)
        LOGGER.info("Found %d unprocessed screenshot(s)", len(pending))
        for screenshot in pending:
            cache.mark_processed(screenshot.path, screenshot.checksum)
    LOGGER.info("Finished scan cycle")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_logging(args.log_level)

    if not args.watch:
        return run_once(
            lookback_minutes=args.lookback_minutes,
            cache_path=args.cache_path,
        )

    LOGGER.info("Starting watch mode with %.2f minute interval", args.interval_minutes)
    try:
        while True:
            run_once(
                lookback_minutes=args.lookback_minutes,
                cache_path=args.cache_path,
            )
            time.sleep(args.interval_minutes * 60)
    except KeyboardInterrupt:
        LOGGER.info("Watch mode stopped")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
