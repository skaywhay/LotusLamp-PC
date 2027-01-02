from __future__ import annotations

from collections import deque
import colorsys
import ctypes
from ctypes import wintypes
import importlib.util
import math
import os
import threading
import time
from typing import Any, Callable

AUDIO_MODES: dict[str, str] = {
    "kick_flash": "Ударный бит (Рекомендуется)",
    "harmonic": "Гармония / Ноты (Chromagram)",
    "mood": "Настроение / Тембр (Centroid)",
    "beat_color": "Смена цвета на бит",
    "bass_pulse": "Плавный бас",
    "spectrum": "Спектр RGB (Бас / Средние / Верха)",
    "club_strobe": "Вечеринка / Клубный драйв (Кик + Снейр + Дроп)",
}

AUDIO_PALETTES: tuple[str, ...] = ("rainbow", "party", "fire", "cyberpunk", "ocean", "custom")

AUDIO_MODE_PRESETS: dict[str, dict[str, Any]] = {
    "kick_flash": {
        "sensitivity": 1.60,
        "reactivity": 0.72,
        "min_brightness": 0.10,
        "palette": "rainbow",
        "fixed_brightness": False,
    },
    "harmonic": {
        "sensitivity": 1.50,
        "reactivity": 0.55,
        "min_brightness": 0.16,
        "palette": "rainbow",
        "fixed_brightness": False,
    },
    "mood": {
        "sensitivity": 1.45,
        "reactivity": 0.50,
        "min_brightness": 0.20,
        "palette": "ocean",
        "fixed_brightness": False,
    },
    "beat_color": {
        "sensitivity": 1.55,
        "reactivity": 0.75,
        "min_brightness": 0.14,
        "palette": "party",
        "fixed_brightness": False,
    },
    "bass_pulse": {
        "sensitivity": 1.45,
        "reactivity": 0.45,
        "min_brightness": 0.18,
        "palette": "cyberpunk",
        "fixed_brightness": False,
    },
    "spectrum": {
        "sensitivity": 1.65,
        "reactivity": 0.70,
        "min_brightness": 0.08,
        "palette": "rainbow",
        "fixed_brightness": False,
    },
    "club_strobe": {
        "sensitivity": 1.75,
        "reactivity": 0.88,
        "min_brightness": 0.04,
        "palette": "party",
        "fixed_brightness": False,
    },
}

_PALETTE_STOPS: dict[str, tuple[tuple[float, float, float], ...]] = {
    "party": (
        (255.0, 0.0, 110.0),
        (135.0, 0.0, 255.0),
        (0.0, 245.0, 255.0),
        (50.0, 255.0, 20.0),
        (255.0, 210.0, 0.0),
        (255.0, 0.0, 110.0),
    ),
    "fire": (
        (255.0, 20.0, 0.0),
        (255.0, 95.0, 0.0),
        (255.0, 195.0, 10.0),
        (255.0, 70.0, 0.0),
    ),
    "cyberpunk": (
        (255.0, 0.0, 130.0),
        (145.0, 0.0, 255.0),
        (0.0, 235.0, 255.0),
        (255.0, 0.0, 130.0),
    ),
    "ocean": (
        (0.0, 70.0, 255.0),
        (0.0, 205.0, 255.0),
        (0.0, 255.0, 165.0),
        (20.0, 100.0, 255.0),
    ),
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

_PROCTAP_CACHE: Any = False  # False = unchecked, None = unavailable, module = loaded


def _get_np():
    import numpy as np

    return np


def _get_pyaudio():
    import pyaudiowpatch as pyaudio

    return pyaudio


def _get_proctap():
    global _PROCTAP_CACHE
    if _PROCTAP_CACHE is False:
        try:
            import proctap as _mod

            _PROCTAP_CACHE = _mod
        except Exception:
            _PROCTAP_CACHE = None
    return _PROCTAP_CACHE


def has_process_capture() -> bool:
    if _PROCTAP_CACHE is not False:
        return _PROCTAP_CACHE is not None
    try:
        return importlib.util.find_spec("proctap") is not None
    except Exception:
        return False


def _lerp_hue(cur: float, target: float, alpha: float) -> float:
    """Shortest-arc circular interpolation on hue [0..1)."""
    diff = (target - cur + 0.5) % 1.0 - 0.5
    return (cur + diff * alpha) % 1.0


def _soft_knee(x: float) -> float:
    """Gentle dynamic range compressor: lifts quiet passages and prevents harsh flat clipping."""
    v = max(0.0, float(x))
    return min(1.0, (v / (v + 0.35)) * 1.35)


def _palette_rgb(
    palette: str,
    phase: float,
    val: float,
    custom_color: tuple[int, int, int],
) -> tuple[float, float, float]:
    """Map palette name + phase [0..1] + value [0..1] to RGB [0..255]."""
    v = max(0.0, min(1.0, float(val)))
    if palette == "custom":
        return (custom_color[0] * v, custom_color[1] * v, custom_color[2] * v)
    stops = _PALETTE_STOPS.get(palette)
    if stops is not None:
        t = (phase % 1.0) * (len(stops) - 1)
        idx = int(t)
        frac = t - idx
        c0 = stops[idx]
        c1 = stops[min(idx + 1, len(stops) - 1)]
        return (
            (c0[0] + (c1[0] - c0[0]) * frac) * v,
            (c0[1] + (c1[1] - c0[1]) * frac) * v,
            (c0[2] + (c1[2] - c0[2]) * frac) * v,
        )
    r, g, b = colorsys.hsv_to_rgb(phase % 1.0, 1.0, v)
    return r * 255.0, g * 255.0, b * 255.0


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


def _is_pid_alive(pid: int) -> bool:
    if os.name != "nt" or pid <= 0:
        return False
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return False
    try:
        code = wintypes.DWORD(0)
        if kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return int(code.value) == STILL_ACTIVE
        return False
    finally:
        kernel32.CloseHandle(handle)


def _find_root_pid_for_exe(target_exe: str) -> int | None:
    wanted = (target_exe or "").strip().lower()
    if not wanted or os.name != "nt":
        return None
    own_pid = os.getpid()
    parents, names = _build_process_map()
    for pid, exe in names.items():
        if pid != own_pid and exe.lower() == wanted:
            root = _resolve_root_same_exe_pid(pid, parents, names)
            if root != own_pid:
                return root
    return None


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
    pyaudio = _get_pyaudio()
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
    pyaudio = _get_pyaudio()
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


def _freq_slice(freqs: Any, lo: float, hi: float, inclusive_hi: bool = False) -> slice:
    np = _get_np()
    mask = (freqs >= lo) & ((freqs <= hi) if inclusive_hi else (freqs < hi))
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return slice(0, 0)
    return slice(int(idx[0]), int(idx[-1]) + 1)


def _build_chroma_matrix(freqs_slice: Any, np_mod: Any) -> Any:
    """Build (12, N) float32 Circle-of-Fifths pitch-class projection matrix."""
    n_bins = int(freqs_slice.size)
    mat = np_mod.zeros((12, n_bins), dtype=np_mod.float32)
    if n_bins == 0:
        return mat
    for i, f in enumerate(freqs_slice):
        fv = float(f)
        if fv <= 20.0:
            continue
        midi = 69.0 + 12.0 * math.log2(fv / 440.0)
        pc = midi % 12.0
        lo = int(math.floor(pc)) % 12
        hi = (lo + 1) % 12
        frac = pc - math.floor(pc)
        # Map chromatic semitones onto Circle of Fifths so harmonious intervals sit adjacent
        mat[(lo * 7) % 12, i] += 1.0 - frac
        mat[(hi * 7) % 12, i] += frac
    # Normalize rows so each pitch class has balanced gain across octaves
    row_sums = mat.sum(axis=1, keepdims=True)
    row_sums = np_mod.where(row_sums > 1e-6, row_sums, 1.0)
    mat /= row_sums
    return mat


class AudioDSP:
    """Studio-grade sliding-FFT audio analyzer: SuperFlux onset, live BPM, Chromagram, and Centroid."""

    FFT_SIZE = 2048
    SILENCE_FALLBACK_SEC = 3.5
    FLUX_HIST_LEN = 32

    def __init__(
        self,
        sample_rate: int = 48000,
        chunk: int = 1024,
        mode: str = "kick_flash",
        sensitivity: float = 1.6,
        reactivity: float = 0.65,
        brightness: float = 1.0,
        min_brightness: float = 0.12,
        fixed_brightness: bool = False,
        noise_gate: float = 0.0015,
        palette: str = "rainbow",
        custom_color: tuple[int, int, int] = (255, 80, 0),
        silence_fallback: bool = False,
        fallback_color: tuple[int, int, int] = (255, 80, 0),
    ) -> None:
        np = _get_np()
        self._np = np
        self.sample_rate = max(8000, int(sample_rate))
        self.chunk = max(256, int(chunk))
        self.mode = mode if mode in AUDIO_MODES else "kick_flash"
        self.sensitivity = max(0.3, min(4.0, float(sensitivity)))
        self.reactivity = max(0.2, min(1.0, float(reactivity)))
        self.brightness = max(0.1, min(1.0, float(brightness)))
        self.min_brightness = max(0.0, min(0.40, float(min_brightness)))
        self.fixed_brightness = bool(fixed_brightness)
        self.noise_gate = max(0.0005, min(0.02, float(noise_gate)))
        self.palette = palette if palette in AUDIO_PALETTES else "rainbow"
        self.custom_color = (
            max(0, min(255, int(custom_color[0]))),
            max(0, min(255, int(custom_color[1]))),
            max(0, min(255, int(custom_color[2]))),
        )
        self.silence_fallback = bool(silence_fallback)
        self.fallback_color = (
            max(0, min(255, int(fallback_color[0]))),
            max(0, min(255, int(fallback_color[1]))),
            max(0, min(255, int(fallback_color[2]))),
        )

        self._ring = np.zeros(self.FFT_SIZE, dtype=np.float32)
        self._window = np.hanning(self.FFT_SIZE).astype(np.float32)
        self._win_buf = np.empty(self.FFT_SIZE, dtype=np.float32)
        self._inv_fft_scale = 1.0 / (self.FFT_SIZE * 0.25)

        freqs = np.fft.rfftfreq(self.FFT_SIZE, d=1.0 / self.sample_rate)
        self._sub_slice = _freq_slice(freqs, 30.0, 115.0)
        self._bass_slice = _freq_slice(freqs, 115.0, 300.0)
        self._mid_slice = _freq_slice(freqs, 300.0, 2200.0)
        self._treble_slice = _freq_slice(freqs, 2200.0, 12000.0, inclusive_hi=True)
        self._snare_slice = _freq_slice(freqs, 700.0, 3200.0)
        self._hat_slice = _freq_slice(freqs, 5500.0, min(14000.0, self.sample_rate * 0.48), inclusive_hi=True)

        # SuperFlux low-band bins (30..300 Hz)
        self._low_sf_slice = _freq_slice(freqs, 30.0, 300.0)
        low_len = max(0, (self._low_sf_slice.stop or 0) - (self._low_sf_slice.start or 0))
        self._prev_low_log = np.zeros(low_len, dtype=np.float32)

        # Chromagram projection (65..2000 Hz -> 12 semitones)
        self._chroma_slice = _freq_slice(freqs, 65.0, min(2000.0, self.sample_rate * 0.45))
        self._chroma_mat = _build_chroma_matrix(freqs[self._chroma_slice], np)
        angles = (2.0 * math.pi * np.arange(12, dtype=np.float32)) / 12.0
        self._chroma_cos = np.cos(angles).astype(np.float32)
        self._chroma_sin = np.sin(angles).astype(np.float32)

        # Perceptual log-frequency spectral centroid (40..10000 Hz)
        cent_hi = min(10000.0, self.sample_rate * 0.45)
        self._cent_slice = _freq_slice(freqs, 40.0, cent_hi, inclusive_hi=True)
        cent_freqs = freqs[self._cent_slice]
        if cent_freqs.size > 0 and cent_hi > 40.0:
            denom = math.log2(cent_hi / 40.0)
            self._cent_log_freqs = (np.log2(np.maximum(cent_freqs, 40.0) / 40.0) / denom).astype(np.float32)
        else:
            self._cent_log_freqs = np.zeros(0, dtype=np.float32)

        # Per-band AGC peaks
        self._peak_sub = 0.005
        self._peak_mid = 0.004
        self._peak_treble = 0.003
        self._peak_snare = 0.003
        self._peak_hat = 0.002

        # Beat, percussion & drop detector state
        self._prev_sub = 0.0
        self._prev_treble = 0.0
        self._prev_snare = 0.0
        self._prev_hat = 0.0
        self._flux_buf = np.zeros(self.FLUX_HIST_LEN, dtype=np.float32)
        self._flux_idx = 0
        self._flux_count = 0
        self._last_beat_ts = -10.0
        self._last_snare_ts = -10.0
        self._last_hat_ts = -10.0
        self._beat_count = 0
        self._beat_times: deque[float] = deque(maxlen=12)
        self.bpm: float = 0.0
        self._beat_flash = 0.0
        self._snare_flash = 0.0
        self._hat_flash = 0.0
        self._energy_fast = 0.0
        self._energy_slow = 0.02
        self._smooth_bass = 0.0
        self._drop_strobe_until = -10.0
        self._last_drop_ts = -10.0
        self._strobe_phase = False
        self._silence_since: float | None = None
        self._was_silent = True

        # Color & musical feature state
        self._hue = 0.0
        self._beat_hue = 0.02
        self._beat_target_hue = 0.02
        self._chroma_hue = 0.0
        self._smooth_centroid = 0.35
        self._smooth_rgb = np.zeros(3, dtype=np.float32)

    def update_params(
        self,
        mode: str | None = None,
        sensitivity: float | None = None,
        reactivity: float | None = None,
        brightness: float | None = None,
        min_brightness: float | None = None,
        fixed_brightness: bool | None = None,
        noise_gate: float | None = None,
        palette: str | None = None,
        custom_color: tuple[int, int, int] | None = None,
        silence_fallback: bool | None = None,
        fallback_color: tuple[int, int, int] | None = None,
    ) -> None:
        if mode is not None and mode in AUDIO_MODES:
            self.mode = mode
        if sensitivity is not None:
            self.sensitivity = max(0.3, min(4.0, float(sensitivity)))
        if reactivity is not None:
            self.reactivity = max(0.2, min(1.0, float(reactivity)))
        if brightness is not None:
            self.brightness = max(0.1, min(1.0, float(brightness)))
        if min_brightness is not None:
            self.min_brightness = max(0.0, min(0.40, float(min_brightness)))
        if fixed_brightness is not None:
            self.fixed_brightness = bool(fixed_brightness)
        if noise_gate is not None:
            self.noise_gate = max(0.0005, min(0.02, float(noise_gate)))
        if palette is not None and palette in AUDIO_PALETTES:
            self.palette = palette
        if custom_color is not None and len(custom_color) == 3:
            self.custom_color = (
                max(0, min(255, int(custom_color[0]))),
                max(0, min(255, int(custom_color[1]))),
                max(0, min(255, int(custom_color[2]))),
            )
        if silence_fallback is not None:
            self.silence_fallback = bool(silence_fallback)
        if fallback_color is not None and len(fallback_color) == 3:
            self.fallback_color = (
                max(0, min(255, int(fallback_color[0]))),
                max(0, min(255, int(fallback_color[1]))),
                max(0, min(255, int(fallback_color[2]))),
            )

    @staticmethod
    def _band_rms(mag: Any, sl: slice, np_mod: Any) -> float:
        vals = mag[sl]
        n = vals.size
        if n == 0:
            return 0.0
        return math.sqrt(float(np_mod.dot(vals, vals)) / n)

    def _update_bpm(self, now: float) -> None:
        self._beat_times.append(now)
        if len(self._beat_times) < 4:
            return
        intervals: list[float] = []
        times = list(self._beat_times)
        for i in range(1, len(times)):
            dt = times[i] - times[i - 1]
            if 0.22 <= dt <= 1.35:
                bpm = 60.0 / dt
                while bpm < 70.0:
                    bpm *= 2.0
                while bpm > 175.0:
                    bpm *= 0.5
                intervals.append(bpm)
        if len(intervals) >= 3:
            intervals.sort()
            med = intervals[len(intervals) // 2]
            if self.bpm <= 0.0:
                self.bpm = round(med, 1)
            else:
                self.bpm = round(self.bpm * 0.7 + med * 0.3, 1)

    def _apply_floor(self, dyn: float) -> float:
        """Apply ambient brightness floor and master brightness."""
        d = min(1.0, max(0.0, float(dyn)))
        if self.fixed_brightness:
            return self.brightness
        floor = self.min_brightness
        return (floor + (1.0 - floor) * d) * self.brightness

    def _finish_output(
        self,
        target: Any,
        is_beat: bool,
        hat_triggered: bool,
        in_silence_fallback: bool,
        br: float,
        react: float,
        fixed: bool,
        attack_up: float | None = None,
        attack_down: float | None = None,
        snap: bool = False,
    ) -> tuple[int, int, int]:
        rising = float(target.max()) > float(self._smooth_rgb.max())
        if in_silence_fallback:
            attack_alpha = 0.08
        elif snap:
            attack_alpha = 1.0
        elif attack_up is not None and attack_down is not None:
            attack_alpha = attack_up if rising else attack_down
        elif is_beat or (self.mode == "club_strobe" and hat_triggered):
            attack_alpha = 0.96
        elif rising:
            attack_alpha = 0.85
        else:
            attack_alpha = 0.18 + 0.35 * react
        attack_alpha = min(1.0, max(0.04, float(attack_alpha)))
        self._smooth_rgb = self._smooth_rgb * (1.0 - attack_alpha) + target * attack_alpha

        if fixed and not in_silence_fallback:
            cur_max = float(self._smooth_rgb.max())
            if cur_max > 1.0:
                self._smooth_rgb = self._smooth_rgb * ((255.0 * br) / cur_max)
            else:
                self._smooth_rgb = target.copy()

        r = int(min(255, max(0, self._smooth_rgb[0])))
        g = int(min(255, max(0, self._smooth_rgb[1])))
        b = int(min(255, max(0, self._smooth_rgb[2])))
        return r, g, b

    def process_chunk(
        self,
        samples: Any,
        now: float | None = None,
    ) -> tuple[tuple[int, int, int], float, tuple[float, float, float], bool]:
        """Process one mono float32 chunk; returns ((r, g, b), level, (bass, mid, treble), is_beat)."""
        np = self._np
        if now is None:
            now = time.monotonic()

        n = len(samples)
        rms = math.sqrt(float(np.dot(samples, samples)) / n) if n > 0 else 0.0
        gate = self.noise_gate
        br = self.brightness
        react = self.reactivity
        fixed = self.fixed_brightness

        # Fast path: skip FFT completely during silence
        if rms < gate:
            if not self._was_silent:
                self._ring.fill(0.0)
                if self._prev_low_log.size > 0:
                    self._prev_low_log.fill(0.0)
                self._was_silent = True
            if self._silence_since is None:
                self._silence_since = now
            elif (now - self._silence_since) >= 3.0:
                self.bpm = 0.0
                self._beat_times.clear()

            self._prev_sub = 0.0
            self._prev_treble = 0.0
            self._prev_snare = 0.0
            self._prev_hat = 0.0
            self._flux_buf[self._flux_idx] = 0.0
            self._flux_idx = (self._flux_idx + 1) % self.FLUX_HIST_LEN
            if self._flux_count < self.FLUX_HIST_LEN:
                self._flux_count += 1

            self._beat_flash *= 0.6
            self._snare_flash *= 0.6
            self._hat_flash *= 0.6
            self._smooth_bass *= 0.85
            self._energy_fast *= 0.92
            self._energy_slow = max(0.015, self._energy_slow * 0.992)
            decay_agc = 0.988 ** (self.chunk / 512.0)
            self._peak_sub = max(0.002, self._peak_sub * decay_agc)
            self._peak_mid = max(0.0018, self._peak_mid * decay_agc)
            self._peak_treble = max(0.0015, self._peak_treble * decay_agc)
            self._peak_snare = max(0.0018, self._peak_snare * decay_agc)
            self._peak_hat = max(0.0012, self._peak_hat * decay_agc)

            in_silence_fallback = False
            if self.silence_fallback and (now - self._silence_since) >= self.SILENCE_FALLBACK_SEC:
                in_silence_fallback = True
                fc = self.fallback_color
                target = np.array([fc[0] * br, fc[1] * br, fc[2] * br], dtype=np.float32)
            elif fixed:
                idle_hue = self._beat_hue if self.mode in ("beat_color", "club_strobe") else self._hue
                r, g, b = _palette_rgb(self.palette, idle_hue, br, self.custom_color)
                target = np.array([r, g, b], dtype=np.float32)
            else:
                target = np.zeros(3, dtype=np.float32)

            rgb_out = self._finish_output(target, False, False, in_silence_fallback, br, react, fixed)
            return rgb_out, 0.0, (0.0, 0.0, 0.0), False

        # Active signal path
        self._was_silent = False
        self._silence_since = None

        if n >= self.FFT_SIZE:
            self._ring[:] = samples[-self.FFT_SIZE:]
        elif n > 0:
            self._ring[:-n] = self._ring[n:]
            self._ring[-n:] = samples

        np.multiply(self._ring, self._window, out=self._win_buf)
        mag = np.abs(np.fft.rfft(self._win_buf)) * self._inv_fft_scale

        sub_e = self._band_rms(mag, self._sub_slice, np)
        bass_e = self._band_rms(mag, self._bass_slice, np)
        mid_e = self._band_rms(mag, self._mid_slice, np)
        treble_e = self._band_rms(mag, self._treble_slice, np)
        snare_e = self._band_rms(mag, self._snare_slice, np)
        hat_e = self._band_rms(mag, self._hat_slice, np)

        kick_e = sub_e * 0.8 + bass_e * 0.2

        # Adaptive AGC with gentle soft-knee compression
        decay_agc = 0.988 ** (self.chunk / 512.0)
        self._peak_sub = max(0.002, self._peak_sub * decay_agc, kick_e)
        self._peak_mid = max(0.0018, self._peak_mid * decay_agc, mid_e)
        self._peak_treble = max(0.0015, self._peak_treble * decay_agc, treble_e)
        self._peak_snare = max(0.0018, self._peak_snare * decay_agc, snare_e)
        self._peak_hat = max(0.0012, self._peak_hat * decay_agc, hat_e)

        sens = self.sensitivity

        kick_norm = kick_e / self._peak_sub
        mid_norm = mid_e / self._peak_mid
        treble_norm = treble_e / self._peak_treble
        snare_norm = snare_e / self._peak_snare
        hat_norm = hat_e / self._peak_hat

        n_bass = _soft_knee(kick_norm * sens * 0.65)
        n_mid = _soft_knee(mid_norm * sens * 0.65)
        n_treble = _soft_knee(treble_norm * sens * 0.65)

        # Dual-timescale energy tracker for musical dynamics & drop detection
        cur_energy = max(rms, 1e-5)
        self._energy_fast = self._energy_fast * 0.72 + cur_energy * 0.28
        self._energy_slow = self._energy_slow * 0.985 + cur_energy * 0.015
        energy_ratio = self._energy_fast / max(self._energy_slow, 0.008)
        dyn_scale = min(1.0, max(0.55, 0.55 + 0.45 * min(1.0, energy_ratio / 1.15)))

        # Log-compressed SuperFlux onset detection (3-bin frequency max filter suppresses vibrato)
        sf_low = 0.0
        if self._prev_low_log.size > 0:
            cur_log = np.log1p(mag[self._low_sf_slice] * 25.0)
            prev_log = self._prev_low_log
            if prev_log.size >= 3:
                max_prev = prev_log.copy()
                max_prev[1:-1] = np.maximum(np.maximum(prev_log[:-2], prev_log[1:-1]), prev_log[2:])
                max_prev[0] = max(float(prev_log[0]), float(prev_log[1]))
                max_prev[-1] = max(float(prev_log[-2]), float(prev_log[-1]))
            else:
                max_prev = prev_log
            diff_sf = cur_log - max_prev
            sf_low = float(np.maximum(diff_sf, 0.0).sum()) / float(prev_log.size)
            self._prev_low_log[:] = cur_log

        scalar_flux = max(0.0, kick_norm - self._prev_sub)
        self._prev_sub = kick_norm
        flux = sf_low * 0.55 + scalar_flux * 0.65

        self._flux_buf[self._flux_idx] = flux
        self._flux_idx = (self._flux_idx + 1) % self.FLUX_HIST_LEN
        if self._flux_count < self.FLUX_HIST_LEN:
            self._flux_count += 1

        is_beat = False
        sens_factor = max(0.55, min(1.35, 1.45 - 0.30 * sens))
        if self._flux_count >= 6:
            arr = self._flux_buf[: self._flux_count]
            med = float(np.median(arr))
            thresh = med + (1.35 - 0.35 * react) * sens_factor * float(arr.std())
        else:
            thresh = 0.07

        beat_rms_min = max(gate * 1.15, 0.0006)
        if (
            rms >= beat_rms_min
            and flux > max(thresh, 0.042)
            and kick_norm > 0.34
            and (now - self._last_beat_ts) >= 0.14
        ):
            is_beat = True
            self._beat_count += 1
            self._last_beat_ts = now
            self._beat_flash = 1.0
            # Golden-ratio conjugate jump gives maximally contrasting hues on every beat
            self._beat_target_hue = (self._beat_target_hue + 0.381966) % 1.0
            self._update_bpm(now)
            # Detect musical Drop: sudden energy surge + strong kick after cooldown
            if energy_ratio > 1.42 and kick_norm > 0.65 and (now - self._last_drop_ts) >= 5.5:
                self._drop_strobe_until = now + 0.70
                self._last_drop_ts = now
        elif (now - self._last_beat_ts) > 4.0 and self.bpm > 0.0:
            self.bpm = 0.0
            self._beat_times.clear()

        # Smooth hue glide toward target beat hue (prevents grey midpoints in RGB fade)
        self._beat_hue = _lerp_hue(self._beat_hue, self._beat_target_hue, 0.55 if is_beat else 0.25)

        # Snare / clap backbeat transient detector (700..3200 Hz)
        snare_flux = max(0.0, snare_norm - self._prev_snare)
        self._prev_snare = snare_norm
        snare_triggered = (
            (not is_beat)
            and rms >= beat_rms_min
            and snare_flux > max(0.14, 0.28 - 0.10 * react)
            and snare_norm > 0.42
            and (now - self._last_snare_ts) >= 0.16
        )
        if snare_triggered:
            self._last_snare_ts = now
            self._snare_flash = 1.0

        # Crisp hi-hat / cymbal sparkle detector (5500..14000 Hz)
        hat_flux = max(0.0, hat_norm - self._prev_hat)
        self._prev_hat = hat_norm
        self._prev_treble = treble_norm
        hat_triggered = (
            rms >= beat_rms_min
            and hat_flux > max(0.12, 0.24 - 0.08 * react)
            and hat_norm > 0.38
            and (now - self._last_hat_ts) >= 0.065
        )
        if hat_triggered:
            self._last_hat_ts = now
            self._hat_flash = 1.0

        # BPM-adaptive flash decay: snappy at high tempo, smooth at slow tempo
        dt_chunk = self.chunk / float(self.sample_rate)
        step_scale = self.chunk / 512.0
        if not is_beat:
            if self.bpm > 0.0:
                beat_period = 60.0 / self.bpm
                half_life = max(0.055, beat_period * (0.42 - 0.22 * react))
                self._beat_flash *= 0.5 ** (dt_chunk / half_life)
            else:
                self._beat_flash *= (0.92 - 0.16 * react) ** step_scale
        if not snare_triggered:
            self._snare_flash *= (0.80 - 0.14 * react) ** step_scale
        if not hat_triggered:
            self._hat_flash *= (0.84 - 0.14 * react) ** step_scale

        # Silky smoothed bass envelope for smooth pulse mode
        bass_alpha = 0.24 + 0.18 * react
        self._smooth_bass = self._smooth_bass * (1.0 - bass_alpha) + n_bass * bass_alpha

        level = min(1.0, max(0.0, max(n_bass, n_mid * 0.85, n_treble * 0.75)))

        gamma = 1.65 + 0.65 * react
        mode = self.mode
        attack_up: float | None = None
        attack_down: float | None = None
        snap = False

        if mode == "kick_flash":
            hue_step = 0.24 if (is_beat and self._beat_count % 4 == 0) else (0.11 if is_beat else 0.0)
            self._hue = (self._hue + 0.0018 + hue_step) % 1.0
            energy = max(self._beat_flash, self._snare_flash * 0.45, n_bass * 0.62) * dyn_scale
            val = self._apply_floor(energy ** gamma)
            r, g, b = _palette_rgb(self.palette, self._hue, val, self.custom_color)
            # Brief white-hot transient tip on heavy kick impact
            if self._beat_flash > 0.88 and kick_norm > 0.72:
                peak_w = 255.0 * val
                r = r * 0.82 + peak_w * 0.18
                g = g * 0.82 + peak_w * 0.18
                b = b * 0.82 + peak_w * 0.18
            target = np.array([r, g, b], dtype=np.float32)
            attack_up = 0.96 if is_beat else 0.82
            attack_down = 0.22 + 0.32 * react

        elif mode == "harmonic":
            # Circle-of-Fifths Chromagram with tonal-confidence weighted tracking
            if self._chroma_mat.shape[1] > 0:
                chroma = self._chroma_mat @ mag[self._chroma_slice]
                cw = chroma * chroma
                cw_sum = float(cw.sum())
                cx = float(np.dot(cw, self._chroma_cos))
                cy = float(np.dot(cw, self._chroma_sin))
                vec_len = math.hypot(cx, cy)
                if vec_len > 1e-5 and cw_sum > 1e-9:
                    target_h = (math.atan2(cy, cx) / (2.0 * math.pi)) % 1.0
                    conf = min(1.0, vec_len / cw_sum)
                    hue_alpha = (0.14 + 0.26 * react) * (0.25 + 0.75 * conf)
                    self._chroma_hue = _lerp_hue(self._chroma_hue, target_h, hue_alpha)
            energy = max(self._beat_flash * 0.88, n_bass * 0.72, n_mid * 0.82) * dyn_scale
            val = self._apply_floor(energy ** (gamma * 0.85))
            r, g, b = _palette_rgb(self.palette, self._chroma_hue, val, self.custom_color)
            target = np.array([r, g, b], dtype=np.float32)
            attack_up = 0.55
            attack_down = 0.16 + 0.20 * react

        elif mode == "mood":
            # Normalized perceptual log-frequency spectral centroid mapped to full emotional range
            if self._cent_log_freqs.size > 0:
                m_c = mag[self._cent_slice]
                m_sum = float(m_c.sum())
                if m_sum > 1e-6:
                    raw_cent = float(np.dot(m_c, self._cent_log_freqs)) / m_sum
                    norm_cent = min(1.0, max(0.0, (raw_cent - 0.16) / 0.58))
                    alpha_c = 0.12 + 0.20 * react
                    self._smooth_centroid = self._smooth_centroid * (1.0 - alpha_c) + norm_cent * alpha_c
            # Map normalized centroid [0..1] smoothly across warm (red/orange 0.0) -> cool (cyan/blue 0.62)
            mood_phase = (self._smooth_centroid * 0.64) % 1.0
            energy = max(self._beat_flash * 0.82, level * 0.85) * dyn_scale
            val = self._apply_floor(energy ** (gamma * 0.80))
            r, g, b = _palette_rgb(self.palette, mood_phase, val, self.custom_color)
            target = np.array([r, g, b], dtype=np.float32)
            attack_up = 0.42
            attack_down = 0.12 + 0.16 * react

        elif mode == "beat_color":
            if snare_triggered:
                self._beat_target_hue = (self._beat_target_hue + 0.05) % 1.0
            downbeat_boost = 1.0 if (self._beat_count % 4 == 0) else 0.90
            energy = max(self._beat_flash * downbeat_boost, self._snare_flash * 0.55, 0.14 + n_bass * 0.72) * dyn_scale
            val = self._apply_floor(energy ** (gamma * 0.85))
            active_hue = self._beat_target_hue if is_beat else self._beat_hue
            r, g, b = _palette_rgb(self.palette, active_hue, val, self.custom_color)
            target = np.array([r, g, b], dtype=np.float32)
            snap = is_beat
            attack_up = 0.95
            attack_down = 0.22 + 0.28 * react

        elif mode == "bass_pulse":
            self._hue = (self._hue + 0.0016 + n_mid * 0.0035) % 1.0
            energy = max(self._smooth_bass * 0.95, self._beat_flash * 0.35) * dyn_scale
            val = self._apply_floor(energy ** (gamma * 0.92))
            r, g, b = _palette_rgb(self.palette, self._hue, val, self.custom_color)
            target = np.array([r, g, b], dtype=np.float32)
            attack_up = 0.38
            attack_down = 0.10 + 0.14 * react

        elif mode == "spectrum":
            wb = n_bass ** gamma
            wm = n_mid ** gamma
            wt = n_treble ** gamma
            # Winner-boost contrast & strong white subtraction prevent muddy pastel blending
            peak_band = max(wb, wm, wt, 1e-5)
            wb = wb * (0.65 + 0.35 * (wb / peak_band))
            wm = wm * (0.65 + 0.35 * (wm / peak_band))
            wt = wt * (0.65 + 0.35 * (wt / peak_band))
            if self.palette == "rainbow":
                rv = wb * 255.0
                gv = wm * 255.0
                bv = wt * 255.0
                floor_w = min(rv, gv, bv) * 0.78
                target = np.array([rv - floor_w, gv - floor_w, bv - floor_w], dtype=np.float32)
            else:
                c_b = _palette_rgb(self.palette, 0.0, wb, self.custom_color)
                c_m = _palette_rgb(self.palette, 0.45, wm, self.custom_color)
                c_t = _palette_rgb(self.palette, 0.85, wt, self.custom_color)
                r = min(255.0, c_b[0] + c_m[0] + c_t[0])
                g = min(255.0, c_b[1] + c_m[1] + c_t[1])
                b = min(255.0, c_b[2] + c_m[2] + c_t[2])
                target = np.array([r, g, b], dtype=np.float32)
            if fixed:
                peak = float(target.max())
                if peak > 1.0:
                    target = target * ((255.0 * br) / peak)
                else:
                    r, g, b = _palette_rgb(self.palette, self._hue, br, self.custom_color)
                    target = np.array([r, g, b], dtype=np.float32)
            else:
                floor_scale = self.min_brightness * 255.0 * br
                target = target * br
                if float(target.max()) < floor_scale:
                    r, g, b = _palette_rgb(self.palette, self._hue, self.min_brightness * br, self.custom_color)
                    target = np.array([r, g, b], dtype=np.float32)
            attack_up = 0.72
            attack_down = 0.24 + 0.26 * react

        else:  # club_strobe (Party / Club Drive: Kick + Snare + Hi-Hat + Drop Strobe + Breakdown Wash)
            eff_floor = min(self.min_brightness, 0.06)
            attack_up = 1.0
            attack_down = 0.55 + 0.35 * react

            if now < self._drop_strobe_until:
                # Layer 1: Controlled Drop Strobe Burst (white blinder alternating with deep party color)
                self._strobe_phase = not self._strobe_phase
                snap = True
                if self._strobe_phase:
                    w = 255.0 * br
                    target = np.array([w, w, w], dtype=np.float32)
                else:
                    v = br if fixed else (0.22 * br)
                    r, g, b = _palette_rgb(self.palette, self._beat_target_hue, v, self.custom_color)
                    target = np.array([r, g, b], dtype=np.float32)
            elif self._beat_flash > 0.22:
                # Layer 2: High-contrast Kick Drum Punch (saturated snap, sharp club decay)
                dyn = self._beat_flash ** (gamma * 1.15)
                val = br if fixed else (eff_floor + (1.0 - eff_floor) * dyn) * br
                r, g, b = _palette_rgb(self.palette, self._beat_target_hue, val, self.custom_color)
                if self._beat_flash > 0.88:
                    peak_w = 255.0 * val
                    r = r * 0.78 + peak_w * 0.22
                    g = g * 0.78 + peak_w * 0.22
                    b = b * 0.78 + peak_w * 0.22
                target = np.array([r, g, b], dtype=np.float32)
                snap = is_beat
            elif self._snare_flash > 0.35:
                # Layer 3: Snare / Clap Backbeat Blinder Accent
                val = br if fixed else (self._snare_flash ** 1.35) * br
                target = np.array([255.0 * val, 245.0 * val, 230.0 * val], dtype=np.float32)
                snap = snare_triggered
            elif self._hat_flash > 0.55:
                # Layer 4: Crisp Hi-Hat Electric Sparkle
                val = br if fixed else (self._hat_flash ** 1.5) * br
                target = np.array([120.0 * val, 240.0 * val, 255.0 * val], dtype=np.float32)
                snap = hat_triggered
            elif (now - self._last_beat_ts) > 1.2:
                # Layer 5a: Breakdown / Verse Atmospheric Neon Wash
                self._hue = (self._hue + 0.0025) % 1.0
                wash_val = br if fixed else max(self.min_brightness, 0.16) * br
                r, g, b = _palette_rgb(self.palette, self._hue, wash_val, self.custom_color)
                target = np.array([r, g, b], dtype=np.float32)
                attack_up = 0.25
                attack_down = 0.12
            else:
                # Layer 5b: Crisp Dark Contrast Gap between active kicks
                gap_val = br if fixed else eff_floor * br
                r, g, b = _palette_rgb(self.palette, self._beat_target_hue, gap_val, self.custom_color)
                target = np.array([r, g, b], dtype=np.float32)

        rgb_out = self._finish_output(
            target,
            is_beat,
            hat_triggered,
            False,
            br,
            react,
            fixed,
            attack_up=attack_up,
            attack_down=attack_down,
            snap=snap,
        )
        return rgb_out, level, (n_bass, n_mid, n_treble), is_beat


class AudioSyncWorker(threading.Thread):
    """Captures either a single Windows app (WASAPI Process Loopback) or system loopback audio."""

    TARGET_FPS = 25.0
    MAX_READ_ERRORS_BEFORE_REOPEN = 10

    def __init__(
        self,
        on_color: Callable[[int, int, int], None],
        on_bands: Callable[[float, float, float, bool], None] | None = None,
        on_bpm: Callable[[float], None] | None = None,
        on_error: Callable[[str], None] | None = None,
        on_stopped: Callable[[], None] | None = None,
        mode: str = "kick_flash",
        sensitivity: float = 1.6,
        reactivity: float = 0.65,
        brightness: float = 1.0,
        min_brightness: float = 0.12,
        fixed_brightness: bool = False,
        noise_gate: float = 0.0015,
        palette: str = "rainbow",
        custom_color: tuple[int, int, int] = (255, 80, 0),
        silence_fallback: bool = False,
        fallback_color: tuple[int, int, int] = (255, 80, 0),
        device_index: int | None = None,
        target_pid: int | None = None,
        target_exe: str = "",
    ) -> None:
        super().__init__(name="AudioSyncWorker", daemon=True)
        self._on_color = on_color
        self._on_bands = on_bands
        self._on_bpm = on_bpm
        self._on_error = on_error
        self._on_stopped = on_stopped
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._params_dirty = False

        self._mode = mode if mode in AUDIO_MODES else "kick_flash"
        self._sensitivity = max(0.3, min(4.0, float(sensitivity)))
        self._reactivity = max(0.2, min(1.0, float(reactivity)))
        self._brightness = max(0.1, min(1.0, float(brightness)))
        self._min_brightness = max(0.0, min(0.40, float(min_brightness)))
        self._fixed_brightness = bool(fixed_brightness)
        self._noise_gate = max(0.0005, min(0.02, float(noise_gate)))
        self._palette = palette if palette in AUDIO_PALETTES else "rainbow"
        self._custom_color = (
            max(0, min(255, int(custom_color[0]))),
            max(0, min(255, int(custom_color[1]))),
            max(0, min(255, int(custom_color[2]))),
        )
        self._silence_fallback = bool(silence_fallback)
        self._fallback_color = (
            max(0, min(255, int(fallback_color[0]))),
            max(0, min(255, int(fallback_color[1]))),
            max(0, min(255, int(fallback_color[2]))),
        )
        self._device_index = device_index
        self._target_pid = target_pid
        self._target_exe = (target_exe or "").strip()

    def update_settings(
        self,
        mode: str | None = None,
        sensitivity: float | None = None,
        reactivity: float | None = None,
        brightness: float | None = None,
        min_brightness: float | None = None,
        fixed_brightness: bool | None = None,
        noise_gate: float | None = None,
        palette: str | None = None,
        custom_color: tuple[int, int, int] | None = None,
        silence_fallback: bool | None = None,
        fallback_color: tuple[int, int, int] | None = None,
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
            if min_brightness is not None:
                self._min_brightness = max(0.0, min(0.40, float(min_brightness)))
            if fixed_brightness is not None:
                self._fixed_brightness = bool(fixed_brightness)
            if noise_gate is not None:
                self._noise_gate = max(0.0005, min(0.02, float(noise_gate)))
            if palette is not None and palette in AUDIO_PALETTES:
                self._palette = palette
            if custom_color is not None and len(custom_color) == 3:
                self._custom_color = (
                    max(0, min(255, int(custom_color[0]))),
                    max(0, min(255, int(custom_color[1]))),
                    max(0, min(255, int(custom_color[2]))),
                )
            if silence_fallback is not None:
                self._silence_fallback = bool(silence_fallback)
            if fallback_color is not None and len(fallback_color) == 3:
                self._fallback_color = (
                    max(0, min(255, int(fallback_color[0]))),
                    max(0, min(255, int(fallback_color[1]))),
                    max(0, min(255, int(fallback_color[2]))),
                )
            self._params_dirty = True

    def _make_dsp(self, sample_rate: int, chunk: int) -> AudioDSP:
        with self._lock:
            self._params_dirty = False
            return AudioDSP(
                sample_rate=sample_rate,
                chunk=chunk,
                mode=self._mode,
                sensitivity=self._sensitivity,
                reactivity=self._reactivity,
                brightness=self._brightness,
                min_brightness=self._min_brightness,
                fixed_brightness=self._fixed_brightness,
                noise_gate=self._noise_gate,
                palette=self._palette,
                custom_color=self._custom_color,
                silence_fallback=self._silence_fallback,
                fallback_color=self._fallback_color,
            )

    def _sync_dsp_if_dirty(self, dsp: AudioDSP) -> None:
        if not self._params_dirty:
            return
        with self._lock:
            if not self._params_dirty:
                return
            dsp.update_params(
                mode=self._mode,
                sensitivity=self._sensitivity,
                reactivity=self._reactivity,
                brightness=self._brightness,
                min_brightness=self._min_brightness,
                fixed_brightness=self._fixed_brightness,
                noise_gate=self._noise_gate,
                palette=self._palette,
                custom_color=self._custom_color,
                silence_fallback=self._silence_fallback,
                fallback_color=self._fallback_color,
            )
            self._params_dirty = False

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        try:
            if self._target_pid is not None:
                self._run_process_loopback(self._target_pid)
            else:
                self._run_device_loopback()
        finally:
            if self._on_stopped:
                try:
                    self._on_stopped()
                except Exception:
                    pass

    def _run_process_loopback(self, target_pid: int) -> None:
        proctap = _get_proctap()
        if proctap is None:
            if self._on_error:
                self._on_error("Модуль захвата окна (proc-tap) не установлен.")
            return

        np = _get_np()
        chunk_size = 1024
        dsp = self._make_dsp(sample_rate=48000, chunk=chunk_size)

        pcm_lock = threading.Lock()
        pcm_queue: deque[Any] = deque(maxlen=48)

        def _on_data(pcm_bytes: bytes, _num_frames: int) -> None:
            if self._stop_event.is_set() or not pcm_bytes:
                return
            arr = np.frombuffer(pcm_bytes, dtype=np.float32)
            if arr.size >= 2:
                frames = arr.size // 2
                mono = arr[: frames * 2].reshape(frames, 2).mean(axis=1)
                with pcm_lock:
                    pcm_queue.append(mono)

        capture = None
        cur_pid = int(target_pid)
        last_bpm_sent = -1.0
        try:
            capture = proctap.ProcessAudioCapture(pid=cur_pid, on_data=_on_data)
            capture.start()

            min_interval = 1.0 / self.TARGET_FPS
            last_emit_ts = 0.0
            last_audio_ts = time.monotonic()
            last_pid_check = time.monotonic()
            pending_beat = False
            peak_rgb = (0, 0, 0)
            peak_lum = -1
            peak_bands = (0.0, 0.0, 0.0)
            remainder = np.empty(0, dtype=np.float32)
            silence_chunk = np.zeros(chunk_size, dtype=np.float32)

            while not self._stop_event.is_set():
                now = time.monotonic()

                if self._target_exe and (now - last_pid_check) >= 2.0:
                    last_pid_check = now
                    if not _is_pid_alive(cur_pid):
                        if capture is not None:
                            try:
                                capture.stop()
                            except Exception:
                                pass
                            capture = None
                        new_pid = _find_root_pid_for_exe(self._target_exe)
                        if new_pid is not None:
                            try:
                                capture = proctap.ProcessAudioCapture(pid=new_pid, on_data=_on_data)
                                capture.start()
                                cur_pid = new_pid
                                remainder = np.empty(0, dtype=np.float32)
                            except Exception:
                                capture = None

                chunks_batch: list[Any] = []
                with pcm_lock:
                    while pcm_queue:
                        chunks_batch.append(pcm_queue.popleft())

                self._sync_dsp_if_dirty(dsp)

                if chunks_batch:
                    last_audio_ts = now
                    if len(chunks_batch) == 1 and remainder.size == 0:
                        merged = chunks_batch[0]
                    elif remainder.size:
                        merged = np.concatenate([remainder, *chunks_batch])
                    else:
                        merged = np.concatenate(chunks_batch)

                    offset = 0
                    total = merged.size
                    n_chunks = total // chunk_size
                    chunk_dt = chunk_size / 48000.0
                    seg_ts = now - max(0, n_chunks - 1) * chunk_dt
                    while offset + chunk_size <= total:
                        seg = merged[offset : offset + chunk_size]
                        offset += chunk_size
                        rgb, _level, bands, is_beat = dsp.process_chunk(seg, now=seg_ts)
                        seg_ts += chunk_dt
                        lum = max(rgb)
                        if is_beat:
                            pending_beat = True
                            peak_rgb = rgb
                            peak_lum = lum
                        elif not pending_beat and lum >= peak_lum:
                            peak_rgb = rgb
                            peak_lum = lum
                        peak_bands = (
                            max(peak_bands[0], bands[0]),
                            max(peak_bands[1], bands[1]),
                            max(peak_bands[2], bands[2]),
                        )
                    remainder = merged[offset:]
                elif (now - last_audio_ts) > 0.12:
                    rgb, _level, bands, _is_beat = dsp.process_chunk(silence_chunk, now=now)
                    peak_rgb = rgb
                    peak_lum = max(rgb)
                    peak_bands = bands

                if now - last_emit_ts >= min_interval and peak_lum >= 0:
                    last_emit_ts = now
                    if self._on_bands:
                        self._on_bands(peak_bands[0], peak_bands[1], peak_bands[2], pending_beat)
                    if self._on_bpm and abs(dsp.bpm - last_bpm_sent) >= 0.5:
                        last_bpm_sent = dsp.bpm
                        self._on_bpm(dsp.bpm)
                    self._on_color(*peak_rgb)
                    pending_beat = False
                    peak_lum = -1
                    peak_bands = (0.0, 0.0, 0.0)

                wait_s = 0.08 if (now - last_audio_ts) > 0.5 else 0.025
                self._stop_event.wait(wait_s)
        except Exception as exc:
            if self._on_error:
                self._on_error(f"Ошибка захвата окна (PID {cur_pid}): {exc}")
        finally:
            if capture is not None:
                try:
                    capture.stop()
                except Exception:
                    pass

    def _open_loopback_stream(self, p: Any):
        pyaudio = _get_pyaudio()
        if self._device_index is not None:
            try:
                loopback = p.get_device_info_by_index(int(self._device_index))
            except Exception:
                loopback = p.get_default_wasapi_loopback()
        else:
            loopback = p.get_default_wasapi_loopback()

        sample_rate = int(loopback["defaultSampleRate"])
        channels = max(1, int(loopback["maxInputChannels"]))

        for chunk in (1024, 512):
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
                if chunk == 512:
                    raise

    def _run_device_loopback(self) -> None:
        np = _get_np()
        pyaudio = _get_pyaudio()
        p: Any = pyaudio.PyAudio()
        stream = None
        last_bpm_sent = -1.0
        try:
            stream, sample_rate, channels, chunk = self._open_loopback_stream(p)
            dsp = self._make_dsp(sample_rate=sample_rate, chunk=chunk)

            min_interval = 1.0 / self.TARGET_FPS
            last_emit_ts = 0.0
            pending_beat = False
            peak_rgb = (0, 0, 0)
            peak_lum = -1
            peak_bands = (0.0, 0.0, 0.0)
            read_err_count = 0

            while not self._stop_event.is_set():
                try:
                    raw = stream.read(chunk, exception_on_overflow=False)
                    read_err_count = 0
                except Exception:
                    if self._stop_event.is_set():
                        break
                    read_err_count += 1
                    if read_err_count >= self.MAX_READ_ERRORS_BEFORE_REOPEN:
                        read_err_count = 0
                        try:
                            stream.stop_stream()
                            stream.close()
                        except Exception:
                            pass
                        stream = None
                        try:
                            p.terminate()
                        except Exception:
                            pass
                        self._stop_event.wait(0.35)
                        if self._stop_event.is_set():
                            break
                        p = pyaudio.PyAudio()
                        try:
                            stream, new_sr, channels, new_chunk = self._open_loopback_stream(p)
                            if new_sr != sample_rate or new_chunk != chunk:
                                sample_rate, chunk = new_sr, new_chunk
                                dsp = self._make_dsp(sample_rate=sample_rate, chunk=chunk)
                        except Exception:
                            self._stop_event.wait(0.6)
                            continue
                    else:
                        self._stop_event.wait(0.015)
                    continue

                samples = np.frombuffer(raw, dtype=np.float32)
                if channels > 1:
                    samples = samples.reshape(-1, channels).mean(axis=1)
                if len(samples) == 0:
                    continue

                self._sync_dsp_if_dirty(dsp)

                now = time.monotonic()
                rgb, _level, bands, is_beat = dsp.process_chunk(samples, now=now)

                lum = max(rgb)
                if is_beat:
                    pending_beat = True
                    peak_rgb = rgb
                    peak_lum = lum
                elif not pending_beat and lum >= peak_lum:
                    peak_rgb = rgb
                    peak_lum = lum
                peak_bands = (
                    max(peak_bands[0], bands[0]),
                    max(peak_bands[1], bands[1]),
                    max(peak_bands[2], bands[2]),
                )

                if now - last_emit_ts < min_interval:
                    continue
                last_emit_ts = now

                if self._on_bands:
                    self._on_bands(peak_bands[0], peak_bands[1], peak_bands[2], pending_beat)
                if self._on_bpm and abs(dsp.bpm - last_bpm_sent) >= 0.5:
                    last_bpm_sent = dsp.bpm
                    self._on_bpm(dsp.bpm)
                self._on_color(*peak_rgb)

                pending_beat = False
                peak_lum = -1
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
            if p is not None:
                try:
                    p.terminate()
                except Exception:
                    pass
