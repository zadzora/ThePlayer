"""Offline caption worker. This module runs in a separate, cancellable process."""
import json
import os
from pathlib import Path
import re
import sys
import textwrap
import traceback

import numpy as np
import pysubs2

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"
RATE = 16000
STEP = 0.032


def audio_blocks(path, track, seconds):
    """Decode only the selected stream. Preserve gaps and the container time origin."""
    import av
    with av.open(path, options={"protocol_whitelist": "file"}) as container:
        if not container.streams.audio:
            raise ValueError("This file has no audio track.")
        stream = next((s for s in container.streams.audio if s.index == track), None)
        if stream is None:
            raise ValueError("The selected audio track is unavailable.")
        origin = (container.start_time or 0) / av.time_base
        resampler = av.AudioResampler(format="flt", layout="mono", rate=RATE)
        pos = 0
        data = np.empty(seconds * RATE, dtype=np.float32)
        used = 0

        def frames():
            for packet in container.demux(stream):
                try:
                    for frame in packet.decode():
                        yield from resampler.resample(frame)
                except av.error.InvalidDataError:
                    continue
            yield from resampler.resample(None)

        for frame in frames():
            samples = frame.to_ndarray().reshape(-1)
            offset = round((frame.time - origin) * RATE) - pos if frame.pts is not None else 0
            if abs(offset) < RATE * 0.03:
                offset = 0
            if offset > RATE * 3600:
                raise ValueError("The audio track has invalid timestamps.")
            samples = samples[max(0, -offset):]
            pad = max(0, offset)
            while pad or len(samples):
                count = min(len(data) - used, pad or len(samples))
                if pad:
                    data[used:used+count] = 0
                    pad -= count
                else:
                    data[used:used+count] = samples[:count]
                    samples = samples[count:]
                used += count
                pos += count
                if used == len(data):
                    yield data
                    data = np.empty_like(data)
                    used = 0
        if used:
            yield data[:used]


def load_subs(path):
    raw = Path(path).read_bytes()
    enc = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    try:
        text = raw.decode(enc)
    except UnicodeDecodeError:
        text = raw.decode("cp1250", "replace")
    ext = Path(path).suffix.lower()[1:]
    subs = pysubs2.SSAFile.from_string(text, format_="vtt" if ext == "vtt" else ext)
    if not subs:
        raise ValueError("This file contains no readable subtitles.")
    return subs


def estimate(voice, spans):
    """Cross-correlate the speech pattern with each likely frame-rate conversion."""
    voice = np.asarray(voice, dtype=float)
    n = len(voice)
    uncertain = "No reliable match found. The original timing is unchanged."
    if n < 60 or len(spans) < 2 or (voice > 0.45).sum() < 24:
        raise ValueError(uncertain)
    spans = np.array(spans, dtype=float) / (1000 * STEP)
    fft_size = 1 << (2*n - 1).bit_length()
    voice -= voice.mean()
    norm = np.linalg.norm(voice)
    spectrum = np.fft.rfft(voice, fft_size)
    limit = min(int(300 / STEP), n // 2)
    shifts = np.arange(-limit, limit + 1)
    rates = [1]
    if n * STEP >= 150:
        rates += [24/25, 25/24, 1000/1001, 1001/1000, 960/1001, 1001/960]
    best = None
    for rate in rates:
        # Keep trailing subtitle reading time from biasing the start of speech.
        indices = np.rint(spans * rate).astype(int).clip(0, n)
        pattern = np.zeros(n + 1)
        starts, ends = indices.T
        ends = ends - np.minimum(6, (ends-starts)//5)
        np.add.at(pattern, starts, 1)
        np.add.at(pattern, ends, -1)
        mask = (np.cumsum(pattern)[:n] > 0).astype(float)
        mask -= mask.mean()
        denom = np.linalg.norm(mask) * norm
        if not denom:
            continue
        scores = np.fft.irfft(spectrum * np.fft.rfft(mask, fft_size).conj(), fft_size)[shifts] / denom
        idx = int(scores.argmax())
        score = scores[idx] - (0.012 if rate != 1 else 0)
        if best is None or score > best[0]:
            best = score, int(shifts[idx]), rate, scores
    if best is None or best[0] < (0.28 if n * STEP < 90 else 0.12):
        raise ValueError(uncertain)
    score, shift, rate, scores = best
    alternatives = scores[np.abs(shifts-shift) > 2/STEP]
    if alternatives.size and score < alternatives.max() + 0.018:
        raise ValueError(uncertain)
    return shift * STEP, rate


def sync(job, report):
    subs = load_subs(job["source"])
    spans = [(e.start, e.end) for e in subs if not e.is_comment and e.end > e.start
             and re.search(r"\w", e.plaintext) and not re.fullmatch(r"\s*\[.*?\]\s*", e.plaintext)]
    from faster_whisper.vad import get_vad_model
    model = get_vad_model()
    parts = []
    for i, block in enumerate(audio_blocks(job["media"], job["track"], 32)):
        parts.append(model(np.pad(block, (0, -len(block) % 512))).reshape(-1))
        report("Detecting speech", min(94, int(94 * (i+1)*32 / max(1, job["duration"]))))
    if not parts:
        raise ValueError("No audio found.")
    report("Matching subtitles to speech", 96)
    offset, factor = estimate(np.concatenate(parts), spans)
    for e in subs:
        e.start = max(0, round(e.start * factor + offset*1000))
        e.end = max(0, round(e.end * factor + offset*1000))
    subs.events = [e for e in subs if e.end > e.start]
    subs.save(job["out"], encoding="utf-8")
    return f"Subtitles synced  ·  {offset:+.2f} s" + (f"  ·  ×{factor:.4f}" if factor != 1 else "")


class Translator:
    def __init__(self, device):
        import ctranslate2
        import sentencepiece
        folder = MODELS / "translation"
        self.engine = ctranslate2.Translator(str(folder), device=device, compute_type="int8_float16" if device == "cuda" else "int8", intra_threads=4)
        self.tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(folder / "sentencepiece.bpe.model"))
        self.codes = set(json.loads((folder / "shared_vocabulary.json").read_text("utf8")))

    def convert(self, lines, src, dest):
        src = {"jw": "jv"}.get(src, src)
        if f"__{src}__" not in self.codes or f"__{dest}__" not in self.codes:
            raise ValueError(f"Translation from {src} to {dest} is unavailable. Select Original language.")
        inputs = [[f"__{src}__", *self.tokenizer.encode(line, out_type=str), "</s>"] for line in lines]
        results = self.engine.translate_batch(inputs, target_prefix=[[f"__{dest}__"]] * len(inputs),
                                              beam_size=4, max_batch_size=16, max_decoding_length=180,
                                              no_repeat_ngram_size=4)
        return [self.tokenizer.decode(r.hypotheses[0][1:]).strip() or line for r, line in zip(results, lines)]


def phrases(segment):
    group = []
    for w in segment.words or []:
        if group and (len("".join(a.word for a in group)) + len(w.word) > 76
                      or w.end-group[0].start > 6 or w.start-group[-1].end > 0.85):
            yield group[0].start, group[-1].end, "".join(a.word for a in group).strip()
            group = []
        group.append(w)
    if group:
        yield group[0].start, group[-1].end, "".join(a.word for a in group).strip()
    elif not segment.words:
        yield segment.start, segment.end, segment.text.strip()


def generate(job, report, device):
    from faster_whisper import WhisperModel
    label = "GPU" if device == "cuda" else "CPU"
    report(f"Loading Whisper · {label}", 0)
    model = WhisperModel(str(MODELS / "whisper"), device=device, local_files_only=True,
                         compute_type="float16" if device == "cuda" else "int8", cpu_threads=6)
    translator = None
    subs = pysubs2.SSAFile()
    source = job.get("language") or None
    target = job["target"]
    step = 120
    for i, block in enumerate(audio_blocks(job["media"], job["track"], step)):
        base = i * step
        duration = max(job["duration"], 1)
        segments, info = model.transcribe(block, language=source, beam_size=3, word_timestamps=True,
                                          vad_filter=True, vad_parameters={"min_silence_duration_ms": 550},
                                          condition_on_previous_text=False)
        lines = []
        for seg in segments:
            lines.extend((a, b, text) for a, b, text in phrases(seg) if text)
            report(f"Transcribing · {info.language.upper()} · {label}", min(98, int(100*(base+seg.end)/duration)))
        if not lines:
            continue
        if info.language_probability > 0.65:
            source = info.language
        texts = [line[2] for line in lines]
        if target and target != info.language:
            report(f"Translating · {target.upper()}", min(99, int(100*(base+lines[-1][1])/duration)))
            translator = translator or Translator(device)
            texts = translator.convert(texts, info.language, target)
        for (start, end, _), text in zip(lines, texts):
            a = round(1000 * (base + start))
            b = max(a+750, round(1000 * (base + end + 0.18)))
            if subs:
                a = max(a, subs[-1].start+1)
                subs[-1].end = min(subs[-1].end, a)
            e = pysubs2.SSAEvent(start=a, end=max(a+1, b))
            e.plaintext = textwrap.fill(text, width=43, break_long_words=False)
            subs.append(e)
        subs.save(job["out"], encoding="utf-8")
        report("Preparing the next segment", min(99, int(100*(base+step)/duration)), len(subs))
    if not subs:
        raise ValueError("No speech detected in this track.")
    return "AI subtitles are ready. Open CC to save them."


def main(folder):
    folder = Path(folder)
    job = json.loads((folder / "request.json").read_text("utf8"))
    status = folder / "progress.json"

    def report(title, percent, count=0):
        status.write_text(json.dumps([title, percent, count]), encoding="utf8")

    try:
        report("Preparing audio", 0)
        if job["source"]:
            result = sync(job, report)
        else:
            dlls = ROOT / "gpu" if getattr(sys, "frozen", False) else Path(sys.prefix) / "Lib/site-packages/nvidia/cublas/bin"
            os.environ["PATH"] = str(dlls) + os.pathsep + os.environ["PATH"]
            import ctranslate2
            try:
                gpu = ctranslate2.get_cuda_device_count() > 0 and (dlls / "cublas64_12.dll").exists()
                result = generate(job, report, "cuda" if gpu else "cpu")
            except RuntimeError:
                if not gpu:
                    raise
                result = generate(job, report, "cpu")
        report(result, 100)
    except Exception as error:
        (folder / "error.log").write_text(traceback.format_exc(), "utf8")
        report(str(error) if isinstance(error, ValueError) else "Processing failed. Try another audio track.", -1)
        return 1
    return 0
