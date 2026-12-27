from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parent
os.environ["PATH"] = str(ROOT) + os.pathsep + os.environ["PATH"]
if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--worker":
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    import captions
    raise SystemExit(captions.main(sys.argv[2]))

import shutil
import time
import mpv
from PySide6.QtCore import Qt, QTimer, QSettings, QEvent, Signal, QPoint
from PySide6.QtGui import QCursor, QShortcut, QKeySequence
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QStackedWidget,
                               QMenu, QFileDialog, QDoubleSpinBox, QSizePolicy)

from art import icon, MINT, WHITE, FADED
from controls import STYLE, Panel, Landscape, Slider, button, row, label, stamp
from sound import filters
from jobs import Jobs

SUBS = (".srt", ".ass", ".ssa", ".vtt")
FORMATS = ("*.mp4 *.mkv *.m4v *.mov *.avi *.wmv *.webm *.flv *.mpg *.mpeg *.ts *.m2ts *.mts "
           "*.vob *.ogv *.3gp *.asf *.mxf *.mp3 *.m4a *.aac *.flac *.wav *.ogg *.opus *.wma *.aiff *.ac3 *.ape")
LANGUAGES = [("Slovenčina","sk"), ("Čeština","cs"), ("Angličtina","en"), ("Nemčina","de"),
             ("Poľština","pl"), ("Maďarčina","hu"), ("Francúzština","fr"), ("Španielčina","es"),
             ("Taliančina","it"), ("Portugalčina","pt"), ("Holandčina","nl"), ("Ukrajinčina","uk"),
             ("Ruština","ru"), ("Rumunčina","ro"), ("Chorvátčina","hr"), ("Švédčina","sv"),
             ("Turečtina","tr"), ("Japončina","ja"), ("Kórejčina","ko"), ("Čínština","zh")]


class Player(QWidget):
    loaded = Signal()
    failed = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinMaxButtonsHint)
        self.setWindowTitle("ThePlayer")
        self.setWindowIcon(icon("brand",64))
        self.setObjectName("root")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setAcceptDrops(True)
        self.setMinimumSize(780,480)
        self.resize(1100,697)
        self.settings = QSettings("ThePlayer","ThePlayer")
        self.media = ""
        self.pending = ""
        self.duration = 0
        self.ready = self.audio_only = self.was_max = False
        self.generated = {}
        self.source = ""
        self.play_icon = ""
        self.night = self.settings.value("night",False,type=bool)
        self.sound = {k:self.settings.value(k,v,type=int) for k,v in
                      (("ceiling",-12),("strength",75),("speech",55))}
        self.recent = self.settings.value("recent",[],type=list)
        self.jobs = Jobs(self)
        self.jobs.progress.connect(self.progress)
        self.jobs.finished.connect(self.message)
        self.jobs.ready.connect(self.attach_result)
        self.hide_message = QTimer(self, singleShot=True)
        self.apply_timer = QTimer(self, singleShot=True)
        self.apply_timer.timeout.connect(self.apply_sound)
        self.click_timer = QTimer(self, singleShot=True)
        self.click_timer.timeout.connect(self.toggle)
        self.build()
        self.hide_message.timeout.connect(self.task.hide)
        self.engine = mpv.MPV(wid=str(int(self.screen_area.winId())), config=False,
                              input_default_bindings=False, input_vo_keyboard=False, input_cursor=False,
                              osc=False, osd_level=0, keep_open="yes", idle=True,
                              hwdec="auto-safe", vo="gpu-next", sub_auto="no", sub_codepage="auto",
                              volume_max=100, volume=self.volume.value(), sub_scale=self.settings.value("size",100,type=int)/100)
        self.apply_sound()
        self.loaded.connect(self.on_loaded)
        self.failed.connect(self.on_error)

        @self.engine.event_callback("file-loaded")
        def file_loaded(event):
            self.loaded.emit()

        @self.engine.event_callback("end-file")
        def file_end(event):
            if event.data.reason == 4:
                self.failed.emit()

        self.bind()
        self.last_mouse = QCursor.pos()
        self.moved = time.monotonic()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(150)
        QApplication.instance().installEventFilter(self)

    def build(self):
        main = QVBoxLayout(self)
        main.setContentsMargins(0,0,0,0)
        main.setSpacing(0)
        self.top = QWidget()
        self.top.setFixedHeight(56)
        top = row(self.top, 5, (20,0,7,0))
        logo = label("")
        logo.setPixmap(icon("brand",29).pixmap(29,29))
        top.addWidget(logo)
        top.addWidget(label("ThePlayer","title"))
        top.addSpacing(15)
        self.filename = label("","filename")
        self.filename.setAlignment(Qt.AlignCenter)
        self.filename.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        top.addWidget(self.filename,1)
        self.history = button("recent",self.recent_menu,"Nedávne súbory",19)
        top.addWidget(self.history)
        top.addWidget(button("folder", self.open_dialog, "Otvoriť súbor  ·  Ctrl + O",20))
        top.addSpacing(13)
        top.addWidget(button("min", self.showMinimized,"Minimalizovať",17,35))
        self.maximize = button("max",self.maximize_window,"Zmeniť veľkosť",17,35)
        top.addWidget(self.maximize)
        top.addWidget(button("close",self.close,"Zavrieť",19,35,34,style="quit"))
        main.addWidget(self.top)

        self.stage = QStackedWidget()
        self.land = Landscape(self.open_dialog)
        self.stage.addWidget(self.land)
        self.screen_area = QWidget()
        self.screen_area.setObjectName("screen")
        self.screen_area.setAttribute(Qt.WA_NativeWindow)
        self.screen_area.setAttribute(Qt.WA_StyledBackground)
        self.stage.addWidget(self.screen_area)
        main.addWidget(self.stage,1)
        self.task = QWidget()
        self.task.setObjectName("task")
        task = row(self.task, 10, (22,4,16,4))
        self.status = label("","value")
        self.status.setWordWrap(True)
        task.addWidget(self.status,1)
        task.addWidget(button("close",self.dismiss,"Zrušiť alebo zavrieť",17,29,29))
        main.addWidget(self.task)
        self.task.hide()

        self.bottom = QWidget()
        box = QVBoxLayout(self.bottom)
        box.setContentsMargins(22,9,22,17)
        box.setSpacing(6)
        seek = row(gap=11)
        self.elapsed = label("00:00","clock")
        self.total = label("00:00","clock")
        self.timeline = Slider(0,10000,0,self.scrub,lambda:self.duration)
        self.timeline.setAccessibleName("Pozícia")
        seek.addWidget(self.elapsed)
        seek.addWidget(self.timeline,1)
        seek.addWidget(self.total)
        box.addLayout(seek)
        strip = row(gap=0)
        left = row(gap=7)
        self.speaker = button("sound",self.mute,"Stlmiť  ·  M",21,30)
        left.addWidget(self.speaker)
        self.volume = Slider(0,100,self.settings.value("volume",75,type=int),self.set_volume)
        self.volume.setAccessibleName("Hlasitosť")
        self.volume.setFixedWidth(108)
        left.addWidget(self.volume)
        self.percent = label(f"{self.volume.value()} %","muted")
        left.addWidget(self.percent)
        left.addStretch()
        strip.addLayout(left,1)
        center = row(gap=15)
        center.addWidget(button("back",lambda:self.jump(-10),"10 sekúnd späť  ·  ←",27,42,42))
        self.play = button("play",self.toggle,"Prehrať / pauza  ·  Medzerník",21,50,50,"#092329",style="play")
        center.addWidget(self.play)
        center.addWidget(button("next",lambda:self.jump(10),"10 sekúnd dopredu  ·  →",27,42,42))
        strip.addLayout(center)
        right = row(gap=5)
        right.addStretch()
        self.cc = button("cc",self.captions_panel,"Titulky  ·  C",23)
        self.ai = button("ai",self.ai_panel,"Vytvoriť AI titulky",22)
        self.moon = button("moon",self.toggle_night,"Nočný režim  ·  N   |   Pravé tlačidlo otvorí nastavenia",22)
        self.moon.setContextMenuPolicy(Qt.CustomContextMenu)
        self.moon.customContextMenuRequested.connect(lambda _:self.audio_panel())
        self.tune = button("tune",self.audio_panel,"Zvuk a prehrávanie",21)
        self.full_btn = button("full",self.fullscreen,"Celá obrazovka  ·  F")
        for w in (self.cc,self.ai,self.moon,self.tune,self.full_btn):
            right.addWidget(w)
        strip.addLayout(right,1)
        box.addLayout(strip)
        main.addWidget(self.bottom)

    def bind(self):
        actions = {"Space":self.toggle, "Left":lambda:self.jump(-10), "Right":lambda:self.jump(10),
                   "Up":lambda:self.adjust_volume(5), "Down":lambda:self.adjust_volume(-5),
                   "M":self.mute,"F":self.fullscreen, "N":self.toggle_night,
                   "Ctrl+O":self.open_dialog,"Ctrl+T":self.add_dialog,"C":self.captions_panel,
                   "Esc":self.escape,"[":lambda:self.delay(-.1),"]":lambda:self.delay(.1)}
        for key, action in actions.items():
            QShortcut(QKeySequence(key),self,activated=action)

    def eventFilter(self, obj, e):
        kind = e.type()
        if kind == QEvent.MouseButtonPress and e.button() == Qt.LeftButton and isinstance(obj,QWidget) and obj.window() == self:
            pt = self.mapFromGlobal(e.globalPosition().toPoint())
            if not self.isMaximized() and not self.isFullScreen():
                edge = Qt.Edge(0)
                if pt.x() < 5: edge |= Qt.LeftEdge
                if pt.y() < 5: edge |= Qt.TopEdge
                if pt.x() > self.width()-6: edge |= Qt.RightEdge
                if pt.y() > self.height()-6: edge |= Qt.BottomEdge
                if edge and self.windowHandle().startSystemResize(edge):
                    return True
            if obj == self.top or (self.top.isAncestorOf(obj) and not hasattr(obj,"clicked")):
                self.windowHandle().startSystemMove()
                return True
            if obj in (self.screen_area,self.land) and self.ready:
                self.click_timer.start(QApplication.doubleClickInterval())
        if kind == QEvent.MouseButtonDblClick and e.button() == Qt.LeftButton:
            if obj in (self.screen_area,self.land) and self.ready:
                self.click_timer.stop()
                self.fullscreen()
                return True
            if obj in (self.top,self.filename):
                self.maximize_window()
                return True
        return super().eventFilter(obj,e)

    def wheelEvent(self,e):
        self.adjust_volume(3 if e.angleDelta().y()>0 else -3)

    def maximize_window(self):
        if self.isFullScreen():
            self.fullscreen()
        elif self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        self.maximize.setIcon(icon("restore" if self.isMaximized() else "max",17))

    def fullscreen(self):
        if self.isFullScreen():
            self.showMaximized() if self.was_max else self.showNormal()
            self.top.show()
        else:
            self.was_max = self.isMaximized()
            self.top.hide()
            self.showFullScreen()
        self.full_btn.setIcon(icon("exit" if self.isFullScreen() else "full"))
        self.reveal()

    def reveal(self):
        self.moved = time.monotonic()
        self.bottom.show()
        self.unsetCursor()

    def escape(self):
        if self.isFullScreen():
            self.fullscreen()
        elif self.ready:
            self.engine.pause = True

    def progress(self, text):
        self.hide_message.stop()
        self.status.setText(text)
        self.task.show()

    def message(self, text):
        if self.jobs.proc:
            return
        self.progress(text)
        self.hide_message.start(5500)

    def dismiss(self):
        self.jobs.cancel()
        self.task.hide()

    def tick(self):
        if self.last_mouse != QCursor.pos():
            self.last_mouse = QCursor.pos()
            self.reveal()
        if self.isFullScreen() and self.ready and not QApplication.activePopupWidget() and time.monotonic()-self.moved>2.7:
            if not self.timeline.isSliderDown() and not self.bottom.underMouse() and self.bottom.isVisible():
                self.bottom.hide()
                self.setCursor(Qt.BlankCursor)
        if not self.ready:
            return
        p = self.engine
        self.duration = p.duration or 0
        pos = p.time_pos or 0
        if not self.timeline.isSliderDown():
            self.timeline.setValue(round(10000*pos/self.duration) if self.duration else 0)
        else:
            pos = self.duration*self.timeline.value()/10000
        self.elapsed.setText(stamp(pos))
        self.total.setText(stamp(self.duration))
        key = "play" if p.pause or p.eof_reached else "pause"
        if key != self.play_icon:
            self.play.setIcon(icon(key,21,"#092329"))
            self.play_icon = key
        self.filename.setText(self.filename.fontMetrics().elidedText(Path(self.media).name,Qt.ElideMiddle,self.filename.width()-10))

    def toggle(self):
        if not self.ready:
            self.open_dialog()
        elif self.engine.eof_reached:
            self.engine.seek(0,"absolute","exact")
            self.engine.pause = False
        else:
            self.engine.pause = not self.engine.pause

    def jump(self, delta):
        if self.ready:
            self.engine.seek(delta,"relative","exact")

    def scrub(self, val):
        if self.ready and self.duration:
            self.engine.seek(val*self.duration/10000,"absolute","exact")
        else:
            self.timeline.setValue(0)

    def update_volume(self):
        silent = self.engine.mute or not self.volume.value()
        self.speaker.setIcon(icon("mute" if silent else "sound",21))
        self.percent.setText(f"{0 if silent else self.volume.value()} %")

    def mute(self):
        self.engine.mute = not self.engine.mute
        self.update_volume()

    def adjust_volume(self, delta):
        self.volume.setValue(self.volume.value()+delta)
        self.set_volume(self.volume.value())

    def set_volume(self, v):
        self.engine.volume = v
        self.engine.mute = False
        self.update_volume()
        self.settings.setValue("volume",v)

    def toggle_night(self):
        self.night = not self.night
        self.apply_sound()
        self.message("Nočný režim  ·  Zapnutý" if self.night else "Nočný režim  ·  Vypnutý")

    def apply_sound(self):
        graph = filters(self.night,**self.sound)
        self.engine.af = f"lavfi=[{graph}]" if graph else ""
        self.settings.setValue("night",self.night)
        self.moon.setIcon(icon("moon",22,MINT if self.night else WHITE))
        self.moon.setObjectName("on" if self.night else "")
        self.moon.style().polish(self.moon)

    def configure(self, key, v):
        self.sound[key] = v
        self.settings.setValue(key,v)
        self.apply_timer.start(110)

    def recent_menu(self):
        menu = QMenu(self)
        if not self.recent:
            menu.addAction("Zatiaľ bez histórie").setEnabled(False)
        for file in self.recent:
            action = menu.addAction(Path(file).name.replace("&","&&"))
            action.setToolTip(file)
            action.triggered.connect(lambda checked=False,path=file:self.open_media(path))
        if self.recent:
            menu.addSeparator()
            menu.addAction("Vymazať históriu",self.clear_history)
        menu.exec(self.history.mapToGlobal(QPoint(0,self.history.height())))
        menu.deleteLater()

    def clear_history(self):
        self.recent = []
        self.settings.setValue("recent",[])

    def open_dialog(self):
        path,_ = QFileDialog.getOpenFileName(self,"Otvoriť súbor",str(Path(self.media).parent) if self.media else "",
                                             f"Médiá ({FORMATS});;Všetky súbory (*)")
        if path:
            self.open_paths([path])

    def dragEnterEvent(self, e):
        if any(u.isLocalFile() for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.open_paths([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
        e.acceptProposedAction()

    def open_paths(self, paths):
        files = [str(Path(f).resolve()) for f in paths if Path(f).is_file()]
        subs = next((f for f in files if f.lower().endswith(SUBS)), "")
        movie = next((f for f in files if not f.lower().endswith(SUBS)), "")
        if movie:
            self.open_media(movie,subs)
        elif subs:
            self.add_subs(subs)
        else:
            self.message("Súbor sa nenašiel.")

    def open_media(self, path, subs=""):
        if not Path(path).is_file():
            self.message("Súbor sa nenašiel.")
            return
        self.dismiss()
        self.ready = False
        self.media = path
        self.pending = subs
        self.source = ""
        self.generated.clear()
        self.engine.sub_delay = 0
        self.stage.setCurrentWidget(self.screen_area)
        self.engine.loadfile(path)
        self.engine.pause = False

    def on_error(self):
        if self.engine.idle_active:
            self.ready = False
            self.media = ""
            self.stage.setCurrentWidget(self.land)
            self.land.open.show()
            self.land.info.setText("alebo sem presuň video či zvuk")
            self.play_icon = "play"
            self.play.setIcon(icon("play",21,"#092329"))
            self.filename.clear()
            self.timeline.setValue(0)
            self.elapsed.setText("00:00")
            self.total.setText("00:00")
            self.message("Tento súbor sa nedá prehrať.")

    def on_loaded(self):
        if not self.media or os.path.normcase(self.engine.path or "") != os.path.normcase(self.media):
            return
        self.ready = True
        self.duration = self.engine.duration or 0
        self.audio_only = not any(t["type"]=="video" and not t.get("albumart") for t in self.engine.track_list)
        if self.audio_only:
            self.land.open.hide()
            self.land.info.setText(self.fontMetrics().elidedText(Path(self.media).stem,Qt.ElideMiddle,620))
            self.stage.setCurrentWidget(self.land)
        self.recent = [self.media]+[f for f in self.recent if f!=self.media][:9]
        self.settings.setValue("recent",self.recent)
        path = Path(self.media)
        sidecar = self.pending or next((str(path.with_suffix(tag+s))
                                      for tag in ("",".sk",".slk",".cs",".en")
                                      for s in SUBS if path.with_suffix(tag+s).is_file()),"")
        if sidecar:
            self.add_subs(sidecar)
        else:
            selected = next((t for t in self.tracks("audio") if t["selected"]),None)
            if selected:
                self.jobs.restore(self.media,selected.get("ff-index"))
        self.tick()

    def closeEvent(self, event):
        QApplication.instance().removeEventFilter(self)
        self.timer.stop()
        self.apply_timer.stop()
        self.click_timer.stop()
        self.jobs.cancel()
        self.engine.terminate()
        event.accept()

    def tracks(self, kind):
        if not self.ready:
            return []
        return [t for t in self.engine.track_list if t["type"]==kind]

    def choices(self, kind):
        items = []
        for t in self.tracks(kind):
            title = t.get("title") or t.get("codec","")
            if kind=="sub":
                title = next((name for sid,name in self.generated.values() if sid==t["id"]),title)
            title = self.fontMetrics().elidedText(title,Qt.ElideMiddle,185)
            text = "  ·  ".join(str(s) for s in (t["id"], t.get("lang","").upper(), title) if s)
            items.append((text,t["id"]))
        return items

    def change_audio(self, track):
        if track != self.engine.aid:
            self.jobs.cancel()
            self.engine.aid = track

    def audio_panel(self):
        panel = Panel(self,"Zvuk a prehrávanie")
        if self.tracks("audio"):
            panel.choice("Zvuková stopa", self.choices("audio"), self.engine.aid,self.change_audio)
        panel.choice("Rýchlosť", [(f"{v:g} ×",v) for v in (.5,.75,1,1.25,1.5,1.75,2)],
                     self.engine.speed, lambda v:setattr(self.engine,"speed",v))
        def switch():
            self.toggle_night()
            toggle.setText("  Nočný režim    ·    " + ("Zapnutý" if self.night else "Vypnutý"))
        toggle = button("moon",switch,width=0,height=40,color=MINT,style="secondary",
                        text="  Nočný režim    ·    " + ("Zapnutý" if self.night else "Vypnutý"))
        panel.box.addWidget(toggle)
        panel.note("V nočnom režime sa stlmia hlasné scény a zvýrazní reč. Nižší strop znamená tichšie špičky.")
        for key, title, low, high, unit in [("ceiling","Strop špičiek",-24,-1," dBFS"),
                                            ("strength","Vyrovnanie hlasitosti",0,100," %"),
                                            ("speech","Zvýraznenie reči",0,100," %")]:
            panel.scale(title,low,high,self.sound[key],unit,lambda v,k=key:self.configure(k,v))
        panel.show_at(self.tune)

    def can_process(self):
        if not self.ready:
            self.message("Najprv otvor video alebo zvuk.")
            return False
        return True

    def add_dialog(self):
        if not self.can_process():
            return
        path,_ = QFileDialog.getOpenFileName(self,"Pridať titulky",str(Path(self.media).parent),
                                             "Titulky (*.srt *.ass *.ssa *.vtt)")
        if path:
            self.add_subs(path)

    def add_subs(self,path):
        if not self.can_process():
            return
        self.jobs.cancel()
        try:
            self.engine.sub_add(path,"select",Path(path).name)
            self.engine.sub_delay = 0
            self.source = path
            selected = next((t for t in self.tracks("audio") if t["selected"]),None)
            if not selected or not self.jobs.restore(self.media, selected.get("ff-index"), path):
                self.start_job(source=path)
        except (ValueError,RuntimeError, SystemError):
            self.message("Titulky sa nepodarilo načítať.")

    def start_job(self, source="", target="", language=""):
        selected = next((t for t in self.tracks("audio") if t["selected"]),None)
        if not selected or "ff-index" not in selected:
            self.message("Na spracovanie treba zvukovú stopu.")
            return
        try:
            self.jobs.start(self.media,selected["ff-index"],self.duration,source,target,language)
        except OSError:
            self.message("Skontroluj prístup k súborom a voľné miesto na disku.")

    def attach_result(self,path,name):
        try:
            if path in self.generated:
                self.engine.sub_reload(self.generated[path][0])
            else:
                self.engine.sub_add(path,"select",name)
                self.generated[path] = self.engine.sid,name
                self.engine.sub_delay = 0
        except (ValueError,RuntimeError,SystemError):
            self.message("Titulky sa nepodarilo zobraziť.")

    def export(self, path):
        ext = Path(path).suffix
        dest,_ = QFileDialog.getSaveFileName(self,"Uložiť titulky",
                                             str(Path(self.media).with_suffix(".ThePlayer"+ext)),
                                             f"Titulky (*{ext})")
        if dest:
            try:
                shutil.copyfile(path,dest)
                self.message("Titulky uložené.")
            except OSError:
                self.message("Titulky sa nepodarilo uložiť. Skús iný priečinok.")

    def delay(self,delta):
        if self.ready:
            self.engine.sub_delay = round(self.engine.sub_delay+delta,2)
            self.message(f"Posun titulkov  ·  {self.engine.sub_delay:+.2f} s")

    def captions_panel(self):
        self.reveal()
        panel = Panel(self,"Titulky")
        def run(action):
            panel.close()
            action()
        if not self.ready:
            panel.note("Najprv otvor film. Potom sem môžeš presunúť súbor SRT, ASS, SSA alebo VTT.")
            panel.box.addWidget(button("folder",lambda:run(self.open_dialog),width=0,height=42,
                                       color="#092329",text="  Otvoriť súbor",style="primary"))
        else:
            panel.box.addWidget(button("folder",lambda:run(self.add_dialog),width=0,height=42,
                                       color="#092329",text="  Pridať a synchronizovať",style="primary"))
            panel.note("Časovanie porovnám s rečou v zvolenej zvukovej stope. Originál ostane v zozname.")
            tracks = self.choices("sub")
            if tracks:
                def choose(v):
                    self.engine.sid = v
                    self.engine.sub_delay = 0
                    refresh()
                choice = panel.choice("Zobraziť",[("Vypnuté","no")]+tracks,self.engine.sid,choose)
                line = row()
                line.addWidget(label("Posun titulkov"))
                line.addStretch()
                delay = QDoubleSpinBox()
                delay.setRange(-3600,3600)
                delay.setSuffix(" s")
                delay.setSingleStep(.1)
                delay.setValue(self.engine.sub_delay)
                delay.valueChanged.connect(lambda v:setattr(self.engine,"sub_delay",v))
                line.addWidget(delay)
                panel.box.addLayout(line)
                panel.scale("Veľkosť",50,200,round(self.engine.sub_scale*100)," %",self.subtitle_size)
                def current():
                    return next((path for path,(sid,_) in self.generated.items() if sid==choice.currentData()),None)
                def refresh():
                    save.setEnabled(bool(current()))
                    delay.setValue(self.engine.sub_delay)
                save = button("save",lambda:run(lambda:self.export(current())),width=0,height=38,
                              text="  Uložiť vytvorené titulky",style="secondary")
                if self.generated:
                    panel.box.addWidget(save)
                    refresh()
            if self.source and not self.jobs.proc:
                panel.box.addWidget(button("recent",lambda:run(lambda:self.start_job(source=self.source)),
                                           width=0,text="  Zopakovať synchronizáciu",style="secondary"))
        panel.show_at(self.cc)

    def subtitle_size(self,v):
        self.engine.sub_scale = v/100
        self.settings.setValue("size",v)

    def ai_panel(self):
        panel = Panel(self,"AI titulky")
        panel.note("Prepis a preklad prebehnú v počítači. Zvuk sa nikam neposiela.")
        if self.jobs.proc:
            panel.note("Práve sa spracúvajú titulky.")
            panel.box.addWidget(button("stop",lambda:(panel.close(),self.jobs.cancel()),width=0,
                                       text="  Zrušiť spracovanie",style="secondary"))
        elif not self.ready:
            panel.note("Na vytvorenie titulkov otvor video alebo zvuk.")
            panel.box.addWidget(button("folder",lambda:(panel.close(),self.open_dialog()),width=0,height=42,
                                       color="#092329",text="  Otvoriť súbor",style="primary"))
        else:
            source = panel.choice("Jazyk zvuku",[("Rozpoznať automaticky","")]+LANGUAGES,"")
            target = panel.choice("Jazyk titulkov",[("Pôvodný jazyk","")]+LANGUAGES,
                                  self.settings.value("target","sk"))
            panel.note("Titulky sa budú zobrazovať postupne. Uložiť ich môžeš cez ponuku CC.")
            def run():
                self.settings.setValue("target",target.currentData())
                self.start_job(target=target.currentData(),language=source.currentData())
                panel.close()
            panel.box.addWidget(button("ai",run,width=0,height=42,text="  Vytvoriť titulky",
                                       color="#092329",style="primary"))
        panel.show_at(self.ai)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ThePlayer")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    player = Player()
    player.show()
    if sys.argv[1:]:
        player.open_paths(sys.argv[1:])
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
