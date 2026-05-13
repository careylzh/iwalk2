"""Command line entrypoint for Screenshots to Notes."""

from __future__ import annotations

import argparse
import logging
import time
from collections.abc import Sequence


LOGGER = logging.getLogger("screenshots_to_notes")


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


def run_once() -> int:
    """Run one scan cycle.

    Screenshot discovery, OCR, duplicate protection, and Apple Notes integration
    are implemented in later user stories. Keeping this entrypoint small makes
    the scaffold runnable while preserving a stable place for future behavior.
    """
    LOGGER.info("Starting scan cycle")
    LOGGER.info("No screenshot processing is implemented yet")
    LOGGER.info("Finished scan cycle")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_logging(args.log_level)

    if not args.watch:
        return run_once()

    LOGGER.info("Starting watch mode with %.2f minute interval", args.interval_minutes)
    try:
        while True:
            run_once()
            time.sleep(args.interval_minutes * 60)
    except KeyboardInterrupt:
        LOGGER.info("Watch mode stopped")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
