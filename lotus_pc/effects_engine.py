from __future__ import annotations

import colorsys
import math
import time

from PySide6.QtCore import QObject, QTimer, Signal

SOFTWARE_EFFECTS: tuple[str, ...] = (
    "breathing",
    "candle",
    "gradient",
    "tv_sim",
    "aurora",
    "thunderstorm",
    "ocean",
    "sunset",
    "cyberpunk",
    "party",
)

_AURORA_STOPS: tuple[tuple[float, float, float], ...] = (
    (15.0, 255.0, 130.0),
    (0.0, 215.0, 230.0),
    (115.0, 45.0, 255.0),
    (210.0, 40.0, 185.0),
    (15.0, 255.0, 130.0),
)

_OCEAN_STOPS: tuple[tuple[float, float, float], ...] = (
    (0.0, 35.0, 175.0),
    (0.0, 110.0, 235.0),
    (0.0, 215.0, 220.0),
    (45.0, 245.0, 190.0),
    (0.0, 110.0, 235.0),
    (0.0, 35.0, 175.0),
)

_SUNSET_STOPS: tuple[tuple[float, float, float], ...] = (
    (255.0, 165.0, 25.0),
    (255.0, 85.0, 35.0),
    (225.0, 25.0, 55.0),
    (165.0, 25.0, 145.0),
    (55.0, 25.0, 135.0),
    (225.0, 60.0, 45.0),
    (255.0, 165.0, 25.0),
)

_CYBERPUNK_STOPS: tuple[tuple[float, float, float], ...] = (
    (255.0, 0.0, 125.0),
    (140.0, 0.0, 255.0),
    (0.0, 245.0, 255.0),
    (255.0, 0.0, 125.0),
)

_TV_SCENES: tuple[tuple[float, float, float], ...] = (
    (165.0, 205.0, 255.0),  # cool daylight / blue sky
    (235.0, 240.0, 255.0),  # bright news / studio
    (255.0, 185.0, 115.0),  # warm indoor dialogue
    (55.0, 85.0, 145.0),    # dark thriller / night scene
    (255.0, 135.0, 75.0),   # action / fire glow
    (115.0, 195.0, 240.0),  # sci-fi / ocean scene
    (210.0, 215.0, 235.0),  # neutral cinema
)


def _speed_factor(speed: int) -> float:
    return max(0.15, 0.2 + (max(0, min(100, int(speed))) / 100.0) * 2.2)


def _clamp_rgb(r: float, g: float, b: float) -> tuple[int, int, int]:
    return (
        max(0, min(255, int(round(r)))),
        max(0, min(255, int(round(g)))),
        max(0, min(255, int(round(b)))),
    )


def _lerp_palette(
    stops: tuple[tuple[float, float, float], ...],
    phase: float,
    scale: float = 1.0,
) -> tuple[int, int, int]:
    t = (phase % 1.0) * (len(stops) - 1)
    idx = int(t)
    frac = t - idx
    # Smoothstep easing between palette stops for silky transitions
    frac = frac * frac * (3.0 - 2.0 * frac)
    c0 = stops[idx]
    c1 = stops[min(idx + 1, len(stops) - 1)]
    s = max(0.0, min(1.0, float(scale)))
    return _clamp_rgb(
        (c0[0] + (c1[0] - c0[0]) * frac) * s,
        (c0[1] + (c1[1] - c0[1]) * frac) * s,
        (c0[2] + (c1[2] - c0[2]) * frac) * s,
    )


def _lerp_hsv(
    rgb_a: tuple[int, int, int],
    rgb_b: tuple[int, int, int],
    mix: float,
) -> tuple[int, int, int]:
    """Perceptual shortest-arc HSV interpolation (prevents muddy grey midpoints)."""
    m = max(0.0, min(1.0, float(mix)))
    ha, sa, va = colorsys.rgb_to_hsv(rgb_a[0] / 255.0, rgb_a[1] / 255.0, rgb_a[2] / 255.0)
    hb, sb, vb = colorsys.rgb_to_hsv(rgb_b[0] / 255.0, rgb_b[1] / 255.0, rgb_b[2] / 255.0)
    if sa < 1e-4:
        ha = hb
    elif sb < 1e-4:
        hb = ha
    dh = (hb - ha + 0.5) % 1.0 - 0.5
    h = (ha + dh * m) % 1.0
    s = sa + (sb - sa) * m
    v = va + (vb - va) * m
    rf, gf, bf = colorsys.hsv_to_rgb(h, s, v)
    return _clamp_rgb(rf * 255.0, gf * 255.0, bf * 255.0)


def compute_software_effect_phase(
    mode: str,
    t: float,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
) -> tuple[int, int, int]:
    """Pure deterministic frame generator given accumulated phase t."""
    if mode == "breathing":
        # Organic breathing curve with soft deep trough and gentle hold at peak
        raw = 0.5 - 0.5 * math.cos(t * 1.45)
        shaped = raw * raw * (3.0 - 2.0 * raw)
        scale = 0.08 + 0.92 * (shaped ** 1.45)
        return _clamp_rgb(color_a[0] * scale, color_a[1] * scale, color_a[2] * scale)

    if mode == "candle":
        # Philips Hue-style blackbody warm-dimming flame with organic draft dips
        flicker = (
            0.62
            + 0.17 * math.sin(t * 4.7)
            + 0.11 * math.sin(t * 11.3 + 1.1)
            + 0.07 * math.sin(t * 21.9 + 2.3)
            + 0.04 * math.cos(t * 35.4)
        )
        # Occasional gentle draft dip (ember glow)
        draft = 0.5 + 0.5 * math.sin(t * 1.7 + math.sin(t * 0.65))
        if draft < 0.22:
            flicker -= (0.22 - draft) * 0.95
        flicker = max(0.26, min(1.0, flicker))
        # Blackbody color shift: warmer/deeper red at low brightness, golden amber at high flame
        temp = max(0.0, min(1.0, (flicker - 0.26) / 0.74))
        r = 255.0 * flicker
        g = (58.0 + 90.0 * (temp ** 1.25)) * flicker
        b = (4.0 + 24.0 * (temp ** 2.1)) * flicker
        return _clamp_rgb(r, g, b)

    if mode == "gradient":
        # Smooth perceptual HSV ping-pong crossfade between color_a and color_b
        mix = 0.5 - 0.5 * math.cos(t * 0.95)
        return _lerp_hsv(color_a, color_b, mix)

    if mode == "aurora":
        # Slow ethereal northern lights drift with subtle ribbon shimmer
        phase = (t * 0.055 + 0.04 * math.sin(t * 0.37)) % 1.0
        shimmer = 0.64 + 0.22 * math.sin(t * 0.95) + 0.14 * math.sin(t * 2.15 + 0.8)
        return _lerp_palette(_AURORA_STOPS, phase, scale=max(0.45, min(1.0, shimmer)))

    if mode == "thunderstorm":
        # Deep stormy sky with periodic multi-strike white-blue lightning arcs
        sky_wave = 0.5 + 0.5 * math.sin(t * 0.55)
        sky_r = 12.0 + 12.0 * sky_wave
        sky_g = 22.0 + 16.0 * sky_wave
        sky_b = 64.0 + 34.0 * sky_wave

        # Deterministic irregular storm cycle (~5.2 phase units per lightning sequence)
        cycle = t % 5.2
        bolt = 0.0
        # Double/triple jagged strike near cycle 0.6..1.35 and secondary rumble near 3.4
        if 0.60 <= cycle < 0.78:
            bolt = math.exp(-((cycle - 0.63) / 0.055) ** 2)
        elif 0.82 <= cycle < 1.15:
            bolt = 0.85 * math.exp(-((cycle - 0.87) / 0.075) ** 2)
        elif 1.15 <= cycle < 1.38:
            bolt = 0.45 * math.exp(-((cycle - 1.18) / 0.07) ** 2)
        elif 3.40 <= cycle < 3.62:
            bolt = 0.65 * math.exp(-((cycle - 3.44) / 0.06) ** 2)

        bolt = max(0.0, min(1.0, bolt))
        r = sky_r + (235.0 - sky_r) * bolt
        g = sky_g + (245.0 - sky_g) * bolt
        b = sky_b + (255.0 - sky_b) * bolt
        return _clamp_rgb(r, g, b)

    if mode == "ocean":
        # Hypnotic rolling ocean swells with wave-crest brightness modulation
        phase = (t * 0.065 + 0.05 * math.sin(t * 0.42)) % 1.0
        swell = 0.62 + 0.28 * (0.5 + 0.5 * math.sin(t * 0.85)) + 0.10 * math.sin(t * 1.9 + 1.1)
        return _lerp_palette(_OCEAN_STOPS, phase, scale=max(0.42, min(1.0, swell)))

    if mode == "sunset":
        # Slow golden-hour to dusk twilight cycle
        phase = (t * 0.045) % 1.0
        warmth = 0.78 + 0.22 * (0.5 + 0.5 * math.sin(t * 0.48))
        return _lerp_palette(_SUNSET_STOPS, phase, scale=warmth)

    if mode == "cyberpunk":
        # High-saturation neon city glow with subtle neon-sign voltage hum/micro-flicker
        phase = (t * 0.095 + 0.03 * math.sin(t * 1.7)) % 1.0
        flicker = 1.0
        glitch_gate = math.sin(t * 3.7) * math.sin(t * 17.3)
        if glitch_gate > 0.88:
            flicker = 0.35
        elif glitch_gate > 0.78:
            flicker = 0.72
        else:
            flicker = 0.88 + 0.12 * (0.5 + 0.5 * math.sin(t * 5.2))
        return _lerp_palette(_CYBERPUNK_STOPS, phase, scale=flicker)

    if mode == "party":
        # Auto-rhythm club show: golden-ratio neon jumps + sharp beat flash + 8-beat white strobe
        beat_pos = t * 2.2
        beat_idx = int(beat_pos)
        frac = beat_pos - beat_idx
        if beat_idx % 8 == 7 and frac < 0.55:
            # Crisp 3-pulse white strobe accent at end of 8-beat bar
            strobe_on = int(frac * 12.0) % 2 == 0
            if strobe_on:
                return 255, 255, 255
            return 25, 0, 45
        hue = (beat_idx * 0.381966) % 1.0
        env = max(0.08, math.exp(-frac * 4.2))
        rf, gf, bf = colorsys.hsv_to_rgb(hue, 1.0, env)
        r, g, b = rf * 255.0, gf * 255.0, bf * 255.0
        if frac < 0.09:
            # Brief white-hot impact flash on synthetic downbeat
            r = r * 0.72 + 255.0 * 0.28
            g = g * 0.72 + 255.0 * 0.28
            b = b * 0.72 + 255.0 * 0.28
        return _clamp_rgb(r, g, b)

    # tv_sim: realistic simulated television with scene cuts and subtle motion flicker
    scene_pos = t * 0.36
    scene_idx = int(scene_pos)
    frac = scene_pos - scene_idx
    c_cur = _TV_SCENES[scene_idx % len(_TV_SCENES)]
    c_prev = _TV_SCENES[(scene_idx - 1) % len(_TV_SCENES)]
    # Quick cut blend over first 12% of scene
    blend = min(1.0, frac / 0.12) if frac < 0.12 else 1.0
    r = c_prev[0] + (c_cur[0] - c_prev[0]) * blend
    g = c_prev[1] + (c_cur[1] - c_prev[1]) * blend
    b = c_prev[2] + (c_cur[2] - c_prev[2]) * blend
    motion = 0.78 + 0.14 * math.sin(t * 4.8) + 0.08 * math.cos(t * 11.4 + 0.6)
    motion = max(0.35, min(1.05, motion))
    return _clamp_rgb(r * motion, g * motion, b * motion)


def compute_software_effect_frame(
    mode: str,
    elapsed: float,
    speed: int,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
) -> tuple[int, int, int]:
    """Pure deterministic frame generator for 25 Hz software LED effects."""
    t = elapsed * _speed_factor(speed)
    return compute_software_effect_phase(mode, t, color_a, color_b)


class SoftwareEffectsEngine(QObject):
    """QTimer-driven 25 Hz software effects engine streaming via BLEController._color_pump."""

    color_ready = Signal(int, int, int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.setInterval(40)  # 25 Hz
        self._timer.timeout.connect(self._on_tick)

        self._mode: str | None = None
        self._color_a: tuple[int, int, int] = (255, 80, 0)
        self._color_b: tuple[int, int, int] = (0, 180, 255)
        self._speed: int = 60
        self._phase: float = 0.0
        self._last_tick_ts: float = 0.0

    @property
    def is_running(self) -> bool:
        return self._timer.isActive() and self._mode is not None

    @property
    def mode(self) -> str | None:
        return self._mode

    def start(
        self,
        mode: str,
        color_a: tuple[int, int, int],
        color_b: tuple[int, int, int] = (0, 180, 255),
        speed: int = 60,
    ) -> None:
        if mode not in SOFTWARE_EFFECTS:
            return
        self._mode = mode
        self._color_a = color_a
        self._color_b = color_b
        self._speed = max(0, min(100, int(speed)))
        self._phase = 0.0
        self._last_tick_ts = time.monotonic()
        if not self._timer.isActive():
            self._timer.start()
        self._on_tick()

    def update(
        self,
        color_a: tuple[int, int, int] | None = None,
        color_b: tuple[int, int, int] | None = None,
        speed: int | None = None,
    ) -> None:
        if color_a is not None:
            self._color_a = color_a
        if color_b is not None:
            self._color_b = color_b
        if speed is not None:
            self._speed = max(0, min(100, int(speed)))

    def stop(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
        self._mode = None

    def _on_tick(self) -> None:
        if self._mode is None:
            return
        now = time.monotonic()
        dt = min(0.2, max(0.0, now - self._last_tick_ts))
        self._last_tick_ts = now
        self._phase += dt * _speed_factor(self._speed)
        r, g, b = compute_software_effect_phase(
            self._mode,
            self._phase,
            self._color_a,
            self._color_b,
        )
        self.color_ready.emit(r, g, b)


class SleepTimerController(QObject):
    """Countdown sleep timer with smooth brightness fade-out and automatic power-off."""

    tick = Signal(int)  # remaining seconds
    brightness_scale = Signal(float)  # 1.0 -> 0.05
    finished = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._on_tick)

        self._total_seconds: int = 0
        self._remaining_seconds: int = 0

    @property
    def is_active(self) -> bool:
        return self._timer.isActive() and self._remaining_seconds > 0

    @property
    def remaining_seconds(self) -> int:
        return self._remaining_seconds

    def start(self, minutes: int) -> None:
        mins = max(1, min(60, int(minutes)))
        self._total_seconds = mins * 60
        self._remaining_seconds = self._total_seconds
        self._timer.start()
        self.tick.emit(self._remaining_seconds)

    def cancel(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
        self._remaining_seconds = 0
        self._total_seconds = 0
        self.tick.emit(0)

    def _on_tick(self) -> None:
        self._remaining_seconds = max(0, self._remaining_seconds - 1)
        self.tick.emit(self._remaining_seconds)
        if self._remaining_seconds <= 0:
            self._timer.stop()
            self.finished.emit()
            return
        if self._total_seconds > 0:
            frac = self._remaining_seconds / float(self._total_seconds)
            self.brightness_scale.emit(max(0.05, min(1.0, frac)))
