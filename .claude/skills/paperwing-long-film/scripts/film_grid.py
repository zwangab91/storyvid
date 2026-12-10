"""The whole film at a glance: one mid-clip frame per beat, numbered, 7 across. For spotting repetition (five
side-on runs in a row), a style drift, or a beat that does not belong, and for showing the owner the film's shape.

    python3 -I .claude/skills/paperwing-long-film/scripts/film_grid.py <pulled project dir> <out.png>

The folder must be pulled with media. Needs ffmpeg. Read the PNG with the Read tool.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

COLS = 7


def main(d, out):
    with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
        scenes = sorted(json.load(f)["scenes"], key=lambda s: int(s["index"]))
    tmp = tempfile.mkdtemp(prefix="grid_")
    try:
        tiles = []
        for s in scenes:
            t = os.path.join(tmp, f"{int(s['index']):02d}.png")
            v = os.path.join(d, s.get("videoClipUrl") or "")
            label = f"drawtext=text='{s['index']}':x=8:y=6:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=5"
            if s.get("videoClipUrl") and os.path.exists(v):
                dur = float(subprocess.check_output(["ffprobe", "-v", "0", "-show_entries", "format=duration", "-of",
                                                     "csv=p=0", v]))
                src = ["-ss", f"{dur * 0.5:.2f}", "-i", v]
            else:  # no clip yet: the keyframe, or grey
                k = os.path.join(d, s.get("keyframeImage") or "")
                src = ["-i", k] if s.get("keyframeImage") and os.path.exists(k) else \
                    ["-f", "lavfi", "-i", "color=c=gray:s=384x216"]
            if subprocess.run(["ffmpeg", "-v", "0", "-y", *src, "-frames:v", "1", "-vf", f"scale=384:216,{label}", t]).returncode:
                subprocess.run(["ffmpeg", "-v", "0", "-y", *src, "-frames:v", "1", "-vf", "scale=384:216", t], check=True)
            tiles.append(t)
        rows = []
        for i in range(0, len(tiles), COLS):
            r = tiles[i:i + COLS]
            r = r + [r[-1]] * (COLS - len(r))
            rf = os.path.join(tmp, f"row{i}.png")
            subprocess.run(["ffmpeg", "-v", "0", "-y", *sum([["-i", x] for x in r], []), "-filter_complex",
                            f"hstack={COLS}", rf], check=True)
            rows.append(rf)
        if len(rows) == 1:
            shutil.copy(rows[0], out)
        else:
            subprocess.run(["ffmpeg", "-v", "0", "-y", *sum([["-i", x] for x in rows], []), "-filter_complex",
                            f"vstack={len(rows)}", out], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(out)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
