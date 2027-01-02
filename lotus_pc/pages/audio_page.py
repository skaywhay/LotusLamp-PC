from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QWidget

from ..icons import make_nav_icon
from ..widgets import ColorSwatchButton, RefreshableComboBox, StatusDot, StudioCheckBox, StudioComboBox

if TYPE_CHECKING:
    from ..main_window import MainWindow


def build_audio_page(win: MainWindow) -> QWidget:
    page, layout = win._make_scroll_page("page_music")

    aud_cfg = win.cfg.get("audio", {})

    ctrl_card, ctrl_lay = win._make_card("audio_capture")

    src_row = QHBoxLayout()
    src_row.setSpacing(8)
    src_lbl = win._bind_text(QLabel(), "source")
    src_lbl.setFixedWidth(128)
    win.audio_device_combo = win._configure_combo(RefreshableComboBox())
    win.audio_device_combo.before_popup.connect(
        lambda: win._populate_audio_devices(refresh_devices=not win._audio_devices_loaded)
    )
    refresh_aud_btn = QPushButton()
    refresh_aud_btn.setObjectName("iconBtn")
    win._bind_tooltip(refresh_aud_btn, "refresh_audio_tip")
    refresh_aud_btn.setIcon(make_nav_icon("refresh", "#a1a1a6", 16))
    refresh_aud_btn.setIconSize(QSize(16, 16))
    refresh_aud_btn.clicked.connect(lambda _=False: win._populate_audio_devices(refresh_devices=True))
    src_row.addWidget(src_lbl)
    src_row.addWidget(win.audio_device_combo, 1)
    src_row.addWidget(refresh_aud_btn)
    ctrl_lay.addLayout(src_row)

    # Defer WASAPI/process enumeration until Music tab is opened or capture starts
    saved_kind = str(aud_cfg.get("source_kind", "device"))
    saved_exe = str(aud_cfg.get("target_exe", "") or "")
    saved_idx = aud_cfg.get("device_index", None)
    if saved_kind == "pid" and saved_exe:
        win.audio_device_combo.addItem(
            win._t("source_window_prefix", label=saved_exe),
            {"kind": "pid", "pid": None, "exe": saved_exe},
        )
    else:
        win.audio_device_combo.addItem(
            win._t("source_system_default"),
            {"kind": "device", "index": saved_idx},
        )
    win.audio_device_combo.currentIndexChanged.connect(win._on_audio_device_changed)

    mode_row = QHBoxLayout()
    mode_row.setSpacing(8)
    mode_lbl = win._bind_text(QLabel(), "mode")
    mode_lbl.setFixedWidth(128)
    win.audio_mode_combo = win._configure_combo(StudioComboBox())
    win._populate_audio_mode_combo(initial_key=str(aud_cfg.get("mode", "kick_flash")))
    win.audio_mode_combo.currentIndexChanged.connect(win._on_audio_params_changed)
    win.audio_optimal_btn = win._bind_text(QPushButton(), "btn_audio_optimal")
    win.audio_optimal_btn.setObjectName("subtleBtn")
    win._bind_tooltip(win.audio_optimal_btn, "btn_audio_optimal_tip")
    win.audio_optimal_btn.clicked.connect(win._apply_audio_mode_preset)
    mode_row.addWidget(mode_lbl)
    mode_row.addWidget(win.audio_mode_combo, 1)
    mode_row.addWidget(win.audio_optimal_btn)
    ctrl_lay.addLayout(mode_row)

    pal_row = QHBoxLayout()
    pal_row.setSpacing(8)
    pal_lbl = win._bind_text(QLabel(), "audio_palette")
    pal_lbl.setFixedWidth(128)
    win.audio_palette_combo = win._configure_combo(StudioComboBox())
    win._populate_audio_palette_combo(initial_key=str(aud_cfg.get("palette", "rainbow")))
    win.audio_palette_combo.currentIndexChanged.connect(win._on_audio_params_changed)
    win.audio_custom_color_btn = ColorSwatchButton(win._audio_custom_color)
    win.audio_custom_color_btn.setFixedSize(36, 32)
    win.audio_custom_color_btn.clicked.connect(win._pick_audio_custom_color)
    pal_row.addWidget(pal_lbl)
    pal_row.addWidget(win.audio_palette_combo, 1)
    pal_row.addWidget(win.audio_custom_color_btn)
    ctrl_lay.addLayout(pal_row)

    win.slider_sens, win.label_sens = win._make_slider_row(
        ctrl_lay,
        "sensitivity",
        30,
        400,
        int(float(aud_cfg.get("sensitivity", 1.6)) * 100),
        win._on_audio_params_changed,
        suffix="%",
    )
    win.slider_react, win.label_react = win._make_slider_row(
        ctrl_lay,
        "reactivity",
        20,
        100,
        int(float(aud_cfg.get("reactivity", 0.65)) * 100),
        win._on_audio_params_changed,
        suffix="%",
    )
    win.slider_aud_br, win.label_aud_br = win._make_slider_row(
        ctrl_lay,
        "brightness",
        10,
        100,
        int(float(aud_cfg.get("brightness", 1.0)) * 100),
        win._on_audio_params_changed,
        suffix="%",
    )
    win.slider_aud_min_br, win.label_aud_min_br = win._make_slider_row(
        ctrl_lay,
        "audio_min_brightness",
        0,
        40,
        int(float(aud_cfg.get("min_brightness", 0.12)) * 100),
        win._on_audio_params_changed,
        suffix="%",
    )

    # Noise Gate slider (5..200 => 0.0005..0.0200)
    ng_row = QHBoxLayout()
    ng_row.setSpacing(12)
    ng_lbl = win._bind_text(QLabel(), "noise_gate")
    ng_lbl.setFixedWidth(128)
    ng_init = max(5, min(200, int(round(float(aud_cfg.get("noise_gate", 0.0015)) * 10000))))
    win.slider_noise_gate = QSlider(Qt.Orientation.Horizontal)
    win.slider_noise_gate.setRange(5, 200)
    win.slider_noise_gate.setValue(ng_init)
    win.label_noise_gate = QLabel(f"{ng_init / 100.0:.2f}%")
    win.label_noise_gate.setObjectName("monoValue")
    win.label_noise_gate.setFixedWidth(56)
    win.label_noise_gate.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def _on_ng(v: int) -> None:
        win.label_noise_gate.setText(f"{v / 100.0:.2f}%")
        win._on_audio_params_changed()

    win.slider_noise_gate.valueChanged.connect(_on_ng)
    ng_row.addWidget(ng_lbl)
    ng_row.addWidget(win.slider_noise_gate, 1)
    ng_row.addWidget(win.label_noise_gate)
    ctrl_lay.addLayout(ng_row)

    win.chk_aud_fixed_br = win._bind_text(StudioCheckBox(), "fixed_brightness")
    win.chk_aud_fixed_br.setChecked(bool(aud_cfg.get("fixed_brightness", False)))
    win.chk_aud_fixed_br.stateChanged.connect(win._on_audio_params_changed)
    ctrl_lay.addWidget(win.chk_aud_fixed_br)

    win.chk_aud_silence_fallback = win._bind_text(StudioCheckBox(), "silence_fallback")
    win.chk_aud_silence_fallback.setChecked(bool(aud_cfg.get("silence_fallback", False)))
    win.chk_aud_silence_fallback.stateChanged.connect(win._on_audio_params_changed)
    ctrl_lay.addWidget(win.chk_aud_silence_fallback)

    win.audio_btn = QPushButton(win._t("start_audio"))
    win.audio_btn.setObjectName("primaryBtn")
    win.audio_btn.setFixedHeight(36)
    win.audio_btn.clicked.connect(win._toggle_audio)
    ctrl_lay.addWidget(win.audio_btn)
    layout.addWidget(ctrl_card)

    # Studio 3-band hardware VU analyzer card
    an_card, an_lay = win._make_card()
    head = QHBoxLayout()
    head.setSpacing(8)
    an_title = win._bind_text(QLabel(), "analyzer")
    an_title.setObjectName("cardTitle")
    head.addWidget(an_title)
    head.addStretch(1)
    win.bpm_label = QLabel(win._t("bpm_idle"))
    win.bpm_label.setObjectName("monoMeta")
    head.addWidget(win.bpm_label, 0, Qt.AlignmentFlag.AlignVCenter)
    win.beat_dot = StatusDot("#2e2e33")
    win.beat_label = win._bind_text(QLabel(), "beat")
    win.beat_label.setObjectName("monoMeta")
    head.addWidget(win.beat_dot, 0, Qt.AlignmentFlag.AlignVCenter)
    head.addWidget(win.beat_label, 0, Qt.AlignmentFlag.AlignVCenter)
    an_lay.addLayout(head)

    win.bar_bass = win._make_band_bar(an_lay, "bass", "#ededed")
    win.bar_mid = win._make_band_bar(an_lay, "mid", "#c8c8ce")
    win.bar_treble = win._make_band_bar(an_lay, "treble", "#9a9aa2")
    layout.addWidget(an_card)
    layout.addStretch(1)
    return page
