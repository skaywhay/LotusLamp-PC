from __future__ import annotations

from collections import deque
import colorsys
import ctypes
from ctypes import wintypes
from datetime import datetime
import gc
import os
import platform
import re
import sys

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .ambilight import CAPTURE_ZONES, AmbilightWorker, list_monitors
from .audio_sync import (
    AUDIO_MODE_PRESETS,
    AUDIO_MODES,
    AUDIO_PALETTES,
    AudioSyncWorker,
    has_process_capture,
    list_audio_windows,
    list_loopback_devices,
)
from .ble_controller import BLEController, BLEState
from .color_studio import UserPresetChip, estimate_kelvin_from_rgb, kelvin_to_rgb
from .config import (
    DEFAULT_CONFIG,
    get_autostart,
    load_config,
    normalize_user_preset,
    save_config,
    set_autostart,
)
from .effects_engine import SleepTimerController, SoftwareEffectsEngine
from .hotkeys import HotkeyManager
from .i18n import format_status, get_localized_effects, tr, translate_ble_message
from .icons import build_app_icon, make_nav_icon, render_app_pixmap
from .pages import (
    build_ambilight_page,
    build_audio_page,
    build_color_page,
    build_effects_page,
    build_settings_page,
)
from .protocol import COLOR_ORDERS, PROTOCOLS
from .theme import STUDIO_QSS
from .updater import UpdateInfo, check_for_updates_async, download_and_launch_update
from .version import __version__
from .widgets import (
    BandMeter,
    ColorSwatchButton,
    LedBarCanvas,
    StatusDot,
    StudioComboBox,
)

WM_POWERBROADCAST = 0x0218
PBT_APMRESUMESUSPEND = 0x0007
PBT_APMRESUMEAUTOMATIC = 0x0012


class _WIN32_MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", wintypes.POINT),
    ]


class MainWindow(QMainWindow):
    sig_status = Signal(object, str, dict)
    sig_devices = Signal(list)
    sig_error = Signal(str, dict)
    sig_event = Signal(str, str, dict)
    sig_protocol = Signal(str)
    sig_ambilight_color = Signal(int, int, int)
    sig_ambilight_fps = Signal(float)
    sig_ambilight_stopped = Signal()
    sig_audio_color = Signal(int, int, int)
    sig_audio_bands = Signal(float, float, float, bool)
    sig_audio_bpm = Signal(float)
    sig_audio_stopped = Signal()
    sig_hotkey_power = Signal()
    sig_hotkey_ambilight = Signal()
    sig_hotkey_audio = Signal()
    sig_update_result = Signal(object, object)
    sig_update_progress = Signal(int, int)
    sig_update_download = Signal(bool, str, dict)

    def __init__(self, auto_connect: bool = True, persist_config: bool = True) -> None:
        super().__init__()
        self._persist_config = bool(persist_config)
        self.cfg = load_config()
        saved_lang = str(self.cfg.get("language", "ru")).lower()
        self._lang: str = "en" if saved_lang == "en" else "ru"

        self._connected = False
        self._ble_state: BLEState = BLEState.DISCONNECTED
        self._last_ble_code: str = "status_disconnected"
        self._last_ble_params: dict = {}
        self._power_on = bool(self.cfg.get("power_on", True))
        self._force_quit = False
        self._updating_sliders = False
        self._active_mode_key = "color"
        self._active_effect_id: int | None = self.cfg.get("last_effect_id")
        self._active_sw_mode: str | None = None
        self._pending_update: UpdateInfo | None = None
        self._update_state: tuple[str, str, dict] = ("idle", "", {})
        self._update_downloading = False
        self._update_progress_pct: int | None = None
        self._manual_update_check = False
        self._config_dirty = False

        saved_rgb = self.cfg.get("last_color", [255, 80, 0])
        self._current_rgb: tuple[int, int, int] = (
            max(0, min(255, int(saved_rgb[0]))),
            max(0, min(255, int(saved_rgb[1]))),
            max(0, min(255, int(saved_rgb[2]))),
        )
        self._sw_color_a: tuple[int, int, int] = self._current_rgb
        self._sw_color_b: tuple[int, int, int] = (0, 180, 255)
        aud_custom = self.cfg.get("audio", {}).get("custom_color", [255, 80, 0])
        self._audio_custom_color: tuple[int, int, int] = (
            max(0, min(255, int(aud_custom[0]))),
            max(0, min(255, int(aud_custom[1]))),
            max(0, min(255, int(aud_custom[2]))),
        )

        h0, s0, v0 = colorsys.rgb_to_hsv(
            self._current_rgb[0] / 255.0,
            self._current_rgb[1] / 255.0,
            self._current_rgb[2] / 255.0,
        )
        self._hue: float = h0 if s0 > 1e-4 else 0.05
        self._sat: float = s0
        self._val: float = v0
        self._kelvin: int = estimate_kelvin_from_rgb(*self._current_rgb) or 4000
        self._max_user_presets: int = 12
        self._sleep_base_brightness: int = int(self.cfg.get("brightness", 100))

        self._ambilight_worker: AmbilightWorker | None = None
        self._audio_worker: AudioSyncWorker | None = None
        self._cached_loopback_devices: list[dict] = []
        self._monitors_loaded = False
        self._audio_devices_loaded = False
        self._last_led_bar_state: tuple[tuple[int, int, int], int, bool, str] | None = None
        self._diag_events: deque[str] = deque(maxlen=20)

        self._nav_buttons: list[tuple[QPushButton, str, str]] = []
        self._swatch_buttons: list[tuple[ColorSwatchButton, tuple[int, int, int], str]] = []
        self._user_preset_chips: list[UserPresetChip] = []
        self._effect_buttons: list[tuple[QPushButton, int]] = []
        self._sw_effect_buttons: list[tuple[QPushButton, str]] = []
        self._tr_text_bindings: list[tuple[object, str]] = []
        self._tr_tooltip_bindings: list[tuple[QWidget, str]] = []

        # Debounced atomic config save timer (400 ms)
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(400)
        self._save_timer.timeout.connect(self._flush_config)

        # Idle tray memory trim timer (1.5 s after hiding to tray)
        self._trim_timer = QTimer(self)
        self._trim_timer.setSingleShot(True)
        self._trim_timer.setInterval(1500)
        self._trim_timer.timeout.connect(self._trim_memory)

        # Software effects & sleep timer controllers
        self._sw_engine = SoftwareEffectsEngine(self)
        self._sw_engine.color_ready.connect(self._on_sw_effect_color)

        self._sleep_timer = SleepTimerController(self)
        self._sleep_timer.tick.connect(self._on_sleep_tick)
        self._sleep_timer.brightness_scale.connect(self._on_sleep_brightness_scale)
        self._sleep_timer.finished.connect(self._on_sleep_finished)

        self.setWindowTitle("LotusLamp X")
        self.setMinimumSize(980, 680)
        self._restore_window_geometry()
        self._icon = build_app_icon()
        self.setWindowIcon(self._icon)
        self.setStyleSheet(STUDIO_QSS)

        # Connect thread-safe signals
        self.sig_status.connect(self._on_ble_status)
        self.sig_devices.connect(self._on_ble_devices)
        self.sig_error.connect(self._on_error)
        self.sig_event.connect(self._on_ble_event)
        self.sig_protocol.connect(self._on_protocol_changed)
        self.sig_ambilight_color.connect(self._on_ambilight_color)
        self.sig_ambilight_fps.connect(self._on_ambilight_fps)
        self.sig_ambilight_stopped.connect(self._on_ambilight_stopped)
        self.sig_audio_color.connect(self._on_audio_color)
        self.sig_audio_bands.connect(self._on_audio_bands)
        self.sig_audio_bpm.connect(self._on_audio_bpm)
        self.sig_audio_stopped.connect(self._on_audio_stopped)
        self.sig_hotkey_power.connect(self._toggle_power)
        self.sig_hotkey_ambilight.connect(self._toggle_ambilight)
        self.sig_hotkey_audio.connect(self._toggle_audio)
        self.sig_update_result.connect(self._on_update_result)
        self.sig_update_progress.connect(self._on_update_progress)
        self.sig_update_download.connect(self._on_update_download_done)

        self.ble = BLEController(
            on_status=lambda st, code, p: self.sig_status.emit(st, code, p),
            on_devices=lambda d: self.sig_devices.emit(d),
            on_error=lambda code, p: self.sig_error.emit(code, p),
            on_protocol=lambda proto: self.sig_protocol.emit(proto),
            on_event=lambda lvl, code, p: self.sig_event.emit(lvl, code, p),
            protocol_mode=str(self.cfg.get("protocol", "auto")),
            color_order=str(self.cfg.get("color_order", "RGB")),
            gamma_enabled=bool(self.cfg.get("gamma_enabled", False)),
            gamma_value=float(self.cfg.get("gamma_value", 2.0)),
            color_interval_ms=int(self.cfg.get("ble_interval_ms", 40)),
            master_brightness=int(self.cfg.get("brightness", 100)),
        )

        self._build_ui()
        self._build_tray()
        self._restore_saved_device()
        self._select_nav(0)
        self._retranslate_ui()

        self.hotkeys = HotkeyManager(
            on_toggle_power=lambda: self.sig_hotkey_power.emit(),
            on_toggle_ambilight=lambda: self.sig_hotkey_ambilight.emit(),
            on_toggle_audio=lambda: self.sig_hotkey_audio.emit(),
        )
        hk_ok = self.hotkeys.start()
        if not hk_ok:
            self.hotkeys_warn_label.show()
            self._append_diag("WARN", "Global hotkeys failed to register")
        else:
            self._append_diag("INFO", f"Global hotkeys backend: {self.hotkeys.backend_name}")

        if auto_connect and self.cfg.get("auto_connect") and self.cfg.get("device_address"):
            self.ble.connect(self.cfg["device_address"], self.cfg.get("device_name", ""))

        if auto_connect and self.cfg.get("check_updates", True):
            self._manual_update_check = False
            check_for_updates_async(lambda info, err: self.sig_update_result.emit(info, err))

    # ------------------------------------------------------------------ Config persistence
    def _schedule_save(self) -> None:
        self._config_dirty = True
        self._save_timer.start()

    def _flush_config(self) -> None:
        if self._save_timer.isActive():
            self._save_timer.stop()
        if not self._config_dirty or not self._persist_config:
            self._config_dirty = False
            return
        self._config_dirty = False
        save_config(self.cfg)

    def _restore_window_geometry(self) -> None:
        geom = self.cfg.get("window_geometry")
        if isinstance(geom, list) and len(geom) == 4:
            try:
                x, y, w, h = (int(v) for v in geom)
                w = max(980, min(2560, w))
                h = max(680, min(1600, h))
                self.resize(w, h)
                if -2000 <= x <= 6000 and -2000 <= y <= 4000:
                    self.move(x, y)
                return
            except (TypeError, ValueError):
                pass
        self.resize(1020, 710)

    def _save_window_geometry(self) -> None:
        if not self.isMinimized() and not self.isMaximized():
            g = self.geometry()
            self.cfg["window_geometry"] = [g.x(), g.y(), g.width(), g.height()]
            self._config_dirty = True

    # ------------------------------------------------------------------ Localization
    def _t(self, key: str, **kwargs) -> str:
        return tr(self._lang, key, **kwargs)

    def _bind_text(self, widget, key: str):
        self._tr_text_bindings.append((widget, key))
        widget.setText(self._t(key))
        return widget

    def _bind_tooltip(self, widget: QWidget, key: str) -> QWidget:
        self._tr_tooltip_bindings.append((widget, key))
        widget.setToolTip(self._t(key))
        return widget

    def _format_black_off(self, sec: int) -> str:
        return self._t("black_screen_off_disabled") if sec <= 0 else f"{sec}s"

    # ------------------------------------------------------------------ Layout shell
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        shell.addWidget(self._build_sidebar())
        shell.addWidget(self._build_workspace(), 1)

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(240)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(12)
        glyph = QLabel()
        glyph.setPixmap(render_app_pixmap(28))
        glyph.setFixedSize(28, 28)
        brand_row.addWidget(glyph)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        title = QLabel("LotusLamp X")
        title.setObjectName("brandTitle")
        self.brand_sub = QLabel(self._t("brand_sub", version=__version__))
        self.brand_sub.setObjectName("brandSub")
        brand_text.addWidget(title)
        brand_text.addWidget(self.brand_sub)
        brand_row.addLayout(brand_text, 1)
        layout.addLayout(brand_row)

        nav_wrap = QVBoxLayout()
        nav_wrap.setSpacing(4)
        nav_items = [
            ("nav_color", "color"),
            ("nav_effects", "effects"),
            ("nav_screen", "screen"),
            ("nav_music", "music"),
            ("nav_settings", "settings"),
        ]
        for idx, (text_key, icon_name) in enumerate(nav_items):
            btn = QPushButton(f" {self._t(text_key)}")
            btn.setObjectName("navBtn")
            btn.setCheckable(True)
            btn.setFixedHeight(36)
            btn.setIcon(make_nav_icon(icon_name, "#8a8a91", 16))
            btn.setIconSize(QSize(16, 16))
            btn.clicked.connect(lambda _=False, i=idx: self._select_nav(i))
            nav_wrap.addWidget(btn)
            self._nav_buttons.append((btn, icon_name, text_key))
        layout.addLayout(nav_wrap)

        layout.addStretch(1)

        div = QFrame()
        div.setObjectName("hairline")
        layout.addWidget(div)

        dock = QVBoxLayout()
        dock.setSpacing(8)

        dock_lbl = self._bind_text(QLabel(), "ble_device")
        dock_lbl.setObjectName("sidebarSection")
        dock.addWidget(dock_lbl)

        self.device_combo = self._configure_combo(StudioComboBox(), min_chars=8)
        dock.addWidget(self.device_combo)

        status_row = QHBoxLayout()
        status_row.setSpacing(8)
        dot_wrap = QWidget()
        dot_lay = QVBoxLayout(dot_wrap)
        dot_lay.setContentsMargins(0, 4, 0, 0)
        dot_lay.setSpacing(0)
        self.status_dot = StatusDot("#8a8a91")
        dot_lay.addWidget(self.status_dot)
        self.status_label = QLabel(self._t("status_disconnected"))
        self.status_label.setObjectName("mutedNote")
        self.status_label.setWordWrap(True)
        self.status_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        status_row.addWidget(dot_wrap, 0, Qt.AlignmentFlag.AlignTop)
        status_row.addWidget(self.status_label, 1)
        dock.addLayout(status_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.scan_btn = self._bind_text(QPushButton(), "btn_scan")
        self.scan_btn.clicked.connect(self._on_scan_clicked)
        btn_row.addWidget(self.scan_btn)

        self.connect_btn = QPushButton(self._t("btn_connect"))
        self.connect_btn.setObjectName("primaryBtn")
        self.connect_btn.clicked.connect(self._on_connect_clicked)
        btn_row.addWidget(self.connect_btn, 1)
        dock.addLayout(btn_row)

        layout.addLayout(dock)
        return sidebar

    def _build_workspace(self) -> QWidget:
        workspace = QWidget()
        workspace.setObjectName("workspace")
        layout = QVBoxLayout(workspace)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        bar_card = QFrame()
        bar_card.setObjectName("card")
        bar_layout = QVBoxLayout(bar_card)
        bar_layout.setContentsMargins(16, 12, 16, 12)
        bar_layout.setSpacing(12)

        self.led_bar = LedBarCanvas()
        bar_layout.addWidget(self.led_bar)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(12)
        self.led_meta_label = QLabel("#FF5000  ·  100%  ·  Цвет")
        self.led_meta_label.setObjectName("monoMeta")
        self.led_meta_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        meta_row.addWidget(self.led_meta_label, 1)

        self.power_btn = QPushButton()
        self.power_btn.setObjectName("powerBtn")
        self.power_btn.setIconSize(QSize(16, 16))
        self.power_btn.setFixedHeight(32)
        self.power_btn.clicked.connect(self._toggle_power)
        self._sync_power_button()
        meta_row.addWidget(self.power_btn)

        bar_layout.addLayout(meta_row)
        layout.addWidget(bar_card)

        self.pages = QStackedWidget()
        self.pages.addWidget(build_color_page(self))
        self.pages.addWidget(build_effects_page(self))
        self.pages.addWidget(build_ambilight_page(self))
        self.pages.addWidget(build_audio_page(self))
        self.pages.addWidget(build_settings_page(self))
        layout.addWidget(self.pages, 1)

        # Update notification bar
        self.update_banner = QFrame()
        self.update_banner.setObjectName("card")
        ub_lay = QHBoxLayout(self.update_banner)
        ub_lay.setContentsMargins(16, 12, 16, 12)
        ub_lay.setSpacing(8)
        self.update_banner_label = QLabel("")
        self.update_banner_label.setStyleSheet("color: #ededed; font-size: 12px;")
        self.update_banner_label.setWordWrap(True)
        ub_lay.addWidget(self.update_banner_label, 1)
        self.update_notes_btn = self._bind_text(QPushButton(), "btn_whats_new")
        self.update_notes_btn.setFixedHeight(28)
        self.update_notes_btn.clicked.connect(self._show_release_notes)
        ub_lay.addWidget(self.update_notes_btn)
        self.update_install_btn = QPushButton(self._t("btn_update"))
        self.update_install_btn.setObjectName("primaryBtn")
        self.update_install_btn.setFixedHeight(28)
        self.update_install_btn.clicked.connect(self._on_install_update_clicked)
        ub_lay.addWidget(self.update_install_btn)
        dismiss_btn = self._bind_text(QPushButton(), "btn_later")
        dismiss_btn.setFixedHeight(28)
        dismiss_btn.clicked.connect(self.update_banner.hide)
        ub_lay.addWidget(dismiss_btn)
        self.update_banner.hide()
        layout.addWidget(self.update_banner)

        return workspace

    # ------------------------------------------------------------------ Shared UI helpers
    def _configure_combo(self, combo: QComboBox, min_chars: int = 10) -> QComboBox:
        combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(min_chars)
        combo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        combo.view().setTextElideMode(Qt.TextElideMode.ElideRight)
        return combo

    def _make_scroll_page(self, title_key: str) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        title = self._bind_text(QLabel(), title_key)
        title.setObjectName("pageTitle")
        outer.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(12)

        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)
        return page, layout

    def _make_card(self, title_key: str | None = None) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)
        if title_key:
            lbl = self._bind_text(QLabel(), title_key)
            lbl.setObjectName("cardTitle")
            lay.addWidget(lbl)
        return card, lay

    def _make_slider_row(
        self,
        parent_layout: QVBoxLayout,
        title_key: str,
        low: int,
        high: int,
        initial: int,
        slot,
        suffix: str = "",
        label_width: int = 128,
        dot_color: str | None = None,
    ) -> tuple[QSlider, QLabel]:
        row = QHBoxLayout()
        row.setSpacing(12)
        if dot_color is not None:
            lbl_wrap = QWidget()
            lbl_wrap.setFixedWidth(label_width)
            lbl_lay = QHBoxLayout(lbl_wrap)
            lbl_lay.setContentsMargins(0, 0, 0, 0)
            lbl_lay.setSpacing(8)
            dot = StatusDot(dot_color, dot_size=6, box_size=8)
            lbl = self._bind_text(QLabel(), title_key)
            lbl_lay.addWidget(dot, 0, Qt.AlignmentFlag.AlignVCenter)
            lbl_lay.addWidget(lbl, 1)
            row.addWidget(lbl_wrap)
        else:
            lbl = self._bind_text(QLabel(), title_key)
            lbl.setFixedWidth(label_width)
            row.addWidget(lbl)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(low, high)
        slider.setValue(initial)
        val_lbl = QLabel(f"{initial}{suffix}")
        val_lbl.setObjectName("monoValue")
        val_lbl.setFixedWidth(56)
        val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        def _on_val(v: int) -> None:
            val_lbl.setText(f"{v}{suffix}")
            slot()

        slider.valueChanged.connect(_on_val)
        row.addWidget(slider, 1)
        row.addWidget(val_lbl)
        parent_layout.addLayout(row)
        return slider, val_lbl

    def _make_band_bar(self, parent_layout: QVBoxLayout, title_key: str, color_hex: str) -> BandMeter:
        row = QHBoxLayout()
        row.setSpacing(12)
        lbl = self._bind_text(QLabel(), title_key)
        lbl.setFixedWidth(128)
        lbl.setObjectName("secondaryText")
        val_lbl = QLabel("0%")
        val_lbl.setObjectName("monoValue")
        val_lbl.setFixedWidth(44)
        val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        meter = BandMeter(color_hex=color_hex, segments=24, value_label=val_lbl)
        row.addWidget(lbl)
        row.addWidget(meter, 1, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(val_lbl)
        parent_layout.addLayout(row)
        return meter

    def _sync_power_button(self) -> None:
        self.power_btn.setText(self._t("power_on" if self._power_on else "power_off"))
        self.power_btn.setIcon(make_nav_icon("power", "#ededed" if self._power_on else "#8a8a91", 16))
        self.power_btn.setProperty("powerOn", self._power_on)
        self.power_btn.style().unpolish(self.power_btn)
        self.power_btn.style().polish(self.power_btn)

    def _is_ui_visible(self) -> bool:
        return self.isVisible() and not self.isMinimized()

    def _trim_memory(self) -> None:
        if self._is_ui_visible():
            return
        if (
            self._ambilight_worker is not None
            or self._audio_worker is not None
            or self._sw_engine.is_running
        ):
            return
        try:
            if hasattr(self, "color_pad"):
                self.color_pad.release_cache()
            gc.collect()
            if os.name == "nt":
                kernel32 = ctypes.WinDLL("kernel32")
                psapi = ctypes.WinDLL("psapi")
                kernel32.GetCurrentProcess.restype = wintypes.HANDLE
                psapi.EmptyWorkingSet.argtypes = [wintypes.HANDLE]
                psapi.EmptyWorkingSet.restype = wintypes.BOOL
                psapi.EmptyWorkingSet(kernel32.GetCurrentProcess())
        except Exception:
            pass

    def _select_nav(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for idx, (btn, icon_name, _text_key) in enumerate(self._nav_buttons):
            active = idx == index
            btn.setChecked(active)
            btn.setIcon(make_nav_icon(icon_name, "#ededed" if active else "#8a8a91", 16))
        if index == 2 and hasattr(self, "monitor_combo") and not self._monitors_loaded:
            self._populate_monitors(preserve_selection=True, force=True)
        elif index == 3 and hasattr(self, "audio_device_combo") and not self._audio_devices_loaded:
            self._populate_audio_devices(initial=True, refresh_devices=True)

    # ------------------------------------------------------------------ Color Studio & Presets
    def _style_swatches(self, active_rgb: tuple[int, int, int]) -> None:
        for btn, rgb, _name_key in self._swatch_buttons:
            btn.set_selected(rgb == active_rgb)

    def _style_user_presets(self, active_rgb: tuple[int, int, int]) -> None:
        cur_br = self.slider_brightness.value() if hasattr(self, "slider_brightness") else int(self.cfg.get("brightness", 100))
        for chip in self._user_preset_chips:
            chip.set_selected(chip.rgb == active_rgb and chip.brightness == cur_br)

    def _get_user_presets(self) -> list[dict]:
        raw = self.cfg.get("user_presets", [])
        result: list[dict] = []
        if not isinstance(raw, list):
            return result
        for item in raw:
            norm = normalize_user_preset(item)
            if norm is not None:
                result.append(norm)
        return result[: self._max_user_presets]

    def _rebuild_user_presets(self) -> None:
        while self.user_presets_grid.count():
            item = self.user_presets_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._user_preset_chips.clear()

        presets = self._get_user_presets()
        self.preset_count_label.setText(f"{len(presets)}/{self._max_user_presets}")
        self.preset_empty_label.setVisible(len(presets) == 0)
        self.save_preset_btn.setEnabled(len(presets) < self._max_user_presets)

        rm_tip = self._t("remove_preset_tip")
        ren_tip = self._t("preset_rename_tip")
        cur_br = self.slider_brightness.value() if hasattr(self, "slider_brightness") else int(self.cfg.get("brightness", 100))

        for idx, entry in enumerate(presets):
            rgb = (entry["rgb"][0], entry["rgb"][1], entry["rgb"][2])
            br = int(entry.get("brightness", 100))
            chip = UserPresetChip(
                preset_index=idx,
                name=entry.get("name", ""),
                rgb=rgb,
                brightness=br,
                remove_tooltip=rm_tip,
                rename_tooltip=ren_tip,
            )
            chip.set_selected(rgb == self._current_rgb and br == cur_br)
            chip.selected.connect(self._apply_user_preset)
            chip.removed.connect(self._remove_user_preset)
            chip.rename_requested.connect(self._rename_user_preset)
            self.user_presets_grid.addWidget(chip, idx // 2, idx % 2)
            self._user_preset_chips.append(chip)

        self._rebuild_tray_presets()

    def _save_current_preset(self) -> None:
        presets = self._get_user_presets()
        if len(presets) >= self._max_user_presets:
            return
        cur_br = self.slider_brightness.value() if hasattr(self, "slider_brightness") else int(self.cfg.get("brightness", 100))
        rgb_list = list(self._current_rgb)
        if any(p["rgb"] == rgb_list and int(p.get("brightness", 100)) == cur_br for p in presets):
            return
        presets.append({"name": "", "rgb": rgb_list, "brightness": cur_br})
        self.cfg["user_presets"] = presets
        self._schedule_save()
        self._rebuild_user_presets()

    def _apply_user_preset(self, index: int) -> None:
        presets = self._get_user_presets()
        if not (0 <= index < len(presets)):
            return
        entry = presets[index]
        rgb = entry["rgb"]
        br = max(0, min(100, int(entry.get("brightness", 100))))
        if hasattr(self, "slider_brightness") and self.slider_brightness.value() != br:
            self.slider_brightness.blockSignals(True)
            self.slider_brightness.setValue(br)
            self.label_brightness.setText(f"{br}%")
            self.slider_brightness.blockSignals(False)
            self.cfg["brightness"] = br
            self.ble.set_brightness(br)
        self._apply_manual_color(int(rgb[0]), int(rgb[1]), int(rgb[2]))

    def _rename_user_preset(self, index: int) -> None:
        presets = self._get_user_presets()
        if not (0 <= index < len(presets)):
            return
        current_name = presets[index].get("name", "")
        text, ok = QInputDialog.getText(
            self,
            self._t("preset_rename_title"),
            self._t("preset_rename_prompt"),
            text=current_name,
        )
        if not ok:
            return
        presets[index]["name"] = text.strip()[:32]
        self.cfg["user_presets"] = presets
        self._schedule_save()
        self._rebuild_user_presets()

    def _remove_user_preset(self, index: int) -> None:
        presets = self._get_user_presets()
        if not (0 <= index < len(presets)):
            return
        presets.pop(index)
        self.cfg["user_presets"] = presets
        self._schedule_save()
        self._rebuild_user_presets()

    @staticmethod
    def _parse_hex(text: str) -> tuple[int, int, int] | None:
        raw = (text or "").strip().lstrip("#")
        if re.fullmatch(r"[0-9a-fA-F]{3}", raw):
            raw = "".join(ch * 2 for ch in raw)
        if re.fullmatch(r"[0-9a-fA-F]{6}", raw):
            return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)
        return None

    def _set_hex_invalid(self, invalid: bool) -> None:
        if bool(self.hex_input.property("invalid")) != invalid:
            self.hex_input.setProperty("invalid", invalid)
            self.hex_input.style().unpolish(self.hex_input)
            self.hex_input.style().polish(self.hex_input)

    def _on_hex_text_changed(self, text: str) -> None:
        if self._updating_sliders or not self.hex_input.hasFocus():
            self._set_hex_invalid(False)
            return
        cleaned = text.strip().lstrip("#")
        if not cleaned:
            self._set_hex_invalid(False)
            return
        self._set_hex_invalid(self._parse_hex(text) is None)

    def _on_hex_committed(self) -> None:
        parsed = self._parse_hex(self.hex_input.text())
        self._set_hex_invalid(False)
        if parsed is not None:
            self.hex_input.clearFocus()
            self._apply_manual_color(*parsed)
            return
        r, g, b = self._current_rgb
        self.hex_input.setText(f"#{r:02X}{g:02X}{b:02X}")

    def _sync_color_controls(self, update_hsv_from_rgb: bool = True) -> None:
        r, g, b = self._current_rgb
        if update_hsv_from_rgb:
            h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            if s > 1e-4 and v > 1e-4:
                self._hue = h
            self._sat = s
            self._val = v

        self._updating_sliders = True
        if hasattr(self, "color_pad"):
            self.color_pad.set_hsv(self._hue, self._sat, self._val)
            self.hue_strip.set_hue(self._hue)
            h_deg = int(round(self._hue * 360.0)) % 360
            s_pct = int(round(self._sat * 100.0))
            v_pct = int(round(self._val * 100.0))
            self.hsv_meta_label.setText(f"H {h_deg}° · S {s_pct}% · V {v_pct}%")
            est_k = estimate_kelvin_from_rgb(r, g, b)
            if est_k is not None:
                self._kelvin = est_k
                self.kelvin_bar.set_kelvin(est_k)
                self.kelvin_meta_label.setText(f"{est_k}K")
        if hasattr(self, "slider_r"):
            self.slider_r.setValue(r)
            self.slider_g.setValue(g)
            self.slider_b.setValue(b)
        if hasattr(self, "hex_preview"):
            self.hex_preview.set_rgb(self._current_rgb)
            if not self.hex_input.hasFocus():
                self.hex_input.setText(f"#{r:02X}{g:02X}{b:02X}")
                self._set_hex_invalid(False)
        self._updating_sliders = False

        self._style_swatches(self._current_rgb)
        self._style_user_presets(self._current_rgb)
        self._sw_color_a = self._current_rgb
        if hasattr(self, "sw_color_a_btn"):
            self.sw_color_a_btn.set_rgb(self._sw_color_a)

    def _enter_manual_color_mode(self) -> None:
        """Stop all dynamic modes and ensure power state is On for manual color changes."""
        self._stop_ambilight()
        self._stop_audio()
        self._stop_software_effect()
        self._clear_effect_selection()
        self._power_on = True
        self.cfg["power_on"] = True
        self._sync_power_button()
        self._active_mode_key = "color"
        self.led_bar.set_effect_animation(False)

    def _apply_hsv_color(self, h: float, s: float, v: float) -> None:
        self._enter_manual_color_mode()
        self._hue = max(0.0, min(1.0, h))
        self._sat = max(0.0, min(1.0, s))
        self._val = max(0.0, min(1.0, v))
        rf, gf, bf = colorsys.hsv_to_rgb(self._hue % 1.0, self._sat, self._val)
        r = int(round(rf * 255.0))
        g = int(round(gf * 255.0))
        b = int(round(bf * 255.0))
        self._current_rgb = (r, g, b)
        self._sync_color_controls(update_hsv_from_rgb=False)
        self._refresh_led_bar()
        self.ble.set_color(r, g, b)
        self.cfg["last_color"] = [r, g, b]
        self._schedule_save()

    def _on_pad_sv_changed(self, s: float, v: float) -> None:
        if self._updating_sliders:
            return
        self._apply_hsv_color(self._hue, s, v)

    def _on_hue_changed(self, h: float) -> None:
        if self._updating_sliders:
            return
        self._apply_hsv_color(h, self._sat, self._val)

    def _on_kelvin_changed(self, kelvin: int, r: int, g: int, b: int) -> None:
        if self._updating_sliders:
            return
        self._kelvin = kelvin
        self.kelvin_meta_label.setText(f"{kelvin}K")
        self._apply_manual_color(r, g, b)

    def _apply_kelvin_preset(self, kelvin: int) -> None:
        self._kelvin = kelvin
        self.kelvin_bar.set_kelvin(kelvin)
        self.kelvin_meta_label.setText(f"{kelvin}K")
        self._apply_manual_color(*kelvin_to_rgb(kelvin))

    def _copy_hex(self) -> None:
        r, g, b = self._current_rgb
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(f"#{r:02X}{g:02X}{b:02X}")
        self.copy_hex_btn.setIcon(make_nav_icon("check", "#4cc38a", 16))
        self.copy_hex_btn.setToolTip(self._t("copied_hex_tip"))
        QTimer.singleShot(1200, self._reset_copy_hex_btn)

    def _reset_copy_hex_btn(self) -> None:
        if hasattr(self, "copy_hex_btn"):
            self.copy_hex_btn.setIcon(make_nav_icon("copy", "#a1a1a6", 16))
            self.copy_hex_btn.setToolTip(self._t("copy_hex_tip"))

    # ------------------------------------------------------------------ Sleep Timer
    def _toggle_sleep_timer(self) -> None:
        if self._sleep_timer.is_active:
            self._sleep_timer.cancel()
            self.sleep_btn.setText(self._t("sleep_start"))
            self.sleep_status_label.setText(self._t("sleep_idle"))
        else:
            self._sleep_base_brightness = self.slider_brightness.value()
            mins = self.slider_sleep_min.value()
            self._sleep_timer.start(mins)
            self.sleep_btn.setText(self._t("sleep_cancel"))
            self._append_diag("INFO", f"Sleep timer started ({mins} min)")

    def _on_sleep_tick(self, remaining: int) -> None:
        if remaining <= 0:
            self.sleep_btn.setText(self._t("sleep_start"))
            self.sleep_status_label.setText(self._t("sleep_idle"))
            return
        mm, ss = divmod(remaining, 60)
        self.sleep_status_label.setText(self._t("sleep_remaining", mm=mm, ss=ss))

    def _on_sleep_brightness_scale(self, scale: float) -> None:
        if not self._power_on:
            return
        eff = max(1, int(round(self._sleep_base_brightness * scale)))
        self.ble.set_brightness(eff)
        if self.isVisible():
            self.led_bar.set_state(self._current_rgb, eff, self._power_on)

    def _on_sleep_finished(self) -> None:
        self._append_diag("INFO", "Sleep timer finished — powering off strip")
        self._set_power_state(False)
        self.sleep_btn.setText(self._t("sleep_start"))
        self.sleep_status_label.setText(self._t("sleep_idle"))

    # ------------------------------------------------------------------ Built-in & Software Effects
    def _get_favorite_effect_ids(self) -> list[int]:
        raw = self.cfg.get("favorite_effects", [])
        if not isinstance(raw, list):
            return []
        out: list[int] = []
        for v in raw:
            try:
                iv = int(v)
                if iv not in out:
                    out.append(iv)
            except (TypeError, ValueError):
                pass
        return out

    def _toggle_favorite_effect(self, mode_id: int) -> None:
        favs = self._get_favorite_effect_ids()
        if mode_id in favs:
            favs.remove(mode_id)
        else:
            favs.append(mode_id)
        self.cfg["favorite_effects"] = favs
        self._schedule_save()
        self._rebuild_effects_grid(self.ble.active_protocol)

    def _rebuild_effects_grid(self, proto: str) -> None:
        while self._effects_grid.count():
            item = self._effects_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._effect_buttons.clear()

        favs = set(self._get_favorite_effect_ids())
        fav_only = hasattr(self, "chk_fav_only") and self.chk_fav_only.isChecked()
        effects = get_localized_effects(proto, self._lang)
        # Pin favorites to top of grid
        effects.sort(key=lambda pair: (0 if pair[1] in favs else 1))
        if fav_only:
            effects = [pair for pair in effects if pair[1] in favs]

        fav_tip = self._t("favorite_tip")
        for idx, (name, mode_id) in enumerate(effects):
            is_fav = mode_id in favs
            label = f"★ {name}" if is_fav else name
            btn = QPushButton(label)
            btn.setObjectName("effectBtn")
            btn.setCheckable(True)
            btn.setChecked(self._active_mode_key == "effect" and self._active_effect_id == mode_id)
            btn.setToolTip(fav_tip)
            btn.setMinimumWidth(0)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            btn.customContextMenuRequested.connect(lambda _pos, m=mode_id: self._toggle_favorite_effect(m))
            btn.clicked.connect(lambda _=False, m=mode_id, b=btn: self._apply_effect(m, b))
            self._effects_grid.addWidget(btn, idx // 3, idx % 3)
            self._effect_buttons.append((btn, mode_id))
        self._effects_inner.adjustSize()

    def _on_protocol_changed(self, proto: str) -> None:
        self._rebuild_effects_grid(proto)

    def _clear_effect_selection(self) -> None:
        self._active_effect_id = None
        for b, _mode_id in self._effect_buttons:
            b.setChecked(False)

    def _stop_software_effect(self) -> None:
        if self._sw_engine.is_running:
            self._sw_engine.stop()
        self._active_sw_mode = None
        for b, _mk in self._sw_effect_buttons:
            b.setChecked(False)

    def _pick_sw_color_a(self) -> None:
        initial = QColor(*self._sw_color_a)
        color = QColorDialog.getColor(initial, self, self._t("color_dialog_title"))
        if color.isValid():
            self._sw_color_a = (color.red(), color.green(), color.blue())
            self.sw_color_a_btn.set_rgb(self._sw_color_a)
            self._sw_engine.update(color_a=self._sw_color_a)

    def _pick_sw_color_b(self) -> None:
        initial = QColor(*self._sw_color_b)
        color = QColorDialog.getColor(initial, self, self._t("color_dialog_title"))
        if color.isValid():
            self._sw_color_b = (color.red(), color.green(), color.blue())
            self.sw_color_b_btn.set_rgb(self._sw_color_b)
            self._sw_engine.update(color_b=self._sw_color_b)

    def _apply_software_effect(self, mode_key: str, clicked_btn: QPushButton) -> None:
        if self._active_sw_mode == mode_key and self._sw_engine.is_running:
            self._stop_software_effect()
            self._active_mode_key = "color"
            self._refresh_led_bar()
            return
        self._stop_ambilight()
        self._stop_audio()
        self._clear_effect_selection()
        self._power_on = True
        self.cfg["power_on"] = True
        self._sync_power_button()
        self.led_bar.set_effect_animation(False)

        for b, mk in self._sw_effect_buttons:
            b.setChecked(b is clicked_btn and mk == mode_key)
        self._active_mode_key = "sw_effect"
        self._active_sw_mode = mode_key
        self._sw_engine.start(
            mode=mode_key,
            color_a=self._sw_color_a,
            color_b=self._sw_color_b,
            speed=self.slider_speed.value(),
        )
        self._refresh_led_bar()

    def _on_sw_effect_color(self, r: int, g: int, b: int) -> None:
        self._current_rgb = (r, g, b)
        self.ble.set_color(r, g, b)
        if self._is_ui_visible():
            self._refresh_led_bar()

    def _apply_effect(self, mode_id: int, clicked_btn: QPushButton) -> None:
        self._stop_ambilight()
        self._stop_audio()
        self._stop_software_effect()
        self._power_on = True
        self.cfg["power_on"] = True
        self._sync_power_button()
        for b, _mid in self._effect_buttons:
            b.setChecked(b is clicked_btn)
        self._active_mode_key = "effect"
        self._active_effect_id = mode_id
        self.cfg["last_effect_id"] = mode_id
        self._schedule_save()
        self.led_bar.set_effect_animation(True)
        self._refresh_led_bar()
        self.ble.set_effect(mode_id)

    def _on_speed_changed(self) -> None:
        val = self.slider_speed.value()
        self.cfg["effect_speed"] = val
        self._schedule_save()
        self.ble.set_speed(val)
        if self._sw_engine.is_running:
            self._sw_engine.update(speed=val)

    # ------------------------------------------------------------------ Localization refresh
    def _on_language_changed(self) -> None:
        code = str(self.lang_combo.currentData() or "ru").lower()
        self._lang = "en" if code == "en" else "ru"
        self.cfg["language"] = self._lang
        self._schedule_save()
        self._retranslate_ui()

    def _retranslate_ui(self) -> None:
        self.brand_sub.setText(self._t("brand_sub", version=__version__))
        for btn, _icon_name, text_key in self._nav_buttons:
            btn.setText(f" {self._t(text_key)}")
        for widget, key in self._tr_text_bindings:
            widget.setText(self._t(key))
        for widget, key in self._tr_tooltip_bindings:
            widget.setToolTip(self._t(key))

        self._sync_power_button()
        self.ambilight_btn.setText(self._t("stop_ambilight" if self._ambilight_worker is not None else "start_ambilight"))
        self.audio_btn.setText(self._t("stop_audio" if self._audio_worker is not None else "start_audio"))
        if self._ambilight_worker is None:
            self.amb_fps_label.setText(self._t("live_fps_idle"))
        if self._audio_worker is None and hasattr(self, "bpm_label"):
            self.bpm_label.setText(self._t("bpm_idle"))
        self.label_amb_black_off.setText(self._format_black_off(self.slider_amb_black_off.value()))

        if self._sleep_timer.is_active:
            self.sleep_btn.setText(self._t("sleep_cancel"))
            mm, ss = divmod(self._sleep_timer.remaining_seconds, 60)
            self.sleep_status_label.setText(self._t("sleep_remaining", mm=mm, ss=ss))
        else:
            self.sleep_btn.setText(self._t("sleep_start"))
            self.sleep_status_label.setText(self._t("sleep_idle"))

        if self._monitors_loaded:
            self._populate_monitors(preserve_selection=True, force=False)
        self._populate_zone_combo()
        if self._audio_devices_loaded:
            self._populate_audio_devices(refresh_devices=False)
        self._populate_audio_mode_combo()
        self._populate_audio_palette_combo()
        self._populate_protocol_combo()
        self._populate_color_order_combo()
        self._populate_power_variant_combo()
        self._rebuild_effects_grid(self.ble.active_protocol)

        rm_tip = self._t("remove_preset_tip")
        ren_tip = self._t("preset_rename_tip")
        for chip in self._user_preset_chips:
            chip.set_tooltips(rm_tip, ren_tip)

        if hasattr(self, "tray_brightness_menu"):
            self.tray_brightness_menu.setTitle(self._t("tray_brightness"))
            self.tray_presets_menu.setTitle(self._t("tray_presets"))
            self._rebuild_tray_presets()

        self._refresh_ble_status_texts()
        self._refresh_update_texts()
        self._refresh_led_bar()
        if not self._diag_events:
            self.diag_log_view.setPlainText(self._t("diag_empty"))

    def _current_mode_display(self) -> str:
        if not self._power_on:
            return self._t("mode_off")
        if self._active_mode_key == "effect" and self._active_effect_id is not None:
            for name, mode_id in get_localized_effects(self.ble.active_protocol, self._lang):
                if mode_id == self._active_effect_id:
                    return name
        if self._active_mode_key == "sw_effect" and self._active_sw_mode is not None:
            return self._t(f"sw_{self._active_sw_mode}")
        return self._t(f"mode_{self._active_mode_key}")

    def _refresh_led_bar(self) -> None:
        br = self.slider_brightness.value() if hasattr(self, "slider_brightness") else int(self.cfg.get("brightness", 100))
        mode_txt = self._current_mode_display()
        state_key = (self._current_rgb, br, self._power_on, mode_txt)
        if state_key == self._last_led_bar_state:
            return
        self._last_led_bar_state = state_key
        self.led_bar.set_state(self._current_rgb, br, self._power_on)
        r, g, b = self._current_rgb
        self.led_meta_label.setText(f"#{r:02X}{g:02X}{b:02X}  ·  RGB({r}, {g}, {b})  ·  {br}%  ·  {mode_txt}")

    # ------------------------------------------------------------------ Combos population
    def _populate_monitors(self, preserve_selection: bool = True, force: bool = True) -> None:
        if not force and self._monitors_loaded:
            return
        prev = self.monitor_combo.currentData() if (preserve_selection and self.monitor_combo.count() > 0) else None
        self.monitor_combo.blockSignals(True)
        self.monitor_combo.clear()
        try:
            for m in list_monitors():
                label = self._t("monitor_fmt", index=m["index"], width=m["width"], height=m["height"])
                self.monitor_combo.addItem(label, m["index"])
        except Exception:
            self.monitor_combo.addItem(self._t("monitor_fallback"), 1)
        self._monitors_loaded = True
        if prev is not None:
            idx = self.monitor_combo.findData(prev)
            if idx >= 0:
                self.monitor_combo.setCurrentIndex(idx)
        self.monitor_combo.blockSignals(False)

    def _populate_zone_combo(self, initial_key: str | None = None) -> None:
        want = initial_key if initial_key is not None else self.zone_combo.currentData()
        self.zone_combo.blockSignals(True)
        self.zone_combo.clear()
        for key in CAPTURE_ZONES:
            self.zone_combo.addItem(self._t(f"zone_{key}"), key)
        idx = self.zone_combo.findData(want)
        if idx >= 0:
            self.zone_combo.setCurrentIndex(idx)
        self.zone_combo.blockSignals(False)

    def _populate_audio_mode_combo(self, initial_key: str | None = None) -> None:
        want = initial_key if initial_key is not None else self.audio_mode_combo.currentData()
        self.audio_mode_combo.blockSignals(True)
        self.audio_mode_combo.clear()
        for key in AUDIO_MODES:
            self.audio_mode_combo.addItem(self._t(f"audio_mode_{key}"), key)
        idx = self.audio_mode_combo.findData(want)
        if idx >= 0:
            self.audio_mode_combo.setCurrentIndex(idx)
        self.audio_mode_combo.blockSignals(False)

    def _populate_audio_palette_combo(self, initial_key: str | None = None) -> None:
        want = initial_key if initial_key is not None else self.audio_palette_combo.currentData()
        self.audio_palette_combo.blockSignals(True)
        self.audio_palette_combo.clear()
        for key in AUDIO_PALETTES:
            self.audio_palette_combo.addItem(self._t(f"pal_{key}"), key)
        idx = self.audio_palette_combo.findData(want)
        if idx >= 0:
            self.audio_palette_combo.setCurrentIndex(idx)
        self.audio_palette_combo.blockSignals(False)

    def _populate_protocol_combo(self, initial_key: str | None = None) -> None:
        want = initial_key if initial_key is not None else self.protocol_combo.currentData()
        self.protocol_combo.blockSignals(True)
        self.protocol_combo.clear()
        for key in PROTOCOLS:
            self.protocol_combo.addItem(self._t(f"proto_{key}"), key)
        idx = self.protocol_combo.findData(want)
        if idx >= 0:
            self.protocol_combo.setCurrentIndex(idx)
        self.protocol_combo.blockSignals(False)

    def _populate_color_order_combo(self, initial_key: str | None = None) -> None:
        want = initial_key if initial_key is not None else self.color_order_combo.currentData()
        self.color_order_combo.blockSignals(True)
        self.color_order_combo.clear()
        for code in COLOR_ORDERS:
            label = self._t("color_order_std", code=code) if code == "RGB" else code
            self.color_order_combo.addItem(label, code)
        idx = self.color_order_combo.findData(want)
        if idx >= 0:
            self.color_order_combo.setCurrentIndex(idx)
        self.color_order_combo.blockSignals(False)

    def _populate_power_variant_combo(self, initial_key: str | None = None) -> None:
        want = initial_key if initial_key is not None else self.power_variant_combo.currentData()
        self.power_variant_combo.blockSignals(True)
        self.power_variant_combo.clear()
        self.power_variant_combo.addItem(self._t("power_std"), "standard")
        self.power_variant_combo.addItem(self._t("power_alt"), "alt")
        idx = self.power_variant_combo.findData(want)
        if idx >= 0:
            self.power_variant_combo.setCurrentIndex(idx)
        self.power_variant_combo.blockSignals(False)

    def _populate_audio_devices(self, initial: bool = False, refresh_devices: bool = True) -> None:
        prev_data = self.audio_device_combo.currentData() if (not initial and self.audio_device_combo.count() > 0) else None
        aud_cfg = self.cfg.get("audio", {})

        if refresh_devices or not self._cached_loopback_devices:
            self._cached_loopback_devices = list_loopback_devices()
        self._audio_devices_loaded = True

        self.audio_device_combo.blockSignals(True)
        self.audio_device_combo.clear()

        if has_process_capture():
            for win_info in list_audio_windows():
                self.audio_device_combo.addItem(
                    self._t("source_window_prefix", label=win_info["label"]),
                    {"kind": "pid", "pid": win_info["pid"], "exe": win_info["exe"]},
                )

        self.audio_device_combo.addItem(
            self._t("source_system_default"),
            {"kind": "device", "index": None},
        )
        for dev in self._cached_loopback_devices:
            self.audio_device_combo.addItem(
                self._t("source_system_prefix", name=dev["name"]),
                {"kind": "device", "index": dev["index"]},
            )

        want_kind = prev_data.get("kind") if isinstance(prev_data, dict) else aud_cfg.get("source_kind", "device")
        want_exe = (prev_data.get("exe") if isinstance(prev_data, dict) else aud_cfg.get("target_exe", "")) or ""
        want_dev = prev_data.get("index") if isinstance(prev_data, dict) else aud_cfg.get("device_index", None)

        selected = -1
        for i in range(self.audio_device_combo.count()):
            d = self.audio_device_combo.itemData(i)
            if not isinstance(d, dict):
                continue
            if want_kind == "pid" and d.get("kind") == "pid" and want_exe and d.get("exe", "").lower() == want_exe.lower():
                selected = i
                break
            if want_kind == "device" and d.get("kind") == "device" and d.get("index") == want_dev:
                selected = i
                break

        if selected < 0:
            for i in range(self.audio_device_combo.count()):
                d = self.audio_device_combo.itemData(i)
                if isinstance(d, dict) and d.get("kind") == "device" and d.get("index") is None:
                    selected = i
                    break

        if selected >= 0:
            self.audio_device_combo.setCurrentIndex(selected)
        self.audio_device_combo.blockSignals(False)

    # ------------------------------------------------------------------ System Tray
    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(self._icon, self)
        self.tray.setToolTip("LotusLamp X")
        menu = QMenu()

        self.tray_status_action = QAction(self._t("tray_status_fmt", status=self._t("status_disconnected")), self)
        self.tray_status_action.setEnabled(False)
        menu.addAction(self.tray_status_action)
        menu.addSeparator()

        act_show = self._bind_text(QAction(self), "tray_open")
        act_show.triggered.connect(self._restore_from_tray)
        menu.addAction(act_show)
        menu.addSeparator()

        act_power = self._bind_text(QAction(self), "tray_power")
        act_power.triggered.connect(self._toggle_power)
        menu.addAction(act_power)

        act_ambi = self._bind_text(QAction(self), "tray_ambilight")
        act_ambi.triggered.connect(self._toggle_ambilight)
        menu.addAction(act_ambi)

        act_audio = self._bind_text(QAction(self), "tray_audio")
        act_audio.triggered.connect(self._toggle_audio)
        menu.addAction(act_audio)
        menu.addSeparator()

        self.tray_brightness_menu = menu.addMenu(self._t("tray_brightness"))
        for pct in (25, 50, 75, 100):
            act = QAction(f"{pct}%", self)
            act.triggered.connect(lambda _=False, v=pct: self._set_brightness_value(v))
            self.tray_brightness_menu.addAction(act)

        self.tray_presets_menu = menu.addMenu(self._t("tray_presets"))
        self._rebuild_tray_presets()
        menu.addSeparator()

        act_quit = self._bind_text(QAction(self), "tray_quit")
        act_quit.triggered.connect(self._quit_app)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def _rebuild_tray_presets(self) -> None:
        if not hasattr(self, "tray_presets_menu"):
            return
        self.tray_presets_menu.clear()
        presets = self._get_user_presets()
        if not presets:
            empty_act = QAction(self._t("tray_presets_empty"), self)
            empty_act.setEnabled(False)
            self.tray_presets_menu.addAction(empty_act)
            return
        for idx, entry in enumerate(presets):
            r, g, b = entry["rgb"]
            name = entry.get("name") or f"#{r:02X}{g:02X}{b:02X}"
            br = int(entry.get("brightness", 100))
            act = QAction(f"{name} ({br}%)", self)
            act.triggered.connect(lambda _=False, i=idx: self._apply_user_preset(i))
            self.tray_presets_menu.addAction(act)

    def _set_brightness_value(self, pct: int) -> None:
        val = max(0, min(100, int(pct)))
        self.slider_brightness.setValue(val)

    def _restore_saved_device(self) -> None:
        addr = self.cfg.get("device_address", "")
        name = self.cfg.get("device_name", "")
        if addr:
            label = name if name else addr
            self.device_combo.addItem(label, {"address": addr, "name": label})

    # ------------------------------------------------------------------ Diagnostics
    def _append_diag(self, level: str, text: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] [{level}] {text}"
        self._diag_events.append(line)
        if hasattr(self, "diag_log_view"):
            self.diag_log_view.setPlainText("\n".join(self._diag_events))
            sb = self.diag_log_view.verticalScrollBar()
            sb.setValue(sb.maximum())

    def _on_ble_event(self, level: str, code: str, params: dict) -> None:
        msg = format_status(self._lang, code, params)
        self._append_diag(level.upper(), msg)

    def _copy_diagnostics(self) -> None:
        lines = [
            f"LotusLamp X v{__version__}",
            f"OS: {platform.platform()} | Python {platform.python_version()}",
            f"BLE State: {self._ble_state.value} | Protocol: {self.ble.active_protocol} (cfg={self.cfg.get('protocol')})",
            f"Device: {self.cfg.get('device_name', '')} ({self.cfg.get('device_address', '')})",
            f"Color Order: {self.cfg.get('color_order')} | Power Variant: {self.cfg.get('power_variant')} | Interval: {self.cfg.get('ble_interval_ms')}ms",
            f"Mode: {self._active_mode_key} | Power: {self._power_on} | RGB: {self._current_rgb} | Brightness: {self.cfg.get('brightness')}%",
            "--- Recent Events ---",
            *list(self._diag_events),
        ]
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText("\n".join(lines))
        self.copy_diag_btn.setText(self._t("diag_copied"))
        QTimer.singleShot(1400, lambda: self.copy_diag_btn.setText(self._t("btn_copy_diag")))

    # ------------------------------------------------------------------ BLE actions
    def _on_scan_clicked(self) -> None:
        self.scan_btn.setEnabled(False)
        self.ble.scan(timeout=5.0)

    def _on_ble_devices(self, devices: list[dict]) -> None:
        self.scan_btn.setEnabled(True)
        saved_addr = self.cfg.get("device_address", "")
        self.device_combo.clear()

        selected_idx = 0
        for idx, dev in enumerate(devices):
            rssi = dev.get("rssi")
            rssi_txt = f" · {rssi} dBm" if isinstance(rssi, int) and rssi > -100 else ""
            base = f"{dev['name']} ({dev['address'][-5:]})" if dev["name"] != dev["address"] else dev["address"]
            self.device_combo.addItem(f"{base}{rssi_txt}", dev)
            if dev["address"] == saved_addr:
                selected_idx = idx

        if devices:
            self.device_combo.setCurrentIndex(selected_idx)
        else:
            self._restore_saved_device()

    def _on_connect_clicked(self) -> None:
        if self._connected or self._ble_state == BLEState.RECONNECTING:
            self.ble.disconnect()
            return
        data = self.device_combo.currentData()
        if not isinstance(data, dict) or not data.get("address"):
            QMessageBox.information(
                self,
                self._t("no_device_title"),
                self._t("no_device_msg"),
            )
            return
        addr = data["address"]
        name = data.get("name", addr)
        self.cfg["device_address"] = addr
        self.cfg["device_name"] = name
        self._schedule_save()
        self.ble.connect(addr, name)

    def _refresh_ble_status_texts(self) -> None:
        status_text = format_status(self._lang, self._last_ble_code, self._last_ble_params)
        self.status_label.setText(status_text)
        if hasattr(self, "tray_status_action"):
            self.tray_status_action.setText(self._t("tray_status_fmt", status=status_text))

        if self._ble_state == BLEState.CONNECTED or self._ble_state == BLEState.RECONNECTING:
            self.connect_btn.setText(self._t("btn_disconnect"))
        elif self._ble_state in (BLEState.CONNECTING, BLEState.SCANNING):
            self.connect_btn.setText(self._t("btn_connecting"))
        else:
            self.connect_btn.setText(self._t("btn_connect"))

    def _on_ble_status(self, state: BLEState, code: str, params: dict) -> None:
        was_connected = self._connected
        self._ble_state = state
        self._connected = state == BLEState.CONNECTED
        self._last_ble_code = code
        self._last_ble_params = params or {}

        if state == BLEState.CONNECTED:
            self.status_dot.set_color("#4cc38a")
            self.status_label.setToolTip("")
            self.connect_btn.setEnabled(True)
            self.connect_btn.setObjectName("dangerBtn")
            if not was_connected:
                QTimer.singleShot(140, self._restore_state_on_connect)
        elif state in (BLEState.CONNECTING, BLEState.SCANNING):
            self.status_dot.set_color("#d99b26")
            self.connect_btn.setEnabled(False)
            self.connect_btn.setObjectName("primaryBtn")
        elif state == BLEState.RECONNECTING:
            self.status_dot.set_color("#d99b26")
            self.connect_btn.setEnabled(True)
            self.connect_btn.setObjectName("dangerBtn")
        elif state == BLEState.ERROR:
            self.status_dot.set_color("#e5484d")
            self.connect_btn.setEnabled(True)
            self.connect_btn.setObjectName("primaryBtn")
        else:
            self.status_dot.set_color("#8a8a91")
            self.connect_btn.setEnabled(True)
            self.connect_btn.setObjectName("primaryBtn")

        self._refresh_ble_status_texts()
        self.connect_btn.style().unpolish(self.connect_btn)
        self.connect_btn.style().polish(self.connect_btn)

    def _restore_state_on_connect(self) -> None:
        if not self._connected or not self.cfg.get("restore_state_on_connect", True):
            return
        variant = self.power_variant_combo.currentData() or "standard"
        self.ble.set_power(self._power_on, variant=variant)
        if not self._power_on:
            return
        br = self.slider_brightness.value() if hasattr(self, "slider_brightness") else int(self.cfg.get("brightness", 100))
        self.ble.set_brightness(br)
        if self._active_mode_key == "effect" and self._active_effect_id is not None:
            self.ble.set_effect(self._active_effect_id)
            self.ble.set_speed(self.slider_speed.value())
        else:
            self.ble.set_color(*self._current_rgb, force=True)

    def _on_error(self, code: str, params: dict) -> None:
        self.scan_btn.setEnabled(True)
        if self._ble_state != BLEState.CONNECTING:
            self.connect_btn.setEnabled(True)
        translated_full = format_status(self._lang, code, params)
        self._append_diag("ERROR", translated_full)
        # Do not clobber green connected status on transient errors; keep tooltip updated
        self.status_label.setToolTip(translated_full)
        if not self._connected:
            self._last_ble_code = code
            self._last_ble_params = params or {}
            self.status_label.setText(translated_full.splitlines()[0] if translated_full else "")

    # ------------------------------------------------------------------ Strip controls
    def _set_power_state(self, on: bool) -> None:
        self._power_on = bool(on)
        self.cfg["power_on"] = self._power_on
        self._schedule_save()
        variant = self.power_variant_combo.currentData() or "standard"
        self.ble.set_power(self._power_on, variant=variant)
        if not self._power_on:
            self._stop_ambilight()
            self._stop_audio()
            self._stop_software_effect()
        self._sync_power_button()
        self._refresh_led_bar()

    def _toggle_power(self) -> None:
        self._set_power_state(not self._power_on)

    def _apply_manual_color(self, r: int, g: int, b: int) -> None:
        self._enter_manual_color_mode()
        self._current_rgb = (r, g, b)
        self._sync_color_controls(update_hsv_from_rgb=True)
        self._refresh_led_bar()
        self.ble.set_color(r, g, b, force=True)
        self.cfg["last_color"] = [r, g, b]
        self._schedule_save()

    def _on_rgb_slider(self) -> None:
        if self._updating_sliders:
            return
        self._enter_manual_color_mode()
        r = self.slider_r.value()
        g = self.slider_g.value()
        b = self.slider_b.value()
        self._current_rgb = (r, g, b)
        self._sync_color_controls(update_hsv_from_rgb=True)
        self._refresh_led_bar()
        self.ble.set_color(r, g, b)
        self.cfg["last_color"] = [r, g, b]
        self._schedule_save()

    def _open_color_dialog(self) -> None:
        initial = QColor(self.slider_r.value(), self.slider_g.value(), self.slider_b.value())
        color = QColorDialog.getColor(initial, self, self._t("color_dialog_title"))
        if color.isValid():
            self._apply_manual_color(color.red(), color.green(), color.blue())

    def _on_brightness_changed(self) -> None:
        val = self.slider_brightness.value()
        self.ble.set_brightness(val)
        self.cfg["brightness"] = val
        self._schedule_save()
        self._style_user_presets(self._current_rgb)
        self._refresh_led_bar()

    # ------------------------------------------------------------------ Ambilight
    def _toggle_ambilight(self) -> None:
        if self._ambilight_worker is not None:
            self._stop_ambilight()
        else:
            self._start_ambilight()

    def _start_ambilight(self) -> None:
        self._stop_audio()
        self._stop_software_effect()
        self._clear_effect_selection()
        self._power_on = True
        self.cfg["power_on"] = True
        self._sync_power_button()
        self._active_mode_key = "ambilight"
        self.led_bar.set_effect_animation(False)

        mon_idx = self.monitor_combo.currentData() or 1
        zone = self.zone_combo.currentData() or "edges"
        fps = self.slider_fps.value()
        smoothing = self.slider_smooth.value() / 100.0
        saturation = self.slider_sat.value() / 100.0
        brightness = self.slider_amb_br.value() / 100.0
        min_brightness = self.slider_amb_min.value() / 100.0
        black_off = self.slider_amb_black_off.value()

        self._ambilight_worker = AmbilightWorker(
            on_color=lambda r, g, b: self.sig_ambilight_color.emit(r, g, b),
            on_error=lambda e: self.sig_error.emit(e, {}),
            on_stopped=lambda: self.sig_ambilight_stopped.emit(),
            on_fps=lambda f: self.sig_ambilight_fps.emit(f),
            monitor_index=mon_idx,
            zone=zone,
            fps=fps,
            smoothing=smoothing,
            saturation=saturation,
            brightness=brightness,
            min_brightness=min_brightness,
            black_screen_off_sec=black_off,
        )
        self._ambilight_worker.start()
        self.ambilight_btn.setText(self._t("stop_ambilight"))
        self.ambilight_btn.setObjectName("dangerBtn")
        self.ambilight_btn.style().unpolish(self.ambilight_btn)
        self.ambilight_btn.style().polish(self.ambilight_btn)
        self._refresh_led_bar()

    def _reset_ambilight_ui(self) -> None:
        self.ambilight_btn.setText(self._t("start_ambilight"))
        self.ambilight_btn.setObjectName("primaryBtn")
        self.ambilight_btn.style().unpolish(self.ambilight_btn)
        self.ambilight_btn.style().polish(self.ambilight_btn)
        self.amb_fps_label.setText(self._t("live_fps_idle"))
        if self._active_mode_key == "ambilight":
            self._active_mode_key = "color"
            self._refresh_led_bar()

    def _stop_ambilight(self) -> None:
        worker = self._ambilight_worker
        if worker is not None:
            self._ambilight_worker = None
            worker.stop()
            worker.join(timeout=0.35)
            self._reset_ambilight_ui()

    def _on_ambilight_stopped(self) -> None:
        if self._ambilight_worker is not None and not self._ambilight_worker.is_alive():
            self._ambilight_worker = None
            self._reset_ambilight_ui()

    def _on_ambilight_fps(self, fps: float) -> None:
        if self._is_ui_visible() and self.pages.currentIndex() == 2 and self._ambilight_worker is not None:
            self.amb_fps_label.setText(self._t("live_fps", fps=fps))

    def _on_ambilight_color(self, r: int, g: int, b: int) -> None:
        self._current_rgb = (r, g, b)
        self.ble.set_color(r, g, b, raw=True)
        if self._is_ui_visible():
            self._refresh_led_bar()

    def _reset_ambilight_defaults(self) -> None:
        defs = DEFAULT_CONFIG["ambilight"]
        self.slider_fps.setValue(int(defs["fps"]))
        self.slider_smooth.setValue(int(defs["smoothing"] * 100))
        self.slider_sat.setValue(int(defs["saturation"] * 100))
        self.slider_amb_br.setValue(int(defs["brightness"] * 100))
        self.slider_amb_min.setValue(int(defs["min_brightness"] * 100))
        self.slider_amb_black_off.setValue(int(defs["black_screen_off_sec"]))

    def _on_ambilight_params_changed(self) -> None:
        mon_idx = self.monitor_combo.currentData() or 1
        zone = self.zone_combo.currentData() or "edges"
        fps = self.slider_fps.value()
        smoothing = self.slider_smooth.value() / 100.0
        saturation = self.slider_sat.value() / 100.0
        brightness = self.slider_amb_br.value() / 100.0
        min_brightness = self.slider_amb_min.value() / 100.0
        black_off = self.slider_amb_black_off.value()
        if self._ambilight_worker is not None:
            self._ambilight_worker.update_settings(
                monitor_index=mon_idx,
                zone=zone,
                fps=fps,
                smoothing=smoothing,
                saturation=saturation,
                brightness=brightness,
                min_brightness=min_brightness,
                black_screen_off_sec=black_off,
            )
        self.cfg["ambilight"] = {
            "monitor": mon_idx,
            "zone": zone,
            "fps": fps,
            "smoothing": smoothing,
            "saturation": saturation,
            "brightness": brightness,
            "min_brightness": min_brightness,
            "black_screen_off_sec": black_off,
        }
        self._schedule_save()

    # ------------------------------------------------------------------ Audio sync
    def _toggle_audio(self) -> None:
        if self._audio_worker is not None:
            self._stop_audio()
        else:
            self._start_audio()

    def _pick_audio_custom_color(self) -> None:
        initial = QColor(*self._audio_custom_color)
        color = QColorDialog.getColor(initial, self, self._t("color_dialog_title"))
        if color.isValid():
            self._audio_custom_color = (color.red(), color.green(), color.blue())
            self.audio_custom_color_btn.set_rgb(self._audio_custom_color)
            self._on_audio_params_changed()

    def _start_audio(self) -> None:
        self._stop_ambilight()
        self._stop_software_effect()
        self._clear_effect_selection()
        self._power_on = True
        self.cfg["power_on"] = True
        self._sync_power_button()
        self._active_mode_key = "music"
        self.led_bar.set_effect_animation(False)

        mode = self.audio_mode_combo.currentData() or "kick_flash"
        palette = self.audio_palette_combo.currentData() or "rainbow"
        sens = self.slider_sens.value() / 100.0
        react = self.slider_react.value() / 100.0
        aud_br = self.slider_aud_br.value() / 100.0
        aud_min_br = self.slider_aud_min_br.value() / 100.0
        noise_gate = self.slider_noise_gate.value() / 10000.0
        fixed_br = self.chk_aud_fixed_br.isChecked()
        silence_fb = self.chk_aud_silence_fallback.isChecked()
        src = self.audio_device_combo.currentData()
        target_pid = src.get("pid") if isinstance(src, dict) and src.get("kind") == "pid" else None
        target_exe = src.get("exe", "") if isinstance(src, dict) and src.get("kind") == "pid" else ""
        dev_idx = src.get("index") if isinstance(src, dict) and src.get("kind") == "device" else None
        if target_pid is None and isinstance(src, dict) and src.get("kind") == "pid" and target_exe:
            from .audio_sync import _find_root_pid_for_exe

            target_pid = _find_root_pid_for_exe(target_exe)

        self._audio_worker = AudioSyncWorker(
            on_color=lambda r, g, b: self.sig_audio_color.emit(r, g, b),
            on_bands=lambda b, m, t, beat: self.sig_audio_bands.emit(b, m, t, beat),
            on_bpm=lambda bpm: self.sig_audio_bpm.emit(bpm),
            on_error=lambda e: self.sig_error.emit(e, {}),
            on_stopped=lambda: self.sig_audio_stopped.emit(),
            mode=mode,
            sensitivity=sens,
            reactivity=react,
            brightness=aud_br,
            min_brightness=aud_min_br,
            fixed_brightness=fixed_br,
            noise_gate=noise_gate,
            palette=palette,
            custom_color=self._audio_custom_color,
            silence_fallback=silence_fb,
            fallback_color=self._current_rgb,
            device_index=dev_idx,
            target_pid=target_pid,
            target_exe=target_exe,
        )
        self._audio_worker.start()
        self.audio_btn.setText(self._t("stop_audio"))
        self.audio_btn.setObjectName("dangerBtn")
        self.audio_btn.style().unpolish(self.audio_btn)
        self.audio_btn.style().polish(self.audio_btn)
        self._refresh_led_bar()

    def _reset_audio_ui(self) -> None:
        self.bar_bass.setValue(0)
        self.bar_mid.setValue(0)
        self.bar_treble.setValue(0)
        self.beat_dot.set_color("#2e2e33")
        self.bpm_label.setText(self._t("bpm_idle"))
        self.audio_btn.setText(self._t("start_audio"))
        self.audio_btn.setObjectName("primaryBtn")
        self.audio_btn.style().unpolish(self.audio_btn)
        self.audio_btn.style().polish(self.audio_btn)
        if self._active_mode_key == "music":
            self._active_mode_key = "color"
            self._refresh_led_bar()

    def _stop_audio(self) -> None:
        worker = self._audio_worker
        if worker is not None:
            self._audio_worker = None
            worker.stop()
            worker.join(timeout=0.35)
            self._reset_audio_ui()

    def _on_audio_stopped(self) -> None:
        if self._audio_worker is not None and not self._audio_worker.is_alive():
            self._audio_worker = None
            self._reset_audio_ui()

    def _on_audio_color(self, r: int, g: int, b: int) -> None:
        self._current_rgb = (r, g, b)
        self.ble.set_color(r, g, b, raw=True)
        if self._is_ui_visible():
            self._refresh_led_bar()

    def _on_audio_bands(self, bass: float, mid: float, treble: float, is_beat: bool) -> None:
        if not self._is_ui_visible() or self.pages.currentIndex() != 3:
            return
        self.bar_bass.setValue(int(max(0.0, min(1.0, bass)) * 100))
        self.bar_mid.setValue(int(max(0.0, min(1.0, mid)) * 100))
        self.bar_treble.setValue(int(max(0.0, min(1.0, treble)) * 100))
        self.beat_dot.set_color("#e5484d" if is_beat else "#2e2e33")

    def _on_audio_bpm(self, bpm: float) -> None:
        if not self._is_ui_visible() or self.pages.currentIndex() != 3:
            return
        if bpm > 0.0:
            self.bpm_label.setText(self._t("bpm_fmt", bpm=int(round(bpm))))
        else:
            self.bpm_label.setText(self._t("bpm_idle"))

    def _on_audio_device_changed(self) -> None:
        self._on_audio_params_changed()
        if self._audio_worker is not None:
            self._stop_audio()
            self._start_audio()

    def _apply_audio_mode_preset(self) -> None:
        mode = self.audio_mode_combo.currentData() or "kick_flash"
        preset = AUDIO_MODE_PRESETS.get(mode)
        if not preset:
            return
        sens_val = int(round(float(preset["sensitivity"]) * 100))
        react_val = int(round(float(preset["reactivity"]) * 100))
        min_br_val = int(round(float(preset["min_brightness"]) * 100))
        pal_key = str(preset.get("palette", "rainbow"))
        fixed_br = bool(preset.get("fixed_brightness", False))

        widgets = (
            self.slider_sens,
            self.slider_react,
            self.slider_aud_min_br,
            self.audio_palette_combo,
            self.chk_aud_fixed_br,
        )
        for w in widgets:
            w.blockSignals(True)
        try:
            self.slider_sens.setValue(sens_val)
            self.label_sens.setText(f"{sens_val}%")
            self.slider_react.setValue(react_val)
            self.label_react.setText(f"{react_val}%")
            self.slider_aud_min_br.setValue(min_br_val)
            self.label_aud_min_br.setText(f"{min_br_val}%")
            pal_idx = self.audio_palette_combo.findData(pal_key)
            if pal_idx >= 0:
                self.audio_palette_combo.setCurrentIndex(pal_idx)
            self.chk_aud_fixed_br.setChecked(fixed_br)
        finally:
            for w in widgets:
                w.blockSignals(False)
        self._on_audio_params_changed()

    def _on_audio_params_changed(self) -> None:
        mode = self.audio_mode_combo.currentData() or "kick_flash"
        palette = self.audio_palette_combo.currentData() or "rainbow"
        sens = self.slider_sens.value() / 100.0
        react = self.slider_react.value() / 100.0
        aud_br = self.slider_aud_br.value() / 100.0
        aud_min_br = self.slider_aud_min_br.value() / 100.0
        noise_gate = self.slider_noise_gate.value() / 10000.0
        fixed_br = self.chk_aud_fixed_br.isChecked()
        silence_fb = self.chk_aud_silence_fallback.isChecked()
        src = self.audio_device_combo.currentData()
        source_kind = src.get("kind", "device") if isinstance(src, dict) else "device"
        target_exe = src.get("exe", "") if isinstance(src, dict) and source_kind == "pid" else ""
        dev_idx = src.get("index") if isinstance(src, dict) and source_kind == "device" else None
        if self._audio_worker is not None:
            self._audio_worker.update_settings(
                mode=mode,
                sensitivity=sens,
                reactivity=react,
                brightness=aud_br,
                min_brightness=aud_min_br,
                fixed_brightness=fixed_br,
                noise_gate=noise_gate,
                palette=palette,
                custom_color=self._audio_custom_color,
                silence_fallback=silence_fb,
                fallback_color=self._current_rgb,
            )
        self.cfg["audio"] = {
            "mode": mode,
            "sensitivity": sens,
            "reactivity": react,
            "brightness": aud_br,
            "min_brightness": aud_min_br,
            "fixed_brightness": fixed_br,
            "source_kind": source_kind,
            "target_exe": target_exe,
            "device_index": dev_idx,
            "noise_gate": noise_gate,
            "palette": palette,
            "custom_color": list(self._audio_custom_color),
            "silence_fallback": silence_fb,
        }
        self._schedule_save()

    # ------------------------------------------------------------------ Settings & Updates
    def _on_protocol_combo_changed(self) -> None:
        mode = self.protocol_combo.currentData() or "auto"
        self.cfg["protocol"] = mode
        self._schedule_save()
        self.ble.set_protocol_mode(mode)

    def _on_color_order_changed(self) -> None:
        order = self.color_order_combo.currentData() or "RGB"
        self.cfg["color_order"] = order
        self._schedule_save()
        self.ble.set_color_order(order)
        if self._power_on:
            self.ble.set_color(*self._current_rgb, force=True)

    def _test_power_variant(self) -> None:
        variant = self.power_variant_combo.currentData() or "standard"
        self.test_power_btn.setEnabled(False)
        self.ble.set_power(False, variant=variant)

        def _restore() -> None:
            self.ble.set_power(self._power_on, variant=variant)
            self.test_power_btn.setEnabled(True)

        QTimer.singleShot(700, _restore)

    def _on_gamma_changed(self) -> None:
        enabled = self.chk_gamma.isChecked()
        gamma_val = self.slider_gamma.value() / 10.0
        self.cfg["gamma_enabled"] = enabled
        self.cfg["gamma_value"] = gamma_val
        self._schedule_save()
        self.ble.set_gamma(enabled, gamma_val)

    def _on_ble_interval_changed(self) -> None:
        ms = self.slider_ble_interval.value()
        self.cfg["ble_interval_ms"] = ms
        self._schedule_save()
        self.ble.set_color_interval_ms(ms)

    def _save_settings(self) -> None:
        self.cfg["protocol"] = self.protocol_combo.currentData() or "auto"
        self.cfg["color_order"] = self.color_order_combo.currentData() or "RGB"
        self.cfg["power_variant"] = self.power_variant_combo.currentData() or "standard"
        self.cfg["restore_state_on_connect"] = self.chk_restore_on_connect.isChecked()
        self.cfg["auto_connect"] = self.chk_auto_connect.isChecked()
        self.cfg["minimize_to_tray"] = self.chk_tray.isChecked()
        self.cfg["check_updates"] = self.chk_updates.isChecked()
        self._schedule_save()

    def _refresh_update_texts(self) -> None:
        kind, payload, params = self._update_state
        if kind == "checking":
            self.update_status_label.setText(self._t("checking_updates"))
        elif kind == "error":
            self.update_status_label.setText(self._t("update_check_error", err=payload))
        elif kind == "available" and self._pending_update is not None:
            latest = self._pending_update.latest_version
            self.update_status_label.setText(
                self._t("update_available_status", latest=latest, current=__version__)
            )
            self.update_banner_label.setText(self._t("update_available_banner", latest=latest))
            self.whats_new_btn.setVisible(True)
        elif kind == "up_to_date":
            self.update_status_label.setText(self._t("update_up_to_date", version=__version__))
        elif kind == "download_msg":
            self.update_status_label.setText(format_status(self._lang, payload, params))
        else:
            self.update_status_label.setText(self._t("current_version", version=__version__))

        if self._update_downloading:
            if self._update_progress_pct is not None:
                self.update_install_btn.setText(self._t("btn_downloading_pct", pct=self._update_progress_pct))
            else:
                self.update_install_btn.setText(self._t("btn_downloading"))
        else:
            self.update_install_btn.setText(self._t("btn_update"))

    def _show_release_notes(self) -> None:
        if self._pending_update is None:
            return
        notes = self._pending_update.notes or self._t("whats_new_empty")
        QMessageBox.information(
            self,
            self._t("whats_new_title", version=self._pending_update.latest_version),
            notes,
        )

    def _on_check_updates_clicked(self) -> None:
        self._manual_update_check = True
        self.check_update_btn.setEnabled(False)
        self._update_state = ("checking", "", {})
        self._refresh_update_texts()
        check_for_updates_async(lambda info, err: self.sig_update_result.emit(info, err))

    def _on_update_result(self, info: UpdateInfo | None, err: str | None) -> None:
        self.check_update_btn.setEnabled(True)
        if err:
            self._append_diag("WARN", f"Update check failed: {err}")
            if self._manual_update_check:
                self._update_state = ("error", str(err), {})
                self._refresh_update_texts()
            return
        if info is not None:
            self._pending_update = info
            self._update_state = ("available", info.latest_version, {})
            self._refresh_update_texts()
            self.update_banner.show()
        else:
            self._update_state = ("up_to_date", "", {})
            self._refresh_update_texts()

    def _on_install_update_clicked(self) -> None:
        if self._pending_update is None:
            return
        self._update_downloading = True
        self._update_progress_pct = None
        self.update_install_btn.setEnabled(False)
        self._refresh_update_texts()
        download_and_launch_update(
            self._pending_update,
            on_done=lambda ok, code, p: self.sig_update_download.emit(ok, code, p),
            on_progress=lambda dl, tot: self.sig_update_progress.emit(dl, tot),
        )

    def _on_update_progress(self, downloaded: int, total: int) -> None:
        if not self._update_downloading:
            return
        if total > 0:
            pct = max(0, min(100, int(round(downloaded * 100.0 / total))))
            if pct != self._update_progress_pct:
                self._update_progress_pct = pct
                self._refresh_update_texts()

    def _on_update_download_done(self, ok: bool, code: str, params: dict) -> None:
        self._update_downloading = False
        self._update_progress_pct = None
        self.update_install_btn.setEnabled(True)
        self._update_state = ("download_msg", code, params or {})
        self._refresh_update_texts()
        self._append_diag("INFO" if ok else "ERROR", format_status(self._lang, code, params))
        if ok and code == "upd_launched":
            self._quit_app()

    def _on_autostart_toggled(self) -> None:
        ok = set_autostart(self.chk_autostart.isChecked())
        if not ok:
            self.chk_autostart.blockSignals(True)
            self.chk_autostart.setChecked(get_autostart())
            self.chk_autostart.blockSignals(False)

    # ------------------------------------------------------------------ Window & OS lifecycle
    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self._trim_timer.isActive():
            self._trim_timer.stop()
        self._refresh_led_bar()

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        if self._is_ui_visible():
            self._refresh_led_bar()
        if hasattr(self, "led_bar"):
            self.led_bar._sync_anim_timer()

    def nativeEvent(self, event_type, message):  # noqa: N802
        if os.name == "nt":
            try:
                if event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                    msg_ptr = int(message)
                    if msg_ptr:
                        msg = _WIN32_MSG.from_address(msg_ptr)
                        if msg.message == WM_POWERBROADCAST and msg.wParam in (
                            PBT_APMRESUMESUSPEND,
                            PBT_APMRESUMEAUTOMATIC,
                        ):
                            self.ble.on_system_resume()
            except Exception:
                pass
        return super().nativeEvent(event_type, message)

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._restore_from_tray()

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _cleanup(self) -> None:
        self._save_window_geometry()
        self._flush_config()
        self._sleep_timer.cancel()
        self._stop_software_effect()
        self._stop_ambilight()
        self._stop_audio()
        self.hotkeys.stop()
        self.ble.shutdown()
        if self.tray.isVisible():
            self.tray.hide()

    def _quit_app(self) -> None:
        self._force_quit = True
        self._cleanup()
        self.close()

    def closeEvent(self, event) -> None:  # noqa: N802
        if not self._force_quit and self.chk_tray.isChecked() and QSystemTrayIcon.isSystemTrayAvailable():
            self._save_window_geometry()
            self._flush_config()
            event.ignore()
            self.hide()
            self._trim_timer.start()
            self.tray.showMessage(
                "LotusLamp X",
                self._t("tray_minimized_msg"),
                QSystemTrayIcon.MessageIcon.Information,
                2000,
            )
            return
        self._cleanup()
        event.accept()
