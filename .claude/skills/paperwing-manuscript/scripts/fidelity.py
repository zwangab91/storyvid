"""Where the storyboard departs from the manuscript, beat by beat: a map of where to look, not a target.

    python3 -I .claude/skills/paperwing-manuscript/scripts/fidelity.py <pulled project dir> [manuscript.txt]
        [--min 0.8] [--protect "<text>"]... [--lines out.json] [--all]

The Director (the storyboard call) retells the manuscript in beat-sized lines of its own. Word for word is not the
goal: the manuscript is written to be read and to direct the pictures, while a beat's line has about 8 s and the
picture shows the rest. On Kuafu, 12 of the 42 manuscript stretches would run longer than one beat. But the
rewrite can lose what matters. Kuafu's storyboard dropped 后土 and added a contradiction (一刻也不肯停下), and both
were found only after the clips were paid for.

This lines up each beat's narration with the manuscript and cuts the manuscript into the stretch each beat tells,
at the nearest sentence or clause end. It prints:

- every beat: how close its line is to that stretch (1.00 = the same words; `!!` under --min), the stretch, and
  the line if it differs;
- what the Director dropped and what it added, at least 4 characters (Chinese) or 3 words (English) long;
- how much of the first and last paragraph kept its words, and of each --protect text (a line whose meaning must
  survive).

Read the dropped and added lists against SKILL.md step 10's five checks: the spirit and the ending's turn, the
facts, the plants and payoffs, contradictions, and ornament. A low number is only a place to read.

With --lines it writes, for the beats under --min (with --all: every beat whose line differs), the manuscript's
stretch as a starting point: {"<beat>": [stretch, null]}. Use it only for beats that fail a check. Trim each one to
a beat's length and to what the picture can't show, in the manuscript's voice. A stretch marked "long for one beat"
needs trimming. The translation is null on purpose: write each one yourself. The manifest refuses a null.

The manuscript defaults to the project's own sourceText (the story text the storyboard was made from).
"""
import argparse
import difflib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

from paperwing.pipeline import estimate_speech_seconds_server  # noqa: E402

ZH = re.compile(r"[一-鿿]")
SENT_END = set("。！？!?")
CLAUSE_END = set("；;：:")
COMMA = set("，,、")
CLOSERS = set("”’\"')）」』")
LONG_SEC = 11


def tokens(text: str, lang: str):
    """[(token, start, end)] in `text`: characters for Chinese (CJK and digits/letters), lowercase words for
    English. Punctuation and spaces are not tokens, so a changed comma doesn't count as a change."""
    if lang == "zh":
        return [(m.group(0), m.start(), m.end()) for m in re.finditer(r"[一-鿿]|[A-Za-z0-9]+", text)]
    return [(m.group(0).lower(), m.start(), m.end()) for m in re.finditer(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)?", text)]


def cut_points(text: str):
    """{position just after a sentence/clause/comma end: penalty}. Lower penalty = better place to cut."""
    out = {}
    for i, ch in enumerate(text):
        if ch in SENT_END or ch in CLAUSE_END or ch in COMMA or (ch == "." and (i + 1 == len(text) or text[i + 1].isspace())):
            j = i + 1
            while j < len(text) and text[j] in CLOSERS:
                j += 1
            pen = 0 if (ch in SENT_END or ch == ".") else 3 if ch in CLAUSE_END else 6
            out[j] = min(pen, out.get(j, 99))
        elif ch == "\n":
            out[i] = -1  # a paragraph end is the best cut of all
    return out


def snap(pos: int, cuts: dict, lo: int, hi: int, window: int) -> int:
    best, cost = pos, None
    for p, pen in cuts.items():
        if lo < p < hi and abs(p - pos) <= window:
            c = abs(p - pos) + pen * (2 if window > 30 else 1)
            if cost is None or c < cost:
                best, cost = p, c
    return best


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("project", help="a pulled project dir (or its project.json)")
    ap.add_argument("manuscript", nargs="?", help="the manuscript (default: the project's sourceText)")
    ap.add_argument("--min", type=float, default=0.8, help="a line under this closeness is proposed (default 0.8)")
    ap.add_argument("--protect", action="append", default=[], help="text that must be in the film word for word")
    ap.add_argument("--lines", help="write the draft lines map here")
    ap.add_argument("--all", action="store_true", help="propose every beat whose line differs")
    a = ap.parse_args()

    pj = Path(a.project)
    p = json.loads((pj / "project.json" if pj.is_dir() else pj).read_text(encoding="utf-8"))
    ms = Path(a.manuscript).read_text(encoding="utf-8") if a.manuscript else (p.get("sourceText") or "")
    ms = re.sub(r"\r\n?", "\n", ms).strip()
    if not ms:
        sys.exit("no manuscript: give its path (the project has no sourceText)")
    lang = "zh" if ZH.search(ms) else "en"
    scenes = sorted(p["scenes"], key=lambda s: s["index"])
    lines = [s.get("narrationText") or "" for s in scenes]

    mt = tokens(ms, lang)
    M = [t for t, _, _ in mt]
    N, owner = [], []  # narration tokens, and the beat each belongs to
    for b, line in enumerate(lines):
        for t, _, _ in tokens(line, lang):
            N.append(t)
            owner.append(b)
    sm = difflib.SequenceMatcher(None, M, N, autojunk=False)
    ops = sm.get_opcodes()
    kept = sum(i2 - i1 for op, i1, i2, _, _ in ops if op == "equal")

    def to_ms(j: int) -> float:
        """A narration token position -> the manuscript token position it corresponds to."""
        for op, i1, i2, j1, j2 in ops:
            if op != "delete" and j1 <= j < j2:
                if op == "equal":
                    return i1 + (j - j1)
                if op == "insert":
                    return i1
                return i1 + (j - j1) * (i2 - i1) / max(1, j2 - j1)
        return len(M)

    # beat boundaries in narration tokens -> manuscript character offsets, snapped to punctuation
    starts, n = [], 0
    for line in lines:
        starts.append(n)
        n += len(tokens(line, lang))
    cuts_at = cut_points(ms)
    offs = [0]
    for b in range(1, len(lines)):
        ti = min(int(round(to_ms(starts[b]))), len(M))
        pos = mt[ti][1] if ti < len(M) else len(ms)
        if pos <= offs[-1] or not lines[b - 1].strip():
            offs.append(max(offs[-1], pos if not lines[b - 1].strip() else offs[-1]))  # no words of its own
            continue
        offs.append(snap(pos, cuts_at, offs[-1], len(ms), 14 if lang == "zh" else 40))
    offs.append(len(ms))
    spans = [re.sub(r"\s*\n\s*", "" if lang == "zh" else " ", ms[offs[b]:offs[b + 1]].strip()) for b in range(len(lines))]

    def norm(t):
        return [x for x, _, _ in tokens(t, lang)]

    unit = "chars" if lang == "zh" else "words"
    print(f"{len(lines)} beats; manuscript {len(M)} {unit}, narration {len(N)} {unit}; "
          f"{kept / max(1, len(M)):.0%} of the manuscript kept word for word")
    print()
    proposals = {}
    for b, (line, span) in enumerate(zip(lines, spans)):
        r = difflib.SequenceMatcher(None, norm(span), norm(line), autojunk=False).ratio() if span or line else 1.0
        sec = estimate_speech_seconds_server(span, lang) if span else 0
        mark = "  " if r >= a.min else "!!"
        shown = span or "(nothing: the Director moved this here from elsewhere, or made it up)"
        print(f"{mark} beat {scenes[b]['index']:2d}  {r:.2f}  {shown}" + (f"   [~{sec} s: long for one beat]" if sec > LONG_SEC else ""))
        if norm(span) != norm(line):
            print(f"{'':16}now: {line}")
        if span and norm(span) != norm(line) and (r < a.min or a.all):
            proposals[str(scenes[b]["index"])] = [span, None]

    minimal = 4 if lang == "zh" else 3
    joiner = "" if lang == "zh" else " "

    def para_of(tok_i: int) -> int:
        return ms[:mt[min(tok_i, len(mt) - 1)][1]].count("\n\n") + 1

    print("\ndropped (in the manuscript, not in the film):")
    for op, i1, i2, j1, j2 in ops:
        if op in ("delete", "replace") and i2 - i1 >= minimal:
            print(f"  ¶{para_of(i1):<3d} {ms[mt[i1][1]:mt[i2 - 1][2]]}" + (f"   (now: {joiner.join(N[j1:j2])})" if op == "replace" else ""))
    print("\nadded (in the film, not in the manuscript):")
    for op, i1, i2, j1, j2 in ops:
        if op == "insert" and j2 - j1 >= minimal:
            print(f"  beat {scenes[owner[j1]]['index']:<3d} {joiner.join(N[j1:j2])}")

    equal = [False] * len(M)
    for op, i1, i2, _, _ in ops:
        if op == "equal":
            for i in range(i1, i2):
                equal[i] = True
    paras = [m for m in re.finditer(r"[^\n]+", ms)]
    checks = [("first paragraph", paras[0].start(), paras[0].end()), ("last paragraph", paras[-1].start(), paras[-1].end())]
    for t in a.protect:
        at = ms.find(t)
        if at < 0:
            print(f"\n--protect {t!r}: not in the manuscript")
            continue
        checks.append((f"protect {t[:24]}", at, at + len(t)))
    print()
    for name, c0, c1 in checks:
        idx = [i for i, (_, s0, _) in enumerate(mt) if c0 <= s0 < c1]
        share = sum(equal[i] for i in idx) / max(1, len(idx))
        print(f"{name}: {share:.0%} word for word" + ("" if share >= 0.95 else "  <- read it: did what it says survive?"))

    if a.lines:
        Path(a.lines).write_text(json.dumps(proposals, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"\n{len(proposals)} starting points -> {a.lines} (only for beats that fail a check; trim each, and "
              "write its translation: they are null)")


if __name__ == "__main__":
    main()
