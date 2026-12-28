from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from lotus_pc.config import (
    CONFIG_VERSION,
    DEFAULT_CONFIG,
    _deep_merge,
    load_config,
    normalize_user_preset,
    save_config,
)


class TestConfig(unittest.TestCase):
    def test_deep_merge_nested(self) -> None:
        merged = _deep_merge(DEFAULT_CONFIG, {"ambilight": {"fps": 15}, "brightness": 70})
        self.assertEqual(merged["ambilight"]["fps"], 15)
        self.assertEqual(merged["ambilight"]["zone"], DEFAULT_CONFIG["ambilight"]["zone"])
        self.assertEqual(merged["brightness"], 70)

    def test_atomic_save_and_load_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = load_config(cfg_path)
            cfg["brightness"] = 77
            cfg["user_presets"] = [{"rgb": [10, 20, 30]}, {"name": "Warm", "rgb": [255, 200, 120], "brightness": 65}]
            ok = save_config(cfg, cfg_path)
            self.assertTrue(ok)
            self.assertTrue(cfg_path.exists())
            self.assertFalse(cfg_path.with_name("config.json.tmp").exists())

            reloaded = load_config(cfg_path)
            self.assertEqual(reloaded["config_version"], CONFIG_VERSION)
            self.assertEqual(reloaded["brightness"], 77)
            self.assertEqual(len(reloaded["user_presets"]), 2)
            self.assertEqual(reloaded["user_presets"][0], {"name": "", "rgb": [10, 20, 30], "brightness": 100})
            self.assertEqual(reloaded["user_presets"][1], {"name": "Warm", "rgb": [255, 200, 120], "brightness": 65})

    def test_corrupted_json_falls_back_to_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text("{broken json", encoding="utf-8")
            loaded = load_config(cfg_path)
            self.assertEqual(loaded["brightness"], DEFAULT_CONFIG["brightness"])
            self.assertEqual(loaded["config_version"], CONFIG_VERSION)

    def test_normalize_user_preset_invalid(self) -> None:
        self.assertIsNone(normalize_user_preset("bad"))
        self.assertIsNone(normalize_user_preset({"rgb": [1, 2]}))
        self.assertEqual(
            normalize_user_preset([300, -10, 128]),
            {"name": "", "rgb": [255, 0, 128], "brightness": 100},
        )


if __name__ == "__main__":
    unittest.main()
