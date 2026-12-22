import pytest
from PIL import Image

from core.screen_capture import CaptureError, capture_region


class FakeScreenshot:
    size = (2, 1)
    rgb = bytes((255, 0, 0, 0, 255, 0))


class FakeGrabber:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def grab(self, region):
        assert region == {"left": 10, "top": 20, "width": 2, "height": 1}
        return FakeScreenshot()


def test_capture_region_returns_rgb_pillow_image(monkeypatch):
    monkeypatch.setattr("core.screen_capture.mss.mss", FakeGrabber)

    image = capture_region((10, 20, 2, 1))

    assert isinstance(image, Image.Image)
    assert image.mode == "RGB"
    assert image.size == (2, 1)
    assert image.getpixel((0, 0)) == (255, 0, 0)
    assert image.getpixel((1, 0)) == (0, 255, 0)


@pytest.mark.parametrize("region", [(0, 0, 0, 10), (0, 0, 10, 0)])
def test_capture_region_rejects_non_positive_dimensions(region):
    with pytest.raises(CaptureError, match="A area de captura e invalida"):
        capture_region(region)
