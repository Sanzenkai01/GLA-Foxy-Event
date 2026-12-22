import os
import shutil
import sys
from pathlib import Path

import pytesseract
from PIL import Image


LANGUAGE_ALIASES = {
    "pt": "por",
    "en": "eng",
    "es": "spa",
    "pl": "pol",
}
_PREPROCESS_LUT = [
    min(255, max(0, round(value * 1.35 + 12)))
    for value in range(256)
]


def find_tesseract() -> str | None:
    configured = os.environ.get("TESSERACT_CMD")
    if configured and Path(configured).exists():
        return configured
    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    if getattr(sys, "frozen", False):
        candidates.insert(
            0,
            str(Path(sys._MEIPASS) / "tesseract.exe"),
        )
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    return shutil.which("tesseract")


class OcrError(Exception):
    pass


class OcrEngine:
    def __init__(self, languages: list[str] | None = None):
        configured_languages = languages or ["pt", "en", "es"]
        self.languages = [
            LANGUAGE_ALIASES.get(language.strip().lower(), language.strip())
            for language in configured_languages
        ]
        if getattr(sys, "frozen", False):
            bundled_tessdata = Path(sys._MEIPASS) / "resources" / "tessdata"
            if bundled_tessdata.is_dir():
                os.environ["TESSDATA_PREFIX"] = str(bundled_tessdata)
        else:
            project_tessdata = Path(__file__).resolve().parent.parent / "resources" / "tessdata"
            if project_tessdata.is_dir():
                os.environ["TESSDATA_PREFIX"] = str(project_tessdata)
        executable = find_tesseract()
        if executable:
            pytesseract.pytesseract.tesseract_cmd = executable

    def recognize(self, image: Image.Image) -> str:
        executable = find_tesseract()
        if not executable:
            if getattr(sys, "frozen", False):
                raise OcrError(
                    "O Tesseract incluido nao foi encontrado. Reinstale o aplicativo."
                )
            raise OcrError(
                "Tesseract OCR nao foi encontrado. Instale-o ou configure TESSERACT_CMD."
            )

        if image.width == 0 or image.height == 0:
            raise OcrError("A imagem capturada esta vazia")
        if image.height < 20 or image.width < 20:
            raise OcrError("A area de captura e pequena demais")

        gray = image.convert("L").resize(
            (image.width * 2, image.height * 2),
            Image.Resampling.BICUBIC,
        )
        gray = gray.point(_PREPROCESS_LUT)
        language = "+".join(self.languages)
        try:
            recognized = pytesseract.image_to_string(
                gray,
                lang=language,
                config="--psm 6",
            )
        except pytesseract.TesseractError as exc:
            if "language" in str(exc).lower():
                raise OcrError(
                    f"Idioma OCR ausente. Pacote necessario: {language}"
                ) from exc
            raise OcrError(f"Falha no Tesseract OCR: {exc}") from exc

        text = " ".join(recognized.split())
        if not text:
            raise OcrError("Nao foi possivel reconhecer texto na captura")
        return text
