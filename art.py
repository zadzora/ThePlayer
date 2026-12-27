"""Shared vector mark and playback controls."""
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ASSETS = Path(__file__).resolve().parent / "assets"
MINT = "#67efd4"
WHITE = "#e9eff8"
FADED = "#a3aec4"
# Drawn on a 24 x 24 grid.
PATHS = {
    "folder": '<path d="M3 17V6a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v1M3 18l2.4-7h17L20 19a1.5 1.5 0 0 1-1.5 1H5a2 2 0 0 1-2-2Z"/>',
    "recent": '<path d="M3 10a9 9 0 1 1 1.5 7M3 4v6h6M12 7v5l3 2"/>',
    "min": '<path d="M5 12h14"/>',
    "max": '<rect x="5" y="5" width="14" height="14" rx="1"/>',
    "restore": '<rect x="4" y="8" width="12" height="12" rx="1"/><path d="M8 5V4h12v12h-1"/>',
    "close": '<path d="m6 6 12 12M6 18 18 6"/>',
    "play": '<path fill="currentColor" d="M6.5 4.5q0-2 2-1l12 7.5q1.5 1 0 2l-12 7.5q-2 1-2-1Z"/>',
    "pause": '<path stroke-width="4.3" d="M8 5v14M16 5v14"/>',
    "sound": '<path d="M3 9h4l5-4v14l-5-4H3zM16 8.5a5 5 0 0 1 0 7M19 5.5a9 9 0 0 1 0 13"/>',
    "mute": '<path d="M3 9h4l5-4v14l-5-4H3zM16 10l5 5m0-5-5 5"/>',
    "cc": '<rect x="2" y="4.5" width="20" height="15" rx="3"/><path d="M10 10a2.6 2.6 0 1 0 0 4m8-4a2.6 2.6 0 1 0 0 4"/>',
    "ai": '<path d="M10 3c1.4 7.3 1.7 7.6 8 9-6.3 1.4-6.6 1.7-8 9-1.4-7.3-1.7-7.6-8-9 6.3-1.4 6.6-1.7 8-9ZM19 2v5m-2.5-2.5h5M19 17v4m-2-2h4"/>',
    "moon": '<path d="M20.9 14A9 9 0 0 1 10 3.1 9 9 0 1 0 20.9 14Z"/><path d="M17 3v5m-2.5-2.5h5"/>',
    "tune": '<path d="M3 7h3m5 0h10M3 17h10m5 0h3"/><circle cx="8.5" cy="7" r="2.5"/><circle cx="15.5" cy="17" r="2.5"/>',
    "full": '<path d="M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5"/>',
    "exit": '<path d="M9 4v5H4m11-5v5h5M4 15h5v5m6 0v-5h5"/>',
    "save": '<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
    "back": '<path d="M4 9a9 9 0 1 1 .6 8M4 4v5h5"/>',
    "next": '<path d="M20 9a9 9 0 1 0-.6 8M20 4v5h-5"/>',
    "check": '<path d="m4 12 5 5L20 6"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="1" fill="currentColor"/>',
    "arrow": '<path d="m7 10 5 5 5-5"/>',
}


def icon(key, size=22, color=WHITE):
    if key == "brand":
        return QIcon(str(ASSETS / "theplayer.svg"))
    shape = PATHS[key].replace("currentColor", color)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" stroke="{color}" '
           f'fill="none" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">{shape}</svg>')
    px = QPixmap(size*3, size*3)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(svg.encode()).render(p)
    if key in ("back", "next"):
        f = p.font()
        f.setPixelSize(round(size*1.04))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(color))
        p.drawText(px.rect().translated(0, round(size*0.1)), Qt.AlignCenter, "10")
    p.end()
    px.setDevicePixelRatio(3)
    return QIcon(px)


def scenery():
    return QPixmap(str(ASSETS / "aurora.png"))
