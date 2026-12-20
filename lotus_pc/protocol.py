from __future__ import annotations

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


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, int(value)))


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
