"""Scenery motion on a keyframe's plate: moving cut pieces (sun, clouds, moon), colour grading over time, heat haze,
flowing water, swaying plants, glows and paper particles (dust, petals, embers, sparks, stars).

All of it works on the keyframe's own pixels; the particles are cut-paper shapes coloured from the keyframe itself.
"""
from __future__ import annotations

import math

import cv2
import numpy as np

from . import models


def ease(x, kind="inout"):
    x = float(np.clip(x, 0, 1))
    if kind == "in":
        return x * x
    if kind == "out":
        return 1 - (1 - x) ** 2
    if kind == "linear":
        return x
    return x * x * (3 - 2 * x)


def track(keys, t, kind="inout"):
    """keys: [[t, value], ...] (value a number or a list). Eased between keys; held before the first and after the last."""
    if not keys:
        return 0.0
    if not isinstance(keys[0], (list, tuple)):
        return keys
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            e = ease((t - t0) / max(1e-6, t1 - t0), kind)
            if isinstance(v0, (list, tuple)):
                return [a + (b - a) * e for a, b in zip(v0, v1)]
            return v0 + (v1 - v0) * e
    return keys[-1][1]


def box_mask(shape, box, feather=0.0):
    H, W = shape[:2]
    m = np.zeros((H, W), np.float32)
    x0, y0, x1, y1 = [int(v) for v in box]
    m[max(0, y0):min(H, y1), max(0, x0):min(W, x1)] = 1
    return cv2.GaussianBlur(m, (0, 0), feather) if feather else m


def region(img, box=None, hue=None, sat=None, val=None, near=None, depth=None, close=0, open_=0, feather=1.0,
           largest=0, invert=False, poly=None, fill=False):
    """A mask from simple rules: a box or a polygon, HSV ranges (hue in degrees, may wrap: [340, 40]), a nearness
    range; then closing, opening, the largest components and filled holes."""
    H, W = img.shape[:2]
    m = np.ones((H, W), bool)
    if box is not None:
        m &= box_mask(img.shape, box) > 0
    if poly is not None:
        pm = np.zeros((H, W), np.uint8)
        cv2.fillPoly(pm, [np.asarray(poly, np.int32)], 1)
        m &= pm > 0
    if hue is not None or sat is not None or val is not None:
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
        h, s, v = hsv[..., 0] * 2, hsv[..., 1] / 255, hsv[..., 2] / 255
        if hue is not None:
            lo, hi = hue
            m &= ((h >= lo) & (h <= hi)) if lo <= hi else ((h >= lo) | (h <= hi))
        if sat is not None:
            m &= (s >= sat[0]) & (s <= sat[1])
        if val is not None:
            m &= (v >= val[0]) & (v <= val[1])
    if near is not None and depth is not None:
        m &= (depth >= near[0]) & (depth <= near[1])
    if invert:
        m = ~m
        if box is not None:
            m &= box_mask(img.shape, box) > 0
    m = m.astype(np.uint8)
    if close:
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((close, close), np.uint8))
    if open_:
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((open_, open_), np.uint8))
    if largest:
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        keep = 1 + np.argsort(-st[1:, cv2.CC_STAT_AREA])[:largest]
        m = np.isin(lab, keep).astype(np.uint8)
    if fill:
        ff = np.pad(m, 1).copy()
        mask = np.zeros((H + 4, W + 4), np.uint8)
        cv2.floodFill(ff, mask, (0, 0), 2)
        m = ((ff[1:-1, 1:-1] != 2)).astype(np.uint8)
    return cv2.GaussianBlur(m.astype(np.float32), (0, 0), feather) if feather else m.astype(np.float32)


# --------------------------------------------------------------------------- sprites: cut pieces that move

class Sprite:
    """A piece of the plate lifted off it (the hole behind it filled by LaMa, so it can move anywhere)."""

    def __init__(self, plate, mask, keys, pivot=None, fill=True, band=0, name="", mirror=None, clip=None):
        self.name, self.band, self.keys = name, band, keys
        # a piece always shows where it was painted; elsewhere only where the clip region (what it is behind) allows
        self.clip = None if clip is None else np.maximum(clip, (mask > 0.05).astype(np.float32))
        m = mask.astype(np.float32)
        ys, xs = np.where(m > 0.05)
        self.pivot = np.array(pivot if pivot is not None else (xs.mean(), ys.mean()), float)
        rgb = plate.astype(np.float32).copy()
        self.hole = (m > 0.05)
        if mirror:  # [cx, cy, r]: complete a round piece (a sun half behind hills) by mirroring it about y = cy
            cx, cy, r = mirror
            H, W = m.shape
            yy, xx = np.mgrid[0:H, 0:W]
            my = (2 * cy - yy).astype(int)
            ok = (yy > cy) & (my >= 0) & (my < H) & (np.hypot(xx - cx, yy - cy) < r)
            src_m = np.zeros_like(m)
            src_m[ok] = m[my[ok], xx[ok]]
            take = ok & (src_m > m)
            rgb[take] = plate[my[take], xx[take]]
            m = np.where(take, src_m, m)
        ys, xs = np.where(m > 0.003)
        pad = 4
        self.x0, self.y0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
        x1, y1 = min(m.shape[1], xs.max() + pad + 1), min(m.shape[0], ys.max() + pad + 1)
        self.rgba = np.dstack([rgb, m * 255])[self.y0:y1, self.x0:x1].copy()

    def matrix(self, t):
        k = self.keys
        dx, dy = track(k.get("move", [[0, [0, 0]]]), t, k.get("ease", "inout"))
        deg = track(k.get("rot", [[0, 0]]), t, k.get("ease", "inout"))
        s = track(k.get("scale", [[0, 1]]), t, k.get("ease", "inout"))
        if "spin" in k:
            deg += k["spin"] * t
        if "pulse" in k:  # [amplitude, period]
            s *= 1 + k["pulse"][0] * math.sin(2 * math.pi * t / k["pulse"][1])
        if "bob" in k:  # [px, period]
            dy += k["bob"][0] * math.sin(2 * math.pi * t / k["bob"][1] + k.get("phase", 0))
        M = cv2.getRotationMatrix2D(tuple(self.pivot), deg, s)
        M[:, 2] += (dx, dy)
        return M

    def draw(self, canvas, t, opacity=1.0):
        H, W = canvas.shape[:2]
        M = self.matrix(t)
        h, w = self.rgba.shape[:2]
        # work only in the window the piece lands in
        T = np.array([[1, 0, self.x0], [0, 1, self.y0]], float)
        Mc = np.hstack([M[:, :2] @ T[:, :2], (M[:, :2] @ T[:, 2] + M[:, 2])[:, None]])
        corners = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], float) @ Mc.T
        dx0, dy0 = int(max(0, np.floor(corners[:, 0].min()))), int(max(0, np.floor(corners[:, 1].min())))
        dx1, dy1 = int(min(W, np.ceil(corners[:, 0].max()) + 1)), int(min(H, np.ceil(corners[:, 1].max()) + 1))
        if dx1 <= dx0 or dy1 <= dy0:
            return
        Mw = Mc.copy()
        Mw[:, 2] -= (dx0, dy0)
        out = cv2.warpAffine(self.rgba, Mw, (dx1 - dx0, dy1 - dy0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        a = out[..., 3:4] / 255 * track(self.keys.get("alpha", [[0, 1]]), t) * opacity
        if self.clip is not None:  # only where the plate shows what the piece is behind (sky), not what is in front of it
            a = a * self.clip[dy0:dy1, dx0:dx1, None]
        win = canvas[dy0:dy1, dx0:dx1]
        win[:] = win * (1 - a) + out[..., :3] * a


def lift(plate, sprites_masks, use_lama=True):
    """Fill every sprite's hole in the plate (one LaMa pass), so the pieces can move off it."""
    hole = np.zeros(plate.shape[:2], np.uint8)
    for m in sprites_masks:
        hole |= cv2.dilate((m > 0.05).astype(np.uint8), np.ones((9, 9), np.uint8))
    if not hole.any():
        return plate
    return models.inpaint(plate, hole) if use_lama else cv2.inpaint(plate, hole, 9, cv2.INPAINT_TELEA)


def sky_pieces(plate, depth, far=0.18, min_area=1500, max_n=8, bg_tol=26):
    """Cut pieces (clouds, sun, birds) on a plain far sky: far pixels that differ from the sky's main colour."""
    farm = depth < far
    if farm.sum() < 1000:
        return []
    lab = cv2.cvtColor(plate, cv2.COLOR_BGR2LAB).astype(np.float32)
    bg = np.median(lab[farm], axis=0)
    diff = np.linalg.norm(lab - bg, axis=2) > bg_tol
    m = (diff & farm).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, cc, st, _ = cv2.connectedComponentsWithStats(m)
    order = 1 + np.argsort(-st[1:, cv2.CC_STAT_AREA])
    out = []
    for i in order[:max_n]:
        if st[i, cv2.CC_STAT_AREA] < min_area:
            break
        ring = cv2.dilate((cc == i).astype(np.uint8), np.ones((31, 31), np.uint8)).astype(bool) & (cc != i)
        if ring.any() and (~farm)[ring].mean() > 0.3:
            continue  # not floating in the sky (the rim of a ridge, a tree top): moving it would leave a line behind
        piece = cv2.dilate((cc == i).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(np.float32)  # take its soft rim too
        out.append(cv2.GaussianBlur(piece, (3, 3), 0))
    return out


# --------------------------------------------------------------------------- pixel effects (in keyframe pixels)

def _noise_field(shape, scale, seed, t, speed=0.4):
    """Smooth 2D noise (sum of moving sines: cheap, smooth, loops never)."""
    H, W = shape
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    f = np.zeros((H, W), np.float32)
    for k in range(4):
        a = rng.uniform(0, 2 * math.pi)
        fr = (1.0 + k * 0.7) / scale
        ph = rng.uniform(0, 2 * math.pi) + t * speed * (1 + k * 0.5) * 2 * math.pi
        f += np.sin((xx * math.cos(a) + yy * math.sin(a)) * fr * 2 * math.pi + ph) / (1 + k)
    return f / 2.0


def displace(img, dx, dy, mask=None):
    H, W = img.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    if mask is not None:
        dx, dy = dx * mask, dy * mask
    return cv2.remap(img, (xx + dx).astype(np.float32), (yy + dy).astype(np.float32), cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_REFLECT)


class Shimmer:
    """Heat haze: small wavy displacement rising through a region."""

    def __init__(self, shape, mask, amp=2.5, scale=60, speed=0.8):
        self.mask, self.amp, self.scale, self.speed = mask, amp, scale, speed
        H, W = shape[:2]
        self.yy, self.xx = np.mgrid[0:H, 0:W].astype(np.float32)

    def apply(self, img, t):
        ph = t * self.speed * 2 * math.pi
        dx = self.amp * np.sin(self.yy / self.scale * 2 * math.pi * 1.7 + ph * 1.3 + self.xx / (self.scale * 3))
        dy = self.amp * 0.6 * np.sin(self.xx / self.scale * 2 * math.pi + ph + self.yy / (self.scale * 2))
        return displace(img, dx, dy, self.mask)


class Flow:
    """Flowing water: the region's own texture slides along a direction, two phases crossfaded so it never stretches
    far (a flow-map), plus a gentle ripple."""

    def __init__(self, shape, mask, direction=(1.0, 0.0), speed=40.0, period=1.6, ripple=1.5, ramp=1.0):
        self.mask, self.speed, self.period, self.ripple, self.ramp = mask, speed, period, ripple, ramp
        d = np.asarray(direction, float)
        self.d = d / (np.linalg.norm(d) or 1)
        H, W = shape[:2]
        self.yy, self.xx = np.mgrid[0:H, 0:W].astype(np.float32)

    def apply(self, img, t):
        out = np.zeros_like(img)
        for k in range(2):
            ph = (t / self.period + k * 0.5) % 1.0
            w = 1 - abs(ph * 2 - 1)  # triangle: 0 at the ends of a phase, 1 in its middle
            off = (ph - 0.5) * self.speed * self.period
            dx = -self.d[0] * off + self.ripple * np.sin(self.yy / 9 + t * 3 + k)
            dy = -self.d[1] * off + self.ripple * 0.5 * np.sin(self.xx / 23 + t * 2)
            out += displace(img, dx, dy) * w
        m = self.mask[..., None] * min(1.0, t / self.ramp if self.ramp else 1.0)  # the clip opens on the keyframe
        return img * (1 - m) + out * m


class Sway:
    """Plants and branches swaying: displacement that grows with distance from where they are anchored (a base line
    below them, or a trunk at one side)."""

    def __init__(self, shape, mask, base_y, amp=6.0, period=3.5, height=300.0, wave=500.0, anchor="bottom"):
        H, W = shape[:2]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        dist = {"bottom": base_y - yy, "top": yy - base_y, "left": xx - base_y, "right": base_y - xx}[anchor]
        self.k = np.clip(dist / height, 0, 1) ** 1.5 * mask
        self.side = anchor in ("left", "right")
        self.xx, self.yy, self.amp, self.period, self.wave = xx, yy, amp, period, wave

    def apply(self, img, t):
        along = self.yy if self.side else self.xx
        w = self.amp * np.sin(2 * math.pi * (t / self.period) + along / self.wave * 2 * math.pi) * self.k
        if self.side:  # branches from a trunk bob up and down
            return displace(img, np.abs(w) * 0.15, w)
        return displace(img, w, np.abs(w) * 0.15)


class Swell:
    """Round things (fruit, buds) growing: each piece of the region is magnified about its centre over time."""

    def __init__(self, shape, mask, keys, min_area=40, pad=1.6):
        H, W = shape[:2]
        n, cc, st, cen = cv2.connectedComponentsWithStats((mask > 0.5).astype(np.uint8))
        self.items = [(cen[i], math.sqrt(st[i, cv2.CC_STAT_AREA] / math.pi) * pad) for i in range(1, n)
                      if st[i, cv2.CC_STAT_AREA] >= min_area]
        self.keys = keys
        self.yy, self.xx = np.mgrid[0:H, 0:W].astype(np.float32)

    def apply(self, img, t):
        s = track(self.keys, t)
        if abs(s - 1) < 1e-3 or not self.items:
            return img
        dx = np.zeros(img.shape[:2], np.float32)
        dy = np.zeros(img.shape[:2], np.float32)
        for (cx, cy), r in self.items:
            x0, y0 = int(max(0, cx - r * 1.5)), int(max(0, cy - r * 1.5))
            x1, y1 = int(min(img.shape[1], cx + r * 1.5)), int(min(img.shape[0], cy + r * 1.5))
            px, py = self.xx[y0:y1, x0:x1] - cx, self.yy[y0:y1, x0:x1] - cy
            d = np.hypot(px, py) / r
            f = np.clip(1 - d, 0, 1) ** 0.7  # full inside the fruit, easing to none at its edge region
            dx[y0:y1, x0:x1] += -px * (1 - 1 / s) * f
            dy[y0:y1, x0:x1] += -py * (1 - 1 / s) * f
        return displace(img, dx, dy)


def grade(img, t, keys, mask=None):
    """Colour over time. keys: {"bright": [[t, v]], "sat": [[t, v]], "tint": [[t, [b, g, r]]], "tint_amt": [[t, v]],
    "contrast": [[t, v]]} (all optional; 1 / 0 = unchanged)."""
    out = img
    b = track(keys.get("bright", [[0, 1]]), t)
    c = track(keys.get("contrast", [[0, 1]]), t)
    s = track(keys.get("sat", [[0, 1]]), t)
    if s != 1:
        grey = out.mean(axis=2, keepdims=True)
        out = grey + (out - grey) * s
    if c != 1:
        out = (out - 128) * c + 128
    if b != 1:
        out = out * b
    amt = track(keys.get("tint_amt", [[0, 0]]), t)
    if amt:
        tint = np.array(track(keys.get("tint", [[0, [128, 128, 128]]]), t), np.float32)
        mode = keys.get("tint_mode", "multiply")
        tinted = out * (tint / 255.0) if mode == "multiply" else out * (1 - 0.5) + tint * 0.5
        out = out * (1 - amt) + tinted * amt
    sw = keys.get("sweep")  # the change travels across the picture: {"from": "right"|"left"|"top", "t0", "t1", "soft"}
    if sw:
        Hh, Ww = img.shape[:2]
        side = sw.get("from", "right")
        if side in ("right", "left"):
            pos = np.linspace(0, 1, Ww, dtype=np.float32)[None, :]
            pos = 1 - pos if side == "right" else pos
        else:
            pos = np.linspace(0, 1, Hh, dtype=np.float32)[:, None]
        soft = sw.get("soft", 0.25)
        prog = (t - sw["t0"]) / max(1e-6, sw["t1"] - sw["t0"]) * (1 + soft)
        k = np.clip((prog - pos) / soft, 0, 1)
        k = (k * k * (3 - 2 * k))[..., None]
        out = img + (out - img) * k
    if mask is not None:
        m = mask[..., None]
        return img * (1 - m) + out * m
    return out


def glow(img, t, center, radius, color, strength, pulse=(0.0, 3.0)):
    H, W = img.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    s = strength * (1 + pulse[0] * math.sin(2 * math.pi * t / pulse[1]))
    g = np.exp(-((xx - center[0]) ** 2 + (yy - center[1]) ** 2) / (2 * radius ** 2))[..., None]
    col = np.array(color, np.float32)
    return img + (255 - img) * g * s * (col / 255.0)


# --------------------------------------------------------------------------- paper particles

def _paper_shape(rng, kind, size):
    """A small irregular cut-paper polygon (unit-free points around 0)."""
    if kind == "petal":
        n = 9
        ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
        r = size * (0.55 + 0.45 * np.abs(np.cos(ang / 2))) * rng.uniform(0.85, 1.15, n)
        pts = np.stack([np.cos(ang) * r * 0.6, np.sin(ang) * r], 1)
    elif kind == "leaf":
        n = 10
        ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
        r = size * (0.35 + 0.65 * np.abs(np.sin(ang))) * rng.uniform(0.9, 1.1, n)
        pts = np.stack([np.cos(ang) * r * 0.45, np.sin(ang) * r], 1)
    elif kind == "star":
        n = 10
        ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
        r = np.where(np.arange(n) % 2 == 0, size, size * 0.45)
        pts = np.stack([np.cos(ang) * r, np.sin(ang) * r], 1)
    else:  # dust, ember, spark, drop: a rough little scrap
        n = int(rng.integers(5, 8))
        ang = np.sort(rng.uniform(0, 2 * math.pi, n))
        r = size * rng.uniform(0.6, 1.0, n)
        pts = np.stack([np.cos(ang) * r, np.sin(ang) * r], 1)
    return pts


class Particles:
    """Paper scraps that drift: kind in dust, petal, leaf, ember, spark, star, drop. Colours are sampled from the
    keyframe (`palette_box`) or given. Positions in keyframe pixels; deterministic per seed."""

    def __init__(self, img, kind="dust", count=30, box=(0, 0, 1376, 768), vel=(0, -20), spread=(15, 15), gravity=0.0,
                 size=(5, 10), spin=60, life=(2.0, 5.0), seconds=10.0, colors=None, palette_box=None, seed=0,
                 sway=(0, 2.0), fade=0.4, twinkle=0.0, emit=None, alpha=0.95, shadow=0.25):
        rng = np.random.default_rng(seed)
        self.kind, self.fade, self.twinkle, self.alpha, self.shadow = kind, fade, twinkle, alpha, shadow
        if colors is None:
            x0, y0, x1, y1 = [int(v) for v in (palette_box or box)]
            pix = img[max(0, y0):y1, max(0, x0):x1].reshape(-1, 3)
            pick = pix[rng.integers(0, len(pix), 64)]
            colors = pick[np.argsort(pick.sum(1))[32:]]  # the brighter half
        self.colors = np.asarray(colors, np.float32)
        x0, y0, x1, y1 = box
        e0, e1 = emit if emit else (0.0, seconds)
        self.p = []
        for i in range(count):
            born = rng.uniform(e0 - life[1], e1) if emit is None else rng.uniform(e0, e1)
            self.p.append({
                "born": born, "life": rng.uniform(*life),
                "x": rng.uniform(x0, x1), "y": rng.uniform(y0, y1),
                "vx": vel[0] + rng.normal(0, spread[0]), "vy": vel[1] + rng.normal(0, spread[1]),
                "size": rng.uniform(*size), "rot": rng.uniform(0, 360), "spin": rng.normal(0, spin),
                "col": self.colors[rng.integers(0, len(self.colors))], "shape": _paper_shape(rng, kind, 1.0),
                "sway": rng.uniform(0, 2 * math.pi), "tw": rng.uniform(0, 2 * math.pi),
            })
        self.gravity, self.swayamp, self.swayper = gravity, sway[0], sway[1]

    def draw(self, canvas, t, M=None):
        for q in self.p:
            age = t - q["born"]
            if age < 0 or age > q["life"]:
                continue
            x = q["x"] + q["vx"] * age + self.swayamp * math.sin(2 * math.pi * age / self.swayper + q["sway"])
            y = q["y"] + q["vy"] * age + 0.5 * self.gravity * age * age
            a = self.alpha * min(1.0, age / self.fade, (q["life"] - age) / self.fade)
            if self.twinkle:
                a *= 1 - self.twinkle * (0.5 + 0.5 * math.sin(age * 5 + q["tw"]))
            ang = math.radians(q["rot"] + q["spin"] * age)
            R = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
            pts = (q["shape"] * q["size"]) @ R.T + (x, y)
            if M is not None:
                pts = pts @ M[:, :2].T + M[:, 2]
            ipts = np.round(pts * 4).astype(np.int32)
            x0, y0 = np.floor(pts.min(0)).astype(int) - 3
            x1, y1 = np.ceil(pts.max(0)).astype(int) + 4
            H, W = canvas.shape[:2]
            if x1 < 0 or y1 < 0 or x0 >= W or y0 >= H:
                continue
            x0c, y0c, x1c, y1c = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
            m = np.zeros((y1 - y0, x1 - x0), np.float32)
            cv2.fillPoly(m, [ipts - np.array([x0, y0]) * 4], 1.0, lineType=cv2.LINE_AA, shift=2)
            m = m[y0c - y0:y1c - y0, x0c - x0:x1c - x0]
            win = canvas[y0c:y1c, x0c:x1c]
            if self.shadow:
                sh = np.roll(np.roll(m, 2, 0), 1, 1) * self.shadow * a
                win[:] = win * (1 - sh[..., None])
            col = q["col"] * (0.92 + 0.08 * np.sin(np.arange(m.shape[1]) / 2.0))[None, :, None]
            mm = (m * a)[..., None]
            win[:] = win * (1 - mm) + col * mm


class Blooms:
    """Blossoms opening on buds: at each bud (a component of the bud colour), a five-petal cut-paper flower in the
    buds' own colours grows from nothing, with a little overshoot, at a staggered time."""

    def __init__(self, img, mask, t0=1.0, t1=7.0, size=(9, 15), grow=0.6, seed=3, max_n=60, min_area=12):
        rng = np.random.default_rng(seed)
        n, cc, st, cen = cv2.connectedComponentsWithStats((mask > 0.5).astype(np.uint8))
        idx = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= min_area]
        rng.shuffle(idx)
        idx = idx[:max_n]
        self.f = []
        for i in idx:
            pix = img[cc == i].astype(np.float32)
            col = np.percentile(pix, 70, axis=0)
            light = np.clip(col * 1.12 + 18, 0, 255)
            self.f.append({"c": cen[i], "t": rng.uniform(t0, t1), "r": rng.uniform(*size), "rot": rng.uniform(0, 72),
                           "col": light, "eye": np.array([60, 170, 235], np.float32), "n": int(rng.integers(5, 6))})
        self.grow = grow

    def draw(self, canvas, t, M=None):
        for f in self.f:
            a = (t - f["t"]) / self.grow
            if a <= 0:
                continue
            s = 1.0 if a >= 1 else (math.sin(a * math.pi * 0.75) / math.sin(math.pi * 0.75)) * (1 + 0.15 * math.sin(a * math.pi))
            r = f["r"] * min(1.15, max(0.0, s))
            cx, cy = f["c"]
            pts_all = []
            for k in range(f["n"]):
                ang = math.radians(f["rot"] + k * 360 / f["n"])
                px, py = cx + math.cos(ang) * r * 0.55, cy + math.sin(ang) * r * 0.55
                e = cv2.ellipse2Poly((int(px * 4), int(py * 4)), (int(r * 0.55 * 4), int(r * 0.38 * 4)),
                                     int(math.degrees(ang)), 0, 360, 30)
                pts_all.append(e / 4.0)
            H, W = canvas.shape[:2]
            x0, y0 = int(max(0, cx - r * 1.4)), int(max(0, cy - r * 1.4))
            x1, y1 = int(min(W, cx + r * 1.4 + 2)), int(min(H, cy + r * 1.4 + 2))
            if M is not None:
                pts_all = [p @ M[:, :2].T + M[:, 2] for p in pts_all]
                c2 = np.array([cx, cy]) @ M[:, :2].T + M[:, 2]
                x0, y0 = int(max(0, c2[0] - r * 1.6)), int(max(0, c2[1] - r * 1.6))
                x1, y1 = int(min(W, c2[0] + r * 1.6 + 2)), int(min(H, c2[1] + r * 1.6 + 2))
                cx, cy = c2
            if x1 <= x0 or y1 <= y0:
                continue
            m = np.zeros((y1 - y0, x1 - x0), np.float32)
            for p in pts_all:
                cv2.fillPoly(m, [np.round((p - (x0, y0)) * 4).astype(np.int32)], 1.0, lineType=cv2.LINE_AA, shift=2)
            win = canvas[y0:y1, x0:x1]
            sh = np.roll(np.roll(m, 2, 0), 2, 1) * 0.22
            win[:] = win * (1 - sh[..., None])
            mm = m[..., None]
            win[:] = win * (1 - mm) + f["col"] * mm
            cv2.circle(win, (int(round(cx - x0)), int(round(cy - y0))), max(1, int(r * 0.22)), tuple(float(v) for v in f["eye"]), -1, cv2.LINE_AA)


class Rays:
    """Light rays as translucent tissue strips from a centre: they grow out, turn slowly and breathe."""

    def __init__(self, center, n=14, r0=60, length=[[0, 200], [5, 600]], width=(18, 40), colors=((80, 190, 255),),
                 alpha=0.22, spin=3.0, seed=4):
        rng = np.random.default_rng(seed)
        self.center, self.r0, self.length, self.alpha, self.spin = center, r0, length, alpha, spin
        self.rays = [{"a": i * 360 / n + rng.uniform(-8, 8), "w": rng.uniform(*width), "l": rng.uniform(0.7, 1.2),
                      "c": np.array(colors[int(rng.integers(0, len(colors)))], np.float32), "ph": rng.uniform(0, 6.28)}
                     for i in range(n)]

    def draw(self, canvas, t, M=None):
        c = np.array(track(self.center, t) if isinstance(self.center[0], (list, tuple)) else self.center, float)
        L = track(self.length, t)
        H, W = canvas.shape[:2]
        layer = np.zeros((H, W), np.float32)
        col = np.zeros((H, W, 3), np.float32)
        for r in self.rays:
            a = math.radians(r["a"] + self.spin * t)
            d = np.array([math.cos(a), math.sin(a)])
            nrm = np.array([-d[1], d[0]])
            ln = L * r["l"] * (0.9 + 0.1 * math.sin(t * 1.3 + r["ph"]))
            p0, p1 = c + d * self.r0, c + d * (self.r0 + ln)
            w0, w1 = r["w"] * 0.5, r["w"] * 0.9
            quad = np.array([p0 + nrm * w0, p1 + nrm * w1, p1 - nrm * w1, p0 - nrm * w0])
            if M is not None:
                quad = quad @ M[:, :2].T + M[:, 2]
            m = np.zeros((H, W), np.float32)
            cv2.fillPoly(m, [np.round(quad * 4).astype(np.int32)], 1.0, lineType=cv2.LINE_AA, shift=2)
            layer = np.maximum(layer, m)
            col = np.where(m[..., None] > 0, r["c"], col)
        al = track(self.alpha, t) if isinstance(self.alpha, list) else self.alpha
        a = (layer * al)[..., None]
        canvas[:] = canvas * (1 - a) + col * a


class Drain:
    """Water drying up: from the banks inward the region turns into a dry bed, with a band of darker wet mud at the
    receding edge. The bed is the water's own paper recoloured to sand and mud (its strokes stay, as dried ripples),
    with cracks; or (dry="lama") what LaMa paints in its place."""

    def __init__(self, img, mask, t0, t1, soft=6.0, dry="recolor", palette=((52, 78, 120), (150, 192, 226)), cracks=1.0,
                 seed=0, wet=0.35):
        hole = (mask > 0.3).astype(np.uint8)
        if dry == "lama":
            self.dry = models.inpaint(img.astype(np.uint8), cv2.dilate(hole, np.ones((5, 5), np.uint8))).astype(np.float32)
        else:
            g = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
            sel = g[hole > 0]
            lo, hi = np.percentile(sel, 3), np.percentile(sel, 97)
            k = np.clip((g - lo) / max(1.0, hi - lo), 0, 1)[..., None] ** 0.9
            dark, light = np.array(palette[0], np.float32), np.array(palette[1], np.float32)
            bed = dark * (1 - k) + light * k
            # a little of the paper's grain back (high frequencies of the original)
            grain = g - cv2.GaussianBlur(g, (0, 0), 3)
            bed += grain[..., None] * 0.5
            if cracks:
                rng = np.random.default_rng(seed)
                ys, xs = np.where(hole > 0)
                n = max(8, int(len(xs) / 2600))
                pick = rng.integers(0, len(xs), n)
                seeds = np.ones(hole.shape, np.uint8)
                seeds[ys[pick], xs[pick]] = 0
                _, lab = cv2.distanceTransformWithLabels(seeds, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
                edge = (lab != np.roll(lab, 1, 0)) | (lab != np.roll(lab, 1, 1))
                edge = cv2.dilate(edge.astype(np.uint8), np.ones((2, 2), np.uint8)).astype(np.float32)
                edge = cv2.GaussianBlur(edge, (0, 0), 0.6) * cracks * 0.7 * hole
                bed = bed * (1 - edge[..., None]) + np.array([30, 45, 70], np.float32) * edge[..., None]
            self.dry = np.clip(bed, 0, 255)
        self.dist = cv2.distanceTransform(hole, cv2.DIST_L2, 5)
        self.maxd = float(self.dist.max()) or 1.0
        self.t0, self.t1, self.soft, self.mask, self.wet = t0, t1, soft, mask, wet

    def apply(self, img, t):
        if t <= self.t0:
            return img
        thr = ease((t - self.t0) / (self.t1 - self.t0)) * (self.maxd + self.soft * 4)
        k = np.clip((thr - self.dist) / self.soft, 0, 1) * (self.mask > 0.3)
        k = cv2.GaussianBlur(k.astype(np.float32), (0, 0), 1.0)
        # wet mud: just behind the waterline, darker, drying out over a few soft widths
        wet = np.clip(1 - (thr - self.dist) / (self.soft * 4), 0, 1) * k * self.wet
        out = img * (1 - k[..., None]) + self.dry * k[..., None]
        return out * (1 - wet[..., None])
