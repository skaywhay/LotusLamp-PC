"""Modular UI page builders for LotusLamp X."""

from .ambilight_page import build_ambilight_page
from .audio_page import build_audio_page
from .color_page import PRESET_COLORS, build_color_page
from .effects_page import build_effects_page
from .settings_page import build_settings_page

__all__ = [
    "PRESET_COLORS",
    "build_ambilight_page",
    "build_audio_page",
    "build_color_page",
    "build_effects_page",
    "build_settings_page",
]
