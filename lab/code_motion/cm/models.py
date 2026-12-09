"""Free local models for splitting a keyframe into layers (lab only; see ../FINDINGS.md, "Local models").

Each one stands in for something the pipeline could instead ask Nano Banana or Gemini for (a cut-out on plain board, a
clean plate, joint positions), so a code-motion clip never depends on them:

- segment(img)  -> alpha of the salient figure(s)        rembg isnet-general-use (179 MB, GitHub releases)
- inpaint(img, hole) -> the picture with the hole filled  LaMa, big-lama fp32 ONNX (208 MB, Carve/LaMa-ONNX)
- depth(img)    -> relative nearness, 0 far .. 1 near     Depth Anything V2 small (99 MB, onnx-community)
- pose(img, box) -> 133 COCO-WholeBody keypoints + scores DWPose-l 384x288 (134 MB, yzd-v/DWPose)

All run on CPU with onnxruntime. Models are read from $CM_MODELS (default ~/.cache/cm_models); fetch_models() downloads
the three from Hugging Face (rembg downloads its own on first use).
"""
from __future__ import annotations

import functools
import os
import urllib.request

import cv2
import numpy as np

MODELS = os.environ.get("CM_MODELS", os.path.expanduser("~/.cache/cm_models"))
URLS = {
    "lama_fp32.onnx": "https://huggingface.co/Carve/LaMa-ONNX/resolve/main/lama_fp32.onnx",
    "depth_anything_v2_small.onnx": "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx",
    "dwpose_384.onnx": "https://huggingface.co/yzd-v/DWPose/resolve/main/dw-ll_ucoco_384.onnx",
}


def fetch_models():
    os.makedirs(MODELS, exist_ok=True)
    for name, url in URLS.items():
        path = os.path.join(MODELS, name)
        if not os.path.isfile(path):
            print("downloading", url)
            urllib.request.urlretrieve(url, path)


@functools.lru_cache(None)
def _session(name):
    import onnxruntime as ort
    opts = ort.SessionOptions()
    opts.log_severity_level = 3
    return ort.InferenceSession(os.path.join(MODELS, name), opts, providers=["CPUExecutionProvider"])


# --------------------------------------------------------------------------- segmentation

def segment(img_bgr: np.ndarray, model: str = "isnet-general-use") -> np.ndarray:
    """Soft alpha (float32 0..1, HxW) of the salient foreground."""
    from PIL import Image
    from rembg import remove
    sess = _rembg(model)
    m = remove(Image.fromarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)), session=sess, only_mask=True)
    return np.asarray(m, np.float32) / 255.0


@functools.lru_cache(None)
def _rembg(model):
    from rembg import new_session
    return new_session(model)


# --------------------------------------------------------------------------- inpainting

def inpaint(img_bgr: np.ndarray, hole: np.ndarray, margin: float = 0.6) -> np.ndarray:
    """Fill hole (bool/uint8 HxW) with LaMa. LaMa takes 512x512, so each connected hole is inpainted in a square crop
    around it (its box grown by `margin` of its size on every side), and only the hole's pixels are written back."""
    out = img_bgr.copy()
    H, W = hole.shape
    hole = (hole > 0).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(hole, np.ones((25, 25), np.uint8)))
    for k in range(1, n):
        x, y, w, h = stats[k, :4]
        side = int(max(w, h) * (1 + 2 * margin))
        side = min(side, max(H, W))
        cx, cy = x + w / 2, y + h / 2
        x0 = int(np.clip(cx - side / 2, 0, max(0, W - side)))
        y0 = int(np.clip(cy - side / 2, 0, max(0, H - side)))
        x1, y1 = min(W, x0 + side), min(H, y0 + side)
        crop = out[y0:y1, x0:x1]
        m = hole[y0:y1, x0:x1] * (lab[y0:y1, x0:x1] == k)
        filled = _lama(crop, m)
        sel = m.astype(bool)
        crop[sel] = filled[sel]
        out[y0:y1, x0:x1] = crop
    return out


def _lama(crop_bgr, mask):
    h, w = mask.shape
    img = cv2.resize(cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB), (512, 512), interpolation=cv2.INTER_AREA)
    m = cv2.resize(mask.astype(np.float32), (512, 512), interpolation=cv2.INTER_NEAREST)
    m = (cv2.dilate(m, np.ones((5, 5), np.uint8)) > 0).astype(np.float32)
    x = img.astype(np.float32).transpose(2, 0, 1)[None] / 255.0
    y = _session("lama_fp32.onnx").run(None, {"image": x, "mask": m[None, None]})[0][0]
    y = y.transpose(1, 2, 0)
    if y.max() <= 1.5:
        y = y * 255
    y = cv2.cvtColor(np.clip(y, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
    return cv2.resize(y, (w, h), interpolation=cv2.INTER_CUBIC)


# --------------------------------------------------------------------------- depth

def depth(img_bgr: np.ndarray, size: int = 518) -> np.ndarray:
    """Relative nearness (float32 HxW, 0 = farthest .. 1 = nearest) from Depth Anything V2 small."""
    H, W = img_bgr.shape[:2]
    s = size / max(H, W)
    h, w = max(14, round(H * s / 14) * 14), max(14, round(W * s / 14) * 14)
    x = cv2.resize(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB), (w, h), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
    x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    d = _session("depth_anything_v2_small.onnx").run(None, {"pixel_values": x.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]
    d = cv2.resize(d, (W, H), interpolation=cv2.INTER_CUBIC)
    lo, hi = np.percentile(d, 1), np.percentile(d, 99)
    return np.clip((d - lo) / max(1e-6, hi - lo), 0, 1).astype(np.float32)


# --------------------------------------------------------------------------- pose

# COCO-WholeBody body indices (first 17) used by the rig
BODY = ["nose", "l_eye", "r_eye", "l_ear", "r_ear", "l_shoulder", "r_shoulder", "l_elbow", "r_elbow", "l_wrist",
        "r_wrist", "l_hip", "r_hip", "l_knee", "r_knee", "l_ankle", "r_ankle"]


def pose(img_bgr: np.ndarray, box) -> tuple[np.ndarray, np.ndarray]:
    """DWPose on the person in box (x0, y0, x1, y1): (133x2 keypoints in image pixels, 133 scores)."""
    x0, y0, x1, y1 = box
    cx, cy, bw, bh = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * 1.25, (y1 - y0) * 1.25
    aspect = 288 / 384
    if bw > bh * aspect:
        bh = bw / aspect
    else:
        bw = bh * aspect
    src = np.float32([[cx - bw / 2, cy - bh / 2], [cx + bw / 2, cy - bh / 2], [cx - bw / 2, cy + bh / 2]])
    dst = np.float32([[0, 0], [288, 0], [0, 384]])
    M = cv2.getAffineTransform(src, dst)
    crop = cv2.warpAffine(img_bgr, M, (288, 384), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))
    x = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB).astype(np.float32)
    x = (x - [123.675, 116.28, 103.53]) / [58.395, 57.12, 57.375]
    sx, sy = _session("dwpose_384.onnx").run(None, {"input": x.transpose(2, 0, 1)[None].astype(np.float32)})
    sx, sy = sx[0], sy[0]
    px = sx.argmax(1) / 2.0  # SimCC split ratio 2
    py = sy.argmax(1) / 2.0
    score = np.minimum(sx.max(1), sy.max(1))
    Minv = cv2.invertAffineTransform(M)
    pts = np.stack([px, py, np.ones_like(px)], 1) @ Minv.T
    return pts.astype(np.float32), score.astype(np.float32)
