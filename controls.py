from PySide6.QtCore import Qt, QSize, QPoint, QPointF, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QLinearGradient, QRadialGradient, QPainterPath
from PySide6.QtWidgets import (QFrame, QLabel, QPushButton, QSlider, QWidget, QHBoxLayout,
                               QVBoxLayout, QComboBox)
from art import MINT, WHITE, FADED, icon

STYLE = """
QWidget { color:#e9eff8; font: 14px "Segoe UI"; }
#root { background:#070e1c; }
#screen { background:black; }
#title { font-size:18px; font-weight:650; color:#f6fbff; }
#filename { font-size:13px; color:#d5e0ee; }
#clock { color:#deedf9; font:600 13px "Segoe UI"; }
#muted { font-size:13px; color:#bac9dc; }
#hint { font-size:14px; color:#e2edf9; font-weight:500; }
#head { font-size:18px; font-weight:600; }
#value { color:#70ebcd; font-weight:600; }
#task { background:rgba(9,24,44,210); border:1px solid rgba(202,239,255,42); border-radius:14px; }
#panel, QMenu { background:qlineargradient(x1:0,y1:0,x2:0.65,y2:1,stop:0 rgba(32,54,78,246),stop:1 rgba(11,21,41,244)); border:1px solid rgba(202,239,255,68); border-radius:18px; }
QMenu { padding:7px; }
QMenu::item { padding:9px 22px; border-radius:6px; }
QMenu::item:selected { background:#29384e; }
QMenu::item:disabled { color:#8894aa; }
QMenu::separator { background:#324057; height:1px; margin:5px; }
QPushButton { background:transparent; border:none; border-radius:8px; padding:0px; }
QPushButton:hover { background:rgba(210,240,255,36); border:1px solid rgba(225,250,255,42); }
QPushButton:pressed { background:rgba(224,246,255,62); }
QPushButton:disabled { color:#72839c; }
QPushButton#on { background:rgba(77,244,215,34); border:1px solid rgba(104,255,229,70); color:#70ebcd; }
QPushButton#on:hover { background:#21454b; }
QPushButton#quit:hover { background:#bc3452; }
QPushButton#primary, QPushButton#play { color:#092329; background:qlineargradient(x1:0,y1:0,x2:.8,y2:1,stop:0 #b8ffec,stop:.52 #66f1d5,stop:1 #47cde5); border:1px solid #c0fff3; font-weight:650; border-radius:11px; }
QPushButton#play { border-radius:26px; }
QPushButton#open { color:white; background:qlineargradient(x1:0,y1:0,x2:0.2,y2:1,stop:0 rgba(170,245,255,73),stop:1 rgba(119,168,217,44)); border:1px solid rgba(219,250,255,130); border-top-color:rgba(236,255,255,200); font-weight:600; font-size:16px; border-radius:26px; }
QPushButton#open:hover { background:rgba(107,244,223,80); border-color:#aefcf0; }
QPushButton#primary:hover, QPushButton#play:hover { background:#9cf8df; }
QPushButton#primary:pressed, QPushButton#play:pressed { background:#49ceb9; }
QPushButton#secondary { border:1px solid rgba(195,237,255,60); background:rgba(160,207,255,19); font-weight:550; }
QPushButton#secondary:hover { background:#2c3950; }
QPushButton#primary:disabled { background:#314654; color:#9cb5bb; }
QComboBox, QDoubleSpinBox { background:rgba(5,14,30,130); padding:7px 10px; border:1px solid rgba(202,239,255,49); border-radius:9px; }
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


class GlassDock(QWidget):
    """Translucent surface with a fine reflected rim around the transport controls."""
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(16.5, 6.5, -16.5, -14.5)
        glass = QLinearGradient(r.topLeft(), r.bottomRight())
        for t, color in [(0,"#bb25415c"),(.38,"#b9142c45"),(.7,"#c417263f"),(1,"#b5313955")]:
            glass.setColorAt(t,QColor(color))
        rim = QLinearGradient(r.topLeft(), r.bottomLeft())
        rim.setColorAt(0,QColor(200,242,255,108))
        rim.setColorAt(.32,QColor(200,242,255,41))
        rim.setColorAt(1,QColor(200,242,255,57))
        p.setBrush(glass)
        p.setPen(QPen(rim,1))
        p.drawRoundedRect(r,24,24)
        p.setPen(Qt.NoPen)
        for radius, alpha in [(43,45),(33,38)]:
            center = QPointF(r.center().x(), self.height()-52)
            glow = QRadialGradient(center, radius)
            glow.setColorAt(0,QColor(56,250,231,alpha))
            glow.setColorAt(1,QColor(56,250,231,0))
            p.setBrush(glow)
            p.drawEllipse(center, radius, radius)
        p.end()


class TimeBubble(QWidget):
    def __init__(self, slider):
        super().__init__(slider, Qt.ToolTip | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet("font:600 13px 'Segoe UI'; color:white;")

    def display(self, pos, text):
        self.text = text
        self.resize(self.fontMetrics().horizontalAdvance(text)+28, 38)
        self.move(pos.x()-self.width()//2, pos.y()-self.height()-12)
        self.update()
        self.show()

    def paintEvent(self,e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        path = QPainterPath()
        path.addRoundedRect(QRectF(1,1,w-2,30),12,12)
        tip = QPainterPath()
        tip.moveTo(w/2-6,30)
        tip.lineTo(w/2,36)
        tip.lineTo(w/2+6,30)
        tip.closeSubpath()
        p.setPen(QPen(QColor(160,239,244,148),1))
        g = QLinearGradient(0,0,0,36)
        g.setColorAt(0,QColor(38,70,94,248))
        g.setColorAt(1,QColor(11,28,49,248))
        p.setBrush(g)
        p.drawPath(path.united(tip))
        p.setPen(QColor("#f1ffff"))
        p.drawText(0,0,w,31,Qt.AlignCenter,self.text)
        p.end()


class Slider(QSlider):
    def __init__(self, lo, hi, value, change, duration=None):
        super().__init__(Qt.Horizontal)
        self.setCursor(Qt.PointingHandCursor)
        self.setRange(lo, hi)
        self.setValue(value)
        self.setFixedHeight(34 if duration else 23)
        self.setFocusPolicy(Qt.NoFocus)
        self.setMouseTracking(True)
        self.duration = duration
        self.change = change
        self.hover = None
        self.bubble = TimeBubble(self) if duration else None

    def x_for(self, value):
        return 9 + (self.width()-18)*(value-self.minimum())/(self.maximum()-self.minimum())

    def at(self, e):
        f = max(0, min(1,(e.position().x()-9)/max(1,self.width()-18)))
        return round(self.minimum()+f*(self.maximum()-self.minimum()))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        y = self.height()/2
        x = self.x_for(self.value())
        active = self.hover is not None or self.isSliderDown()
        thickness = (7 if active else 5) if self.duration else (5 if active else 4)

        def bar(end, color):
            if end > 9:
                p.setPen(QPen(color, thickness, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(9,y), QPointF(end,y))
        bar(self.width()-9,QColor(196,221,248,55))
        if self.hover is not None and self.duration:
            bar(self.x_for(self.hover), QColor(210,247,255,85))
        fill = QLinearGradient(9,0,max(10,x),0)
        fill.setColorAt(0,QColor("#52b7ff") if self.duration else QColor("#38d6cf"))
        fill.setColorAt(1,QColor(MINT))
        bar(x,fill)
        p.setPen(Qt.NoPen)
        if self.hover is not None and self.duration:
            p.setBrush(QColor(233,255,255,235))
            p.drawEllipse(QPointF(self.x_for(self.hover),y),3,3)
        knob = QPointF(x,y)
        r = (7 if active else 6) if self.duration else (6 if active else 5)
        if active:
            p.setBrush(QColor(92,248,224,55))
            p.drawEllipse(knob,r+5,r+5)
        p.setBrush(QColor("#f0fffc" if active or self.duration else MINT))
        p.drawEllipse(knob,r,r)
        p.end()

    def preview(self, value):
        self.hover = value
        if self.duration and self.duration():
            sec = self.duration()*value/self.maximum()
            self.bubble.display(self.mapToGlobal(QPoint(round(self.x_for(value)),self.height()//2)),stamp(sec))
        self.update()

    def mousePressEvent(self, e):
        if e.button()==Qt.LeftButton and (not self.duration or self.duration()):
            self.setSliderDown(True)
            self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        v = self.at(e)
        if self.isSliderDown():
            self.setValue(v)
            if not self.duration:
                self.change(v)
        self.preview(v)

    def mouseReleaseEvent(self, e):
        if self.isSliderDown() and e.button()==Qt.LeftButton:
            self.setValue(self.at(e))
            self.setSliderDown(False)
            self.change(self.value())
            if not self.rect().contains(e.position().toPoint()):
                self.clear_preview()

    def clear_preview(self):
        self.hover = None
        if self.bubble:
            self.bubble.hide()
        self.update()

    def leaveEvent(self, e):
        if not self.isSliderDown():
            self.clear_preview()
        super().leaveEvent(e)

    def hideEvent(self, e):
        self.clear_preview()
        super().hideEvent(e)

    def wheelEvent(self, e):
        if not self.duration:
            self.setValue(self.value() + (2 if e.angleDelta().y()>0 else -2))
            self.change(self.value())
        else:
            e.ignore()


class Landscape(QWidget):
    def __init__(self, open_file):
        super().__init__()
        box = QVBoxLayout(self)
        box.setSpacing(0)
        box.addStretch(51)
        self.mark = label("")
        self.mark.setPixmap(icon("brand").pixmap(QSize(104,104),self.devicePixelRatioF()))
        self.mark.setAttribute(Qt.WA_TransparentForMouseEvents)
        box.addWidget(self.mark,0,Qt.AlignCenter)
        box.addSpacing(25)
        self.open = button("folder", open_file, "Ctrl + O", 21, 196, 52, WHITE,
                           "  Open file", "open")
        self.info = label("or drop a video or audio file here", "hint")
        self.info.setAttribute(Qt.WA_TransparentForMouseEvents)
        box.addWidget(self.open, 0, Qt.AlignCenter)
        box.addSpacing(12)
        box.addWidget(self.info, 0, Qt.AlignCenter)
        box.addStretch(49)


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
        line.addWidget(button("close", self.close, "Close", 18, 26, 26, FADED))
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
