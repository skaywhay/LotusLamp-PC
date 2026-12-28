from __future__ import annotations

import unittest

import numpy as np

from lotus_pc.ambilight import AmbilightWorker, _rgb_to_hsv_np


class TestAmbilight(unittest.TestCase):
    def test_rgb_to_hsv_np_primaries(self) -> None:
        rgb = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
        h, s, v = _rgb_to_hsv_np(rgb)
        self.assertAlmostEqual(float(h[0]), 0.0, places=4)
        self.assertAlmostEqual(float(h[1]), 1.0 / 3.0, places=4)
        self.assertAlmostEqual(float(h[2]), 2.0 / 3.0, places=4)
        self.assertTrue(np.allclose(s, 1.0))
        self.assertTrue(np.allclose(v, 1.0))

    def test_compute_color_solid_red(self) -> None:
        # BGRA frame filled with pure red (B=0, G=0, R=255, A=255)
        frame = np.zeros((160, 240, 4), dtype=np.uint8)
        frame[:, :, 2] = 255
        frame[:, :, 3] = 255
        out = AmbilightWorker._compute_color(frame, zone="edges", saturation=1.0, brightness=1.0, min_brightness=0.0)
        self.assertGreater(float(out[0]), 240.0)
        self.assertLess(float(out[1]), 15.0)
        self.assertLess(float(out[2]), 15.0)

    def test_compute_color_letterbox_ignores_black_bars(self) -> None:
        # Center blue with black letterbox bars top & bottom
        frame = np.zeros((160, 240, 4), dtype=np.uint8)
        frame[40:120, :, 0] = 255  # Blue channel in BGRA
        frame[:, :, 3] = 255
        out = AmbilightWorker._compute_color(frame, zone="center", saturation=1.0, brightness=1.0, min_brightness=0.0)
        self.assertGreater(float(out[2]), 230.0)
        self.assertLess(float(out[0]), 15.0)

    def test_compute_color_dark_scene_flag(self) -> None:
        rgb = np.zeros((100, 3), dtype=np.float32)
        color, is_dark = AmbilightWorker._compute_color_from_rgb(rgb, min_brightness=0.05)
        self.assertTrue(is_dark)
        self.assertAlmostEqual(float(color[0]), 0.05 * 255.0, delta=1.5)


if __name__ == "__main__":
    unittest.main()
