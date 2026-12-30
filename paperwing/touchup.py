"""Change one part of a beat's picture and keep the rest of it exactly (a deviation, opt-in; Paperwing only ever draws
a keyframe anew).

A "film" manifest names the change and where it is, in the picture's own pixels:

    "image_model": "fal:gpt-image-2.6",
    "touch_up": {"4": {"change": "Give the monkey six arms and exactly three staffs.",
                       "area": [[[105, 215], [470, 150], [480, 560]]],             # polygons: what may change
                       "keep": [[[222, 225], [500, 235], [508, 330]]],             # polygons inside it that may not
                       "takes": 3}}

The run sends the beat's keyframe as it is, a mask (white: may change) and the text to the picture model's edit
endpoint (models.toml: the ones with a "mask" setting). A picture model repaints the whole frame even so, a little
differently everywhere: so only the area is taken from its answer and laid on the old picture, with a soft edge that
stays inside the area. Outside it every pixel is the old one.
Draw the area tight, round the very things that change: whatever it covers is painted anew (one wide polygon round
悟空's arms cost him his golden mail, and 哪吒 a hand).

Every take is kept in media/ and in the scene's "pictureEdits"; the first becomes the beat's keyframe, and "use": 2
(the same change and area) puts in the second, free. The same manifest run again pays for nothing. A clip that opened
on the old picture is dropped, as for "visual". A touch-up that fails leaves the beat as it was."""
from __future__ import annotations

import base64
import subprocess

import numpy as np

from . import fal as F
from . import models
from . import pipeline as P
from .genai import StopRun

KEEP_RULE = ("Change only what is described here, inside the masked area. Keep the same painting: the same people, "
             "faces, clothes, colours, line work, silk and light, at the same size and in the same place.")
EDGE = 4  # pixels: the soft edge's half-width, inside the area
MAX_TAKES = 4
KEYS = {"change", "area", "keep", "takes", "use"}


class TouchUpError(ValueError):
    pass


def _polygon(raw, where: str) -> list[list[float]]:
    ok = isinstance(raw, list) and len(raw) >= 3 and all(
        isinstance(p, list) and len(p) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0
                                                    for v in p) for p in raw)
    if not ok:
        raise TouchUpError(f'"touch_up": {where} must be a polygon, three or more [x, y] points in the picture\'s pixels')
    return raw


def parse(m: dict) -> dict[int, dict]:
    """The manifest's "touch_up" as {beat: {change, area, keep, takes, use}}; raises TouchUpError."""
    v = m.get("touch_up")
    if v is None:
        return {}
    if not isinstance(v, dict) or not v:
        raise TouchUpError('"touch_up" must map beat numbers to {"change": text, "area": [polygon, ...]}')
    out = {}
    for b, t in v.items():
        if not (isinstance(b, str) and b.isascii() and b.isdigit() and int(b) >= 1):
            raise TouchUpError(f'"touch_up": {b!r} is not a beat number')
        if not isinstance(t, dict) or set(t) - KEYS:
            raise TouchUpError(f'"touch_up": beat {b} takes {", ".join(sorted(KEYS))}')
        if not isinstance(t.get("change"), str) or not t["change"].strip():
            raise TouchUpError(f'"touch_up": beat {b} needs the "change" to make, in words')
        where, keep = t.get("area"), t.get("keep") or []
        if not isinstance(where, list) or not where or not isinstance(keep, list):
            raise TouchUpError(f'"touch_up": beat {b}\'s "area" (and "keep") must be a list of polygons')
        takes, use = t.get("takes", 1), t.get("use", 1)
        for key, n in (("takes", takes), ("use", use)):
            if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MAX_TAKES:
                raise TouchUpError(f'"touch_up": beat {b}\'s "{key}" must be 1 to {MAX_TAKES}')
        if use > takes:
            raise TouchUpError(f'"touch_up": beat {b} has {takes} take(s), so it cannot "use" take {use}')
        out[int(b)] = {"change": t["change"].strip(), "area": [_polygon(p, f'beat {b}\'s "area"') for p in where],
                       "keep": [_polygon(p, f'beat {b}\'s "keep"') for p in keep], "takes": takes, "use": use}
    return out


def made(scene: dict, t: dict) -> dict | None:
    """The beat's last touch-up, when it is this one (the takes are paid for)."""
    last = (scene.get("pictureEdits") or [None])[-1]
    same = last and all(last.get(k) == t[k] for k in ("change", "area", "keep")) and len(last["takes"]) >= t["use"]
    return last if same and scene.get("keyframeImage") in last["takes"] else None


def changes(scene: dict, t: dict) -> bool:
    """The run gives the beat another picture."""
    last = made(scene, t)
    return not last or last["takes"][t["use"] - 1] != scene.get("keyframeImage")


def check(project: dict, touch: dict[int, dict], model: str | None) -> None:
    """Raise TouchUpError unless every beat named has a picture, and the run a picture model that takes a mask."""
    spec = models.PICTURES.get(f"fal:{model}") if model else None
    if not spec or not spec.get("mask"):
        can = ", ".join(n for n, s in models.PICTURES.items() if s.get("mask"))
        raise TouchUpError(f'"touch_up" needs an "image_model" that takes a mask: {can}')
    scenes = {s.get("index"): s for s in project.get("scenes") or []}
    for beat in sorted(touch):
        if beat not in scenes:
            raise TouchUpError(f'"touch_up": the film has no beat {beat}')
        if not scenes[beat].get("keyframeImage"):
            raise TouchUpError(f'"touch_up": beat {beat} has no picture to change')


def price(model: str, takes: int) -> float:
    """The picture and its mask are sent once, every take is drawn."""
    m = F.IMAGE_MODELS[model]
    return round(m["usd"] * takes + m["usd_per_ref"] * 2, 4)


def usd(project: dict, touch: dict[int, dict], model: str) -> float:
    scenes = {s.get("index"): s for s in project["scenes"]}
    return round(sum(price(model, t["takes"]) for b, t in touch.items() if not made(scenes[b], t)), 2)


# ---------------------------------------------------------------------- the pictures

def _ffmpeg(args: list[str], raw: bytes) -> bytes:
    r = subprocess.run(["ffmpeg", "-v", "error", *args], input=raw, capture_output=True)
    if r.returncode or not r.stdout:
        raise TouchUpError(f"ffmpeg could not read the picture: {r.stderr.decode(errors='replace')[:200]}")
    return r.stdout


def png(pixels: np.ndarray) -> bytes:
    h, w = pixels.shape[:2]
    return _ffmpeg(["-f", "rawvideo", "-pix_fmt", "rgb24" if pixels.ndim == 3 else "gray", "-s", f"{w}x{h}",
                    "-i", "pipe:0", "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "pipe:1"], pixels.tobytes())


def pixels(raw: bytes, size: tuple[int, int] | None = None) -> np.ndarray:
    """A picture file as RGB rows (height, width, 3), brought to `size` (width, height) when given."""
    ppm = _ffmpeg(["-i", "pipe:0", *(["-vf", f"scale={size[0]}:{size[1]}:flags=lanczos"] if size else []),
                   "-frames:v", "1", "-f", "image2pipe", "-c:v", "ppm", "-pix_fmt", "rgb24", "pipe:1"], raw)
    _, dims, _, data = ppm.split(b"\n", 3)  # P6, "width height", 255, the pixels
    w, h = map(int, dims.split())
    return np.frombuffer(data, np.uint8, w * h * 3).reshape(h, w, 3)


def _filled(polygon: list, w: int, h: int) -> np.ndarray:
    """The pixels whose centre is inside the polygon (even-odd rule)."""
    y, x = np.mgrid[0:h, 0:w] + 0.5
    inside = np.zeros((h, w), bool)
    for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1]):
        if y1 != y2:
            inside ^= ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
    return inside


def _box(a: np.ndarray, r: int) -> np.ndarray:
    """The mean over the (2r+1)-pixel square around each pixel (the edge pixels repeat)."""
    for axis in (0, 1):
        pad = [(r + 1, r) if i == axis else (0, 0) for i in (0, 1)]
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
        n = a.shape[axis]
        a = (np.take(c, range(2 * r + 1, 2 * r + 1 + n), axis) - np.take(c, range(n), axis)) / (2 * r + 1)
    return a


def area(t: dict, w: int, h: int) -> np.ndarray:
    """What may change, as a (height, width) bool array; raises TouchUpError when it is off the picture or empty."""
    if any(x > w or y > h for p in [*t["area"], *t["keep"]] for x, y in p):
        raise TouchUpError(f'"touch_up": a point lies outside the picture ({w}x{h})')
    a = np.zeros((h, w), bool)
    for p in t["area"]:
        a |= _filled(p, w, h)
    for p in t["keep"]:
        a &= ~_filled(p, w, h)
    if not a.any():
        raise TouchUpError('"touch_up": the area is empty')
    return a


def lay_on(old: np.ndarray, new: np.ndarray, may: np.ndarray) -> np.ndarray:
    """`new` inside the area `may`, `old` outside it; the edge between them is soft, and inside the area."""
    inner = _box(may.astype(np.float64), EDGE) > 1 - 1e-9  # every pixel around it may change
    soft = (_box(inner.astype(np.float64), EDGE) * may)[..., None]
    return np.where(may[..., None], np.rint(old * (1 - soft) + new * soft), old).astype(np.uint8)


# ---------------------------------------------------------------------- the run

def ask(fal, ledger, model: str, picture: bytes, mask: bytes, size: tuple[int, int], t: dict, what: str) -> list[bytes]:
    """One paid request -> the takes, as the model drew them. Never repeated."""
    m = F.IMAGE_MODELS[model]
    cost = price(model, t["takes"])
    ledger.check(cost, what)
    try:
        args = {"prompt": f"{t['change']} {KEEP_RULE}", **m["args"],
                "image_urls": [fal.upload(picture, "image/png", "picture.png")],
                m["mask"]: fal.upload(mask, "image/png", "mask.png"),
                "image_size": {"width": round(size[0] / 16) * 16, "height": round(size[1] / 16) * 16},
                "num_images": t["takes"]}
        sub = fal.submit(m["edit"], args)
    except Exception:
        ledger.release()
        raise
    rec = ledger.add(f"fal:{model}", what, None,
                     {"usd": cost, "endpoint": m["edit"], "request_id": sub.get("request_id"), "takes": t["takes"],
                      "price_source": "estimated from fal's token prices"})
    try:
        res = fal.wait(sub, what)
        got = [fal.download(i["url"])[0] for i in res.get("images") or [] if (i or {}).get("url")]
        if not got:
            raise F.FalError(f"fal: {model} returned no picture for {what}")
    except F.FalError as e:
        ledger.note(rec, {"failed": str(e)[:300]})
        raise
    return got


def apply(studio, touch: dict[int, dict], model: str, clip_drops: dict, log) -> list[int]:
    """Touch up each beat's picture, in order -> the beats with another picture. A failure is logged and leaves the
    beat; StopRun (the budget or the time limit) goes to the caller with what is made saved."""
    done = []
    for beat in sorted(touch):
        t = touch[beat]
        scene = next(s for s in studio.p["scenes"] if s.get("index") == beat)
        if not changes(scene, t):
            log(f"[paperwing] beat {beat}: its picture has this touch-up already")
            continue
        old, last, edits = scene["keyframeImage"], made(scene, t), list(scene.get("pictureEdits") or [])
        if not last:
            log(f"[paperwing] beat {beat}: touching up its picture, {t['takes']} take(s): {t['change']}")
            try:
                was = pixels(P.data_url_bytes(studio.path(old))[0] if studio.path(old).startswith("data:")
                             else open(studio.path(old), "rb").read())
                h, w = was.shape[:2]
                may = area(t, w, h)
                got = ask(studio.choices.fal, studio.ai.ledger, model, png(was), png(may.astype(np.uint8) * 255),
                          (w, h), t, f"picture touch-up (beat {beat})")
                takes = []
                for i, raw in enumerate(got, 1):
                    name = f"keyframe-{scene['id']}-touch{len(edits) + 1}-{i}"
                    data = base64.b64encode(png(lay_on(was, pixels(raw, (w, h)), may))).decode()
                    takes.append(studio.media(f"data:image/png;base64,{data}", name))
            except StopRun:
                raise
            except Exception as e:
                log(f"    failed: {e}; the beat keeps its picture")
                continue
            last = {**{k: t[k] for k in ("change", "area", "keep")}, "from": old, "takes": takes}
            edits.append(last)
        new = last["takes"][min(t["use"], len(last["takes"])) - 1]
        with studio.lock:
            if studio.p.get("coverImage") == old:
                studio.p["coverImage"] = new
        studio.update_scene(scene["id"], {"keyframeImage": new, "pictureEdits": edits, **clip_drops})
        done.append(beat)
    return done
