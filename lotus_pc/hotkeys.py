from __future__ import annotations

from typing import Callable

from pynput import keyboard


class HotkeyManager:
    """Global Windows hotkeys without requiring Administrator privileges."""

    def __init__(
        self,
        on_toggle_power: Callable[[], None],
        on_toggle_ambilight: Callable[[], None],
        on_toggle_audio: Callable[[], None],
    ) -> None:
        self._callbacks = {
            "<ctrl>+<alt>+l": on_toggle_power,
            "<ctrl>+<alt>+a": on_toggle_ambilight,
            "<ctrl>+<alt>+m": on_toggle_audio,
        }
        self._listener: keyboard.GlobalHotKeys | None = None

    def start(self) -> bool:
        try:
            self._listener = keyboard.GlobalHotKeys(self._callbacks)
            self._listener.daemon = True
            self._listener.start()
            return True
        except Exception:
            self._listener = None
            return False

    def stop(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None
