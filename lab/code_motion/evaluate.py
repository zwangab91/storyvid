"""The offline evaluation loop for code-made clips (BRIEF.md section 9, step 3). Free: no Gemini call.

    python lab/code_motion/evaluate.py stage   <film dir> <out dir> --clip 2=b02.mp4 --clip 4=b04.mp4
    python lab/code_motion/evaluate.py review  <out dir>                  # paperwing review --free, then --strips
    python lab/code_motion/evaluate.py export  <out dir> <film.mp4>       # the film with the code clips in it
    python lab/code_motion/evaluate.py pair    <film dir> <beat> <code.mp4> <out.mp4> [--label "..."]
    python lab/code_motion/evaluate.py reel    <film dir> <out.mp4> --clip 2=b02.mp4 ...   # every pair, one video
        [--label "Code v1" --also 2=v2/b02.mp4 --also-label "Code v2"]                       # three panels per beat

`stage` copies a pulled film (python -m paperwing.store ... pull) without its media (linked, not copied), puts each
code clip where the pipeline puts an Omni clip (media/video-<scene id>-code.mp4) and sets the scene's videoClipUrl,
videoDurationSec and motionMode "ai-video", exactly as studio.py does for an Omni clip, so the export and the review
treat it as one. `pair` puts the beat's Omni clip and the code clip side by side over the beat's narration.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FONT = next((f for f in ("/usr/share/fonts/opentype/inter/Inter-Medium.otf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
             if os.path.isfile(f)), None)


def _probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def _clips(items):
    out = {}
    for it in items or []:
        k, v = it.split("=", 1)
        out[int(k)] = os.path.abspath(v)
    return out


def stage(film, out, clips):
    os.makedirs(os.path.join(out, "media"), exist_ok=True)
    for f in os.listdir(os.path.join(film, "media")):
        dst = os.path.join(out, "media", f)
        if not os.path.lexists(dst):
            os.symlink(os.path.abspath(os.path.join(film, "media", f)), dst)
    p = json.load(open(os.path.join(film, "project.json"), encoding="utf-8"))
    for s in p["scenes"]:
        if s["index"] in clips:
            rel = f"media/video-{s['id']}-code.mp4"
            dst = os.path.join(out, rel)
            if os.path.lexists(dst):
                os.remove(dst)
            shutil.copyfile(clips[s["index"]], dst)
            s["videoClipUrl"] = rel
            s["videoDurationSec"] = round(_probe(dst))
            s["motionMode"] = "ai-video"
            s["videoStatus"] = "ready"
    json.dump(p, open(os.path.join(out, "project.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for f in ("review.json",):
        if os.path.isfile(os.path.join(out, f)):
            os.remove(os.path.join(out, f))
    print(f"staged {out}: code clips for beats {sorted(clips)}")


def review(out, beats=None):
    cmd = [sys.executable, "-m", "paperwing", "review", out, "--free"]
    if beats:
        cmd += ["--beats", " ".join(str(b) for b in beats)]
    # exit status 1 means "major findings", which is a result here, not a failure
    if subprocess.run(cmd, cwd=REPO).returncode not in (0, 1):
        raise SystemExit("review --free failed")
    subprocess.run([sys.executable, "-m", "paperwing", "review", out, "--strips", os.path.join(out, "strips")],
                   cwd=REPO)
    rv = json.load(open(os.path.join(out, "review.json"), encoding="utf-8"))
    return rv


def export(out, mp4):
    env = dict(os.environ)
    env.setdefault("PAPERWING_FONTS", os.path.expanduser("~/.cache/paperwing/fonts"))
    subprocess.run([sys.executable, "-m", "paperwing", "export", out, "--mp4", os.path.abspath(mp4)], cwd=REPO,
                   check=True, env=env)


def _lbl(text, x="12", y="h-th-14", size=24):
    t = text.replace(":", r"\:").replace("'", "’")
    return (f"drawtext=fontfile='{FONT}':text='{t}':fontsize={size}:fontcolor=white:box=1:boxcolor=black@0.55:"
            f"boxborderw=8:x={x}:y={y}")


def pair(film, beat, code, out, label="Code: keyframe + code motion", seconds=None, size=(960, 540), more=()):
    """Omni's clip and the code clip side by side (more: further (clip, label) panels, e.g. another code version)."""
    p = json.load(open(os.path.join(film, "project.json"), encoding="utf-8"))
    s = next(x for x in p["scenes"] if x["index"] == beat)
    omni = os.path.join(film, s["videoClipUrl"])
    voice = s.get("narrationAudio") and os.path.join(film, s["narrationAudio"])
    panels = [(omni, "Omni clip (as in the film)"), (code, label), *more]
    secs = seconds or min(_probe(c) for c, _ in panels)
    w, h = size if len(panels) == 2 else (640, 360)
    title = f"Beat {beat}: {s.get('title', '')}"
    inputs = [a for c, _ in panels for a in ("-i", c)]
    amap = []
    if voice and os.path.isfile(voice):
        inputs += ["-i", voice]
        amap = ["-map", f"{len(panels)}:a", "-c:a", "aac", "-b:a", "128k"]
    fc = "".join(f"[{i}:v]fps=24,scale={w}:{h},setsar=1,{_lbl(lb)}[p{i}];" for i, (_, lb) in enumerate(panels))
    fc += "".join(f"[p{i}]" for i in range(len(panels))) + f"hstack={len(panels)},{_lbl(title, x='(w-tw)/2', y='14', size=26)}[v]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", fc, "-map", "[v]", *amap,
                    "-t", f"{secs:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-af", "apad", "-shortest", out] if amap else
                   ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", fc, "-map", "[v]", "-t", f"{secs:.2f}",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", out], check=True)
    return out


def reel(film, out, clips, labels=None, tmp=None, more=None):
    tmp = tmp or os.path.splitext(out)[0] + "_parts"
    os.makedirs(tmp, exist_ok=True)
    parts = []
    for b in sorted(clips):
        part = os.path.join(tmp, f"pair_b{b:02d}.mp4")
        pair(film, b, clips[b], part, **({"label": labels[b]} if labels and b in labels else {}),
             more=(more or {}).get(b, ()))
        parts.append(part)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        for part in parts:
            # every part re-encoded with the same settings and an audio track, so concat can copy
            f.write(f"file '{os.path.abspath(part)}'\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c:v", "libx264", "-crf", "20",
                    "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", out], check=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("stage"); a.add_argument("film"); a.add_argument("out"); a.add_argument("--clip", action="append")
    b = sub.add_parser("review"); b.add_argument("out"); b.add_argument("--beats", nargs="*", type=int)
    c = sub.add_parser("export"); c.add_argument("out"); c.add_argument("mp4")
    d = sub.add_parser("pair"); d.add_argument("film"); d.add_argument("beat", type=int); d.add_argument("code")
    d.add_argument("mp4"); d.add_argument("--label", default="Code: keyframe + code motion")
    d.add_argument("--also", action="append", default=[], help="a further panel: clip=label")
    e = sub.add_parser("reel"); e.add_argument("film"); e.add_argument("mp4"); e.add_argument("--clip", action="append")
    e.add_argument("--label", help="the code panels' label")
    e.add_argument("--also", action="append", help="a third panel per beat: <beat>=<clip> (e.g. another code version)")
    e.add_argument("--also-label", default="Code v2")
    x = ap.parse_args()
    if x.cmd == "stage":
        stage(x.film, x.out, _clips(x.clip))
    elif x.cmd == "review":
        rv = review(x.out, x.beats)
        for bt in rv.get("beats", []):
            print(f"#{bt['index']:2d} {bt.get('verdict', '')}: " + "; ".join(f"{f['severity']} {f['what']}" for f in bt.get("findings", [])))
    elif x.cmd == "export":
        export(x.out, x.mp4)
    elif x.cmd == "pair":
        pair(x.film, x.beat, x.code, x.mp4, x.label, more=[tuple(a.split("=", 1)) for a in x.also])
    elif x.cmd == "reel":
        clips = _clips(x.clip)
        reel(x.film, x.mp4, clips, labels={b: x.label for b in clips} if x.label else None,
             more={b: [(c, x.also_label)] for b, c in _clips(x.also).items()})


if __name__ == "__main__":
    main()
