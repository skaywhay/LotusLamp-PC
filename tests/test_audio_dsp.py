from __future__ import annotations

import unittest

import numpy as np

from lotus_pc.audio_sync import AUDIO_PALETTES, AudioDSP
from lotus_pc.effects_engine import SOFTWARE_EFFECTS, compute_software_effect_frame


class TestAudioDSPAndEffects(unittest.TestCase):
    def test_silence_gate_and_fallback(self) -> None:
        dsp = AudioDSP(
            sample_rate=48000,
            chunk=512,
            mode="kick_flash",
            noise_gate=0.002,
            silence_fallback=True,
            fallback_color=(200, 100, 50),
        )
        silent = np.zeros(512, dtype=np.float32)
        rgb0, lvl0, _bands, beat0 = dsp.process_chunk(silent, now=1.0)
        self.assertFalse(beat0)
        self.assertEqual(lvl0, 0.0)
        self.assertEqual(rgb0, (0, 0, 0))

        # After > 3.5s silence, fallback color should smoothly rise
        rgb_fb = (0, 0, 0)
        for i in range(40):
            rgb_fb, _, _, _ = dsp.process_chunk(silent, now=5.0 + i * 0.04)
        self.assertGreater(rgb_fb[0], 100)
        self.assertGreater(rgb_fb[1], 50)

    def test_kick_onset_detection_and_palettes(self) -> None:
        sr = 48000
        chunk = 512
        t = np.arange(chunk, dtype=np.float32) / sr
        kick = (0.6 * np.sin(2.0 * np.pi * 65.0 * t)).astype(np.float32)
        quiet = np.zeros(chunk, dtype=np.float32)

        for pal in AUDIO_PALETTES:
            dsp = AudioDSP(sample_rate=sr, chunk=chunk, mode="kick_flash", palette=pal, custom_color=(0, 180, 255))
            # Prime history with quiet frames then hit with 65Hz kick
            for i in range(8):
                dsp.process_chunk(quiet, now=0.1 * i)
            beat_seen = False
            bright_seen = False
            for i in range(6):
                rgb, lvl, bands, is_beat = dsp.process_chunk(kick, now=1.0 + i * 0.02)
                if is_beat:
                    beat_seen = True
                if max(rgb) > 40:
                    bright_seen = True
            self.assertTrue(beat_seen, f"Expected beat for palette={pal}")
            self.assertTrue(bright_seen, f"Expected lit output for palette={pal}")

    def test_software_effects_frames_valid_rgb(self) -> None:
        for mode in SOFTWARE_EFFECTS:
            for elapsed in (0.0, 0.5, 1.7, 4.2):
                r, g, b = compute_software_effect_frame(mode, elapsed, 60, (255, 80, 0), (0, 180, 255))
                for ch in (r, g, b):
                    self.assertGreaterEqual(ch, 0)
                    self.assertLessEqual(ch, 255)


if __name__ == "__main__":
    unittest.main()
