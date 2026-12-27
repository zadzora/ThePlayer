"""Interaction tests with no audio output and no changes to user settings."""
import unittest
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox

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

    def test_subtitle_language_defaults_and_saved_choice(self):
        with patch("player.Panel.show_at", autospec=True) as show:
            self.player.ai_panel()
            panel = show.call_args.args[0]
            audio, target = panel.findChildren(QComboBox)
            self.assertEqual(audio.currentText(), "Detect automatically")
            self.assertEqual(target.currentText(), "English")
            self.assertEqual(target.currentData(), "en")

            self.player.settings.value.side_effect = lambda key, default: "sk" if key == "target" else default
            self.player.ai_panel()
            panel = show.call_args.args[0]
            self.assertEqual(panel.findChildren(QComboBox)[1].currentText(), "Slovak")

    def test_single_click_and_double_click(self):
        p = self.player
        video = p.screen_area
        QTest.mouseClick(video,Qt.LeftButton)
        QTest.qWait(self.app.doubleClickInterval()+100)
        self.assertTrue(p.top.isHidden() and p.bottom.isHidden())
        self.assertFalse(self.engine.pause)
        QTest.mouseDClick(video,Qt.LeftButton)
        self.assertTrue(self.engine.pause)
        self.assertFalse(p.isFullScreen())
        self.assertTrue(p.bottom.isHidden())
        QTest.mouseClick(video,Qt.LeftButton)
        QTest.qWait(self.app.doubleClickInterval()+100)
        self.assertTrue(p.top.isVisible() and p.bottom.isVisible())
        QTest.mouseClick(p.play,Qt.LeftButton)
        self.assertFalse(self.engine.pause)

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
