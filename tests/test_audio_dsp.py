from __future__ import annotations

import colorsys
import unittest

import numpy as np

from lotus_pc.audio_sync import AUDIO_MODES, AUDIO_PALETTES, AudioDSP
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

        rgb_fb = (0, 0, 0)
        for i in range(40):
            rgb_fb, _, _, _ = dsp.process_chunk(silent, now=5.0 + i * 0.04)
        self.assertGreater(rgb_fb[0], 100)
        self.assertGreater(rgb_fb[1], 50)

    def test_kick_onset_detection_and_palettes(self) -> None:
        sr = 48000
        chunk = 1024
        t = np.arange(chunk, dtype=np.float32) / sr
        kick = (0.6 * np.sin(2.0 * np.pi * 65.0 * t)).astype(np.float32)
        quiet = np.zeros(chunk, dtype=np.float32)

        for pal in AUDIO_PALETTES:
            dsp = AudioDSP(sample_rate=sr, chunk=chunk, mode="kick_flash", palette=pal, custom_color=(0, 180, 255))
            for i in range(8):
                dsp.process_chunk(quiet, now=0.1 * i)
            beat_seen = False
            bright_seen = False
            for i in range(6):
                rgb, _lvl, _bands, is_beat = dsp.process_chunk(kick, now=1.0 + i * 0.021)
                if is_beat:
                    beat_seen = True
                if max(rgb) > 40:
                    bright_seen = True
            self.assertTrue(beat_seen, f"Expected beat for palette={pal}")
            self.assertTrue(bright_seen, f"Expected lit output for palette={pal}")

    def test_harmonic_mode_distinguishes_musical_pitches(self) -> None:
        sr = 48000
        chunk = 1024
        t = np.arange(chunk, dtype=np.float32) / sr
        note_c4 = (0.4 * np.sin(2.0 * np.pi * 261.63 * t)).astype(np.float32)
        note_fs4 = (0.4 * np.sin(2.0 * np.pi * 369.99 * t)).astype(np.float32)

        dsp_a = AudioDSP(sample_rate=sr, chunk=chunk, mode="harmonic", palette="rainbow", fixed_brightness=True)
        dsp_b = AudioDSP(sample_rate=sr, chunk=chunk, mode="harmonic", palette="rainbow", fixed_brightness=True)
        rgb_a = rgb_b = (0, 0, 0)
        for i in range(18):
            rgb_a, _, _, _ = dsp_a.process_chunk(note_c4, now=i * 0.021)
            rgb_b, _, _, _ = dsp_b.process_chunk(note_fs4, now=i * 0.021)

        ha = colorsys.rgb_to_hsv(rgb_a[0] / 255.0, rgb_a[1] / 255.0, rgb_a[2] / 255.0)[0]
        hb = colorsys.rgb_to_hsv(rgb_b[0] / 255.0, rgb_b[1] / 255.0, rgb_b[2] / 255.0)[0]
        hue_dist = min(abs(ha - hb), 1.0 - abs(ha - hb))
        self.assertGreater(hue_dist, 0.25, f"Expected distinct hues for C4 vs F#4, got {ha:.3f} vs {hb:.3f}")

    def test_mood_mode_warm_bass_vs_cool_treble(self) -> None:
        sr = 48000
        chunk = 1024
        t = np.arange(chunk, dtype=np.float32) / sr
        low_bass = (0.4 * np.sin(2.0 * np.pi * 80.0 * t)).astype(np.float32)
        hi_treble = (0.4 * np.sin(2.0 * np.pi * 5000.0 * t)).astype(np.float32)

        dsp_low = AudioDSP(sample_rate=sr, chunk=chunk, mode="mood", palette="rainbow", fixed_brightness=True)
        dsp_hi = AudioDSP(sample_rate=sr, chunk=chunk, mode="mood", palette="rainbow", fixed_brightness=True)
        rgb_low = rgb_hi = (0, 0, 0)
        for i in range(25):
            rgb_low, _, _, _ = dsp_low.process_chunk(low_bass, now=i * 0.021)
            rgb_hi, _, _, _ = dsp_hi.process_chunk(hi_treble, now=i * 0.021)

        # Low bass should lean warm (red > blue); high treble should lean cool (blue/cyan > red)
        self.assertGreater(rgb_low[0], rgb_low[2], f"Expected warm bass RGB, got {rgb_low}")
        self.assertGreater(rgb_hi[2], rgb_hi[0], f"Expected cool treble RGB, got {rgb_hi}")

    def test_ambient_min_brightness_floor(self) -> None:
        sr = 48000
        chunk = 1024
        t = np.arange(chunk, dtype=np.float32) / sr
        soft_tone = (0.02 * np.sin(2.0 * np.pi * 1000.0 * t)).astype(np.float32)
        dsp = AudioDSP(
            sample_rate=sr,
            chunk=chunk,
            mode="kick_flash",
            brightness=1.0,
            min_brightness=0.25,
            fixed_brightness=False,
        )
        rgb = (0, 0, 0)
        for i in range(20):
            rgb, _, _, _ = dsp.process_chunk(soft_tone, now=i * 0.021)
        self.assertGreaterEqual(max(rgb), 55, f"Expected ambient floor >= ~25%, got {rgb}")

    def test_live_bpm_estimation_120bpm(self) -> None:
        sr = 48000
        chunk = 1024
        dt = chunk / float(sr)
        t = np.arange(chunk, dtype=np.float32) / sr
        kick = (0.65 * np.sin(2.0 * np.pi * 65.0 * t)).astype(np.float32)
        quiet = (0.005 * np.sin(2.0 * np.pi * 440.0 * t)).astype(np.float32)

        dsp = AudioDSP(sample_rate=sr, chunk=chunk, mode="kick_flash")
        now = 0.0
        # Feed 6 beats spaced by 0.50s (120 BPM)
        for beat_idx in range(6):
            beat_start = beat_idx * 0.50
            while now < beat_start + 0.50:
                sig = kick if (now - beat_start) < 0.05 else quiet
                dsp.process_chunk(sig, now=now)
                now += dt
        self.assertGreater(dsp.bpm, 105.0)
        self.assertLess(dsp.bpm, 135.0)

    def test_all_audio_modes_valid_rgb(self) -> None:
        sr = 48000
        chunk = 1024
        t = np.arange(chunk, dtype=np.float32) / sr
        sig = (0.35 * np.sin(2.0 * np.pi * 90.0 * t) + 0.2 * np.sin(2.0 * np.pi * 1200.0 * t)).astype(np.float32)
        for mode in AUDIO_MODES:
            dsp = AudioDSP(sample_rate=sr, chunk=chunk, mode=mode)
            rgb, lvl, bands, _beat = dsp.process_chunk(sig, now=0.5)
            for ch in rgb:
                self.assertGreaterEqual(ch, 0)
                self.assertLessEqual(ch, 255)
            self.assertGreaterEqual(lvl, 0.0)
            self.assertLessEqual(lvl, 1.0)
            self.assertEqual(len(bands), 3)

    def test_software_effects_frames_valid_rgb(self) -> None:
        for mode in SOFTWARE_EFFECTS:
            for elapsed in (0.0, 0.5, 1.7, 4.2):
                r, g, b = compute_software_effect_frame(mode, elapsed, 60, (255, 80, 0), (0, 180, 255))
                for ch in (r, g, b):
                    self.assertGreaterEqual(ch, 0)
                    self.assertLessEqual(ch, 255)


if __name__ == "__main__":
    unittest.main()
