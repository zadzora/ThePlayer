"""Original scalable artwork for the idle screen and controls."""
from random import Random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QIcon, QImage, QLinearGradient, QPainter,
                           QPixmap, QPolygonF, QRadialGradient)
from PySide6.QtSvg import QSvgRenderer

MINT = "#70ebcd"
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
    "brand": '<path stroke="none" fill="#418aab" d="M8 3Q8 0 11 2L23 10Q25 12 23 14L11 22Q8 24 8 21Z"/><path fill="#70ebcd" stroke="none" d="M2 3Q2 0 5 2L17 10Q19 12 17 14L5 22Q2 24 2 21Z"/><path stroke="none" fill="#10232e" d="M8 8L14 12 8 16Z"/>',
}


def icon(key, size=22, color=WHITE):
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
    r = Random(749)
    img = QImage(2400, 1200, QImage.Format_RGB32)
    p = QPainter(img)
    p.scale(2, 2)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)

    def gradient(y, end, stops):
        g = QLinearGradient(0, y, 0, end)
        for t, color in stops:
            g.setColorAt(t, QColor(color))
        p.fillRect(QRectF(0, y, 1200, end-y), g)

    def glow(x, y, size, color, alpha):
        g = QRadialGradient(x, y, size)
        c = QColor(color)
        c.setAlpha(alpha)
        g.setColorAt(0, c)
        c.setAlpha(0)
        g.setColorAt(1, c)
        p.fillRect(QRectF(x-size, y-size, size*2, size*2), g)

    def polygon(pts, color):
        p.setBrush(QColor(color))
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))

    gradient(0, 450, [(0, "#090f21"), (.44, "#16294a"), (.74, "#355879"),
                      (.9, "#7796ae"), (1, "#f5b69a")])
    glow(956, 380, 385, "#62cdea", 48)
    for _ in range(720):
        x, y = r.uniform(0, 1200), r.uniform(0, 335)
        s = r.uniform(.25, 1.15)
        c = QColor("#ecffff")
        c.setAlpha(int(r.randint(45, 205)*(1-y/360)))
        p.setBrush(c)
        p.drawEllipse(QPointF(x, y), s, s)
        if s > 1.09:
            glow(x, y, 6, "#bfeaff", 80)
    for size, alpha in [(158, 36), (77, 43), (46, 65)]:
        glow(903, 166, size, "#d5fff9", alpha)
    p.setBrush(QColor("#e2f8f4"))
    p.drawEllipse(QPointF(903, 166), 27, 27)
    for _ in range(36):
        x, y = r.random()*1200, r.uniform(224, 390)
        w = r.uniform(25, 165)
        polygon([(x-w, y), (x, y-r.random()*4), (x+w, y-1), (x+.2*w, y+1.5)], "#0937afce")
    gradient(439, 600, [(0, "#547794"), (.23, "#294763"), (.7, "#11233c"), (1, "#0b1325")])
    for _ in range(1600):
        x, y = r.random()*1200, r.uniform(439, 600)
        p.fillRect(QRectF(x, y, r.random()*48, r.uniform(.35, 1.1)),
                   QColor(r.choice(["#1723344d", "#1255859e", "#17071022"])))
    for _ in range(175):
        y = r.uniform(439, 580)
        k = (y-439)/141
        p.fillRect(QRectF(r.gauss(900, 12+30*k), y, r.uniform(2, 12+35*k), r.uniform(.4, 1.5)),
                   QColor(167, 224, 241, int(r.uniform(15, 110)*(1-k))))

    def ridge(anchors, color, bottom, rough):
        def points(a, b, d):
            if b[0]-a[0] < 2:
                return [a]
            mid = ((a[0]+b[0])/2, (a[1]+b[1])/2+r.uniform(-d, d))
            return points(a, mid, d*.62) + points(mid, b, d*.62)
        path = []
        for a,b in zip(anchors, anchors[1:]):
            path += points(a, b, rough)
        polygon(path + [anchors[-1], (anchors[-1][0], bottom), (anchors[0][0], bottom)], color)
        return path

    ridge([(0,310),(110,326),(290,273),(342,328),(401,310),(531,390),(632,371),(692,349),
           (733,373),(850,320),(892,338),(975,289),(1120,358),(1200,350)], "#456487", 439, 18)
    ridge([(0,292),(112,313),(203,271),(262,311),(351,369),(400,346),(549,401),(676,418),
           (828,365),(900,396),(1009,336),(1100,325),(1200,265)], "#304d70", 440, 17)
    ridge([(0,268),(68,300),(151,336),(233,323),(410,399),(523,414),(660,441)], "#1d3755", 443, 12)
    ridge([(638,443),(810,404),(893,410),(1026,365),(1200,269)], "#1e3b57", 444, 10)
    glow(626, 432, 210, "#8dc1cc", 47)

    def pine(x,y,h,color):
        w = h * r.uniform(.095,.17)
        left, right = [], []
        for i in range(1, 21):
            t = i/22
            for sign, side in ((-1,left), (1,right)):
                width = w * (t**.8)*r.uniform(.7,1.22)
                side.extend([(x+width*sign*.44, y-h+t*h-5*t), (x+width*sign, y-h+t*h)])
        polygon([(x,y-h)]+left+[(x,y)]+right[::-1], color)

    for anchors, col, floor in [
        ([(0,295),(210,376),(367,428),(515,449)], "#122940", 450),
        ([(775,451),(951,431),(1092,396),(1200,348)], "#11293e", 452),
        ([(0,356),(162,406),(281,451),(414,468)], "#0b1c31", 470),
        ([(896,473),(1040,458),(1200,366)], "#0a1c30", 474),
        ([(0,421),(154,467),(314,535),(427,575),(501,601)], "#080f1e", 601),
        ([(728,601),(977,520),(1109,469),(1200,411)], "#080f1e", 601)]:
        path = ridge(anchors, col, floor, 7)
        for x,y in path:
            k = abs(x-600)/600
            h = r.uniform(6, 48 if floor < 590 else 135) * k**3
            pine(x,y+3,h+4,col)
    for x,y,h in [(40,532,328),(90,557,275),(192,550,182),(1120,541,238),(1185,521,366),(1044,549,144)]:
        pine(x,y,h,"#080f1e")
    # Tiny cabin on the water.
    polygon([(261,466),(261,450),(273,442),(287,451),(287,467)], "#09182b")
    polygon([(258,452),(273,439),(291,452)], "#09182b")
    for x in [266,272,281]:
        p.fillRect(QRectF(x,455,3.5,5), QColor("#ffcf82"))
        glow(x,457,14,"#ff9b4e",78)
    for _ in range(36):
        p.fillRect(QRectF(r.gauss(269,6), r.uniform(471,495), r.random()*7, 1), QColor("#55ffa552"))
    p.end()
    return QPixmap.fromImage(img)
