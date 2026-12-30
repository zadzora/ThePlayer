"""Run in the development environment with python -m unittest -v."""
import json
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import Mock

import numpy as np
from captions import estimate, STEP, load_subs
from jobs import Jobs
from sound import filters


class TimingTests(unittest.TestCase):
    def test_delay_and_fps_drift(self):
        random = np.random.default_rng(42)
        times = np.arange(10,1090,6)+random.uniform(-1,1,180)
        spans = np.column_stack((times,times+random.uniform(1,3,180)))
        for factor, offset in ((1,6.8),(25/24,-4),(960/1001,15)):
            speech = np.zeros(round(1200/STEP))
            for a,b in (spans*factor+offset)/STEP:
                speech[round(a):round(b)-6] = 1
            shift, rate = estimate(speech,spans*1000)
            self.assertEqual(factor,rate)
            self.assertAlmostEqual(shift,offset,delta=0.07)

    def test_silence(self):
        with self.assertRaises(ValueError):
            estimate(np.zeros(1500),[(100,1000),(2000,3100)])

    def test_cp1250(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d)/"test.srt"
            file.write_text("1\n00:00:02,000 --> 00:00:04,000\nHello, Ľuboš!\n",encoding="cp1250")
            self.assertEqual(load_subs(file)[0].plaintext, "Hello, Ľuboš!")


class CaptionCacheTests(unittest.TestCase):
    def test_discard_preserves_original_and_prevents_automatic_recreation(self):
        with tempfile.TemporaryDirectory() as folder:
            jobs = Jobs(None)
            jobs.cache = Path(folder).resolve() / "Captions"
            original = Path(folder) / "subtitles.srt"
            original.write_text("original", "utf8")
            movie = Path(folder) / "clip.mkv"
            movie.touch()
            output = jobs.cache / "tmp1" / "subtitles.srt"
            output.parent.mkdir(parents=True)
            output.touch()
            index = jobs.key(movie, 1, original)
            index.write_text(json.dumps({"file": "tmp1/subtitles.srt", "name": "Synced"}), "utf8")
            ready = Mock()
            jobs.ready.connect(ready)
            self.assertTrue(jobs.restore(movie, 1, original))
            ready.assert_called_once()
            jobs.discard(output, synced=True)
            self.assertFalse(output.exists())
            self.assertTrue(jobs.restore(movie, 1, original))
            ready.assert_called_once()
            with self.assertRaises(ValueError):
                jobs.discard(original, synced=False)
            self.assertEqual(original.read_text("utf8"), "original")

    def test_discard_targets_only_the_selected_output(self):
        with tempfile.TemporaryDirectory() as folder:
            jobs = Jobs(None)
            jobs.cache = Path(folder).resolve()
            movie = jobs.cache / "clip.mkv"
            movie.touch()
            index = jobs.key(movie, 1)
            outputs = [jobs.cache / name / "subtitles.srt" for name in ("tmp1", "tmp2")]
            for output in outputs:
                output.parent.mkdir()
                output.touch()
                index.write_text(json.dumps({"file": str(output.relative_to(jobs.cache)), "name": "AI"}), "utf8")
                self.assertTrue(jobs.restore(movie, 1))
            jobs.output = outputs[1]
            jobs.folder = jobs.output.parent
            proc = jobs.proc = Mock()
            jobs.discard(outputs[0], synced=False)
            proc.kill.assert_not_called()
            self.assertTrue(index.exists() and outputs[1].exists())
            jobs.discard(outputs[1], synced=False)
            proc.kill.assert_called_once()
            self.assertFalse(index.exists() or outputs[1].exists())

    def test_restored_track_names(self):
        with tempfile.TemporaryDirectory() as folder:
            jobs = Jobs(None)
            jobs.cache = Path(folder).resolve()
            media = jobs.cache / "movie.mp4"
            subtitles = jobs.cache / "captions.srt"
            media.touch()
            subtitles.touch()
            names = []
            jobs.ready.connect(lambda path, name: names.append(name))
            for source, stored, expected in [
                (subtitles, "Synchronizované", "Synced"),
                ("", "AI · Originál", "AI · Original"),
                ("", "AI · SK", "AI · SK"),
            ]:
                data = {"file": subtitles.name, "name": stored}
                jobs.key(media, 1, source).write_text(json.dumps(data), "utf8")
                self.assertTrue(jobs.restore(media, 1, source))
                self.assertEqual(names[-1], expected)


class SoundTests(unittest.TestCase):
    def test_off(self):
        self.assertEqual(filters(False), "")

    def test_dynamic_range(self):
        tone = np.sin(2*np.pi*1000*np.arange(96000)/48000)
        samples = np.concatenate([tone*.01,tone*.95]).astype("f")
        for ceiling in (-24,-12,-1):
            processed = subprocess.check_output(
                ["ffmpeg","-loglevel","error","-f","f32le","-ar","48000","-ac","1","-i","-",
                 "-af",filters(True,ceiling),"-f","f32le","-"],input=samples.tobytes())
            y = np.frombuffer(processed,dtype="f")[::2]
            self.assertLessEqual(20*np.log10(abs(y).max()),ceiling+.01)
            self.assertLess(20*np.log10(abs(y[144000:180000]).max()/abs(y[48000:86000]).max()),12)


if __name__ == "__main__":
    unittest.main()
