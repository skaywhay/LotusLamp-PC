from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QWidget

from ..icons import make_nav_icon
from ..widgets import StudioComboBox

if TYPE_CHECKING:
    from ..main_window import MainWindow


def build_ambilight_page(win: MainWindow) -> QWidget:
    page, layout = win._make_scroll_page("page_screen")

    amb_cfg = win.cfg.get("ambilight", {})

    ctrl_card, ctrl_lay = win._make_card()
    ctrl_head = QHBoxLayout()
    ctrl_head.setSpacing(8)
    ctrl_title = win._bind_text(QLabel(), "screen_capture")
    ctrl_title.setObjectName("cardTitle")
    ctrl_head.addWidget(ctrl_title)
    ctrl_head.addStretch(1)
    win.amb_fps_label = QLabel(win._t("live_fps_idle"))
    win.amb_fps_label.setObjectName("monoMeta")
    ctrl_head.addWidget(win.amb_fps_label)
    ctrl_lay.addLayout(ctrl_head)

    mon_row = QHBoxLayout()
    mon_row.setSpacing(8)
    mon_lbl = win._bind_text(QLabel(), "monitor")
    mon_lbl.setFixedWidth(128)
    win.monitor_combo = win._configure_combo(StudioComboBox())
    refresh_mon_btn = QPushButton()
    refresh_mon_btn.setObjectName("iconBtn")
    win._bind_tooltip(refresh_mon_btn, "refresh_monitors_tip")
    refresh_mon_btn.setIcon(make_nav_icon("refresh", "#a1a1a6", 16))
    refresh_mon_btn.setIconSize(QSize(16, 16))
    refresh_mon_btn.clicked.connect(lambda _=False: win._populate_monitors(preserve_selection=True))
    mon_row.addWidget(mon_lbl)
    mon_row.addWidget(win.monitor_combo, 1)
    mon_row.addWidget(refresh_mon_btn)
    ctrl_lay.addLayout(mon_row)

    win._populate_monitors(preserve_selection=False)
    saved_mon = int(amb_cfg.get("monitor", 1))
    for i in range(win.monitor_combo.count()):
        if win.monitor_combo.itemData(i) == saved_mon:
            win.monitor_combo.setCurrentIndex(i)
            break
    win.monitor_combo.currentIndexChanged.connect(win._on_ambilight_params_changed)

    zone_row = QHBoxLayout()
    zone_row.setSpacing(8)
    zone_lbl = win._bind_text(QLabel(), "capture_zone")
    zone_lbl.setFixedWidth(128)
    win.zone_combo = win._configure_combo(StudioComboBox())
    win._populate_zone_combo(initial_key=str(amb_cfg.get("zone", "edges")))
    win.zone_combo.currentIndexChanged.connect(win._on_ambilight_params_changed)
    zone_row.addWidget(zone_lbl)
    zone_row.addWidget(win.zone_combo, 1)
    ctrl_lay.addLayout(zone_row)

    win.ambilight_btn = QPushButton(win._t("start_ambilight"))
    win.ambilight_btn.setObjectName("primaryBtn")
    win.ambilight_btn.setFixedHeight(36)
    win.ambilight_btn.clicked.connect(win._toggle_ambilight)
    ctrl_lay.addWidget(win.ambilight_btn)
    layout.addWidget(ctrl_card)

    tune_card, tune_lay = win._make_card()
    tune_head = QHBoxLayout()
    tune_head.setSpacing(8)
    tune_title = win._bind_text(QLabel(), "color_params")
    tune_title.setObjectName("cardTitle")
    tune_head.addWidget(tune_title)
    tune_head.addStretch(1)
    win.amb_reset_btn = win._bind_text(QPushButton(), "reset_defaults")
    win.amb_reset_btn.setObjectName("miniBtn")
    win.amb_reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    win.amb_reset_btn.clicked.connect(win._reset_ambilight_defaults)
    tune_head.addWidget(win.amb_reset_btn)
    tune_lay.addLayout(tune_head)

    win.slider_fps, win.label_fps = win._make_slider_row(
        tune_lay, "fps", 5, 25, int(amb_cfg.get("fps", 20)), win._on_ambilight_params_changed, suffix=" FPS"
    )
    win.slider_smooth, win.label_smooth = win._make_slider_row(
        tune_lay,
        "smoothing",
        0,
        90,
        int(float(amb_cfg.get("smoothing", 0.35)) * 100),
        win._on_ambilight_params_changed,
        suffix="%",
    )
    win.slider_sat, win.label_sat = win._make_slider_row(
        tune_lay,
        "saturation",
        50,
        250,
        int(float(amb_cfg.get("saturation", 1.45)) * 100),
        win._on_ambilight_params_changed,
        suffix="%",
    )
    win.slider_amb_br, win.label_amb_br = win._make_slider_row(
        tune_lay,
        "brightness",
        10,
        100,
        int(float(amb_cfg.get("brightness", 1.0)) * 100),
        win._on_ambilight_params_changed,
        suffix="%",
    )
    win.slider_amb_min, win.label_amb_min = win._make_slider_row(
        tune_lay,
        "min_brightness",
        0,
        30,
        int(float(amb_cfg.get("min_brightness", 0.03)) * 100),
        win._on_ambilight_params_changed,
        suffix="%",
    )

    # Black-screen auto-off row (0 = disabled, 1..60s)
    bo_row = QHBoxLayout()
    bo_row.setSpacing(12)
    bo_lbl = win._bind_text(QLabel(), "black_screen_off")
    bo_lbl.setFixedWidth(128)
    win.slider_amb_black_off = QSlider(Qt.Orientation.Horizontal)
    win.slider_amb_black_off.setRange(0, 60)
    bo_init = int(amb_cfg.get("black_screen_off_sec", 0))
    win.slider_amb_black_off.setValue(bo_init)
    win.label_amb_black_off = QLabel(win._format_black_off(bo_init))
    win.label_amb_black_off.setObjectName("monoValue")
    win.label_amb_black_off.setFixedWidth(56)
    win.label_amb_black_off.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def _on_bo(v: int) -> None:
        win.label_amb_black_off.setText(win._format_black_off(v))
        win._on_ambilight_params_changed()

    win.slider_amb_black_off.valueChanged.connect(_on_bo)
    bo_row.addWidget(bo_lbl)
    bo_row.addWidget(win.slider_amb_black_off, 1)
    bo_row.addWidget(win.label_amb_black_off)
    tune_lay.addLayout(bo_row)

    layout.addWidget(tune_card)
    layout.addStretch(1)
    return page
