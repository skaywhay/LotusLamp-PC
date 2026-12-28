from __future__ import annotations

import colorsys
import math
import time

from PySide6.QtCore import QObject, QTimer, Signal

SOFTWARE_EFFECTS: tuple[str, ...] = ("breathing", "candle", "gradient", "tv_sim")


def compute_software_effect_frame(
    mode: str,
    elapsed: float,
    speed: int,
    color_a: tuple[int, int, int],
    color_b: tuple[int, int, int],
) -> tuple[int, int, int]:
    """Pure deterministic frame generator for 25 Hz software LED effects."""
    spd = max(0.15, 0.2 + (max(0, min(100, int(speed))) / 100.0) * 2.2)
    t = elapsed * spd

    if mode == "breathing":
        # Smooth raised-cosine breathing between 10% and 100%
        wave = 0.5 - 0.5 * math.cos(t * 1.6)
        scale = 0.10 + 0.90 * (wave ** 1.6)
        return (
            int(round(color_a[0] * scale)),
            int(round(color_a[1] * scale)),
            int(round(color_a[2] * scale)),
        )

    if mode == "candle":
        # Multi-harmonic warm organic flicker (deterministic pseudo-noise)
        flicker = (
            0.55
            + 0.20 * math.sin(t * 5.3)
            + 0.13 * math.sin(t * 11.7 + 1.2)
            + 0.08 * math.sin(t * 23.1 + 2.4)
            + 0.04 * math.cos(t * 37.0)
        )
        flicker = max(0.28, min(1.0, flicker))
        warm_shift = 0.5 + 0.5 * math.sin(t * 3.1)
        r = int(min(255, round(255 * flicker)))
        g = int(min(255, round((95 + 48 * warm_shift) * flicker)))
        b = int(min(255, round((12 + 16 * warm_shift) * flicker)))
        return r, g, b

    if mode == "gradient":
        # Smooth ping-pong crossfade between color_a and color_b
        mix = 0.5 - 0.5 * math.cos(t * 1.1)
        return (
            int(round(color_a[0] + (color_b[0] - color_a[0]) * mix)),
            int(round(color_a[1] + (color_b[1] - color_a[1]) * mix)),
            int(round(color_a[2] + (color_b[2] - color_a[2]) * mix)),
        )

    # tv_sim: simulated television room light (cool whites, blues, occasional warm scene cut)
    scene_phase = t * 0.7
    hue_wave = (
        0.58
        + 0.10 * math.sin(scene_phase * 2.3)
        + 0.06 * math.sin(scene_phase * 5.7)
        + (0.45 if math.sin(scene_phase * 1.13) > 0.78 else 0.0)
    ) % 1.0
    sat = max(0.15, min(0.75, 0.35 + 0.25 * math.sin(scene_phase * 3.9 + 0.7)))
    val = max(0.25, min(1.0, 0.62 + 0.22 * math.sin(scene_phase * 6.4) + 0.12 * math.cos(scene_phase * 13.0)))
    rf, gf, bf = colorsys.hsv_to_rgb(hue_wave, sat, val)
    return int(round(rf * 255)), int(round(gf * 255)), int(round(bf * 255))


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
        self._started_at: float = 0.0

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
        self._started_at = time.monotonic()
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
        elapsed = time.monotonic() - self._started_at
        r, g, b = compute_software_effect_frame(
            self._mode,
            elapsed,
            self._speed,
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
