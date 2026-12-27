"""Run in the development environment with python -m unittest -v."""
import json
from pathlib import Path
import tempfile
import subprocess
import unittest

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
