from __future__ import annotations

from collections import deque
import colorsys
import ctypes
from ctypes import wintypes
import os
import threading
import time
from typing import Callable

import numpy as np
import pyaudiowpatch as pyaudio

try:
    import proctap
except Exception:
    proctap = None  # type: ignore[assignment]

AUDIO_MODES: dict[str, str] = {
    "kick_flash": "Ударный бит (Рекомендуется)",
    "beat_color": "Смена цвета на бит",
    "bass_pulse": "Плавный бас",
    "spectrum": "Спектр RGB (Бас / Средние / Верха)",
    "club_strobe": "Клубный драйв (Кик + Хай-хэт)",
}

_EXCLUDED_EXES = {
    "explorer.exe",
    "textinputhost.exe",
    "searchhost.exe",
    "shellexperiencehost.exe",
    "startmenuexperiencehost.exe",
    "systemsettings.exe",
    "lockapp.exe",
    "nvidia overlay.exe",
}


def has_process_capture() -> bool:
    return proctap is not None


def _build_process_map() -> tuple[dict[int, int], dict[int, str]]:
    """Map pid -> parent_pid and pid -> exe_name using CreateToolhelp32Snapshot."""
    TH32CS_SNAPPROCESS = 0x00000002

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    parents: dict[int, int] = {}
    names: dict[int, str] = {}
    kernel32 = ctypes.windll.kernel32
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap == wintypes.HANDLE(-1).value:
        return parents, names
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        if kernel32.Process32FirstW(snap, ctypes.byref(entry)):
            while True:
                pid = int(entry.th32ProcessID)
                parents[pid] = int(entry.th32ParentProcessID)
                names[pid] = str(entry.szExeFile)
                if not kernel32.Process32NextW(snap, ctypes.byref(entry)):
                    break
    finally:
        kernel32.CloseHandle(snap)
    return parents, names


def _resolve_root_same_exe_pid(pid: int, parents: dict[int, int], names: dict[int, str]) -> int:
    """Walk up parent PIDs while executable name matches (captures Chrome/Electron audio child tree)."""
    target_exe = (names.get(pid) or "").lower()
    if not target_exe:
        return pid
    cur = pid
    seen = {cur}
    while True:
        parent = parents.get(cur, 0)
        if not parent or parent in seen:
            break
        if (names.get(parent) or "").lower() != target_exe:
            break
        seen.add(parent)
        cur = parent
    return cur


def list_audio_windows() -> list[dict]:
    """List visible desktop application windows with their root process PIDs for per-app audio capture."""
    if os.name != "nt":
        return []

    own_pid = os.getpid()
    parents, names = _build_process_map()
    user32 = ctypes.windll.user32

    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    found_by_root: dict[int, dict] = {}

    def _callback(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        if not title:
            return True

        pid_val = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid_val))
        pid = int(pid_val.value)
        if not pid or pid == own_pid:
            return True

        exe = names.get(pid, "")
        exe_lower = exe.lower()
        if exe_lower == "applicationframehost.exe":
            # UWP / Microsoft Store apps live in a child HWND with the real app PID
            real_pid_box = [0]

            def _child_cb(child_hwnd: int, _clparam: int) -> bool:
                cpid = wintypes.DWORD(0)
                user32.GetWindowThreadProcessId(child_hwnd, ctypes.byref(cpid))
                cval = int(cpid.value)
                if cval and cval != pid:
                    real_pid_box[0] = cval
                    return False
                return True

            try:
                user32.EnumChildWindows(hwnd, WNDENUMPROC(_child_cb), 0)
            except Exception:
                pass
            if not real_pid_box[0]:
                return True
            pid = real_pid_box[0]
            exe = names.get(pid, "")
            exe_lower = exe.lower()

        if not exe or exe_lower in _EXCLUDED_EXES or exe_lower == "lotuslampx.exe":
            return True

        root_pid = _resolve_root_same_exe_pid(pid, parents, names)
        if root_pid == own_pid:
            return True

        short_title = title if len(title) <= 38 else title[:37] + "…"
        app_stem = exe[:-4] if exe_lower.endswith(".exe") else exe
        if app_stem.lower() in short_title.lower():
            label = short_title
        else:
            label = f"{app_stem} — {short_title}"

        if root_pid not in found_by_root:
            found_by_root[root_pid] = {
                "pid": root_pid,
                "exe": exe,
                "title": title,
                "label": label,
            }
        return True

    try:
        user32.EnumWindows(WNDENUMPROC(_callback), 0)
    except Exception:
        return []

    result = list(found_by_root.values())
    result.sort(key=lambda item: item["label"].lower())
    return result


def get_default_loopback_name() -> str | None:
    p = pyaudio.PyAudio()
    try:
        dev = p.get_default_wasapi_loopback()
        return str(dev.get("name", ""))
    except Exception:
        return None
    finally:
        p.terminate()


def list_loopback_devices() -> list[dict]:
    """Return all available Windows WASAPI loopback output devices."""
    devices: list[dict] = []
    p = pyaudio.PyAudio()
    try:
        default_idx = -1
        try:
            default_dev = p.get_default_wasapi_loopback()
            default_idx = int(default_dev.get("index", -1))
        except Exception:
            pass

        for idx in range(p.get_device_count()):
            info = p.get_device_info_by_index(idx)
            if info.get("isLoopbackDevice"):
                devices.append({
                    "index": int(info["index"]),
                    "name": str(info.get("name", f"Loopback {idx}")),
                    "is_default": int(info["index"]) == default_idx,
                })
    except Exception:
        pass
    finally:
        p.terminate()
    return devices


class AudioDSP:
    """High-resolution sliding-FFT audio analyzer with spectral-flux beat detection."""

    FFT_SIZE = 2048

    def __init__(
        self,
        sample_rate: int = 48000,
        chunk: int = 512,
        mode: str = "kick_flash",
        sensitivity: float = 1.6,
        reactivity: float = 0.65,
        brightness: float = 1.0,
        fixed_brightness: bool = False,
    ) -> None:
        self.sample_rate = max(8000, int(sample_rate))
        self.chunk = max(256, int(chunk))
        self.mode = mode if mode in AUDIO_MODES else "kick_flash"
        self.sensitivity = max(0.3, min(4.0, float(sensitivity)))
        self.reactivity = max(0.2, min(1.0, float(reactivity)))
        self.brightness = max(0.1, min(1.0, float(brightness)))
        self.fixed_brightness = bool(fixed_brightness)

        self._ring = np.zeros(self.FFT_SIZE, dtype=np.float32)
        self._window = np.hanning(self.FFT_SIZE).astype(np.float32)
        freqs = np.fft.rfftfreq(self.FFT_SIZE, d=1.0 / self.sample_rate)

        self._sub_mask = (freqs >= 30.0) & (freqs < 115.0)
        self._bass_mask = (freqs >= 115.0) & (freqs < 300.0)
        self._mid_mask = (freqs >= 300.0) & (freqs < 2200.0)
        self._treble_mask = (freqs >= 2200.0) & (freqs <= 12000.0)

        # Per-band AGC peaks
        self._peak_sub = 0.005
        self._peak_mid = 0.004
        self._peak_treble = 0.003

        # Beat detector state
        self._prev_sub = 0.0
        self._prev_treble = 0.0
        self._flux_hist: deque[float] = deque(maxlen=30)
        self._last_beat_ts = -10.0
        self._beat_flash = 0.0
        self._hat_flash = 0.0

        # Color state
        self._hue = 0.0
        self._beat_hue = 0.02
        self._smooth_rgb = np.zeros(3, dtype=np.float32)

    def update_params(
        self,
        mode: str | None = None,
        sensitivity: float | None = None,
        reactivity: float | None = None,
        brightness: float | None = None,
        fixed_brightness: bool | None = None,
    ) -> None:
        if mode is not None and mode in AUDIO_MODES:
            self.mode = mode
        if sensitivity is not None:
            self.sensitivity = max(0.3, min(4.0, float(sensitivity)))
        if reactivity is not None:
            self.reactivity = max(0.2, min(1.0, float(reactivity)))
        if brightness is not None:
            self.brightness = max(0.1, min(1.0, float(brightness)))
        if fixed_brightness is not None:
            self.fixed_brightness = bool(fixed_brightness)

    @staticmethod
    def _band_rms(mag: np.ndarray, mask: np.ndarray) -> float:
        if not mask.any():
            return 0.0
        vals = mag[mask]
        return float(np.sqrt(np.mean(vals * vals)))

    def process_chunk(
        self,
        samples: np.ndarray,
        now: float | None = None,
    ) -> tuple[tuple[int, int, int], float, tuple[float, float, float], bool]:
        """Process one mono float32 chunk; returns ((r, g, b), level, (bass, mid, treble), is_beat)."""
        if now is None:
            now = time.monotonic()

        n = len(samples)
        if n >= self.FFT_SIZE:
            self._ring[:] = samples[-self.FFT_SIZE:]
        elif n > 0:
            self._ring[:-n] = self._ring[n:]
            self._ring[-n:] = samples

        rms = float(np.sqrt(np.mean(samples * samples))) if n > 0 else 0.0
        mag = np.abs(np.fft.rfft(self._ring * self._window)) / (self.FFT_SIZE * 0.25)

        sub_e = self._band_rms(mag, self._sub_mask)
        bass_e = self._band_rms(mag, self._bass_mask)
        mid_e = self._band_rms(mag, self._mid_mask)
        treble_e = self._band_rms(mag, self._treble_mask)

        kick_e = sub_e * 0.8 + bass_e * 0.2

        # Per-band adaptive AGC (fast attack, gentle release)
        decay_agc = 0.988 ** (self.chunk / 512.0)
        self._peak_sub = max(0.002, self._peak_sub * decay_agc, kick_e)
        self._peak_mid = max(0.0018, self._peak_mid * decay_agc, mid_e)
        self._peak_treble = max(0.0015, self._peak_treble * decay_agc, treble_e)

        sens = self.sensitivity
        react = self.reactivity

        kick_norm = kick_e / self._peak_sub
        mid_norm = mid_e / self._peak_mid
        treble_norm = treble_e / self._peak_treble

        n_bass = float(np.clip(kick_norm * sens * 0.72, 0.0, 1.0))
        n_mid = float(np.clip(mid_norm * sens * 0.72, 0.0, 1.0))
        n_treble = float(np.clip(treble_norm * sens * 0.72, 0.0, 1.0))

        # Spectral flux onset detector on AGC-normalized sub-bass/kick
        flux = max(0.0, kick_norm - self._prev_sub)
        self._prev_sub = kick_norm
        self._flux_hist.append(flux)

        is_beat = False
        sens_factor = max(0.55, min(1.35, 1.45 - 0.30 * sens))
        if len(self._flux_hist) >= 6:
            arr = np.fromiter(self._flux_hist, dtype=np.float32)
            thresh = float(arr.mean() + (1.45 - 0.35 * react) * sens_factor * arr.std())
        else:
            thresh = 0.08

        if (
            rms >= 0.0018
            and flux > max(thresh, 0.045)
            and kick_norm > 0.35
            and (now - self._last_beat_ts) >= 0.14
        ):
            is_beat = True
            self._last_beat_ts = now
            self._beat_flash = 1.0
            self._beat_hue = (self._beat_hue + 0.31) % 1.0

        # Hi-hat / snare transient for club_strobe
        t_flux = max(0.0, treble_norm - self._prev_treble)
        self._prev_treble = treble_norm
        hat_triggered = (
            rms >= 0.0018
            and t_flux > max(0.12, 0.24 - 0.08 * react)
            and treble_norm > 0.38
        )
        if hat_triggered:
            self._hat_flash = 1.0

        step_scale = self.chunk / 512.0
        if not is_beat:
            flash_decay = (0.93 - 0.15 * react) ** step_scale
            self._beat_flash *= flash_decay
        if not hat_triggered:
            self._hat_flash *= (0.86 - 0.12 * react) ** step_scale

        level = float(np.clip(max(n_bass, n_mid * 0.85, n_treble * 0.75), 0.0, 1.0))

        br = self.brightness
        fixed = self.fixed_brightness

        # Silence gate
        if rms < 0.0015:
            self._beat_flash *= 0.6
            self._hat_flash *= 0.6
            n_bass = n_mid = n_treble = level = 0.0
            if fixed:
                idle_hue = self._beat_hue if self.mode in ("beat_color", "club_strobe") else self._hue
                r, g, b = colorsys.hsv_to_rgb(idle_hue, 1.0, br)
                target = np.array([r * 255.0, g * 255.0, b * 255.0], dtype=np.float32)
            else:
                target = np.zeros(3, dtype=np.float32)
        else:
            gamma = 1.7 + 0.7 * react
            mode = self.mode

            if mode == "kick_flash":
                self._hue = (self._hue + 0.0015 + (0.045 if is_beat else 0.0)) % 1.0
                val = br if fixed else float(np.clip(max(self._beat_flash, n_bass * 0.65) ** gamma, 0.0, 1.0)) * br
                r, g, b = colorsys.hsv_to_rgb(self._hue, 1.0, val)
                target = np.array([r * 255.0, g * 255.0, b * 255.0], dtype=np.float32)

            elif mode == "beat_color":
                val = br if fixed else float(np.clip(max(self._beat_flash, 0.18 + n_bass * 0.75) ** (gamma * 0.85), 0.0, 1.0)) * br
                r, g, b = colorsys.hsv_to_rgb(self._beat_hue, 1.0, val)
                target = np.array([r * 255.0, g * 255.0, b * 255.0], dtype=np.float32)

            elif mode == "bass_pulse":
                self._hue = (self._hue + 0.002 + n_mid * 0.004) % 1.0
                val = br if fixed else float(np.clip(max(n_bass * 0.92, self._beat_flash * 0.95) ** gamma, 0.0, 1.0)) * br
                r, g, b = colorsys.hsv_to_rgb(self._hue, 1.0, val)
                target = np.array([r * 255.0, g * 255.0, b * 255.0], dtype=np.float32)

            elif mode == "spectrum":
                rv = (n_bass ** gamma) * 255.0
                gv = (n_mid ** gamma) * 255.0
                bv = (n_treble ** gamma) * 255.0
                floor_w = min(rv, gv, bv) * 0.55
                target = np.array([rv - floor_w, gv - floor_w, bv - floor_w], dtype=np.float32)
                if fixed:
                    peak = float(target.max())
                    if peak > 1.0:
                        target = target * ((255.0 * br) / peak)
                    else:
                        r, g, b = colorsys.hsv_to_rgb(self._hue, 1.0, br)
                        target = np.array([r * 255.0, g * 255.0, b * 255.0], dtype=np.float32)
                else:
                    target = target * br

            else:  # club_strobe
                if self._hat_flash > 0.65 and self._beat_flash < 0.45:
                    val = br if fixed else float(np.clip(self._hat_flash ** 1.6, 0.0, 1.0)) * br
                    target = np.array([150.0 * val, 235.0 * val, 255.0 * val], dtype=np.float32)
                else:
                    val = br if fixed else float(np.clip(max(self._beat_flash, n_bass * 0.5) ** (gamma * 1.05), 0.0, 1.0)) * br
                    r, g, b = colorsys.hsv_to_rgb(self._beat_hue, 1.0, val)
                    target = np.array([r * 255.0, g * 255.0, b * 255.0], dtype=np.float32)

        rising = target.max() > self._smooth_rgb.max()
        if is_beat or (self.mode == "club_strobe" and hat_triggered):
            attack_alpha = 0.96
        elif rising:
            attack_alpha = 0.85
        else:
            attack_alpha = 0.18 + 0.35 * react
        self._smooth_rgb = self._smooth_rgb * (1.0 - attack_alpha) + target * attack_alpha

        if fixed:
            # Keep constant brightness even while blending between two opposite hues
            cur_max = float(self._smooth_rgb.max())
            if cur_max > 1.0:
                self._smooth_rgb = self._smooth_rgb * ((255.0 * br) / cur_max)
            else:
                self._smooth_rgb = target.copy()

        rgb_out = (
            int(np.clip(self._smooth_rgb[0], 0, 255)),
            int(np.clip(self._smooth_rgb[1], 0, 255)),
            int(np.clip(self._smooth_rgb[2], 0, 255)),
        )
        return rgb_out, level, (n_bass, n_mid, n_treble), is_beat


class AudioSyncWorker(threading.Thread):
    """Captures either a single Windows app (WASAPI Process Loopback) or system loopback audio."""

    TARGET_FPS = 25.0

    def __init__(
        self,
        on_color: Callable[[int, int, int], None],
        on_level: Callable[[float], None] | None = None,
        on_bands: Callable[[float, float, float, bool], None] | None = None,
        on_error: Callable[[str], None] | None = None,
        mode: str = "kick_flash",
        sensitivity: float = 1.6,
        reactivity: float = 0.65,
        brightness: float = 1.0,
        fixed_brightness: bool = False,
        device_index: int | None = None,
        target_pid: int | None = None,
    ) -> None:
        super().__init__(name="AudioSyncWorker", daemon=True)
        self._on_color = on_color
        self._on_level = on_level
        self._on_bands = on_bands
        self._on_error = on_error
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

        self._mode = mode if mode in AUDIO_MODES else "kick_flash"
        self._sensitivity = max(0.3, min(4.0, float(sensitivity)))
        self._reactivity = max(0.2, min(1.0, float(reactivity)))
        self._brightness = max(0.1, min(1.0, float(brightness)))
        self._fixed_brightness = bool(fixed_brightness)
        self._device_index = device_index
        self._target_pid = target_pid

    def update_settings(
        self,
        mode: str | None = None,
        sensitivity: float | None = None,
        reactivity: float | None = None,
        brightness: float | None = None,
        fixed_brightness: bool | None = None,
    ) -> None:
        with self._lock:
            if mode is not None and mode in AUDIO_MODES:
                self._mode = mode
            if sensitivity is not None:
                self._sensitivity = max(0.3, min(4.0, float(sensitivity)))
            if reactivity is not None:
                self._reactivity = max(0.2, min(1.0, float(reactivity)))
            if brightness is not None:
                self._brightness = max(0.1, min(1.0, float(brightness)))
            if fixed_brightness is not None:
                self._fixed_brightness = bool(fixed_brightness)

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        if self._target_pid is not None:
            self._run_process_loopback(self._target_pid)
        else:
            self._run_device_loopback()

    def _run_process_loopback(self, target_pid: int) -> None:
        if proctap is None:
            if self._on_error:
                self._on_error("Модуль захвата окна (proc-tap) не установлен.")
            return

        chunk_size = 512
        with self._lock:
            dsp = AudioDSP(
                sample_rate=48000,
                chunk=chunk_size,
                mode=self._mode,
                sensitivity=self._sensitivity,
                reactivity=self._reactivity,
                brightness=self._brightness,
                fixed_brightness=self._fixed_brightness,
            )

        pcm_lock = threading.Lock()
        pcm_queue: deque[np.ndarray] = deque(maxlen=64)

        def _on_data(pcm_bytes: bytes, _num_frames: int) -> None:
            if self._stop_event.is_set() or not pcm_bytes:
                return
            arr = np.frombuffer(pcm_bytes, dtype=np.float32)
            if arr.size >= 2:
                # ProcTap returns 48kHz stereo float32
                frames = arr.size // 2
                mono = arr[: frames * 2].reshape(frames, 2).mean(axis=1)
                with pcm_lock:
                    pcm_queue.append(mono)

        capture = None
        try:
            capture = proctap.ProcessAudioCapture(pid=int(target_pid), on_data=_on_data)
            capture.start()

            min_interval = 1.0 / self.TARGET_FPS
            last_emit_ts = 0.0
            last_audio_ts = time.monotonic()
            pending_beat = False
            peak_rgb = (0, 0, 0)
            peak_lum = -1
            peak_level = 0.0
            peak_bands = (0.0, 0.0, 0.0)
            remainder = np.empty(0, dtype=np.float32)
            silence_chunk = np.zeros(chunk_size, dtype=np.float32)

            while not self._stop_event.is_set():
                chunks_batch: list[np.ndarray] = []
                with pcm_lock:
                    while pcm_queue:
                        chunks_batch.append(pcm_queue.popleft())

                now = time.monotonic()
                if chunks_batch:
                    last_audio_ts = now
                    merged = np.concatenate([remainder, *chunks_batch]) if remainder.size else np.concatenate(chunks_batch)
                    offset = 0
                    total = merged.size
                    n_chunks = total // chunk_size
                    chunk_dt = chunk_size / 48000.0
                    seg_ts = now - max(0, n_chunks - 1) * chunk_dt
                    while offset + chunk_size <= total:
                        seg = merged[offset : offset + chunk_size]
                        offset += chunk_size
                        with self._lock:
                            dsp.update_params(
                                mode=self._mode,
                                sensitivity=self._sensitivity,
                                reactivity=self._reactivity,
                                brightness=self._brightness,
                                fixed_brightness=self._fixed_brightness,
                            )
                        rgb, level, bands, is_beat = dsp.process_chunk(seg, now=seg_ts)
                        seg_ts += chunk_dt
                        lum = max(rgb)
                        if is_beat:
                            pending_beat = True
                            peak_rgb = rgb
                            peak_lum = lum
                        elif not pending_beat and lum >= peak_lum:
                            peak_rgb = rgb
                            peak_lum = lum
                        peak_level = max(peak_level, level)
                        peak_bands = (
                            max(peak_bands[0], bands[0]),
                            max(peak_bands[1], bands[1]),
                            max(peak_bands[2], bands[2]),
                        )
                    remainder = merged[offset:]
                elif (now - last_audio_ts) > 0.12:
                    # Feed silence smoothly when target app is paused/quiet
                    with self._lock:
                        dsp.update_params(
                            mode=self._mode,
                            sensitivity=self._sensitivity,
                            reactivity=self._reactivity,
                            brightness=self._brightness,
                            fixed_brightness=self._fixed_brightness,
                        )
                    rgb, level, bands, is_beat = dsp.process_chunk(silence_chunk, now=now)
                    peak_rgb = rgb
                    peak_lum = max(rgb)
                    peak_level = level
                    peak_bands = bands

                if now - last_emit_ts >= min_interval and peak_lum >= 0:
                    last_emit_ts = now
                    if self._on_level:
                        self._on_level(peak_level)
                    if self._on_bands:
                        self._on_bands(peak_bands[0], peak_bands[1], peak_bands[2], pending_beat)
                    self._on_color(*peak_rgb)
                    pending_beat = False
                    peak_lum = -1
                    peak_level = 0.0
                    peak_bands = (0.0, 0.0, 0.0)

                self._stop_event.wait(0.012)
        except Exception as exc:
            if self._on_error:
                self._on_error(f"Ошибка захвата окна (PID {target_pid}): {exc}")
        finally:
            if capture is not None:
                try:
                    capture.stop()
                except Exception:
                    pass

    def _open_loopback_stream(self, p: pyaudio.PyAudio):
        if self._device_index is not None:
            try:
                loopback = p.get_device_info_by_index(int(self._device_index))
            except Exception:
                loopback = p.get_default_wasapi_loopback()
        else:
            loopback = p.get_default_wasapi_loopback()

        sample_rate = int(loopback["defaultSampleRate"])
        channels = max(1, int(loopback["maxInputChannels"]))

        for chunk in (512, 1024):
            try:
                stream = p.open(
                    format=pyaudio.paFloat32,
                    channels=channels,
                    rate=sample_rate,
                    input=True,
                    input_device_index=int(loopback["index"]),
                    frames_per_buffer=chunk,
                )
                return stream, sample_rate, channels, chunk
            except Exception:
                if chunk == 1024:
                    raise

    def _run_device_loopback(self) -> None:
        p = pyaudio.PyAudio()
        stream = None
        try:
            stream, sample_rate, channels, chunk = self._open_loopback_stream(p)
            with self._lock:
                dsp = AudioDSP(
                    sample_rate=sample_rate,
                    chunk=chunk,
                    mode=self._mode,
                    sensitivity=self._sensitivity,
                    reactivity=self._reactivity,
                    brightness=self._brightness,
                    fixed_brightness=self._fixed_brightness,
                )

            min_interval = 1.0 / self.TARGET_FPS
            last_emit_ts = 0.0
            pending_beat = False
            peak_rgb = (0, 0, 0)
            peak_lum = -1
            peak_level = 0.0
            peak_bands = (0.0, 0.0, 0.0)

            while not self._stop_event.is_set():
                try:
                    raw = stream.read(chunk, exception_on_overflow=False)
                except Exception:
                    if self._stop_event.is_set():
                        break
                    time.sleep(0.015)
                    continue

                samples = np.frombuffer(raw, dtype=np.float32)
                if channels > 1:
                    samples = samples.reshape(-1, channels).mean(axis=1)
                if len(samples) == 0:
                    continue

                with self._lock:
                    dsp.update_params(
                        mode=self._mode,
                        sensitivity=self._sensitivity,
                        reactivity=self._reactivity,
                        brightness=self._brightness,
                        fixed_brightness=self._fixed_brightness,
                    )

                now = time.monotonic()
                rgb, level, bands, is_beat = dsp.process_chunk(samples, now=now)

                lum = max(rgb)
                if is_beat:
                    pending_beat = True
                    peak_rgb = rgb
                    peak_lum = lum
                elif not pending_beat and lum >= peak_lum:
                    peak_rgb = rgb
                    peak_lum = lum
                peak_level = max(peak_level, level)
                peak_bands = (
                    max(peak_bands[0], bands[0]),
                    max(peak_bands[1], bands[1]),
                    max(peak_bands[2], bands[2]),
                )

                if now - last_emit_ts < min_interval:
                    continue
                last_emit_ts = now

                if self._on_level:
                    self._on_level(peak_level)
                if self._on_bands:
                    self._on_bands(peak_bands[0], peak_bands[1], peak_bands[2], pending_beat)
                self._on_color(*peak_rgb)

                pending_beat = False
                peak_lum = -1
                peak_level = 0.0
                peak_bands = (0.0, 0.0, 0.0)
        except Exception as exc:
            if self._on_error:
                self._on_error(f"Ошибка захвата звука (WASAPI): {exc}")
        finally:
            if stream is not None:
                try:
                    stream.stop_stream()
                    stream.close()
                except Exception:
                    pass
            p.terminate()
