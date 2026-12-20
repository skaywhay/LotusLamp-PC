from __future__ import annotations

from collections import deque
import colorsys
import threading
import time
from typing import Callable

import numpy as np
import pyaudiowpatch as pyaudio

AUDIO_MODES: dict[str, str] = {
    "kick_flash": "Ударный бит (Рекомендуется)",
    "beat_color": "Смена цвета на бит",
    "bass_pulse": "Плавный бас",
    "spectrum": "Спектр RGB (Бас / Средние / Верха)",
    "club_strobe": "Клубный драйв (Кик + Хай-хэт)",
}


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
    ) -> None:
        self.sample_rate = max(8000, int(sample_rate))
        self.chunk = max(256, int(chunk))
        self.mode = mode if mode in AUDIO_MODES else "kick_flash"
        self.sensitivity = max(0.3, min(4.0, float(sensitivity)))
        self.reactivity = max(0.2, min(1.0, float(reactivity)))

        self._ring = np.zeros(self.FFT_SIZE, dtype=np.float32)
        self._window = np.hanning(self.FFT_SIZE).astype(np.float32)
        freqs = np.fft.rfftfreq(self.FFT_SIZE, d=1.0 / self.sample_rate)

        self._sub_mask = (freqs >= 30.0) & (freqs < 115.0)
        self._bass_mask = (freqs >= 115.0) & (freqs < 300.0)
        self._mid_mask = (freqs >= 300.0) & (freqs < 2200.0)
        self._treble_mask = (freqs >= 2200.0) & (freqs <= 12000.0)

        # Per-band AGC peaks
        self._peak_sub = 0.04
        self._peak_mid = 0.03
        self._peak_treble = 0.02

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
    ) -> None:
        if mode is not None and mode in AUDIO_MODES:
            self.mode = mode
        if sensitivity is not None:
            self.sensitivity = max(0.3, min(4.0, float(sensitivity)))
        if reactivity is not None:
            self.reactivity = max(0.2, min(1.0, float(reactivity)))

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
        self._peak_sub = max(0.012, self._peak_sub * decay_agc, kick_e)
        self._peak_mid = max(0.010, self._peak_mid * decay_agc, mid_e)
        self._peak_treble = max(0.008, self._peak_treble * decay_agc, treble_e)

        sens = self.sensitivity
        react = self.reactivity

        n_bass = float(np.clip((kick_e / self._peak_sub) * sens * 0.72, 0.0, 1.0))
        n_mid = float(np.clip((mid_e / self._peak_mid) * sens * 0.72, 0.0, 1.0))
        n_treble = float(np.clip((treble_e / self._peak_treble) * sens * 0.72, 0.0, 1.0))

        # Spectral flux onset detector on sub-bass/kick
        flux = max(0.0, kick_e - self._prev_sub)
        self._prev_sub = kick_e
        self._flux_hist.append(flux)

        is_beat = False
        if len(self._flux_hist) >= 6:
            arr = np.fromiter(self._flux_hist, dtype=np.float32)
            thresh = float(arr.mean() + (1.65 - 0.35 * react) * arr.std())
        else:
            thresh = 0.015

        if (
            rms >= 0.0025
            and flux > max(thresh, 0.004)
            and kick_e > 0.008
            and (now - self._last_beat_ts) >= 0.14
        ):
            is_beat = True
            self._last_beat_ts = now
            self._beat_flash = 1.0
            self._beat_hue = (self._beat_hue + 0.31) % 1.0

        # Hi-hat / snare transient for club_strobe
        t_flux = max(0.0, treble_e - self._prev_treble)
        self._prev_treble = treble_e
        hat_triggered = rms >= 0.0025 and t_flux > self._peak_treble * 0.32 and treble_e > 0.005
        if hat_triggered:
            self._hat_flash = 1.0

        # Crispness decay scaled by chunk duration (skip decay on the exact trigger chunk so peaks hit 100%)
        step_scale = self.chunk / 512.0
        if not is_beat:
            flash_decay = (0.93 - 0.15 * react) ** step_scale
            self._beat_flash *= flash_decay
        if not hat_triggered:
            self._hat_flash *= (0.86 - 0.12 * react) ** step_scale

        level = float(np.clip(max(n_bass, n_mid * 0.85, n_treble * 0.75), 0.0, 1.0))

        # Silence gate
        if rms < 0.0015:
            self._beat_flash *= 0.6
            self._hat_flash *= 0.6
            n_bass = n_mid = n_treble = level = 0.0
            target = np.zeros(3, dtype=np.float32)
        else:
            gamma = 1.7 + 0.7 * react  # 1.84 .. 2.40 perceptual contrast curve
            mode = self.mode

            if mode == "kick_flash":
                self._hue = (self._hue + 0.0015 + (0.045 if is_beat else 0.0)) % 1.0
                raw_v = max(self._beat_flash, n_bass * 0.65)
                val = float(np.clip(raw_v ** gamma, 0.0, 1.0))
                r, g, b = colorsys.hsv_to_rgb(self._hue, 1.0, val)
                target = np.array([r * 255.0, g * 255.0, b * 255.0], dtype=np.float32)

            elif mode == "beat_color":
                raw_v = max(self._beat_flash, 0.18 + n_bass * 0.75)
                val = float(np.clip(raw_v ** (gamma * 0.85), 0.0, 1.0))
                r, g, b = colorsys.hsv_to_rgb(self._beat_hue, 1.0, val)
                target = np.array([r * 255.0, g * 255.0, b * 255.0], dtype=np.float32)

            elif mode == "bass_pulse":
                self._hue = (self._hue + 0.002 + n_mid * 0.004) % 1.0
                raw_v = max(n_bass * 0.92, self._beat_flash * 0.95)
                val = float(np.clip(raw_v ** gamma, 0.0, 1.0))
                r, g, b = colorsys.hsv_to_rgb(self._hue, 1.0, val)
                target = np.array([r * 255.0, g * 255.0, b * 255.0], dtype=np.float32)

            elif mode == "spectrum":
                # Keep colors saturated by applying gamma per band before mixing
                rv = (n_bass ** gamma) * 255.0
                gv = (n_mid ** gamma) * 255.0
                bv = (n_treble ** gamma) * 255.0
                # Suppress common white floor so bands look vivid instead of pastel
                floor_w = min(rv, gv, bv) * 0.55
                target = np.array([rv - floor_w, gv - floor_w, bv - floor_w], dtype=np.float32)

            else:  # club_strobe
                if self._hat_flash > 0.65 and self._beat_flash < 0.45:
                    # Crisp electric cyan-white hi-hat accent
                    val = float(np.clip(self._hat_flash ** 1.6, 0.0, 1.0))
                    target = np.array([150.0 * val, 235.0 * val, 255.0 * val], dtype=np.float32)
                else:
                    val = float(np.clip(max(self._beat_flash, n_bass * 0.5) ** (gamma * 1.05), 0.0, 1.0))
                    r, g, b = colorsys.hsv_to_rgb(self._beat_hue, 1.0, val)
                    target = np.array([r * 255.0, g * 255.0, b * 255.0], dtype=np.float32)

        # Very fast attack (near-instant on beats), reactivity-tuned smooth decay
        rising = target.max() > self._smooth_rgb.max()
        if is_beat and rising:
            attack_alpha = 0.96
        elif rising:
            attack_alpha = 0.85
        else:
            attack_alpha = 0.18 + 0.35 * react
        self._smooth_rgb = self._smooth_rgb * (1.0 - attack_alpha) + target * attack_alpha

        rgb_out = (
            int(np.clip(self._smooth_rgb[0], 0, 255)),
            int(np.clip(self._smooth_rgb[1], 0, 255)),
            int(np.clip(self._smooth_rgb[2], 0, 255)),
        )
        return rgb_out, level, (n_bass, n_mid, n_treble), is_beat


class AudioSyncWorker(threading.Thread):
    """Captures Windows WASAPI system loopback audio and drives LED strip colors."""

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
        device_index: int | None = None,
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
        self._device_index = device_index

    def update_settings(
        self,
        mode: str | None = None,
        sensitivity: float | None = None,
        reactivity: float | None = None,
    ) -> None:
        with self._lock:
            if mode is not None and mode in AUDIO_MODES:
                self._mode = mode
            if sensitivity is not None:
                self._sensitivity = max(0.3, min(4.0, float(sensitivity)))
            if reactivity is not None:
                self._reactivity = max(0.2, min(1.0, float(reactivity)))

    def stop(self) -> None:
        self._stop_event.set()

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

        # Try 512 frames (~10.6 ms) first, fall back to 1024 if driver rejects 512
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

    def run(self) -> None:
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
                    )

                now = time.monotonic()
                rgb, level, bands, is_beat = dsp.process_chunk(samples, now=now)

                # Hold transient beat peaks between BLE emission ticks so no beat is ever dropped
                lum = max(rgb)
                if is_beat:
                    pending_beat = True
                if lum >= peak_lum or pending_beat and is_beat:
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
