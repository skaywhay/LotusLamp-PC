from __future__ import annotations

import unittest

from lotus_pc import protocol


class TestProtocol(unittest.TestCase):
    def test_remap_rgb_orders(self) -> None:
        self.assertEqual(protocol.remap_rgb(10, 20, 30, "RGB"), (10, 20, 30))
        self.assertEqual(protocol.remap_rgb(10, 20, 30, "GRB"), (20, 10, 30))
        self.assertEqual(protocol.remap_rgb(10, 20, 30, "BGR"), (30, 20, 10))
        self.assertEqual(protocol.remap_rgb(10, 20, 30, "BRG"), (30, 10, 20))
        self.assertEqual(protocol.remap_rgb(10, 20, 30, "UNKNOWN"), (10, 20, 30))

    def test_apply_gamma_endpoints_and_curve(self) -> None:
        self.assertEqual(protocol.apply_gamma(0, 0, 0, 2.2), (0, 0, 0))
        self.assertEqual(protocol.apply_gamma(255, 255, 255, 2.2), (255, 255, 255))
        self.assertEqual(protocol.apply_gamma(128, 64, 192, 1.0), (128, 64, 192))
        r, g, b = protocol.apply_gamma(128, 128, 128, 2.0)
        self.assertLess(r, 128)
        self.assertEqual((r, g, b), (64, 64, 64))

    def test_lotus_packets(self) -> None:
        self.assertEqual(len(protocol.cmd_power(True, "standard")), 9)
        self.assertEqual(len(protocol.cmd_power(False, "alt")), 9)
        self.assertNotEqual(protocol.cmd_power(True, "standard"), protocol.cmd_power(True, "alt"))
        pkt = protocol.cmd_color(300, -5, 128)
        self.assertEqual(pkt, bytes([0x7E, 0x07, 0x05, 0x03, 255, 0, 128, 0x10, 0xEF]))
        self.assertEqual(protocol.cmd_brightness(150)[3], 100)
        self.assertEqual(protocol.cmd_speed(-10)[3], 0)
        self.assertEqual(protocol.cmd_effect(0x8A)[3], 0x8A)

    def test_mr_star_packets_and_master_brightness(self) -> None:
        pkt_full, val_full = protocol.mr_star_color(255, 0, 0, master_brightness=100)
        pkt_half, val_half = protocol.mr_star_color(255, 0, 0, master_brightness=50)
        self.assertEqual(pkt_full[0], 0xBC)
        self.assertEqual(pkt_full[-1], 0x55)
        self.assertEqual(pkt_full, pkt_half)
        self.assertEqual(val_full, 100)
        self.assertEqual(val_half, 50)

        br_pkt = protocol.mr_star_brightness(50)
        self.assertEqual(br_pkt[0], 0xBC)
        self.assertEqual(br_pkt[1], 0x05)
        self.assertEqual((br_pkt[3] << 8) | br_pkt[4], 500)


if __name__ == "__main__":
    unittest.main()
