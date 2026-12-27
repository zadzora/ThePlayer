"""Keep English character names intact and translate unfinished sentences together."""
import re


_WORD = r"[A-Z][a-zA-Z]+(?:[-'’][A-Z][a-zA-Z]+)*"
_TITLE = r"(?i:dr|mr|mrs|ms|prof|sgt|lt|capt|rev)\.?"
_TITLED = re.compile(rf"\b{_TITLE} +(?P<name>{_WORD}(?: +{_WORD}){{0,2}})\b")
_LOWER = re.compile(rf"\b{_TITLE} +(?P<name>[a-z]+(?: +[a-z]+)?)\b")
_PAIR = re.compile(rf"\b({_WORD}) +({_WORD})\b")
_COMMON = set("""
    a an the this these that those i we they you he she it my your our their his her its
    hello hey hi dear oh yes no ok okay thank thanks please good morning evening night
    what where who why when how which there here welcome well if but and or so then now
    do did does can could should will would may must have has had to is are was were
    be been for in from of on at with about come go look listen call meet tell ask see
    stop wait let get give take find help sorry not just said says mr mrs ms dr doctor
""".split())
_MARK = re.compile(r"ZXQ\s*(\d+)", re.I)


class Names:
    def __init__(self):
        self.known = set()

    def learn(self, lines):
        before = len(self.known)
        for line in lines:
            for match in _TITLED.finditer(line):
                self.known.update(w for w in match["name"].split() if w.lower() not in _COMMON)
            for first, last in _PAIR.findall(line):
                if (first.lower() not in _COMMON and last.lower() not in _COMMON
                        and not first.isupper() and not last.isupper()):
                    self.known.update((first, last))
        if before and before == len(self.known):
            return
        words = "|".join(map(re.escape, sorted(self.known, key=len, reverse=True)))
        self.pattern = re.compile(rf"\b(?:{words})(?: +(?:{words}))*\b") if words else None

    def mask(self, line):
        if "zxq" in line.lower():
            return line, []
        names = []

        def mark(match):
            name = match[0]
            if match.re is _LOWER:
                words = match["name"].split()
                if any(word in _COMMON for word in words):
                    return name
                name = name.title()
            names.append(name)
            return f"ZXQ{len(names)}"

        line = _TITLED.sub(mark, line)
        line = _LOWER.sub(mark, line)
        if self.pattern:
            line = self.pattern.sub(mark, line)
        return line, names


def unmask(text, names):
    """Reject dropped, duplicated or invented placeholders."""
    if not names:
        return text
    if sorted(int(i) for i in _MARK.findall(text)) != list(range(1, len(names)+1)):
        return None
    return _MARK.sub(lambda m: names[int(m[1])-1], text)


def translate_names(lines, names, translate):
    names.learn(lines)
    masked = [names.mask(line) for line in lines]
    output = translate([text for text, _ in masked])
    for i, (text, saved) in enumerate(masked):
        if not saved:
            continue
        restored = unmask(output[i], saved)
        if restored is None:
            # A decoder can change a marker. Translate only the surrounding prose.
            parts = _MARK.split(text)
            indices = [j for j in range(0, len(parts), 2) if any(c.isalpha() for c in parts[j])]
            if indices:
                for j, phrase in zip(indices, translate([parts[j].strip() for j in indices])):
                    parts[j] = parts[j].replace(parts[j].strip(), phrase)
            for j in range(1, len(parts), 2):
                parts[j] = saved[int(parts[j])-1]
            restored = "".join(parts)
        output[i] = restored
    return output


def translate_cues(cues, translator, src, dest):
    """Join a continuation across a short gap, retaining both original time slots."""
    groups = []
    for start, end, text in cues:
        if groups and len(groups[-1]) == 1:
            _, previous_end, previous = groups[-1][0]
            if (0 <= start - previous_end <= 0.6 and text[:1].islower()
                    and previous[-1:] not in ".!?…:。！？" and "\n-" not in previous
                    and len(text) + len(previous) <= 150 and dest not in {"zh", "ja"}):
                groups[-1].append((start, end, text))
                continue
        groups.append([(start, end, text)])
    phrases = [" ".join(c[2] for c in group) for group in groups]
    # Translate separate speakers independently, while joining soft line wraps.
    parts = [[s.replace("\n", " ") for s in re.split(r"\n(?=\s*[-–—])", phrase)] for phrase in phrases]
    translated = iter(translator.convert([s for lines in parts for s in lines], src, dest))
    result = []
    for group, original, lines in zip(groups, phrases, parts):
        text = "\n".join(next(translated) for _ in lines)
        if len(group) == 1:
            result.append(text)
            continue
        boundary = len(text) * len(group[0][2]) / len(original)
        spaces = [m.start() for m in re.finditer(" ", text)]
        if spaces:
            split = min(spaces, key=lambda pos: abs(pos - boundary))
            result.extend((text[:split], text[split+1:]))
        else:
            result.extend(translator.convert([c[2] for c in group], src, dest))
    return result
