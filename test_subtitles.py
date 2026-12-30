import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import captions
from dialogue import Names, translate_cues, translate_names
from subtitle_sources import sidecars, text_sources


class SubtitleInputTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.movie = self.folder / "Movie.1.mkv"
        self.srt = self.folder / "Movie.1.srt"
        self.srt.write_text("1\n00:00:02,030 --> 00:00:04,567\nDr. Allen Brave\n\n"
                            "2\n00:00:05,000 --> 00:00:06,000\nThat's not our sun.\n\n"
                            "3\n00:00:07,000 --> 00:00:08,000\nThat's not our son.\n", "utf8")
        self.job = dict(source="", media=str(self.movie), track=1, target="sk", language="",
                        inputs=text_sources(self.movie, "", []), out=str(self.folder/"out.srt"))

    def test_auto_priority_and_track_filter(self):
        for name in ("Movie.1.eng.sdh.srt", "Movie.1.ass", "Movie.1.en.forced.srt",
                     "Movie.1.ThePlayer.srt", "Movie.11.srt"):
            (self.folder / name).touch()
        self.assertEqual([p.name for p in sidecars(self.movie)],
                         ["Movie.1.srt", "Movie.1.eng.sdh.srt", "Movie.1.ass"])
        track = {"id": 2, "ff-index": 4, "codec": "subrip", "lang": "slk"}
        items = text_sources(self.movie, str(self.srt),
                             [dict(track, forced=True), dict(track, external=True),
                              dict(track, codec="hdmv_pgs_subtitle"), track])
        self.assertEqual([i["language"] for i in items], ["", "en", "", "sk"])
        self.assertEqual(items[-1]["stream"], 4)

    def test_missing_or_unreadable_inputs(self):
        self.srt.write_text("not a subtitle", "utf8")
        self.assertIsNone(captions.read_input(self.job, Mock()))
        self.job["fallback"] = False
        with self.assertRaises(ValueError):
            captions.read_input(self.job, Mock())
        self.srt.unlink()
        self.job.update(fallback=True, track=None)
        with self.assertRaises(ValueError):
            captions.read_input(self.job, Mock())

    def test_webvtt_saved_with_srt_extension(self):
        self.srt.write_bytes(b"WEBVTT\r\n\r\n00:00:02.030 --> 00:00:04.567\r\nOne\r\nTwo\r\n")
        cue, = captions.load_subs(self.srt)
        self.assertEqual((cue.start, cue.end, cue.plaintext), (2030, 4567, "One\nTwo"))

    def test_sync_reuses_only_identical_lines_with_verified_timing(self):
        source = self.folder / "other-cut.srt"
        source.write_text(self.srt.read_text("utf8").replace("02,030", "01,000"), "utf8")
        job = dict(self.job, source=str(source))
        subs = captions.load_subs(source)
        voice = Mock()
        with patch("captions.estimate", side_effect=ValueError("ambiguous")) as estimate:
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                captions.match_timing(job, subs, voice)
            self.assertEqual(estimate.call_count, 2)
            self.assertEqual(subs[0].start, 1000)
        with patch("captions.estimate", side_effect=[ValueError(), (0, 1)]) as estimate:
            self.assertEqual(captions.match_timing(job, subs, voice), (0, 1, True))
            self.assertEqual(subs[0].start, 2030)
            self.assertEqual(captions.load_subs(source)[0].start, 1000)
            self.assertEqual(estimate.call_args.args[1][0], (2030, 4567))
        self.srt.write_text(self.srt.read_text("utf8").replace("Brave", "Smith"), "utf8")
        with patch("captions.estimate", side_effect=ValueError("ambiguous")) as estimate:
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                captions.match_timing(job, captions.load_subs(source), voice)
            estimate.assert_called_once()

    def test_worker_component_error_does_not_blame_audio(self):
        (self.folder / "request.json").write_text(json.dumps(dict(self.job, source=str(self.srt))), "utf8")
        with patch("captions.sync", side_effect=captions.zlib.error("incorrect header check")):
            self.assertEqual(captions.main(self.folder), 1)
        message, percent, _ = json.loads((self.folder / "progress.json").read_text("utf8"))
        self.assertEqual(percent, -1)
        self.assertIn("Restart ThePlayer", message)

    def test_no_audio_or_translation_needed(self):
        self.job.update(track=None, target="en")
        self.job["inputs"][0]["language"] = "en"
        with patch("captions.Translator", side_effect=AssertionError):
            data = captions.read_input(self.job, Mock())
            captions.translate_file(self.job, Mock(), "cpu", data)
        self.assertEqual(self.srt.read_text("utf8").strip(), Path(self.job["out"]).read_text("utf8").strip())

    @unittest.skipUnless((captions.MODELS / "translation/model.bin").exists(), "prepare.py required")
    def test_offline_translation_from_text_preserves_timing_and_names(self):
        original = self.srt.read_bytes()
        (self.folder / "request.json").write_text(json.dumps(self.job), "utf8")
        with patch("captions.generate", side_effect=AssertionError("unexpected speech recognition")):
            self.assertEqual(captions.main(self.folder), 0)
        result = captions.load_subs(self.job["out"])
        self.assertEqual(original, self.srt.read_bytes())
        self.assertEqual([(e.start, e.end) for e in result], [(2030, 4567), (5000, 6000), (7000, 8000)])
        self.assertIn("Dr. Allen Brave", result[0].plaintext)
        self.assertIn("slnko", result[1].plaintext.lower())
        self.assertIn("syn", result[2].plaintext.lower())


class DialogueTests(unittest.TestCase):
    def test_repeated_names_and_missing_marker(self):
        names = Names()
        names.learn(["Dr. Allen Brave is here."])
        self.assertEqual(names.mask("Where is Brave?")[1], ["Brave"])
        self.assertEqual(names.mask("dr allen brave")[1], ["Dr Allen Brave"])
        self.assertEqual(names.mask("Be brave!")[1], [])
        def decoder(lines):
            return ["Ahoj," for _ in lines]
        self.assertEqual(translate_names(["Hello, Dr. Allen Brave!"], names, decoder),
                         ["Ahoj, Dr. Allen Brave!"])

    def test_continuations_and_distinct_speakers(self):
        engine = Mock()
        engine.convert.return_value = ["To nie je naše slnko.", "- Áno.", "- Nie."]
        cues = [(1, 2, "That's not"), (2.1, 3, "our sun."), (4, 5, "- Yes.\n- No.")]
        result = translate_cues(cues, engine, "en", "sk")
        engine.convert.assert_called_once_with(["That's not our sun.", "- Yes.", "- No."], "en", "sk")
        self.assertEqual(" ".join(result[:2]), "To nie je naše slnko.")
        self.assertEqual(result[2], "- Áno.\n- Nie.")
