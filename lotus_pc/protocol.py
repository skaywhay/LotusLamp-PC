from __future__ import annotations

import colorsys
from functools import lru_cache

PROTOCOLS: dict[str, str] = {
    "auto": "Автоопределение",
    "lotus": "LotusLamp X / ELK-BLEDOM (7E…EF)",
    "mr_star": "MR. Star / GATT--DEMO (BC…55)",
}

COLOR_ORDERS: tuple[str, ...] = ("RGB", "GRB", "RBG", "GBR", "BRG", "BGR")


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, int(value)))


def _split_uint16(value: int) -> tuple[int, int]:
    v = _clamp(value, 0, 0xFFFF)
    return (v >> 8) & 0xFF, v & 0xFF


@lru_cache(maxsize=32)
def _gamma_lut(gamma_hundredths: int) -> tuple[int, ...]:
    gamma = max(1.0, min(3.0, gamma_hundredths / 100.0))
    if abs(gamma - 1.0) < 1e-4:
        return tuple(range(256))
    lut: list[int] = [0]
    for i in range(1, 255):
        v = int(round(((i / 255.0) ** gamma) * 255.0))
        lut.append(_clamp(v, 0, 255))
    lut.append(255)
    return tuple(lut)


def apply_gamma(r: int, g: int, b: int, gamma: float = 2.0) -> tuple[int, int, int]:
    """Apply perceptual LED gamma LUT to RGB values (preserves 0 and 255 endpoints)."""
    g_clamped = max(1.0, min(3.0, float(gamma)))
    lut = _gamma_lut(int(round(g_clamped * 100)))
    return (
        lut[_clamp(r, 0, 255)],
        lut[_clamp(g, 0, 255)],
        lut[_clamp(b, 0, 255)],
    )


def remap_rgb(r: int, g: int, b: int, order: str = "RGB") -> tuple[int, int, int]:
    """Remap RGB channels to match strip wire/IC order (RGB, GRB, RBG, GBR, BRG, BGR)."""
    key = (order or "RGB").upper()
    if key not in COLOR_ORDERS:
        return r, g, b
    channels = {"R": r, "G": g, "B": b}
    return channels[key[0]], channels[key[1]], channels[key[2]]


# Structured effect metadata: (mode_id, i18n_key)
LOTUS_EFFECT_ITEMS: tuple[tuple[int, str], ...] = (
    (0x87, "ef_lotus_87"),
    (0x88, "ef_lotus_88"),
    (0x89, "ef_lotus_89"),
    (0x8A, "ef_lotus_8a"),
    (0x8B, "ef_lotus_8b"),
    (0x8C, "ef_lotus_8c"),
    (0x8D, "ef_lotus_8d"),
    (0x8E, "ef_lotus_8e"),
    (0x8F, "ef_lotus_8f"),
    (0x90, "ef_lotus_90"),
    (0x91, "ef_lotus_91"),
    (0x92, "ef_lotus_92"),
    (0x93, "ef_lotus_93"),
    (0x94, "ef_lotus_94"),
    (0x95, "ef_lotus_95"),
    (0x96, "ef_lotus_96"),
    (0x97, "ef_lotus_97"),
    (0x98, "ef_lotus_98"),
)

MR_STAR_EFFECT_ITEMS: tuple[tuple[int, str], ...] = (
    (1, "ef_mr_1"),
    (2, "ef_mr_2"),
    (3, "ef_mr_3"),
    (4, "ef_mr_4"),
    (7, "ef_mr_7"),
    (10, "ef_mr_10"),
    (26, "ef_mr_26"),
    (29, "ef_mr_29"),
    (35, "ef_mr_35"),
    (45, "ef_mr_45"),
    (46, "ef_mr_46"),
    (48, "ef_mr_48"),
    (49, "ef_mr_49"),
    (50, "ef_mr_50"),
    (53, "ef_mr_53"),
    (54, "ef_mr_54"),
    (55, "ef_mr_55"),
    (56, "ef_mr_56"),
    (76, "ef_mr_76"),
    (84, "ef_mr_84"),
    (86, "ef_mr_86"),
    (91, "ef_mr_91"),
)

# Backwards-compatible display dictionaries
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


def get_effect_items(proto: str) -> tuple[tuple[int, str], ...]:
    if proto == "mr_star":
        return MR_STAR_EFFECT_ITEMS
    return LOTUS_EFFECT_ITEMS


def get_effects(proto: str) -> dict[str, int]:
    if proto == "mr_star":
        return MR_STAR_EFFECTS
    return BUILTIN_EFFECTS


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


def mr_star_color(r: int, g: int, b: int, master_brightness: int = 100) -> tuple[bytes, int]:
    """Return (HS color packet, effective brightness percent 0..100) for MR. Star controllers."""
    rf = _clamp(r, 0, 255) / 255.0
    gf = _clamp(g, 0, 255) / 255.0
    bf = _clamp(b, 0, 255) / 255.0
    h, s, v = colorsys.rgb_to_hsv(rf, gf, bf)
    hue = int(round(h * 360.0)) % 360
    sat10 = _clamp(int(round(s * 1000.0)), 0, 1000)
    master_scale = _clamp(master_brightness, 0, 100) / 100.0
    val_pct = _clamp(int(round(v * 100.0 * master_scale)), 0, 100)

    hue_hi, hue_lo = _split_uint16(hue)
    sat_hi, sat_lo = _split_uint16(sat10)
    pkt = mr_star_frame(0x04, [hue_hi, hue_lo, sat_hi, sat_lo, 0x00, 0x00])
    return pkt, val_pct


def mr_star_effect(mode_id: int) -> bytes:
    hi, lo = _split_uint16(mode_id)
    return mr_star_frame(0x06, [hi, lo])


def mr_star_speed(percent: int) -> bytes:
    return mr_star_frame(0x08, [_clamp(percent, 0, 100)])
