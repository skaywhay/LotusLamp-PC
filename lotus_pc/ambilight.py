from __future__ import annotations

import colorsys
import ctypes
from ctypes import wintypes
import os
import threading
import time
from typing import Any, Callable

CAPTURE_ZONES: dict[str, str] = {
    "edges": "Края экрана (классический Ambilight)",
    "full": "Весь экран (без панели задач)",
    "center": "Центр экрана (для фильмов и игр)",
}


def _get_np():
    import numpy as np

    return np


def _get_mss():
    import mss

    return mss


def _open_mss():
    mss_mod = _get_mss()
    factory = getattr(mss_mod, "MSS", None) or mss_mod.mss
    return factory()


def list_monitors() -> list[dict]:
    """Return list of physical monitors (1-based indices for mss)."""
    monitors: list[dict] = []
    with _open_mss() as sct:
        for idx, mon in enumerate(sct.monitors[1:], start=1):
            monitors.append({
                "index": idx,
                "label": f"Монитор {idx} ({mon['width']}x{mon['height']})",
                "width": mon["width"],
                "height": mon["height"],
            })
    return monitors


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _FastGDICapture:
    """Reusable low-overhead Win32 GDI StretchBlt capture into a tiny DIBSection."""

    SRCCOPY = 0x00CC0020
    COLORONCOLOR = 3

    def __init__(self, dst_w: int, dst_h: int) -> None:
        if os.name != "nt":
            raise OSError("FastGDICapture requires Windows")
        self.dst_w = int(dst_w)
        self.dst_h = int(dst_h)

        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

        self._user32.GetDC.argtypes = [wintypes.HWND]
        self._user32.GetDC.restype = wintypes.HDC
        self._user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        self._user32.ReleaseDC.restype = ctypes.c_int

        self._gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
        self._gdi32.CreateCompatibleDC.restype = wintypes.HDC
        self._gdi32.DeleteDC.argtypes = [wintypes.HDC]
        self._gdi32.DeleteDC.restype = wintypes.BOOL
        self._gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
        self._gdi32.SelectObject.restype = wintypes.HGDIOBJ
        self._gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        self._gdi32.DeleteObject.restype = wintypes.BOOL
        self._gdi32.SetStretchBltMode.argtypes = [wintypes.HDC, ctypes.c_int]
        self._gdi32.SetStretchBltMode.restype = ctypes.c_int
        self._gdi32.CreateDIBSection.argtypes = [
            wintypes.HDC,
            ctypes.c_void_p,
            wintypes.UINT,
            ctypes.POINTER(ctypes.c_void_p),
            wintypes.HANDLE,
            wintypes.DWORD,
        ]
        self._gdi32.CreateDIBSection.restype = wintypes.HBITMAP
        self._gdi32.StretchBlt.argtypes = [
            wintypes.HDC,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.HDC,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.DWORD,
        ]
        self._gdi32.StretchBlt.restype = wintypes.BOOL

        self._hdc_scr = self._user32.GetDC(None)
        if not self._hdc_scr:
            raise OSError("GetDC failed")
        self._hdc_mem = self._gdi32.CreateCompatibleDC(self._hdc_scr)
        if not self._hdc_mem:
            self._user32.ReleaseDC(None, self._hdc_scr)
            self._hdc_scr = None
            raise OSError("CreateCompatibleDC failed")

        bmi = _BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.biWidth = self.dst_w
        bmi.biHeight = -self.dst_h  # top-down DIB
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0

        bits = ctypes.c_void_p()
        self._hbmp = self._gdi32.CreateDIBSection(
            self._hdc_mem,
            ctypes.byref(bmi),
            0,
            ctypes.byref(bits),
            None,
            0,
        )
        if not self._hbmp or not bits.value:
            self._gdi32.DeleteDC(self._hdc_mem)
            self._user32.ReleaseDC(None, self._hdc_scr)
            self._hdc_mem = None
            self._hdc_scr = None
            raise OSError("CreateDIBSection failed")

        self._old_obj = self._gdi32.SelectObject(self._hdc_mem, self._hbmp)
        self._gdi32.SetStretchBltMode(self._hdc_mem, self.COLORONCOLOR)

        np = _get_np()
        buf_type = ctypes.c_uint8 * (self.dst_w * self.dst_h * 4)
        self._raw_buf = buf_type.from_address(bits.value)
        self.frame = np.ctypeslib.as_array(self._raw_buf).reshape((self.dst_h, self.dst_w, 4))

    def grab_rect(self, left: int, top: int, width: int, height: int) -> Any:
        ok = self._gdi32.StretchBlt(
            self._hdc_mem,
            0,
            0,
            self.dst_w,
            self.dst_h,
            self._hdc_scr,
            int(left),
            int(top),
            int(width),
            int(height),
            self.SRCCOPY,
        )
        if not ok:
            raise OSError("StretchBlt failed")
        return self.frame

    def close(self) -> None:
        if getattr(self, "_hdc_mem", None):
            if getattr(self, "_old_obj", None):
                try:
                    self._gdi32.SelectObject(self._hdc_mem, self._old_obj)
                except Exception:
                    pass
                self._old_obj = None
            if getattr(self, "_hbmp", None):
                try:
                    self._gdi32.DeleteObject(self._hbmp)
                except Exception:
                    pass
                self._hbmp = None
            try:
                self._gdi32.DeleteDC(self._hdc_mem)
            except Exception:
                pass
            self._hdc_mem = None
        if getattr(self, "_hdc_scr", None):
            try:
                self._user32.ReleaseDC(None, self._hdc_scr)
            except Exception:
                pass
            self._hdc_scr = None


def _rgb_to_hsv_np(rgb: Any) -> tuple[Any, Any, Any]:
    """Vectorized RGB [0..1] (N, 3) -> H, S, V in [0..1]."""
    np = _get_np()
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
    """Captures screen color in real time using fast downsampled GDI StretchBlt + idle throttling."""

    MAX_CAPTURE_RETRIES = 5
    STATIC_FRAMES_BEFORE_IDLE = 8
    IDLE_POLL_FPS = 5.0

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
        self._settings_dirty = True

        self._monitor_index = max(1, int(monitor_index))
        self._zone = zone if zone in CAPTURE_ZONES else "edges"
        self._fps = max(5, min(25, int(fps)))
        self._smoothing = max(0.0, min(0.9, float(smoothing)))
        self._saturation = max(0.5, min(2.5, float(saturation)))
        self._brightness = max(0.1, min(1.0, float(brightness)))
        self._min_brightness = max(0.0, min(0.3, float(min_brightness)))
        self._black_screen_off_sec = max(0, min(60, int(black_screen_off_sec)))

        self._prev_rgb: Any = None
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
            self._settings_dirty = True

    def stop(self) -> None:
        self._stop_event.set()

    @staticmethod
    def _sample_zone(frame_bgra: Any, zone: str) -> Any:
        """Return sampled pixels as (N, 3) float32 RGB in [0..1] from a BGRA frame."""
        np = _get_np()
        h, w = frame_bgra.shape[:2]
        if zone == "edges" and h >= 16 and w >= 16:
            h_end = max(2, int(h * 0.96))
            bh = max(1, int(h * 0.18))
            bw = max(1, int(w * 0.18))
            stride = 6 if (h >= 120 and w >= 120) else 2 if (h >= 96 and w >= 96) else 1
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
            stride = 6 if (h >= 120 and w >= 120) else 2 if (h >= 96 and w >= 96) else 1
            bgr = frame_bgra[y0:y1:stride, x0:x1:stride, :3].reshape(-1, 3)
        else:
            h_cut = max(1, int(h * 0.95)) if h >= 20 else h
            stride = 8 if (h >= 120 and w >= 120) else 1
            bgr = frame_bgra[:h_cut:stride, ::stride, :3].reshape(-1, 3)

        if bgr.size == 0:
            bgr = frame_bgra[::max(1, h // 8), ::max(1, w // 8), :3].reshape(-1, 3)
        return (bgr[:, ::-1].astype(np.float32)) / 255.0

    @classmethod
    def _grab_zone_rgb(cls, sct: Any, monitor: dict, zone: str) -> Any:
        """Capture only the required screen region(s) via mss (fallback path)."""
        np = _get_np()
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
            stride = 10 if (h >= 720 and w >= 1280) else 6 if (h >= 120 and w >= 120) else 2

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
            stride = 10 if (h >= 720 and w >= 1280) else 6 if (h >= 120 and w >= 120) else 2
            rect = {"left": left + x0, "top": top + y0, "width": x1 - x0, "height": y1 - y0}
            arr = np.asarray(sct.grab(rect))
            bgr = arr[::stride, ::stride, :3].reshape(-1, 3)
            return (bgr[:, ::-1].astype(np.float32)) / 255.0

        h_cut = max(2, int(h * 0.95)) if h >= 20 else h
        rect = {"left": left, "top": top, "width": w, "height": h_cut}
        arr = np.asarray(sct.grab(rect))
        stride = 12 if (h >= 720 and w >= 1280) else 8 if (h >= 120 and w >= 120) else 1
        bgr = arr[::stride, ::stride, :3].reshape(-1, 3)
        return (bgr[:, ::-1].astype(np.float32)) / 255.0

    @classmethod
    def _compute_color_from_rgb(
        cls,
        rgb: Any,
        saturation: float = 1.45,
        brightness: float = 1.0,
        min_brightness: float = 0.03,
    ) -> tuple[Any, bool]:
        np = _get_np()
        if rgb.shape[0] == 0:
            val = min_brightness * 255.0
            return np.array([val, val, val], dtype=np.float32), True

        h, s, v = _rgb_to_hsv_np(rgb)

        lit_mask = v > 0.06
        lit_ratio = float(lit_mask.mean())
        if lit_ratio <= 0.04:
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

        chroma_strength = float(np.clip(s_lit.mean() * 2.5, 0.0, 1.0))
        blended = dom_rgb * chroma_strength + scene_mean * (1.0 - chroma_strength)

        r, g, b = np.clip(blended, 0.0, 1.0).tolist()
        oh, os, ov = colorsys.rgb_to_hsv(r, g, b)
        os = min(1.0, os * saturation)
        ov_gamma = max(min_brightness, (ov ** 1.85) * brightness)
        nr, ng, nb = colorsys.hsv_to_rgb(oh, os, ov_gamma)
        return np.array([nr * 255.0, ng * 255.0, nb * 255.0], dtype=np.float32), False

    @classmethod
    def _compute_color(
        cls,
        frame_bgra: Any,
        zone: str = "edges",
        saturation: float = 1.45,
        brightness: float = 1.0,
        min_brightness: float = 0.03,
    ) -> Any:
        rgb = cls._sample_zone(frame_bgra, zone)
        color, _is_dark = cls._compute_color_from_rgb(
            rgb,
            saturation=saturation,
            brightness=brightness,
            min_brightness=min_brightness,
        )
        return color

    def run(self) -> None:
        np = _get_np()
        sct = None
        gdi: _FastGDICapture | None = None
        gdi_size: tuple[int, int] | None = None
        use_gdi = os.name == "nt"
        prev_sig: Any = None
        static_count = 0
        last_is_dark = False
        last_target: Any = None
        last_emitted_rgb: tuple[int, int, int] | None = None

        try:
            sct = _open_mss()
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
                    dirty = self._settings_dirty
                    self._settings_dirty = False

                if dirty:
                    prev_sig = None
                    static_count = 0

                frame_bgra = None
                rgb_samples = None
                try:
                    monitors = sct.monitors
                    if len(monitors) <= 1:
                        raise RuntimeError("No active display monitors")
                    if mon_idx >= len(monitors):
                        mon_idx = 1
                    monitor = monitors[mon_idx]

                    if use_gdi:
                        want_size = (64, 36) if zone == "center" else (96, 54)
                        if gdi is None or gdi_size != want_size:
                            if gdi is not None:
                                gdi.close()
                            try:
                                gdi = _FastGDICapture(*want_size)
                                gdi_size = want_size
                            except Exception:
                                gdi = None
                                gdi_size = None
                                use_gdi = False

                    if use_gdi and gdi is not None:
                        try:
                            ml, mt = int(monitor["left"]), int(monitor["top"])
                            mw, mh = int(monitor["width"]), int(monitor["height"])
                            if zone == "center" and mh >= 32 and mw >= 32:
                                y0 = int(mh * 0.20)
                                x0 = int(mw * 0.20)
                                cw = max(2, int(mw * 0.60))
                                ch = max(2, int(mh * 0.60))
                                frame_bgra = gdi.grab_rect(ml + x0, mt + y0, cw, ch)
                            else:
                                frame_bgra = gdi.grab_rect(ml, mt, mw, mh)
                        except Exception:
                            if gdi is not None:
                                gdi.close()
                                gdi = None
                                gdi_size = None
                            use_gdi = False
                            rgb_samples = self._grab_zone_rgb(sct, monitor, zone)
                    else:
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
                    sct = _open_mss()
                    continue

                now = time.monotonic()

                # Static-frame check to skip FFT/histogram & redundant BLE emits on idle desktop
                is_static = False
                if frame_bgra is not None:
                    sig = frame_bgra[::2, ::2, :3]
                    if prev_sig is not None and sig.shape == prev_sig.shape and not dirty:
                        diff_max = int(np.max(np.abs(sig.astype(np.int16) - prev_sig.astype(np.int16))))
                        if diff_max <= 2:
                            is_static = True
                    if not is_static:
                        prev_sig = sig.copy()
                        static_count = 0
                    else:
                        static_count += 1

                black_off_triggered = False
                if is_static and last_target is not None:
                    is_dark = last_is_dark
                    target = last_target
                    if is_dark:
                        if self._dark_since is None:
                            self._dark_since = now
                        if black_off_sec > 0 and (now - self._dark_since) >= black_off_sec:
                            target = np.zeros(3, dtype=np.float32)
                            black_off_triggered = True
                    else:
                        self._dark_since = None
                else:
                    if frame_bgra is not None:
                        sample_zone = "full" if zone == "center" else zone
                        rgb_samples = self._sample_zone(frame_bgra, sample_zone)
                    target, is_dark = self._compute_color_from_rgb(
                        rgb_samples,
                        saturation=saturation,
                        brightness=brightness,
                        min_brightness=min_brightness,
                    )
                    last_is_dark = is_dark
                    last_target = target
                    if is_dark:
                        if self._dark_since is None:
                            self._dark_since = now
                        if black_off_sec > 0 and (now - self._dark_since) >= black_off_sec:
                            target = np.zeros(3, dtype=np.float32)
                            black_off_triggered = True
                    else:
                        self._dark_since = None

                # Skip smoothing & callback when completely static and already settled
                if is_static and not black_off_triggered and static_count > 1 and self._prev_rgb is not None:
                    settled = float(np.max(np.abs(target - self._prev_rgb))) < 1.5
                    if settled:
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
                        eff_fps = min(float(fps), self.IDLE_POLL_FPS) if static_count >= self.STATIC_FRAMES_BEFORE_IDLE else float(fps)
                        sleep_time = (1.0 / eff_fps) - (time.monotonic() - t0)
                        if sleep_time > 0:
                            self._stop_event.wait(sleep_time)
                        continue

                if self._prev_rgb is None:
                    smoothed = target
                else:
                    diff = float(np.linalg.norm(target - self._prev_rgb) / 441.67295)
                    alpha = min(0.92, (1.0 - smoothing) + diff * 0.65)
                    smoothed = self._prev_rgb * (1.0 - alpha) + target * alpha
                self._prev_rgb = smoothed

                rgb_out = (
                    int(np.clip(smoothed[0], 0, 255)),
                    int(np.clip(smoothed[1], 0, 255)),
                    int(np.clip(smoothed[2], 0, 255)),
                )
                if rgb_out != last_emitted_rgb or dirty:
                    last_emitted_rgb = rgb_out
                    self._on_color(*rgb_out)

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

                eff_fps = min(float(fps), self.IDLE_POLL_FPS) if static_count >= self.STATIC_FRAMES_BEFORE_IDLE else float(fps)
                sleep_time = (1.0 / eff_fps) - (time.monotonic() - t0)
                if sleep_time > 0:
                    self._stop_event.wait(sleep_time)
        except Exception as exc:
            if self._on_error:
                self._on_error(f"Ошибка Ambilight: {exc}")
        finally:
            if gdi is not None:
                gdi.close()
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
