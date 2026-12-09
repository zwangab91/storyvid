"""Split a keyframe into layers that code can move: characters (cut out, split into parts along their painted edges),
a clean background plate, and depth bands of that plate for parallax. Cached per keyframe (the models are the slow
part: about 20 s a keyframe on 4 CPU cores).

    sc = Scene.load(keyframe_path, cache_dir, characters=1)   # characters: how many figures to cut out (0 = scenery)
"""
from __future__ import annotations

import hashlib
import json
import os

import cv2
import numpy as np

from . import models

W, H = 1376, 768  # Nano Banana's 16:9 keyframe size; everything is built at this size


def _hash(path, extra=""):
    h = hashlib.sha1(open(path, "rb").read())
    h.update(extra.encode())
    return h.hexdigest()[:16]


def feather(mask, px=1.5):
    m = mask.astype(np.float32)
    return cv2.GaussianBlur(m, (0, 0), px) if px > 0 else m


def largest_components(binary, k=1, min_frac=0.02):
    n, lab, stats, _ = cv2.connectedComponentsWithStats(binary.astype(np.uint8))
    if n <= 1:
        return []
    order = 1 + np.argsort(-stats[1:, cv2.CC_STAT_AREA])
    total = stats[1:, cv2.CC_STAT_AREA].sum()
    return [lab == i for i in order[:k] if stats[i, cv2.CC_STAT_AREA] >= min_frac * total]


def fill_holes(binary):
    b = binary.astype(np.uint8)
    h, w = b.shape
    ff = np.zeros((h + 2, w + 2), np.uint8)
    out = b.copy()
    cv2.floodFill(out, ff, (0, 0), 2)
    b[out == 0] = 1
    return b.astype(bool)


class Scene:
    """img: the keyframe (BGR uint8, H x W). chars: [{"alpha", "box", "kp", "sc", "near"}]. plate: background with the
    characters painted out (LaMa). depth: nearness of the plate (0 far .. 1 near)."""

    def __init__(self, img, chars, plate, depth):
        self.img, self.chars, self.plate, self.depth = img, chars, plate, depth

    @classmethod
    def load(cls, path, cache_dir, characters=1, boxes=None, alpha_cut=0.1):
        """boxes: optional [x0, y0, x1, y1] per character (keyframe pixels) to pick figures when the scene has
        several, or to keep a segmentation from grabbing scenery; default: the largest salient components."""
        key = _hash(path, json.dumps([characters, boxes, alpha_cut]))
        d = os.path.join(cache_dir, key)
        img = cv2.resize(cv2.imread(path), (W, H), interpolation=cv2.INTER_AREA)
        if os.path.isfile(os.path.join(d, "scene.json")):
            meta = json.load(open(os.path.join(d, "scene.json")))
            chars = []
            for i, c in enumerate(meta["chars"]):
                z = np.load(os.path.join(d, f"char{i}.npz"))
                chars.append({"alpha": z["alpha"], "box": tuple(c["box"]), "kp": z["kp"], "sc": z["sc"], "near": c["near"]})
            return cls(img, chars, cv2.imread(os.path.join(d, "plate.png")), np.load(os.path.join(d, "depth.npy")))
        os.makedirs(d, exist_ok=True)
        chars = []
        if characters:
            a = models.segment(img)
            if boxes:
                comps = []
                for (x0, y0, x1, y1) in boxes:
                    m = np.zeros(a.shape, bool)
                    m[int(y0):int(y1), int(x0):int(x1)] = True
                    got = largest_components((a > alpha_cut) & m, 1)
                    if got:
                        comps.append(got[0])
            else:
                comps = largest_components(a > alpha_cut, characters)
            for comp in comps:
                solid = fill_holes(comp)
                alpha = np.where(solid, np.maximum(a, (a > 0.5) * 1.0), 0)
                alpha = np.clip(np.where(solid & (a > alpha_cut), np.maximum(alpha, 0.98), alpha), 0, 1)
                alpha = cv2.GaussianBlur(alpha.astype(np.float32), (3, 3), 0) * solid
                ys, xs = np.where(alpha > 0.5)
                box = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
                kp, sc = models.pose(img, box)
                chars.append({"alpha": alpha.astype(np.float32), "box": box, "kp": kp, "sc": sc})
        hole = np.zeros((H, W), np.uint8)
        for c in chars:
            hole |= cv2.dilate((c["alpha"] > 0.03).astype(np.uint8), np.ones((17, 17), np.uint8))
        plate = models.inpaint(img, hole) if hole.any() else img.copy()
        full_depth = models.depth(img)
        for c in chars:
            c["near"] = float(np.median(full_depth[c["alpha"] > 0.5]))
        dep = models.depth(plate)
        cv2.imwrite(os.path.join(d, "plate.png"), plate)
        np.save(os.path.join(d, "depth.npy"), dep)
        for i, c in enumerate(chars):
            np.savez_compressed(os.path.join(d, f"char{i}.npz"), alpha=c["alpha"], kp=c["kp"], sc=c["sc"])
        json.dump({"chars": [{"box": c["box"], "near": c["near"]} for c in chars]}, open(os.path.join(d, "scene.json"), "w"))
        return cls(img, chars, plate, dep)
