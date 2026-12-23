from __future__ import annotations

import colorsys

PROTOCOLS: dict[str, str] = {
    "auto": "Автоопределение",
    "lotus": "LotusLamp X / ELK-BLEDOM (7E…EF)",
    "mr_star": "MR. Star / GATT--DEMO (BC…55)",
}

COLOR_ORDERS: tuple[str, ...] = ("RGB", "GRB", "RBG", "GBR", "BRG", "BGR")


def remap_rgb(r: int, g: int, b: int, order: str = "RGB") -> tuple[int, int, int]:
    """Remap RGB channels to match strip wire/IC order (RGB, GRB, RBG, GBR, BRG, BGR)."""
    key = (order or "RGB").upper()
    if key not in COLOR_ORDERS:
        return r, g, b
    channels = {"R": r, "G": g, "B": b}
    return channels[key[0]], channels[key[1]], channels[key[2]]

BUILTIN_EFFECTS: dict[str, int] = {
    "3-цветный прыжок": 0x87,
    "7-цветный прыжок": 0x88,
    "3-цветный плавный": 0x89,
    "7-цветный плавный": 0x8A,
    "Красный плавный": 0x8B,
    "Зелёный плавный": 0x8C,
    "Синий плавный": 0x8D,
    "Жёлтый плавный": 0x8E,
    "Бирюзовый плавный": 0x8F,
    "Фиолетовый плавный": 0x90,
    "Белый плавный": 0x91,
    "Красно-зелёный": 0x92,
    "Красно-синий": 0x93,
    "Зелёно-синий": 0x94,
    "7-цветная вспышка": 0x95,
    "Красная вспышка": 0x96,
    "Зелёная вспышка": 0x97,
    "Синяя вспышка": 0x98,
}

MR_STAR_EFFECTS: dict[str, int] = {
    "Автоцикл": 1,
    "Симфония": 2,
    "Энергия цвета": 3,
    "Прыжки цвета": 4,
    "Радуга строб": 7,
    "Радуга градиент": 10,
    "Порхание": 26,
    "Перекрашивание": 29,
    "Радуга открытие": 35,
    "Радуга плавная": 45,
    "RGB плавный": 46,
    "Красный плавный": 48,
    "Зелёный плавный": 49,
    "Синий плавный": 50,
    "Фиолетовый плавный": 53,
    "Белый плавный": 54,
    "Бегущая радуга": 55,
    "Бегущий RGB": 56,
    "Шлейф радуги": 76,
    "Бегущий красный": 84,
    "Бегущий синий": 86,
    "Огни радуги": 91,
}


def get_effects(proto: str) -> dict[str, int]:
    if proto == "mr_star":
        return MR_STAR_EFFECTS
    return BUILTIN_EFFECTS


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, int(value)))


def _split_uint16(value: int) -> tuple[int, int]:
    v = _clamp(value, 0, 0xFFFF)
    return (v >> 8) & 0xFF, v & 0xFF


# ------------------------------------------------------------------ LotusLamp X / ELK-BLEDOM (7E ... EF)
def cmd_power(on: bool, variant: str = "standard") -> bytes:
    if variant == "alt":
        if on:
            return bytes([0x7E, 0x07, 0x04, 0xFF, 0xFF, 0xFF, 0x00, 0xFF, 0xEF])
        return bytes([0x7E, 0x07, 0x04, 0x00, 0x00, 0x00, 0x02, 0x01, 0xEF])
    if on:
        return bytes([0x7E, 0x04, 0x04, 0xF0, 0x00, 0x01, 0xFF, 0x00, 0xEF])
    return bytes([0x7E, 0x04, 0x04, 0x00, 0x00, 0x00, 0xFF, 0x00, 0xEF])


def cmd_color(r: int, g: int, b: int) -> bytes:
    return bytes([
        0x7E,
        0x07,
        0x05,
        0x03,
        _clamp(r, 0, 255),
        _clamp(g, 0, 255),
        _clamp(b, 0, 255),
        0x10,
        0xEF,
    ])


def cmd_brightness(percent: int) -> bytes:
    val = _clamp(percent, 0, 100)
    return bytes([0x7E, 0x04, 0x01, val, 0xFF, 0xFF, 0x00, 0x00, 0xEF])


def cmd_effect(mode_id: int) -> bytes:
    return bytes([0x7E, 0x00, 0x03, _clamp(mode_id, 0, 255), 0x03, 0x00, 0x00, 0x00, 0xEF])


def cmd_speed(percent: int) -> bytes:
    val = _clamp(percent, 0, 100)
    return bytes([0x7E, 0x00, 0x02, val, 0x00, 0x00, 0x00, 0x00, 0xEF])


# ------------------------------------------------------------------ MR. Star / GATT--DEMO (BC ... 55)
def mr_star_frame(cmd_id: int, args: bytes | list[int]) -> bytes:
    payload = bytes(args)
    return bytes([0xBC, _clamp(cmd_id, 0, 255), len(payload), *payload, 0x55])


def mr_star_power(on: bool) -> bytes:
    return mr_star_frame(0x01, [1 if on else 0])


def mr_star_brightness(percent: int) -> bytes:
    pct = _clamp(percent, 0, 100)
    val = int(round(1000 * pct / 100.0))
    hi, lo = _split_uint16(val)
    return mr_star_frame(0x05, [hi, lo, 0x00, 0x00, 0x00, 0x00])


def mr_star_color(r: int, g: int, b: int) -> tuple[bytes, int]:
    """Return (HS color packet, brightness percent 0..100) for MR. Star controllers."""
    rf = _clamp(r, 0, 255) / 255.0
    gf = _clamp(g, 0, 255) / 255.0
    bf = _clamp(b, 0, 255) / 255.0
    h, s, v = colorsys.rgb_to_hsv(rf, gf, bf)
    hue = int(round(h * 360.0)) % 360
    sat10 = _clamp(int(round(s * 1000.0)), 0, 1000)
    val_pct = _clamp(int(round(v * 100.0)), 0, 100)

    hue_hi, hue_lo = _split_uint16(hue)
    sat_hi, sat_lo = _split_uint16(sat10)
    pkt = mr_star_frame(0x04, [hue_hi, hue_lo, sat_hi, sat_lo, 0x00, 0x00])
    return pkt, val_pct


def mr_star_effect(mode_id: int) -> bytes:
    hi, lo = _split_uint16(mode_id)
    return mr_star_frame(0x06, [hi, lo])


def mr_star_speed(percent: int) -> bytes:
    return mr_star_frame(0x08, [_clamp(percent, 0, 100)])
