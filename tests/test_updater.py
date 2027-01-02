from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile
import unittest

from lotus_pc.updater import is_newer_version, parse_sha256sums, parse_version, verify_sha256


class TestUpdater(unittest.TestCase):
    def test_parse_version_and_compare(self) -> None:
        self.assertEqual(parse_version("v1.3.0"), (1, 3, 0))
        self.assertEqual(parse_version("2.0"), (2, 0))
        self.assertEqual(parse_version(""), (0,))
        self.assertTrue(is_newer_version("1.3.1", "1.3.0"))
        self.assertTrue(is_newer_version("v2.0", "1.9.9"))
        self.assertFalse(is_newer_version("1.3.0", "1.3.0"))
        self.assertFalse(is_newer_version("1.2.9", "1.3.0"))

    def test_sha256_verification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "LotusLampX-Setup-1.3.1.exe"
            payload = b"fake-installer-binary-content"
            p.write_bytes(payload)
            digest = hashlib.sha256(payload).hexdigest()

            sums_txt = f"{digest}  LotusLampX-Setup-1.3.1.exe\n"
            parsed = parse_sha256sums(sums_txt)
            self.assertEqual(parsed["lotuslampx-setup-1.3.1.exe"], digest)
            self.assertTrue(verify_sha256(p, sums_txt, "LotusLampX-Setup-1.3.1.exe"))
            self.assertFalse(verify_sha256(p, "0" * 64 + "  LotusLampX-Setup-1.3.1.exe\n", "LotusLampX-Setup-1.3.1.exe"))
            self.assertFalse(verify_sha256(p, sums_txt, "other.exe"))

            # Verify UTF-8 BOM at the beginning of SHA256SUMS.txt is stripped properly
            bom_sums = "\ufeff" + sums_txt
            self.assertTrue(verify_sha256(p, bom_sums, "LotusLampX-Setup-1.3.1.exe"))


if __name__ == "__main__":
    unittest.main()
