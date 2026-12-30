import json
import hashlib
from pathlib import Path
import sys
import tempfile

from PySide6.QtCore import QObject, QProcess, QTimer, Signal, QStandardPaths


class Jobs(QObject):
    progress = Signal(str)
    finished = Signal(str)
    ready = Signal(str, str)

    def __init__(self, parent):
        super().__init__(parent)
        self.proc = None
        self.syncing = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.cache = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)) / "Captions"
        self.indices = {}

    def key(self, media, track, source="", translated=False):
        parts = [track]
        if translated:
            parts.append("translation")
        for path in (media, source):
            if path:
                file = Path(path)
                stat = file.stat()
                parts.append([str(file.resolve()).casefold(),stat.st_size,stat.st_mtime_ns])
        return self.cache / (hashlib.sha256(json.dumps(parts).encode()).hexdigest()+".json")

    def restore(self, media, track, source="", translated=False):
        try:
            index = self.key(media,track,source,translated)
            data = json.loads(index.read_text("utf8"))
            # Deleting a synced copy opts this source out of automatic sync.
            # Explicit "Sync again" can still replace the marker.
            if source and not translated and data == {"auto_sync": False}:
                return True
            output = (self.cache / data["file"]).resolve()
            if self.cache not in output.parents or not output.is_file():
                return False
            # Older cache entries stored localized display names.
            name = data["name"]
            if source and not translated:
                name = "Synced"
            elif name == "AI · Originál":
                name = "AI · Original"
            self.indices[output] = index
            self.ready.emit(str(output), name)
            return True
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def discard(self, path, synced):
        output = Path(path).resolve()
        if (output.parent.parent != self.cache.resolve() or
                output.name not in ("sync.ass", "subtitles.srt")):
            raise ValueError("Not a generated subtitle file")
        if self.proc and output == self.output.resolve():
            self.cancel()
        index = self.indices.get(output)
        if index and index.is_file():
            # A newer translation of the same source can own this key now.
            data = json.loads(index.read_text("utf8"))
            if "file" in data and (self.cache / data["file"]).resolve() == output:
                if synced:
                    index.write_text(json.dumps({"auto_sync": False}), "utf8")
                else:
                    index.unlink(missing_ok=True)
        output.unlink(missing_ok=True)
        self.indices.pop(output, None)

    def start(self, media, track, duration, source="", target="", language="", inputs=None, fallback=True):
        self.cancel()
        self.syncing = bool(source)
        self.index = self.key(media,track,source)
        self.text_indices = {}
        for item in inputs or []:
            if "path" in item:
                try:
                    self.text_indices[item["path"]] = self.key(media,track,item["path"],translated=True)
                except OSError:
                    continue
        self.cache.mkdir(parents=True, exist_ok=True)
        self.folder = Path(tempfile.mkdtemp(dir=self.cache))
        self.output = self.folder / ("sync.ass" if source.lower().endswith((".ass", ".ssa")) else "subtitles.srt")
        self.name = "Synced" if source else "AI · " + (target.upper() or "Original")
        job = dict(media=media, track=track, duration=duration, source=source,
                   target=target, language=language, inputs=inputs or [], fallback=fallback, out=str(self.output))
        (self.folder/"request.json").write_text(json.dumps(job), "utf8")
        self.partial = 0
        self.proc = QProcess(self)
        self.proc.finished.connect(self.done)
        self.proc.errorOccurred.connect(self.error)
        args = [] if getattr(sys, "frozen", False) else [str(Path(__file__).with_name("player.py"))]
        self.proc.start(sys.executable, args+["--worker", str(self.folder)])
        self.progress.emit("Preparing subtitles…")
        self.timer.start(300)

    def state(self):
        try:
            return json.loads((self.folder/"progress.json").read_text("utf8"))
        except (OSError, ValueError):
            return "Preparing subtitles…", 0, 0

    def poll(self):
        text, percent, count = self.state()
        if 0 <= percent < 100:
            self.progress.emit(f"{text}   ·   {percent}%")
        if count > self.partial:
            self.ready.emit(str(self.output), self.name)
            self.partial = count

    def error(self, code):
        if code == QProcess.FailedToStart:
            self.done()

    def done(self, *_):
        if not self.proc or self.sender() is not self.proc:
            return
        self.timer.stop()
        text, percent, _ = self.state()
        self.proc.deleteLater()
        self.proc = None
        (self.folder/"request.json").unlink(missing_ok=True)
        if percent == 100:
            self.ready.emit(str(self.output), self.name)
            metadata = {"file":str(self.output.relative_to(self.cache)), "name":self.name}
            try:
                used = self.folder / "source.txt"
                index = self.text_indices.get(used.read_text("utf8")) if used.exists() else self.index
                if index:
                    index.write_text(json.dumps(metadata), "utf8")
                    self.indices[self.output.resolve()] = index
            except OSError:
                pass
        elif percent != -1:
            text = "Processing stopped. Check the application files."
        self.finished.emit(text)

    def cancel(self):
        self.timer.stop()
        if self.proc:
            proc, self.proc = self.proc, None
            proc.kill()
            proc.waitForFinished(2000)
            proc.deleteLater()
            (self.folder/"request.json").unlink(missing_ok=True)
            self.finished.emit("Processing canceled.")
