from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..effects_engine import SOFTWARE_EFFECTS
from ..widgets import ColorSwatchButton, StudioCheckBox

if TYPE_CHECKING:
    from ..main_window import MainWindow


def build_effects_page(win: MainWindow) -> QWidget:
    page, layout = win._make_scroll_page("page_effects")

    spd_card, spd_lay = win._make_card("anim_speed")
    win.slider_speed, win.label_speed = win._make_slider_row(
        spd_lay,
        "speed",
        0,
        100,
        int(win.cfg.get("effect_speed", 60)),
        win._on_speed_changed,
        suffix="%",
        label_width=128,
    )
    layout.addWidget(spd_card)

    # Software smooth effects (25 Hz over BLE _color_pump)
    sw_card, sw_lay = win._make_card()
    sw_head = QHBoxLayout()
    sw_head.setSpacing(8)
    sw_title = win._bind_text(QLabel(), "software_modes")
    sw_title.setObjectName("cardTitle")
    sw_head.addWidget(sw_title)
    sw_head.addStretch(1)

    color_a_lbl = win._bind_text(QLabel(), "sw_color_a")
    color_a_lbl.setObjectName("mutedNote")
    sw_head.addWidget(color_a_lbl)
    win.sw_color_a_btn = ColorSwatchButton(win._sw_color_a)
    win.sw_color_a_btn.setFixedSize(32, 22)
    win.sw_color_a_btn.clicked.connect(win._pick_sw_color_a)
    sw_head.addWidget(win.sw_color_a_btn)

    color_b_lbl = win._bind_text(QLabel(), "sw_color_b")
    color_b_lbl.setObjectName("mutedNote")
    sw_head.addWidget(color_b_lbl)
    win.sw_color_b_btn = ColorSwatchButton(win._sw_color_b)
    win.sw_color_b_btn.setFixedSize(32, 22)
    win.sw_color_b_btn.clicked.connect(win._pick_sw_color_b)
    sw_head.addWidget(win.sw_color_b_btn)
    sw_lay.addLayout(sw_head)

    sw_grid = QGridLayout()
    sw_grid.setContentsMargins(0, 0, 0, 0)
    sw_grid.setSpacing(8)
    for idx, mode_key in enumerate(SOFTWARE_EFFECTS):
        btn = win._bind_text(QPushButton(), f"sw_{mode_key}")
        btn.setObjectName("effectBtn")
        btn.setCheckable(True)
        btn.setMinimumWidth(0)
        btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        btn.clicked.connect(lambda _=False, mk=mode_key, b=btn: win._apply_software_effect(mk, b))
        sw_grid.addWidget(btn, idx // 2, idx % 2)
        win._sw_effect_buttons.append((btn, mode_key))
    sw_lay.addLayout(sw_grid)
    layout.addWidget(sw_card)

    # Hardware built-in effects
    ef_card, ef_lay = win._make_card()
    ef_head = QHBoxLayout()
    ef_head.setSpacing(8)
    ef_title = win._bind_text(QLabel(), "builtin_modes")
    ef_title.setObjectName("cardTitle")
    ef_head.addWidget(ef_title)
    ef_head.addStretch(1)
    win.chk_fav_only = win._bind_text(StudioCheckBox(), "favorites_only")
    win.chk_fav_only.stateChanged.connect(lambda _=0: win._rebuild_effects_grid(win.ble.active_protocol))
    ef_head.addWidget(win.chk_fav_only)
    ef_lay.addLayout(ef_head)

    win._effects_scroll = QScrollArea()
    win._effects_scroll.setWidgetResizable(True)
    win._effects_scroll.setFrameShape(QFrame.Shape.NoFrame)
    win._effects_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    win._effects_scroll.setMinimumHeight(210)
    win._effects_inner = QWidget()
    win._effects_grid = QGridLayout(win._effects_inner)
    win._effects_grid.setContentsMargins(0, 0, 8, 0)
    win._effects_grid.setSpacing(8)
    win._rebuild_effects_grid(win.ble.active_protocol)

    win._effects_scroll.setWidget(win._effects_inner)
    ef_lay.addWidget(win._effects_scroll, 1)
    layout.addWidget(ef_card, 1)
    return page
