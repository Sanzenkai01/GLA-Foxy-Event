import pytest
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
