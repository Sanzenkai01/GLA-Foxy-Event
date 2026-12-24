from pathlib import Path

import pytest
from PIL import Image

from core.foxy_memory import (
    FRUIT_TYPES,
    FoxyMemoryRecognizer,
    FoxyMemoryTracker,
    fruit_icon_path,
)


def test_recognizer_identifies_fruits_in_a_four_by_three_board(monkeypatch):
    templates_dir = (
        Path(__file__).resolve().parent.parent
        / "data"
        / "images"
    )
    recognizer = FoxyMemoryRecognizer()
    fruits = [FRUIT_TYPES[index % len(FRUIT_TYPES)] for index in range(12)]
    board = Image.new("RGB", (800, 600), "#101010")

    for cell, fruit in enumerate(fruits):
        tile = Image.open(templates_dir / f"{fruit}.png").convert("RGB")
        tile = tile.resize((200, 200), Image.Resampling.BICUBIC)
        board.paste(tile, ((cell % 4) * 200, (cell // 4) * 200))

    assert recognizer.detect(board) == fruits
    with monkeypatch.context() as patch:
        patch.setattr(recognizer, "_visual_match", lambda cell: None)
        assert recognizer.detect(board) == fruits
    with monkeypatch.context() as patch:
        patch.setattr(recognizer, "_color_match", lambda cell: None)
        assert recognizer.detect(board) == fruits


def test_recognizer_still_detects_fruit_with_its_icon_overlay():
    images_dir = Path(__file__).resolve().parent.parent / "data" / "images"
    recognizer = FoxyMemoryRecognizer()
    fruits = [FRUIT_TYPES[index % len(FRUIT_TYPES)] for index in range(12)]
    board = Image.new("RGB", (800, 600), "#101010")

    for cell, fruit in enumerate(fruits):
        tile = Image.open(images_dir / f"{fruit}.png").convert("RGB")
        tile = tile.resize((200, 200), Image.Resampling.BICUBIC)
        position = ((cell % 4) * 200, (cell // 4) * 200)
        board.paste(tile, position)
        icon = Image.open(images_dir / f"{fruit}.png").convert("RGB")
        icon = icon.resize((46, 46), Image.Resampling.LANCZOS)
        board.paste(icon, (position[0] + 5, position[1] + 5))

    assert recognizer.detect(board) == fruits


def test_recognizer_finds_and_relocates_the_grid_in_a_full_screen_capture():
    images_dir = Path(__file__).resolve().parent.parent / "data" / "images"
    recognizer = FoxyMemoryRecognizer()
    fruits = [FRUIT_TYPES[index % len(FRUIT_TYPES)] for index in range(12)]
    board = Image.new("RGB", (800, 600), "#101010")
    for cell, fruit in enumerate(fruits):
        with Image.open(images_dir / f"{fruit}.png") as image:
            tile = image.convert("RGB").resize((200, 200), Image.Resampling.BICUBIC)
        board.paste(tile, ((cell % 4) * 200, (cell // 4) * 200))

    for index, position in enumerate(((120, 90), (520, 160))):
        screen = Image.new("RGB", (1440, 900), "#665544")
        screen.paste(board.resize((680, 510)), position)
        if index == 1:
            screen.paste(
                Image.new("RGB", (130, 130), "#665544"),
                (position[0] + 20, position[1] + 20),
            )

        detections, bounds = recognizer.scan(screen)

        assert bounds is not None
        assert abs(bounds[0] - position[0]) <= 12
        assert abs(bounds[1] - position[1]) <= 12
        assert abs(bounds[2] - 680) <= 24
        assert abs(bounds[3] - 510) <= 24
        expected = [None, *fruits[1:]] if index == 1 else fruits
        assert detections == expected


def test_recognizer_finds_an_empty_board_in_a_full_screen_capture():
    recognizer = FoxyMemoryRecognizer()
    screen = Image.new("RGB", (1440, 900), "#665544")
    screen.paste(Image.new("RGB", (680, 510), "#101010"), (120, 90))

    detections, bounds = recognizer.scan(screen)

    assert bounds is not None
    assert abs(bounds[0] - 120) <= 12
    assert abs(bounds[1] - 90) <= 12
    assert detections == [None] * 12


def test_recognizer_finds_a_sparse_board_after_it_moves():
    images_dir = Path(__file__).resolve().parent.parent / "data" / "images"
    recognizer = FoxyMemoryRecognizer()
    fruits = [None] * 12
    fruits[0] = "blue"
    fruits[3] = "green"
    fruits[6] = "purple"
    fruits[8] = "orange"
    board = Image.new("RGB", (800, 600), "#101010")

    for cell, fruit in enumerate(fruits):
        if fruit is None:
            continue
        with Image.open(images_dir / f"{fruit}.png") as image:
            tile = image.convert("RGB").resize((200, 200), Image.Resampling.BICUBIC)
        board.paste(tile, ((cell % 4) * 200, (cell // 4) * 200))

    position = (520, 160)
    screen = Image.new("RGB", (1440, 900), "#665544")
    screen.paste(board.resize((680, 510)), position)

    detections, bounds = recognizer.scan(screen)

    assert bounds is not None
    assert abs(bounds[0] - position[0]) <= 12
    assert abs(bounds[1] - position[1]) <= 12
    assert abs(bounds[2] - 680) <= 24
    assert abs(bounds[3] - 510) <= 24
    assert detections == fruits


def test_recognizer_tracks_a_nearby_moving_grid_from_previous_bounds():
    images_dir = Path(__file__).resolve().parent.parent / "data" / "images"
    fruits = [FRUIT_TYPES[index % len(FRUIT_TYPES)] for index in range(12)]
    board = Image.new("RGB", (800, 600), "#101010")
    for cell, fruit in enumerate(fruits):
        with Image.open(images_dir / f"{fruit}.png") as image:
            tile = image.convert("RGB").resize(
                (200, 200), Image.Resampling.BICUBIC
            )
        board.paste(tile, ((cell % 4) * 200, (cell // 4) * 200))

    recognizer = FoxyMemoryRecognizer()
    initial_position = (160, 120)
    initial_screen = Image.new("RGB", (1440, 900), "#665544")
    initial_screen.paste(board.resize((680, 510)), initial_position)
    _, previous_bounds = recognizer.scan(initial_screen)
    assert previous_bounds is not None

    moved_position = (200, 150)
    moved_screen = Image.new("RGB", (1440, 900), "#665544")
    moved_screen.paste(board.resize((680, 510)), moved_position)
    detections, bounds = recognizer.scan(moved_screen, previous_bounds)

    assert bounds is not None
    assert abs(bounds[0] - moved_position[0]) <= 12
    assert abs(bounds[1] - moved_position[1]) <= 12
    assert detections == fruits


def test_recognizer_combines_template_colors_and_images_in_a_full_screen_capture():
    images_dir = Path(__file__).resolve().parent.parent / "data" / "images"
    fruits = [
        "pink", "blue", "purple", "pink",
        "green", None, None, "green",
        None, "blue", "purple", "green",
    ]
    board = Image.new("RGB", (800, 600), "#101010")

    for cell, fruit in enumerate(fruits):
        if fruit is None:
            continue
        with Image.open(images_dir / f"{fruit}.png") as image:
            tile = image.convert("RGB").resize((200, 200), Image.Resampling.BICUBIC)
        board.paste(tile, ((cell % 4) * 200, (cell // 4) * 200))

    position = (430, 220)
    screen = Image.new("RGB", (1362, 768), "#665544")
    screen.paste(board.resize((500, 375), Image.Resampling.BICUBIC), position)

    detections, bounds = FoxyMemoryRecognizer().scan(screen)

    assert bounds is not None
    assert abs(bounds[0] - position[0]) <= 16
    assert abs(bounds[1] - position[1]) <= 16
    assert abs(bounds[2] - 500) <= 24
    assert abs(bounds[3] - 375) <= 24
    assert detections == fruits


def test_recognizer_does_not_invent_a_board_when_none_is_visible():
    recognizer = FoxyMemoryRecognizer()
    screen = Image.new("RGB", (1440, 900), "#665544")

    detections, bounds = recognizer.scan(screen)

    assert bounds is None
    assert detections == [None] * 12


def test_recognizer_ignores_empty_cells():
    recognizer = FoxyMemoryRecognizer()

    assert recognizer.detect(Image.new("RGB", (800, 600), "#101010")) == [
        None
    ] * 12


def test_recognizer_does_not_mistake_a_players_clothing_for_a_fruit():
    from PIL import ImageDraw

    board = Image.new("RGB", (800, 600), "#101010")
    ImageDraw.Draw(board).rectangle((50, 50, 150, 150), fill="#A0C0E0")

    assert FoxyMemoryRecognizer().detect(board) == [None] * 12


def test_recognizer_keeps_detecting_fruit_when_its_center_is_obscured():
    from PIL import ImageDraw

    images_dir = Path(__file__).resolve().parent.parent / "data" / "images"
    with Image.open(images_dir / "blue.png") as image:
        cell = image.convert("RGB").resize((200, 200), Image.Resampling.BICUBIC)
    ImageDraw.Draw(cell).rectangle((50, 50, 150, 150), fill="#A0C0E0")
    board = Image.new("RGB", (800, 600), "#101010")
    board.paste(cell, (0, 0))

    assert FoxyMemoryRecognizer().detect(board)[0] == "blue"


def test_fruit_icons_are_transparent_cutouts():
    for fruit in FRUIT_TYPES:
        with Image.open(fruit_icon_path(fruit)) as icon:
            assert icon.mode == "RGBA"
            alpha = icon.getchannel("A")
            assert alpha.getextrema()[0] == 0
            assert alpha.getextrema()[1] == 255


def test_tracker_records_the_first_fruit_seen_in_each_cell_immediately():
    tracker = FoxyMemoryTracker()
    first_sighting = ["blue"] + [None] * 11

    assert tracker.observe(first_sighting)
    assert tracker.marks == {0: {"blue"}}
    assert tracker.latest == {0: "blue"}
    assert not tracker.observe(first_sighting)

    replacement = ["purple"] + [None] * 11
    assert not tracker.observe(replacement)
    assert tracker.marks == {0: {"blue"}}
    assert tracker.latest == {0: "blue"}

    second_cell = ["blue", "green"] + [None] * 10
    assert tracker.observe(second_cell)
    assert tracker.marks == {0: {"blue"}, 1: {"green"}}


def test_reset_restarts_observation_of_fruits_already_visible():
    tracker = FoxyMemoryTracker()
    visible = ["orange"] + [None] * 11
    tracker.observe(visible)
    tracker.observe(visible)

    tracker.reset()
    assert tracker.marks == {}
    assert tracker.latest == {}
    assert tracker.observe(visible)
    assert tracker.marks == {0: {"orange"}}


def test_tracker_rejects_detection_lists_with_the_wrong_grid_size():
    with pytest.raises(ValueError, match="Expected 12 fruit detections"):
        FoxyMemoryTracker().observe(["blue"])
