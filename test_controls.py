"""Interaction tests with no audio output and no changes to user settings."""
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QListWidget, QPushButton, QSlider

from player import Player


class ControlsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        with patch("player.mpv.MPV") as mpv, patch("player.QSettings") as settings:
            settings.return_value.value.side_effect = lambda key, default, **kwargs: default
            self.player = Player()
            self.engine = mpv.return_value
        self.addCleanup(self.player.close)
        self.player.timer.stop()
        self.player.move(-5000,0)
        self.player.show()
        self.player.ready = True
        self.player.duration = 7200
        self.engine.pause = self.engine.eof_reached = False
        self.player.stage.setCurrentWidget(self.player.screen_area)
        self.app.processEvents()

    def test_home_and_audio_at_minimum_size(self):
        p = self.player
        p.resize(p.minimumSize())
        p.stage.setCurrentWidget(p.home)
        p.progress("Night mode  ·  On")
        self.app.processEvents()
        self.assertFalse(p.backdrop.wallpaper.isNull())
        self.assertTrue(p.home.open.isVisible())
        self.assertGreater(p.home.mark.height(), 0)
        self.assertLess(p.home.mark.geometry().bottom(), p.home.title.y())
        self.assertLess(p.home.info.geometry().bottom(), p.home.height())

        p.home.set_audio("Long audio title " * 12)
        self.app.processEvents()
        self.assertFalse(p.home.open.isVisible())
        self.assertLessEqual(p.home.title.sizeHint().width(), p.home.width())
        self.engine.idle_active = True
        p.on_error()
        self.assertTrue(p.home.open.isVisible())
        self.assertTrue(p.home.info.isVisible())
        self.assertEqual(p.home.title.text(), "ThePlayer")

    def test_subtitle_language_defaults_and_saved_choice(self):
        with patch("player.Panel.show_at", autospec=True) as show:
            self.player.ai_panel()
            panel = show.call_args.args[0]
            mode, source, target = panel.findChildren(QComboBox)
            self.assertEqual(mode.currentData(), "auto")
            self.assertEqual(source.currentText(), "Detect automatically")
            self.assertEqual(target.currentText(), "English")
            self.assertEqual(target.currentData(), "en")

            self.player.settings.value.side_effect = lambda key, default: "sk" if key == "target" else default
            self.player.ai_panel()
            panel = show.call_args.args[0]
            self.assertEqual(panel.findChildren(QComboBox)[2].currentText(), "Slovak")

    def test_popup_icons_toggle_and_switch(self):
        p = self.player
        self.engine.speed = 1
        self.engine.track_list = []

        def press(button, key=Qt.LeftButton):
            # Use window events to exercise Qt's outside-popup mouse grab.
            target = self.app.activePopupWidget() or button.window()
            point = target.mapFromGlobal(button.mapToGlobal(button.rect().center()))
            QTest.mouseClick(target.windowHandle(), key, pos=point)
            self.app.processEvents()

        for stage in (p.home, p.screen_area):
            p.stage.setCurrentWidget(stage)
            self.app.processEvents()
            for button in (p.cc, p.ai, p.tune, p.history):
                press(button)
                self.assertIs(self.app.activePopupWidget().anchor, button)
                press(button)
                self.assertIsNone(self.app.activePopupWidget())
            for button in (p.cc, p.ai, p.history, p.tune):
                press(button)
                self.assertIs(self.app.activePopupWidget().anchor, button)
            press(p.moon, Qt.RightButton)
            self.assertIsNone(self.app.activePopupWidget())
            press(p.moon, Qt.RightButton)
            self.assertIs(self.app.activePopupWidget().anchor, p.tune)
            press(p.moon, Qt.RightButton)
            self.assertIsNone(self.app.activePopupWidget())

    def test_text_buttons_have_no_icons(self):
        p = self.player
        self.engine.speed = 1
        self.engine.track_list = []
        self.assertEqual(p.home.open.text(), "Open file")
        self.assertTrue(p.home.open.icon().isNull())
        with patch("player.Panel.show_at", autospec=True) as show:
            for ready in (False, True):
                p.ready = ready
                for open_panel in (p.audio_panel, p.ai_panel, p.captions_panel):
                    open_panel()
                    panel = show.call_args.args[0]
                    actions = [b for b in panel.findChildren(QPushButton) if b.text()]
                    self.assertTrue(actions)
                    for action in actions:
                        self.assertTrue(action.icon().isNull(), action.text())
                        self.assertEqual(action.text(), action.text().strip())

    def test_subtitle_popup_selects_and_deletes_only_generated_tracks(self):
        p = self.player
        self.engine.sub_delay, self.engine.sub_scale, self.engine.sid = 0, 1, 4
        self.engine.track_list = [
            dict(type="sub", id=1, lang="eng", codec="subrip"),
            dict(type="sub", id=2, external=True, title="Original.srt"),
            dict(type="sub", id=3, external=True, title="AI · CS"),
            dict(type="sub", id=4, external=True, title="Synced"),
        ]
        with tempfile.TemporaryDirectory() as folder:
            p.jobs.cache = Path(folder).resolve()
            for sid, name in [(3, "AI · CS"), (4, "Synced")]:
                path = p.jobs.cache / str(sid) / "subtitles.srt"
                path.parent.mkdir()
                path.touch()
                p.generated[str(path)] = (sid, name)
            p.captions_panel()
            panel = self.app.activePopupWidget()
            combo = panel.findChild(QComboBox)

            def open_list():
                QTest.mouseClick(combo, Qt.LeftButton)
                self.app.processEvents()
                return self.app.activePopupWidget()

            for count in (2, 1):
                popup = open_list()
                buttons = popup.findChildren(QPushButton, "deleteTrack")
                self.assertEqual(len(buttons), count)
                pos = buttons[0].mapTo(popup, buttons[0].rect().center())
                QTest.mouseClick(popup.windowHandle(), Qt.LeftButton, pos=pos)
                self.app.processEvents()
                self.assertEqual(combo.currentData(), 4 if count == 2 else "no")
                self.assertEqual(len(p.generated), count-1)
                self.engine.sub_remove.assert_called_with(5-count)
            self.assertFalse(list(p.jobs.cache.glob("*/subtitles.srt")))
            popup = open_list()
            self.assertFalse(popup.findChildren(QPushButton, "deleteTrack"))
            view = popup.findChild(QListWidget)
            self.assertEqual(view.count(), 3)
            QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=view.visualItemRect(view.item(2)).center())
            self.assertEqual(self.engine.sid, 2)
            panel.close()

    def test_translation_source_and_audio_override(self):
        p = self.player
        p.media = "video.mkv"
        p.source = "video.en.srt"
        self.engine.track_list = [{"type":"audio", "selected":True, "ff-index":1},
                                  {"type":"sub", "codec":"subrip", "ff-index":2, "id":1}]
        with patch("player.Panel.show_at", autospec=True) as show, patch.object(p.jobs, "start") as start:
            for mode, count in (("auto", 2), ("1", 1), ("audio", 0)):
                p.ai_panel()
                panel = show.call_args.args[0]
                choice, _, target = panel.findChildren(QComboBox)
                choice.setCurrentIndex(choice.findData(mode))
                target.setCurrentIndex(target.findData("sk"))
                next(b for b in panel.findChildren(QPushButton) if "Generate subtitles" in b.text()).click()
                self.assertEqual(start.call_args.args[4], "sk")
                inputs, fallback = start.call_args.args[-2:]
                self.assertEqual(len(inputs), count)
                self.assertEqual(fallback, mode == "auto")
                if mode == "auto":
                    self.assertEqual(inputs[0]["path"], "video.en.srt")
                elif mode == "1":
                    self.assertEqual(inputs[0]["stream"], 2)

    def test_video_fills_window_with_floating_controls(self):
        p = self.player
        p.resize(896, 504)
        p.move(-4100, 60)
        self.app.processEvents()
        self.assertEqual(p.overlay.geometry().topLeft(), p.mapToGlobal(QPoint()))
        self.assertEqual(p.overlay.size(), p.size())
        self.assertIs(p.top.window(), p.overlay)
        self.assertIs(p.bottom.window(), p.overlay)
        for visible in (True, False, True):
            self.app.processEvents()
            self.assertEqual(p.bottom.isVisible(), visible)
            self.assertEqual(p.screen_area.size(), p.size())
            self.assertEqual(p.stage.geometry(), p.rect())
            p.position_subtitles()
            if visible:
                self.assertLess(self.engine.sub_pos, 100)
            else:
                self.assertEqual(self.engine.sub_pos, 100)
            p.toggle_controls()
        p.stage.setCurrentWidget(p.home)
        self.app.processEvents()
        self.assertFalse(p.overlay.isVisible())
        self.assertIs(p.bottom.window(), p)
        self.assertIs(p.top.window(), p)

    def test_notice_fits_progress_and_wraps_long_messages(self):
        p = self.player
        p.resize(p.minimumSize())
        for percent in (15, 100, 0):
            text = f"Detecting speech   ·   {percent}%"
            p.progress(text)
            self.app.processEvents()
            self.assertFalse(p.status.wordWrap())
            self.assertGreaterEqual(p.status.width(), p.status.fontMetrics().horizontalAdvance(text))
            self.assertGreaterEqual(p.status.height(), p.status.fontMetrics().height())
        single_height = p.task.height()
        p.progress("Reading " + "a long subtitle track title " * 7)
        self.app.processEvents()
        self.assertLessEqual(p.task.width(), 560)
        self.assertGreater(p.task.height(), single_height)
        self.assertGreaterEqual(p.status.height(), p.status.heightForWidth(p.status.width()))
        p.progress("Detecting speech   ·   1%")
        self.app.processEvents()
        self.assertEqual(p.task.height(), single_height)

    def test_notices_float_without_moving_video_or_subtitles(self):
        p = self.player
        p.position_subtitles()
        subtitle_position = self.engine.sub_pos
        dock = p.bottom.geometry()
        for text in ("Night mode  ·  Off", "Processing subtitles  ·  52%"):
            p.progress(text)
            self.app.processEvents()
            self.assertIs(p.task.window(), p.overlay)
            self.assertTrue(p.task.isVisible())
            self.assertLess(p.task.width(), p.width())
            self.assertLess(p.task.y(), p.height() // 2)
            self.assertEqual(p.stage.geometry(), p.rect())
            self.assertEqual(p.bottom.geometry(), dock)
            p.position_subtitles()
            self.assertEqual(self.engine.sub_pos, subtitle_position)
            # There is no painted strip to either side of the notice.
            frame = p.overlay.grab().toImage()
            y = round(p.task.geometry().center().y() * frame.devicePixelRatio())
            self.assertEqual(frame.pixelColor(10, y).alpha(), 0)
            self.assertEqual(frame.pixelColor(frame.width()-10, y).alpha(), 0)
        p.toggle_controls()
        p.message("Night mode  ·  On")
        self.app.processEvents()
        self.assertTrue(p.task.isVisible() and p.bottom.isHidden())
        self.assertTrue(p.hide_message.isActive())
        p.dismiss()
        self.assertTrue(p.task.isHidden())

    def test_single_click_and_double_click(self):
        p = self.player
        video = p.screen_area
        QTest.mouseClick(video,Qt.LeftButton)
        QTest.qWait(self.app.doubleClickInterval()+100)
        self.assertTrue(p.top.isVisible() and p.bottom.isHidden())
        self.assertNotEqual(p.cursor().shape(), Qt.BlankCursor)
        self.assertFalse(self.engine.pause)
        QTest.mouseClick(video,Qt.LeftButton)
        QTest.mouseDClick(video,Qt.LeftButton)
        QTest.qWait(self.app.doubleClickInterval()+100)
        self.assertTrue(p.isFullScreen())
        self.assertTrue(p.top.isHidden())
        self.assertFalse(self.engine.pause)
        self.assertTrue(p.bottom.isVisible())
        self.engine.pause = True
        QTest.mouseDClick(video,Qt.LeftButton)
        QTest.qWait(60)
        self.assertFalse(p.isFullScreen())
        self.assertTrue(self.engine.pause)
        self.assertTrue(p.layout().isEnabled() and p.updatesEnabled())
        self.assertTrue(p.top.isVisible() and p.bottom.isVisible())
        QTest.mouseClick(p.play,Qt.LeftButton)
        self.assertFalse(self.engine.pause)

    def test_escape_cancels_pending_click(self):
        p = self.player
        p.fullscreen()
        self.app.processEvents()
        QTest.mouseClick(p.screen_area, Qt.LeftButton)
        self.assertTrue(p.click_timer.isActive())
        QTest.keyClick(p, Qt.Key_Escape)
        self.assertFalse(p.isFullScreen())
        self.assertTrue(p.top.isVisible() and p.bottom.isVisible())
        QTest.qWait(self.app.doubleClickInterval()+100)
        self.assertTrue(p.top.isVisible() and p.bottom.isVisible())
        self.assertTrue(p.updatesEnabled() and p.layout().isEnabled())
        self.assertEqual(p.stage.geometry(), p.rect())
        self.assertEqual(p.overlay.geometry().size(), p.size())
        self.assertFalse(self.engine.pause)

    def test_window_state_restores_controls(self):
        p = self.player
        p.showFullScreen()
        self.assertTrue(p.top.isHidden())
        p.toggle_controls()
        p.showNormal()
        self.app.processEvents()
        self.assertTrue(p.top.isVisible() and p.bottom.isVisible())
        self.assertNotEqual(p.cursor().shape(), Qt.BlankCursor)

    def test_quick_fullscreen_exit_after_auto_hide(self):
        p = self.player
        self.engine.duration, self.engine.time_pos = 7200, 60
        for _ in range(3):
            p.fullscreen()
            p.moved -= 4
            # Simulate an idle pointer even if the desktop mouse is moving.
            with patch("player.QCursor.pos", return_value=p.last_mouse), \
                    patch.object(p.bottom, "underMouse", return_value=False):
                p.tick()
            self.assertTrue(p.bottom.isHidden())
            p.escape()
        QTest.qWait(80)
        self.assertTrue(p.updatesEnabled() and p.layout().isEnabled())
        self.assertFalse(p.isFullScreen())
        self.assertTrue(p.top.isVisible() and p.bottom.isVisible())
        self.assertEqual(p.stage.geometry(), p.rect())
        self.assertNotEqual(p.cursor().shape(), Qt.BlankCursor)

    def test_maximized_window_keeps_title_bar(self):
        p = self.player
        p.showMaximized()
        p.toggle_controls()
        self.assertTrue(p.top.isVisible() and p.bottom.isHidden())
        self.assertTrue(p.maximize.isVisible())
        p.fullscreen()
        p.toggle_controls()
        self.assertTrue(p.top.isHidden() and p.bottom.isHidden())
        self.assertEqual(p.cursor().shape(), Qt.BlankCursor)
        p.escape()
        # Windows posts the maximize event after the fullscreen transition.
        self.app.processEvents()
        self.assertTrue(p.isMaximized() and p.top.isVisible())
        self.assertNotEqual(p.cursor().shape(), Qt.BlankCursor)

    def test_restore_night_defaults(self):
        p = self.player
        self.engine.speed = 1.25
        for enabled in (False, True):
            with self.subTest(enabled=enabled), patch("player.Panel.show_at", autospec=True) as show:
                p.night = enabled
                p.sound.update(ceiling=-16, strength=59, speech=99)
                p.apply_sound()
                p.audio_panel()
                panel = show.call_args.args[0]
                reset = next(b for b in panel.findChildren(QPushButton)
                             if b.text().strip() == "Restore night mode defaults")
                reset.click()
                self.assertEqual(p.sound, {"ceiling":-12, "strength":75, "speech":55})
                self.assertEqual([s.value() for s in panel.findChildren(QSlider)], [-12,75,55])
                self.assertEqual([s.text() for s in panel.findChildren(QLabel,"value")],
                                 ["-12 dBFS","75%","55%"])
                for key, value in p.sound.items():
                    p.settings.setValue.assert_any_call(key, value)
                self.assertFalse(p.apply_timer.isActive())
                self.assertEqual(p.night, enabled)
                self.assertEqual(bool(self.engine.af), enabled)
                self.assertEqual(self.engine.speed, 1.25)
                self.assertEqual(p.volume.value(), 75)

    def test_seek(self):
        bar = self.player.timeline
        for x,seconds in [(0,0),(bar.width()//2,3600),(bar.width()-1,7200)]:
            point = QPoint(x,18)
            QTest.mousePress(bar, Qt.LeftButton,pos=point)
            self.assertTrue(bar.bubble.isVisible())
            QTest.mouseRelease(bar, Qt.LeftButton,pos=point)
            value,reference,precision = self.engine.seek.call_args.args
            self.assertAlmostEqual(value,seconds,delta=7200/bar.width())
            self.assertEqual((reference,precision),("absolute","exact"))
        bar.hide()
        self.assertFalse(bar.bubble.isVisible())

    def test_drag_previews_exact_time_and_holds_last_small_move(self):
        bar = self.player.timeline
        self.player.duration = 12.5
        bar.setFixedWidth(1018)  # 1000 pixels between the ends of the track
        point = QPoint(509,18)
        QTest.mousePress(bar, Qt.LeftButton, pos=point)
        self.assertTrue(self.engine.pause)
        self.engine.command_async.assert_called_once_with("seek",6.25,"absolute+exact")
        self.assertEqual(bar.bubble.text,"00:06.250")

        point += QPoint(2,0)
        QTest.mouseMove(bar, point)
        QTest.qWait(120)
        self.engine.command_async.assert_called_with("seek",6.275,"absolute+exact")
        self.assertEqual(self.engine.command_async.call_count,2)
        self.assertEqual(bar.bubble.text,"00:06.275")
        self.assertTrue(self.engine.pause)
        QTest.mouseRelease(bar, Qt.LeftButton, pos=point)
        self.assertFalse(self.engine.pause)

    def test_release_commits_latest_position_and_preserves_pause(self):
        bar = self.player.timeline
        self.engine.pause = True
        QTest.mousePress(bar, Qt.LeftButton, pos=QPoint(200,18))
        QTest.mouseMove(bar, QPoint(202,18))
        QTest.mouseRelease(bar, Qt.LeftButton, pos=QPoint(204,18))
        target = self.player.duration*bar.value()/bar.maximum()
        self.engine.seek.assert_called_once_with(target,"absolute","exact")
        self.engine.command_async.reset_mock()
        QTest.qWait(100)
        self.engine.command_async.assert_not_called()
        self.assertTrue(self.engine.pause)
