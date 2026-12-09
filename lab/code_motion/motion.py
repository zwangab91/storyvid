"""How much a clip moves, measured the same way for Omni's clips and code clips (free).

    python lab/code_motion/motion.py a.mp4 b.mp4 ...                 # one line per clip
    python lab/code_motion/motion.py --heat heat.jpg a.mp4 A b.mp4 B   # where it moves: clip, label pairs

Optical flow (DIS) between consecutive frames at 480x270. Per clip:
  mean    flow in px/frame (at 480 wide), averaged over pixels and frames
  moving  share of pixels moving faster than 0.5 px/frame
  camera  the part a similarity (pan, zoom, roll) fitted to the flow explains
  local   what is left: the character, water, sway, particles
  cuts    cuts inside the clip (frames whose histograms differ), not measured across
A flat dark sky gives the flow nothing to hold on to, so there a camera move can count as local motion.
"""
from __future__ import annotations

import argparse
import subprocess

import cv2
import numpy as np


def frames(path, w=480, h=270):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "gray",
                          "-"], stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(w * h)
        if len(b) < w * h:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w)


def _hist(f):
    return cv2.calcHist([f], [0], None, [32], [0, 256])


def flows(path):
    """(previous frame, flow) for each pair of consecutive frames, cuts skipped; also the number of cuts."""
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    prev, out, cuts = None, [], 0
    for f in frames(path):
        if prev is not None:
            if cv2.compareHist(_hist(prev), _hist(f), cv2.HISTCMP_CORREL) < 0.8:
                cuts += 1
            else:
                out.append((prev, dis.calc(prev, f, None)))
        prev = f
    return out, cuts


def measure(path):
    pairs, cuts = flows(path)
    mags, moving, cam, local = [], [], [], []
    for f, fl in pairs:
        m = np.hypot(fl[..., 0], fl[..., 1])
        mags.append(m.mean())
        moving.append((m > 0.5).mean())
        ys, xs = np.mgrid[4:f.shape[0]:8, 4:f.shape[1]:8]
        src = np.stack([xs.ravel(), ys.ravel()], 1).astype(np.float32)
        A, _ = cv2.estimateAffinePartial2D(src, src + fl[ys.ravel(), xs.ravel()], method=cv2.LMEDS)
        if A is None:
            A = np.float32([[1, 0, 0], [0, 1, 0]])
        yy, xx = np.mgrid[0:f.shape[0], 0:f.shape[1]].astype(np.float32)
        cx = A[0, 0] * xx + A[0, 1] * yy + A[0, 2] - xx
        cy = A[1, 0] * xx + A[1, 1] * yy + A[1, 2] - yy
        cam.append(np.hypot(cx, cy).mean())
        local.append(np.hypot(fl[..., 0] - cx, fl[..., 1] - cy).mean())
    avg = lambda v: float(np.mean(v)) if v else 0.0
    return {"mean": avg(mags), "moving": avg(moving), "camera": avg(cam), "local": avg(local), "cuts": cuts}


def heat_tile(path, label, vmax=1.0):
    """The clip's middle frame under its mean flow magnitude, with the speed percentiles of what moves."""
    pairs, _ = flows(path)
    mags = [np.hypot(fl[..., 0], fl[..., 1]) for _, fl in pairs]
    acc = sum(mags) / max(1, len(mags))
    sp = np.concatenate([m[m > 0.2] for m in mags])
    p = np.percentile(sp, [50, 90, 99]) if sp.size else (0, 0, 0)
    mid = pairs[len(pairs) // 2][0]
    h = cv2.applyColorMap(np.clip(acc / vmax * 255, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    out = cv2.addWeighted(cv2.cvtColor(mid, cv2.COLOR_GRAY2BGR), 0.35, h, 0.65, 0)
    cv2.putText(out, f"{label}  p50 {p[0]:.2f} p90 {p[1]:.2f} p99 {p[2]:.2f}", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                (255, 255, 255), 1, cv2.LINE_AA)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--heat", help="write heat maps here instead; clips are then clip, label pairs (two per row)")
    a = ap.parse_args()
    if a.heat:
        tiles = [heat_tile(a.clips[i], a.clips[i + 1]) for i in range(0, len(a.clips) - 1, 2)]
        if len(tiles) % 2:
            tiles.append(np.zeros_like(tiles[0]))
        cv2.imwrite(a.heat, np.vstack([np.hstack(tiles[i:i + 2]) for i in range(0, len(tiles), 2)]))
        return
    for path in a.clips:
        r = measure(path)
        print(f"{path.split('/')[-1]:44s} mean {r['mean']:.2f}  moving {r['moving'] * 100:5.1f}%  camera {r['camera']:.2f}  "
              f"local {r['local']:.2f}  cuts {r['cuts']}", flush=True)


if __name__ == "__main__":
    main()
