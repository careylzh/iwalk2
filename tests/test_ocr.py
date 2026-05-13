from __future__ import annotations

from pathlib import Path

import screenshots_to_notes


class FakeOCREngine:
    def __init__(self, text: str = "", error: Exception | None = None) -> None:
        self.text = text
        self.error = error
        self.paths: list[Path] = []

    def extract_text(self, path: Path) -> str:
        self.paths.append(path)
        if self.error is not None:
            raise self.error
        return self.text


class FakeNotesAppender:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.entries: list[str] = []

    def append_entry(self, entry_text: str) -> None:
        self.entries.append(entry_text)
        if self.error is not None:
            raise self.error


class FakeRequest:
    def __init__(self, supported_languages: tuple[str, ...]) -> None:
        self.supported_languages = supported_languages
        self.recognition_level: object | None = None
        self.uses_language_correction: bool | None = None
        self.recognition_languages: tuple[str, ...] | None = None

    def setRecognitionLevel_(self, level: object) -> None:
        self.recognition_level = level

    def setUsesLanguageCorrection_(self, enabled: bool) -> None:
        self.uses_language_correction = enabled

    def setRecognitionLanguages_(self, languages: tuple[str, ...]) -> None:
        self.recognition_languages = tuple(languages)

    def supportedRecognitionLanguagesAndReturnError_(
        self,
        error: object,
    ) -> tuple[tuple[str, ...], None]:
        return self.supported_languages, None


class FakeRecognizeTextRequest:
    def __init__(self, request: FakeRequest) -> None:
        self.request = request

    def alloc(self) -> FakeRecognizeTextRequest:
        return self

    def init(self) -> FakeRequest:
        return self.request


def test_clean_ocr_text_preserves_reasonable_line_breaks() -> None:
    assert (
        screenshots_to_notes.clean_ocr_text("  First   line \r\n\r\n  second\tline  \n")
        == "First line\n\nsecond line"
    )


def test_process_screenshot_returns_empty_text_for_no_detectable_text(
    tmp_path: Path,
) -> None:
    screenshot = screenshots_to_notes.ScreenshotCandidate(
        path=tmp_path / "empty.png",
        checksum="checksum",
    )
    engine = FakeOCREngine("  \n ")

    assert screenshots_to_notes.process_screenshot(screenshot, ocr_engine=engine) == ""
    assert engine.paths == [screenshot.path]


def test_process_screenshot_logs_ocr_failure_without_raising(
    tmp_path: Path,
    caplog,
) -> None:
    screenshot = screenshots_to_notes.ScreenshotCandidate(
        path=tmp_path / "broken.png",
        checksum="checksum",
    )
    engine = FakeOCREngine(error=RuntimeError("vision failed"))

    assert (
        screenshots_to_notes.process_screenshot(screenshot, ocr_engine=engine) is None
    )
    assert "OCR failed for screenshot" in caplog.text


def test_run_once_uses_mockable_ocr_engine_and_marks_processed(
    tmp_path: Path,
    monkeypatch,
) -> None:
    screenshot_path = tmp_path / "shot.png"
    screenshot_path.write_bytes(b"image")
    checksum = screenshots_to_notes.checksum_file(screenshot_path)
    engine = FakeOCREngine("recognized text")

    monkeypatch.setattr(
        screenshots_to_notes,
        "discover_screenshots",
        lambda *, lookback_minutes: [screenshot_path],
    )

    cache_path = tmp_path / "cache.sqlite3"
    appender = FakeNotesAppender()
    assert (
        screenshots_to_notes.run_once(
            cache_path=cache_path,
            ocr_engine=engine,
            notes_appender=appender,
        )
        == 0
    )
    assert engine.paths == [screenshot_path]
    assert len(appender.entries) == 1

    with screenshots_to_notes.ProcessedFileCache(cache_path) as cache:
        assert cache.has_processed(screenshot_path, checksum)


def test_run_once_does_not_mark_ocr_failures_processed(
    tmp_path: Path,
    monkeypatch,
) -> None:
    screenshot_path = tmp_path / "shot.png"
    screenshot_path.write_bytes(b"image")
    checksum = screenshots_to_notes.checksum_file(screenshot_path)
    engine = FakeOCREngine(error=RuntimeError("vision failed"))

    monkeypatch.setattr(
        screenshots_to_notes,
        "discover_screenshots",
        lambda *, lookback_minutes: [screenshot_path],
    )

    cache_path = tmp_path / "cache.sqlite3"
    assert (
        screenshots_to_notes.run_once(
            cache_path=cache_path,
            ocr_engine=engine,
            notes_appender=FakeNotesAppender(),
        )
        == 0
    )

    with screenshots_to_notes.ProcessedFileCache(cache_path) as cache:
        assert not cache.has_processed(screenshot_path, checksum)


def test_native_vision_request_filters_to_supported_languages() -> None:
    request = FakeRequest(("en-US", "ja-JP"))
    engine = screenshots_to_notes.NativeVisionOCREngine(
        recognition_languages=("en-US", "fr-FR", "ja-JP"),
    )

    built = engine._build_text_request(
        {
            "VNRecognizeTextRequest": FakeRecognizeTextRequest(request),
            "VNRequestTextRecognitionLevelAccurate": "accurate",
        },
    )

    assert built is request
    assert request.recognition_level == "accurate"
    assert request.uses_language_correction is True
    assert request.recognition_languages == ("en-US", "ja-JP")
