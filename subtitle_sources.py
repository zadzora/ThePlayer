"""Discover local text tracks without loading the AI worker in the player."""
from pathlib import Path

SUBS = (".srt", ".ass", ".ssa", ".vtt")
LANGUAGES = [("Chinese","zh"), ("Croatian","hr"), ("Czech","cs"), ("Dutch","nl"),
             ("English","en"), ("French","fr"), ("German","de"), ("Hungarian","hu"),
             ("Italian","it"), ("Japanese","ja"), ("Korean","ko"), ("Polish","pl"),
             ("Portuguese","pt"), ("Romanian","ro"), ("Russian","ru"), ("Slovak","sk"),
             ("Spanish","es"), ("Swedish","sv"), ("Turkish","tr"), ("Ukrainian","uk")]
ALIASES = dict(zip("zho hrv ces nld eng fra deu hun ita jpn kor pol por ron rus slk spa swe tur ukr".split(),
                   (code for _, code in LANGUAGES), strict=True))
ALIASES.update(chi="zh", cze="cs", dut="nl", fre="fr", ger="de", rum="ro", slo="sk")
for name, code in LANGUAGES:
    ALIASES[name.lower()] = ALIASES[code] = code


def language_code(tag):
    return ALIASES.get((tag or "").lower().split("-")[0], "")


def sidecars(media):
    if not media:
        return []
    movie = Path(media)
    prefix = movie.stem.lower() + "."
    matches = []
    try:
        for path in movie.parent.iterdir():
            ext = path.suffix.lower()
            if ext not in SUBS or not path.name.lower().startswith(prefix):
                continue
            tags = path.stem.lower()[len(prefix):].split(".")
            if any(tag and not language_code(tag) and tag not in ("sdh", "cc") for tag in tags):
                continue
            if path.is_file():
                matches.append(path)
    except OSError:
        pass
    return sorted(matches, key=lambda p: (SUBS.index(p.suffix.lower()), len(p.name), p.name.lower()))


def text_sources(media, current, tracks):
    paths = dict.fromkeys(([Path(current)] if current else []) + sidecars(media))
    sources = []
    for path in paths:
        stem = path.stem.lower()
        movie = Path(media).stem.lower()
        tags = stem[len(movie):].split(".") if stem.startswith(movie + ".") or stem == movie else stem.split(".")
        lang = next((language_code(tag) for tag in reversed(tags[1:]) if language_code(tag)), "")
        sources.append(dict(path=str(path), label=path.name, language=lang))
    for t in sorted(tracks, key=lambda t: not t.get("selected")):
        if (t.get("external") or t.get("forced") or t.get("commentary") or t.get("ff-index") is None
                or t.get("codec") not in {"subrip", "srt", "ass", "ssa", "webvtt", "mov_text", "text"}):
            continue
        label = f"Track {t['id']} · " + (t.get("title") or t.get("lang") or t["codec"])
        sources.append(dict(stream=t["ff-index"], label=label, language=language_code(t.get("lang"))))
    return sources
