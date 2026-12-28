from __future__ import annotations

import colorsys
import threading
import time
from typing import Callable

import mss
import numpy as np

CAPTURE_ZONES: dict[str, str] = {
    "edges": "Края экрана (классический Ambilight)",
    "full": "Весь экран (без панели задач)",
    "center": "Центр экрана (для фильмов и игр)",
}


def list_monitors() -> list[dict]:
    """Return list of physical monitors (1-based indices for mss)."""
    monitors: list[dict] = []
    with mss.mss() as sct:
        for idx, mon in enumerate(sct.monitors[1:], start=1):
            monitors.append({
                "index": idx,
                "label": f"Монитор {idx} ({mon['width']}x{mon['height']})",
                "width": mon["width"],
                "height": mon["height"],
            })
    return monitors


def _rgb_to_hsv_np(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized RGB [0..1] (N, 3) -> H, S, V in [0..1]."""
    r = rgb[:, 0]
    g = rgb[:, 1]
    b = rgb[:, 2]
    maxc = np.maximum(np.maximum(r, g), b)
    minc = np.minimum(np.minimum(r, g), b)
    delta = maxc - minc

    v = maxc
    s = np.where(maxc > 1e-6, delta / np.maximum(maxc, 1e-6), 0.0)

    h = np.zeros_like(maxc)
    nz = delta > 1e-6
    inv_d = np.where(nz, 1.0 / np.maximum(delta, 1e-6), 0.0)

    mask_r = nz & (maxc == r)
    mask_g = nz & (maxc == g) & (~mask_r)
    mask_b = nz & (~mask_r) & (~mask_g)

    h[mask_r] = ((g[mask_r] - b[mask_r]) * inv_d[mask_r]) % 6.0
    h[mask_g] = ((b[mask_g] - r[mask_g]) * inv_d[mask_g]) + 2.0
    h[mask_b] = ((r[mask_b] - g[mask_b]) * inv_d[mask_b]) + 4.0
    h = (h / 6.0) % 1.0
    return h, s, v


class AmbilightWorker(threading.Thread):
    """Captures screen color in real time using dominant vibrant color extraction."""

    MAX_CAPTURE_RETRIES = 5

    def __init__(
        self,
        on_color: Callable[[int, int, int], None],
        on_error: Callable[[str], None] | None = None,
        on_stopped: Callable[[], None] | None = None,
        on_fps: Callable[[float], None] | None = None,
        monitor_index: int = 1,
        zone: str = "edges",
        fps: int = 20,
        smoothing: float = 0.35,
        saturation: float = 1.45,
        brightness: float = 1.0,
        min_brightness: float = 0.03,
        black_screen_off_sec: int = 0,
    ) -> None:
        super().__init__(name="AmbilightWorker", daemon=True)
        self._on_color = on_color
        self._on_error = on_error
        self._on_stopped = on_stopped
        self._on_fps = on_fps
        self._stop_event = threading.Event()
        self._lock = threading.Lock()

        self._monitor_index = max(1, int(monitor_index))
        self._zone = zone if zone in CAPTURE_ZONES else "edges"
        self._fps = max(5, min(25, int(fps)))
        self._smoothing = max(0.0, min(0.9, float(smoothing)))
        self._saturation = max(0.5, min(2.5, float(saturation)))
        self._brightness = max(0.1, min(1.0, float(brightness)))
        self._min_brightness = max(0.0, min(0.3, float(min_brightness)))
        self._black_screen_off_sec = max(0, min(60, int(black_screen_off_sec)))

        self._prev_rgb: np.ndarray | None = None
        self._dark_since: float | None = None

    def update_settings(
        self,
        monitor_index: int | None = None,
        zone: str | None = None,
        fps: int | None = None,
        smoothing: float | None = None,
        saturation: float | None = None,
        brightness: float | None = None,
        min_brightness: float | None = None,
        black_screen_off_sec: int | None = None,
    ) -> None:
        with self._lock:
            if monitor_index is not None:
                self._monitor_index = max(1, int(monitor_index))
            if zone is not None and zone in CAPTURE_ZONES:
                self._zone = zone
            if fps is not None:
                self._fps = max(5, min(25, int(fps)))
            if smoothing is not None:
                self._smoothing = max(0.0, min(0.9, float(smoothing)))
            if saturation is not None:
                self._saturation = max(0.5, min(2.5, float(saturation)))
            if brightness is not None:
                self._brightness = max(0.1, min(1.0, float(brightness)))
            if min_brightness is not None:
                self._min_brightness = max(0.0, min(0.3, float(min_brightness)))
            if black_screen_off_sec is not None:
                self._black_screen_off_sec = max(0, min(60, int(black_screen_off_sec)))

    def stop(self) -> None:
        self._stop_event.set()

    @staticmethod
    def _sample_zone(frame_bgra: np.ndarray, zone: str) -> np.ndarray:
        """Return sampled pixels as (N, 3) float32 RGB in [0..1] from a full BGRA frame."""
        h, w = frame_bgra.shape[:2]
        if zone == "edges" and h >= 16 and w >= 16:
            h_end = max(2, int(h * 0.96))
            bh = max(1, int(h * 0.18))
            bw = max(1, int(w * 0.18))
            stride = 6 if (h >= 120 and w >= 120) else 2
            top = frame_bgra[:bh:stride, ::stride, :3].reshape(-1, 3)
            bot_start = max(0, h_end - bh)
            bot = frame_bgra[bot_start:h_end:stride, ::stride, :3].reshape(-1, 3)
            mid_end = max(bh, bot_start)
            left = frame_bgra[bh:mid_end:stride, :bw:stride, :3].reshape(-1, 3)
            right = frame_bgra[bh:mid_end:stride, max(0, w - bw)::stride, :3].reshape(-1, 3)
            bgr = np.concatenate([top, bot, left, right], axis=0)
        elif zone == "center" and h >= 16 and w >= 16:
            y0, y1 = int(h * 0.20), max(int(h * 0.20) + 1, int(h * 0.80))
            x0, x1 = int(w * 0.20), max(int(w * 0.20) + 1, int(w * 0.80))
            stride = 6 if (h >= 120 and w >= 120) else 2
            bgr = frame_bgra[y0:y1:stride, x0:x1:stride, :3].reshape(-1, 3)
        else:
            h_cut = max(1, int(h * 0.95)) if h >= 20 else h
            stride = 8 if (h >= 120 and w >= 120) else 1
            bgr = frame_bgra[:h_cut:stride, ::stride, :3].reshape(-1, 3)

        if bgr.size == 0:
            bgr = frame_bgra[::8, ::8, :3].reshape(-1, 3)
        return (bgr[:, ::-1].astype(np.float32)) / 255.0

    @classmethod
    def _grab_zone_rgb(cls, sct: mss.mss, monitor: dict, zone: str) -> np.ndarray:
        """Capture only the required screen region(s) to cut BitBlt memory bandwidth."""
        left = int(monitor["left"])
        top = int(monitor["top"])
        w = int(monitor["width"])
        h = int(monitor["height"])

        if zone == "edges" and h >= 32 and w >= 32:
            h_end = max(4, int(h * 0.96))
            bh = max(2, int(h * 0.18))
            bw = max(2, int(w * 0.18))
            bot_start = max(bh, h_end - bh)
            mid_h = max(0, bot_start - bh)
            stride = 6 if (h >= 120 and w >= 120) else 2

            rects = [
                {"left": left, "top": top, "width": w, "height": bh},
                {"left": left, "top": top + bot_start, "width": w, "height": max(1, h_end - bot_start)},
            ]
            if mid_h >= 2:
                rects.append({"left": left, "top": top + bh, "width": bw, "height": mid_h})
                rects.append({"left": left + max(0, w - bw), "top": top + bh, "width": bw, "height": mid_h})

            parts = []
            for rect in rects:
                arr = np.asarray(sct.grab(rect))
                parts.append(arr[::stride, ::stride, :3].reshape(-1, 3))
            bgr = np.concatenate(parts, axis=0)
            return (bgr[:, ::-1].astype(np.float32)) / 255.0

        if zone == "center" and h >= 32 and w >= 32:
            y0, y1 = int(h * 0.20), max(int(h * 0.20) + 2, int(h * 0.80))
            x0, x1 = int(w * 0.20), max(int(w * 0.20) + 2, int(w * 0.80))
            stride = 6 if (h >= 120 and w >= 120) else 2
            rect = {"left": left + x0, "top": top + y0, "width": x1 - x0, "height": y1 - y0}
            arr = np.asarray(sct.grab(rect))
            bgr = arr[::stride, ::stride, :3].reshape(-1, 3)
            return (bgr[:, ::-1].astype(np.float32)) / 255.0

        # Full screen (minus bottom taskbar strip)
        h_cut = max(2, int(h * 0.95)) if h >= 20 else h
        rect = {"left": left, "top": top, "width": w, "height": h_cut}
        arr = np.asarray(sct.grab(rect))
        stride = 8 if (h >= 120 and w >= 120) else 1
        bgr = arr[::stride, ::stride, :3].reshape(-1, 3)
        return (bgr[:, ::-1].astype(np.float32)) / 255.0

    @classmethod
    def _compute_color_from_rgb(
        cls,
        rgb: np.ndarray,
        saturation: float = 1.45,
        brightness: float = 1.0,
        min_brightness: float = 0.03,
    ) -> tuple[np.ndarray, bool]:
        if rgb.shape[0] == 0:
            val = min_brightness * 255.0
            return np.array([val, val, val], dtype=np.float32), True

        h, s, v = _rgb_to_hsv_np(rgb)

        # Filter out black letterbox bars when there are enough lit pixels
        lit_mask = v > 0.06
        lit_ratio = float(lit_mask.mean())
        if lit_ratio <= 0.04:
            # Genuinely dark / black scene
            dark_mean = rgb.mean(axis=0)
            r, g, b = dark_mean.tolist()
            dh, ds, dv = colorsys.rgb_to_hsv(r, g, b)
            v_out = max(min_brightness, (dv ** 1.85) * brightness)
            nr, ng, nb = colorsys.hsv_to_rgb(dh, min(1.0, ds * saturation), v_out)
            return np.array([nr * 255.0, ng * 255.0, nb * 255.0], dtype=np.float32), True

        rgb_lit = rgb[lit_mask]
        h_lit = h[lit_mask]
        s_lit = s[lit_mask]
        v_lit = v[lit_mask]

        scene_mean = rgb_lit.mean(axis=0)

        # 36-bin Hue Histogram weighted by vibrancy (S^2 * V^1.2)
        weights = (s_lit ** 2.0) * (v_lit ** 1.2)
        bins = np.clip((h_lit * 36.0).astype(np.int32), 0, 35)
        hist = np.bincount(bins, weights=weights, minlength=36).astype(np.float32)
        smooth_hist = 0.25 * np.roll(hist, 1) + 0.50 * hist + 0.25 * np.roll(hist, -1)

        dom_bin = int(np.argmax(smooth_hist))
        dist = np.minimum(np.abs(bins - dom_bin), 36 - np.abs(bins - dom_bin))
        cluster_mask = (dist <= 1) & (weights > 0.01)

        if cluster_mask.any():
            c_weights = weights[cluster_mask]
            dom_rgb = np.average(rgb_lit[cluster_mask], axis=0, weights=c_weights)
        else:
            dom_rgb = scene_mean

        # Blend dominant vibrant color with scene mean based on overall scene colorfulness
        chroma_strength = float(np.clip(s_lit.mean() * 2.5, 0.0, 1.0))
        blended = dom_rgb * chroma_strength + scene_mean * (1.0 - chroma_strength)

        r, g, b = np.clip(blended, 0.0, 1.0).tolist()
        oh, os, ov = colorsys.rgb_to_hsv(r, g, b)
        os = min(1.0, os * saturation)
        # Perceptual LED gamma curve so dark scenes dim naturally and hues stay rich
        ov_gamma = max(min_brightness, (ov ** 1.85) * brightness)
        nr, ng, nb = colorsys.hsv_to_rgb(oh, os, ov_gamma)
        return np.array([nr * 255.0, ng * 255.0, nb * 255.0], dtype=np.float32), False

    @classmethod
    def _compute_color(
        cls,
        frame_bgra: np.ndarray,
        zone: str = "edges",
        saturation: float = 1.45,
        brightness: float = 1.0,
        min_brightness: float = 0.03,
    ) -> np.ndarray:
        rgb = cls._sample_zone(frame_bgra, zone)
        color, _is_dark = cls._compute_color_from_rgb(
            rgb,
            saturation=saturation,
            brightness=brightness,
            min_brightness=min_brightness,
        )
        return color

    def run(self) -> None:
        sct = None
        try:
            sct = mss.mss()
            consec_errors = 0
            fps_frames = 0
            fps_window_start = time.monotonic()

            while not self._stop_event.is_set():
                t0 = time.monotonic()
                with self._lock:
                    mon_idx = self._monitor_index
                    zone = self._zone
                    fps = self._fps
                    smoothing = self._smoothing
                    saturation = self._saturation
                    brightness = self._brightness
                    min_brightness = self._min_brightness
                    black_off_sec = self._black_screen_off_sec

                try:
                    monitors = sct.monitors
                    if len(monitors) <= 1:
                        raise RuntimeError("No active display monitors")
                    if mon_idx >= len(monitors):
                        mon_idx = 1
                    monitor = monitors[mon_idx]
                    rgb_samples = self._grab_zone_rgb(sct, monitor, zone)
                    consec_errors = 0
                except Exception as grab_exc:
                    consec_errors += 1
                    try:
                        sct.close()
                    except Exception:
                        pass
                    if consec_errors > self.MAX_CAPTURE_RETRIES:
                        raise grab_exc
                    self._stop_event.wait(0.25)
                    if self._stop_event.is_set():
                        break
                    sct = mss.mss()
                    continue

                target, is_dark = self._compute_color_from_rgb(
                    rgb_samples,
                    saturation=saturation,
                    brightness=brightness,
                    min_brightness=min_brightness,
                )

                now = time.monotonic()
                if is_dark:
                    if self._dark_since is None:
                        self._dark_since = now
                    if black_off_sec > 0 and (now - self._dark_since) >= black_off_sec:
                        target = np.zeros(3, dtype=np.float32)
                else:
                    self._dark_since = None

                if self._prev_rgb is None:
                    smoothed = target
                else:
                    diff = float(np.linalg.norm(target - self._prev_rgb) / 441.67295)
                    alpha = min(0.92, (1.0 - smoothing) + diff * 0.65)
                    smoothed = self._prev_rgb * (1.0 - alpha) + target * alpha
                self._prev_rgb = smoothed

                r, g, b = (int(np.clip(c, 0, 255)) for c in smoothed)
                self._on_color(r, g, b)

                fps_frames += 1
                fps_elapsed = now - fps_window_start
                if fps_elapsed >= 0.5:
                    if self._on_fps:
                        try:
                            self._on_fps(fps_frames / fps_elapsed)
                        except Exception:
                            pass
                    fps_frames = 0
                    fps_window_start = now

                frame_time = 1.0 / fps
                sleep_time = frame_time - (time.monotonic() - t0)
                if sleep_time > 0:
                    self._stop_event.wait(sleep_time)
        except Exception as exc:
            if self._on_error:
                self._on_error(f"Ошибка Ambilight: {exc}")
        finally:
            if sct is not None:
                try:
                    sct.close()
                except Exception:
                    pass
            if self._on_stopped:
                try:
                    self._on_stopped()
                except Exception:
                    pass
