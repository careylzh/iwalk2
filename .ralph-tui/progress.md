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
