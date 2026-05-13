# PRD: Screenshots to Apple Notes OCR Automation

## Overview
Build a production-quality macOS automation tool that scans recent screenshots in `~/Desktop` and `~/Documents`, extracts readable text using native macOS Vision OCR, and appends the results to a single Apple Note titled `Screenshotted Notes`.

The tool helps users convert fragmented screenshot knowledge into searchable Apple Notes content with minimal dependencies and reliable duplicate protection.

## Goals
- Detect screenshot image files created or modified in the last 60 minutes.
- OCR screenshots using native macOS Vision through Python/PyObjC.
- Append extracted text to Apple Notes with timestamp, filename, topic tags, and divider.
- Avoid duplicate processing using persistent local state.
- Support manual execution and repeated watch-mode execution.
- Provide setup docs, launchd configuration, tests, linting, and troubleshooting guidance.

## Quality Gates
These commands must pass for every user story:
- `ruff check .` - linting and style validation
- `python3 -m pytest` - automated test suite

## User Stories

### US-001: Project Scaffold
**Description:** As a software engineer, I want a small maintainable project layout so that the tool is easy to run, test, and modify.

**Acceptance Criteria:**
- [ ] Create a small project structure with at least:
  - `screenshots_to_notes.py`
  - `README.md`
  - `launchd/com.example.screenshots-to-notes.plist`
  - `tests/`
  - `pyproject.toml`
- [ ] `pyproject.toml` configures `ruff` and `pytest`.
- [ ] README includes installation, setup, manual run, watch mode, launchd setup, and troubleshooting sections.
- [ ] The script is runnable with `python3 screenshots_to_notes.py`.

### US-002: Screenshot Discovery
**Description:** As a user, I want the tool to find recent screenshots in Desktop and Documents so that new screenshot content is captured automatically.

**Acceptance Criteria:**
- [ ] Scan `~/Desktop` and `~/Documents`.
- [ ] Include files with extensions `.png`, `.jpg`, `.jpeg`, and `.webp`.
- [ ] Only consider files created or modified within the last 60 minutes by default.
- [ ] Support a CLI option to override the lookback window in minutes.
- [ ] Skip directories and unreadable files without crashing.
- [ ] Unit tests cover extension filtering, age filtering, and unreadable-file handling.

### US-003: Duplicate Processing Protection
**Description:** As a user, I want each screenshot processed only once so that Apple Notes does not receive repeated OCR entries.

**Acceptance Criteria:**
- [ ] Maintain a persistent SQLite database or processed-file cache.
- [ ] Store enough metadata to detect duplicate content, including file path and checksum/hash.
- [ ] Skip files already processed with the same checksum.
- [ ] Re-process a file if its checksum changes and it is still within the lookback window.
- [ ] Unit tests cover first-time processing, duplicate skipping, and changed-file reprocessing.

### US-004: Native macOS Vision OCR
**Description:** As a user, I want OCR powered by native macOS Vision so that the tool minimizes external OCR dependencies and works well on Apple Silicon Macs.

**Acceptance Criteria:**
- [ ] Use Python 3 with PyObjC bindings to call macOS Vision OCR APIs.
- [ ] Support macOS Ventura or newer.
- [ ] Preserve line breaks reasonably when returning OCR text.
- [ ] Ignore screenshots with no detectable text.
- [ ] Request multiple-language recognition where supported by Vision.
- [ ] Clean OCR noise minimally without removing meaningful content.
- [ ] OCR failures are logged and do not stop the whole run.
- [ ] Tests isolate OCR behavior behind a function or class that can be mocked.

### US-005: Apple Notes Append Integration
**Description:** As a user, I want OCR text appended to a note named `Screenshotted Notes` so that all extracted screenshot knowledge lands in one searchable place.

**Acceptance Criteria:**
- [ ] Integrate with Apple Notes using AppleScript invoked through `osascript`.
- [ ] Keep AppleScript interaction isolated behind a Python function or adapter.
- [ ] Automatically create the note if it does not exist.
- [ ] Append entries to the existing note without replacing prior content.
- [ ] Each entry includes:
  - divider line
  - timestamp
  - original filename
  - topic tags
  - extracted OCR text
  - closing divider line
- [ ] Apple Notes failures are logged and do not mark the screenshot as successfully processed.
- [ ] Tests mock the AppleScript adapter and verify append payload formatting.

### US-006: Topic Tagging
**Description:** As a user, I want simple automatic topic tags added to each OCR entry so that the note is easier to scan and search.

**Acceptance Criteria:**
- [ ] Implement lightweight local topic tagging without external AI services.
- [ ] Generate tags from OCR text using deterministic keyword extraction or frequency-based heuristics.
- [ ] Limit tags to a small readable set, such as 3-7 tags.
- [ ] Omit tags when there is not enough meaningful text.
- [ ] Include tags in the appended Apple Notes entry.
- [ ] Unit tests cover tag extraction, stop-word filtering, and short-text behavior.

### US-007: Runtime Modes
**Description:** As a user, I want to run the tool manually or continuously so that it fits both ad hoc and background workflows.

**Acceptance Criteria:**
- [ ] Default mode runs one scan and exits.
- [ ] Provide `--watch` mode that repeats every N minutes.
- [ ] Provide a CLI option such as `--interval-minutes`.
- [ ] Validate interval values and fail clearly for invalid input.
- [ ] Log each scan cycle start and finish.
- [ ] Watch mode handles keyboard interruption cleanly.

### US-008: Logging and Error Handling
**Description:** As a user, I want useful logs so that OCR, discovery, and Apple Notes issues are diagnosable.

**Acceptance Criteria:**
- [ ] Log processed files.
- [ ] Log skipped duplicates at debug or info level.
- [ ] Log OCR failures with filename and exception context.
- [ ] Log Apple Notes failures with actionable context.
- [ ] Support a CLI option for log level.
- [ ] Avoid printing sensitive full OCR text in normal logs.
- [ ] Tests verify failure paths do not crash the full run.

### US-009: launchd Support
**Description:** As a user, I want a launchd plist example so that the automation can run on a schedule in the background.

**Acceptance Criteria:**
- [ ] Provide `launchd/com.example.screenshots-to-notes.plist`.
- [ ] The plist runs the Python script in watch mode or scheduled mode.
- [ ] README documents how to copy, load, unload, and inspect launchd logs.
- [ ] README explains required macOS permissions for Desktop, Documents, Apple Notes, and Automation access.

### US-010: Documentation and Troubleshooting
**Description:** As a user, I want clear setup and troubleshooting instructions so that I can get the tool working on macOS without guessing.

**Acceptance Criteria:**
- [ ] README includes dependency installation instructions for Python 3, PyObjC, pytest, and ruff.
- [ ] README explains macOS permissions prompts and where to grant permissions.
- [ ] README includes manual run examples.
- [ ] README includes watch-mode examples.
- [ ] README includes launchd setup.
- [ ] README includes troubleshooting for:
  - Apple Notes automation permission denied
  - no OCR text detected
  - PyObjC/Vision import failure
  - duplicate entries
  - launchd not running
  - Desktop/Documents privacy permission issues

## Functional Requirements
- FR-1: The system must scan `~/Desktop` and `~/Documents`.
- FR-2: The system must detect `.png`, `.jpg`, `.jpeg`, and `.webp` image files.
- FR-3: The system must only process files created or modified within a configurable recent time window, defaulting to 60 minutes.
- FR-4: The system must persist processed-file state to avoid duplicate Apple Notes entries.
- FR-5: The system must compute a checksum/hash for duplicate detection.
- FR-6: The system must use native macOS Vision OCR through Python/PyObjC as the default OCR backend.
- FR-7: The system must skip screenshots with no OCR text.
- FR-8: The system must append OCR output to an Apple Note titled `Screenshotted Notes`.
- FR-9: The system must create `Screenshotted Notes` if it does not exist.
- FR-10: The system must isolate AppleScript/`osascript` behavior behind a Python adapter function.
- FR-11: Each note entry must include timestamp, filename, topic tags when available, extracted text, and divider lines.
- FR-12: The system must support one-shot manual execution.
- FR-13: The system must support watch mode with a configurable interval.
- FR-14: The system must log processing, skip, OCR failure, and Apple Notes failure events.
- FR-15: The system must provide launchd configuration for background operation.
- FR-16: The system must include tests for discovery, duplicate protection, formatting, tagging, CLI validation, and error handling.

## Non-Goals
- The initial release will not attach original screenshots to Apple Notes.
- The initial release will not summarize OCR text using local LLMs.
- The initial release will not provide a menu bar daemon.
- The initial release will not sync across machines beyond Apple Notes’ own sync behavior.
- The initial release will not use cloud OCR or external AI services.
- The initial release will not attempt rich Apple Notes formatting beyond plain text append content.

## Technical Considerations
- Target macOS Ventura or newer.
- Target Apple Silicon Macs while keeping implementation generally compatible with Intel Macs running supported macOS versions.
- Use Python 3.
- Expected dependencies:
  - `pyobjc-framework-Vision`
  - `pyobjc-framework-Quartz`
  - `ruff`
  - `pytest`
- Apple Notes automation may require user approval under macOS Privacy & Security settings.
- Desktop and Documents access may require Full Disk Access or Files and Folders permissions depending on execution context.
- AppleScript should escape user-derived text safely before passing it to `osascript`.
- The persistent state database/cache should live in a user-appropriate location, such as `~/Library/Application Support/screenshots-to-notes/`.
- Tests should avoid requiring real Apple Notes access by mocking the Apple Notes adapter.

## Success Metrics
- A new screenshot containing readable text is appended to `Screenshotted Notes` within one watch interval.
- Re-running the tool does not duplicate previously processed screenshot entries.
- Screenshots without readable text are skipped without creating empty note entries.
- OCR, Apple Notes, and filesystem failures are logged without terminating unrelated file processing.
- `ruff check .` passes.
- `python3 -m pytest` passes.
- A software engineer can set up the tool from README instructions and run it manually or via launchd.

## Open Questions
- Should the default processed-state location be configurable by CLI flag?
- Should watch mode run forever by default, or support a maximum number of cycles for debugging?
- Should the tool scan only files whose names resemble screenshots, or all supported image files in Desktop/Documents?