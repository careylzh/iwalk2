# Ralph Progress Log

This file tracks progress across iterations. Agents update this file
after each iteration and it's included in prompts for context.

## Codebase Patterns (Study These First)

*Add reusable patterns discovered during development here.*
- Keep the CLI entrypoint importable with `main(argv: Sequence[str] | None) -> int`
  so tests can exercise command behavior without spawning a subprocess for every
  case.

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
