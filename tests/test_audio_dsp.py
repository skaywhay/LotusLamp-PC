from __future__ import annotations

import colorsys
import unittest

import numpy as np

from lotus_pc.audio_sync import AUDIO_MODE_PRESETS, AUDIO_MODES, AUDIO_PALETTES, AudioDSP
from lotus_pc.effects_engine import SOFTWARE_EFFECTS, compute_software_effect_frame, compute_software_effect_phase
from lotus_pc.i18n import STRINGS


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

    def test_club_strobe_snare_and_drop_strobe(self) -> None:
        sr = 48000
        chunk = 1024
        dt = chunk / float(sr)
        t = np.arange(chunk, dtype=np.float32) / sr
        quiet_pad = (0.015 * np.sin(2.0 * np.pi * 300.0 * t)).astype(np.float32)
        kick_drop = (0.85 * np.sin(2.0 * np.pi * 65.0 * t)).astype(np.float32)
        snare_hit = (0.65 * np.sin(2.0 * np.pi * 1500.0 * t)).astype(np.float32)

        dsp = AudioDSP(sample_rate=sr, chunk=chunk, mode="club_strobe", palette="party", reactivity=0.88)
        now = 0.0
        # Quiet breakdown builds low slow-energy baseline
        for _ in range(30):
            dsp.process_chunk(quiet_pad, now=now)
            now += dt

        # Sudden heavy kick triggers drop strobe burst (white blinder + party contrast)
        saw_white_blinder = False
        for _ in range(8):
            rgb, _, _, _ = dsp.process_chunk(kick_drop, now=now)
            now += dt
            if min(rgb) >= 240:
                saw_white_blinder = True
        self.assertTrue(saw_white_blinder, "Expected white blinder frame during club_strobe drop burst")

        # Advance past drop burst & kick decay, then hit a snare backbeat
        for _ in range(45):
            dsp.process_chunk(quiet_pad, now=now)
            now += dt
        snare_rgb = (0, 0, 0)
        for _ in range(4):
            rgb, _, _, _ = dsp.process_chunk(snare_hit, now=now)
            now += dt
            if sum(rgb) > sum(snare_rgb):
                snare_rgb = rgb
        self.assertGreater(min(snare_rgb), 100, f"Expected warm-white snare blinder, got {snare_rgb}")

    def test_bass_pulse_smoother_than_club_strobe(self) -> None:
        sr = 48000
        chunk = 1024
        dt = chunk / float(sr)
        t = np.arange(chunk, dtype=np.float32) / sr
        quiet = (0.01 * np.sin(2.0 * np.pi * 400.0 * t)).astype(np.float32)
        kick = (0.7 * np.sin(2.0 * np.pi * 65.0 * t)).astype(np.float32)

        dsp_smooth = AudioDSP(sample_rate=sr, chunk=chunk, mode="bass_pulse", reactivity=0.5, min_brightness=0.05)
        dsp_party = AudioDSP(sample_rate=sr, chunk=chunk, mode="club_strobe", reactivity=0.88, min_brightness=0.05)

        now = 0.0
        for _ in range(10):
            dsp_smooth.process_chunk(quiet, now=now)
            dsp_party.process_chunk(quiet, now=now)
            now += dt

        rgb_s_prev, _, _, _ = dsp_smooth.process_chunk(quiet, now=now)
        rgb_p_prev, _, _, _ = dsp_party.process_chunk(quiet, now=now)
        now += dt

        # Measure peak single-chunk brightness jump across kick impact
        max_jump_smooth = 0
        max_jump_party = 0
        for _ in range(4):
            rgb_s, _, _, _ = dsp_smooth.process_chunk(kick, now=now)
            rgb_p, _, _, _ = dsp_party.process_chunk(kick, now=now)
            max_jump_smooth = max(max_jump_smooth, abs(max(rgb_s) - max(rgb_s_prev)))
            max_jump_party = max(max_jump_party, abs(max(rgb_p) - max(rgb_p_prev)))
            rgb_s_prev, rgb_p_prev = rgb_s, rgb_p
            now += dt
        self.assertLess(
            max_jump_smooth,
            max_jump_party,
            f"Expected bass_pulse jump ({max_jump_smooth}) < club_strobe jump ({max_jump_party})",
        )

    def test_spectrum_respects_palette(self) -> None:
        sr = 48000
        chunk = 1024
        t = np.arange(chunk, dtype=np.float32) / sr
        mid_tone = (0.5 * np.sin(2.0 * np.pi * 1000.0 * t)).astype(np.float32)

        dsp_fire = AudioDSP(sample_rate=sr, chunk=chunk, mode="spectrum", palette="fire", fixed_brightness=True)
        dsp_ocean = AudioDSP(sample_rate=sr, chunk=chunk, mode="spectrum", palette="ocean", fixed_brightness=True)
        rgb_fire = rgb_ocean = (0, 0, 0)
        for i in range(12):
            rgb_fire, _, _, _ = dsp_fire.process_chunk(mid_tone, now=i * 0.021)
            rgb_ocean, _, _, _ = dsp_ocean.process_chunk(mid_tone, now=i * 0.021)

        self.assertGreater(rgb_fire[0], rgb_fire[2], f"Expected warm fire spectrum RGB, got {rgb_fire}")
        self.assertGreater(rgb_ocean[2], rgb_ocean[0], f"Expected cool ocean spectrum RGB, got {rgb_ocean}")

    def test_audio_mode_presets_complete(self) -> None:
        for mode in AUDIO_MODES:
            self.assertIn(mode, AUDIO_MODE_PRESETS, f"Missing preset for mode={mode}")
            preset = AUDIO_MODE_PRESETS[mode]
            self.assertGreaterEqual(preset["sensitivity"], 0.3)
            self.assertLessEqual(preset["sensitivity"], 4.0)
            self.assertGreaterEqual(preset["reactivity"], 0.2)
            self.assertLessEqual(preset["reactivity"], 1.0)
            self.assertGreaterEqual(preset["min_brightness"], 0.0)
            self.assertLessEqual(preset["min_brightness"], 0.40)
            self.assertIn(preset["palette"], AUDIO_PALETTES)

    def test_software_effects_frames_valid_rgb(self) -> None:
        for mode in SOFTWARE_EFFECTS:
            for elapsed in (0.0, 0.5, 1.7, 4.2):
                r, g, b = compute_software_effect_frame(mode, elapsed, 60, (255, 80, 0), (0, 180, 255))
                for ch in (r, g, b):
                    self.assertGreaterEqual(ch, 0)
                    self.assertLessEqual(ch, 255)

    def test_software_gradient_avoids_grey_midpoint(self) -> None:
        # Halfway between Red (255,0,0) and Cyan (0,255,255) -> cos(t*0.95) == 0 -> t = pi / (2 * 0.95)
        t_mid = 3.14159265 / (2.0 * 0.95)
        r, g, b = compute_software_effect_phase("gradient", t_mid, (255, 0, 0), (0, 255, 255))
        _h, sat, val = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        self.assertGreater(sat, 0.85, f"Expected saturated HSV midpoint, got RGB={(r, g, b)}")
        self.assertGreater(val, 0.85, f"Expected bright HSV midpoint, got RGB={(r, g, b)}")

    def test_software_thunderstorm_has_sky_and_lightning(self) -> None:
        sky_seen = False
        lightning_seen = False
        for i in range(120):
            r, g, b = compute_software_effect_phase("thunderstorm", i * 0.045, (255, 0, 0), (0, 0, 255))
            if b > r and max(r, g, b) < 110:
                sky_seen = True
            if min(r, g, b) > 200:
                lightning_seen = True
        self.assertTrue(sky_seen, "Expected dark stormy sky frames in thunderstorm")
        self.assertTrue(lightning_seen, "Expected bright lightning strike frames in thunderstorm")

    def test_software_candle_is_warm_blackbody(self) -> None:
        for i in range(60):
            r, g, b = compute_software_effect_phase("candle", i * 0.15, (0, 0, 255), (0, 255, 0))
            self.assertGreaterEqual(r, g, f"Candle must have R >= G, got {(r, g, b)}")
            self.assertGreaterEqual(g, b, f"Candle must have G >= B, got {(r, g, b)}")

    def test_all_software_effects_localized(self) -> None:
        self.assertGreaterEqual(len(SOFTWARE_EFFECTS), 10)
        for mode in SOFTWARE_EFFECTS:
            key = f"sw_{mode}"
            self.assertIn(key, STRINGS["ru"], f"Missing RU key {key}")
            self.assertIn(key, STRINGS["en"], f"Missing EN key {key}")


if __name__ == "__main__":
    unittest.main()
