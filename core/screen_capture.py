from typing import Tuple

import mss
from PIL import Image


class CaptureError(Exception):
    pass


def capture_region(region: Tuple[int, int, int, int]) -> Image.Image:
    x, y, width, height = (int(value) for value in region)
    if width <= 0 or height <= 0:
        raise CaptureError("A area de captura e invalida")
    try:
        with mss.mss() as grabber:
            screenshot = grabber.grab({
                "left": x, "top": y, "width": width, "height": height,
            })
            image = Image.frombytes("RGB", screenshot.size, screenshot.rgb)
            if image.width == 0 or image.height == 0:
                raise CaptureError("A captura retornou uma imagem vazia")
            return image
    except Exception as exc:
        raise CaptureError(f"Falha na captura da tela: {exc}") from exc
