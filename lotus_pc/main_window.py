from __future__ import annotations

import colorsys

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QStackedWidget,
    QStyle,
    QStyleOptionButton,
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
from .color_studio import (
    HexSwatchPreview,
    HSVColorPad,
    HueStrip,
    KelvinBar,
    UserPresetChip,
    kelvin_to_rgb,
)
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
    border-right: 1px solid #242428;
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
    color: #8a8a91;
    font-size: 12px;
}
QLabel#sidebarSection {
    color: #8a8a91;
    font-size: 12px;
    font-weight: 500;
}
#sidebar QPushButton {
    padding: 0 12px;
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
    border: 1px solid #2e2e34;
}
QPushButton#navBtn:focus {
    border: 1px solid #6c6c75;
}

/* Cards & headers */
QFrame#card {
    background-color: #19191b;
    border: 1px solid #26262a;
    border-radius: 12px;
}
QLabel#pageTitle {
    color: #ededed;
    font-size: 20px;
    font-weight: 500;
}
QLabel#cardTitle {
    color: #a1a1a6;
    font-size: 12px;
    font-weight: 500;
}
QLabel#secondaryText {
    color: #a1a1a6;
    font-size: 13px;
}
QLabel#mutedNote {
    color: #8a8a91;
    font-size: 12px;
}
QLabel#monoValue {
    color: #a1a1a6;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 12px;
}
QLabel#monoMeta {
    color: #a1a1a6;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 12px;
}
QLabel#keycap {
    background-color: #232325;
    color: #ededed;
    border: 1px solid #34343a;
    border-bottom: 2px solid #2c2c32;
    border-radius: 6px;
    padding: 2px 8px;
    font-family: "Cascadia Mono", "Consolas", monospace;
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
    border: 1px solid #303036;
    border-radius: 8px;
    padding: 0 12px;
    min-height: 32px;
    font-size: 13px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #2c2c30;
    border-color: #3f3f47;
}
QPushButton:pressed {
    background-color: #1d1d20;
}
QPushButton:focus {
    border-color: #6c6c75;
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
QPushButton#primaryBtn:focus {
    border: 1px solid #8a8a91;
}
QPushButton#primaryBtn:disabled {
    background-color: #2b2b2f;
    color: #8a8a91;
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
QPushButton#dangerBtn:focus {
    border-color: #f08a8e;
}
QPushButton#powerBtn {
    border-radius: 8px;
    padding: 0 12px;
    min-height: 32px;
    font-size: 13px;
    font-weight: 500;
}
QPushButton#powerBtn[powerOn="true"] {
    background-color: #232325;
    color: #ededed;
    border: 1px solid #3a3a42;
}
QPushButton#powerBtn[powerOn="true"]:hover {
    background-color: #2c2c30;
    border-color: #484852;
}
QPushButton#powerBtn[powerOn="false"] {
    background-color: #19191b;
    color: #8a8a91;
    border: 1px solid #28282d;
}
QPushButton#powerBtn[powerOn="false"]:hover {
    background-color: #232325;
    color: #ededed;
    border-color: #383840;
}
QPushButton#effectBtn {
    background-color: #202023;
    color: #d4d4d8;
    border: 1px solid #2a2a30;
    border-radius: 8px;
    padding: 0 12px;
    min-height: 36px;
    font-size: 12px;
    font-weight: 400;
}
QPushButton#effectBtn:hover {
    background-color: #28282c;
    color: #ededed;
    border-color: #3a3a42;
}
QPushButton#effectBtn:checked {
    background-color: #2a2a2f;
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
QPushButton#miniBtn {
    background-color: #232325;
    color: #a1a1a6;
    border: 1px solid #303036;
    border-radius: 6px;
    padding: 0 8px;
    min-height: 24px;
    max-height: 24px;
    font-size: 12px;
    font-weight: 500;
}
QPushButton#miniBtn:hover {
    background-color: #2c2c30;
    color: #ededed;
    border-color: #42424a;
}
QPushButton#miniBtn:disabled {
    background-color: #1c1c1e;
    color: #636369;
    border-color: #26262a;
}
QFrame#presetChip {
    background-color: #202023;
    border: 1px solid #2c2c32;
    border-radius: 8px;
}
QFrame#presetChip:hover {
    background-color: #26262b;
    border-color: #3c3c44;
}
QFrame#presetChip[active="true"] {
    background-color: #28282d;
    border: 1px solid #ededed;
}
QPushButton#presetRemoveBtn {
    background-color: transparent;
    color: #8a8a91;
    border: none;
    border-radius: 4px;
    padding: 0;
    min-width: 20px;
    max-width: 20px;
    min-height: 20px;
    max-height: 20px;
    font-size: 14px;
    font-weight: 400;
}
QPushButton#presetRemoveBtn:hover {
    background-color: #323238;
    color: #ededed;
}

/* Inputs */
QLineEdit {
    background-color: #232325;
    color: #ededed;
    border: 1px solid #303036;
    border-radius: 8px;
    padding: 0 10px;
    min-height: 32px;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 13px;
    selection-background-color: #3a3a44;
}
QLineEdit:hover {
    border-color: #42424a;
}
QLineEdit:focus {
    border-color: #6c6c75;
}
QComboBox {
    background-color: #232325;
    color: #ededed;
    border: 1px solid #303036;
    border-radius: 8px;
    padding: 0 28px 0 12px;
    min-height: 32px;
    font-size: 13px;
}
QComboBox:hover {
    border-color: #42424a;
}
QComboBox:focus {
    border-color: #6c6c75;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 28px;
    border: none;
    background: transparent;
}
QComboBox::down-arrow {
    width: 0px;
    height: 0px;
    border: none;
}
QComboBox QAbstractItemView {
    background-color: #1c1c1f;
    color: #ededed;
    border: 1px solid #303036;
    border-radius: 8px;
    selection-background-color: #2c2c32;
    selection-color: #ffffff;
    padding: 4px;
    outline: none;
}

/* Sliders */
QSlider {
    border: none;
}
QSlider::groove:horizontal {
    height: 4px;
    background: #2b2b30;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: #8a8a91;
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
QSlider::handle:horizontal:pressed {
    background: #ffffff;
    border: 2px solid #8a8a91;
}

/* Checkboxes */
QCheckBox {
    spacing: 8px;
    color: #ededed;
    font-size: 13px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #3a3a42;
    background-color: #232325;
}
QCheckBox::indicator:hover {
    border-color: #5a5a64;
}
QCheckBox:focus::indicator {
    border-color: #8a8a91;
}
QCheckBox::indicator:checked {
    background-color: #ededed;
    border: 1px solid #ededed;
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
    background: #2e2e34;
    border-radius: 3px;
    min-height: 24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

/* Tray & Context Menu */
QMenu {
    background-color: #19191b;
    color: #ededed;
    border: 1px solid #2e2e34;
    border-radius: 8px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 16px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #26262b;
    color: #ededed;
}
QMenu::separator {
    height: 1px;
    background: #26262a;
    margin: 4px 8px;
}
"""


class StudioComboBox(QComboBox):
    """QComboBox with a crisp 1.5px antialiased vector chevron instead of Qt's border box."""

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor("#ededed") if (self.underMouse() or self.hasFocus()) else QColor("#8a8a91")
        pen = QPen(color, 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        cx = self.width() - 14.0
        cy = self.height() * 0.5 + 0.5
        path = QPainterPath()
        path.moveTo(cx - 3.5, cy - 1.8)
        path.lineTo(cx, cy + 1.8)
        path.lineTo(cx + 3.5, cy - 1.8)
        p.drawPath(path)
        p.end()


class RefreshableComboBox(StudioComboBox):
    """StudioComboBox that refreshes its dynamic entries right before opening the popup."""

    before_popup = Signal()

    def showPopup(self) -> None:  # noqa: N802
        self.before_popup.emit()
        super().showPopup()


class StudioCheckBox(QCheckBox):
    """QCheckBox with a crisp vector checkmark painted inside the checked indicator."""

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if not self.isChecked():
            return
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        ind = self.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, opt, self)
        if not ind.isValid():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#141415"), 1.75)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        x = float(ind.x())
        y = float(ind.y())
        w = float(ind.width())
        h = float(ind.height())
        path = QPainterPath()
        path.moveTo(x + w * 0.24, y + h * 0.52)
        path.lineTo(x + w * 0.43, y + h * 0.72)
        path.lineTo(x + w * 0.76, y + h * 0.30)
        p.drawPath(path)
        p.end()


class StatusDot(QWidget):
    """Crisp painted indicator dot (8px default for status, 6px for channel cues)."""

    def __init__(
        self,
        color: str = "#8a8a91",
        dot_size: int = 8,
        box_size: int = 10,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._color = QColor(color)
        self._dot_size = float(dot_size)
        self.setFixedSize(box_size, box_size)

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._color)
        offset = (self.width() - self._dot_size) * 0.5
        p.drawEllipse(QRectF(offset, offset, self._dot_size, self._dot_size))
        p.end()


class ColorSwatchButton(QPushButton):
    """Hardware color preset chip with high-contrast double selection ring."""

    def __init__(self, rgb: tuple[int, int, int], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rgb = rgb
        self._selected = False
        self.setFixedHeight(28)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_selected(self, selected: bool) -> None:
        if self._selected != selected:
            self._selected = selected
            self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r, g, b = self._rgb
        fill = QColor(r, g, b)
        w = float(self.width())
        h = float(self.height())
        hovered = self.underMouse() or self.hasFocus()

        if self._selected or hovered:
            # Outer bright ring
            ring_color = QColor("#ededed") if self._selected else QColor("#a1a1a6")
            p.setPen(QPen(ring_color, 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 6.0, 6.0)
            # Dark separation gap so even Cool White (#FFFFFF) clearly reads as selected
            p.setPen(QPen(QColor("#141415"), 1.5))
            p.setBrush(fill)
            p.drawRoundedRect(QRectF(3.0, 3.0, w - 6.0, h - 6.0), 4.0, 4.0)
        else:
            p.setBrush(fill)
            luma = 0.299 * r + 0.587 * g + 0.114 * b
            border_color = QColor(0, 0, 0, 56) if luma > 200 else QColor(255, 255, 255, 28)
            p.setPen(QPen(border_color, 1.0))
            p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)

        p.end()


class RgbTestButton(QPushButton):
    """32x32 channel calibration button with a subtle bottom hardware color indicator."""

    def __init__(self, label: str, accent_hex: str, parent: QWidget | None = None) -> None:
        super().__init__(label, parent)
        self._accent = QColor(accent_hex)
        self.setFixedSize(32, 32)
        self.setStyleSheet(
            "QPushButton { padding: 0 0 3px 0; font-family: 'Cascadia Mono', 'Consolas', monospace; "
            "font-size: 12px; font-weight: 600; }"
        )

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._accent)
        bar_w = 12.0
        bar_x = (self.width() - bar_w) * 0.5
        p.drawRoundedRect(QRectF(bar_x, self.height() - 5.5, bar_w, 2.0), 1.0, 1.0)
        p.end()


class LedBarCanvas(QWidget):
    """Physical LED light bar inside an anodized dark aluminum channel with subtle diode pitch."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rgb = (255, 80, 0)
        self._brightness = 100
        self._power_on = True
        self.setFixedHeight(24)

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

        # Recessed anodized channel housing (8px outer radius)
        channel = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        p.setBrush(QColor("#0d0d0f"))
        p.setPen(QPen(QColor("#2a2a30"), 1.0))
        p.drawRoundedRect(channel, 8.0, 8.0)

        # Luminous LED diffuser bar inside the housing (4px inset -> 4px nested radius)
        bar = QRectF(4.0, 4.0, max(4.0, w - 8.0), h - 8.0)
        clip = QPainterPath()
        clip.addRoundedRect(bar, 4.0, 4.0)
        p.setClipPath(clip)

        cells = 24
        cell_w = bar.width() / cells

        p.setPen(Qt.PenStyle.NoPen)
        if not self._power_on or self._brightness == 0:
            p.setBrush(QColor("#1e1e22"))
            p.drawRect(bar)
            # Subtle unlit diode cell dividers
            p.setPen(QPen(QColor(255, 255, 255, 8), 1.0))
            for i in range(1, cells):
                x = bar.left() + i * cell_w
                p.drawLine(QPointF(x, bar.top() + 2.0), QPointF(x, bar.bottom() - 2.0))
        else:
            r, g, b = self._rgb
            scale = 0.22 + 0.78 * (self._brightness / 100.0)
            cr = int(min(255, r * scale))
            cg = int(min(255, g * scale))
            cb = int(min(255, b * scale))

            # Subtle diffuser vertical shading (pure brightness shift of same hue)
            base = QColor(cr, cg, cb)
            top = QColor(
                min(255, cr + 24),
                min(255, cg + 24),
                min(255, cb + 24),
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
            p.drawRect(bar)

            # Subtle frosted diode cell pitch (physical LED strip texture)
            p.setPen(QPen(QColor(0, 0, 0, 28), 1.0))
            for i in range(1, cells):
                x = bar.left() + i * cell_w
                p.drawLine(QPointF(x, bar.top()), QPointF(x, bar.bottom()))

            # Subtle center emitter highlights inside each frosted cell
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 22))
            dot_w = max(2.0, cell_w * 0.36)
            dot_h = max(3.0, bar.height() * 0.34)
            dot_y = bar.center().y() - dot_h * 0.5
            for i in range(cells):
                cx = bar.left() + (i + 0.5) * cell_w
                p.drawRoundedRect(QRectF(cx - dot_w * 0.5, dot_y, dot_w, dot_h), dot_h * 0.5, dot_h * 0.5)

            # Top specular glass edge
            p.setPen(QPen(QColor(255, 255, 255, 36), 1.0))
            p.drawLine(QPointF(bar.left(), bar.top() + 0.5), QPointF(bar.right(), bar.top() + 0.5))

        p.end()


class BandMeter(QWidget):
    """24-segment hardware VU level meter for audio frequency bands."""

    def __init__(
        self,
        color_hex: str = "#ededed",
        segments: int = 24,
        value_label: QLabel | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._color = QColor(color_hex)
        self._peak_color = QColor("#d99b26")
        self._off_color = QColor("#232326")
        self._segments = segments
        self._value = 0
        self._value_label = value_label
        self.setFixedHeight(12)

    def setValue(self, value: int) -> None:  # noqa: N802
        v = max(0, min(100, int(value)))
        if v != self._value:
            self._value = v
            if self._value_label is not None:
                self._value_label.setText(f"{v}%")
            self.update()
        elif self._value_label is not None and not self._value_label.text():
            self._value_label.setText(f"{v}%")

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)

        w = float(self.width())
        h = float(self.height())
        gap = 2.0
        seg_w = max(2.0, (w - gap * (self._segments - 1)) / self._segments)
        lit_count = int(round((self._value / 100.0) * self._segments))
        peak_start = int(self._segments * 0.85)
        y = (h - 10.0) * 0.5

        for i in range(self._segments):
            x = i * (seg_w + gap)
            if i < lit_count:
                p.setBrush(self._peak_color if i >= peak_start else self._color)
            else:
                p.setBrush(self._off_color)
            p.drawRoundedRect(QRectF(x, y, seg_w, 10.0), 2.0, 2.0)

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
        h0, s0, v0 = colorsys.rgb_to_hsv(
            self._current_rgb[0] / 255.0,
            self._current_rgb[1] / 255.0,
            self._current_rgb[2] / 255.0,
        )
        self._hue: float = h0 if s0 > 1e-4 else 0.05
        self._sat: float = s0
        self._val: float = v0
        self._kelvin: int = 4000
        self._max_user_presets: int = 12
        self._ambilight_worker: AmbilightWorker | None = None
        self._audio_worker: AudioSyncWorker | None = None
        self._cached_loopback_devices: list[dict] = []
        self._nav_buttons: list[tuple[QPushButton, str, str]] = []
        self._swatch_buttons: list[tuple[ColorSwatchButton, tuple[int, int, int], str]] = []
        self._user_preset_chips: list[UserPresetChip] = []
        self._effect_buttons: list[tuple[QPushButton, int]] = []
        self._tr_text_bindings: list[tuple[object, str]] = []
        self._tr_tooltip_bindings: list[tuple[QWidget, str]] = []

        self.setWindowTitle("LotusLamp X")
        self.setMinimumSize(980, 680)
        self.resize(1020, 710)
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
        sidebar.setFixedWidth(240)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        # Brand mark + wordmark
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

        # Persistent Live LED Strip Bar (the one bright moment)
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
        ub_lay.setContentsMargins(16, 12, 16, 12)
        ub_lay.setSpacing(12)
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

    def _sync_power_button(self) -> None:
        self.power_btn.setText(self._t("power_on" if self._power_on else "power_off"))
        self.power_btn.setIcon(make_nav_icon("power", "#ededed" if self._power_on else "#8a8a91", 16))
        self.power_btn.setProperty("powerOn", self._power_on)
        self.power_btn.style().unpolish(self.power_btn)
        self.power_btn.style().polish(self.power_btn)

    def _select_nav(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for idx, (btn, icon_name, _text_key) in enumerate(self._nav_buttons):
            active = idx == index
            btn.setChecked(active)
            btn.setIcon(make_nav_icon(icon_name, "#ededed" if active else "#8a8a91", 16))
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

    def _build_color_page(self) -> QWidget:
        page, layout = self._make_scroll_page("page_color")

        columns = QHBoxLayout()
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(16)

        # ---- Left Column: Interactive 2D HSV Pad + Hue + Kelvin + Quick Swatches
        left_col = QVBoxLayout()
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(12)

        studio_card, studio_lay = self._make_card()
        st_head = QHBoxLayout()
        st_head.setSpacing(8)
        st_title = self._bind_text(QLabel(), "color_studio")
        st_title.setObjectName("cardTitle")
        st_head.addWidget(st_title)
        st_head.addStretch(1)
        self.hsv_meta_label = QLabel("")
        self.hsv_meta_label.setObjectName("monoMeta")
        st_head.addWidget(self.hsv_meta_label)
        studio_lay.addLayout(st_head)

        self.color_pad = HSVColorPad()
        self.color_pad.sv_changed.connect(self._on_pad_sv_changed)
        studio_lay.addWidget(self.color_pad)

        self.hue_strip = HueStrip()
        self.hue_strip.hue_changed.connect(self._on_hue_changed)
        studio_lay.addWidget(self.hue_strip)

        k_sep = QFrame()
        k_sep.setObjectName("hairline")
        studio_lay.addWidget(k_sep)

        k_head = QHBoxLayout()
        k_head.setSpacing(8)
        k_title = self._bind_text(QLabel(), "white_temp")
        k_title.setObjectName("cardTitle")
        k_head.addWidget(k_title)
        k_head.addStretch(1)
        self.kelvin_meta_label = QLabel(f"{self._kelvin}K")
        self.kelvin_meta_label.setObjectName("monoMeta")
        k_head.addWidget(self.kelvin_meta_label)
        k_btns = QHBoxLayout()
        k_btns.setSpacing(4)
        for k_val, k_key in ((2700, "kelvin_2700"), (4000, "kelvin_4000"), (6500, "kelvin_6500")):
            k_btn = self._bind_text(QPushButton(), k_key)
            k_btn.setObjectName("miniBtn")
            k_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            k_btn.clicked.connect(lambda _=False, kv=k_val: self._apply_kelvin_preset(kv))
            k_btns.addWidget(k_btn)
        k_head.addLayout(k_btns)
        studio_lay.addLayout(k_head)

        self.kelvin_bar = KelvinBar()
        self.kelvin_bar.set_kelvin(self._kelvin)
        self.kelvin_bar.kelvin_changed.connect(self._on_kelvin_changed)
        studio_lay.addWidget(self.kelvin_bar)
        left_col.addWidget(studio_card)

        # Quick Swatches Card
        sw_card, sw_lay = self._make_card()
        sw_head = QHBoxLayout()
        sw_head.setSpacing(8)
        sw_title = self._bind_text(QLabel(), "quick_colors")
        sw_title.setObjectName("cardTitle")
        sw_head.addWidget(sw_title)
        sw_head.addStretch(1)

        pick_btn = self._bind_text(QPushButton(), "btn_palette")
        pick_btn.setObjectName("miniBtn")
        pick_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        pick_btn.clicked.connect(self._open_color_dialog)
        sw_head.addWidget(pick_btn)
        sw_lay.addLayout(sw_head)

        sw_grid = QGridLayout()
        sw_grid.setContentsMargins(0, 0, 0, 0)
        sw_grid.setHorizontalSpacing(8)
        sw_grid.setVerticalSpacing(8)
        for idx, (name_key, rgb) in enumerate(PRESET_COLORS):
            btn = ColorSwatchButton(rgb)
            self._bind_tooltip(btn, name_key)
            btn.clicked.connect(lambda _=False, c=rgb: self._apply_manual_color(*c))
            sw_grid.addWidget(btn, idx // 5, idx % 5)
            self._swatch_buttons.append((btn, rgb, name_key))
        sw_lay.addLayout(sw_grid)
        left_col.addWidget(sw_card)
        left_col.addStretch(1)

        # ---- Right Column: HEX + RGB Channels + Brightness + Saved User Presets
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(12)

        ch_card, ch_lay = self._make_card("channels_brightness")

        # HEX precision input row
        hex_row = QHBoxLayout()
        hex_row.setSpacing(8)
        r, g, b = self._current_rgb
        self.hex_preview = HexSwatchPreview(self._current_rgb)
        self.hex_input = QLineEdit(f"#{r:02X}{g:02X}{b:02X}")
        self.hex_input.setMaxLength(7)
        self.hex_input.editingFinished.connect(self._on_hex_committed)
        self.copy_hex_btn = QPushButton()
        self.copy_hex_btn.setObjectName("iconBtn")
        self.copy_hex_btn.setIcon(make_nav_icon("copy", "#a1a1a6", 16))
        self.copy_hex_btn.setIconSize(QSize(16, 16))
        self.copy_hex_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._bind_tooltip(self.copy_hex_btn, "copy_hex_tip")
        self.copy_hex_btn.clicked.connect(self._copy_hex)
        hex_row.addWidget(self.hex_preview)
        hex_row.addWidget(self.hex_input, 1)
        hex_row.addWidget(self.copy_hex_btn)
        ch_lay.addLayout(hex_row)

        hex_sep = QFrame()
        hex_sep.setObjectName("hairline")
        ch_lay.addWidget(hex_sep)

        self.slider_r, self.label_r = self._make_slider_row(
            ch_lay, "red", 0, 255, r, self._on_rgb_slider, label_width=92, dot_color="#e5484d"
        )
        self.slider_g, self.label_g = self._make_slider_row(
            ch_lay, "green", 0, 255, g, self._on_rgb_slider, label_width=92, dot_color="#4cc38a"
        )
        self.slider_b, self.label_b = self._make_slider_row(
            ch_lay, "blue", 0, 255, b, self._on_rgb_slider, label_width=92, dot_color="#4c8bf5"
        )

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
            label_width=92,
        )
        right_col.addWidget(ch_card)

        # Saved User Presets Card
        up_card, up_lay = self._make_card()
        up_head = QHBoxLayout()
        up_head.setSpacing(8)
        up_title = self._bind_text(QLabel(), "user_presets")
        up_title.setObjectName("cardTitle")
        up_head.addWidget(up_title)
        self.preset_count_label = QLabel(f"0/{self._max_user_presets}")
        self.preset_count_label.setObjectName("monoMeta")
        up_head.addWidget(self.preset_count_label)
        up_head.addStretch(1)

        self.save_preset_btn = self._bind_text(QPushButton(), "btn_save_preset")
        self.save_preset_btn.setObjectName("miniBtn")
        self.save_preset_btn.setIcon(make_nav_icon("plus", "#a1a1a6", 14))
        self.save_preset_btn.setIconSize(QSize(14, 14))
        self.save_preset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_preset_btn.clicked.connect(self._save_current_preset)
        up_head.addWidget(self.save_preset_btn)
        up_lay.addLayout(up_head)

        self.preset_empty_label = self._bind_text(QLabel(), "preset_empty_hint")
        self.preset_empty_label.setObjectName("mutedNote")
        self.preset_empty_label.setWordWrap(True)
        up_lay.addWidget(self.preset_empty_label)

        self.user_presets_grid = QGridLayout()
        self.user_presets_grid.setContentsMargins(0, 0, 0, 0)
        self.user_presets_grid.setHorizontalSpacing(8)
        self.user_presets_grid.setVerticalSpacing(8)
        up_lay.addLayout(self.user_presets_grid)
        right_col.addWidget(up_card)
        right_col.addStretch(1)

        columns.addLayout(left_col, 11)
        columns.addLayout(right_col, 9)
        layout.addLayout(columns)
        layout.addStretch(1)

        self._rebuild_user_presets()
        self._sync_color_controls(update_hsv_from_rgb=True)
        return page

    def _style_swatches(self, active_rgb: tuple[int, int, int]) -> None:
        for btn, rgb, _name_key in self._swatch_buttons:
            btn.set_selected(rgb == active_rgb)

    def _style_user_presets(self, active_rgb: tuple[int, int, int]) -> None:
        for chip in self._user_preset_chips:
            chip.set_selected(chip.rgb == active_rgb)

    def _get_user_presets(self) -> list[tuple[int, int, int]]:
        raw = self.cfg.get("user_presets", [])
        result: list[tuple[int, int, int]] = []
        if not isinstance(raw, list):
            return result
        for item in raw:
            rgb = item.get("rgb") if isinstance(item, dict) else item
            if isinstance(rgb, (list, tuple)) and len(rgb) == 3:
                try:
                    t = (
                        max(0, min(255, int(rgb[0]))),
                        max(0, min(255, int(rgb[1]))),
                        max(0, min(255, int(rgb[2]))),
                    )
                    if t not in result:
                        result.append(t)
                except (TypeError, ValueError):
                    continue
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
        for idx, rgb in enumerate(presets):
            chip = UserPresetChip(rgb, remove_tooltip=rm_tip)
            chip.set_selected(rgb == self._current_rgb)
            chip.selected.connect(self._apply_manual_color)
            chip.removed.connect(self._remove_user_preset)
            self.user_presets_grid.addWidget(chip, idx // 2, idx % 2)
            self._user_preset_chips.append(chip)

    def _save_current_preset(self) -> None:
        presets = self._get_user_presets()
        if self._current_rgb in presets or len(presets) >= self._max_user_presets:
            return
        presets.append(self._current_rgb)
        self.cfg["user_presets"] = [{"rgb": list(c)} for c in presets]
        save_config(self.cfg)
        self._rebuild_user_presets()

    def _remove_user_preset(self, r: int, g: int, b: int) -> None:
        target = (r, g, b)
        presets = [c for c in self._get_user_presets() if c != target]
        self.cfg["user_presets"] = [{"rgb": list(c)} for c in presets]
        save_config(self.cfg)
        self._rebuild_user_presets()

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
        if hasattr(self, "slider_r"):
            self.slider_r.setValue(r)
            self.slider_g.setValue(g)
            self.slider_b.setValue(b)
        if hasattr(self, "hex_preview"):
            self.hex_preview.set_rgb(self._current_rgb)
            if not self.hex_input.hasFocus():
                self.hex_input.setText(f"#{r:02X}{g:02X}{b:02X}")
        self._updating_sliders = False

        self._style_swatches(self._current_rgb)
        self._style_user_presets(self._current_rgb)

    def _apply_hsv_color(self, h: float, s: float, v: float) -> None:
        self._stop_ambilight()
        self._stop_audio()
        self._clear_effect_selection()
        self._power_on = True
        self._sync_power_button()
        self._active_mode_key = "color"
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
        save_config(self.cfg)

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

    def _on_hex_committed(self) -> None:
        raw = self.hex_input.text().strip().lstrip("#")
        if len(raw) == 6:
            try:
                r = int(raw[0:2], 16)
                g = int(raw[2:4], 16)
                b = int(raw[4:6], 16)
                self.hex_input.clearFocus()
                self._apply_manual_color(r, g, b)
                return
            except ValueError:
                pass
        r, g, b = self._current_rgb
        self.hex_input.setText(f"#{r:02X}{g:02X}{b:02X}")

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
            spd_lay, "speed", 0, 100, 60, self._on_speed_changed, suffix="%", label_width=128
        )
        layout.addWidget(spd_card)

        ef_card, ef_lay = self._make_card("builtin_modes")
        self._effects_scroll = QScrollArea()
        self._effects_scroll.setWidgetResizable(True)
        self._effects_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._effects_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._effects_inner = QWidget()
        self._effects_grid = QGridLayout(self._effects_inner)
        self._effects_grid.setContentsMargins(0, 0, 8, 0)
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
                w.hide()
                w.setParent(None)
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
            self._effects_grid.addWidget(btn, idx // 3, idx % 3)
            self._effect_buttons.append((btn, mode_id))
        self._effects_inner.adjustSize()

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
        self.monitor_combo = self._configure_combo(StudioComboBox())
        refresh_mon_btn = QPushButton()
        refresh_mon_btn.setObjectName("iconBtn")
        self._bind_tooltip(refresh_mon_btn, "refresh_monitors_tip")
        refresh_mon_btn.setIcon(make_nav_icon("refresh", "#a1a1a6", 16))
        refresh_mon_btn.setIconSize(QSize(16, 16))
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
        self.zone_combo = self._configure_combo(StudioComboBox())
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
        refresh_aud_btn.setIcon(make_nav_icon("refresh", "#a1a1a6", 16))
        refresh_aud_btn.setIconSize(QSize(16, 16))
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
        self.audio_mode_combo = self._configure_combo(StudioComboBox())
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
        self.chk_aud_fixed_br = self._bind_text(StudioCheckBox(), "fixed_brightness")
        self.chk_aud_fixed_br.setChecked(bool(aud_cfg.get("fixed_brightness", False)))
        self.chk_aud_fixed_br.stateChanged.connect(self._on_audio_params_changed)
        ctrl_lay.addWidget(self.chk_aud_fixed_br)

        self.audio_btn = QPushButton(self._t("start_audio"))
        self.audio_btn.setObjectName("primaryBtn")
        self.audio_btn.setFixedHeight(36)
        self.audio_btn.clicked.connect(self._toggle_audio)
        ctrl_lay.addWidget(self.audio_btn)
        layout.addWidget(ctrl_card)

        # Studio 3-band hardware VU analyzer card
        an_card, an_lay = self._make_card()
        head = QHBoxLayout()
        head.setSpacing(8)
        an_title = self._bind_text(QLabel(), "analyzer")
        an_title.setObjectName("cardTitle")
        head.addWidget(an_title)
        head.addStretch(1)
        self.beat_dot = StatusDot("#2e2e33")
        self.beat_label = self._bind_text(QLabel(), "beat")
        self.beat_label.setObjectName("monoMeta")
        head.addWidget(self.beat_dot, 0, Qt.AlignmentFlag.AlignVCenter)
        head.addWidget(self.beat_label, 0, Qt.AlignmentFlag.AlignVCenter)
        an_lay.addLayout(head)

        self.bar_bass = self._make_band_bar(an_lay, "bass", "#ededed")
        self.bar_mid = self._make_band_bar(an_lay, "mid", "#c8c8ce")
        self.bar_treble = self._make_band_bar(an_lay, "treble", "#9a9aa2")
        layout.addWidget(an_card)
        layout.addStretch(1)
        return page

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

    def _build_settings_page(self) -> QWidget:
        page, layout = self._make_scroll_page("page_settings")

        sys_card, sys_lay = self._make_card("conn_and_sys")

        lang_row = QHBoxLayout()
        lang_row.setSpacing(8)
        lang_lbl = self._bind_text(QLabel(), "language")
        lang_lbl.setFixedWidth(128)
        self.lang_combo = self._configure_combo(StudioComboBox())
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
        self.protocol_combo = self._configure_combo(StudioComboBox())
        self._populate_protocol_combo(initial_key=str(self.cfg.get("protocol", "auto")))
        self.protocol_combo.currentIndexChanged.connect(self._on_protocol_combo_changed)
        proto_row.addWidget(proto_lbl)
        proto_row.addWidget(self.protocol_combo, 1)
        sys_lay.addLayout(proto_row)

        ord_row = QHBoxLayout()
        ord_row.setSpacing(8)
        ord_lbl = self._bind_text(QLabel(), "color_order")
        ord_lbl.setFixedWidth(128)
        self.color_order_combo = self._configure_combo(StudioComboBox())
        self._populate_color_order_combo(initial_key=str(self.cfg.get("color_order", "RGB")).upper())
        self.color_order_combo.currentIndexChanged.connect(self._on_color_order_changed)
        ord_row.addWidget(ord_lbl)
        ord_row.addWidget(self.color_order_combo, 1)
        for ch_label, ch_rgb, ch_hex, tip_key in (
            ("R", (255, 0, 0), "#e5484d", "test_red_tip"),
            ("G", (0, 255, 0), "#4cc38a", "test_green_tip"),
            ("B", (0, 0, 255), "#4c8bf5", "test_blue_tip"),
        ):
            tbtn = RgbTestButton(ch_label, ch_hex)
            self._bind_tooltip(tbtn, tip_key)
            tbtn.clicked.connect(lambda _=False, c=ch_rgb: self._apply_manual_color(*c))
            ord_row.addWidget(tbtn)
        sys_lay.addLayout(ord_row)

        pv_row = QHBoxLayout()
        pv_row.setSpacing(8)
        pv_lbl = self._bind_text(QLabel(), "power_cmd")
        pv_lbl.setFixedWidth(128)
        self.power_variant_combo = self._configure_combo(StudioComboBox())
        self._populate_power_variant_combo(initial_key=str(self.cfg.get("power_variant", "standard")))
        self.power_variant_combo.currentIndexChanged.connect(self._save_settings)
        pv_row.addWidget(pv_lbl)
        pv_row.addWidget(self.power_variant_combo, 1)
        sys_lay.addLayout(pv_row)

        self.chk_auto_connect = self._bind_text(StudioCheckBox(), "chk_auto_connect")
        self.chk_auto_connect.setChecked(bool(self.cfg.get("auto_connect", True)))
        self.chk_auto_connect.stateChanged.connect(self._save_settings)
        sys_lay.addWidget(self.chk_auto_connect)

        self.chk_tray = self._bind_text(StudioCheckBox(), "chk_tray")
        self.chk_tray.setChecked(bool(self.cfg.get("minimize_to_tray", True)))
        self.chk_tray.stateChanged.connect(self._save_settings)
        sys_lay.addWidget(self.chk_tray)

        self.chk_autostart = self._bind_text(StudioCheckBox(), "chk_autostart")
        self.chk_autostart.setChecked(get_autostart())
        self.chk_autostart.stateChanged.connect(self._on_autostart_toggled)
        sys_lay.addWidget(self.chk_autostart)

        self.chk_updates = self._bind_text(StudioCheckBox(), "chk_updates")
        self.chk_updates.setChecked(bool(self.cfg.get("check_updates", True)))
        self.chk_updates.stateChanged.connect(self._save_settings)
        sys_lay.addWidget(self.chk_updates)
        layout.addWidget(sys_card)

        upd_card, upd_lay = self._make_card("updates_card")
        upd_row = QHBoxLayout()
        upd_row.setSpacing(12)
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
            desc_lbl = self._bind_text(QLabel(), desc_key)
            desc_lbl.setObjectName("secondaryText")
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
            btn.setText(f" {self._t(text_key)}")
        for widget, key in self._tr_text_bindings:
            widget.setText(self._t(key))
        for widget, key in self._tr_tooltip_bindings:
            widget.setToolTip(self._t(key))

        self._sync_power_button()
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
        rm_tip = self._t("remove_preset_tip")
        for chip in self._user_preset_chips:
            chip.set_remove_tooltip(rm_tip)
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
        self.led_meta_label.setText(f"#{r:02X}{g:02X}{b:02X}  ·  RGB({r}, {g}, {b})  ·  {br}%  ·  {mode_txt}")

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
            self.status_dot.set_color("#e5484d" if is_err else "#8a8a91")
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
        if not self._power_on:
            self._stop_ambilight()
            self._stop_audio()
        self._sync_power_button()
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
        self._sync_power_button()
        self._active_mode_key = "color"
        self._current_rgb = (r, g, b)
        self._sync_color_controls(update_hsv_from_rgb=True)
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
        self._sync_color_controls(update_hsv_from_rgb=True)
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
        self._sync_power_button()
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
        self._sync_power_button()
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
