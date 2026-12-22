import threading
from typing import Callable

import keyboard


class HotkeyManager:
    def __init__(self):
        self._registrations = []
        self._lock = threading.Lock()

    def register(self, combination: str, callback: Callable[[], None]) -> bool:
        try:
            handle = keyboard.add_hotkey(combination, callback, suppress=False)
            with self._lock:
                self._registrations.append((combination, handle))
            return True
        except (ValueError, RuntimeError):
            return False

    def unregister_all(self) -> None:
        with self._lock:
            for combination, _ in self._registrations:
                try:
                    keyboard.remove_hotkey(combination)
                except (KeyError, ValueError):
                    pass
            self._registrations.clear()
