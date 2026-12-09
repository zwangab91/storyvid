"""Render one beat's clip from its keyframe and a motion recipe (JSON), in the Omni clip's format: 1280x720, 24 fps,
H.264, the beat's length. No model call happens here apart from the free local ones in models.py (cached).

    python -m cm.clip recipe.json out.mp4 [--root <project dir>] [--still 0.5,3,8]

Recipe keys (times in seconds; "keys" are [[t, value], ...], eased):
  keyframe        path to the keyframe (relative to --root)
  seconds         clip length
  characters      how many figures to cut out (0 for scenery), "boxes" to pick them
  bands           nearness cuts that split the plate into parallax layers, far first (default [0.4, 0.72])
  char_band       draw the characters after this band (default: after all of them)
  camera          {"zoom": keys, "pan": keys of [dx, dy], "focus": [x, y], "parallax": 1.0, "rot": keys, "shake": [[t0, t1, px]],
                   "contain": true (limit the pan so the painting's edge never shows; big pushes need it)}
  sky             {"drift": px over the clip, "bob": px}: lift the cut pieces off a plain far sky and float them
  sprites         [{"name", region rules, "keys": {move, rot, scale, spin, pulse, bob, alpha}, "band", "pivot",
                    "split": per piece, "mirror": [cx, cy, r] to complete a round piece, "clip": region rules}]
  fx              [{"kind": shimmer|flow|sway|swell|glow|drain, region rules, ...}]; drain: {"t0", "t1", "soft",
                    "dry": "recolor"|"lama", "palette", "cracks"} (water drying from its banks inward)
  grade           colour keys (fx.grade: bright, contrast, sat, tint, tint_amt, sweep), optional "region"
  rays            [fx.Rays kwargs, "layer": band index or "top"] (tissue-paper light rays)
  blooms          [region rules + fx.Blooms kwargs] (paper flowers opening on buds)
  particles       [fx.Particles kwargs, "layer"]
  chars           [{"idle": {"breath", "breath_period", "sway", "hair", "head", "arms"}, "keys": {bone: keys},
                    "root_pivot": "feet"|"knees"|[x, y], "layers": moving layers (default head, l_arm, r_arm),
                    "order": [layer names], "blinks": [t], "squint": t, "shut": t, "wind",
                    "props": [{"line": [[x, y] top, [x, y] bottom], "width": px or [top, bottom], "hand": "l"|"r"|
                              "auto"|null, "anchor": "bottom"|"hand", "grip_r": px}] (a held staff, rigid)}]
Region rules: box, poly, hue (degrees, may wrap), sat, val, near, close, open, largest, fill, invert, feather.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess

import cv2
import numpy as np

from . import fx
from .rig import Rig
from .scene import H, W, Scene

OUT_W, OUT_H, FPS = 1280, 720, 24
CACHE = os.environ.get("CM_CACHE", os.path.expanduser("~/.cache/cm_scenes"))


def _rules(spec):
    return {k: spec[k] for k in ("box", "poly", "hue", "sat", "val", "near", "close", "open_", "feather", "largest", "invert", "fill") if k in spec} | (
        {"open_": spec["open"]} if "open" in spec else {})


class Beat:
    def __init__(self, recipe, root="."):
        self.r = r = recipe
        self.seconds = float(r["seconds"])
        path = r["keyframe"] if os.path.isabs(r["keyframe"]) else os.path.join(root, r["keyframe"])
        self.sc = sc = Scene.load(path, CACHE, characters=r.get("characters", 0), boxes=r.get("boxes"))
        depth = sc.depth
        plate = sc.plate
        # sprites and sky pieces are lifted off the plate (LaMa fills behind them)
        self.sprites = []
        masks = []
        for i, sp in enumerate(r.get("sprites", [])):
            m = fx.region(plate, depth=depth, **_rules(sp))
            if sp.get("split"):  # every piece its own sprite, moving more the nearer it is
                n, cc, st, _ = cv2.connectedComponentsWithStats((m > 0.5).astype(np.uint8))
                for j in range(1, n):
                    if st[j, cv2.CC_STAT_AREA] < sp.get("min_area", 300):
                        continue
                    mj = m * cv2.dilate((cc == j).astype(np.uint8), np.ones((3, 3), np.uint8))
                    near = float(np.median(depth[cc == j]))
                    f = sp.get("near_gain", 1.0) * (0.5 + near) * np.random.default_rng(j).uniform(0.8, 1.2)
                    keys = dict(sp.get("keys", {}))
                    if "move" in keys:
                        keys["move"] = [[t, [v[0] * f, v[1] * f]] for t, v in keys["move"]]
                    keys["phase"] = j * 1.7
                    masks.append(mj)
                    self.sprites.append((dict(sp, keys=keys), mj))
                continue
            masks.append(m)
            self.sprites.append((sp, m))
        sky = r.get("sky")
        sky_masks = fx.sky_pieces(plate, depth, **{k: sky[k] for k in ("far", "min_area", "max_n", "bg_tol") if k in sky}) if sky else []
        lifted = fx.lift(plate, masks + sky_masks) if (masks or sky_masks) else plate
        objs = []
        for sp, m in self.sprites:
            clip = fx.region(lifted, depth=depth, **_rules(sp["clip"])) if sp.get("clip") else None
            objs.append(fx.Sprite(plate, m, sp.get("keys", {}), pivot=sp.get("pivot"), band=sp.get("band", 0),
                                  name=sp.get("name", ""), mirror=sp.get("mirror"), clip=clip))
        rng = np.random.default_rng(r.get("seed", 7))
        for i, m in enumerate(sky_masks):
            drift = sky.get("drift", 20) * rng.uniform(0.6, 1.4) * (1 if sky.get("dir", 1) > 0 else -1)
            keys = {"move": [[0, [0, 0]], [self.seconds, [drift, 0]]], "ease": "linear",
                    "bob": [sky.get("bob", 2.0), rng.uniform(4, 7)], "phase": rng.uniform(0, 6.28)}
            objs.append(fx.Sprite(plate, m, keys, band=0, name=f"sky{i}"))
        self.objs = objs
        self.plate = lifted.astype(np.float32)
        # parallax bands
        cuts = r.get("bands", [0.4, 0.72])
        edges = [-1.0, *cuts, 2.0]
        # band edges follow the painted pieces: each superpixel of the plate takes its median nearness, so a band's
        # edge is a paper edge, not a soft depth contour
        from skimage.segmentation import slic
        seg = slic(cv2.cvtColor(lifted, cv2.COLOR_BGR2RGB), n_segments=r.get("superpixels", 2500), compactness=12,
                   start_label=0)
        med = np.zeros(seg.max() + 1, np.float32)
        order = np.argsort(seg.ravel())
        counts = np.bincount(seg.ravel())
        starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
        # a piece lifted off onto the far band (a cloud, mist) leaves the plate showing what was behind it: take the
        # nearness of its surroundings there, or the nearer band would keep its outline and cover the moving piece
        bdepth = depth
        lift0 = np.zeros((H, W), np.uint8)
        for (sp, m) in self.sprites:
            if sp.get("band", 0) == 0:
                lift0 |= (m > 0.3).astype(np.uint8)
        for m in sky_masks:
            lift0 |= (m > 0.3).astype(np.uint8)
        if lift0.any():
            bdepth = depth.copy()
            n_l, cc_l = cv2.connectedComponents(lift0)
            for j in range(1, n_l):
                cj = cc_l == j
                ring = cv2.dilate(cj.astype(np.uint8), np.ones((25, 25), np.uint8)).astype(bool) & (lift0 == 0)
                if ring.any():
                    bdepth[cj] = np.median(depth[ring])
        dflat = bdepth.ravel()[order]
        for i in range(len(counts)):
            if counts[i]:
                med[i] = np.median(dflat[starts[i]:starts[i] + counts[i]])
        dep = med[seg]  # hard per superpixel: a band never half-covers a piece
        import hashlib
        self.bands = []
        for k in range(len(edges) - 1):
            lo, hi = edges[k], edges[k + 1]
            a = cv2.GaussianBlur((dep > lo).astype(np.float32), (0, 0), 0.7) if k > 0 else np.ones_like(dep)
            hidden = cv2.dilate((dep > hi).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool) if k < len(edges) - 2 else np.zeros_like(dep, bool)
            fill = None
            if hidden.any():  # what the band would show behind nearer bands, where parallax uncovers it (LaMa, cached)
                key = hashlib.sha1(lifted.tobytes() + hidden.tobytes()).hexdigest()[:16]
                fp = os.path.join(CACHE, "fills", key + ".png")
                if os.path.isfile(fp):
                    fill = cv2.imread(fp)
                else:
                    from . import models
                    fill = models.inpaint(lifted, hidden.astype(np.uint8), margin=0.0)
                    os.makedirs(os.path.dirname(fp), exist_ok=True)
                    cv2.imwrite(fp, fill)
                fill = fill.astype(np.float32)
            self.bands.append({"alpha": a.astype(np.float32), "hidden": hidden, "fill": fill, "near": (max(lo, 0) + min(hi, 1)) / 2})
        # pixel effects
        self.fx = []
        for spec in r.get("fx", []):
            kind = spec["kind"]
            if kind == "glow":
                self.fx.append((spec, None))
                continue
            m = fx.region(sc.img, depth=depth, **_rules(spec)) if any(k in spec for k in ("box", "poly", "hue", "sat", "val", "near")) else np.ones((H, W), np.float32)
            if kind == "shimmer":
                self.fx.append((spec, fx.Shimmer((H, W), m, spec.get("amp", 2.5), spec.get("scale", 60), spec.get("speed", 0.8))))
            elif kind == "flow":
                self.fx.append((spec, fx.Flow((H, W), m, spec.get("direction", (1, 0)), spec.get("speed", 40), spec.get("period", 1.6), spec.get("ripple", 1.5))))
            elif kind == "sway":
                self.fx.append((spec, fx.Sway((H, W), m, spec.get("base_y", H), spec.get("amp", 6), spec.get("period", 3.5), spec.get("height", 300), spec.get("wave", 500), spec.get("anchor", "bottom"))))
            elif kind == "drain":
                self.fx.append((spec, fx.Drain(lifted, m, spec["t0"], spec["t1"], **{k: spec[k] for k in ("soft", "dry", "palette", "cracks", "seed", "wet") if k in spec})))
            elif kind == "swell":
                self.fx.append((spec, fx.Swell((H, W), m, spec["keys"], spec.get("min_area", 40), spec.get("pad", 1.6))))
        self.grade_mask = fx.region(sc.img, depth=depth, **_rules(r["grade"]["region"])) if r.get("grade", {}).get("region") else None
        self.rays = [(rr.get("layer", "top"), fx.Rays(**{k: v for k, v in rr.items() if k != "layer"})) for rr in r.get("rays", [])]
        self.blooms = [(b.get("layer", "top"), fx.Blooms(sc.img, fx.region(sc.img, depth=depth, **_rules(b)),
                                                         **{k: b[k] for k in ("t0", "t1", "size", "grow", "seed", "max_n", "min_area") if k in b}))
                       for b in r.get("blooms", [])]
        self.particles = [(p.get("layer", "top"), fx.Particles(sc.img, seconds=self.seconds, **{k: v for k, v in p.items() if k != "layer"}))
                          for p in r.get("particles", [])]
        # characters
        self.rigs = []
        for i, c in enumerate(sc.chars):
            spec = (r.get("chars") or [{}] * len(sc.chars))[i] if i < len(r.get("chars") or []) else {}
            rig = Rig(sc.img, c, layers=tuple(spec.get("layers", ("head", "l_arm", "r_arm"))), props=spec.get("props"))
            if spec.get("blinks") or spec.get("shut") is not None or spec.get("squint") is not None:
                from .rig import add_blink
                add_blink(rig)
            self.rigs.append((rig, spec, c))
        self.yy, self.xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # ------------------------------------------------------------------ camera

    def camera(self, t, near):
        cam = self.r.get("camera", {})
        z = fx.track(cam.get("zoom", [[0, 1.0]]), t, cam.get("ease", "inout"))
        pan = fx.track(cam.get("pan", [[0, [0, 0]]]), t, cam.get("ease", "inout"))
        rot = fx.track(cam.get("rot", [[0, 0]]), t, cam.get("ease", "inout"))
        par = cam.get("parallax", 1.0)
        k = 1 - par + par * (0.35 + 0.65 * near)  # how much of the move a layer at this nearness gets
        zk = 1 + (z - 1) * (1 - par * 0.4 + par * 0.4 * near)
        fxy = cam.get("focus", [W / 2, H / 2])
        if cam.get("contain"):  # keep the painting's edge out of frame: limit the pan by what the far band's zoom allows
            far = self.bands[0]["near"] if getattr(self, "bands", None) else 0.2
            k0 = 1 - par + par * (0.35 + 0.65 * far)
            z0 = 1 + (z - 1) * (1 - par * 0.4 + par * 0.4 * far)
            m = max(z0 - 1, 0)
            pan = [float(np.clip(pan[0] * k0, -m * (W - fxy[0]), m * fxy[0])) / k0,
                   float(np.clip(pan[1] * k0, -m * (H - fxy[1]), m * fxy[1])) / k0]
        M = cv2.getRotationMatrix2D(tuple(fxy), rot, zk)
        M[:, 2] += (pan[0] * k, pan[1] * k)
        for t0, t1, amp in cam.get("shake", []):
            if t0 <= t <= t1:
                e = math.sin(math.pi * (t - t0) / max(1e-6, t1 - t0))
                M[:, 2] += (amp * e * math.sin(t * 41), amp * e * math.sin(t * 53 + 1))
        return M

    # ------------------------------------------------------------------ one frame

    def frame(self, t):
        r = self.r
        plate = self.plate
        for spec, f in self.fx:
            if f is not None:
                plate = f.apply(plate, t)
        canvas = np.zeros((H, W, 3), np.float32)
        nb = len(self.bands)
        char_after = r.get("char_band", nb - 1)
        for k, b in enumerate(self.bands):
            rgb = plate if b["fill"] is None else np.where(b["hidden"][..., None], b["fill"], plate)
            if any(o.band == k for o in self.objs):
                rgb = rgb.copy()
                for o in self.objs:
                    if o.band == k:
                        o.draw(rgb, t)
            for spec, f in self.fx:
                if spec["kind"] == "glow" and spec.get("band", 0) == k:
                    c = fx.track(spec["center"], t) if isinstance(spec["center"][0], (list, tuple)) else spec["center"]
                    rgb = fx.glow(rgb, t, c, spec.get("radius", 200), spec.get("color", (90, 200, 255)),
                                  fx.track(spec.get("strength", [[0, 0.5]]), t), tuple(spec.get("pulse", (0.1, 3.0))))
            M = self.camera(t, b["near"])
            rgba = np.dstack([rgb, b["alpha"]])
            out = cv2.warpAffine(rgba, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT if k == 0 else cv2.BORDER_CONSTANT)
            a = out[..., 3:4]
            canvas = canvas * (1 - a) + out[..., :3] * a
            if k == char_after:
                for rig, spec, c in self.rigs:
                    self._draw_char(canvas, rig, spec, c, t)
            for layer, p in self.rays + self.blooms + self.particles:
                if layer == k:
                    p.draw(canvas, t, self.camera(t, b["near"]))
        for layer, p in self.rays + self.blooms + self.particles:
            if layer == "top":
                p.draw(canvas, t, self.camera(t, 0.9))
        if r.get("grade"):
            canvas = fx.grade(canvas, t, r["grade"], self.grade_mask)
        if r.get("vignette"):
            v = r["vignette"]
            d = np.hypot((self.xx - W / 2) / (W / 2), (self.yy - H / 2) / (H / 2))
            canvas = canvas * (1 - v * np.clip(d - 0.6, 0, 1)[..., None])
        return np.clip(canvas, 0, 255).astype(np.uint8)

    def _draw_char(self, canvas, rig, spec, c, t):
        pose = {}
        idle = spec.get("idle", {"breath": 1, "sway": 1, "hair": 1, "head": 1})
        keys = spec.get("keys", {})
        for bone, kk in keys.items():
            if bone == "root":
                pose["root"] = tuple(fx.track(kk, t, spec.get("ease", "inout")))
            else:
                pose[bone] = fx.track(kk, t, spec.get("ease", "inout"))
        J = rig.J
        piv = spec.get("root_pivot", "feet")
        if piv == "feet":
            piv = (J["l_ankle"] + J["r_ankle"]) / 2
        elif piv == "knees":
            piv = (J["l_knee"] + J["r_knee"]) / 2
        pose["root_pivot"] = np.asarray(piv, float)
        dx, dy, deg, s = pose.get("root", (0, 0, 0, 1))
        # idle: breathing, a slow weight shift, small head motion
        br = idle.get("breath", 0)
        tor = pose.get("torso", 0.0)
        pose["torso"] = (tor, 1 + 0.009 * br * math.sin(2 * math.pi * t / idle.get("breath_period", 3.4)))
        sw = idle.get("sway", 0)
        deg += 0.5 * sw * math.sin(2 * math.pi * t / 5.3 + 0.7)
        pose["root"] = (dx, dy, deg, s)
        hd = idle.get("head", 0)
        pose["head"] = pose.get("head", 0.0) + hd * (1.2 * math.sin(2 * math.pi * t / 4.1) + 0.6 * math.sin(2 * math.pi * t / 2.3 + 1))
        for arm in ("l_upper", "r_upper"):
            pose[arm] = pose.get(arm, 0.0) + idle.get("arms", 0) * 1.2 * math.sin(2 * math.pi * t / 3.4 + (0 if arm[0] == "l" else 1.5))
        extra = {}
        hair = idle.get("hair", 0)
        if hair:
            hc = J["head_c"]
            r0 = float(np.linalg.norm(J["head_c"] - J["neck"])) * 0.45
            wind = spec.get("wind", 1.0)

            def hair_fn(xx, yy, sx, sy, hc=hc, r0=r0):
                d = np.hypot(sx - hc[0], sy - hc[1])
                k = np.clip((d - r0) / (r0 * 1.2), 0, 1) ** 1.3 * hair
                ph = 2 * math.pi * t / 1.9
                ddx = 3.0 * k * (np.sin(ph + sy / 23.0) + 0.5 * np.sin(2.3 * ph + sx / 17.0)) * wind
                ddy = 1.5 * k * np.sin(ph * 1.3 + sx / 31.0)
                return sx + ddx, sy + ddy
            extra["head"] = hair_fn
        eyes = "open"
        for bt in spec.get("blinks", []):  # a blink: half, shut, shut, half (four frames)
            k = int(round((t - bt) * FPS))
            if 0 <= k <= 3:
                eyes = "half" if k in (0, 3) else "shut"
        if spec.get("squint") is not None and t >= spec["squint"]:
            eyes = "half"
        if spec.get("shut") is not None and t >= spec["shut"]:  # eyes close and stay closed (falling asleep, dying)
            k = int(round((t - spec["shut"]) * FPS))
            eyes = "half" if k < 3 else "shut"
        M = self.camera(t, c.get("near", 0.7))
        rig.draw(canvas, pose, order=spec.get("order"), extra=extra, pre=M, eyes=eyes)

    # ------------------------------------------------------------------ output

    def render(self, out, workers=None):
        n = int(round(self.seconds * FPS))
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OUT_W}x{OUT_H}",
               "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", out]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(n):
            ff.stdin.write(to_out(self.frame(i / FPS)).tobytes())
        ff.stdin.close()
        ff.wait()
        return out


def to_out(frame):
    """1376x768 -> 1280x720: crop the keyframe to 16:9 (1365x768, centred) and scale."""
    cw = round(H * 16 / 9)
    x0 = (W - cw) // 2
    return cv2.resize(frame[:, x0:x0 + cw], (OUT_W, OUT_H), interpolation=cv2.INTER_AREA)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("recipe")
    ap.add_argument("out")
    ap.add_argument("--root", default=".")
    ap.add_argument("--still", help="comma list of times: write a strip of stills instead of the clip")
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--masks", action="store_true", help="with --still: also write <out>_masks.jpg (sprites, fx, plate)")
    a = ap.parse_args(argv)
    recipe = json.load(open(a.recipe))
    if a.seconds:
        recipe["seconds"] = a.seconds
    beat = Beat(recipe, a.root)
    if a.still:
        ts = [float(x) for x in a.still.split(",")]
        cv2.imwrite(a.out, np.hstack([cv2.resize(to_out(beat.frame(t)), (640, 360)) for t in ts]))
        if a.masks:
            vis = beat.sc.img.astype(np.float32)
            rng = np.random.default_rng(0)
            for sp, m in beat.sprites:
                vis = vis * (1 - m[..., None] * 0.6) + rng.integers(60, 255, 3) * m[..., None] * 0.6
            for spec, f in beat.fx:
                mm = getattr(f, "mask", None)
                if mm is None:
                    mm = getattr(f, "k", None)
                if mm is not None:
                    vis = vis * (1 - mm[..., None] * 0.5) + np.array([255, 0, 255]) * mm[..., None] * 0.5
            dep = cv2.applyColorMap((beat.sc.depth * 255).astype(np.uint8), cv2.COLORMAP_VIRIDIS)
            top = np.hstack([vis.astype(np.uint8), beat.plate.astype(np.uint8)])
            bands = np.zeros_like(beat.sc.img, np.float32)
            for k, b in enumerate(beat.bands):
                bands = bands * (1 - b["alpha"][..., None]) + (k + 1) / len(beat.bands) * 255 * b["alpha"][..., None]
            bot = np.hstack([dep, bands.astype(np.uint8)])
            cv2.imwrite(a.out.replace(".jpg", "_masks.jpg"), cv2.resize(np.vstack([top, bot]), None, fx=0.5, fy=0.5))
    else:
        beat.render(a.out)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
