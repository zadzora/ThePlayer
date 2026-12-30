from PySide6.QtCore import Qt, QSize, QPoint, QPointF, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QLinearGradient, QPainterPath
from PySide6.QtWidgets import (QFrame, QLabel, QPushButton, QSlider, QWidget, QHBoxLayout,
                               QVBoxLayout, QComboBox, QGraphicsDropShadowEffect,
                               QListWidget, QListWidgetItem, QAbstractItemView)
from art import WHITE, FADED, ACCENT, icon, scenery

STYLE = """
QWidget { color:white; font: 14px "Segoe UI"; }
#root { background:#101132; }
#screen { background:black; }
#overlay #header {
    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 rgba(0,0,0,160),
               stop:.46 rgba(0,0,0,105),stop:1 rgba(0,0,0,0));
}
QPushButton#caption, QPushButton#quit {
    font:10px "Segoe MDL2 Assets"; border-radius:0; padding:0;
}
QPushButton#quit:hover { background:#c42b1c; }
QPushButton#quit:pressed { background:#a5261c; }
#title { font-size:35px; font-weight:650; letter-spacing:-1px; }
#filename { font-size:14px; font-weight:600; }
#clock { color:#f6f7ff; font-weight:600; font-size:13px; }
#muted { font-size:13px; color:#d5dcf4; }
#hint { font-size:14px; color:#e4e6ff; }
#head { font-size:19px; font-weight:600; }
#value { color:#a7eaff; font-weight:600; }
#notice { color:white; font-weight:600; }
#task {
    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 rgba(43,47,58,197),stop:1 rgba(9,11,18,177));
    border:1px solid rgba(255,255,255,62); border-top-color:rgba(255,255,255,105); border-radius:19px;
}
#panel, QMenu {
    background:qlineargradient(x1:0,y1:0,x2:.8,y2:1,stop:0 rgba(53,66,117,248),
               stop:.45 rgba(29,31,66,246),stop:1 rgba(52,36,85,246));
    border:1px solid rgba(229,234,255,98); border-top-color:rgba(255,255,255,170); border-radius:22px;
}
QMenu { padding:7px; border-radius:16px; }
QMenu::item { padding:9px 22px; border-radius:9px; }
QMenu::item:selected { background:rgba(129,154,255,110); }
QMenu::item:disabled { color:#adb6d8; }
QMenu::separator { background:rgba(255,255,255,40); height:1px; margin:5px; }
QPushButton { background:transparent; border:none; border-radius:15px; padding:0px; }
QPushButton:hover { background:rgba(241,246,255,36); }
QPushButton:pressed { background:rgba(224,235,255,65); }
QPushButton:disabled { color:#9098be; }
QPushButton#on { background:rgba(139,222,255,49); border:1px solid rgba(204,244,255,92); border-radius:19px; }
QPushButton#on:hover { background:rgba(152,225,255,81); }
QPushButton#primary, QPushButton#play {
    color:#1c2045; font-weight:650; border-radius:20px; border:1px solid white;
    background:qlineargradient(x1:.15,y1:0,x2:.65,y2:1,stop:0 #ffffff,stop:.6 #e6f4ff,stop:1 #ddd7ff);
}
QPushButton#play { border-radius:27px; }
QPushButton#primary:hover, QPushButton#play:hover { background:white; }
QPushButton#primary:pressed, QPushButton#play:pressed { background:#b9c9ff; }
QPushButton#open { background:transparent; font-weight:600; font-size:17px; }
QPushButton#secondary {
    border:1px solid rgba(235,243,255,55); border-top-color:rgba(255,255,255,96);
    background:rgba(212,224,255,26); font-weight:550; border-radius:17px;
}
QPushButton#secondary:hover { background:rgba(217,222,255,46); }
QPushButton#secondary:pressed { background:rgba(130,152,255,55); }
QPushButton#primary:disabled { background:#42496b; color:#b3b8d7; }
QComboBox, QDoubleSpinBox {
    background:rgba(9,12,45,95); padding:7px 10px; border:1px solid rgba(231,233,255,61); border-radius:11px;
}
QComboBox:hover, QDoubleSpinBox:hover { border-color:rgba(230,235,255,125); }
QComboBox::drop-down { border:none; width:30px; }
QComboBox QAbstractItemView { background:#232645; selection-background-color:#4b558d; padding:4px; outline:0; }
#trackMenu {
    background:qlineargradient(x1:0,y1:0,x2:.8,y2:1,stop:0 #303962,stop:.55 #222748,stop:1 #292449);
    border:1px solid rgba(212,224,255,90); border-radius:17px;
}
#trackList { background:transparent; border:none; padding:0; outline:0; }
#trackList::item { border-radius:10px; background:transparent; }
#trackList::item:hover { background:rgba(222,231,255,23); }
#trackList::item:selected { background:rgba(153,187,255,44); }
#trackList QScrollBar:vertical { width:6px; background:transparent; }
#trackList QScrollBar::handle:vertical { background:rgba(216,226,255,110); border-radius:3px; min-height:24px; }
#trackList QScrollBar::add-line:vertical, #trackList QScrollBar::sub-line:vertical { height:0; }
#trackList QScrollBar::add-page:vertical, #trackList QScrollBar::sub-page:vertical { background:transparent; }
#trackDetail { color:#b8c5e8; font-size:12px; }
#deleteTrack { border-radius:13px; background:rgba(226,233,255,18); }
#deleteTrack:hover, #deleteTrack:focus { background:rgba(246,90,121,175); }
#deleteTrack:pressed { background:#b33558; }
QToolTip { color:white; background:#25284b; border:1px solid #5b628c; padding:4px; }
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
    b = OpenButton(text) if style == "open" else QPushButton(text)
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


def action_button(text, action, style="secondary", height=38):
    return button(None, action, width=0, height=height, text=text, style=style)


def shadow(widget, radius, offset, alpha):
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(radius)
    effect.setOffset(0, offset)
    effect.setColor(QColor(3, 5, 39, alpha))
    widget.setGraphicsEffect(effect)


class Backdrop:
    """Share the same crop between the wallpaper and its frosted surfaces."""
    def __init__(self):
        self.wallpaper = scenery()
        self.frost = self.wallpaper.scaledToWidth(40, Qt.SmoothTransformation)

    def draw(self, painter, window, area, frosted=False):
        image = self.frost if frosted else self.wallpaper
        if image.isNull():
            return
        scale = max(window.width()/image.width(), window.height()/image.height())
        origin = QPointF(image.width()/2, image.height()/2) - window.center()/scale
        source = QRectF(origin + area.topLeft()/scale, area.size()/scale)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawPixmap(area, image, source)


class Glass(QWidget):
    """Frost the home wallpaper or let the actual movie show through."""
    def __init__(self, backdrop, dock=False):
        super().__init__()
        self.backdrop = backdrop
        self.dock = dock

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(.75,.75,-.75,-.75)
        radius = 34 if self.dock else r.height()/2
        path = QPainterPath()
        path.addRoundedRect(r, radius, radius)
        p.save()
        p.setClipPath(path)
        video = isinstance(self.window(), VideoOverlay)
        if video:
            p.fillRect(r, QColor(9,11,18,162 if self.dock else 112))
        else:
            origin = self.mapTo(self.window(), QPoint(0,0))
            window = QRectF(self.window().rect()).translated(-origin)
            self.backdrop.draw(p, window, r, frosted=True)
            p.fillRect(r, QColor(9,12,50,126 if self.dock else 90))
        shine = QLinearGradient(r.topLeft(), r.bottomLeft())
        for stop, alpha in [(0,76),(.06,51),(.46,27),(.86,18),(1,39)]:
            shine.setColorAt(stop, QColor(236,245,255,alpha//2 if video else alpha))
        p.fillRect(r, shine)
        p.restore()
        rim = QLinearGradient(r.topLeft(), r.bottomLeft())
        for stop, alpha in [(0,205),(.22,94),(.62,45),(1,120)]:
            rim.setColorAt(stop, QColor(246,250,255,alpha//2 if video else alpha))
        p.setPen(QPen(rim,1.25))
        p.drawPath(path)
        p.end()


class VideoOverlay(QWidget):
    """Owned transparent window above mpv's native child, without taking focus."""
    def __init__(self, player):
        super().__init__(player, Qt.Tool | Qt.FramelessWindowHint |
                         Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint)
        self.setObjectName("overlay")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAcceptDrops(True)
        box = QVBoxLayout(self)
        box.setContentsMargins(0,0,0,0)
        box.setSpacing(0)
        box.addStretch()

    def wheelEvent(self, event):
        self.parentWidget().wheelEvent(event)

    def dragEnterEvent(self, event):
        self.parentWidget().dragEnterEvent(event)

    def dropEvent(self, event):
        self.parentWidget().dropEvent(event)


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
        p.setPen(QPen(QColor(218,222,255,140),1))
        g = QLinearGradient(0,0,0,36)
        g.setColorAt(0,QColor(68,76,138,248))
        g.setColorAt(1,QColor(29,29,69,248))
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
        self.sliderReleased.connect(lambda: self.change(self.value()))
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
        bar(self.width()-9,QColor(238,241,255,74))
        if self.hover is not None and self.duration:
            bar(self.x_for(self.hover), QColor(210,247,255,85))
        fill = QLinearGradient(9,0,max(10,x),0)
        fill.setColorAt(0,QColor("#85f1ff"))
        if self.duration:
            fill.setColorAt(.52,QColor("#b1caff"))
            fill.setColorAt(1,QColor("#ffc4fc"))
        else:
            fill.setColorAt(1,QColor(WHITE))
        bar(x,fill)
        p.setPen(Qt.NoPen)
        if self.hover is not None and self.duration:
            p.setBrush(QColor(233,255,255,235))
            p.drawEllipse(QPointF(self.x_for(self.hover),y),3,3)
        knob = QPointF(x,y)
        r = (7 if active else 6) if self.duration else (6 if active else 5)
        if active:
            p.setBrush(QColor(219,232,255,65))
            p.drawEllipse(knob,r+5,r+5)
        p.setBrush(QColor(WHITE))
        p.drawEllipse(knob,r,r)
        p.end()

    def preview(self, value):
        self.hover = value
        if self.duration and self.duration():
            sec = self.duration()*value/self.maximum()
            text = stamp(sec)
            if self.isSliderDown():
                seconds, ms = divmod(round(sec*1000),1000)
                text = f"{stamp(seconds)}.{ms:03}"
            self.bubble.display(self.mapToGlobal(QPoint(round(self.x_for(value)),self.height()//2)),text)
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
            if not self.rect().contains(e.position().toPoint()):
                self.clear_preview()
            elif self.duration:
                self.preview(self.value())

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
        if self.duration:
            self.setSliderDown(False)
        self.clear_preview()
        super().hideEvent(e)

    def wheelEvent(self, e):
        if not self.duration:
            self.setValue(self.value() + (2 if e.angleDelta().y()>0 else -2))
            self.change(self.value())
        else:
            e.ignore()


class BrandMark(QWidget):
    def __init__(self):
        super().__init__()
        self.logo = icon("brand")
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        shadow(self, 28, 9, 115)

    def sizeHint(self):
        return QSize(108,108)

    def paintEvent(self, e):
        p = QPainter(self)
        side = min(self.width(),self.height())
        self.logo.paint(p, (self.width()-side)//2, 0, side, side)
        p.end()


class OpenButton(QPushButton):
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1,1,-1,-1)
        tint = QLinearGradient(r.topLeft(),r.bottomRight())
        tint.setColorAt(0,QColor(100,226,255,110))
        tint.setColorAt(.55,QColor(164,173,255,62))
        tint.setColorAt(1,QColor(254,154,255,105))
        p.setPen(Qt.NoPen)
        p.setBrush(tint)
        p.drawRoundedRect(r,26,26)
        light = QLinearGradient(r.topLeft(),r.bottomLeft())
        intensity = .4 if self.isDown() else 1.65 if self.underMouse() else 1
        for stop, alpha in [(0,113),(.12,51),(.56,10),(.82,18),(1,68)]:
            light.setColorAt(stop,QColor(255,255,255,round(alpha*intensity)))
        p.setBrush(light)
        edge = QLinearGradient(r.topLeft(),r.bottomLeft())
        edge.setColorAt(0,QColor(255,255,255,235))
        edge.setColorAt(.54,QColor(211,226,255,96))
        edge.setColorAt(1,QColor(250,237,255,185))
        p.setPen(QPen(edge,1.4))
        p.drawRoundedRect(r,26,26)
        p.end()
        super().paintEvent(e)


class Home(QWidget):
    def __init__(self, open_file):
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(8,20,8,16)
        box.setSpacing(0)
        box.addStretch(56)
        self.mark = BrandMark()
        box.addWidget(self.mark,0,Qt.AlignCenter)
        box.addSpacing(8)
        self.title = label("ThePlayer", "title")
        self.title.setAttribute(Qt.WA_TransparentForMouseEvents)
        box.addWidget(self.title,0,Qt.AlignCenter)
        box.addSpacing(24)
        self.open = button(None, open_file, "Open file  ·  Ctrl + O", width=198, height=54,
                           text="Open file", style="open")
        shadow(self.open, 20, 6, 90)
        self.info = label("or drop a video or audio file here", "hint")
        self.info.setAttribute(Qt.WA_TransparentForMouseEvents)
        box.addWidget(self.open, 0, Qt.AlignCenter)
        box.addSpacing(12)
        box.addWidget(self.info, 0, Qt.AlignCenter)
        box.addStretch(44)

    def set_audio(self, name=None):
        self.open.setVisible(name is None)
        self.info.setVisible(name is None)
        title = self.title.fontMetrics().elidedText(name, Qt.ElideMiddle, 660) if name else "ThePlayer"
        self.title.setText(title)


class Choice(QComboBox):
    def __init__(self):
        super().__init__()
        self.arrow = icon("arrow", 18, FADED)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        self.arrow.paint(p, self.width()-26, (self.height()-18)//2, 18, 18)
        p.end()


class SubtitleChoice(Choice):
    """Keep the combo's keyboard controls, with a separate button for deletion."""
    def __init__(self, remove):
        super().__init__()
        self.remove = remove
        self.setAccessibleName("Subtitle track")
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.add_track("no", "Off")

    def add_track(self, sid, title, detail="", generated=False):
        text = f"{title}  ·  {detail}" if detail else title
        self.addItem(self.fontMetrics().elidedText(text, Qt.ElideMiddle, 238), sid)
        self.setItemData(self.count()-1, (title, detail, generated), Qt.UserRole+1)

    def showPopup(self):
        menu = QWidget(self, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WA_TranslucentBackground)
        menu.setAttribute(Qt.WA_DeleteOnClose)
        body = QFrame()
        body.setObjectName("trackMenu")
        row(menu).addWidget(body)
        view = QListWidget()
        view.setObjectName("trackList")
        view.setCursor(Qt.PointingHandCursor)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        view.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        row(body, margins=(7,7,7,7)).addWidget(view)
        width = self.width() + 40
        bounds = self.screen().availableGeometry().adjusted(6,6,-6,-6)
        height = min(16 + min(self.count(), 9)*38, bounds.height())
        menu.setFixedSize(width, height)

        def select(item):
            index = view.row(item)
            menu.close()
            self.setCurrentIndex(index)
            self.activated.emit(index)

        def discard(index):
            menu.close()
            self.remove(self.itemData(index))

        for i in range(self.count()):
            title, detail, generated = self.itemData(i, Qt.UserRole+1)
            item = QListWidgetItem(view)
            item.setSizeHint(QSize(0,38))
            item.setData(Qt.AccessibleTextRole, self.itemText(i))
            item.setToolTip(title)
            entry = QWidget()
            line = row(entry, 8, (9,0,6,0))
            current = i == self.currentIndex()
            mark = label("", "trackDetail")
            mark.setFixedWidth(18)
            mark.setAlignment(Qt.AlignCenter)
            if current or generated:
                mark.setPixmap(icon("check" if current else "ai", 18, ACCENT).pixmap(18,18))
            elif i:
                mark.setText(str(self.itemData(i)))
            line.addWidget(mark)
            name = label("", "value" if current else "")
            line.addWidget(name, 1)
            if detail:
                line.addWidget(label(detail, "trackDetail"))
            if generated:
                delete = button("close", lambda i=i: discard(i), f"Delete {title}", 17, 26, 26,
                                style="deleteTrack")
                delete.setFocusPolicy(Qt.TabFocus)
                line.addWidget(delete)
            available = width - 26 - line.sizeHint().width()
            name.setText(name.fontMetrics().elidedText(title, Qt.ElideMiddle, available))
            view.setItemWidget(item, entry)
        view.setCurrentRow(self.currentIndex())
        view.itemClicked.connect(select)
        view.itemActivated.connect(select)
        pos = self.mapToGlobal(QPoint(-20, self.height()+5))
        if pos.y() + height > bounds.bottom():
            pos.setY(self.mapToGlobal(QPoint(0,-height-5)).y())
        menu.move(max(bounds.left(), min(pos.x(), bounds.right()-width)),
                  max(bounds.top(), min(pos.y(), bounds.bottom()-height)))
        menu.show()
        view.setFocus()
        view.scrollToItem(view.currentItem())


class Panel(QFrame):
    def __init__(self, parent, title, width=338):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setFixedWidth(width+24)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.body = QFrame(self)
        self.body.setObjectName("panel")
        row(self, margins=(12,10,12,16)).addWidget(self.body)
        shadow(self.body, 23, 5, 125)
        self.box = QVBoxLayout(self.body)
        self.box.setContentsMargins(20,18,20,20)
        self.box.setSpacing(12)
        line = row()
        line.addWidget(label(title, "head"))
        line.addStretch()
        line.addWidget(button("close", self.close, "Close", 18, 26, 26, FADED))
        self.box.addLayout(line)

    def show_at(self, anchor):
        self.anchor = anchor
        self.adjustSize()
        pos = anchor.mapToGlobal(QPoint(anchor.width(), 0))
        bounds = anchor.screen().availableGeometry()
        x = max(bounds.left()+5, min(pos.x()-self.width()+12, bounds.right()-self.width()-6))
        y = max(bounds.top()+4, pos.y()-self.height())
        self.move(x, y)
        self.show()

    def note(self, text):
        v = label(text, "muted")
        v.setWordWrap(True)
        self.box.addWidget(v)
        return v

    def choice(self, name, items, current, action=None):
        self.box.addWidget(label(name, "muted"))
        c = Choice()
        c.setAccessibleName(name)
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
