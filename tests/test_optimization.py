from __future__ import annotations

import subprocess
import sys
import unittest

import numpy as np

from lotus_pc.ambilight import AmbilightWorker
from lotus_pc.audio_sync import AudioDSP
from lotus_pc.hotkeys import HotkeyManager


class TestOptimization(unittest.TestCase):
    def test_lazy_imports_at_module_load(self) -> None:
        code = (
            "import sys; "
            "import lotus_pc.ambilight; "
            "import lotus_pc.audio_sync; "
            "import lotus_pc.hotkeys; "
            "bad = [m for m in ('numpy', 'mss', 'pyaudiowpatch', 'proctap', 'pynput') if m in sys.modules]; "
            "assert not bad, f'Eagerly imported: {bad}'"
        )
        proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)

    def test_audiodsp_silence_skip_resets_ring_and_detects_kick_1024(self) -> None:
        sr = 48000
        chunk = 1024
        dsp = AudioDSP(sample_rate=sr, chunk=chunk, mode="kick_flash", noise_gate=0.002)
        t = np.arange(chunk, dtype=np.float32) / sr
        kick = (0.55 * np.sin(2.0 * np.pi * 65.0 * t)).astype(np.float32)
        silent = np.zeros(chunk, dtype=np.float32)

        # Prime active signal, then go silent to confirm ring clears
        dsp.process_chunk(kick, now=0.1)
        self.assertFalse(dsp._was_silent)
        rgb_s, lvl_s, bands_s, beat_s = dsp.process_chunk(silent, now=0.2)
        self.assertTrue(dsp._was_silent)
        self.assertEqual(lvl_s, 0.0)
        self.assertEqual(bands_s, (0.0, 0.0, 0.0))
        self.assertFalse(beat_s)
        self.assertEqual(float(np.max(np.abs(dsp._ring))), 0.0)

        # Ensure beat detection triggers cleanly with chunk=1024
        for i in range(6):
            dsp.process_chunk(silent, now=0.3 + i * 0.02)
        beat_seen = False
        for i in range(5):
            _rgb, _lvl, _bands, is_beat = dsp.process_chunk(kick, now=1.0 + i * 0.021)
            if is_beat:
                beat_seen = True
                break
        self.assertTrue(beat_seen)

    def test_ambilight_compute_color_96x54(self) -> None:
        frame = np.zeros((54, 96, 4), dtype=np.uint8)
        frame[:, :, 1] = 255  # Pure green in BGRA
        frame[:, :, 3] = 255
        out = AmbilightWorker._compute_color(frame, zone="edges", saturation=1.0, brightness=1.0, min_brightness=0.0)
        self.assertGreater(float(out[1]), 240.0)
        self.assertLess(float(out[0]), 15.0)
        self.assertLess(float(out[2]), 15.0)

    def test_hotkey_manager_lifecycle(self) -> None:
        mgr = HotkeyManager(lambda: None, lambda: None, lambda: None)
        ok = mgr.start()
        try:
            self.assertIsInstance(ok, bool)
            self.assertIn(mgr.backend_name, ("win32", "pynput", "none"))
        finally:
            mgr.stop()
            self.assertEqual(mgr.backend_name, "none")


if __name__ == "__main__":
    unittest.main()
