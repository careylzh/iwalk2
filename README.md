# Screenshots to Apple Notes

Small macOS automation tool for collecting text from recent screenshots into a
single Apple Note named `Screenshotted Notes`.

The current implementation provides the runnable command, test harness, lint
configuration, launchd example, screenshot discovery, duplicate protection, and
native macOS Vision OCR. Apple Notes writes are implemented in later stories.

## Installation

Use Python 3.11 or newer on macOS Ventura 13 or newer.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -e ".[dev]"
```

Runtime dependencies are PyObjC Vision and Quartz bindings. Development
dependencies are pytest and ruff.

## Setup

On macOS, grant the terminal or launchd runner the permissions needed for the
final automation:

- Desktop and Documents access in System Settings > Privacy & Security > Files
  and Folders, or Full Disk Access.
- Notes automation access in System Settings > Privacy & Security > Automation
  after macOS prompts for it.

## Manual Run

Run one scan cycle and exit:

```sh
python3 screenshots_to_notes.py
```

Increase logging while debugging:

```sh
python3 screenshots_to_notes.py --log-level DEBUG
```

Scan a wider recent-history window:

```sh
python3 screenshots_to_notes.py --lookback-minutes 120
```

Use a custom processed-file cache location:

```sh
python3 screenshots_to_notes.py --cache-path /tmp/screenshots-cache.sqlite3
```

## Watch Mode

Run repeatedly every five minutes:

```sh
python3 screenshots_to_notes.py --watch --interval-minutes 5
```

Stop watch mode with `Ctrl-C`.

## launchd Setup

Copy the example plist and edit the script path first:

```sh
mkdir -p ~/Library/LaunchAgents
cp launchd/com.example.screenshots-to-notes.plist ~/Library/LaunchAgents/
open -a TextEdit ~/Library/LaunchAgents/com.example.screenshots-to-notes.plist
```

Load and start it:

```sh
launchctl load ~/Library/LaunchAgents/com.example.screenshots-to-notes.plist
launchctl start com.example.screenshots-to-notes
```

Unload it:

```sh
launchctl unload ~/Library/LaunchAgents/com.example.screenshots-to-notes.plist
```

Inspect logs:

```sh
tail -f /tmp/screenshots-to-notes.out.log
tail -f /tmp/screenshots-to-notes.err.log
```

## Troubleshooting

- Apple Notes automation permission denied: run the command manually once from
  Terminal, respond to the macOS prompt, then confirm access in Privacy &
  Security > Automation.
- No OCR text detected: confirm the screenshot contains readable text and retry
  with `--log-level DEBUG`.
- PyObjC or Vision import failure: reinstall dependencies with
  `python3 -m pip install -e ".[dev]"` inside the virtual environment.
- Duplicate entries: the processed-file cache stores each screenshot path and
  SHA-256 checksum. Use `--cache-path` to inspect or isolate a specific cache.
- launchd not running: confirm the plist script path is absolute and valid, then
  inspect `/tmp/screenshots-to-notes.err.log`.
- Desktop or Documents privacy issues: grant the running app Full Disk Access or
  Files and Folders access in System Settings.

## Development

```sh
ruff check .
python3 -m pytest
```
