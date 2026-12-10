"""How long a manuscript reads aloud and how many beats it gets; or how long a pulled film runs.

    python3 -I .claude/skills/paperwing-long-film/scripts/storylen.py paperwing/runs/<name>_long_<lang>.txt
    python3 -I .claude/skills/paperwing-long-film/scripts/storylen.py --film <pulled project dir> [<dir>...]

A manuscript: each paragraph's estimated reading time and beats, then the total, using the same estimate the pipeline
uses for "beats": "story" (pipeline.estimate_speech_seconds_server, one beat per STORY_BEAT_SEC). A film: its length
as the export cuts it (review.timeline plus the end card) and each beat's span, with the beats outside 5-11 s marked.
"""
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

from paperwing.pipeline import STORY_BEAT_SEC, estimate_speech_seconds_server, story_beats  # noqa: E402

# Kuafu (experiments/kuafu-long): a 345 s estimate gave a 5.0 min film (the Director's lines are a little shorter than
# the manuscript); 9 lines lengthened by ~17 s gave 5.3 min. So aim at 360-380 s for a film of 5:00-5:30.
TARGET_SEC = (360, 380)
FILM_PER_ESTIMATE = 300 / 345  # one data point (Kuafu v1); treat the prediction as rough


def lang_of(text: str) -> str:
    return "zh" if re.search(r"[一-鿿]", text) else "en"


def manuscript(path: str):
    text = Path(path).read_text(encoding="utf-8")
    lang = lang_of(text)
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    unit = "chars" if lang == "zh" else "words"

    def size(t):
        return len(re.sub(r"\s+", "", t)) if lang == "zh" else len(t.split())

    print(f"{path} ({lang}): {len(paras)} paragraphs")
    for i, p in enumerate(paras, 1):
        s = estimate_speech_seconds_server(p, lang)
        print(f"  {i:2d}. {size(p):4d} {unit}  ~{s:3d} s  ~{s / STORY_BEAT_SEC:4.1f} beats  {p[:28].replace(chr(10), ' ')}...")
    total = estimate_speech_seconds_server(text, lang)
    beats = story_beats(text, lang)
    film = total * FILM_PER_ESTIMATE / 60
    print(f"total: {size(text)} {unit}, ~{total} s read aloud, {beats} beats with \"beats\": \"story\" "
          f"(capped at 60), predicted film ~{film:.1f} min")
    lo, hi = TARGET_SEC
    if total < lo:
        need = (lo - total) * (3.1 if lang == "zh" else 2.15)
        print(f"short for a 5-min film: add ~{need:.0f} {unit} (aim at {lo}-{hi} s)")
    elif total > 470:
        print("too long: past ~470 s the storyboard would want more than 60 beats; cut, or accept fewer, longer beats")
    elif total > hi:
        print(f"longer than the 5-minute target (aim {lo}-{hi} s): fine if the owner wants ~{film:.1f} min, else cut "
              f"~{(total - hi) * (3.1 if lang == 'zh' else 2.15):.0f} {unit}")
    else:
        print(f"in range for a film of 5:00-5:30 (aim {lo}-{hi} s)")


def film(dirs):
    from paperwing.cinema import END_CARD_DURATION_SEC
    from paperwing.review import timeline
    for d in dirs:
        p = json.loads(Path(d, "project.json").read_text(encoding="utf-8"))
        tl = timeline(p)
        end = tl[-1]["end"]
        secs = end + END_CARD_DURATION_SEC
        mins = secs / 60
        m, s = divmod(int(secs), 60)
        print(f"{d}: {len(tl)} beats, story ends at {end:.1f} s, film {mins:.2f} min ({m}:{s:02d})"
              + ("  << under 5 min: lengthen a few lines (manifest \"lines\")" if mins < 5 else ""))
        spans = [(b["index"], b["end"] - b["start"]) for b in tl]
        print("  " + " ".join(f"{i}:{s:.1f}" + ("!" if s < 5 or s > 11 else "") for i, s in spans))


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    if args[0] == "--film":
        film(args[1:])
    else:
        manuscript(args[0])
