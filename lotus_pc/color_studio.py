from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget


def kelvin_to_rgb(kelvin: int) -> tuple[int, int, int]:
    """Convert correlated color temperature (2000K..6500K) to RGB using Tanner Helland's fit."""
    temp = max(2000, min(6500, int(kelvin))) / 100.0
    r = 255.0
    g = 99.4708025861 * math.log(temp) - 161.1195681661
    if temp <= 19.0:
        b = 0.0
    else:
        b = 138.5177312231 * math.log(temp - 10.0) - 305.0447927307
    return (
        max(0, min(255, int(round(r)))),
        max(0, min(255, int(round(g)))),
        max(0, min(255, int(round(b)))),
    )


def estimate_kelvin_from_rgb(r: int, g: int, b: int) -> int | None:
    """Return nearest Kelvin (2000..6500) if RGB is close to a Planckian white point, else None."""
    peak = max(r, g, b)
    if peak < 20:
        return None
    nr, ng, nb = r * 255.0 / peak, g * 255.0 / peak, b * 255.0 / peak
    best_k = 4000
    best_dist = 1e9
    for k in range(2000, 6501, 50):
        kr, kg, kb = kelvin_to_rgb(k)
        d = (nr - kr) ** 2 + (ng - kg) ** 2 + (nb - kb) ** 2
        if d < best_dist:
            best_dist = d
            best_k = k
    return best_k if best_dist <= 900.0 else None


def _draw_thumb(p: QPainter, cx: float, cy: float, fill: QColor, focused: bool = False) -> None:
    """Shared high-contrast circular thumb reticle for color studio controls."""
    if focused:
        p.setPen(QPen(QColor("#ededed"), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), 10.0, 10.0)

    p.setPen(QPen(QColor(0, 0, 0, 140), 1.5))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(cx, cy), 8.2, 8.2)

    p.setPen(QPen(QColor("#ededed"), 2.0))
    p.setBrush(fill)
    p.drawEllipse(QPointF(cx, cy), 6.5, 6.5)

    p.setPen(QPen(QColor("#141415"), 1.2))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(cx, cy), 4.8, 4.8)


def _draw_color_chip(p: QPainter, rect: QRectF, rgb: tuple[int, int, int], radius: float) -> None:
    """Shared rounded color chip with luma-adaptive contrast border."""
    r, g, b = rgb
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    border = QColor(0, 0, 0, 68) if luma > 200 else QColor(255, 255, 255, 36)
    p.setBrush(QColor(r, g, b))
    p.setPen(QPen(border, 1.0))
    p.drawRoundedRect(rect, radius, radius)


class HSVColorPad(QWidget):
    """Interactive 2D Saturation (X) x Value (Y) hardware color canvas."""

    sv_changed = Signal(float, float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hue: float = 0.05
        self._sat: float = 1.0
        self._val: float = 1.0
        self._dragging = False
        self._cache_pixmap: QPixmap | None = None
        self._cache_key: tuple[int, int, int, float] | None = None
        self.setMinimumHeight(164)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def set_hsv(self, h: float, s: float, v: float) -> None:
        nh = max(0.0, min(1.0, float(h)))
        ns = max(0.0, min(1.0, float(s)))
        nv = max(0.0, min(1.0, float(v)))
        if abs(nh - self._hue) > 1e-4:
            self._cache_pixmap = None
        self._hue = nh
        self._sat = ns
        self._val = nv
        self.update()

    def release_cache(self) -> None:
        self._cache_pixmap = None
        self._cache_key = None

    def _pad_rect(self) -> QRectF:
        return QRectF(1.0, 1.0, max(2.0, self.width() - 2.0), max(2.0, self.height() - 2.0))

    def _ensure_cache(self) -> QPixmap:
        dpr = float(self.devicePixelRatioF())
        w = max(2, self.width())
        h = max(2, self.height())
        hue_key = int(round(self._hue * 1000))
        key = (w, h, hue_key, dpr)
        if self._cache_pixmap is not None and self._cache_key == key:
            return self._cache_pixmap

        pm = QPixmap(int(round(w * dpr)), int(round(h * dpr)))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)

        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self._pad_rect()
        clip = QPainterPath()
        clip.addRoundedRect(rect, 8.0, 8.0)
        p.setClipPath(clip)

        pure = QColor.fromHsvF(self._hue % 1.0, 1.0, 1.0)
        p.fillRect(rect, pure)

        sat_grad = QLinearGradient(rect.left(), 0.0, rect.right(), 0.0)
        sat_grad.setColorAt(0.0, QColor(255, 255, 255, 255))
        sat_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(rect, sat_grad)

        val_grad = QLinearGradient(0.0, rect.top(), 0.0, rect.bottom())
        val_grad.setColorAt(0.0, QColor(0, 0, 0, 0))
        val_grad.setColorAt(1.0, QColor(0, 0, 0, 255))
        p.fillRect(rect, val_grad)

        p.end()
        self._cache_pixmap = pm
        self._cache_key = key
        return pm

    def _pick_from_pos(self, pos: QPointF) -> None:
        rect = self._pad_rect()
        s = (pos.x() - rect.left()) / max(1.0, rect.width())
        v = 1.0 - (pos.y() - rect.top()) / max(1.0, rect.height())
        self._sat = max(0.0, min(1.0, s))
        self._val = max(0.0, min(1.0, v))
        self.update()
        self.sv_changed.emit(self._sat, self._val)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        step = 0.10 if (event.modifiers() & Qt.KeyboardModifier.ShiftModifier) else 0.01
        key = event.key()
        if key == Qt.Key.Key_Left:
            self._sat = max(0.0, self._sat - step)
        elif key == Qt.Key.Key_Right:
            self._sat = min(1.0, self._sat + step)
        elif key == Qt.Key.Key_Up:
            self._val = min(1.0, self._val + step)
        elif key == Qt.Key.Key_Down:
            self._val = max(0.0, self._val - step)
        else:
            super().keyPressEvent(event)
            return
        self.update()
        self.sv_changed.emit(self._sat, self._val)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            self._dragging = True
            self._pick_from_pos(event.position())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._dragging:
            self._pick_from_pos(event.position())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self._pad_rect()
        p.drawPixmap(0, 0, self._ensure_cache())

        p.setBrush(Qt.BrushStyle.NoBrush)
        border_col = QColor("#6c6c75") if self.hasFocus() else QColor("#2e2e34")
        p.setPen(QPen(border_col, 1.0))
        p.drawRoundedRect(rect, 8.0, 8.0)

        cx = rect.left() + self._sat * rect.width()
        cy = rect.top() + (1.0 - self._val) * rect.height()
        cx = max(rect.left() + 8.0, min(rect.right() - 8.0, cx))
        cy = max(rect.top() + 8.0, min(rect.bottom() - 8.0, cy))
        cur = QColor.fromHsvF(self._hue % 1.0, self._sat, self._val)
        _draw_thumb(p, cx, cy, cur, focused=self.hasFocus())
        p.end()


class HueStrip(QWidget):
    """Horizontal 0..360° hue rail with crisp hardware thumb."""

    hue_changed = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hue: float = 0.05
        self._dragging = False
        self.setFixedHeight(20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def set_hue(self, h: float) -> None:
        self._hue = max(0.0, min(1.0, float(h)))
        self.update()

    def _track_rect(self) -> QRectF:
        return QRectF(8.0, 4.0, max(2.0, self.width() - 16.0), 12.0)

    def _pick_from_pos(self, pos: QPointF) -> None:
        track = self._track_rect()
        ratio = (pos.x() - track.left()) / max(1.0, track.width())
        self._hue = max(0.0, min(0.9999, ratio))
        self.update()
        self.hue_changed.emit(self._hue)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        step = 0.05 if (event.modifiers() & Qt.KeyboardModifier.ShiftModifier) else 0.01
        if event.key() == Qt.Key.Key_Left:
            self._hue = (self._hue - step) % 1.0
        elif event.key() == Qt.Key.Key_Right:
            self._hue = (self._hue + step) % 1.0
        else:
            super().keyPressEvent(event)
            return
        self.update()
        self.hue_changed.emit(self._hue)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            self._dragging = True
            self._pick_from_pos(event.position())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._dragging:
            self._pick_from_pos(event.position())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        bar = QRectF(0.5, 4.0, max(2.0, self.width() - 1.0), 12.0)
        grad = QLinearGradient(bar.left(), 0.0, bar.right(), 0.0)
        for idx in range(7):
            frac = idx / 6.0
            grad.setColorAt(frac, QColor.fromHsvF(frac if idx < 6 else 0.0, 1.0, 1.0))

        p.setBrush(grad)
        p.setPen(QPen(QColor("#2a2a30"), 1.0))
        p.drawRoundedRect(bar, 6.0, 6.0)

        track = self._track_rect()
        cx = track.left() + self._hue * track.width()
        cy = self.height() * 0.5
        _draw_thumb(p, cx, cy, QColor.fromHsvF(self._hue % 1.0, 1.0, 1.0), focused=self.hasFocus())
        p.end()


class KelvinBar(QWidget):
    """Horizontal 2000K..6500K physical white temperature rail."""

    MIN_K = 2000
    MAX_K = 6500

    kelvin_changed = Signal(int, int, int, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._kelvin: int = 4000
        self._dragging = False
        self.setFixedHeight(20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def set_kelvin(self, kelvin: int) -> None:
        self._kelvin = max(self.MIN_K, min(self.MAX_K, int(kelvin)))
        self.update()

    def _track_rect(self) -> QRectF:
        return QRectF(8.0, 4.0, max(2.0, self.width() - 16.0), 12.0)

    def _pick_from_pos(self, pos: QPointF) -> None:
        track = self._track_rect()
        ratio = max(0.0, min(1.0, (pos.x() - track.left()) / max(1.0, track.width())))
        k = int(round((self.MIN_K + ratio * (self.MAX_K - self.MIN_K)) / 50.0)) * 50
        self._kelvin = max(self.MIN_K, min(self.MAX_K, k))
        r, g, b = kelvin_to_rgb(self._kelvin)
        self.update()
        self.kelvin_changed.emit(self._kelvin, r, g, b)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        step = 250 if (event.modifiers() & Qt.KeyboardModifier.ShiftModifier) else 50
        if event.key() == Qt.Key.Key_Left:
            self._kelvin = max(self.MIN_K, self._kelvin - step)
        elif event.key() == Qt.Key.Key_Right:
            self._kelvin = min(self.MAX_K, self._kelvin + step)
        else:
            super().keyPressEvent(event)
            return
        r, g, b = kelvin_to_rgb(self._kelvin)
        self.update()
        self.kelvin_changed.emit(self._kelvin, r, g, b)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            self._dragging = True
            self._pick_from_pos(event.position())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._dragging:
            self._pick_from_pos(event.position())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        bar = QRectF(0.5, 4.0, max(2.0, self.width() - 1.0), 12.0)
        grad = QLinearGradient(bar.left(), 0.0, bar.right(), 0.0)
        steps = 9
        for i in range(steps + 1):
            frac = i / steps
            k = int(self.MIN_K + frac * (self.MAX_K - self.MIN_K))
            r, g, b = kelvin_to_rgb(k)
            grad.setColorAt(frac, QColor(r, g, b))

        p.setBrush(grad)
        p.setPen(QPen(QColor("#2a2a30"), 1.0))
        p.drawRoundedRect(bar, 6.0, 6.0)

        track = self._track_rect()
        p.setPen(QPen(QColor(20, 20, 21, 90), 1.0))
        for mark_k in (2700, 4000, 5500):
            frac = (mark_k - self.MIN_K) / (self.MAX_K - self.MIN_K)
            mx = track.left() + frac * track.width()
            p.drawLine(QPointF(mx, bar.top() + 2.0), QPointF(mx, bar.bottom() - 2.0))

        ratio = (self._kelvin - self.MIN_K) / (self.MAX_K - self.MIN_K)
        cx = track.left() + ratio * track.width()
        cy = self.height() * 0.5
        kr, kg, kb = kelvin_to_rgb(self._kelvin)
        _draw_thumb(p, cx, cy, QColor(kr, kg, kb), focused=self.hasFocus())
        p.end()


class HexSwatchPreview(QWidget):
    """32x32 rounded hardware color chip displayed alongside the HEX input."""

    def __init__(self, rgb: tuple[int, int, int] = (255, 80, 0), parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rgb = rgb
        self.setFixedSize(32, 32)

    def set_rgb(self, rgb: tuple[int, int, int]) -> None:
        if self._rgb != rgb:
            self._rgb = rgb
            self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        _draw_color_chip(p, QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0), self._rgb, 8.0)
        p.end()


class _PresetColorDot(QWidget):
    """16x16 rounded color indicator inside UserPresetChip."""

    def __init__(self, rgb: tuple[int, int, int], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rgb = rgb
        self.setFixedSize(16, 16)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        _draw_color_chip(p, QRectF(0.5, 0.5, 15.0, 15.0), self._rgb, 4.0)
        p.end()


class UserPresetChip(QFrame):
    """Compact saved preset chip: click to apply, double-click to rename, X to remove."""

    selected = Signal(int)
    removed = Signal(int)
    rename_requested = Signal(int)

    def __init__(
        self,
        preset_index: int,
        name: str,
        rgb: tuple[int, int, int],
        brightness: int = 100,
        remove_tooltip: str = "",
        rename_tooltip: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._index = int(preset_index)
        self._name = (name or "").strip()
        self._rgb = rgb
        self._brightness = max(0, min(100, int(brightness)))

        self.setObjectName("presetChip")
        self.setProperty("active", False)
        self.setFixedHeight(34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if rename_tooltip:
            self.setToolTip(rename_tooltip)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 0, 6, 0)
        lay.setSpacing(6)

        dot = _PresetColorDot(rgb)
        lay.addWidget(dot, 0, Qt.AlignmentFlag.AlignVCenter)

        r, g, b = rgb
        display = self._name if self._name else f"#{r:02X}{g:02X}{b:02X}"
        lbl = QLabel(display)
        lbl.setObjectName("monoMeta" if not self._name else "secondaryText")
        lbl.setStyleSheet("color: #ededed;")
        lay.addWidget(lbl, 1, Qt.AlignmentFlag.AlignVCenter)

        br_lbl = QLabel(f"{self._brightness}%")
        br_lbl.setObjectName("monoMeta")
        br_lbl.setStyleSheet("color: #8a8a91; font-size: 11px;")
        lay.addWidget(br_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        self._rm_btn = QPushButton("×")
        self._rm_btn.setObjectName("presetRemoveBtn")
        self._rm_btn.setFixedSize(20, 20)
        self._rm_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        if remove_tooltip:
            self._rm_btn.setToolTip(remove_tooltip)
        self._rm_btn.clicked.connect(lambda _=False: self.removed.emit(self._index))
        lay.addWidget(self._rm_btn, 0, Qt.AlignmentFlag.AlignVCenter)

    @property
    def preset_index(self) -> int:
        return self._index

    @property
    def rgb(self) -> tuple[int, int, int]:
        return self._rgb

    @property
    def brightness(self) -> int:
        return self._brightness

    def set_selected(self, active: bool) -> None:
        if bool(self.property("active")) != active:
            self.setProperty("active", active)
            self.style().unpolish(self)
            self.style().polish(self)

    def set_tooltips(self, remove_tip: str, rename_tip: str) -> None:
        self._rm_btn.setToolTip(remove_tip)
        self.setToolTip(rename_tip)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            if not self._rm_btn.geometry().contains(event.position().toPoint()):
                self.rename_requested.emit(self._index)
                event.accept()
                return
        super().mouseDoubleClickEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            if not self._rm_btn.geometry().contains(event.position().toPoint()):
                self.selected.emit(self._index)
                event.accept()
                return
        super().mouseReleaseEvent(event)
