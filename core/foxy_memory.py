import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageOps, ImageStat


FRUIT_TYPES = ("blue", "purple", "pink", "orange", "green", "red")
FRUIT_COLORS = {
    "blue": "#38BDF8",
    "purple": "#C084FC",
    "pink": "#F472B6",
    "orange": "#F59E0B",
    "green": "#4ADE80",
    "red": "#F87171",
}
GRID_COLUMNS = 4
GRID_ROWS = 3
_FEATURE_SIZE = (48, 48)
_CELL_MARGIN = 0.07
_MAX_MATCH_SCORE = 2000.0
_MIN_SCORE_GAP = 180.0
_GRID_COLOR_THRESHOLD = 14.0
_GRID_CELL_COLOR_LIMIT = 40.0
_FRUIT_COLOR_LIMIT = 35.0
_FRUIT_COLOR_GAP = 5.0
_FRUIT_CORNER_LIMIT = 48.0


def _data_directory() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "data"
    return Path(__file__).resolve().parent.parent / "data"


def _image_directory() -> Path:
    return _data_directory() / "images"


def fruit_image_path(fruit: str) -> Path:
    if fruit not in FRUIT_TYPES:
        raise ValueError(f"Unknown Foxy Memory fruit: {fruit}")
    return _image_directory() / f"{fruit}.png"


def fruit_icon_path(fruit: str) -> Path:
    if fruit not in FRUIT_TYPES:
        raise ValueError(f"Unknown Foxy Memory fruit: {fruit}")
    return _data_directory() / "icons" / f"{fruit}.png"


def _trim_cell(image: Image.Image) -> Image.Image:
    margin_x = round(image.width * _CELL_MARGIN)
    margin_y = round(image.height * _CELL_MARGIN)
    return image.crop((
        margin_x,
        margin_y,
        image.width - margin_x,
        image.height - margin_y,
    ))


def _cell_image(image: Image.Image, row: int, column: int) -> Image.Image:
    cell_width = image.width / GRID_COLUMNS
    cell_height = image.height / GRID_ROWS
    left = round(column * cell_width)
    top = round(row * cell_height)
    right = round((column + 1) * cell_width)
    bottom = round((row + 1) * cell_height)
    cell = image.crop((left, top, right, bottom))
    return _trim_cell(cell)


def _corner_means(image: Image.Image) -> list[list[float]]:
    pixels = image.convert("RGB")
    width, height = pixels.size
    corner_width = max(1, round(width * 0.2))
    corner_height = max(1, round(height * 0.2))
    boxes = (
        (0, 0, corner_width, corner_height),
        (width - corner_width, 0, width, corner_height),
        (0, height - corner_height, corner_width, height),
        (width - corner_width, height - corner_height, width, height),
    )
    return [ImageStat.Stat(pixels.crop(box)).mean for box in boxes]


def _color_integrals(image: Image.Image) -> list[list[list[int]]]:
    pixels = image.convert("RGB").load()
    width, height = image.size
    integrals = [
        [[0] * (width + 1) for _ in range(height + 1)]
        for _ in range(3)
    ]
    for y in range(height):
        row_sums = [0, 0, 0]
        for x in range(width):
            pixel = pixels[x, y]
            for channel in range(3):
                row_sums[channel] += pixel[channel]
                integrals[channel][y + 1][x + 1] = (
                    integrals[channel][y][x + 1] + row_sums[channel]
                )
    return integrals


def _integral_grid_color_score(integrals, bounds, template_means) -> float:
    x, y, width, height = bounds
    errors = []
    for row in range(GRID_ROWS):
        cell_top = y + round(row * height / GRID_ROWS)
        cell_bottom = y + round((row + 1) * height / GRID_ROWS)
        cell_height = cell_bottom - cell_top
        trim_y = round(cell_height * _CELL_MARGIN)
        for column in range(GRID_COLUMNS):
            cell_left = x + round(column * width / GRID_COLUMNS)
            cell_right = x + round((column + 1) * width / GRID_COLUMNS)
            cell_width = cell_right - cell_left
            trim_x = round(cell_width * _CELL_MARGIN)
            left = cell_left + trim_x
            right = cell_right - trim_x
            top = cell_top + trim_y
            bottom = cell_bottom - trim_y
            area = (right - left) * (bottom - top)
            mean_red = (
                integrals[0][bottom][right]
                - integrals[0][top][right]
                - integrals[0][bottom][left]
                + integrals[0][top][left]
            ) / area
            mean_green = (
                integrals[1][bottom][right]
                - integrals[1][top][right]
                - integrals[1][bottom][left]
                + integrals[1][top][left]
            ) / area
            mean_blue = (
                integrals[2][bottom][right]
                - integrals[2][top][right]
                - integrals[2][bottom][left]
                + integrals[2][top][left]
            ) / area
            best_error = float("inf")
            for template_mean in template_means:
                red_error = mean_red - template_mean[0]
                green_error = mean_green - template_mean[1]
                blue_error = mean_blue - template_mean[2]
                error = (
                    red_error * red_error
                    + green_error * green_error
                    + blue_error * blue_error
                )
                if error < best_error:
                    best_error = error
            if best_error <= _GRID_CELL_COLOR_LIMIT ** 2:
                errors.append(best_error ** 0.5)
    if len(errors) < 4:
        return float("inf")
    return (
        sum(errors) / len(errors)
        + (GRID_COLUMNS * GRID_ROWS - len(errors)) * 0.75
    )


class FoxyMemoryRecognizer:
    def __init__(
        self,
        templates_directory: Path | None = None,
        max_match_score: float = _MAX_MATCH_SCORE,
        min_score_gap: float = _MIN_SCORE_GAP,
    ):
        directory = templates_directory or _image_directory()
        self.max_match_score = max_match_score
        self.min_score_gap = min_score_gap
        self.template_images = {}
        self.template_means = {}
        self.template_corner_means = {}
        for fruit in FRUIT_TYPES:
            with Image.open(directory / f"{fruit}.png") as image:
                tile = _trim_cell(image)
                self.template_corner_means[fruit] = _corner_means(tile)
                self.template_images[fruit] = tile.resize(
                    _FEATURE_SIZE, Image.Resampling.BICUBIC
                )
                self.template_means[fruit] = ImageStat.Stat(
                    tile.convert("RGB")
                ).mean

    def scan(
        self,
        image: Image.Image,
        previous_bounds: tuple[int, int, int, int] | None = None,
    ) -> tuple[list[str | None], tuple[int, int, int, int] | None]:
        if previous_bounds is not None:
            x, y, width, height = previous_bounds
            margin_x = max(80, round(width * 0.2))
            margin_y = max(80, round(height * 0.2))
            left = max(0, x - margin_x)
            top = max(0, y - margin_y)
            right = min(image.width, x + width + margin_x)
            bottom = min(image.height, y + height + margin_y)
            if (
                right - left >= GRID_COLUMNS * 20
                and bottom - top >= GRID_ROWS * 20
            ):
                detections, bounds = self._scan_region(
                    image.crop((left, top, right, bottom)),
                    allow_direct=False,
                    preferred_bounds=(margin_x, margin_y, width, height),
                )
                if bounds is not None:
                    bounds = (
                        bounds[0] + left,
                        bounds[1] + top,
                        bounds[2],
                        bounds[3],
                    )
                    return detections, bounds
        return self._scan_region(image)

    def _scan_region(
        self,
        image: Image.Image,
        allow_direct: bool = True,
        preferred_bounds: tuple[int, int, int, int] | None = None,
    ) -> tuple[list[str | None], tuple[int, int, int, int] | None]:
        if image.width < GRID_COLUMNS * 20 or image.height < GRID_ROWS * 20:
            return [None] * (GRID_COLUMNS * GRID_ROWS), None

        direct = self.detect(image)
        ratio = image.width / image.height
        if allow_direct and (
            1.25 <= ratio <= 1.45
            and (
                self._grid_color_score(image) <= _GRID_COLOR_THRESHOLD
                or (
                    image.width <= 1000
                    and image.height <= 760
                    and ImageStat.Stat(ImageOps.grayscale(image)).mean[0] < 45
                )
            )
        ):
            return direct, (0, 0, image.width, image.height)

        search_size = (480, 360) if allow_direct else (240, 180)
        bounds = self._locate_colored_grid(
            image, search_size, preferred_bounds
        )
        if bounds is None:
            bounds = self._locate_dark_grid(image, search_size)
        if bounds is None:
            return [None] * (GRID_COLUMNS * GRID_ROWS), None
        x, y, width, height = bounds
        return self.detect(image.crop((x, y, x + width, y + height))), bounds

    def detect(self, image: Image.Image) -> list[str | None]:
        if image.width < GRID_COLUMNS * 20 or image.height < GRID_ROWS * 20:
            return [None] * (GRID_COLUMNS * GRID_ROWS)

        detections = []
        for row in range(GRID_ROWS):
            for column in range(GRID_COLUMNS):
                cell = _cell_image(image, row, column)
                color_fruit = self._color_match(cell)
                detections.append(color_fruit or self._visual_match(cell))
        return detections

    def _detect_visual(self, image: Image.Image) -> list[str | None]:
        if image.width < GRID_COLUMNS * 20 or image.height < GRID_ROWS * 20:
            return [None] * (GRID_COLUMNS * GRID_ROWS)

        detections = []
        for row in range(GRID_ROWS):
            for column in range(GRID_COLUMNS):
                detections.append(self._visual_match(_cell_image(
                    image, row, column
                )))
        return detections

    def _color_match(self, cell: Image.Image) -> str | None:
        corner_means = _corner_means(cell)
        scores = sorted(
            (
                self._corner_color_score(corner_means, template_means),
                fruit,
            )
            for fruit, template_means in self.template_corner_means.items()
        )
        best_score, best_fruit = scores[0]
        if (
            best_score <= _FRUIT_COLOR_LIMIT
            and scores[1][0] - best_score >= _FRUIT_COLOR_GAP
            and sum(
                error <= _FRUIT_CORNER_LIMIT
                for error in self._corner_errors(
                    corner_means, self.template_corner_means[best_fruit]
                )
            ) >= 3
        ):
            return best_fruit
        return None

    @staticmethod
    def _corner_errors(first, second) -> list[float]:
        return [
            sum((value - reference) ** 2 for value, reference in zip(
                first_corner, second_corner
            )) ** 0.5
            for first_corner, second_corner in zip(first, second)
        ]

    @classmethod
    def _corner_color_score(cls, first, second) -> float:
        return sum(sorted(cls._corner_errors(first, second))[:3]) / 3

    def _visual_match(self, cell: Image.Image) -> str | None:
        resized = cell.convert("RGB").resize(
            _FEATURE_SIZE, Image.Resampling.BICUBIC
        )
        scores = sorted(
            (
                self._image_score(resized, template),
                fruit,
            )
            for fruit, template in self.template_images.items()
        )
        best_score, best_fruit = scores[0]
        second_score = scores[1][0]
        if (
            best_score <= self.max_match_score
            and second_score - best_score >= self.min_score_gap
            and self._corner_color_score(
                _corner_means(cell),
                self.template_corner_means[best_fruit],
            ) <= _FRUIT_CORNER_LIMIT
        ):
            return best_fruit
        return None

    @staticmethod
    def _image_score(first: Image.Image, second: Image.Image) -> float:
        rms = ImageStat.Stat(ImageChops.difference(first, second)).rms
        return sum(channel ** 2 for channel in rms) / len(rms)

    def _grid_color_score(self, image: Image.Image) -> float:
        errors = []
        for row in range(GRID_ROWS):
            for column in range(GRID_COLUMNS):
                mean = ImageStat.Stat(
                    _cell_image(image, row, column)
                ).mean
                errors.append(min(
                    sum((value - reference) ** 2 for value, reference in zip(
                        mean, template_mean
                    )) ** 0.5
                    for template_mean in self.template_means.values()
                ))
        return sum(errors) / len(errors)

    def _locate_colored_grid(
        self,
        image: Image.Image,
        search_size=(480, 360),
        preferred_bounds: tuple[int, int, int, int] | None = None,
    ) -> tuple[int, int, int, int] | None:
        search_image = image.copy()
        search_image.thumbnail(search_size, Image.Resampling.BOX)
        integrals = _color_integrals(search_image)
        scale_x = image.width / search_image.width
        scale_y = image.height / search_image.height
        search_width, search_height = search_image.size
        candidates = []

        def distance_from_preferred(box, search_coordinates=False):
            if preferred_bounds is None:
                return 0.0
            x, y, width, height = box
            if search_coordinates:
                x, width = x * scale_x, width * scale_x
                y, height = y * scale_y, height * scale_y
            expected_x, expected_y, expected_width, expected_height = (
                preferred_bounds
            )
            return (
                abs(x + width / 2 - expected_x - expected_width / 2)
                / max(1, expected_width)
                + abs(y + height / 2 - expected_y - expected_height / 2)
                / max(1, expected_height)
            )

        def remember(score, box):
            if score > _GRID_COLOR_THRESHOLD:
                return
            for existing_score, existing_box in candidates:
                if (
                    abs(box[0] - existing_box[0]) <= 6
                    and abs(box[1] - existing_box[1]) <= 6
                    and abs(box[2] - existing_box[2]) <= 8
                    and abs(box[3] - existing_box[3]) <= 8
                ):
                    if score < existing_score:
                        candidates.remove((existing_score, existing_box))
                        break
                    return
            candidates.append((score, box))
            candidates.sort(key=lambda candidate: (
                candidate[0],
                distance_from_preferred(candidate[1], search_coordinates=True),
            ))
            del candidates[8:]

        if preferred_bounds is None:
            candidate_heights = (
                round(search_height * fraction / 100)
                for fraction in range(40, 91, 2)
            )
        else:
            expected_height = round(preferred_bounds[3] / scale_y)
            height_step = max(2, round(expected_height * 0.025))
            first_height = max(20, round(expected_height * 0.85))
            last_height = min(
                search_height, round(expected_height * 1.15)
            )
            candidate_heights = range(
                first_height, last_height + 1, height_step
            )

        for height in candidate_heights:
            width = round(height * GRID_COLUMNS / GRID_ROWS)
            if width > search_width or height > search_height:
                continue
            for y in range(0, search_height - height + 1, 12):
                for x in range(0, search_width - width + 1, 12):
                    box = (x, y, width, height)
                    score = _integral_grid_color_score(
                        integrals, box, self.template_means.values()
                    )
                    remember(score, box)

        refined = []
        for _, coarse_box in candidates[:8]:
            x, y, width, height = coarse_box
            local_refined = []
            refine_radius = 4 if preferred_bounds is not None else 10
            for height_delta in range(-refine_radius, refine_radius + 1, 2):
                candidate_height = height + height_delta
                candidate_width = round(
                    candidate_height * GRID_COLUMNS / GRID_ROWS
                )
                position_radius = 4 if preferred_bounds is not None else 8
                for y_delta in range(
                    -position_radius, position_radius + 1, 2
                ):
                    candidate_y = y + y_delta
                    if candidate_y < 0 or candidate_y + candidate_height > search_height:
                        continue
                    for x_delta in range(
                        -position_radius, position_radius + 1, 2
                    ):
                        candidate_x = x + x_delta
                        if candidate_x < 0 or candidate_x + candidate_width > search_width:
                            continue
                        box = (
                            candidate_x,
                            candidate_y,
                            candidate_width,
                            candidate_height,
                        )
                        score = _integral_grid_color_score(
                            integrals, box, self.template_means.values()
                        )
                        if score <= _GRID_COLOR_THRESHOLD:
                            local_refined.append((
                                score,
                                (
                                    round(candidate_x * scale_x),
                                    round(candidate_y * scale_y),
                                    round(candidate_width * scale_x),
                                    round(candidate_height * scale_y),
                                ),
                            ))
            local_refined.sort(key=lambda candidate: candidate[0])
            refined.extend(local_refined[:2])

        best_bounds = None
        best_count = 0
        tested = set()
        scored_candidates = []
        for score, bounds in refined:
            if bounds in tested:
                continue
            tested.add(bounds)
            x, y, width, height = bounds
            detections = self._detect_visual(
                image.crop((x, y, x + width, y + height))
            )
            count = sum(fruit is not None for fruit in detections)
            distance = distance_from_preferred(bounds)
            scored_candidates.append((count, distance, score, bounds))
            if (
                preferred_bounds is None
                and count == GRID_COLUMNS * GRID_ROWS
            ):
                break

        if scored_candidates:
            max_count = max(candidate[0] for candidate in scored_candidates)
            nearby_candidates = [
                candidate for candidate in scored_candidates
                if (
                    preferred_bounds is not None
                    and candidate[1] <= 0.3
                    and candidate[0] >= max_count - 2
                )
            ]
            if nearby_candidates:
                best_nearby_score = min(
                    candidate[2] for candidate in nearby_candidates
                )
                comparable_candidates = [
                    candidate for candidate in nearby_candidates
                    if candidate[2] <= best_nearby_score + 0.5
                ]
                best_count, best_distance, best_score, best_bounds = min(
                    comparable_candidates,
                    key=lambda candidate: (
                        candidate[1], -candidate[0], candidate[2]
                    ),
                )
            else:
                best_count, best_distance, best_score, best_bounds = min(
                    scored_candidates,
                    key=lambda candidate: (
                        -candidate[0], candidate[1], candidate[2]
                    ),
                )
        return best_bounds if best_count >= 4 else None

    @staticmethod
    def _locate_dark_grid(
        image: Image.Image, search_size=(480, 360)
    ) -> tuple[int, int, int, int] | None:
        search_image = ImageOps.grayscale(image)
        search_image.thumbnail(search_size, Image.Resampling.BOX)
        pixels = search_image.load()
        width, height = search_image.size
        values = search_image.tobytes()
        visited = bytearray(width * height)
        best_box = None
        best_size = 0
        for start, value in enumerate(values):
            if value >= 50 or visited[start]:
                continue
            visited[start] = 1
            pending = [start]
            component_size = 0
            left = width
            top = height
            right = 0
            bottom = 0
            while pending:
                index = pending.pop()
                y, x = divmod(index, width)
                component_size += 1
                left = min(left, x)
                top = min(top, y)
                right = max(right, x + 1)
                bottom = max(bottom, y + 1)
                neighbors = (
                    index - 1 if x > 0 else -1,
                    index + 1 if x + 1 < width else -1,
                    index - width if y > 0 else -1,
                    index + width if y + 1 < height else -1,
                )
                for neighbor in neighbors:
                    if neighbor >= 0 and not visited[neighbor] and values[neighbor] < 50:
                        visited[neighbor] = 1
                        pending.append(neighbor)
            box_width = right - left
            box_height = bottom - top
            aspect_ratio = box_width / box_height
            if (
                aspect_ratio < 1.2
                or aspect_ratio > 1.5
                or box_width < width * 0.2
                or box_height < height * 0.2
                or component_size < width * height * 0.08
            ):
                continue
            if component_size > best_size:
                best_size = component_size
                best_box = (left, top, box_width, box_height)

        if best_box is None:
            return None
        scale_x = image.width / width
        scale_y = image.height / height
        x, y, grid_width, grid_height = best_box
        if grid_width / grid_height > 1.36:
            grid_height = round(grid_height * 0.95)
            grid_width = round(grid_height * GRID_COLUMNS / GRID_ROWS)
        return (
            round(x * scale_x),
            round(y * scale_y),
            round(grid_width * scale_x),
            round(grid_height * scale_y),
        )

class FoxyMemoryTracker:
    def __init__(self, confirmation_scans: int = 1):
        self.confirmation_scans = confirmation_scans
        self.marks: dict[int, set[str]] = {}
        self.latest: dict[int, str] = {}
        self.pending: dict[int, tuple[str, int]] = {}
        self.suppressed: dict[int, str] = {}

    def observe(self, detections: list[str | None]) -> bool:
        expected_cells = GRID_COLUMNS * GRID_ROWS
        if len(detections) != expected_cells:
            raise ValueError(f"Expected {expected_cells} fruit detections")

        changed = False
        next_pending = {}
        for cell, fruit in enumerate(detections):
            if fruit is None:
                self.suppressed.pop(cell, None)
                continue
            if cell in self.marks:
                continue
            if self.suppressed.get(cell) == fruit:
                continue
            previous = self.pending.get(cell)
            count = previous[1] + 1 if previous and previous[0] == fruit else 1
            if count >= self.confirmation_scans:
                cell_marks = self.marks.setdefault(cell, set())
                if fruit not in cell_marks:
                    cell_marks.add(fruit)
                    changed = True
                if self.latest.get(cell) != fruit:
                    self.latest[cell] = fruit
                    changed = True
                self.suppressed[cell] = fruit
            else:
                next_pending[cell] = (fruit, count)
        self.pending = next_pending
        return changed

    def reset(self) -> None:
        self.marks.clear()
        self.latest.clear()
        self.pending.clear()
        self.suppressed.clear()
