from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QAction, QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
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
    AUDIO_MODES,
    AudioSyncWorker,
    has_process_capture,
    list_audio_windows,
    list_loopback_devices,
)
from .ble_controller import BLEController
from .config import get_autostart, load_config, save_config, set_autostart
from .hotkeys import HotkeyManager
from .i18n import LANGUAGES, get_localized_effects, tr, translate_ble_message
from .icons import build_app_icon, make_nav_icon, render_app_pixmap
from .protocol import COLOR_ORDERS, PROTOCOLS
from .updater import UpdateInfo, check_for_updates_async, download_and_launch_update
from .version import __version__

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

STUDIO_QSS = """
QMainWindow, QWidget#root, QWidget#workspace {
    background-color: #141415;
    color: #ededed;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
    font-weight: 400;
}
QWidget {
    background-color: transparent;
    color: #ededed;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
    font-weight: 400;
}

/* Sidebar */
QFrame#sidebar {
    background-color: #0f0f10;
    border-right: 1px solid #242427;
}
QLabel, QCheckBox, QSlider {
    background-color: transparent;
}
QLabel#brandTitle {
    color: #ededed;
    font-size: 15px;
    font-weight: 600;
}
QLabel#brandSub {
    color: #7c7c82;
    font-size: 12px;
}
QLabel#sidebarSection {
    color: #7c7c82;
    font-size: 12px;
    font-weight: 500;
}
#sidebar QPushButton {
    padding: 0 8px;
}
QPushButton#navBtn {
    background-color: transparent;
    color: #a1a1a6;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 0 12px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
}
QPushButton#navBtn:hover {
    background-color: #19191b;
    color: #ededed;
}
QPushButton#navBtn:checked {
    background-color: #1f1f22;
    color: #ededed;
    border: 1px solid #2e2e33;
}

/* Cards & headers */
QFrame#card {
    background-color: #19191b;
    border: 1px solid #26262a;
    border-radius: 12px;
}
QLabel#pageTitle {
    color: #ededed;
    font-size: 18px;
    font-weight: 500;
}
QLabel#cardTitle {
    color: #a1a1a6;
    font-size: 12px;
    font-weight: 500;
}
QLabel#mutedNote {
    color: #7c7c82;
    font-size: 12px;
}
QLabel#monoValue {
    color: #a1a1a6;
    font-family: "Consolas", "Cascadia Mono", monospace;
    font-size: 12px;
}
QLabel#monoMeta {
    color: #a1a1a6;
    font-family: "Consolas", "Cascadia Mono", monospace;
    font-size: 12px;
}
QLabel#keycap {
    background-color: #232325;
    color: #ededed;
    border: 1px solid #34343a;
    border-bottom: 2px solid #2d2d32;
    border-radius: 5px;
    padding: 2px 7px;
    font-family: "Consolas", "Cascadia Mono", monospace;
    font-size: 11px;
    font-weight: 500;
}
QFrame#hairline {
    background-color: #26262a;
    max-height: 1px;
    min-height: 1px;
}

/* Buttons */
QPushButton {
    background-color: #232325;
    color: #ededed;
    border: 1px solid #303035;
    border-radius: 8px;
    padding: 0 12px;
    min-height: 32px;
    font-size: 13px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #2c2c30;
    border-color: #3d3d44;
}
QPushButton:pressed {
    background-color: #1e1e20;
}
QPushButton:disabled {
    background-color: #1c1c1e;
    color: #636369;
    border-color: #26262a;
}
QPushButton#primaryBtn {
    background-color: #ededed;
    color: #141415;
    border: 1px solid #ededed;
    font-weight: 600;
}
QPushButton#primaryBtn:hover {
    background-color: #ffffff;
    border-color: #ffffff;
}
QPushButton#primaryBtn:pressed {
    background-color: #d8d8dc;
}
QPushButton#primaryBtn:disabled {
    background-color: #2b2b2f;
    color: #7c7c82;
    border-color: #2b2b2f;
}
QPushButton#dangerBtn {
    background-color: #c73e44;
    color: #ffffff;
    border: 1px solid #d44a50;
    font-weight: 500;
}
QPushButton#dangerBtn:hover {
    background-color: #d6484e;
}
QPushButton#effectBtn {
    background-color: #202023;
    color: #d4d4d8;
    border: 1px solid #2a2a2f;
    border-radius: 8px;
    padding: 0 10px;
    min-height: 36px;
    font-size: 12px;
    font-weight: 400;
}
QPushButton#effectBtn:hover {
    background-color: #28282c;
    color: #ededed;
    border-color: #38383f;
}
QPushButton#effectBtn:checked {
    background-color: #2a2a2e;
    color: #ededed;
    border: 1px solid #ededed;
    font-weight: 500;
}
QPushButton#iconBtn {
    padding: 0;
    min-width: 32px;
    max-width: 32px;
    min-height: 32px;
    max-height: 32px;
}

/* Inputs */
QComboBox {
    background-color: #232325;
    color: #ededed;
    border: 1px solid #303035;
    border-radius: 8px;
    padding: 0 10px;
    min-height: 32px;
    font-size: 13px;
}
QComboBox:hover {
    border-color: #404047;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
}
QComboBox::down-arrow {
    width: 0;
    height: 0;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #8e8e94;
}
QComboBox QAbstractItemView {
    background-color: #1c1c1f;
    color: #ededed;
    border: 1px solid #303035;
    border-radius: 8px;
    selection-background-color: #2e2e33;
    selection-color: #ffffff;
    padding: 4px;
}

/* Sliders */
QSlider::groove:horizontal {
    height: 4px;
    background: #2b2b30;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: #8e8e94;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #ededed;
    border: 1px solid #141415;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}
QSlider::handle:horizontal:hover {
    background: #ffffff;
}

/* Checkboxes */
QCheckBox {
    spacing: 10px;
    color: #ededed;
    font-size: 13px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #3a3a40;
    background-color: #232325;
}
QCheckBox::indicator:hover {
    border-color: #55555e;
}
QCheckBox::indicator:checked {
    background-color: #ededed;
    border: 3px solid #232325;
}

/* Scrollbar */
QScrollArea {
    border: none;
    background: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 6px;
    margin: 2px 0;
}
QScrollBar::handle:vertical {
    background: #2e2e33;
    border-radius: 3px;
    min-height: 24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
"""


class RefreshableComboBox(QComboBox):
    """QComboBox that refreshes its dynamic entries right before opening the popup."""

    before_popup = Signal()

    def showPopup(self) -> None:  # noqa: N802
        self.before_popup.emit()
        super().showPopup()


class StatusDot(QWidget):
    """Crisp 8px painted indicator dot."""

    def __init__(self, color: str = "#7c7c82", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor(color)
        self.setFixedSize(10, 10)

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._color)
        p.drawEllipse(QRectF(1.0, 1.0, 8.0, 8.0))
        p.end()


class LedBarCanvas(QWidget):
    """Physical LED light bar inside an anodized dark aluminum channel."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rgb = (255, 80, 0)
        self._brightness = 100
        self._power_on = True
        self.setFixedHeight(20)

    def set_state(self, rgb: tuple[int, int, int], brightness: int, power_on: bool) -> None:
        self._rgb = rgb
        self._brightness = max(0, min(100, int(brightness)))
        self._power_on = power_on
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())

        # Recessed channel housing
        channel = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        p.setBrush(QColor("#101012"))
        p.setPen(QPen(QColor("#2a2a2f"), 1.0))
        p.drawRoundedRect(channel, 6.0, 6.0)

        # Luminous LED diffuser bar inside the housing
        bar = QRectF(4.0, 4.0, max(4.0, w - 8.0), h - 8.0)
        p.setPen(Qt.PenStyle.NoPen)
        if not self._power_on or self._brightness == 0:
            p.setBrush(QColor("#232326"))
            p.drawRoundedRect(bar, 4.0, 4.0)
        else:
            r, g, b = self._rgb
            scale = 0.22 + 0.78 * (self._brightness / 100.0)
            cr = int(min(255, r * scale))
            cg = int(min(255, g * scale))
            cb = int(min(255, b * scale))

            # Subtle diffuser vertical shading (pure brightness shift of same hue)
            base = QColor(cr, cg, cb)
            top = QColor(
                min(255, cr + 28),
                min(255, cg + 28),
                min(255, cb + 28),
            )
            bot = QColor(
                max(0, int(cr * 0.78)),
                max(0, int(cg * 0.78)),
                max(0, int(cb * 0.78)),
            )
            grad = QLinearGradient(0.0, bar.top(), 0.0, bar.bottom())
            grad.setColorAt(0.0, top)
            grad.setColorAt(0.45, base)
            grad.setColorAt(1.0, bot)
            p.setBrush(grad)
            p.drawRoundedRect(bar, 4.0, 4.0)

        p.end()


class MainWindow(QMainWindow):
    sig_status = Signal(bool, str)
    sig_devices = Signal(list)
    sig_error = Signal(str)
    sig_protocol = Signal(str)
    sig_ambilight_color = Signal(int, int, int)
    sig_audio_color = Signal(int, int, int)
    sig_audio_level = Signal(float)
    sig_audio_bands = Signal(float, float, float, bool)
    sig_hotkey_power = Signal()
    sig_hotkey_ambilight = Signal()
    sig_hotkey_audio = Signal()
    sig_update_result = Signal(object, object)
    sig_update_download = Signal(bool, str)

    def __init__(self, auto_connect: bool = True) -> None:
        super().__init__()
        self.cfg = load_config()
        saved_lang = str(self.cfg.get("language", "ru")).lower()
        self._lang: str = "en" if saved_lang == "en" else "ru"
        self._connected = False
        self._power_on = True
        self._force_quit = False
        self._updating_sliders = False
        self._active_mode_key = "color"
        self._active_effect_id: int | None = None
        self._last_ble_message = "Не подключено"
        self._ble_busy = False
        self._pending_update: UpdateInfo | None = None
        self._update_state: tuple[str, str] = ("idle", "")
        self._update_downloading = False
        self._manual_update_check = False
        saved_rgb = self.cfg.get("last_color", [255, 80, 0])
        self._current_rgb: tuple[int, int, int] = (int(saved_rgb[0]), int(saved_rgb[1]), int(saved_rgb[2]))
        self._ambilight_worker: AmbilightWorker | None = None
        self._audio_worker: AudioSyncWorker | None = None
        self._cached_loopback_devices: list[dict] = []
        self._nav_buttons: list[tuple[QPushButton, str, str]] = []
        self._swatch_buttons: list[tuple[QPushButton, tuple[int, int, int], str]] = []
        self._effect_buttons: list[tuple[QPushButton, int]] = []
        self._tr_text_bindings: list[tuple[object, str]] = []
        self._tr_tooltip_bindings: list[tuple[QWidget, str]] = []

        self.setWindowTitle("LotusLamp X")
        self.setMinimumSize(680, 500)
        self.resize(800, 620)
        self._icon = build_app_icon()
        self.setWindowIcon(self._icon)
        self.setStyleSheet(STUDIO_QSS)

        # Connect thread-safe signals
        self.sig_status.connect(self._on_ble_status)
        self.sig_devices.connect(self._on_ble_devices)
        self.sig_error.connect(self._on_error)
        self.sig_protocol.connect(self._on_protocol_changed)
        self.sig_ambilight_color.connect(self._on_ambilight_color)
        self.sig_audio_color.connect(self._on_audio_color)
        self.sig_audio_level.connect(self._on_audio_level)
        self.sig_audio_bands.connect(self._on_audio_bands)
        self.sig_hotkey_power.connect(self._toggle_power)
        self.sig_hotkey_ambilight.connect(self._toggle_ambilight)
        self.sig_hotkey_audio.connect(self._toggle_audio)
        self.sig_update_result.connect(self._on_update_result)
        self.sig_update_download.connect(self._on_update_download_done)

        self.ble = BLEController(
            on_status=lambda c, m: self.sig_status.emit(c, m),
            on_devices=lambda d: self.sig_devices.emit(d),
            on_error=lambda e: self.sig_error.emit(e),
            on_protocol=lambda p: self.sig_protocol.emit(p),
            protocol_mode=str(self.cfg.get("protocol", "auto")),
            color_order=str(self.cfg.get("color_order", "RGB")),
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
        self.hotkeys.start()

        if auto_connect and self.cfg.get("auto_connect") and self.cfg.get("device_address"):
            self.ble.connect(self.cfg["device_address"], self.cfg.get("device_name", ""))

        if auto_connect and self.cfg.get("check_updates", True):
            self._manual_update_check = False
            check_for_updates_async(lambda info, err: self.sig_update_result.emit(info, err))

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
        sidebar.setFixedWidth(220)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        # Brand mark + wordmark
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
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

        # Navigation stack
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
            btn = QPushButton(f"  {self._t(text_key)}")
            btn.setObjectName("navBtn")
            btn.setCheckable(True)
            btn.setFixedHeight(36)
            btn.setIcon(make_nav_icon(icon_name, "#8e8e94", 16))
            btn.setIconSize(QSize(16, 16))
            btn.clicked.connect(lambda _=False, i=idx: self._select_nav(i))
            nav_wrap.addWidget(btn)
            self._nav_buttons.append((btn, icon_name, text_key))
        layout.addLayout(nav_wrap)

        layout.addStretch(1)

        # Hairline divider
        div = QFrame()
        div.setObjectName("hairline")
        layout.addWidget(div)

        # Bottom BLE Device Dock
        dock = QVBoxLayout()
        dock.setSpacing(8)

        dock_lbl = self._bind_text(QLabel(), "ble_device")
        dock_lbl.setObjectName("sidebarSection")
        dock.addWidget(dock_lbl)

        self.device_combo = self._configure_combo(QComboBox(), min_chars=8)
        dock.addWidget(self.device_combo)

        status_row = QHBoxLayout()
        status_row.setSpacing(8)
        self.status_dot = StatusDot("#7c7c82")
        self.status_label = QLabel(self._t("status_disconnected"))
        self.status_label.setObjectName("mutedNote")
        self.status_label.setWordWrap(True)
        self.status_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        status_row.addWidget(self.status_dot, 0, Qt.AlignmentFlag.AlignTop)
        status_row.addWidget(self.status_label, 1)
        dock.addLayout(status_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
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

        # Persistent Live LED Strip Bar (the one bright moment)
        bar_card = QFrame()
        bar_card.setObjectName("card")
        bar_layout = QVBoxLayout(bar_card)
        bar_layout.setContentsMargins(16, 12, 16, 12)
        bar_layout.setSpacing(10)

        self.led_bar = LedBarCanvas()
        bar_layout.addWidget(self.led_bar)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(12)
        self.led_meta_label = QLabel("#FF5000  ·  100%  ·  Цвет")
        self.led_meta_label.setObjectName("monoMeta")
        self.led_meta_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        meta_row.addWidget(self.led_meta_label, 1)

        self.power_btn = QPushButton(self._t("power_on"))
        self.power_btn.setIcon(make_nav_icon("power", "#ededed", 14))
        self.power_btn.setIconSize(QSize(14, 14))
        self.power_btn.setFixedHeight(32)
        self.power_btn.clicked.connect(self._toggle_power)
        meta_row.addWidget(self.power_btn)

        bar_layout.addLayout(meta_row)
        layout.addWidget(bar_card)

        # Stacked content pages
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_color_page())
        self.pages.addWidget(self._build_effects_page())
        self.pages.addWidget(self._build_ambilight_page())
        self.pages.addWidget(self._build_audio_page())
        self.pages.addWidget(self._build_settings_page())
        layout.addWidget(self.pages, 1)

        # Quiet update notification bar (hidden unless a newer GitHub Release exists)
        self.update_banner = QFrame()
        self.update_banner.setObjectName("card")
        ub_lay = QHBoxLayout(self.update_banner)
        ub_lay.setContentsMargins(14, 10, 14, 10)
        ub_lay.setSpacing(10)
        self.update_banner_label = QLabel("")
        self.update_banner_label.setStyleSheet("color: #ededed; font-size: 12px;")
        self.update_banner_label.setWordWrap(True)
        ub_lay.addWidget(self.update_banner_label, 1)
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

    def _select_nav(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for idx, (btn, icon_name, _text_key) in enumerate(self._nav_buttons):
            active = idx == index
            btn.setChecked(active)
            btn.setIcon(make_nav_icon(icon_name, "#ededed" if active else "#8e8e94", 16))
        if index == 3 and hasattr(self, "audio_device_combo"):
            self._populate_audio_devices(refresh_devices=False)

    # ------------------------------------------------------------------ Pages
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
        layout.setContentsMargins(0, 0, 6, 0)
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
    ) -> tuple[QSlider, QLabel]:
        row = QHBoxLayout()
        row.setSpacing(12)
        lbl = self._bind_text(QLabel(), title_key)
        lbl.setFixedWidth(label_width)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(low, high)
        slider.setValue(initial)
        val_lbl = QLabel(f"{initial}{suffix}")
        val_lbl.setObjectName("monoValue")
        val_lbl.setFixedWidth(52)
        val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        def _on_val(v: int) -> None:
            val_lbl.setText(f"{v}{suffix}")
            slot()

        slider.valueChanged.connect(_on_val)
        row.addWidget(lbl)
        row.addWidget(slider, 1)
        row.addWidget(val_lbl)
        parent_layout.addLayout(row)
        return slider, val_lbl

    def _build_color_page(self) -> QWidget:
        page, layout = self._make_scroll_page("page_color")

        # Card 1: Swatches
        sw_card, sw_lay = self._make_card()
        sw_head = QHBoxLayout()
        sw_head.setSpacing(8)
        sw_title = self._bind_text(QLabel(), "quick_colors")
        sw_title.setObjectName("cardTitle")
        sw_head.addWidget(sw_title)
        sw_head.addStretch(1)

        pick_btn = self._bind_text(QPushButton(), "btn_palette")
        pick_btn.setFixedHeight(28)
        pick_btn.clicked.connect(self._open_color_dialog)
        sw_head.addWidget(pick_btn)
        sw_lay.addLayout(sw_head)

        sw_grid = QGridLayout()
        sw_grid.setContentsMargins(0, 0, 0, 0)
        sw_grid.setHorizontalSpacing(8)
        sw_grid.setVerticalSpacing(8)
        for idx, (name_key, rgb) in enumerate(PRESET_COLORS):
            btn = QPushButton()
            self._bind_tooltip(btn, name_key)
            btn.setFixedHeight(32)
            btn.setMinimumWidth(0)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, c=rgb: self._apply_manual_color(*c))
            sw_grid.addWidget(btn, idx // 5, idx % 5)
            self._swatch_buttons.append((btn, rgb, name_key))
        sw_lay.addLayout(sw_grid)
        layout.addWidget(sw_card)

        # Card 2: RGB channels & Brightness
        ch_card, ch_lay = self._make_card("channels_brightness")
        r, g, b = self._current_rgb
        self.slider_r, self.label_r = self._make_slider_row(ch_lay, "red", 0, 255, r, self._on_rgb_slider, label_width=112)
        self.slider_g, self.label_g = self._make_slider_row(ch_lay, "green", 0, 255, g, self._on_rgb_slider, label_width=112)
        self.slider_b, self.label_b = self._make_slider_row(ch_lay, "blue", 0, 255, b, self._on_rgb_slider, label_width=112)

        sep = QFrame()
        sep.setObjectName("hairline")
        ch_lay.addWidget(sep)

        self.slider_brightness, self.label_brightness = self._make_slider_row(
            ch_lay,
            "brightness",
            0,
            100,
            int(self.cfg.get("brightness", 100)),
            self._on_brightness_changed,
            suffix="%",
            label_width=112,
        )
        layout.addWidget(ch_card)
        layout.addStretch(1)

        self._style_swatches(self._current_rgb)
        return page

    def _style_swatches(self, active_rgb: tuple[int, int, int]) -> None:
        for btn, rgb, _name_key in self._swatch_buttons:
            r, g, b = rgb
            selected = rgb == active_rgb
            border = "2px solid #ededed" if selected else "1px solid rgba(255,255,255,0.14)"
            btn.setStyleSheet(
                f"QPushButton {{ background-color: rgb({r},{g},{b}); border: {border}; "
                "border-radius: 8px; padding: 0; min-height: 32px; }"
                f"QPushButton:hover {{ border: 2px solid #ededed; }}"
            )

    def _build_effects_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        title = self._bind_text(QLabel(), "page_effects")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        spd_card, spd_lay = self._make_card("anim_speed")
        self.slider_speed, self.label_speed = self._make_slider_row(
            spd_lay, "speed", 0, 100, 60, self._on_speed_changed, suffix="%", label_width=112
        )
        layout.addWidget(spd_card)

        ef_card, ef_lay = self._make_card("builtin_modes")
        self._effects_scroll = QScrollArea()
        self._effects_scroll.setWidgetResizable(True)
        self._effects_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._effects_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._effects_inner = QWidget()
        self._effects_grid = QGridLayout(self._effects_inner)
        self._effects_grid.setContentsMargins(0, 0, 4, 0)
        self._effects_grid.setSpacing(8)
        self._rebuild_effects_grid(self.ble.active_protocol)

        self._effects_scroll.setWidget(self._effects_inner)
        ef_lay.addWidget(self._effects_scroll, 1)
        layout.addWidget(ef_card, 1)
        return page

    def _rebuild_effects_grid(self, proto: str) -> None:
        while self._effects_grid.count():
            item = self._effects_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._effect_buttons.clear()
        effects = get_localized_effects(proto, self._lang)
        for idx, (name, mode_id) in enumerate(effects):
            btn = QPushButton(name)
            btn.setObjectName("effectBtn")
            btn.setCheckable(True)
            btn.setChecked(self._active_mode_key == "effect" and self._active_effect_id == mode_id)
            btn.setMinimumWidth(0)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.clicked.connect(lambda _=False, m=mode_id, b=btn: self._apply_effect(m, b))
            self._effects_grid.addWidget(btn, idx // 2, idx % 2)
            self._effect_buttons.append((btn, mode_id))

    def _on_protocol_changed(self, proto: str) -> None:
        self._rebuild_effects_grid(proto)

    def _build_ambilight_page(self) -> QWidget:
        page, layout = self._make_scroll_page("page_screen")

        amb_cfg = self.cfg.get("ambilight", {})

        ctrl_card, ctrl_lay = self._make_card("screen_capture")
        mon_row = QHBoxLayout()
        mon_row.setSpacing(8)
        mon_lbl = self._bind_text(QLabel(), "monitor")
        mon_lbl.setFixedWidth(128)
        self.monitor_combo = self._configure_combo(QComboBox())
        refresh_mon_btn = QPushButton()
        refresh_mon_btn.setObjectName("iconBtn")
        self._bind_tooltip(refresh_mon_btn, "refresh_monitors_tip")
        refresh_mon_btn.setIcon(make_nav_icon("refresh", "#a1a1a6", 15))
        refresh_mon_btn.clicked.connect(lambda _=False: self._populate_monitors(preserve_selection=True))
        mon_row.addWidget(mon_lbl)
        mon_row.addWidget(self.monitor_combo, 1)
        mon_row.addWidget(refresh_mon_btn)
        ctrl_lay.addLayout(mon_row)

        self._populate_monitors(preserve_selection=False)
        saved_mon = int(amb_cfg.get("monitor", 1))
        for i in range(self.monitor_combo.count()):
            if self.monitor_combo.itemData(i) == saved_mon:
                self.monitor_combo.setCurrentIndex(i)
                break
        self.monitor_combo.currentIndexChanged.connect(self._on_ambilight_params_changed)

        zone_row = QHBoxLayout()
        zone_row.setSpacing(8)
        zone_lbl = self._bind_text(QLabel(), "capture_zone")
        zone_lbl.setFixedWidth(128)
        self.zone_combo = self._configure_combo(QComboBox())
        self._populate_zone_combo(initial_key=str(amb_cfg.get("zone", "edges")))
        self.zone_combo.currentIndexChanged.connect(self._on_ambilight_params_changed)
        zone_row.addWidget(zone_lbl)
        zone_row.addWidget(self.zone_combo, 1)
        ctrl_lay.addLayout(zone_row)

        self.ambilight_btn = QPushButton(self._t("start_ambilight"))
        self.ambilight_btn.setObjectName("primaryBtn")
        self.ambilight_btn.setFixedHeight(36)
        self.ambilight_btn.clicked.connect(self._toggle_ambilight)
        ctrl_lay.addWidget(self.ambilight_btn)
        layout.addWidget(ctrl_card)

        tune_card, tune_lay = self._make_card("color_params")
        self.slider_fps, self.label_fps = self._make_slider_row(
            tune_lay, "fps", 5, 25, int(amb_cfg.get("fps", 20)), self._on_ambilight_params_changed, suffix=" FPS"
        )
        self.slider_smooth, self.label_smooth = self._make_slider_row(
            tune_lay,
            "smoothing",
            0,
            90,
            int(float(amb_cfg.get("smoothing", 0.35)) * 100),
            self._on_ambilight_params_changed,
            suffix="%",
        )
        self.slider_sat, self.label_sat = self._make_slider_row(
            tune_lay,
            "saturation",
            50,
            250,
            int(float(amb_cfg.get("saturation", 1.45)) * 100),
            self._on_ambilight_params_changed,
            suffix="%",
        )
        self.slider_amb_br, self.label_amb_br = self._make_slider_row(
            tune_lay,
            "brightness",
            10,
            100,
            int(float(amb_cfg.get("brightness", 1.0)) * 100),
            self._on_ambilight_params_changed,
            suffix="%",
        )
        self.slider_amb_min, self.label_amb_min = self._make_slider_row(
            tune_lay,
            "min_brightness",
            0,
            30,
            int(float(amb_cfg.get("min_brightness", 0.03)) * 100),
            self._on_ambilight_params_changed,
            suffix="%",
        )
        layout.addWidget(tune_card)
        layout.addStretch(1)
        return page

    def _build_audio_page(self) -> QWidget:
        page, layout = self._make_scroll_page("page_music")

        aud_cfg = self.cfg.get("audio", {})

        ctrl_card, ctrl_lay = self._make_card("audio_capture")

        src_row = QHBoxLayout()
        src_row.setSpacing(8)
        src_lbl = self._bind_text(QLabel(), "source")
        src_lbl.setFixedWidth(128)
        self.audio_device_combo = self._configure_combo(RefreshableComboBox())
        self.audio_device_combo.before_popup.connect(
            lambda: self._populate_audio_devices(refresh_devices=False)
        )
        refresh_aud_btn = QPushButton()
        refresh_aud_btn.setObjectName("iconBtn")
        self._bind_tooltip(refresh_aud_btn, "refresh_audio_tip")
        refresh_aud_btn.setIcon(make_nav_icon("refresh", "#a1a1a6", 15))
        refresh_aud_btn.clicked.connect(lambda _=False: self._populate_audio_devices(refresh_devices=True))
        src_row.addWidget(src_lbl)
        src_row.addWidget(self.audio_device_combo, 1)
        src_row.addWidget(refresh_aud_btn)
        ctrl_lay.addLayout(src_row)

        self._populate_audio_devices(initial=True, refresh_devices=True)
        self.audio_device_combo.currentIndexChanged.connect(self._on_audio_device_changed)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)
        mode_lbl = self._bind_text(QLabel(), "mode")
        mode_lbl.setFixedWidth(128)
        self.audio_mode_combo = self._configure_combo(QComboBox())
        self._populate_audio_mode_combo(initial_key=str(aud_cfg.get("mode", "kick_flash")))
        self.audio_mode_combo.currentIndexChanged.connect(self._on_audio_params_changed)
        mode_row.addWidget(mode_lbl)
        mode_row.addWidget(self.audio_mode_combo, 1)
        ctrl_lay.addLayout(mode_row)

        self.slider_sens, self.label_sens = self._make_slider_row(
            ctrl_lay,
            "sensitivity",
            30,
            400,
            int(float(aud_cfg.get("sensitivity", 1.6)) * 100),
            self._on_audio_params_changed,
            suffix="%",
        )
        self.slider_react, self.label_react = self._make_slider_row(
            ctrl_lay,
            "reactivity",
            20,
            100,
            int(float(aud_cfg.get("reactivity", 0.65)) * 100),
            self._on_audio_params_changed,
            suffix="%",
        )
        self.slider_aud_br, self.label_aud_br = self._make_slider_row(
            ctrl_lay,
            "brightness",
            10,
            100,
            int(float(aud_cfg.get("brightness", 1.0)) * 100),
            self._on_audio_params_changed,
            suffix="%",
        )
        self.chk_aud_fixed_br = self._bind_text(QCheckBox(), "fixed_brightness")
        self.chk_aud_fixed_br.setChecked(bool(aud_cfg.get("fixed_brightness", False)))
        self.chk_aud_fixed_br.stateChanged.connect(self._on_audio_params_changed)
        ctrl_lay.addWidget(self.chk_aud_fixed_br)

        self.audio_btn = QPushButton(self._t("start_audio"))
        self.audio_btn.setObjectName("primaryBtn")
        self.audio_btn.setFixedHeight(36)
        self.audio_btn.clicked.connect(self._toggle_audio)
        ctrl_lay.addWidget(self.audio_btn)
        layout.addWidget(ctrl_card)

        # Studio 3-band analyzer card
        an_card, an_lay = self._make_card()
        head = QHBoxLayout()
        an_title = self._bind_text(QLabel(), "analyzer")
        an_title.setObjectName("cardTitle")
        head.addWidget(an_title)
        head.addStretch(1)
        self.beat_dot = StatusDot("#2e2e33")
        self.beat_label = self._bind_text(QLabel(), "beat")
        self.beat_label.setObjectName("monoMeta")
        head.addWidget(self.beat_dot)
        head.addWidget(self.beat_label)
        an_lay.addLayout(head)

        self.bar_bass = self._make_band_bar(an_lay, "bass", "#ededed")
        self.bar_mid = self._make_band_bar(an_lay, "mid", "#a1a1a6")
        self.bar_treble = self._make_band_bar(an_lay, "treble", "#7c7c82")
        layout.addWidget(an_card)
        layout.addStretch(1)
        return page

    def _make_band_bar(self, parent_layout: QVBoxLayout, title_key: str, color_hex: str) -> QProgressBar:
        row = QHBoxLayout()
        row.setSpacing(12)
        lbl = self._bind_text(QLabel(), title_key)
        lbl.setFixedWidth(72)
        lbl.setStyleSheet("color: #a1a1a6; font-size: 12px;")
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(0)
        bar.setTextVisible(False)
        bar.setFixedHeight(8)
        bar.setStyleSheet(
            "QProgressBar { border: none; border-radius: 4px; background-color: #232325; }"
            f"QProgressBar::chunk {{ background-color: {color_hex}; border-radius: 4px; }}"
        )
        row.addWidget(lbl)
        row.addWidget(bar, 1)
        parent_layout.addLayout(row)
        return bar

    def _build_settings_page(self) -> QWidget:
        page, layout = self._make_scroll_page("page_settings")

        sys_card, sys_lay = self._make_card("conn_and_sys")

        lang_row = QHBoxLayout()
        lang_row.setSpacing(8)
        lang_lbl = self._bind_text(QLabel(), "language")
        lang_lbl.setFixedWidth(128)
        self.lang_combo = self._configure_combo(QComboBox())
        for code, label in LANGUAGES.items():
            self.lang_combo.addItem(label, code)
        lang_idx = self.lang_combo.findData(self._lang)
        if lang_idx >= 0:
            self.lang_combo.setCurrentIndex(lang_idx)
        self.lang_combo.currentIndexChanged.connect(self._on_language_changed)
        lang_row.addWidget(lang_lbl)
        lang_row.addWidget(self.lang_combo, 1)
        sys_lay.addLayout(lang_row)

        proto_row = QHBoxLayout()
        proto_row.setSpacing(8)
        proto_lbl = self._bind_text(QLabel(), "strip_protocol")
        proto_lbl.setFixedWidth(128)
        self.protocol_combo = self._configure_combo(QComboBox())
        self._populate_protocol_combo(initial_key=str(self.cfg.get("protocol", "auto")))
        self.protocol_combo.currentIndexChanged.connect(self._on_protocol_combo_changed)
        proto_row.addWidget(proto_lbl)
        proto_row.addWidget(self.protocol_combo, 1)
        sys_lay.addLayout(proto_row)

        ord_row = QHBoxLayout()
        ord_row.setSpacing(8)
        ord_lbl = self._bind_text(QLabel(), "color_order")
        ord_lbl.setFixedWidth(128)
        self.color_order_combo = self._configure_combo(QComboBox())
        self._populate_color_order_combo(initial_key=str(self.cfg.get("color_order", "RGB")).upper())
        self.color_order_combo.currentIndexChanged.connect(self._on_color_order_changed)
        ord_row.addWidget(ord_lbl)
        ord_row.addWidget(self.color_order_combo, 1)
        for ch_label, ch_rgb, tip_key in (
            ("R", (255, 0, 0), "test_red_tip"),
            ("G", (0, 255, 0), "test_green_tip"),
            ("B", (0, 0, 255), "test_blue_tip"),
        ):
            tbtn = QPushButton(ch_label)
            self._bind_tooltip(tbtn, tip_key)
            tbtn.setFixedSize(30, 32)
            tbtn.setStyleSheet(
                "QPushButton { padding: 0; font-family: 'Consolas', monospace; font-size: 12px; font-weight: 600; }"
            )
            tbtn.clicked.connect(lambda _=False, c=ch_rgb: self._apply_manual_color(*c))
            ord_row.addWidget(tbtn)
        sys_lay.addLayout(ord_row)

        pv_row = QHBoxLayout()
        pv_row.setSpacing(8)
        pv_lbl = self._bind_text(QLabel(), "power_cmd")
        pv_lbl.setFixedWidth(128)
        self.power_variant_combo = self._configure_combo(QComboBox())
        self._populate_power_variant_combo(initial_key=str(self.cfg.get("power_variant", "standard")))
        self.power_variant_combo.currentIndexChanged.connect(self._save_settings)
        pv_row.addWidget(pv_lbl)
        pv_row.addWidget(self.power_variant_combo, 1)
        sys_lay.addLayout(pv_row)

        self.chk_auto_connect = self._bind_text(QCheckBox(), "chk_auto_connect")
        self.chk_auto_connect.setChecked(bool(self.cfg.get("auto_connect", True)))
        self.chk_auto_connect.stateChanged.connect(self._save_settings)
        sys_lay.addWidget(self.chk_auto_connect)

        self.chk_tray = self._bind_text(QCheckBox(), "chk_tray")
        self.chk_tray.setChecked(bool(self.cfg.get("minimize_to_tray", True)))
        self.chk_tray.stateChanged.connect(self._save_settings)
        sys_lay.addWidget(self.chk_tray)

        self.chk_autostart = self._bind_text(QCheckBox(), "chk_autostart")
        self.chk_autostart.setChecked(get_autostart())
        self.chk_autostart.stateChanged.connect(self._on_autostart_toggled)
        sys_lay.addWidget(self.chk_autostart)

        self.chk_updates = self._bind_text(QCheckBox(), "chk_updates")
        self.chk_updates.setChecked(bool(self.cfg.get("check_updates", True)))
        self.chk_updates.stateChanged.connect(self._save_settings)
        sys_lay.addWidget(self.chk_updates)
        layout.addWidget(sys_card)

        upd_card, upd_lay = self._make_card("updates_card")
        upd_row = QHBoxLayout()
        upd_row.setSpacing(10)
        self.update_status_label = QLabel(self._t("current_version", version=__version__))
        self.update_status_label.setObjectName("monoMeta")
        self.update_status_label.setWordWrap(True)
        upd_row.addWidget(self.update_status_label, 1)
        self.check_update_btn = self._bind_text(QPushButton(), "btn_check")
        self.check_update_btn.clicked.connect(self._on_check_updates_clicked)
        upd_row.addWidget(self.check_update_btn)
        upd_lay.addLayout(upd_row)
        layout.addWidget(upd_card)

        hk_card, hk_lay = self._make_card("hotkeys_card")
        shortcuts = [
            (["Ctrl", "Alt", "L"], "hk_power"),
            (["Ctrl", "Alt", "A"], "hk_ambilight"),
            (["Ctrl", "Alt", "M"], "hk_audio"),
        ]
        for keys, desc_key in shortcuts:
            row = QHBoxLayout()
            row.setSpacing(6)
            caps_wrap = QWidget()
            caps_wrap.setFixedWidth(132)
            caps_lay = QHBoxLayout(caps_wrap)
            caps_lay.setContentsMargins(0, 0, 0, 0)
            caps_lay.setSpacing(4)
            for k in keys:
                cap = QLabel(k)
                cap.setObjectName("keycap")
                caps_lay.addWidget(cap)
            caps_lay.addStretch(1)
            row.addWidget(caps_wrap)
            desc_lbl = self._bind_text(QLabel(), desc_key)
            desc_lbl.setStyleSheet("color: #a1a1a6;")
            desc_lbl.setWordWrap(True)
            row.addWidget(desc_lbl, 1)
            hk_lay.addLayout(row)
        layout.addWidget(hk_card)

        note = self._bind_text(QLabel(), "ble_note")
        note.setObjectName("mutedNote")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)

        return page

    # ------------------------------------------------------------------ Helpers
    def _on_language_changed(self) -> None:
        code = str(self.lang_combo.currentData() or "ru").lower()
        self._lang = "en" if code == "en" else "ru"
        self.cfg["language"] = self._lang
        save_config(self.cfg)
        self._retranslate_ui()

    def _retranslate_ui(self) -> None:
        self.brand_sub.setText(self._t("brand_sub", version=__version__))
        for btn, _icon_name, text_key in self._nav_buttons:
            btn.setText(f"  {self._t(text_key)}")
        for widget, key in self._tr_text_bindings:
            widget.setText(self._t(key))
        for widget, key in self._tr_tooltip_bindings:
            widget.setToolTip(self._t(key))

        self.power_btn.setText(self._t("power_on" if self._power_on else "power_off"))
        self.ambilight_btn.setText(self._t("stop_ambilight" if self._ambilight_worker is not None else "start_ambilight"))
        self.audio_btn.setText(self._t("stop_audio" if self._audio_worker is not None else "start_audio"))

        self._populate_monitors(preserve_selection=True)
        self._populate_zone_combo()
        self._populate_audio_devices(refresh_devices=False)
        self._populate_audio_mode_combo()
        self._populate_protocol_combo()
        self._populate_color_order_combo()
        self._populate_power_variant_combo()
        self._rebuild_effects_grid(self.ble.active_protocol)
        self._refresh_ble_status_texts()
        self._refresh_update_texts()
        self._refresh_led_bar()

    def _current_mode_display(self) -> str:
        if not self._power_on:
            return self._t("mode_off")
        if self._active_mode_key == "effect" and self._active_effect_id is not None:
            for name, mode_id in get_localized_effects(self.ble.active_protocol, self._lang):
                if mode_id == self._active_effect_id:
                    return name
        return self._t(f"mode_{self._active_mode_key}")

    def _refresh_led_bar(self) -> None:
        br = self.slider_brightness.value() if hasattr(self, "slider_brightness") else int(self.cfg.get("brightness", 100))
        self.led_bar.set_state(self._current_rgb, br, self._power_on)
        r, g, b = self._current_rgb
        mode_txt = self._current_mode_display()
        self.led_meta_label.setText(f"#{r:02X}{g:02X}{b:02X}  ·  {br}%  ·  {mode_txt}")

    def _populate_monitors(self, preserve_selection: bool = True) -> None:
        prev = self.monitor_combo.currentData() if (preserve_selection and self.monitor_combo.count() > 0) else None
        self.monitor_combo.blockSignals(True)
        self.monitor_combo.clear()
        try:
            for m in list_monitors():
                label = self._t("monitor_fmt", index=m["index"], width=m["width"], height=m["height"])
                self.monitor_combo.addItem(label, m["index"])
        except Exception:
            self.monitor_combo.addItem(self._t("monitor_fallback"), 1)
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

        self.audio_device_combo.blockSignals(True)
        self.audio_device_combo.clear()

        # 1. Per-window / per-app capture sources (Windows WASAPI Process Loopback)
        if has_process_capture():
            for win_info in list_audio_windows():
                self.audio_device_combo.addItem(
                    self._t("source_window_prefix", label=win_info["label"]),
                    {"kind": "pid", "pid": win_info["pid"], "exe": win_info["exe"]},
                )

        # 2. System-wide fallback devices
        self.audio_device_combo.addItem(
            self._t("source_system_default"),
            {"kind": "device", "index": None},
        )
        for dev in self._cached_loopback_devices:
            self.audio_device_combo.addItem(
                self._t("source_system_prefix", name=dev["name"]),
                {"kind": "device", "index": dev["index"]},
            )

        # Restore previous selection (or saved config on initial load)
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

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(self._icon, self)
        self.tray.setToolTip("LotusLamp X")
        menu = QMenu()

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

        act_quit = self._bind_text(QAction(self), "tray_quit")
        act_quit.triggered.connect(self._quit_app)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def _restore_saved_device(self) -> None:
        addr = self.cfg.get("device_address", "")
        name = self.cfg.get("device_name", "")
        if addr:
            label = name if name else addr
            self.device_combo.addItem(label, {"address": addr, "name": label})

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
            label = f"{dev['name']} ({dev['address'][-5:]})" if dev["name"] != dev["address"] else dev["address"]
            self.device_combo.addItem(label, dev)
            if dev["address"] == saved_addr:
                selected_idx = idx

        if devices:
            self.device_combo.setCurrentIndex(selected_idx)
        else:
            self._restore_saved_device()

    def _on_connect_clicked(self) -> None:
        if self._connected:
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
        save_config(self.cfg)
        self.ble.connect(addr, name)

    def _refresh_ble_status_texts(self) -> None:
        self.status_label.setText(translate_ble_message(self._last_ble_message, self._lang))
        if self._connected:
            self.connect_btn.setText(self._t("btn_disconnect"))
        elif self._ble_busy:
            self.connect_btn.setText(self._t("btn_connecting"))
        else:
            self.connect_btn.setText(self._t("btn_connect"))

    def _on_ble_status(self, connected: bool, message: str) -> None:
        self._connected = connected
        self._last_ble_message = message
        lower = message.lower()
        is_busy = (
            (not connected)
            and ("подключени" in lower or "переподключени" in lower or "сканирование" in lower)
            and ("не удалось" not in lower)
            and ("ошибка" not in lower)
        )
        self._ble_busy = is_busy
        if connected:
            self.status_dot.set_color("#4cc38a")
            self.status_label.setToolTip("")
            self.connect_btn.setEnabled(True)
            self.connect_btn.setObjectName("dangerBtn")
        elif is_busy:
            self.status_dot.set_color("#d99b26")
            self.connect_btn.setEnabled(False)
            self.connect_btn.setObjectName("primaryBtn")
        else:
            is_err = "ошибка" in lower or "не удалось" in lower or "несовместим" in lower
            self.status_dot.set_color("#e5484d" if is_err else "#7c7c82")
            self.connect_btn.setEnabled(True)
            self.connect_btn.setObjectName("primaryBtn")
        self._refresh_ble_status_texts()
        self.connect_btn.style().unpolish(self.connect_btn)
        self.connect_btn.style().polish(self.connect_btn)

    def _on_error(self, message: str) -> None:
        self.scan_btn.setEnabled(True)
        self.connect_btn.setEnabled(True)
        self._ble_busy = False
        self._last_ble_message = message.splitlines()[0] if message else ""
        translated_full = translate_ble_message(message, self._lang)
        self.status_label.setToolTip(translated_full)
        self.status_label.setText(translate_ble_message(self._last_ble_message, self._lang))

    # ------------------------------------------------------------------ Strip controls
    def _toggle_power(self) -> None:
        self._power_on = not self._power_on
        variant = self.power_variant_combo.currentData() or "standard"
        self.ble.set_power(self._power_on, variant=variant)
        if self._power_on:
            self.power_btn.setText(self._t("power_on"))
            self.power_btn.setIcon(make_nav_icon("power", "#ededed", 14))
        else:
            self._stop_ambilight()
            self._stop_audio()
            self.power_btn.setText(self._t("power_off"))
            self.power_btn.setIcon(make_nav_icon("power", "#7c7c82", 14))
        self._refresh_led_bar()

    def _clear_effect_selection(self) -> None:
        self._active_effect_id = None
        for b, _mode_id in self._effect_buttons:
            b.setChecked(False)

    def _apply_manual_color(self, r: int, g: int, b: int) -> None:
        self._stop_ambilight()
        self._stop_audio()
        self._clear_effect_selection()
        self._power_on = True
        self.power_btn.setText(self._t("power_on"))
        self.power_btn.setIcon(make_nav_icon("power", "#ededed", 14))
        self._active_mode_key = "color"
        self._current_rgb = (r, g, b)
        self._updating_sliders = True
        self.slider_r.setValue(r)
        self.slider_g.setValue(g)
        self.slider_b.setValue(b)
        self._updating_sliders = False
        self._style_swatches(self._current_rgb)
        self._refresh_led_bar()
        self.ble.set_color(r, g, b, force=True)
        self.cfg["last_color"] = [r, g, b]
        save_config(self.cfg)

    def _on_rgb_slider(self) -> None:
        if self._updating_sliders:
            return
        self._stop_ambilight()
        self._stop_audio()
        self._clear_effect_selection()
        self._active_mode_key = "color"
        r = self.slider_r.value()
        g = self.slider_g.value()
        b = self.slider_b.value()
        self._current_rgb = (r, g, b)
        self._style_swatches(self._current_rgb)
        self._refresh_led_bar()
        self.ble.set_color(r, g, b)
        self.cfg["last_color"] = [r, g, b]
        save_config(self.cfg)

    def _open_color_dialog(self) -> None:
        initial = QColor(self.slider_r.value(), self.slider_g.value(), self.slider_b.value())
        color = QColorDialog.getColor(initial, self, self._t("color_dialog_title"))
        if color.isValid():
            self._apply_manual_color(color.red(), color.green(), color.blue())

    def _on_brightness_changed(self) -> None:
        val = self.slider_brightness.value()
        self.ble.set_brightness(val)
        self.cfg["brightness"] = val
        save_config(self.cfg)
        self._refresh_led_bar()

    def _apply_effect(self, mode_id: int, clicked_btn: QPushButton) -> None:
        self._stop_ambilight()
        self._stop_audio()
        for b, _mid in self._effect_buttons:
            b.setChecked(b is clicked_btn)
        self._active_mode_key = "effect"
        self._active_effect_id = mode_id
        self._refresh_led_bar()
        self.ble.set_effect(mode_id)

    def _on_speed_changed(self) -> None:
        self.ble.set_speed(self.slider_speed.value())

    # ------------------------------------------------------------------ Ambilight
    def _toggle_ambilight(self) -> None:
        if self._ambilight_worker is not None:
            self._stop_ambilight()
        else:
            self._start_ambilight()

    def _start_ambilight(self) -> None:
        self._stop_audio()
        self._clear_effect_selection()
        self._power_on = True
        self.power_btn.setText(self._t("power_on"))
        self.power_btn.setIcon(make_nav_icon("power", "#ededed", 14))
        self._active_mode_key = "ambilight"

        mon_idx = self.monitor_combo.currentData() or 1
        zone = self.zone_combo.currentData() or "edges"
        fps = self.slider_fps.value()
        smoothing = self.slider_smooth.value() / 100.0
        saturation = self.slider_sat.value() / 100.0
        brightness = self.slider_amb_br.value() / 100.0
        min_brightness = self.slider_amb_min.value() / 100.0

        self._ambilight_worker = AmbilightWorker(
            on_color=lambda r, g, b: self.sig_ambilight_color.emit(r, g, b),
            on_error=lambda e: self.sig_error.emit(e),
            monitor_index=mon_idx,
            zone=zone,
            fps=fps,
            smoothing=smoothing,
            saturation=saturation,
            brightness=brightness,
            min_brightness=min_brightness,
        )
        self._ambilight_worker.start()
        self.ambilight_btn.setText(self._t("stop_ambilight"))
        self.ambilight_btn.setObjectName("dangerBtn")
        self.ambilight_btn.style().unpolish(self.ambilight_btn)
        self.ambilight_btn.style().polish(self.ambilight_btn)
        self._refresh_led_bar()

    def _stop_ambilight(self) -> None:
        if self._ambilight_worker is not None:
            self._ambilight_worker.stop()
            self._ambilight_worker = None
            self.ambilight_btn.setText(self._t("start_ambilight"))
            self.ambilight_btn.setObjectName("primaryBtn")
            self.ambilight_btn.style().unpolish(self.ambilight_btn)
            self.ambilight_btn.style().polish(self.ambilight_btn)
            if self._active_mode_key == "ambilight":
                self._active_mode_key = "color"
                self._refresh_led_bar()

    def _on_ambilight_color(self, r: int, g: int, b: int) -> None:
        self._current_rgb = (r, g, b)
        self._refresh_led_bar()
        self.ble.set_color(r, g, b)

    def _on_ambilight_params_changed(self) -> None:
        mon_idx = self.monitor_combo.currentData() or 1
        zone = self.zone_combo.currentData() or "edges"
        fps = self.slider_fps.value()
        smoothing = self.slider_smooth.value() / 100.0
        saturation = self.slider_sat.value() / 100.0
        brightness = self.slider_amb_br.value() / 100.0
        min_brightness = self.slider_amb_min.value() / 100.0
        if self._ambilight_worker is not None:
            self._ambilight_worker.update_settings(
                monitor_index=mon_idx,
                zone=zone,
                fps=fps,
                smoothing=smoothing,
                saturation=saturation,
                brightness=brightness,
                min_brightness=min_brightness,
            )
        self.cfg["ambilight"] = {
            "monitor": mon_idx,
            "zone": zone,
            "fps": fps,
            "smoothing": smoothing,
            "saturation": saturation,
            "brightness": brightness,
            "min_brightness": min_brightness,
        }
        save_config(self.cfg)

    # ------------------------------------------------------------------ Audio sync
    def _toggle_audio(self) -> None:
        if self._audio_worker is not None:
            self._stop_audio()
        else:
            self._start_audio()

    def _start_audio(self) -> None:
        self._stop_ambilight()
        self._clear_effect_selection()
        self._power_on = True
        self.power_btn.setText(self._t("power_on"))
        self.power_btn.setIcon(make_nav_icon("power", "#ededed", 14))
        self._active_mode_key = "music"

        mode = self.audio_mode_combo.currentData() or "kick_flash"
        sens = self.slider_sens.value() / 100.0
        react = self.slider_react.value() / 100.0
        aud_br = self.slider_aud_br.value() / 100.0
        fixed_br = self.chk_aud_fixed_br.isChecked()
        src = self.audio_device_combo.currentData()
        target_pid = src.get("pid") if isinstance(src, dict) and src.get("kind") == "pid" else None
        dev_idx = src.get("index") if isinstance(src, dict) and src.get("kind") == "device" else None

        self._audio_worker = AudioSyncWorker(
            on_color=lambda r, g, b: self.sig_audio_color.emit(r, g, b),
            on_level=lambda lvl: self.sig_audio_level.emit(lvl),
            on_bands=lambda b, m, t, beat: self.sig_audio_bands.emit(b, m, t, beat),
            on_error=lambda e: self.sig_error.emit(e),
            mode=mode,
            sensitivity=sens,
            reactivity=react,
            brightness=aud_br,
            fixed_brightness=fixed_br,
            device_index=dev_idx,
            target_pid=target_pid,
        )
        self._audio_worker.start()
        self.audio_btn.setText(self._t("stop_audio"))
        self.audio_btn.setObjectName("dangerBtn")
        self.audio_btn.style().unpolish(self.audio_btn)
        self.audio_btn.style().polish(self.audio_btn)
        self._refresh_led_bar()

    def _stop_audio(self) -> None:
        if self._audio_worker is not None:
            self._audio_worker.stop()
            self._audio_worker = None
            self.bar_bass.setValue(0)
            self.bar_mid.setValue(0)
            self.bar_treble.setValue(0)
            self.beat_dot.set_color("#2e2e33")
            self.audio_btn.setText(self._t("start_audio"))
            self.audio_btn.setObjectName("primaryBtn")
            self.audio_btn.style().unpolish(self.audio_btn)
            self.audio_btn.style().polish(self.audio_btn)
            if self._active_mode_key == "music":
                self._active_mode_key = "color"
                self._refresh_led_bar()

    def _on_audio_color(self, r: int, g: int, b: int) -> None:
        self._current_rgb = (r, g, b)
        self._refresh_led_bar()
        self.ble.set_color(r, g, b)

    def _on_audio_level(self, _level: float) -> None:
        pass

    def _on_audio_bands(self, bass: float, mid: float, treble: float, is_beat: bool) -> None:
        self.bar_bass.setValue(int(max(0.0, min(1.0, bass)) * 100))
        self.bar_mid.setValue(int(max(0.0, min(1.0, mid)) * 100))
        self.bar_treble.setValue(int(max(0.0, min(1.0, treble)) * 100))
        self.beat_dot.set_color("#e5484d" if is_beat else "#2e2e33")

    def _on_audio_device_changed(self) -> None:
        self._on_audio_params_changed()
        if self._audio_worker is not None:
            self._stop_audio()
            self._start_audio()

    def _on_audio_params_changed(self) -> None:
        mode = self.audio_mode_combo.currentData() or "kick_flash"
        sens = self.slider_sens.value() / 100.0
        react = self.slider_react.value() / 100.0
        aud_br = self.slider_aud_br.value() / 100.0
        fixed_br = self.chk_aud_fixed_br.isChecked()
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
                fixed_brightness=fixed_br,
            )
        self.cfg["audio"] = {
            "mode": mode,
            "sensitivity": sens,
            "reactivity": react,
            "brightness": aud_br,
            "fixed_brightness": fixed_br,
            "source_kind": source_kind,
            "target_exe": target_exe,
            "device_index": dev_idx,
        }
        save_config(self.cfg)

    # ------------------------------------------------------------------ Settings & lifecycle
    def _on_protocol_combo_changed(self) -> None:
        mode = self.protocol_combo.currentData() or "auto"
        self.cfg["protocol"] = mode
        save_config(self.cfg)
        self.ble.set_protocol_mode(mode)

    def _on_color_order_changed(self) -> None:
        order = self.color_order_combo.currentData() or "RGB"
        self.cfg["color_order"] = order
        save_config(self.cfg)
        self.ble.set_color_order(order)
        if self._power_on:
            self.ble.set_color(*self._current_rgb, force=True)

    def _save_settings(self) -> None:
        self.cfg["protocol"] = self.protocol_combo.currentData() or "auto"
        self.cfg["color_order"] = self.color_order_combo.currentData() or "RGB"
        self.cfg["power_variant"] = self.power_variant_combo.currentData() or "standard"
        self.cfg["auto_connect"] = self.chk_auto_connect.isChecked()
        self.cfg["minimize_to_tray"] = self.chk_tray.isChecked()
        self.cfg["check_updates"] = self.chk_updates.isChecked()
        save_config(self.cfg)

    def _refresh_update_texts(self) -> None:
        kind, payload = self._update_state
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
        elif kind == "up_to_date":
            self.update_status_label.setText(self._t("update_up_to_date", version=__version__))
        elif kind == "download_msg":
            self.update_status_label.setText(translate_ble_message(payload, self._lang))
        else:
            self.update_status_label.setText(self._t("current_version", version=__version__))
        self.update_install_btn.setText(self._t("btn_downloading" if self._update_downloading else "btn_update"))

    def _on_check_updates_clicked(self) -> None:
        self._manual_update_check = True
        self.check_update_btn.setEnabled(False)
        self._update_state = ("checking", "")
        self._refresh_update_texts()
        check_for_updates_async(lambda info, err: self.sig_update_result.emit(info, err))

    def _on_update_result(self, info: UpdateInfo | None, err: str | None) -> None:
        self.check_update_btn.setEnabled(True)
        if err:
            if self._manual_update_check:
                self._update_state = ("error", str(err))
                self._refresh_update_texts()
            return
        if info is not None:
            self._pending_update = info
            self._update_state = ("available", info.latest_version)
            self._refresh_update_texts()
            self.update_banner.show()
        else:
            self._update_state = ("up_to_date", "")
            self._refresh_update_texts()

    def _on_install_update_clicked(self) -> None:
        if self._pending_update is None:
            return
        self._update_downloading = True
        self.update_install_btn.setEnabled(False)
        self._refresh_update_texts()
        download_and_launch_update(
            self._pending_update,
            on_done=lambda ok, msg: self.sig_update_download.emit(ok, msg),
        )

    def _on_update_download_done(self, ok: bool, message: str) -> None:
        self._update_downloading = False
        self.update_install_btn.setEnabled(True)
        self._update_state = ("download_msg", message)
        self._refresh_update_texts()
        if ok and self._pending_update and self._pending_update.installer_url:
            self._quit_app()

    def _on_autostart_toggled(self) -> None:
        ok = set_autostart(self.chk_autostart.isChecked())
        if not ok:
            self.chk_autostart.blockSignals(True)
            self.chk_autostart.setChecked(get_autostart())
            self.chk_autostart.blockSignals(False)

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
            event.ignore()
            self.hide()
            self.tray.showMessage(
                "LotusLamp X",
                self._t("tray_minimized_msg"),
                QSystemTrayIcon.MessageIcon.Information,
                2000,
            )
            return
        self._cleanup()
        event.accept()
