"""Which take every beat holds, in several versions side by side: to check that a put-back, a promotion or a final
render holds exactly the clips and keyframes you meant, before you mark it. Free; it reads only version records.

    python3 -I .claude/skills/paperwing-long-film/scripts/takes.py films/pw_<name>@5 experiments/<name>-final@1 \
        experiments/<name>-dense-r1@5 [--beats "22 28"] [--json out.json]

Each argument is a version (`<area>/<id>@<N>`; without `@N`, the latest). For each it pulls the version's records
(`store pull --no-media`, into a temporary folder) and reads, from the studio's record of that version, the hash of
each beat's clip and keyframe. It prints one row per beat: every version's take as a letter (the same letter, the
same file), clip then keyframe, and `*` where a version differs from the first one named. Then, for each later
version, the beats whose clip or keyframe differ from the first.

Typical checks (Dec 17): the final render equals the film it rendered on every beat (`final == films@5`); a put-back
beat equals the version it came from (`28 == experiments/...@5`); only the beats you remade differ from the posted
film. Needs STUDIO_READ_TOKEN in the environment (a network secret of this environment) unless the site lets you
read without it.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))
from paperwing.store import StudioReader  # noqa: E402

STUDIO = os.environ.get("PAPERWING_STUDIO", "https://paperwing-studio.vercel.app")


def latest(reader, area, film):
    hist = reader.history(area, film)
    return max(int(v["version"]) for v in hist) if hist else None


def load(reader, ref, tmp):
    area, rest = ref.split("/", 1)
    film, _, v = rest.partition("@")
    v = int(v) if v else latest(reader, area, film)
    if v is None:
        sys.exit(f"{ref}: no versions")
    out = Path(tmp) / f"{area}_{film}_{v}"
    for attempt in range(3):
        r = subprocess.run([sys.executable, "-m", "paperwing.store", "--studio", STUDIO, "pull", f"{area}/{film}@{v}",
                            str(out), "--no-media"], cwd=REPO, capture_output=True, text=True)
        if r.returncode == 0 and (out / "project.json").exists():
            break
    else:
        sys.exit(f"{ref}: pull failed: {r.stderr.strip()[-300:]}")
    files = (reader.record(area, film, v) or {}).get("files") or {}
    sha = {k: (e.get("sha256") or "?")[:12] for k, e in files.items()}
    scenes = sorted(json.loads((out / "project.json").read_text(encoding="utf-8"))["scenes"],
                    key=lambda s: int(s["index"]))
    takes = {int(s["index"]): (sha.get(s.get("videoClipUrl"), "-"), sha.get(s.get("keyframeImage"), "-"))
             for s in scenes}
    return f"{area}/{film}@{v}", takes


def main():
    ap = argparse.ArgumentParser(description="Which take every beat holds, version by version.")
    ap.add_argument("refs", nargs="+", help="<area>/<id>[@N] ...; the first is the reference")
    ap.add_argument("--beats", default="", help='only these beats, e.g. "22 28"')
    ap.add_argument("--json", help="also write {ref: {beat: [clip sha12, keyframe sha12]}} here")
    a = ap.parse_args()
    reader = StudioReader(STUDIO, token=os.environ.get("STUDIO_READ_TOKEN"), log=lambda *x: None)
    with tempfile.TemporaryDirectory(prefix="takes_") as tmp:
        versions = [load(reader, r, tmp) for r in a.refs]
    beats = sorted({b for _, t in versions for b in t})
    if a.beats.split():
        beats = [b for b in beats if str(b) in a.beats.split()]
    letters = {}

    def letter(kind, h):
        if h in ("-", "?"):
            return h
        key = (kind, h)
        if key not in letters:
            n = sum(1 for k in letters if k[0] == kind)
            letters[key] = chr(ord("A") + n % 26) + ("" if n < 26 else str(n // 26))
        return letters[key]

    width = max(len(r) for r, _ in versions)
    print("beat  " + "  ".join(f"{i + 1}:clip/kf" for i in range(len(versions))))
    for i, (r, _) in enumerate(versions):
        print(f"  {i + 1} = {r}")
    for b in beats:
        first = versions[0][1].get(b, ("-", "-"))
        cells = []
        for _, t in versions:
            c, k = t.get(b, ("-", "-"))
            mark = "*" if (c, k) != first else " "
            cells.append(f"{letter('c', c)}/{letter('k', k)}{mark}".ljust(9))
        print(f"{b:>4}  " + " ".join(cells))
    ref0, t0 = versions[0]
    for r, t in versions[1:]:
        dc = [b for b in beats if t.get(b, ("-",))[0] != t0.get(b, ("-",))[0]]
        dk = [b for b in beats if t.get(b, ("-", "-"))[1] != t0.get(b, ("-", "-"))[1]]
        print(f"{r.ljust(width)} vs {ref0}: clips differ in {' '.join(map(str, dc)) or 'none'}; "
              f"keyframes differ in {' '.join(map(str, dk)) or 'none'}")
    if a.json:
        Path(a.json).write_text(json.dumps({r: {b: list(v) for b, v in t.items()} for r, t in versions}), "utf-8")


if __name__ == "__main__":
    main()
