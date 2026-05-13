# Ralph Progress Log

This file tracks progress across iterations. Agents update this file
after each iteration and it's included in prompts for context.

## Codebase Patterns (Study These First)

*Add reusable patterns discovered during development here.*
- Keep the CLI entrypoint importable with `main(argv: Sequence[str] | None) -> int`
  so tests can exercise command behavior without spawning a subprocess for every
  case.
- Keep filesystem discovery testable by accepting injectable roots and current
  time values, while defaulting runtime behavior to user directories and
  `time.time()`.
- Keep duplicate detection separate from discovery: discover recent paths first,
  compute checksums only for candidates, then compare absolute path plus checksum
  in a small persistent SQLite cache.
- Keep native integrations behind small injectable protocols/classes so unit
  tests can mock OS behavior without importing platform-specific frameworks.
- Mark a screenshot processed only after every required downstream side effect
  succeeds; this preserves retry behavior for transient native integration
  failures.

---

## 2026-05-13 - US-001
- Implemented the initial project scaffold for the screenshots-to-notes tool,
  including a runnable Python entrypoint, project metadata, tests, README, and
  launchd example plist.
- Files changed: `screenshots_to_notes.py`, `pyproject.toml`, `README.md`,
  `launchd/com.example.screenshots-to-notes.plist`, `tests/test_scaffold.py`,
  `.ralph-tui/progress.md`.
- Verification:
  - `python3 screenshots_to_notes.py` passes.
  - `python3 -m pytest` passes with 2 tests.
  - `ruff check .` could not run because `ruff` is not installed, and installing
    it failed due restricted network/DNS access to PyPI.
- **Learnings:**
  - Patterns discovered: an importable `main(argv)` keeps the script directly
    runnable while giving tests a stable API.
  - Gotchas encountered: the execution environment has pytest available but not
    ruff, and network restrictions prevent installing missing dev tools.
---

## 2026-05-13 - US-002
- Implemented screenshot discovery across `~/Desktop` and `~/Documents` with
  `.png`, `.jpg`, `.jpeg`, and `.webp` filtering, default 60-minute lookback,
  unreadable path handling, and deterministic result ordering.
- Added `--lookback-minutes` CLI support and wired one-shot/watch scan cycles to
  use the configured discovery window.
- Files changed: `screenshots_to_notes.py`, `tests/test_discovery.py`,
  `README.md`, `.ralph-tui/progress.md`.
- Verification:
  - `python3 -m pytest` passes with 6 tests.
  - `ruff check .` could not run because `ruff` is not installed.
  - `python3 -m ruff check .` also could not run because the Python module is
    not installed.
- **Learnings:**
  - Patterns discovered: injectable `search_roots` and `now` parameters keep
    filesystem/time-dependent discovery behavior easy to test without changing
    production defaults.
  - Gotchas encountered: macOS creation time is not portable to control in unit
    tests, so age tests set modification times in the future relative to the
    test clock and discovery uses the newer of creation/modification time.
---

## 2026-05-13 - US-003
- Implemented persistent duplicate protection with a SQLite processed-file cache
  storing absolute file path, SHA-256 checksum, and processed timestamp.
- Added cache-aware scan filtering so first-time screenshots are processed,
  same-path/same-checksum screenshots are skipped, and changed files are eligible
  for reprocessing when discovery still includes them in the lookback window.
- Added `--cache-path` CLI support and documented the cache behavior.
- Files changed: `screenshots_to_notes.py`, `tests/test_processed_cache.py`,
  `tests/test_discovery.py`, `tests/test_scaffold.py`, `README.md`,
  `.ralph-tui/progress.md`.
- Verification:
  - `python3 -m pytest` passes with 10 tests.
  - `python3 -m compileall -q screenshots_to_notes.py tests` passes.
  - `ruff check .` could not run because `ruff` is not installed.
  - `python3 -m ruff check .` also could not run because the Python module is
    not installed.
- **Learnings:**
  - Patterns discovered: keeping discovery and duplicate filtering as separate
    functions makes checksum/cache behavior easy to unit test without touching
    the filesystem search window.
  - Gotchas encountered: CLI/script smoke tests need an explicit temporary
    `--cache-path` so test runs do not create persistent state in the user's
    home directory.
---

## 2026-05-13 - US-004
- Implemented native macOS Vision OCR through PyObjC with lazy framework imports,
  Ventura-or-newer validation, accurate recognition, language correction, and
  multi-language recognition filtering when Vision exposes supported languages.
- Added OCR text cleanup that trims whitespace noise while preserving line
  breaks, ignores screenshots with no detected text, and logs OCR failures
  without stopping the scan. Failed OCR attempts are left unmarked in the cache
  so they can be retried; blank screenshots are marked processed.
- Files changed: `screenshots_to_notes.py`, `tests/test_ocr.py`, `README.md`,
  `.ralph-tui/progress.md`.
- Verification:
  - `python3 -m pytest` passes with 16 tests.
  - `python3 -m compileall -q screenshots_to_notes.py tests` passes.
  - `ruff check .` could not run because `ruff` is not installed.
  - `python3 -m ruff check .` also could not run because the Python module is
    not installed.
- **Learnings:**
  - Patterns discovered: native macOS behavior stays testable when the PyObjC
    implementation is hidden behind an injectable OCR engine protocol.
  - Gotchas encountered: OCR failures and screenshots with no text should not
    be collapsed into the same state; failures should be retried later, while
    no-text screenshots can be safely ignored and cached.
---

## 2026-05-13 - US-005
- Implemented Apple Notes append integration through an isolated AppleScript
  adapter invoked with `osascript`.
- Added note-entry formatting with divider lines, timestamp, original filename,
  topic tags placeholder, OCR text, and closing divider.
- Wired scan processing so OCR text is appended before marking a screenshot
  processed; Apple Notes failures are logged and left uncached for retry.
- Files changed: `screenshots_to_notes.py`, `tests/test_notes.py`,
  `tests/test_ocr.py`, `README.md`, `.ralph-tui/progress.md`.
- Verification:
  - `python3 -m pytest` passes with 20 tests.
  - `python3 -m compileall -q screenshots_to_notes.py tests` passes.
  - `ruff check .` could not run because `ruff` is not installed.
  - `python3 -m ruff check .` also could not run because the Python module is
    not installed.
- **Learnings:**
  - Patterns discovered: treat external side effects as part of successful
    processing and update the processed cache only after those effects return.
  - Gotchas encountered: US-006 tagging is not implemented yet, so US-005
    includes a stable `Topic Tags: (none)` field that later tag extraction can
    replace without changing the entry shape.
---
