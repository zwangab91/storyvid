"""One audio file of a beat's line and all its takes, one after another, for the owner to choose by ear.

    python3 -I listen.py <film dir> <beat> [<beat> ...] [--takes 1 4 7] [--out takes.mp3]

For each beat: the line as the film plays it now, then each take (all, or those --takes names), with a short beep and
1.2 s of silence before each. It prints where each one starts, so the owner can say "beat 36, take 7" (or "the third
one"). The owner is the judge of a reading: the pitch plots only shortlist. For English words, where the plots say
nothing, this is the way to choose.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tonelib as T  # noqa: E402

SR = 24000


def dur(path: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1",
                          path], capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dir")
    ap.add_argument("beats", type=int, nargs="+")
    ap.add_argument("--takes", type=int, nargs="*", help="only these take numbers (default: every take)")
    ap.add_argument("--out", default="/tmp/takes.mp3")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="listen-") as d:
        beep = os.path.join(d, "beep.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=880:duration=0.15:sample_rate={SR}",
                        "-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=mono", "-filter_complex",
                        "[0]volume=0.3[b];[1]atrim=0:1.05[s];[b][s]concat=n=2:v=0:a=1", "-ac", "1", beep], check=True)
        items, t = [], 0.0
        for b in a.beats:
            s = T.beat(a.dir, b)
            rows = [(f"beat {b} line (as the film plays it)", T.line_wav(a.dir, s))]
            rows += [(f"beat {b} take {k}", p) for k, p in T.takes(a.dir, s) if not a.takes or k in a.takes]
            for name, path in rows:
                norm = os.path.join(d, f"{len(items):03d}.wav")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-ac", "1", "-ar", str(SR), norm], check=True)
                t += dur(beep)
                print(f"{int(t // 60)}:{t % 60:05.2f}  {name}")
                items += [beep, norm]
                t += dur(norm)
        lst = os.path.join(d, "list.txt")
        with open(lst, "w") as fh:
            fh.writelines(f"file '{x}'\n" for x in items)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-ac", "1",
                        "-b:a", "128k", a.out], check=True)
    print(a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
