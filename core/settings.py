import json
from pathlib import Path
from typing import Any
from core.paths import data_dir


DEFAULTS = {
    "capture_hotkey": "F6",
    "toggle_overlay_hotkey": "F8",
    "main_window_hotkey": "F9",
    "ocr_languages": ["pt", "en", "es"],
    "minimum_similarity": 85.0,
    "ambiguous_gap": 2.0,
    "overlay_opacity": 255,
    "overlay_color": "#00D4FF",
    "overlay_width": 3,
    "result_position": "bottom-right",
    "result_duration": 5,
    "result_keep_open": False,
    "result_opacity": 235,
    "result_font_size": 18,
    "auto_update": True,
    "update_interval_hours": 24,
    "save_captures": False,
    "overlay": {
        "x": 300, "y": 300, "width": 700, "height": 180,
        "monitor": 0, "mode": "edit"
    },
    "memory_overlay": {
        "x": 300, "y": 300, "width": 760, "height": 570,
        "monitor": 0, "mode": "edit"
    },
    "app_mode": "quiz",
}


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = path or (data_dir() / "settings.json")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = json.loads(json.dumps(DEFAULTS))
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                with self.path.open("r", encoding="utf-8") as handle:
                    loaded = json.load(handle)
                if isinstance(loaded, dict):
                    self.data = self._merge(DEFAULTS, loaded)
            except (OSError, json.JSONDecodeError):
                pass

    @classmethod
    def _merge(cls, defaults: dict, loaded: dict) -> dict:
        result = dict(defaults)
        for key, value in loaded.items():
            if isinstance(value, dict) and isinstance(result.get(key), dict):
                result[key] = cls._merge(result[key], value)
            else:
                result[key] = value
        return result

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.data[key] = value
        self.save()

    def save(self) -> None:
        with self.path.open("w", encoding="utf-8") as handle:
            json.dump(self.data, handle, ensure_ascii=False, indent=2)
