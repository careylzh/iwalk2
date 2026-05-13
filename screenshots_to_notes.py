"""Command line entrypoint for Screenshots to Notes."""

from __future__ import annotations

import argparse
import hashlib
import logging
import platform
import re
import sqlite3
import subprocess
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol


LOGGER = logging.getLogger("screenshots_to_notes")
DEFAULT_NOTE_NAME = "Screenshotted Notes"
DEFAULT_LOOKBACK_MINUTES = 60.0
DEFAULT_CACHE_PATH = Path.home() / ".screenshots-to-notes" / "processed.sqlite3"
SUPPORTED_IMAGE_EXTENSIONS = frozenset({".jpeg", ".jpg", ".png", ".webp"})
CHUNK_SIZE = 1024 * 1024
ENTRY_DIVIDER = "----------------------------------------"
MIN_TOPIC_WORDS = 5
MIN_TAGS = 3
MAX_TAGS = 7
DEFAULT_RECOGNITION_LANGUAGES = (
    "en-US",
    "zh-Hans",
    "zh-Hant",
    "ja-JP",
    "ko-KR",
    "fr-FR",
    "de-DE",
    "es-ES",
)
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
TOPIC_TOKEN_PATTERN = re.compile(r"[A-Za-z][A-Za-z'-]*")
TOPIC_STOP_WORDS = frozenset(
    {
        "about",
        "above",
        "after",
        "again",
        "against",
        "all",
        "also",
        "and",
        "any",
        "are",
        "among",
        "because",
        "been",
        "before",
        "being",
        "below",
        "between",
        "both",
        "but",
        "can",
        "cannot",
        "could",
        "did",
        "does",
        "doing",
        "don",
        "down",
        "during",
        "each",
        "for",
        "from",
        "further",
        "had",
        "has",
        "have",
        "having",
        "her",
        "here",
        "hers",
        "herself",
        "him",
        "himself",
        "his",
        "how",
        "into",
        "its",
        "itself",
        "just",
        "more",
        "most",
        "not",
        "now",
        "off",
        "only",
        "our",
        "other",
        "ours",
        "ourselves",
        "out",
        "over",
        "own",
        "same",
        "she",
        "should",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "theirs",
        "them",
        "themselves",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "too",
        "under",
        "until",
        "use",
        "very",
        "was",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "whom",
        "why",
        "with",
        "would",
        "you",
        "your",
        "yours",
        "yourself",
        "yourselves",
    },
)


@dataclass(frozen=True)
class ScreenshotCandidate:
    """A screenshot ready for processing with its content identity."""

    path: Path
    checksum: str


class OCREngine(Protocol):
    """Extract OCR text from an image path."""

    def extract_text(self, path: Path) -> str:
        """Return extracted text, or an empty string when none is detectable."""


class NotesAppender(Protocol):
    """Append text entries to a notes destination."""

    def append_entry(self, entry_text: str) -> None:
        """Append one already-formatted note entry."""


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


def log_level(value: str) -> str:
    """Parse a case-insensitive logging level name."""
    parsed = value.upper()
    if parsed not in LOG_LEVELS:
        msg = f"expected one of {', '.join(LOG_LEVELS)}, got {value!r}"
        raise argparse.ArgumentTypeError(msg)
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Extract text from recent screenshots and append it to Apple Notes."
        ),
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
        type=log_level,
        default="INFO",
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


def macos_major_version() -> int | None:
    """Return the current macOS major version, or None outside macOS."""
    version = platform.mac_ver()[0]
    if not version:
        return None

    try:
        return int(version.split(".", maxsplit=1)[0])
    except ValueError:
        LOGGER.warning("Could not parse macOS version %s", version)
        return None


def clean_ocr_text(text: str) -> str:
    """Apply minimal OCR cleanup while preserving meaningful line breaks."""
    cleaned_lines: list[str] = []
    previous_blank = False

    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        cleaned = " ".join(line.strip().split())
        if not cleaned:
            if cleaned_lines and not previous_blank:
                cleaned_lines.append("")
            previous_blank = True
            continue

        cleaned_lines.append(cleaned)
        previous_blank = False

    return "\n".join(cleaned_lines).strip()


def extract_topic_tags(
    text: str,
    *,
    min_meaningful_words: int = MIN_TOPIC_WORDS,
    max_tags: int = MAX_TAGS,
) -> tuple[str, ...]:
    """Return deterministic local topic tags for meaningful OCR text."""
    words = [
        token.strip("'-").lower()
        for token in TOPIC_TOKEN_PATTERN.findall(text)
        if len(token.strip("'-")) >= 3
    ]
    meaningful_words = [word for word in words if word not in TOPIC_STOP_WORDS]
    if len(meaningful_words) < min_meaningful_words:
        return ()

    counts = Counter(meaningful_words)
    first_seen: dict[str, int] = {}
    for index, word in enumerate(meaningful_words):
        first_seen.setdefault(word, index)
    ranked_words = sorted(
        counts,
        key=lambda word: (-counts[word], first_seen[word], word),
    )
    tag_count = min(max_tags, len(ranked_words))
    if tag_count < MIN_TAGS:
        return ()

    return tuple(ranked_words[:tag_count])


class NativeVisionOCREngine:
    """OCR engine backed by macOS Vision through PyObjC."""

    def __init__(
        self,
        recognition_languages: Sequence[str] = DEFAULT_RECOGNITION_LANGUAGES,
    ) -> None:
        self.recognition_languages = tuple(recognition_languages)

    def extract_text(self, path: Path) -> str:
        major_version = macos_major_version()
        if major_version is not None and major_version < 13:
            msg = "Native Vision OCR requires macOS Ventura 13 or newer"
            raise RuntimeError(msg)

        vision = self._load_vision_frameworks()
        request = self._build_text_request(vision)
        image_url = vision["NSURL"].fileURLWithPath_(str(path))
        handler = vision["VNImageRequestHandler"].alloc().initWithURL_options_(
            image_url,
            {},
        )

        success, error = handler.performRequests_error_([request], None)
        if not success:
            msg = f"Vision OCR failed for {path}: {error}"
            raise RuntimeError(msg)

        lines = self._extract_lines_from_results(request.results() or [])
        return clean_ocr_text("\n".join(lines))

    def _load_vision_frameworks(self) -> dict[str, object]:
        try:
            from Foundation import NSURL  # type: ignore[import-not-found]
            from Vision import (  # type: ignore[import-not-found]
                VNImageRequestHandler,
                VNRecognizeTextRequest,
                VNRequestTextRecognitionLevelAccurate,
            )
        except ImportError as exc:
            msg = "PyObjC Vision bindings are required for native macOS OCR"
            raise RuntimeError(msg) from exc

        return {
            "NSURL": NSURL,
            "VNImageRequestHandler": VNImageRequestHandler,
            "VNRecognizeTextRequest": VNRecognizeTextRequest,
            "VNRequestTextRecognitionLevelAccurate": (
                VNRequestTextRecognitionLevelAccurate
            ),
        }

    def _build_text_request(self, vision: dict[str, object]) -> object:
        request = vision["VNRecognizeTextRequest"].alloc().init()
        request.setRecognitionLevel_(vision["VNRequestTextRecognitionLevelAccurate"])
        request.setUsesLanguageCorrection_(True)

        languages = self._supported_recognition_languages(request)
        if languages:
            request.setRecognitionLanguages_(languages)

        return request

    def _supported_recognition_languages(self, request: object) -> tuple[str, ...]:
        if not self.recognition_languages:
            return ()

        if hasattr(request, "supportedRecognitionLanguagesAndReturnError_"):
            supported, error = request.supportedRecognitionLanguagesAndReturnError_(
                None,
            )
            if error is not None:
                LOGGER.debug("Could not query Vision OCR languages: %s", error)
                return self.recognition_languages

            supported_languages = tuple(str(language) for language in supported or ())
            supported_set = set(supported_languages)
            filtered = tuple(
                language
                for language in self.recognition_languages
                if language in supported_set
            )
            return filtered or supported_languages[:1]

        return self.recognition_languages

    @staticmethod
    def _extract_lines_from_results(results: Sequence[object]) -> list[str]:
        lines: list[str] = []
        for observation in results:
            candidates = observation.topCandidates_(1)
            if not candidates:
                continue

            text = str(candidates[0].string())
            cleaned = clean_ocr_text(text)
            if cleaned:
                lines.append(cleaned)

        return lines


class AppleScriptNotesAppender:
    """Apple Notes appender backed by AppleScript through osascript."""

    APPLESCRIPT = """
on run argv
    set noteTitle to item 1 of argv
    set entryText to item 2 of argv

    tell application "Notes"
        set targetNote to missing value
        repeat with candidateNote in notes
            if name of candidateNote is noteTitle then
                set targetNote to candidateNote
                exit repeat
            end if
        end repeat

        if targetNote is missing value then
            set targetNote to make new note with properties {name:noteTitle, body:""}
        end if

        set existingBody to body of targetNote
        if existingBody is missing value then
            set existingBody to ""
        end if

        set body of targetNote to existingBody & return & entryText
    end tell
end run
""".strip()

    def __init__(self, note_name: str = DEFAULT_NOTE_NAME) -> None:
        self.note_name = note_name

    def append_entry(self, entry_text: str) -> None:
        append_to_apple_notes(entry_text, note_name=self.note_name)


def append_to_apple_notes(
    entry_text: str,
    *,
    note_name: str = DEFAULT_NOTE_NAME,
) -> None:
    """Append text to Apple Notes by invoking osascript."""
    try:
        subprocess.run(
            [
                "osascript",
                "-e",
                AppleScriptNotesAppender.APPLESCRIPT,
                note_name,
                entry_text,
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        msg = (
            "Could not run osascript while appending to Apple Notes note "
            f"{note_name!r}; run this tool on macOS and check PATH"
        )
        raise RuntimeError(msg) from None
    except subprocess.CalledProcessError as exc:
        stderr = " ".join((exc.stderr or "").split()) or "(empty stderr)"
        msg = (
            "osascript failed while appending to Apple Notes note "
            f"{note_name!r} with exit code {exc.returncode}; stderr: {stderr}; "
            "check Notes automation permission and that the Notes app can create notes"
        )
        raise RuntimeError(msg) from None


def format_note_entry(
    *,
    screenshot_path: Path,
    ocr_text: str,
    topic_tags: Sequence[str] = (),
    timestamp: datetime | None = None,
) -> str:
    """Build the plain-text payload appended to Apple Notes."""
    entry_time = datetime.now().astimezone() if timestamp is None else timestamp
    formatted_timestamp = entry_time.isoformat(timespec="seconds")
    formatted_tags = ", ".join(topic_tags) if topic_tags else "(none)"

    return "\n".join(
        (
            ENTRY_DIVIDER,
            f"Timestamp: {formatted_timestamp}",
            f"Filename: {screenshot_path.name}",
            f"Topic Tags: {formatted_tags}",
            "",
            "OCR Text:",
            clean_ocr_text(ocr_text),
            ENTRY_DIVIDER,
        ),
    )


def process_screenshot(
    screenshot: ScreenshotCandidate,
    *,
    ocr_engine: OCREngine,
) -> str | None:
    """OCR one screenshot and return cleaned text, or None after failures."""
    try:
        text = ocr_engine.extract_text(screenshot.path)
    except Exception:
        LOGGER.exception("OCR failed for screenshot %s", screenshot.path)
        return None

    text = clean_ocr_text(text)
    if not text:
        LOGGER.info("Ignoring screenshot with no detectable text %s", screenshot.path)
        return ""

    LOGGER.info("OCR extracted text from screenshot %s", screenshot.path)
    return text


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
            LOGGER.info("Skipping duplicate screenshot %s", path)
            continue

        candidates.append(ScreenshotCandidate(path=path, checksum=checksum))

    return candidates


def run_once(
    *,
    lookback_minutes: float = DEFAULT_LOOKBACK_MINUTES,
    cache_path: Path = DEFAULT_CACHE_PATH,
    ocr_engine: OCREngine | None = None,
    notes_appender: NotesAppender | None = None,
) -> int:
    """Run one scan cycle."""
    LOGGER.info("Starting scan cycle")
    try:
        screenshots = discover_screenshots(lookback_minutes=lookback_minutes)
        LOGGER.info("Discovered %d recent screenshot(s)", len(screenshots))
        engine = NativeVisionOCREngine() if ocr_engine is None else ocr_engine
        appender = (
            AppleScriptNotesAppender() if notes_appender is None else notes_appender
        )
        with ProcessedFileCache(cache_path) as cache:
            pending = unprocessed_screenshots(screenshots, cache)
            LOGGER.info("Found %d unprocessed screenshot(s)", len(pending))
            for screenshot in pending:
                LOGGER.info("Processing screenshot %s", screenshot.path)
                text = process_screenshot(screenshot, ocr_engine=engine)
                if text is None:
                    continue

                if not text:
                    cache.mark_processed(screenshot.path, screenshot.checksum)
                    LOGGER.info("Marked screenshot processed %s", screenshot.path)
                    continue

                entry_text = format_note_entry(
                    screenshot_path=screenshot.path,
                    ocr_text=text,
                    topic_tags=extract_topic_tags(text),
                )
                try:
                    appender.append_entry(entry_text)
                except Exception:
                    LOGGER.exception(
                        "Apple Notes append failed for screenshot %s; "
                        "the file was not marked processed and will be retried",
                        screenshot.path,
                    )
                    continue

                LOGGER.info("Appended OCR text to Apple Notes for %s", screenshot.path)
                cache.mark_processed(screenshot.path, screenshot.checksum)
                LOGGER.info("Marked screenshot processed %s", screenshot.path)
        return 0
    finally:
        LOGGER.info("Finished scan cycle")


def run_watch(
    *,
    interval_minutes: float,
    lookback_minutes: float = DEFAULT_LOOKBACK_MINUTES,
    cache_path: Path = DEFAULT_CACHE_PATH,
    scan: Callable[..., int] = run_once,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Run scan cycles repeatedly until interrupted."""
    LOGGER.info("Starting watch mode with %.2f minute interval", interval_minutes)
    try:
        while True:
            scan(
                lookback_minutes=lookback_minutes,
                cache_path=cache_path,
            )
            sleep(interval_minutes * 60)
    except KeyboardInterrupt:
        LOGGER.info("Watch mode stopped")
        return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_logging(args.log_level)

    if not args.watch:
        return run_once(
            lookback_minutes=args.lookback_minutes,
            cache_path=args.cache_path,
        )

    return run_watch(
        interval_minutes=args.interval_minutes,
        lookback_minutes=args.lookback_minutes,
        cache_path=args.cache_path,
    )


if __name__ == "__main__":
    raise SystemExit(main())
