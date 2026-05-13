# Screenshots to Apple Notes

Small macOS automation tool for collecting text from recent screenshots into a
single Apple Note named `Screenshotted Notes`.

The current implementation provides the runnable command, test harness, lint
configuration, launchd example, screenshot discovery, duplicate protection,
native macOS Vision OCR, and Apple Notes append integration.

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
automation:

- Desktop and Documents: allow the app that runs the script to read these
  folders in System Settings > Privacy & Security > Files and Folders, or grant
  it Full Disk Access.
- Apple Notes: open Notes at least once and keep it available for the automation
  account.
- Automation: run the command manually once from Terminal so macOS can prompt
  for permission, then allow the runner to control Notes in System Settings >
  Privacy & Security > Automation. For launchd, the runner may appear as Python,
  Terminal, or `osascript` depending on how the job is started.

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

The example launchd job runs the script in watch mode every five minutes using
`--watch --interval-minutes 5`. Copy it into your per-user LaunchAgents folder,
then edit every `/Users/YOUR_USER/path/to/iwalk2` placeholder to an absolute path
on your machine. launchd does not expand `~` in plist paths.

```sh
mkdir -p ~/Library/LaunchAgents
cp launchd/com.example.screenshots-to-notes.plist ~/Library/LaunchAgents/
open -a TextEdit ~/Library/LaunchAgents/com.example.screenshots-to-notes.plist
```

Load and start it:

```sh
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.example.screenshots-to-notes.plist
launchctl kickstart -k gui/$(id -u)/com.example.screenshots-to-notes
```

Unload it:

```sh
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/com.example.screenshots-to-notes.plist
```

Inspect job state and logs:

```sh
launchctl print gui/$(id -u)/com.example.screenshots-to-notes
tail -f /tmp/screenshots-to-notes.out.log
tail -f /tmp/screenshots-to-notes.err.log
log stream --predicate 'process == "python" OR process == "osascript"' --style compact
```

Older macOS releases may use the legacy load/unload commands:

```sh
launchctl load ~/Library/LaunchAgents/com.example.screenshots-to-notes.plist
launchctl unload ~/Library/LaunchAgents/com.example.screenshots-to-notes.plist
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
