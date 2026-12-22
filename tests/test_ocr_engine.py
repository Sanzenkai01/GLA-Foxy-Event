import os

import pytest
import pytesseract
from PIL import Image

from core.ocr_engine import OcrEngine, OcrError


def test_language_aliases_are_converted_to_tesseract_codes(monkeypatch):
    requested_languages = []
    received_images = []

    def recognize(image, lang, config):
        requested_languages.append(lang)
        received_images.append(image)
        return "Recognized text"

    monkeypatch.setattr("core.ocr_engine.pytesseract.image_to_string", recognize)
    monkeypatch.setattr("core.ocr_engine.find_tesseract", lambda: "tesseract")

    text = OcrEngine(["pt", "en", "es"]).recognize(
        Image.new("RGB", (100, 40), "white")
    )

    assert text == "Recognized text"
    assert requested_languages == ["por+eng+spa"]
    assert received_images[0].mode == "L"
    assert received_images[0].size == (200, 80)


def test_ocr_rejects_capture_area_smaller_than_minimum(monkeypatch):
    monkeypatch.setattr("core.ocr_engine.find_tesseract", lambda: "tesseract")

    with pytest.raises(OcrError, match="A area de captura e pequena demais"):
        OcrEngine().recognize(Image.new("RGB", (19, 40), "white"))


def test_frozen_ocr_uses_bundled_tesseract_and_language_data(tmp_path, monkeypatch):
    bundled_executable = tmp_path / "tesseract.exe"
    bundled_executable.touch()
    bundled_tessdata = tmp_path / "resources" / "tessdata"
    bundled_tessdata.mkdir(parents=True)

    monkeypatch.setattr("core.ocr_engine.sys.frozen", True, raising=False)
    monkeypatch.setattr("core.ocr_engine.sys._MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(pytesseract.pytesseract, "tesseract_cmd", "tesseract")
    monkeypatch.setenv("TESSERACT_CMD", str(tmp_path / "missing.exe"))
    monkeypatch.delenv("TESSDATA_PREFIX", raising=False)

    OcrEngine()

    assert str(bundled_executable) == pytesseract.pytesseract.tesseract_cmd
    assert str(bundled_tessdata) == os.environ["TESSDATA_PREFIX"]
