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
from PySide6.QtCore import Qt, QTimer, QSettings, QEvent, Signal, QPoint, QLocale, QRectF
from PySide6.QtGui import QCursor, QShortcut, QKeySequence, QPainter, QColor, QLinearGradient
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QStackedWidget,
                               QMenu, QFileDialog, QDoubleSpinBox, QSizePolicy)

from art import icon, ACCENT, WHITE, INK
from controls import (STYLE, Panel, Home, Glass, Backdrop, VideoOverlay, shadow,
                      Slider, SubtitleChoice, button, action_button, row, label, stamp)
from sound import NIGHT_DEFAULTS, filters
from jobs import Jobs
from subtitle_sources import LANGUAGES, SUBS, language_code, sidecars, text_sources

FORMATS = ("*.mp4 *.mkv *.m4v *.mov *.avi *.wmv *.webm *.flv *.mpg *.mpeg *.ts *.m2ts *.mts "
           "*.vob *.ogv *.3gp *.asf *.mxf *.mp3 *.m4a *.aac *.flac *.wav *.ogg *.opus *.wma *.aiff *.ac3 *.ape")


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
        self.subtitle_position = 100
        self.night = self.settings.value("night",False,type=bool)
        self.sound = {k:self.settings.value(k,v,type=int) for k,v in NIGHT_DEFAULTS.items()}
        self.recent = self.settings.value("recent",[],type=list)
        self.jobs = Jobs(self)
        self.jobs.progress.connect(self.progress)
        self.jobs.finished.connect(self.message)
        self.jobs.ready.connect(self.attach_result)
        self.hide_message = QTimer(self, singleShot=True)
        self.apply_timer = QTimer(self, singleShot=True)
        self.apply_timer.timeout.connect(self.apply_sound)
        self.click_timer = QTimer(self, singleShot=True)
        self.click_timer.timeout.connect(self.toggle_controls)
        self.window_timer = QTimer(self, singleShot=True)
        self.window_timer.timeout.connect(self.finish_window_change)
        self.manual_hide = False
        self.task_active = False
        self.preview_timer = QTimer(self, singleShot=True)
        self.preview_timer.timeout.connect(self.send_preview)
        self.last_preview = None
        self.resume_after_scrub = False
        self.backdrop = Backdrop()
        self.build()
        self.hide_message.timeout.connect(self.clear_task)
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
        self.overlay = VideoOverlay(self)
        self.top = QWidget()
        self.top.setObjectName("header")
        self.top.setAttribute(Qt.WA_StyledBackground)
        self.top.setFixedHeight(68)
        top = row(self.top, 0, (20,0,0,0))
        files = Glass(self.backdrop)
        actions = row(files, 2, (7,3,7,3))
        self.history = button("recent",self.recent_menu,"Recent files",19,38,34)
        actions.addWidget(self.history)
        actions.addWidget(button("folder", self.open_dialog, "Open file  ·  Ctrl + O",20,38,34))
        top.addWidget(files, 0, Qt.AlignVCenter)
        top.addSpacing(26)
        self.filename = label("","filename")
        self.filename.setAlignment(Qt.AlignCenter)
        self.filename.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        shadow(self.filename, 6, 1, 200)
        top.addWidget(self.filename,1)
        # Windows caption glyphs, in the standard order and hit areas.
        minimize = button(None,self.showMinimized,"Minimize",width=46,height=32,
                          text="\ue921",style="caption")
        self.maximize = button(None,self.maximize_window,"Maximize",width=46,height=32,
                               text="\ue922",style="caption")
        close = button(None,self.close,"Close",width=46,height=32,text="\ue8bb",style="quit")
        for control in (minimize, self.maximize, close):
            control.setCursor(Qt.ArrowCursor)
            top.addWidget(control,0,Qt.AlignTop)
        main.addWidget(self.top)

        self.stage = QStackedWidget()
        self.home = Home(self.open_dialog)
        self.stage.addWidget(self.home)
        self.screen_area = QWidget()
        self.screen_area.setObjectName("screen")
        self.screen_area.setAttribute(Qt.WA_DontCreateNativeAncestors)
        self.screen_area.setAttribute(Qt.WA_NativeWindow)
        self.screen_area.setAttribute(Qt.WA_StyledBackground)
        self.stage.addWidget(self.screen_area)
        main.addWidget(self.stage,1)
        self.task = QWidget()
        self.task.setAttribute(Qt.WA_StyledBackground)
        self.task.setObjectName("task")
        task = row(self.task, 8, (18,5,7,5))
        self.status = label("","notice")
        task.addWidget(self.status,1)
        task.addWidget(button("close",self.dismiss,"Cancel or dismiss",17,29,29))
        main.addWidget(self.task, 0, Qt.AlignHCenter)
        self.task.hide()

        self.bottom = QWidget()
        dock = Glass(self.backdrop, dock=True)
        row(self.bottom, margins=(20,6,20,18)).addWidget(dock)
        box = QVBoxLayout(dock)
        box.setContentsMargins(24,8,24,14)
        box.setSpacing(0)
        seek = row(gap=9)
        self.elapsed = label("00:00","clock")
        self.total = label("00:00","clock")
        self.timeline = Slider(0,1000000,0,self.scrub,lambda:self.duration)
        self.timeline.sliderPressed.connect(self.begin_scrub)
        self.timeline.sliderMoved.connect(self.preview_seek)
        self.timeline.setAccessibleName("Playback position")
        seek.addWidget(self.elapsed)
        seek.addWidget(self.timeline,1)
        seek.addWidget(self.total)
        box.addLayout(seek)
        strip = row(gap=0)
        left = row(gap=7)
        self.speaker = button("sound",self.mute,"Mute  ·  M",21,30)
        left.addWidget(self.speaker)
        self.volume = Slider(0,100,self.settings.value("volume",75,type=int),self.set_volume)
        self.volume.setAccessibleName("Volume")
        self.volume.setFixedWidth(108)
        left.addWidget(self.volume)
        self.percent = label(f"{self.volume.value()}%","muted")
        left.addWidget(self.percent)
        left.addStretch()
        strip.addLayout(left,1)
        center = row(gap=19)
        center.addWidget(button("back",lambda:self.jump(-10),"Back 10 seconds  ·  ←",27,42,42))
        self.play = button("play",self.toggle,"Play or pause  ·  Space",23,54,54,INK,style="play")
        shadow(self.play, 16, 3, 110)
        center.addWidget(self.play)
        center.addWidget(button("next",lambda:self.jump(10),"Forward 10 seconds  ·  →",27,42,42))
        strip.addLayout(center)
        right = row(gap=5)
        right.addStretch()
        self.cc = button("cc",self.captions_panel,"Subtitles  ·  C",23)
        self.ai = button("ai",self.ai_panel,"Generate AI subtitles",22)
        self.moon = button("moon",self.toggle_night,"Night mode  ·  N   |   Right-click for settings",22)
        self.tune = button("tune",self.audio_panel,"Audio and playback",21)
        self.full_btn = button("full",self.fullscreen,"Full screen  ·  F")
        for w in (self.cc,self.ai,self.moon,self.tune,self.full_btn):
            right.addWidget(w)
        strip.addLayout(right,1)
        box.addLayout(strip)
        main.addWidget(self.bottom)
        self.stage.currentChanged.connect(self.place_controls)

    def place_controls(self):
        # Only the video page has a native mpv surface. Move the same controls
        # above it, keeping the home and audio pages in their regular layout.
        video = self.stage.currentWidget() == self.screen_area
        layout = self.overlay.layout() if video else self.layout()
        if not video:
            self.overlay.hide()
        layout.insertWidget(0, self.top)
        if video:
            # Above the overlay's stretch, away from subtitles and the dock.
            layout.insertWidget(1, self.task, 0, Qt.AlignHCenter)
        else:
            layout.addWidget(self.task, 0, Qt.AlignHCenter)
        layout.addWidget(self.bottom)
        self.reveal()
        self.sync_overlay()
        self.update()

    def sync_overlay(self):
        visible = (self.isVisible() and not self.isMinimized() and
                   self.stage.currentWidget() == self.screen_area)
        if visible:
            self.overlay.setGeometry(self.rect().translated(self.mapToGlobal(QPoint())))
        self.overlay.setVisible(visible)

    def showEvent(self, event):
        super().showEvent(event)
        self.sync_overlay()

    def hideEvent(self, event):
        self.overlay.hide()
        super().hideEvent(event)

    def moveEvent(self, event):
        super().moveEvent(event)
        self.sync_overlay()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.sync_overlay()

    def paintEvent(self, e):
        p = QPainter(self)
        area = QRectF(self.rect())
        if self.stage.currentWidget() == self.screen_area:
            p.fillRect(area,Qt.black)
        else:
            self.backdrop.draw(p, area, area)
            shade = QLinearGradient(area.topLeft(),area.bottomLeft())
            for stop, alpha in [(0,66),(.45,26),(.72,40),(1,114)]:
                shade.setColorAt(stop,QColor(5,6,35,alpha))
            p.fillRect(area,shade)
        p.end()

    def bind(self):
        actions = {"Space":self.toggle, "Left":lambda:self.jump(-10), "Right":lambda:self.jump(10),
                   "Up":lambda:self.adjust_volume(5), "Down":lambda:self.adjust_volume(-5),
                   "M":self.mute,"F":self.fullscreen, "N":self.toggle_night,
                   "Ctrl+O":self.open_dialog,"Ctrl+T":self.add_dialog,"C":self.captions_panel,
                   "Esc":self.escape,"[":lambda:self.delay(-.1),"]":lambda:self.delay(.1)}
        for key, action in actions.items():
            shortcut = QShortcut(QKeySequence(key),self,activated=action)
            if key in ("Esc", "F"):
                shortcut.setAutoRepeat(False)

    def eventFilter(self, obj, e):
        kind = e.type()
        if kind in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick):
            # Qt sends outside presses to the popup first. Route a toolbar
            # press exactly once, even on platforms that replay it on close.
            if (isinstance(obj, (Panel, QMenu)) and obj.parentWidget() is self
                    and obj is QApplication.activePopupWidget()
                    and not obj.geometry().contains(e.globalPosition().toPoint())):
                window = self.bottom.window()
                target = window.childAt(window.mapFromGlobal(e.globalPosition().toPoint()))
                if e.button() == Qt.LeftButton and target in (self.cc, self.ai, self.tune, self.history):
                    obj.setAttribute(Qt.WA_NoMouseReplay)
                    target.click()
                    return True
                if e.button() == Qt.RightButton and target is self.moon:
                    obj.setAttribute(Qt.WA_NoMouseReplay)
                    self.audio_panel()
                    return True
            if obj is self.moon and e.button() == Qt.RightButton:
                self.audio_panel()
                return True
        if (kind == QEvent.MouseButtonPress and e.button() == Qt.LeftButton and
                isinstance(obj,QWidget) and obj.window() in (self,self.overlay)):
            pt = self.mapFromGlobal(e.globalPosition().toPoint())
            if not self.isMaximized() and not self.isFullScreen() and not hasattr(obj,"clicked"):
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
            if obj in (self.screen_area,self.home,self.overlay) and self.ready:
                self.click_timer.start(QApplication.doubleClickInterval())
                return True
        if kind == QEvent.MouseButtonDblClick and e.button() == Qt.LeftButton:
            if obj in (self.screen_area,self.home,self.overlay) and self.ready:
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

    def fullscreen(self):
        # Qt can deliver the new window size after the state change. Keep the
        # native video surface at its old size until both changes are queued.
        self.setUpdatesEnabled(False)
        self.layout().setEnabled(False)
        if self.isFullScreen():
            self.showMaximized() if self.was_max else self.showNormal()
        else:
            self.showFullScreen()
        # A zero-delay timer can run before the platform's resize event.
        self.window_timer.start(16)

    def finish_window_change(self):
        layout = self.layout()
        layout.setEnabled(True)
        layout.invalidate()
        layout.activate()
        self.setUpdatesEnabled(True)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() != QEvent.WindowStateChange:
            return
        self.maximize.setText("\ue923" if self.isMaximized() else "\ue922")
        action = "Restore" if self.isMaximized() else "Maximize"
        self.maximize.setToolTip(action)
        self.maximize.setAccessibleName(action)
        self.sync_overlay()
        was_full = bool(event.oldState() & Qt.WindowFullScreen)
        if was_full != self.isFullScreen():
            if self.isFullScreen():
                self.was_max = bool(event.oldState() & Qt.WindowMaximized)
            self.full_btn.setIcon(icon("exit" if self.isFullScreen() else "full"))
            self.reveal()

    def reveal(self):
        self.click_timer.stop()
        self.manual_hide = False
        self.moved = time.monotonic()
        self.top.setVisible(not self.isFullScreen())
        self.overlay.layout().setContentsMargins(0, 20 if self.isFullScreen() else 0, 0, 0)
        self.bottom.show()
        self.task.setVisible(self.task_active)
        self.unsetCursor()

    def toggle_controls(self):
        if not self.ready:
            return
        if not self.bottom.isVisible():
            self.reveal()
            return
        self.manual_hide = True
        self.bottom.hide()
        self.task.hide()
        if self.isFullScreen():
            self.setCursor(Qt.BlankCursor)

    def escape(self):
        if self.isFullScreen():
            self.fullscreen()
        elif self.manual_hide or self.click_timer.isActive():
            self.reveal()
        elif self.ready:
            self.engine.pause = True

    def progress(self, text):
        self.hide_message.stop()
        # Measure a single line first. A wrapping QLabel prefers a narrower
        # width even when the entire message fits beside the close button.
        self.status.setWordWrap(False)
        self.status.setText(text)
        self.task.ensurePolished()
        layout = self.task.layout()
        size = layout.sizeHint()
        max_width = 560
        if size.width() > max_width:
            self.status.setWordWrap(True)
            size.setWidth(max_width)
            size.setHeight(layout.heightForWidth(size.width()))
        self.task.setFixedSize(size)
        self.task_active = True
        self.task.setVisible(not self.manual_hide)

    def message(self, text):
        if self.jobs.proc:
            return
        self.progress(text)
        # A keyboard shortcut should give feedback even with the controls hidden.
        self.task.show()
        self.hide_message.start(5500)

    def dismiss(self):
        self.jobs.cancel()
        self.clear_task()

    def clear_task(self):
        self.task_active = False
        self.task.hide()

    def position_subtitles(self):
        # The floating notice at the top never changes subtitle placement.
        position = 100
        if self.overlay.isVisible() and self.bottom.isVisible():
            height = self.overlay.height()
            position = max(50, round(100 * (height - self.bottom.height()) / max(1, height)))
        if position != self.subtitle_position:
            self.engine.sub_pos = position
            self.subtitle_position = position

    def tick(self):
        if self.last_mouse != QCursor.pos():
            self.last_mouse = QCursor.pos()
            if not self.manual_hide and not self.bottom.isVisible():
                self.reveal()
            self.moved = time.monotonic()
        if self.isFullScreen() and self.ready and not QApplication.activePopupWidget() and time.monotonic()-self.moved>2.7:
            if not self.timeline.isSliderDown() and not self.bottom.underMouse() and self.bottom.isVisible():
                self.bottom.hide()
                self.setCursor(Qt.BlankCursor)
        if not self.ready:
            return
        self.position_subtitles()
        p = self.engine
        self.duration = p.duration or 0
        pos = p.time_pos or 0
        if not self.timeline.isSliderDown():
            self.timeline.setValue(round(self.timeline.maximum()*pos/self.duration) if self.duration else 0)
        else:
            pos = self.duration*self.timeline.value()/self.timeline.maximum()
        self.elapsed.setText(stamp(pos))
        self.total.setText(stamp(self.duration))
        key = "play" if p.pause or p.eof_reached else "pause"
        if key != self.play_icon:
            self.play.setIcon(icon(key,23,INK))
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

    def begin_scrub(self):
        self.resume_after_scrub = self.ready and not self.engine.pause
        if self.resume_after_scrub:
            self.engine.pause = True

    def preview_seek(self, val):
        self.elapsed.setText(stamp(val*self.duration/self.timeline.maximum()))
        if not self.preview_timer.isActive():
            self.send_preview()

    def send_preview(self):
        if not self.timeline.isSliderDown() or not self.ready or not self.duration:
            return
        target = self.timeline.value()*self.duration/self.timeline.maximum()
        if target != self.last_preview:
            self.last_preview = target
            self.engine.command_async("seek",target,"absolute+exact")
            # Pick up the latest movement even if the pointer has since stopped.
            self.preview_timer.start(40)

    def scrub(self, val):
        self.preview_timer.stop()
        self.last_preview = None
        if self.ready and self.duration:
            self.engine.seek(val*self.duration/self.timeline.maximum(),"absolute","exact")
        else:
            self.timeline.setValue(0)
        if self.ready and self.resume_after_scrub:
            self.engine.pause = False
        self.resume_after_scrub = False

    def update_volume(self):
        silent = self.engine.mute or not self.volume.value()
        self.speaker.setIcon(icon("mute" if silent else "sound",21))
        self.percent.setText(f"{0 if silent else self.volume.value()}%")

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
        self.message("Night mode  ·  On" if self.night else "Night mode  ·  Off")

    def apply_sound(self):
        graph = filters(self.night,**self.sound)
        self.engine.af = f"lavfi=[{graph}]" if graph else ""
        self.settings.setValue("night",self.night)
        self.moon.setIcon(icon("moon",22,ACCENT if self.night else WHITE))
        self.moon.setObjectName("on" if self.night else "")
        self.moon.style().polish(self.moon)

    def configure(self, key, v):
        self.sound[key] = v
        self.settings.setValue(key,v)
        self.apply_timer.start(110)

    def close_popup(self, anchor):
        """Close the current popup and return whether this is its own opener."""
        popup = QApplication.activePopupWidget()
        if popup is None or popup.parentWidget() is not self:
            return False
        same = getattr(popup, "anchor", None) is anchor
        popup.close()
        return same

    def recent_menu(self):
        if self.close_popup(self.history):
            return
        menu = QMenu(self)
        menu.anchor = self.history
        menu.setAttribute(Qt.WA_TranslucentBackground)
        menu.aboutToHide.connect(menu.deleteLater)
        if not self.recent:
            menu.addAction("No recent files").setEnabled(False)
        for file in self.recent:
            action = menu.addAction(Path(file).name.replace("&","&&"))
            action.setToolTip(file)
            action.triggered.connect(lambda checked=False,path=file:self.open_media(path))
        if self.recent:
            menu.addSeparator()
            menu.addAction("Clear history",self.clear_history)
        menu.popup(self.history.mapToGlobal(QPoint(0,self.history.height())))

    def clear_history(self):
        self.recent = []
        self.settings.setValue("recent",[])

    def open_dialog(self):
        path,_ = QFileDialog.getOpenFileName(self,"Open file",str(Path(self.media).parent) if self.media else "",
                                             f"Media files ({FORMATS});;All files (*)")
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
            self.message("File not found.")

    def open_media(self, path, subs=""):
        if not Path(path).is_file():
            self.message("File not found.")
            return
        self.dismiss()
        self.click_timer.stop()
        self.reveal()
        self.ready = False
        self.timeline.setSliderDown(False)
        self.duration = 0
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
            self.timeline.setSliderDown(False)
            self.duration = 0
            self.media = ""
            self.stage.setCurrentWidget(self.home)
            self.home.set_audio()
            self.play_icon = "play"
            self.play.setIcon(icon("play",23,INK))
            self.filename.clear()
            self.timeline.setValue(0)
            self.elapsed.setText("00:00")
            self.total.setText("00:00")
            self.message("Unable to play this file.")

    def on_loaded(self):
        if not self.media or os.path.normcase(self.engine.path or "") != os.path.normcase(self.media):
            return
        self.ready = True
        self.duration = self.engine.duration or 0
        self.audio_only = not any(t["type"]=="video" and not t.get("albumart") for t in self.engine.track_list)
        if self.audio_only:
            self.home.set_audio(Path(self.media).stem)
            self.stage.setCurrentWidget(self.home)
        self.recent = [self.media]+[f for f in self.recent if f!=self.media][:9]
        self.settings.setValue("recent",self.recent)
        sidecar = self.pending or next((str(p) for p in sidecars(self.media)), "")
        if sidecar:
            self.add_subs(sidecar)
        else:
            selected = next((t for t in self.tracks("audio") if t["selected"]),None)
            self.jobs.restore(self.media,selected.get("ff-index") if selected else None)
        self.tick()

    def closeEvent(self, event):
        QApplication.instance().removeEventFilter(self)
        self.ready = False
        self.timeline.setSliderDown(False)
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

    def audio_choices(self):
        items = []
        for t in self.tracks("audio"):
            title = t.get("title") or t.get("codec","")
            title = self.fontMetrics().elidedText(title,Qt.ElideMiddle,185)
            text = "  ·  ".join(str(s) for s in (t["id"], t.get("lang","").upper(), title) if s)
            items.append((text,t["id"]))
        return items

    def change_audio(self, track):
        if track != self.engine.aid:
            self.jobs.cancel()
            self.engine.aid = track

    def audio_panel(self):
        if self.close_popup(self.tune):
            return
        panel = Panel(self,"Audio and playback")
        panel.box.setSpacing(9)
        if self.tracks("audio"):
            panel.choice("Audio track", self.audio_choices(), self.engine.aid,self.change_audio)
        panel.choice("Playback speed", [(f"{v:g} ×",v) for v in (.5,.75,1,1.25,1.5,1.75,2)],
                     self.engine.speed, lambda v:setattr(self.engine,"speed",v))
        def night_label():
            return "Night mode  ·  " + ("On" if self.night else "Off")

        def switch():
            self.toggle_night()
            toggle.setText(night_label())
            toggle.setAccessibleName(toggle.text())
        toggle = action_button(night_label(), switch, height=40)
        panel.box.addWidget(toggle)
        panel.note("Night mode softens loud scenes and brings out dialogue. Lower the peak limit to make sudden sounds quieter.")
        sliders = {}
        for key, title, low, high, unit in [("ceiling","Peak limit",-24,-1," dBFS"),
                                            ("strength","Volume leveling",0,100,"%"),
                                            ("speech","Dialogue boost",0,100,"%")]:
            sliders[key] = panel.scale(title,low,high,self.sound[key],unit,
                                       lambda v,k=key:self.configure(k,v))

        def reset_night():
            for key, value in NIGHT_DEFAULTS.items():
                sliders[key].setValue(value)
                sliders[key].change(value)
            self.apply_timer.stop()
            self.apply_sound()

        panel.box.addWidget(action_button("Restore night mode defaults", reset_night, height=36))
        panel.show_at(self.tune)

    def can_process(self):
        if not self.ready:
            self.message("Open a video or audio file first.")
            return False
        return True

    def add_dialog(self):
        if not self.can_process():
            return
        path,_ = QFileDialog.getOpenFileName(self,"Add subtitles",str(Path(self.media).parent),
                                             "Subtitles (*.srt *.ass *.ssa *.vtt)")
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
            track = selected.get("ff-index") if selected else None
            if self.jobs.restore(self.media, track, path, translated=True):
                return
            if selected and not self.jobs.restore(self.media, track, path):
                self.start_job(source=path)
        except (ValueError,RuntimeError, SystemError):
            self.message("Unable to load subtitles.")

    def start_job(self, source="", target="", language="", inputs=None, fallback=True):
        selected = next((t for t in self.tracks("audio") if t["selected"]),None)
        track = selected.get("ff-index") if selected else None
        if inputs is None:
            inputs = [] if source else self.translation_sources()
        if track is None and not inputs:
            self.message("Select an audio track to process subtitles.")
            return
        try:
            self.jobs.start(self.media,track,self.duration,source,target,language,inputs,fallback)
        except OSError:
            self.message("Check file permissions and available disk space.")

    def translation_sources(self):
        inputs = text_sources(self.media, self.source, self.tracks("sub"))
        for path, (sid, name) in self.generated.items():
            if inputs and name == "Synced" and sid == self.engine.sid:
                inputs[0]["synced"] = path
        return inputs

    def attach_result(self,path,name):
        try:
            if path in self.generated:
                self.engine.sub_reload(self.generated[path][0])
            else:
                self.engine.sub_add(path,"select",name)
                self.generated[path] = self.engine.sid,name
                self.engine.sub_delay = 0
        except (ValueError,RuntimeError,SystemError):
            self.message("Unable to display subtitles.")

    def export(self, path):
        ext = Path(path).suffix
        dest,_ = QFileDialog.getSaveFileName(self,"Save subtitles",
                                             str(Path(self.media).with_suffix(".ThePlayer"+ext)),
                                             f"Subtitles (*{ext})")
        if dest:
            try:
                shutil.copyfile(path,dest)
                self.message("Subtitles saved.")
            except OSError:
                self.message("Unable to save subtitles. Try another folder.")

    def delay(self,delta):
        if self.ready:
            self.engine.sub_delay = round(self.engine.sub_delay+delta,2)
            self.message(f"Subtitle delay  ·  {self.engine.sub_delay:+.2f} s")

    def delete_generated(self, path, sid):
        if path not in self.generated or self.generated[path][0] != sid:
            return False
        try:
            active = self.engine.sid == sid
            self.jobs.discard(path, self.generated[path][1] == "Synced")
            self.engine.sub_remove(sid)
            del self.generated[path]
            if active:
                self.engine.sid = "no"
                self.engine.sub_delay = 0
            return True
        except (OSError, ValueError, RuntimeError, SystemError):
            self.message("Unable to delete generated subtitles.")
            return False

    def subtitle_choice(self, tracks, refresh):
        generated = {sid: (path, name) for path, (sid, name) in self.generated.items()}

        def choose(index):
            self.engine.sid = choice.itemData(index)
            self.engine.sub_delay = 0
            refresh()

        def remove(sid):
            if self.delete_generated(generated[sid][0], sid):
                choice.removeItem(choice.findData(sid))
                choice.setCurrentIndex(max(0,choice.findData(self.engine.sid)))
                refresh()

        choice = SubtitleChoice(remove)
        languages = {code: name for name, code in LANGUAGES}
        for track in tracks:
            sid = track["id"]
            title = track.get("title") or ""
            if sid in generated:
                name = generated[sid][1]
                prefix, sep, code = name.partition(" · ")
                choice.add_track(sid, prefix + sep + languages.get(code.lower(), code), generated=True)
            elif track.get("external"):
                filename = Path(track.get("external-filename") or "").name
                choice.add_track(sid, title or filename or f"Track {sid}", "File")
            else:
                lang = track.get("lang") or ""
                language = languages.get(language_code(lang), lang.upper())
                codec = track.get("codec") or ""
                detail = "SubRip" if codec == "subrip" else codec.upper()
                if language and title and len(title) < 20:
                    choice.add_track(sid, language, title)
                else:
                    choice.add_track(sid, title or language or f"Track {sid}", detail)
        choice.setCurrentIndex(max(0,choice.findData(self.engine.sid)))
        choice.activated.connect(choose)
        return choice

    def captions_panel(self):
        if self.close_popup(self.cc):
            return
        self.reveal()
        panel = Panel(self,"Subtitles")
        def run(action):
            panel.close()
            action()
        if not self.ready:
            panel.note("Open a video, then drop an SRT, ASS, SSA, or VTT file here.")
            panel.box.addWidget(action_button("Open file", lambda: run(self.open_dialog), "primary", 42))
        else:
            panel.box.addWidget(action_button("Add and sync subtitles", lambda: run(self.add_dialog), "primary", 42))
            panel.note("ThePlayer matches subtitles to speech in the selected audio track. You can switch back to the original at any time.")
            tracks = self.tracks("sub")
            if tracks:
                def current():
                    return next((path for path,(sid,_) in self.generated.items() if sid==choice.currentData()),None)
                def refresh():
                    save.setEnabled(bool(current()))
                    delay.setValue(self.engine.sub_delay)
                choice = self.subtitle_choice(tracks, refresh)
                panel.box.addWidget(label("Subtitle track", "muted"))
                panel.box.addWidget(choice)
                line = row()
                line.addWidget(label("Subtitle delay"))
                line.addStretch()
                delay = QDoubleSpinBox()
                delay.setRange(-3600,3600)
                delay.setSuffix(" s")
                delay.setSingleStep(.1)
                delay.setValue(self.engine.sub_delay)
                delay.valueChanged.connect(lambda v:setattr(self.engine,"sub_delay",v))
                line.addWidget(delay)
                panel.box.addLayout(line)
                panel.scale("Size",50,200,round(self.engine.sub_scale*100),"%",self.subtitle_size)
                save = action_button("Save generated subtitles", lambda: run(lambda: self.export(current())))
                if self.generated:
                    panel.box.addWidget(save)
                    refresh()
            if self.source and not self.jobs.proc:
                panel.box.addWidget(action_button("Sync again", lambda: run(lambda: self.start_job(source=self.source))))
        panel.show_at(self.cc)

    def subtitle_size(self,v):
        self.engine.sub_scale = v/100
        self.settings.setValue("size",v)

    def ai_panel(self):
        if self.close_popup(self.ai):
            return
        panel = Panel(self,"AI subtitles")
        panel.note("Everything runs offline on your computer.")
        if self.jobs.proc:
            panel.note("Syncing subtitles…" if self.jobs.syncing else "Processing subtitles…")
            panel.box.addWidget(action_button("Cancel processing", lambda: (panel.close(), self.jobs.cancel())))
        if self.jobs.proc and not self.jobs.syncing:
            panel.show_at(self.ai)
            return
        if not self.ready:
            panel.note("Open a video or audio file to generate subtitles.")
            panel.box.addWidget(action_button("Open file", lambda: (panel.close(), self.open_dialog()), "primary", 42))
        else:
            inputs = self.translation_sources()
            options = [("Auto · subtitles first", "auto")]
            options.extend((item["label"], str(i)) for i, item in enumerate(inputs))
            options.append(("Audio only", "audio"))
            mode = panel.choice("Source", options, "auto")
            source = panel.choice("Source language",[("Detect automatically","")]+LANGUAGES,"")
            target = panel.choice("Subtitle language",[("Original language","")]+LANGUAGES,
                                  self.settings.value("target","en"))
            panel.note("Auto uses subtitle files, then embedded text, then audio. Open CC to save the result.")
            def run():
                self.settings.setValue("target",target.currentData())
                choice = mode.currentData()
                selected = inputs if choice == "auto" else [] if choice == "audio" else [inputs[int(choice)]]
                self.start_job(target=target.currentData(),language=source.currentData(),
                               inputs=selected, fallback=choice == "auto")
                panel.close()
            panel.box.addWidget(action_button("Generate subtitles", run, "primary", 42))
        panel.show_at(self.ai)


def main():
    QLocale.setDefault(QLocale(QLocale.English, QLocale.UnitedStates))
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
