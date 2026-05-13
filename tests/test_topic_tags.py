from __future__ import annotations

from pathlib import Path

import screenshots_to_notes


class FakeOCREngine:
    def __init__(self, text: str) -> None:
        self.text = text

    def extract_text(self, path: Path) -> str:
        return self.text


class FakeNotesAppender:
    def __init__(self) -> None:
        self.entries: list[str] = []

    def append_entry(self, entry_text: str) -> None:
        self.entries.append(entry_text)


def test_extract_topic_tags_ranks_by_frequency_then_first_seen() -> None:
    text = """
    Invoice total travel hotel travel receipt conference hotel.
    Travel budget receipt meal hotel payment.
    """

    assert screenshots_to_notes.extract_topic_tags(text) == (
        "travel",
        "hotel",
        "receipt",
        "invoice",
        "total",
        "conference",
        "budget",
    )


def test_extract_topic_tags_filters_stop_words_and_short_tokens() -> None:
    text = """
    The and for project plan are the project review.
    AI UX go v2 plan review project milestone plan.
    """

    assert screenshots_to_notes.extract_topic_tags(text) == (
        "project",
        "plan",
        "review",
        "milestone",
    )


def test_extract_topic_tags_omits_short_text() -> None:
    assert screenshots_to_notes.extract_topic_tags("The quick note") == ()


def test_run_once_includes_generated_topic_tags_in_note_entry(
    tmp_path: Path,
    monkeypatch,
) -> None:
    screenshot_path = tmp_path / "shot.png"
    screenshot_path.write_bytes(b"image")
    appender = FakeNotesAppender()
    text = "Receipt travel hotel travel meal receipt payment hotel budget."

    monkeypatch.setattr(
        screenshots_to_notes,
        "discover_screenshots",
        lambda *, lookback_minutes: [screenshot_path],
    )

    screenshots_to_notes.run_once(
        cache_path=tmp_path / "cache.sqlite3",
        ocr_engine=FakeOCREngine(text),
        notes_appender=appender,
    )

    assert len(appender.entries) == 1
    assert "Topic Tags: receipt, travel, hotel, meal, payment, budget" in (
        appender.entries[0]
    )
