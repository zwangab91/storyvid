"""Contact strips: for each beat, its keyframe and its clip at 2 / 35 / 65 / 97 %, one row a beat, in one PNG. The
judges miss things and invent things; look at these before deciding a fix, and again after a retake.

    python3 -I .claude/skills/paperwing-long-film/scripts/contact.py <pulled project dir> <out.png> <beat> [<beat>...]
    python3 -I .claude/skills/paperwing-long-film/scripts/contact.py <dir> <out.png> all

The folder must be pulled with media (no --no-media). Needs ffmpeg. Read the PNG with the Read tool.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

W, H = 320, 180
POINTS = (0.02, 0.35, 0.65, 0.97)


def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "0", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    return float(out)


def frame(src, out, at=None, label=None):
    vf = f"scale={W}:{H}"
    if label:
        vf += f",drawtext=expansion=none:text='{label}':x=6:y=4:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=4"
    cmd = ["ffmpeg", "-v", "0", "-y"] + (["-ss", f"{at:.2f}"] if at is not None else []) + ["-i", src, "-frames:v", "1",
                                                                                             "-vf", vf, out]
    if subprocess.run(cmd).returncode != 0 or not os.path.exists(out):  # no drawtext font, or a bad seek: plain frame
        subprocess.run(["ffmpeg", "-v", "0", "-y"] + (["-ss", f"{at:.2f}"] if at is not None else [])
                       + ["-i", src, "-frames:v", "1", "-vf", f"scale={W}:{H}", out], check=True)


def blank(out):
    subprocess.run(["ffmpeg", "-v", "0", "-y", "-f", "lavfi", "-i", f"color=c=gray:s={W}x{H}", "-frames:v", "1", out],
                   check=True)


def stack(files, out, how):
    if len(files) == 1:
        shutil.copy(files[0], out)
        return
    args = sum([["-i", f] for f in files], [])
    subprocess.run(["ffmpeg", "-v", "0", "-y", *args, "-filter_complex", f"{how}={len(files)}", out], check=True)


def main(d, out, beats):
    with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
        scenes = {int(s["index"]): s for s in json.load(f)["scenes"]}
    if beats == ["all"]:
        beats = sorted(scenes)
    tmp = tempfile.mkdtemp(prefix="contact_")
    rows = []
    try:
        for b in map(int, beats):
            s = scenes[b]
            cells = []
            k = os.path.join(tmp, f"{b}_k.png")
            if s.get("keyframeImage") and os.path.exists(os.path.join(d, s["keyframeImage"])):
                frame(os.path.join(d, s["keyframeImage"]), k, label=f"{b} key")
            else:
                blank(k)
            cells.append(k)
            v = os.path.join(d, s.get("videoClipUrl") or "")
            dur = duration(v) if s.get("videoClipUrl") and os.path.exists(v) else None
            for i, p in enumerate(POINTS):
                c = os.path.join(tmp, f"{b}_{i}.png")
                if dur:
                    frame(v, c, at=dur * p, label=f"{p * 100:.0f}%")
                else:
                    blank(c)
                cells.append(c)
            r = os.path.join(tmp, f"row_{b}.png")
            stack(cells, r, "hstack")
            rows.append(r)
        stack(rows, out, "vstack")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(out)


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
