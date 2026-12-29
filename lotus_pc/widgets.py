from __future__ import annotations

import colorsys

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QLabel,
    QPushButton,
    QSizePolicy,
    QStyle,
    QStyleOptionButton,
    QWidget,
)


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

    def set_rgb(self, rgb: tuple[int, int, int]) -> None:
        if self._rgb != rgb:
            self._rgb = rgb
            self.update()

    @property
    def rgb(self) -> tuple[int, int, int]:
        return self._rgb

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
            ring_color = QColor("#ededed") if self._selected else QColor("#a1a1a6")
            p.setPen(QPen(ring_color, 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 6.0, 6.0)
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
    """Physical LED light bar inside an anodized dark aluminum channel with diode pitch & effect shimmer."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rgb = (255, 80, 0)
        self._brightness = 100
        self._power_on = True
        self._anim_active = False
        self._anim_phase = 0.0
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(66)  # ~15 FPS gentle indicator wave
        self._anim_timer.timeout.connect(self._on_anim_tick)
        self.setFixedHeight(24)

    def set_state(self, rgb: tuple[int, int, int], brightness: int, power_on: bool) -> None:
        br = max(0, min(100, int(brightness)))
        po = bool(power_on)
        if self._rgb == rgb and self._brightness == br and self._power_on == po:
            return
        self._rgb = rgb
        self._brightness = br
        self._power_on = po
        self._sync_anim_timer()
        self.update()

    def set_effect_animation(self, active: bool) -> None:
        act = bool(active)
        if self._anim_active == act:
            return
        self._anim_active = act
        self._sync_anim_timer()
        self.update()

    def _sync_anim_timer(self) -> None:
        win = self.window()
        minimized = bool(win is not None and win.isMinimized())
        should_run = self._anim_active and self._power_on and self._brightness > 0 and self.isVisible() and not minimized
        if should_run and not self._anim_timer.isActive():
            self._anim_timer.start()
        elif not should_run and self._anim_timer.isActive():
            self._anim_timer.stop()

    def _on_anim_tick(self) -> None:
        self._anim_phase = (self._anim_phase + 0.014) % 1.0
        self.update()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._sync_anim_timer()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        if self._anim_timer.isActive():
            self._anim_timer.stop()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())

        channel = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        p.setBrush(QColor("#0d0d0f"))
        p.setPen(QPen(QColor("#2a2a30"), 1.0))
        p.drawRoundedRect(channel, 8.0, 8.0)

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
            p.setPen(QPen(QColor(255, 255, 255, 8), 1.0))
            for i in range(1, cells):
                x = bar.left() + i * cell_w
                p.drawLine(QPointF(x, bar.top() + 2.0), QPointF(x, bar.bottom() - 2.0))
        else:
            scale = 0.22 + 0.78 * (self._brightness / 100.0)
            if self._anim_active:
                # Smooth horizontal animated wave indicating an active built-in dynamic mode
                grad = QLinearGradient(bar.left(), 0.0, bar.right(), 0.0)
                stops = 6
                for idx in range(stops + 1):
                    frac = idx / stops
                    hue = (self._anim_phase + frac * 0.55) % 1.0
                    rf, gf, bf = colorsys.hsv_to_rgb(hue, 0.85, scale)
                    grad.setColorAt(frac, QColor(int(rf * 255), int(gf * 255), int(bf * 255)))
                p.setBrush(grad)
                p.drawRect(bar)
            else:
                r, g, b = self._rgb
                cr = int(min(255, r * scale))
                cg = int(min(255, g * scale))
                cb = int(min(255, b * scale))

                base = QColor(cr, cg, cb)
                top = QColor(min(255, cr + 24), min(255, cg + 24), min(255, cb + 24))
                bot = QColor(max(0, int(cr * 0.78)), max(0, int(cg * 0.78)), max(0, int(cb * 0.78)))
                grad = QLinearGradient(0.0, bar.top(), 0.0, bar.bottom())
                grad.setColorAt(0.0, top)
                grad.setColorAt(0.45, base)
                grad.setColorAt(1.0, bot)
                p.setBrush(grad)
                p.drawRect(bar)

            p.setPen(QPen(QColor(0, 0, 0, 28), 1.0))
            for i in range(1, cells):
                x = bar.left() + i * cell_w
                p.drawLine(QPointF(x, bar.top()), QPointF(x, bar.bottom()))

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 22))
            dot_w = max(2.0, cell_w * 0.36)
            dot_h = max(3.0, bar.height() * 0.34)
            dot_y = bar.center().y() - dot_h * 0.5
            for i in range(cells):
                cx = bar.left() + (i + 0.5) * cell_w
                p.drawRoundedRect(QRectF(cx - dot_w * 0.5, dot_y, dot_w, dot_h), dot_h * 0.5, dot_h * 0.5)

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
