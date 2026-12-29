from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import threading
from typing import Callable

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012


class HotkeyManager:
    """Global Windows hotkeys using zero-CPU native RegisterHotKey with pynput fallback."""

    def __init__(
        self,
        on_toggle_power: Callable[[], None],
        on_toggle_ambilight: Callable[[], None],
        on_toggle_audio: Callable[[], None],
    ) -> None:
        self._on_toggle_power = on_toggle_power
        self._on_toggle_ambilight = on_toggle_ambilight
        self._on_toggle_audio = on_toggle_audio

        self._bindings: dict[int, tuple[int, int, Callable[[], None]]] = {
            1: (MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("L"), on_toggle_power),
            2: (MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("A"), on_toggle_ambilight),
            3: (MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("M"), on_toggle_audio),
        }
        self._pynput_callbacks = {
            "<ctrl>+<alt>+l": on_toggle_power,
            "<ctrl>+<alt>+a": on_toggle_ambilight,
            "<ctrl>+<alt>+m": on_toggle_audio,
        }

        self._backend: str = "none"
        self._thread: threading.Thread | None = None
        self._thread_id: int = 0
        self._ready = threading.Event()
        self._win32_ok: bool = False
        self._listener = None

    @property
    def backend_name(self) -> str:
        return self._backend

    def start(self) -> bool:
        self.stop()
        if os.name == "nt":
            if self._start_win32():
                self._backend = "win32"
                return True
        if self._start_pynput():
            self._backend = "pynput"
            return True
        self._backend = "none"
        return False

    def _start_win32(self) -> bool:
        self._ready.clear()
        self._win32_ok = False
        self._thread_id = 0
        self._thread = threading.Thread(target=self._run_win32_loop, name="HotkeyWin32", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=1.5)
        if not self._win32_ok:
            if self._thread is not None:
                self._thread.join(timeout=0.5)
                self._thread = None
            return False
        return True

    def _run_win32_loop(self) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        user32.RegisterHotKey.restype = wintypes.BOOL
        user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.UnregisterHotKey.restype = wintypes.BOOL
        user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
        user32.PeekMessageW.restype = wintypes.BOOL
        user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
        user32.GetMessageW.restype = wintypes.BOOL
        kernel32.GetCurrentThreadId.argtypes = []
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD

        # Force creation of this thread's message queue before signaling ready
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        self._thread_id = int(kernel32.GetCurrentThreadId())

        registered: list[int] = []
        all_ok = True
        for hk_id, (mods, vk, _cb) in self._bindings.items():
            if user32.RegisterHotKey(None, hk_id, mods, vk):
                registered.append(hk_id)
            else:
                all_ok = False
                break

        if not all_ok:
            for hk_id in registered:
                user32.UnregisterHotKey(None, hk_id)
            self._win32_ok = False
            self._ready.set()
            return

        self._win32_ok = True
        self._ready.set()

        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY:
                    entry = self._bindings.get(int(msg.wParam))
                    if entry is not None:
                        try:
                            entry[2]()
                        except Exception:
                            pass
        finally:
            for hk_id in registered:
                try:
                    user32.UnregisterHotKey(None, hk_id)
                except Exception:
                    pass

    def _start_pynput(self) -> bool:
        try:
            from pynput import keyboard

            self._listener = keyboard.GlobalHotKeys(self._pynput_callbacks)
            self._listener.daemon = True
            self._listener.start()
            return True
        except Exception:
            self._listener = None
            return False

    def stop(self) -> None:
        if self._thread is not None:
            if os.name == "nt" and self._thread_id:
                try:
                    user32 = ctypes.WinDLL("user32", use_last_error=True)
                    user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
                    user32.PostThreadMessageW.restype = wintypes.BOOL
                    user32.PostThreadMessageW(wintypes.DWORD(self._thread_id), WM_QUIT, 0, 0)
                except Exception:
                    pass
            self._thread.join(timeout=0.6)
            self._thread = None
            self._thread_id = 0

        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None
        self._backend = "none"
