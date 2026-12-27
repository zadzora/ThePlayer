from PySide6.QtCore import Qt, QSize, QPoint
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import (QFrame, QLabel, QPushButton, QSlider, QWidget, QHBoxLayout,
                               QVBoxLayout, QToolTip, QComboBox)
from art import MINT, WHITE, FADED, icon, scenery

STYLE = """
QWidget { color:#e9eff8; font: 14px "Segoe UI"; }
#root, #bar { background:#0c111c; }
#screen { background:black; }
#title { font-size:16px; font-weight:650; }
#filename { font-size:13px; color:#b9c3d6; }
#clock { color:#b1bbce; font:12px "Consolas"; }
#muted { font-size:13px; color:#a3afc5; }
#hint { font-size:14px; color:#e2eef8; font-weight:500; }
#head { font-size:18px; font-weight:600; }
#value { color:#70ebcd; font-weight:600; }
#task { background:#161f30; border-top:1px solid #293349; }
#panel, QMenu { background:#161f30; border:1px solid #303e55; border-radius:14px; }
QMenu { padding:7px; }
QMenu::item { padding:9px 22px; border-radius:6px; }
QMenu::item:selected { background:#29384e; }
QMenu::item:disabled { color:#8894aa; }
QMenu::separator { background:#324057; height:1px; margin:5px; }
QPushButton { background:transparent; border:none; border-radius:8px; padding:0px; }
QPushButton:hover { background:#202c40; }
QPushButton:pressed { background:#2b3a51; }
QPushButton:disabled { color:#72839c; }
QPushButton#on { background:#17343b; color:#70ebcd; }
QPushButton#on:hover { background:#21454b; }
QPushButton#quit:hover { background:#bc3452; }
QPushButton#primary, QPushButton#play { color:#092329; background:#70ebcd; font-weight:650; border-radius:11px; }
QPushButton#play { border-radius:25px; }
QPushButton#open { color:#092329; background:#70ebcd; font-weight:650; font-size:16px; border-radius:25px; }
QPushButton#primary:hover, QPushButton#play:hover, QPushButton#open:hover { background:#9cf8df; }
QPushButton#secondary { border:1px solid #3b485f; background:#202b3e; font-weight:550; }
QPushButton#secondary:hover { background:#2c3950; }
QPushButton#primary:disabled { background:#314654; color:#9cb5bb; }
QComboBox, QDoubleSpinBox { background:#0e1726; padding:7px 10px; border:1px solid #344259; border-radius:7px; }
QComboBox QAbstractItemView { background:#101a29; selection-background-color:#264157; padding:4px; outline:0; }
QToolTip { color:white; background:#1b273c; border:1px solid #36445a; padding:4px; }
"""


def stamp(value):
    m,s = divmod(max(0, int(value)),60)
    h,m = divmod(m,60)
    return (f"{h}:" if h else "") + f"{m:02}:{s:02}"


def row(parent=None, gap=6, margins=(0,0,0,0)):
    layout = QHBoxLayout(parent)
    layout.setContentsMargins(*margins)
    layout.setSpacing(gap)
    return layout


def label(text, style=""):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(style)
    return w


def button(key, action, tip="", size=21, width=38, height=38, color=WHITE, text="", style=""):
    b = QPushButton(text)
    if key:
        b.setIcon(icon(key, size, color))
        b.setIconSize(QSize(size, size))
    if width:
        b.setFixedWidth(width)
    b.setFixedHeight(height)
    b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)
    b.setToolTip(tip)
    b.setAccessibleName(tip or text.strip())
    b.setObjectName(style)
    b.clicked.connect(lambda: action())
    return b


class Slider(QSlider):
    def __init__(self, lo, hi, value, change, duration=None):
        super().__init__(Qt.Horizontal)
        self.setCursor(Qt.PointingHandCursor)
        self.setRange(lo, hi)
        self.setValue(value)
        self.setFixedHeight(22)
        self.setFocusPolicy(Qt.NoFocus)
        self.setMouseTracking(True)
        self.duration = duration
        self.change = change
        self.valueChanged.connect(self.update)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        y = self.height()/2
        w = self.width()-12
        pos = w*(self.value()-self.minimum()) / (self.maximum()-self.minimum())
        p.setBrush(QColor("#344055"))
        p.drawRoundedRect(6,int(y-2),w,4,2,2)
        p.setBrush(QColor(MINT))
        p.drawRoundedRect(6,int(y-2),round(pos),4,2,2)
        r = 6 if self.underMouse() else 5
        p.drawEllipse(QPoint(int(pos+6),int(y)),r,r)
        p.end()

    def at(self, e):
        f = max(0, min(1,(e.position().x()-6)/max(1,self.width()-12)))
        return round(self.minimum()+f*(self.maximum()-self.minimum()))

    def mousePressEvent(self, e):
        if e.button()==Qt.LeftButton:
            self.setSliderDown(True)
            self.setValue(self.at(e))
            if not self.duration:
                self.change(self.value())

    def mouseMoveEvent(self, e):
        v = self.at(e)
        if self.isSliderDown():
            self.setValue(v)
            if not self.duration:
                self.change(v)
        if self.duration and self.duration():
            QToolTip.showText(self.mapToGlobal(QPoint(int(e.position().x()),-28)),
                              stamp(self.duration()*v/self.maximum()), self)

    def mouseReleaseEvent(self, e):
        if self.isSliderDown():
            self.setSliderDown(False)
            self.change(self.value())

    def wheelEvent(self, e):
        if not self.duration:
            self.setValue(self.value() + (2 if e.angleDelta().y()>0 else -2))
            self.change(self.value())
        else:
            e.ignore()


class Landscape(QWidget):
    def __init__(self, open_file):
        super().__init__()
        self.scene = scenery()
        box = QVBoxLayout(self)
        box.setSpacing(12)
        box.addStretch(48)
        self.open = button("folder", open_file, "Ctrl + O", 21, 190, 50, "#092329",
                           "  Otvoriť súbor", "open")
        self.info = label("alebo sem presuň video či zvuk", "hint")
        box.addWidget(self.open, 0, Qt.AlignCenter)
        box.addWidget(self.info, 0, Qt.AlignCenter)
        box.addStretch(52)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(self.rect(), self.scene)
        p.end()


class Panel(QFrame):
    def __init__(self, parent, title, width=338):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setFixedWidth(width)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.body = QFrame(self)
        self.body.setObjectName("panel")
        row(self).addWidget(self.body)
        self.box = QVBoxLayout(self.body)
        self.box.setContentsMargins(20,18,20,20)
        self.box.setSpacing(12)
        line = row()
        line.addWidget(label(title, "head"))
        line.addStretch()
        line.addWidget(button("close", self.close, "Zavrieť", 18, 26, 26, FADED))
        self.box.addLayout(line)

    def show_at(self, anchor):
        self.adjustSize()
        pos = anchor.mapToGlobal(QPoint(anchor.width(), 0))
        bounds = anchor.screen().availableGeometry()
        x = max(bounds.left()+5, min(pos.x()-self.width()+12, bounds.right()-self.width()-6))
        y = max(bounds.top()+4, pos.y()-self.height()-16)
        self.move(x, y)
        self.show()

    def note(self, text):
        v = label(text, "muted")
        v.setWordWrap(True)
        self.box.addWidget(v)
        return v

    def choice(self, name, items, current, action=None):
        self.box.addWidget(label(name, "muted"))
        c = QComboBox()
        for text, value in items:
            c.addItem(text, value)
        c.setCurrentIndex(max(0,c.findData(current)))
        c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        if action:
            c.activated.connect(lambda _: action(c.currentData()))
        self.box.addWidget(c)
        return c

    def scale(self, name, lo, hi, val, unit, action):
        line = row()
        line.addWidget(label(name))
        line.addStretch()
        txt = label(f"{val}{unit}", "value")
        line.addWidget(txt)
        self.box.addLayout(line)
        def change(v):
            txt.setText(f"{v}{unit}")
            action(v)
        slider = Slider(lo, hi, val, change)
        slider.setAccessibleName(name)
        self.box.addWidget(slider)
        return slider
