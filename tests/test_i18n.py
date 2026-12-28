from __future__ import annotations

import unittest

from lotus_pc.i18n import STRINGS, format_status, get_localized_effects, tr


class TestI18n(unittest.TestCase):
    def test_ru_en_key_parity(self) -> None:
        ru_keys = set(STRINGS["ru"].keys())
        en_keys = set(STRINGS["en"].keys())
        self.assertEqual(ru_keys - en_keys, set(), "Keys missing in EN")
        self.assertEqual(en_keys - ru_keys, set(), "Keys missing in RU")

    def test_format_status_codes(self) -> None:
        ru_txt = format_status("ru", "ble_connected", {"name": "ELK", "proto": "Lotus"})
        en_txt = format_status("en", "ble_connected", {"name": "ELK", "proto": "Lotus"})
        self.assertIn("ELK", ru_txt)
        self.assertIn("Connected: ELK (Lotus)", en_txt)
        self.assertIn("SHA-256", format_status("en", "upd_sha_mismatch"))
        self.assertEqual(tr("en", "nav_color"), "Color")

    def test_localized_effects(self) -> None:
        lotus_en = get_localized_effects("lotus", "en")
        mr_ru = get_localized_effects("mr_star", "ru")
        self.assertEqual(len(lotus_en), 18)
        self.assertEqual(len(mr_ru), 22)


if __name__ == "__main__":
    unittest.main()
