from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..color_studio import HexSwatchPreview, HSVColorPad, HueStrip, KelvinBar
from ..icons import make_nav_icon
from ..widgets import ColorSwatchButton

if TYPE_CHECKING:
    from ..main_window import MainWindow

PRESET_COLORS: list[tuple[str, tuple[int, int, int]]] = [
    ("preset_red", (255, 0, 0)),
    ("preset_orange", (255, 80, 0)),
    ("preset_amber", (255, 200, 0)),
    ("preset_green", (0, 255, 0)),
    ("preset_cyan", (0, 255, 255)),
    ("preset_blue", (0, 0, 255)),
    ("preset_purple", (150, 0, 255)),
    ("preset_pink", (255, 0, 150)),
    ("preset_warm_white", (255, 195, 120)),
    ("preset_cool_white", (255, 255, 255)),
]


def build_color_page(win: MainWindow) -> QWidget:
    page, layout = win._make_scroll_page("page_color")

    columns = QHBoxLayout()
    columns.setContentsMargins(0, 0, 0, 0)
    columns.setSpacing(16)

    # ---- Left Column: Interactive 2D HSV Pad + Hue + Kelvin + Quick Swatches
    left_col = QVBoxLayout()
    left_col.setContentsMargins(0, 0, 0, 0)
    left_col.setSpacing(12)

    studio_card, studio_lay = win._make_card()
    st_head = QHBoxLayout()
    st_head.setSpacing(8)
    st_title = win._bind_text(QLabel(), "color_studio")
    st_title.setObjectName("cardTitle")
    st_head.addWidget(st_title)
    st_head.addStretch(1)
    win.hsv_meta_label = QLabel("")
    win.hsv_meta_label.setObjectName("monoMeta")
    st_head.addWidget(win.hsv_meta_label)
    studio_lay.addLayout(st_head)

    win.color_pad = HSVColorPad()
    win.color_pad.sv_changed.connect(win._on_pad_sv_changed)
    studio_lay.addWidget(win.color_pad)

    win.hue_strip = HueStrip()
    win.hue_strip.hue_changed.connect(win._on_hue_changed)
    studio_lay.addWidget(win.hue_strip)

    k_sep = QFrame()
    k_sep.setObjectName("hairline")
    studio_lay.addWidget(k_sep)

    k_head = QHBoxLayout()
    k_head.setSpacing(8)
    k_title = win._bind_text(QLabel(), "white_temp")
    k_title.setObjectName("cardTitle")
    k_head.addWidget(k_title)
    k_head.addStretch(1)
    win.kelvin_meta_label = QLabel(f"{win._kelvin}K")
    win.kelvin_meta_label.setObjectName("monoMeta")
    k_head.addWidget(win.kelvin_meta_label)
    k_btns = QHBoxLayout()
    k_btns.setSpacing(4)
    for k_val, k_key in ((2700, "kelvin_2700"), (4000, "kelvin_4000"), (6500, "kelvin_6500")):
        k_btn = win._bind_text(QPushButton(), k_key)
        k_btn.setObjectName("miniBtn")
        k_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        k_btn.clicked.connect(lambda _=False, kv=k_val: win._apply_kelvin_preset(kv))
        k_btns.addWidget(k_btn)
    k_head.addLayout(k_btns)
    studio_lay.addLayout(k_head)

    win.kelvin_bar = KelvinBar()
    win.kelvin_bar.set_kelvin(win._kelvin)
    win.kelvin_bar.kelvin_changed.connect(win._on_kelvin_changed)
    studio_lay.addWidget(win.kelvin_bar)
    left_col.addWidget(studio_card)

    # Quick Swatches Card
    sw_card, sw_lay = win._make_card()
    sw_head = QHBoxLayout()
    sw_head.setSpacing(8)
    sw_title = win._bind_text(QLabel(), "quick_colors")
    sw_title.setObjectName("cardTitle")
    sw_head.addWidget(sw_title)
    sw_head.addStretch(1)

    pick_btn = win._bind_text(QPushButton(), "btn_palette")
    pick_btn.setObjectName("miniBtn")
    pick_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    pick_btn.clicked.connect(win._open_color_dialog)
    sw_head.addWidget(pick_btn)
    sw_lay.addLayout(sw_head)

    sw_grid = QGridLayout()
    sw_grid.setContentsMargins(0, 0, 0, 0)
    sw_grid.setHorizontalSpacing(8)
    sw_grid.setVerticalSpacing(8)
    for idx, (name_key, rgb) in enumerate(PRESET_COLORS):
        btn = ColorSwatchButton(rgb)
        win._bind_tooltip(btn, name_key)
        btn.clicked.connect(lambda _=False, c=rgb: win._apply_manual_color(*c))
        sw_grid.addWidget(btn, idx // 5, idx % 5)
        win._swatch_buttons.append((btn, rgb, name_key))
    sw_lay.addLayout(sw_grid)
    left_col.addWidget(sw_card)
    left_col.addStretch(1)

    # ---- Right Column: HEX + RGB + Brightness + Saved Presets + Sleep Timer
    right_col = QVBoxLayout()
    right_col.setContentsMargins(0, 0, 0, 0)
    right_col.setSpacing(12)

    ch_card, ch_lay = win._make_card("channels_brightness")

    hex_row = QHBoxLayout()
    hex_row.setSpacing(8)
    r, g, b = win._current_rgb
    win.hex_preview = HexSwatchPreview(win._current_rgb)
    win.hex_input = QLineEdit(f"#{r:02X}{g:02X}{b:02X}")
    win.hex_input.setMaxLength(7)
    win.hex_input.setProperty("invalid", False)
    win.hex_input.textChanged.connect(win._on_hex_text_changed)
    win.hex_input.editingFinished.connect(win._on_hex_committed)
    win.copy_hex_btn = QPushButton()
    win.copy_hex_btn.setObjectName("iconBtn")
    win.copy_hex_btn.setIcon(make_nav_icon("copy", "#a1a1a6", 16))
    win.copy_hex_btn.setIconSize(QSize(16, 16))
    win.copy_hex_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    win._bind_tooltip(win.copy_hex_btn, "copy_hex_tip")
    win.copy_hex_btn.clicked.connect(win._copy_hex)
    hex_row.addWidget(win.hex_preview)
    hex_row.addWidget(win.hex_input, 1)
    hex_row.addWidget(win.copy_hex_btn)
    ch_lay.addLayout(hex_row)

    hex_sep = QFrame()
    hex_sep.setObjectName("hairline")
    ch_lay.addWidget(hex_sep)

    win.slider_r, win.label_r = win._make_slider_row(
        ch_lay, "red", 0, 255, r, win._on_rgb_slider, label_width=92, dot_color="#e5484d"
    )
    win.slider_g, win.label_g = win._make_slider_row(
        ch_lay, "green", 0, 255, g, win._on_rgb_slider, label_width=92, dot_color="#4cc38a"
    )
    win.slider_b, win.label_b = win._make_slider_row(
        ch_lay, "blue", 0, 255, b, win._on_rgb_slider, label_width=92, dot_color="#4c8bf5"
    )

    sep = QFrame()
    sep.setObjectName("hairline")
    ch_lay.addWidget(sep)

    win.slider_brightness, win.label_brightness = win._make_slider_row(
        ch_lay,
        "brightness",
        0,
        100,
        int(win.cfg.get("brightness", 100)),
        win._on_brightness_changed,
        suffix="%",
        label_width=92,
    )
    right_col.addWidget(ch_card)

    # Saved User Presets Card
    up_card, up_lay = win._make_card()
    up_head = QHBoxLayout()
    up_head.setSpacing(8)
    up_title = win._bind_text(QLabel(), "user_presets")
    up_title.setObjectName("cardTitle")
    up_head.addWidget(up_title)
    win.preset_count_label = QLabel(f"0/{win._max_user_presets}")
    win.preset_count_label.setObjectName("monoMeta")
    up_head.addWidget(win.preset_count_label)
    up_head.addStretch(1)

    win.save_preset_btn = win._bind_text(QPushButton(), "btn_save_preset")
    win.save_preset_btn.setObjectName("miniBtn")
    win.save_preset_btn.setIcon(make_nav_icon("plus", "#a1a1a6", 14))
    win.save_preset_btn.setIconSize(QSize(14, 14))
    win.save_preset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    win.save_preset_btn.clicked.connect(win._save_current_preset)
    up_head.addWidget(win.save_preset_btn)
    up_lay.addLayout(up_head)

    win.preset_empty_label = win._bind_text(QLabel(), "preset_empty_hint")
    win.preset_empty_label.setObjectName("mutedNote")
    win.preset_empty_label.setWordWrap(True)
    up_lay.addWidget(win.preset_empty_label)

    win.user_presets_grid = QGridLayout()
    win.user_presets_grid.setContentsMargins(0, 0, 0, 0)
    win.user_presets_grid.setHorizontalSpacing(8)
    win.user_presets_grid.setVerticalSpacing(8)
    up_lay.addLayout(win.user_presets_grid)
    right_col.addWidget(up_card)

    # Sleep Timer Card
    sleep_card, sleep_lay = win._make_card("sleep_timer_card")
    win.slider_sleep_min, win.label_sleep_min = win._make_slider_row(
        sleep_lay,
        "sleep_minutes",
        1,
        60,
        15,
        lambda: None,
        suffix="m",
        label_width=92,
    )
    sleep_row = QHBoxLayout()
    sleep_row.setSpacing(8)
    win.sleep_status_label = QLabel(win._t("sleep_idle"))
    win.sleep_status_label.setObjectName("mutedNote")
    win.sleep_status_label.setWordWrap(True)
    sleep_row.addWidget(win.sleep_status_label, 1)
    win.sleep_btn = QPushButton(win._t("sleep_start"))
    win.sleep_btn.setObjectName("miniBtn")
    win.sleep_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    win.sleep_btn.clicked.connect(win._toggle_sleep_timer)
    sleep_row.addWidget(win.sleep_btn)
    sleep_lay.addLayout(sleep_row)
    right_col.addWidget(sleep_card)

    right_col.addStretch(1)

    columns.addLayout(left_col, 11)
    columns.addLayout(right_col, 9)
    layout.addLayout(columns)
    layout.addStretch(1)

    win._rebuild_user_presets()
    win._sync_color_controls(update_hsv_from_rgb=True)
    return page
