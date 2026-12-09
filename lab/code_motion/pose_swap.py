"""Direction 2, pose swapping (stop-motion style), on two painted poses of one character.

The two poses are matched through the rig, so the swap happens at a shared in-between pose instead of as a jump:
pose A's puppet moves part of the way toward B's joint angles, the picture swaps to pose B's puppet (posed at the same
in-between, a three-frame dissolve), and B's puppet finishes the move. Each painting only ever bends half way, so the
skinning stays within angles it handles, and the end poses are the painted ones, not warps.

    python pose_swap.py A.png B.png out.mp4 --plate plate.jpg [--flip] [--place 900,610,430] [--compare]

--compare writes a second clip beside it: the same timing with a plain cross-dissolve, the naive way.
"""
from __future__ import annotations

import argparse
import math
import subprocess

import cv2
import numpy as np

from cm import models
from cm.clip import FPS, OUT_H, OUT_W, to_out
from cm.fx import ease
from cm.rig import BONES, Rig
from cm.scene import H, W, fill_holes, largest_components

ANGLE_BONES = {  # bone: (from joint, to joint) whose direction the bone's angle is
    "torso": ("pelvis", "neck"), "head": ("neck", "head_c"),
    "l_upper": ("l_shoulder", "l_elbow"), "l_fore": ("l_elbow", "l_hand"),
    "r_upper": ("r_shoulder", "r_elbow"), "r_fore": ("r_elbow", "r_hand"),
}


def cutout(path, flip=False):
    img = cv2.imread(path)
    if flip:
        img = img[:, ::-1].copy()
    a = models.segment(img)
    comp = largest_components(a > 0.3, 1)
    solid = comp[0] if comp else a > 0.3
    # fill only small holes: the board seen between an arm and the body must stay see-through
    holes = fill_holes(solid) & ~solid
    n, lab, st, _ = cv2.connectedComponentsWithStats(holes.astype(np.uint8))
    small = np.isin(lab, 1 + np.where(st[1:, cv2.CC_STAT_AREA] < 0.002 * solid.sum())[0])
    solid = solid | small
    a = np.where(solid, np.maximum(a, (a > 0.5) * 1.0), 0).astype(np.float32)
    ys, xs = np.where(a > 0.3)
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    kp, sc = models.pose(img, box)
    return img, a, box, kp, sc


def place(img, a, M, plate):
    """Warp a cut-out onto the plate with a 2x3 transform: (composited picture, alpha on the plate)."""
    wi = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR)
    wa = cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_LINEAR)
    comp = plate.astype(np.float32) * (1 - wa[..., None]) + wi.astype(np.float32) * wa[..., None]
    return comp.astype(np.uint8), wa


def tf_pts(M, pts):
    return pts @ M[:, :2].T + M[:, 2]


def angle(J, a, b):
    d = J[b] - J[a]
    return math.degrees(math.atan2(-d[1], d[0]))  # screen CCW


def wrap(d):
    return (d + 180) % 360 - 180


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("out")
    ap.add_argument("--plate", required=True)
    ap.add_argument("--flip", action="store_true")
    ap.add_argument("--place", default="900,620,430", help="x of the figure's centre, y of its base, its height")
    ap.add_argument("--seconds", type=float, default=6.0)
    ap.add_argument("--move", default="1.4,3.8", help="the move from A to B: start, end (s)")
    ap.add_argument("--share", type=float, default=0.5, help="how much of the move pose A's puppet does")
    ap.add_argument("--lock-arms", action="store_true", help="turn both arms alike (hands held together, side views)")
    ap.add_argument("--blend", type=int, default=3, help="frames of dissolve at the swap (0: a stop-motion cut)")
    ap.add_argument("--compare", help="also write the naive version (cross-dissolve at the same time) here")
    ap.add_argument("--strip", help="write a strip of frames from both versions here (jpg)")
    a = ap.parse_args(argv)
    plate = cv2.resize(cv2.imread(a.plate), (W, H), interpolation=cv2.INTER_AREA)

    imgA, alA, boxA, kpA, scA = cutout(a.a, a.flip)
    imgB, alB, boxB, kpB, scB = cutout(a.b, a.flip)
    # A onto the plate: scaled to the asked height, base centred at (x, y)
    x, y, h = (float(v) for v in a.place.split(","))
    s = h / (boxA[3] - boxA[1])
    MA = np.array([[s, 0, x - s * (boxA[0] + boxA[2]) / 2], [0, s, y - s * boxA[3]]], np.float32)
    # B onto A: a similarity fitted on the lower body (hips, knees, ankles, feet), which both poses share
    low = [11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22]
    good = [i for i in low if scA[i] > 0.3 and scB[i] > 0.3]
    M2, _ = cv2.estimateAffinePartial2D(kpB[good].astype(np.float32), tf_pts(MA, kpA[good]).astype(np.float32), method=cv2.LMEDS)
    MB = M2.astype(np.float32)
    compA, aA = place(imgA, alA, MA, plate)
    compB, aB = place(imgB, alB, MB, plate)
    rigA = Rig(compA, {"alpha": aA, "kp": tf_pts(MA, kpA), "sc": scA})
    rigB = Rig(compB, {"alpha": aB, "kp": tf_pts(MB, kpB), "sc": scB})
    # what turns, bone by bone (relative to the parent, as the rig poses them)
    dw = {b: wrap(angle(rigB.J, *j) - angle(rigA.J, *j)) for b, j in ANGLE_BONES.items()}
    drel = {b: wrap(dw[b] - dw.get(BONES[b][0], 0.0)) for b in dw}
    if a.lock_arms:
        for seg in ("upper", "fore"):
            m = (drel[f"l_{seg}"] + drel[f"r_{seg}"]) / 2
            drel[f"l_{seg}"] = drel[f"r_{seg}"] = m
    print("turns (deg, relative):", {b: round(v, 1) for b, v in drel.items()})

    t0, t1 = (float(v) for v in a.move.split(","))
    f = a.share
    n = int(round(a.seconds * FPS))
    blend = max(a.blend, 1e-3) / FPS  # the swap

    lo, hi = 0.0, 1.0  # the swap time: when the eased move reaches the share f
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ease(mid) < f else (lo, mid)
    ts = t0 + (t1 - t0) * lo

    def pose_at(sign_u):
        return {b: v * sign_u for b, v in drel.items()}

    def frame(t, naive=False):
        u = ease(np.clip((t - t0) / (t1 - t0), 0, 1))
        breath = 1 + 0.008 * math.sin(2 * math.pi * t / 3.4)
        canvas = plate.astype(np.float32).copy()
        k = np.clip((t - ts) / blend + 0.5, 0, 1) if a.blend else float(t >= ts)
        if naive:
            # the naive way: no in-between, the two paintings cross-dissolve over the same span
            k2 = np.clip((t - t0) / (t1 - t0), 0, 1)
            ca = canvas.copy()
            rigA.draw(ca, {"torso": (0, breath)})
            cb = canvas.copy()
            rigB.draw(cb, {"torso": (0, breath)})
            return ca * (1 - k2) + cb * k2
        ca = canvas.copy()
        pa = pose_at(min(u, f + 0.04))
        pa["torso"] = (pa.get("torso", 0), breath)
        rigA.draw(ca, pa)
        if k <= 0:
            return ca
        cb = canvas.copy()
        pb = pose_at(max(u, f - 0.04) - 1)
        pb["torso"] = (pb.get("torso", 0), breath)
        rigB.draw(cb, pb)
        return ca * (1 - k) + cb * k

    def write(path, naive):
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s",
                              f"{OUT_W}x{OUT_H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "16",
                              "-pix_fmt", "yuv420p", "-movflags", "+faststart", path], stdin=subprocess.PIPE)
        for i in range(n):
            p.stdin.write(to_out(np.clip(frame(i / FPS, naive), 0, 255).astype(np.uint8)).tobytes())
        p.stdin.close()
        p.wait()

    write(a.out, False)
    if a.compare:
        write(a.compare, True)
    if a.strip:
        ts = np.linspace(t0 - 0.2, t1 + 0.2, 7)
        rows = [np.hstack([cv2.resize(to_out(np.clip(frame(t, nv), 0, 255).astype(np.uint8)), (448, 252)) for t in ts])
                for nv in (False, True)]
        cv2.imwrite(a.strip, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print("wrote", a.out)


if __name__ == "__main__":
    main()
