from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QWidget,
)

from ..config import get_autostart
from ..i18n import LANGUAGES
from ..version import __version__
from ..widgets import RgbTestButton, StudioCheckBox, StudioComboBox

if TYPE_CHECKING:
    from ..main_window import MainWindow


def build_settings_page(win: MainWindow) -> QWidget:
    page, layout = win._make_scroll_page("page_settings")

    sys_card, sys_lay = win._make_card("conn_and_sys")

    lang_row = QHBoxLayout()
    lang_row.setSpacing(8)
    lang_lbl = win._bind_text(QLabel(), "language")
    lang_lbl.setFixedWidth(128)
    win.lang_combo = win._configure_combo(StudioComboBox())
    for code, label in LANGUAGES.items():
        win.lang_combo.addItem(label, code)
    lang_idx = win.lang_combo.findData(win._lang)
    if lang_idx >= 0:
        win.lang_combo.setCurrentIndex(lang_idx)
    win.lang_combo.currentIndexChanged.connect(win._on_language_changed)
    lang_row.addWidget(lang_lbl)
    lang_row.addWidget(win.lang_combo, 1)
    sys_lay.addLayout(lang_row)

    proto_row = QHBoxLayout()
    proto_row.setSpacing(8)
    proto_lbl = win._bind_text(QLabel(), "strip_protocol")
    proto_lbl.setFixedWidth(128)
    win.protocol_combo = win._configure_combo(StudioComboBox())
    win._populate_protocol_combo(initial_key=str(win.cfg.get("protocol", "auto")))
    win.protocol_combo.currentIndexChanged.connect(win._on_protocol_combo_changed)
    proto_row.addWidget(proto_lbl)
    proto_row.addWidget(win.protocol_combo, 1)
    sys_lay.addLayout(proto_row)

    ord_row = QHBoxLayout()
    ord_row.setSpacing(8)
    ord_lbl = win._bind_text(QLabel(), "color_order")
    ord_lbl.setFixedWidth(128)
    win.color_order_combo = win._configure_combo(StudioComboBox())
    win._populate_color_order_combo(initial_key=str(win.cfg.get("color_order", "RGB")).upper())
    win.color_order_combo.currentIndexChanged.connect(win._on_color_order_changed)
    ord_row.addWidget(ord_lbl)
    ord_row.addWidget(win.color_order_combo, 1)
    for ch_label, ch_rgb, ch_hex, tip_key in (
        ("R", (255, 0, 0), "#e5484d", "test_red_tip"),
        ("G", (0, 255, 0), "#4cc38a", "test_green_tip"),
        ("B", (0, 0, 255), "#4c8bf5", "test_blue_tip"),
    ):
        tbtn = RgbTestButton(ch_label, ch_hex)
        win._bind_tooltip(tbtn, tip_key)
        tbtn.clicked.connect(lambda _=False, c=ch_rgb: win._apply_manual_color(*c))
        ord_row.addWidget(tbtn)
    sys_lay.addLayout(ord_row)

    pv_row = QHBoxLayout()
    pv_row.setSpacing(8)
    pv_lbl = win._bind_text(QLabel(), "power_cmd")
    pv_lbl.setFixedWidth(128)
    win.power_variant_combo = win._configure_combo(StudioComboBox())
    win._populate_power_variant_combo(initial_key=str(win.cfg.get("power_variant", "standard")))
    win.power_variant_combo.currentIndexChanged.connect(win._save_settings)
    win.test_power_btn = win._bind_text(QPushButton(), "test_power_btn")
    win._bind_tooltip(win.test_power_btn, "test_power_tip")
    win.test_power_btn.clicked.connect(win._test_power_variant)
    pv_row.addWidget(pv_lbl)
    pv_row.addWidget(win.power_variant_combo, 1)
    pv_row.addWidget(win.test_power_btn)
    sys_lay.addLayout(pv_row)

    # Gamma correction toggle + curve value
    win.chk_gamma = win._bind_text(StudioCheckBox(), "gamma_correction")
    win.chk_gamma.setChecked(bool(win.cfg.get("gamma_enabled", False)))
    win.chk_gamma.stateChanged.connect(win._on_gamma_changed)
    sys_lay.addWidget(win.chk_gamma)

    gamma_row = QHBoxLayout()
    gamma_row.setSpacing(12)
    gamma_lbl = win._bind_text(QLabel(), "gamma_value")
    gamma_lbl.setFixedWidth(128)
    g_init = max(10, min(30, int(round(float(win.cfg.get("gamma_value", 2.0)) * 10))))
    win.slider_gamma = QSlider(Qt.Orientation.Horizontal)
    win.slider_gamma.setRange(10, 30)
    win.slider_gamma.setValue(g_init)
    win.label_gamma = QLabel(f"{g_init / 10.0:.1f}")
    win.label_gamma.setObjectName("monoValue")
    win.label_gamma.setFixedWidth(56)
    win.label_gamma.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def _on_g_val(v: int) -> None:
        win.label_gamma.setText(f"{v / 10.0:.1f}")
        win._on_gamma_changed()

    win.slider_gamma.valueChanged.connect(_on_g_val)
    gamma_row.addWidget(gamma_lbl)
    gamma_row.addWidget(win.slider_gamma, 1)
    gamma_row.addWidget(win.label_gamma)
    sys_lay.addLayout(gamma_row)

    # BLE color interval (20..80 ms)
    win.slider_ble_interval, win.label_ble_interval = win._make_slider_row(
        sys_lay,
        "ble_interval",
        20,
        80,
        max(20, min(80, int(win.cfg.get("ble_interval_ms", 40)))),
        win._on_ble_interval_changed,
        suffix=" ms",
    )

    win.chk_restore_on_connect = win._bind_text(StudioCheckBox(), "chk_restore_on_connect")
    win.chk_restore_on_connect.setChecked(bool(win.cfg.get("restore_state_on_connect", True)))
    win.chk_restore_on_connect.stateChanged.connect(win._save_settings)
    sys_lay.addWidget(win.chk_restore_on_connect)

    win.chk_auto_connect = win._bind_text(StudioCheckBox(), "chk_auto_connect")
    win.chk_auto_connect.setChecked(bool(win.cfg.get("auto_connect", True)))
    win.chk_auto_connect.stateChanged.connect(win._save_settings)
    sys_lay.addWidget(win.chk_auto_connect)

    win.chk_tray = win._bind_text(StudioCheckBox(), "chk_tray")
    win.chk_tray.setChecked(bool(win.cfg.get("minimize_to_tray", True)))
    win.chk_tray.stateChanged.connect(win._save_settings)
    sys_lay.addWidget(win.chk_tray)

    win.chk_autostart = win._bind_text(StudioCheckBox(), "chk_autostart")
    win.chk_autostart.setChecked(get_autostart())
    win.chk_autostart.stateChanged.connect(win._on_autostart_toggled)
    sys_lay.addWidget(win.chk_autostart)

    win.chk_updates = win._bind_text(StudioCheckBox(), "chk_updates")
    win.chk_updates.setChecked(bool(win.cfg.get("check_updates", True)))
    win.chk_updates.stateChanged.connect(win._save_settings)
    sys_lay.addWidget(win.chk_updates)
    layout.addWidget(sys_card)

    # Updates card
    upd_card, upd_lay = win._make_card("updates_card")
    upd_row = QHBoxLayout()
    upd_row.setSpacing(8)
    win.update_status_label = QLabel(win._t("current_version", version=__version__))
    win.update_status_label.setObjectName("monoMeta")
    win.update_status_label.setWordWrap(True)
    upd_row.addWidget(win.update_status_label, 1)
    win.whats_new_btn = win._bind_text(QPushButton(), "btn_whats_new")
    win.whats_new_btn.clicked.connect(win._show_release_notes)
    win.whats_new_btn.hide()
    upd_row.addWidget(win.whats_new_btn)
    win.check_update_btn = win._bind_text(QPushButton(), "btn_check")
    win.check_update_btn.clicked.connect(win._on_check_updates_clicked)
    upd_row.addWidget(win.check_update_btn)
    upd_lay.addLayout(upd_row)
    layout.addWidget(upd_card)

    # Hotkeys card
    hk_card, hk_lay = win._make_card("hotkeys_card")
    shortcuts = [
        (["Ctrl", "Alt", "L"], "hk_power"),
        (["Ctrl", "Alt", "A"], "hk_ambilight"),
        (["Ctrl", "Alt", "M"], "hk_audio"),
    ]
    for keys, desc_key in shortcuts:
        row = QHBoxLayout()
        row.setSpacing(8)
        caps_wrap = QWidget()
        caps_wrap.setFixedWidth(128)
        caps_lay = QHBoxLayout(caps_wrap)
        caps_lay.setContentsMargins(0, 0, 0, 0)
        caps_lay.setSpacing(4)
        for k in keys:
            cap = QLabel(k)
            cap.setObjectName("keycap")
            caps_lay.addWidget(cap)
        caps_lay.addStretch(1)
        row.addWidget(caps_wrap)
        desc_lbl = win._bind_text(QLabel(), desc_key)
        desc_lbl.setObjectName("secondaryText")
        desc_lbl.setWordWrap(True)
        row.addWidget(desc_lbl, 1)
        hk_lay.addLayout(row)

    win.hotkeys_warn_label = win._bind_text(QLabel(), "hotkeys_failed_warn")
    win.hotkeys_warn_label.setObjectName("warnNote")
    win.hotkeys_warn_label.setWordWrap(True)
    win.hotkeys_warn_label.hide()
    hk_lay.addWidget(win.hotkeys_warn_label)
    layout.addWidget(hk_card)

    # Diagnostics card
    diag_card, diag_lay = win._make_card()
    diag_head = QHBoxLayout()
    diag_head.setSpacing(8)
    diag_title = win._bind_text(QLabel(), "diagnostics_card")
    diag_title.setObjectName("cardTitle")
    diag_head.addWidget(diag_title)
    diag_head.addStretch(1)
    win.copy_diag_btn = win._bind_text(QPushButton(), "btn_copy_diag")
    win.copy_diag_btn.setObjectName("miniBtn")
    win.copy_diag_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    win.copy_diag_btn.clicked.connect(win._copy_diagnostics)
    diag_head.addWidget(win.copy_diag_btn)
    diag_lay.addLayout(diag_head)

    win.diag_log_view = QPlainTextEdit()
    win.diag_log_view.setObjectName("diagLog")
    win.diag_log_view.setReadOnly(True)
    win.diag_log_view.setFixedHeight(112)
    win.diag_log_view.setPlainText(win._t("diag_empty"))
    diag_lay.addWidget(win.diag_log_view)
    layout.addWidget(diag_card)

    note = win._bind_text(QLabel(), "ble_note")
    note.setObjectName("mutedNote")
    note.setWordWrap(True)
    layout.addWidget(note)
    layout.addStretch(1)

    return page
