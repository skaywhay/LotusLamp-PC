from __future__ import annotations

import math
from pathlib import Path
import struct

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPainterPath, QPen, QPixmap

_NAV_ICON_CACHE: dict[tuple[str, str, int], QIcon] = {}


def clear_icon_cache() -> None:
    _NAV_ICON_CACHE.clear()


def render_app_pixmap(size: int = 64) -> QPixmap:
    """Flat studio hardware glyph: graphite squircle with crisp horizontal LED bar."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    s = float(size)
    inset = max(1.0, s * 0.06)
    rect = QRectF(inset, inset, s - 2 * inset, s - 2 * inset)
    radius = s * 0.22

    # Graphite housing
    p.setBrush(QColor("#18181b"))
    p.setPen(QPen(QColor("#323236"), max(1.0, s * 0.03)))
    p.drawRoundedRect(rect, radius, radius)

    # Recessed LED diffuser channel
    ch_w = s * 0.62
    ch_h = max(3.0, s * 0.16)
    ch_x = (s - ch_w) * 0.5
    ch_y = (s - ch_h) * 0.48
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ededed"))
    p.drawRoundedRect(QRectF(ch_x, ch_y, ch_w, ch_h), ch_h * 0.5, ch_h * 0.5)

    # Subtle lower indicator dot
    dot_d = max(2.0, s * 0.09)
    p.setBrush(QColor("#a1a1a6"))
    p.drawEllipse(QRectF((s - dot_d) * 0.5, ch_y + ch_h + s * 0.11, dot_d, dot_d))

    p.end()
    return pm


def build_app_icon() -> QIcon:
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128):
        icon.addPixmap(render_app_pixmap(sz))
    return icon


def save_app_ico(path: Path) -> None:
    """Write a multi-resolution PNG-encoded Windows .ico file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sizes = (16, 24, 32, 48, 64, 128, 256)
    frames: list[tuple[int, bytes]] = []
    for sz in sizes:
        pm = render_app_pixmap(sz)
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        pm.save(buf, "PNG")
        frames.append((sz, bytes(buf.data())))
        buf.close()

    header = struct.pack("<HHH", 0, 1, len(frames))
    offset = 6 + 16 * len(frames)
    entries = bytearray()
    payload = bytearray()
    for sz, png_bytes in frames:
        dim = 0 if sz >= 256 else sz
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png_bytes), offset)
        payload += png_bytes
        offset += len(png_bytes)

    path.write_bytes(header + bytes(entries) + bytes(payload))


def make_nav_icon(name: str, color: str = "#a1a1a6", size: int = 16) -> QIcon:
    """Minimal 1.5px-stroke monochrome vector icons in one consistent set (cached)."""
    key = (name, color.lower(), int(size))
    if QGuiApplication.instance() is not None and key in _NAV_ICON_CACHE:
        return _NAV_ICON_CACHE[key]

    scale = 2  # Render at 2x for crisp HiDPI edges
    px = size * scale
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    pen = QPen(QColor(color), 1.5 * scale)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    u = px / 16.0  # 1 unit = 1px in 16x16 viewbox

    if name == "color":
        p.drawEllipse(QRectF(2.5 * u, 2.5 * u, 11 * u, 11 * u))
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(6.2 * u, 6.2 * u, 3.6 * u, 3.6 * u))

    elif name == "effects":
        path = QPainterPath()
        path.moveTo(2.0 * u, 8.0 * u)
        path.cubicTo(4.5 * u, 3.0 * u, 6.5 * u, 3.0 * u, 8.0 * u, 8.0 * u)
        path.cubicTo(9.5 * u, 13.0 * u, 11.5 * u, 13.0 * u, 14.0 * u, 8.0 * u)
        p.drawPath(path)

    elif name == "screen":
        p.drawRoundedRect(QRectF(2.0 * u, 3.0 * u, 12.0 * u, 8.2 * u), 1.6 * u, 1.6 * u)
        p.drawLine(QPointF(5.5 * u, 13.5 * u), QPointF(10.5 * u, 13.5 * u))
        p.drawLine(QPointF(8.0 * u, 11.2 * u), QPointF(8.0 * u, 13.5 * u))

    elif name == "music":
        p.drawLine(QPointF(3.5 * u, 12.5 * u), QPointF(3.5 * u, 7.5 * u))
        p.drawLine(QPointF(8.0 * u, 12.5 * u), QPointF(8.0 * u, 3.5 * u))
        p.drawLine(QPointF(12.5 * u, 12.5 * u), QPointF(12.5 * u, 6.0 * u))

    elif name == "settings":
        p.drawLine(QPointF(2.5 * u, 4.5 * u), QPointF(13.5 * u, 4.5 * u))
        p.drawLine(QPointF(2.5 * u, 8.0 * u), QPointF(13.5 * u, 8.0 * u))
        p.drawLine(QPointF(2.5 * u, 11.5 * u), QPointF(13.5 * u, 11.5 * u))
        knobs = (
            QRectF(4.2 * u, 3.1 * u, 2.8 * u, 2.8 * u),
            QRectF(9.2 * u, 6.6 * u, 2.8 * u, 2.8 * u),
            QRectF(5.6 * u, 10.1 * u, 2.8 * u, 2.8 * u),
        )
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 255))
        for rect in knobs:
            p.drawEllipse(rect)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for rect in knobs:
            p.drawEllipse(rect)

    elif name == "power":
        p.drawLine(QPointF(8.0 * u, 2.4 * u), QPointF(8.0 * u, 7.6 * u))
        p.drawArc(QRectF(3.0 * u, 3.5 * u, 10.0 * u, 10.0 * u), 130 * 16, 280 * 16)

    elif name == "refresh":
        p.drawArc(QRectF(2.8 * u, 2.8 * u, 10.4 * u, 10.4 * u), 35 * 16, 290 * 16)
        p.drawLine(QPointF(11.0 * u, 2.6 * u), QPointF(13.0 * u, 4.6 * u))
        p.drawLine(QPointF(13.0 * u, 4.6 * u), QPointF(10.6 * u, 5.4 * u))

    elif name == "copy":
        p.drawRoundedRect(QRectF(5.5 * u, 5.5 * u, 8.0 * u, 8.0 * u), 1.5 * u, 1.5 * u)
        path = QPainterPath()
        path.moveTo(4.0 * u, 10.5 * u)
        path.lineTo(3.5 * u, 10.5 * u)
        path.quadTo(2.5 * u, 10.5 * u, 2.5 * u, 9.5 * u)
        path.lineTo(2.5 * u, 3.5 * u)
        path.quadTo(2.5 * u, 2.5 * u, 3.5 * u, 2.5 * u)
        path.lineTo(9.5 * u, 2.5 * u)
        path.quadTo(10.5 * u, 2.5 * u, 10.5 * u, 3.5 * u)
        path.lineTo(10.5 * u, 4.0 * u)
        p.drawPath(path)

    elif name == "check":
        path = QPainterPath()
        path.moveTo(3.2 * u, 8.4 * u)
        path.lineTo(6.6 * u, 11.8 * u)
        path.lineTo(13.0 * u, 4.4 * u)
        p.drawPath(path)

    elif name == "plus":
        p.drawLine(QPointF(8.0 * u, 3.2 * u), QPointF(8.0 * u, 12.8 * u))
        p.drawLine(QPointF(3.2 * u, 8.0 * u), QPointF(12.8 * u, 8.0 * u))

    elif name in ("star", "star_filled"):
        path = QPainterPath()
        cx, cy = 8.0 * u, 8.2 * u
        outer_r, inner_r = 5.6 * u, 2.5 * u
        for i in range(10):
            angle = -math.pi / 2.0 + i * (math.pi / 5.0)
            rad = outer_r if i % 2 == 0 else inner_r
            pt = QPointF(cx + rad * math.cos(angle), cy + rad * math.sin(angle))
            if i == 0:
                path.moveTo(pt)
            else:
                path.lineTo(pt)
        path.closeSubpath()
        if name == "star_filled":
            p.setBrush(QColor(color))
        p.drawPath(path)

    p.end()
    pm.setDevicePixelRatio(scale)
    icon = QIcon(pm)
    if QGuiApplication.instance() is not None:
        if len(_NAV_ICON_CACHE) >= 128:
            _NAV_ICON_CACHE.clear()
        _NAV_ICON_CACHE[key] = icon
    return icon
