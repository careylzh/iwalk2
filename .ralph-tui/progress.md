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
- Keep OCR text enrichment as pure functions that feed the note formatter so
  extraction heuristics can be unit tested without touching OCR or Notes.
- Keep continuous runtime loops behind injectable scan/sleep helpers so watch
  behavior, intervals, and interruption handling can be tested without waiting.
- Wrap native integration failures in sanitized, actionable exceptions before
  logging so normal logs do not leak full OCR payloads through command args.
- Cover operational examples such as launchd plists with lightweight parser
  tests so documentation assets stay valid and aligned with supported CLI flags.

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

## 2026-05-13 - US-006
- Implemented lightweight local topic tagging for OCR text using deterministic
  tokenization, stop-word filtering, frequency ranking, and first-seen tie
  breaking.
- Wired generated topic tags into Apple Notes entries while preserving
  `Topic Tags: (none)` for short or low-signal OCR text.
- Added unit tests for tag extraction ranking, stop-word filtering, short-text
  omission, and run-cycle note output.
- Files changed: `screenshots_to_notes.py`, `tests/test_topic_tags.py`,
  `.ralph-tui/progress.md`.
- Verification:
  - `python3 -m pytest` passes with 24 tests.
  - `python3 -m compileall -q screenshots_to_notes.py tests` passes.
  - `ruff check .` could not run because `ruff` is not installed.
  - `python3 -m ruff check .` also could not run because the Python module is
    not installed.
- **Learnings:**
  - Patterns discovered: pure OCR enrichment functions keep deterministic text
    heuristics easy to test independently from native OCR and Apple Notes side
    effects.
  - Gotchas encountered: first-seen tie breaking needs to preserve the first
    occurrence explicitly; a dictionary comprehension over all tokens records
    the last occurrence instead.
---

## 2026-05-13 - US-007
- Implemented runtime mode coverage for one-shot and continuous watch
  workflows, including a testable watch loop that repeats scans at the
  configured `--interval-minutes` cadence and exits cleanly on keyboard
  interruption.
- Tightened scan cycle logging so every cycle logs start and finish, with the
  finish log emitted through a `finally` block.
- Added validation tests for invalid interval input and CLI wiring tests for
  default mode, watch mode, interval propagation, cycle logging, and Ctrl-C
  handling.
- Files changed: `screenshots_to_notes.py`, `tests/test_runtime_modes.py`,
  `.ralph-tui/progress.md`.
- Verification:
  - `python3 -m pytest` passes with 30 tests.
  - `python3 -m compileall -q screenshots_to_notes.py tests` passes.
  - `ruff check .` could not run because `ruff` is not installed.
  - `python3 -m ruff check .` also could not run because the Python module is
    not installed.
- **Learnings:**
  - Patterns discovered: injectable scan and sleep callables keep continuous
    runtime behavior deterministic and fast in unit tests.
  - Gotchas encountered: default function arguments bind at definition time, so
    watch-loop tests should pass explicit scan callables instead of relying on a
    monkeypatched module function.
---

## 2026-05-13 - US-008
- Implemented logging improvements for processing flow, duplicate skips, and
  processed-file marking, while keeping OCR payloads out of normal log messages.
- Added case-insensitive `--log-level` parsing and sanitized Apple Notes
  `osascript` failure wrapping with note name, exit code, stderr, and permission
  guidance.
- Added tests for duplicate logging, processed logging, sanitized Apple Notes
  failures, lowercase log-level CLI parsing, and failure paths continuing
  without marking failed screenshots processed.
- Files changed: `screenshots_to_notes.py`, `tests/test_notes.py`,
  `tests/test_processed_cache.py`, `tests/test_runtime_modes.py`,
  `.ralph-tui/progress.md`.
- Verification:
  - `python3 -m pytest` passes with 33 tests.
  - `python3 -m compileall -q screenshots_to_notes.py tests` passes.
  - `ruff check .` could not run because `ruff` is not installed.
  - `python3 -m ruff check .` also could not run because the Python module is
    not installed.
- **Learnings:**
  - Patterns discovered: native integration adapters should convert raw process
    failures into sanitized exceptions before higher-level `LOGGER.exception`
    calls, because `CalledProcessError` can otherwise include command arguments.
  - Gotchas encountered: `caplog` only captures `INFO` messages after setting
    the logger level explicitly, so logging assertions need targeted
    `caplog.set_level(..., logger=...)` setup.
---

## 2026-05-13 - US-009
- Updated the launchd example to run the installed virtualenv Python against the
  script in watch mode with a five-minute interval, explicit log level, working
  directory, and stdout/stderr log paths.
- Expanded README launchd instructions with copy/edit, bootstrap/kickstart,
  bootout, legacy load/unload, launchctl state inspection, log tailing, unified
  log streaming, and macOS Desktop, Documents, Apple Notes, and Automation
  permission guidance.
- Added a plist parsing test to keep the launchd example aligned with the
  watch-mode CLI contract.
- Files changed: `launchd/com.example.screenshots-to-notes.plist`, `README.md`,
  `tests/test_scaffold.py`, `screenshots_to_notes.py`, `tests/test_ocr.py`,
  `.ralph-tui/progress.md`.
- Verification:
  - `python3 -m pytest` passes with 34 tests.
  - `python3 -m compileall -q screenshots_to_notes.py tests` passes.
  - Manual 88-column scan across Python sources passes.
  - `ruff check .` could not run because `ruff` is not installed.
  - `python3 -m ruff check .` also could not run because the Python module is
    not installed.
- **Learnings:**
  - Patterns discovered: launchd examples should be covered by a lightweight
    `plistlib` test so documentation assets stay parseable and tied to expected
    CLI flags.
  - Gotchas encountered: launchd does not expand `~` in plist paths, so the
    example and docs need to be explicit about replacing placeholders with
    absolute paths.
---
