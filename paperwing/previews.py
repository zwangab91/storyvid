"""Small copies of each rendered film for the studio's Library cards (docs/STORAGE.md, "Previews").

A card plays its story's film when the pointer rests on it, as a YouTube thumbnail does. The film itself is 720p at
about 4.6 Mbit/s with a keyframe every 8 seconds: slow to start from storage and slow to seek. So, as YouTube does,
each rendered film gets

    preview.mp4                                   360p, about 0.7 Mbit/s, a keyframe every second, mono sound
    storyboard_<w>x<h>_c<cols>_s<step>_n<count>.jpg   one frame every <step> seconds, <cols> to a row, for the scrub bar

under renders/previews/<the film's sha256, first 16>/. They are named by the film's content, so they belong to no
version and are never replaced: a re-rendered film has another hash and gets its own. They live under renders/ (the
one prefix the service account may write besides new versions), are free to make again, and carry a long
Cache-Control so the browser keeps them.

    python -m paperwing.store previews films/<id> [...]     # make what is missing for each film's latest version
"""
from __future__ import annotations

import hashlib
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time

from .gcs import PreconditionFailed, StoreError

PREFIX = "renders/previews/"
PREVIEW = "preview.mp4"
TILE_W, TILE_H, COLS = 160, 90, 10
MAX_TILES = 300  # longer films take a frame every few seconds
CACHE = "private, max-age=86400, immutable"
STORYBOARD = re.compile(r"storyboard_(\d+)x(\d+)_c(\d+)_s(\d+(?:\.\d+)?)_n(\d+)\.jpg$")


def key(sha: str) -> str:
    return sha[:16]


def folder(sha: str) -> str:
    return f"{PREFIX}{key(sha)}/"


def _run(cmd: list[str]):
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if r.returncode:
        raise RuntimeError(f"{cmd[0]} failed ({r.returncode}): {r.stderr.strip()[-600:]}")


def duration(path: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         check=True, capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def make(src: str, out_dir: str) -> dict[str, str]:
    """-> {object name under the film's folder: local path} for its preview and storyboard."""
    os.makedirs(out_dir, exist_ok=True)
    preview = os.path.join(out_dir, PREVIEW)
    _run(["ffmpeg", "-v", "error", "-y", "-i", src,
          "-vf", "scale=-2:360", "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-maxrate", "900k",
          "-bufsize", "1800k", "-profile:v", "main", "-pix_fmt", "yuv420p",
          "-force_key_frames", "expr:gte(t,n_forced*1)", "-sc_threshold", "0",
          "-c:a", "aac", "-b:a", "64k", "-ac", "1", "-movflags", "+faststart", preview])
    d = duration(src)
    step = 1 if d <= MAX_TILES else math.ceil(d / MAX_TILES)
    frames = os.path.join(out_dir, "frames")
    os.makedirs(frames, exist_ok=True)
    fit = (f"scale={TILE_W}:{TILE_H}:force_original_aspect_ratio=decrease,"
           f"pad={TILE_W}:{TILE_H}:(ow-iw)/2:(oh-ih)/2")
    _run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", f"fps=1/{step},{fit}", "-q:v", "4",
          os.path.join(frames, "f%05d.jpg")])
    count = len([f for f in os.listdir(frames) if f.endswith(".jpg")])
    rows = max(1, math.ceil(count / COLS))
    name = f"storyboard_{TILE_W}x{TILE_H}_c{COLS}_s{step}_n{count}.jpg"
    sheet = os.path.join(out_dir, name)
    _run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", os.path.join(frames, "f%05d.jpg"),
          "-vf", f"tile={COLS}x{rows}", "-frames:v", "1", "-q:v", "5", sheet])
    shutil.rmtree(frames, ignore_errors=True)
    return {PREVIEW: preview, name: sheet}


def index(bucket) -> dict[str, dict]:
    """{film sha (first 16): {"preview": object, "storyboard": {object, w, h, cols, step, count}}} from one listing."""
    items, _ = bucket.list(PREFIX)
    out: dict[str, dict] = {}
    for it in items:
        rest = it["name"][len(PREFIX):]
        if "/" not in rest:
            continue
        k, name = rest.split("/", 1)
        e = out.setdefault(k, {})
        if name == PREVIEW:
            e["preview"] = it["name"]
        else:
            m = STORYBOARD.match(name)
            if m:
                w, h, cols, step, count = m.groups()
                e["storyboard"] = {"object": it["name"], "w": int(w), "h": int(h), "cols": int(cols),
                                   "step": float(step), "count": int(count)}
    return out


_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()


def cached_index(bucket, ttl: float = 60.0) -> dict[str, dict]:
    """index(), kept for a minute (the studio's Library asks for it on every listing)."""
    name = getattr(bucket, "name", "")
    with _lock:
        got = _cache.get(name)
        if got and time.monotonic() - got[0] < ttl:
            return got[1]
    idx = index(bucket)
    with _lock:
        _cache[name] = (time.monotonic(), idx)
    return idx


def for_entry(bucket, entry: dict | None, idx: dict[str, dict]) -> dict | None:
    """What a card needs for a film's render entry: signed links to its preview and storyboard, or None."""
    sha = (entry or {}).get("sha256")
    got = idx.get(key(sha)) if sha else None
    if not got or not got.get("preview"):
        return None
    out = {"url": bucket.signed_url(got["preview"])}
    sb = got.get("storyboard")
    if sb:
        out["storyboard"] = {**{k: v for k, v in sb.items() if k != "object"}, "url": bucket.signed_url(sb["object"])}
    return out


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure(st, area: str, film: str, version: int | None = None, log=print) -> tuple[int, list[str]]:
    """Make the preview and storyboard of each rendered MP4 of a film's version that has none. Each is made from the
    render as the version recorded it (its generation, checked against its sha256): one a later render replaced is
    not made, and is listed with the failures.
    -> (how many made, the renders that could not be made: each is tried, whatever happened to the others)"""
    rec = st.record(area, film, version)
    if not rec:
        log(f"[previews] {area}/{film}: no versions")
        return 0, []
    have = index(st.b)
    made, failed = 0, []
    for name, e in sorted((rec.get("renders") or {}).items()):
        if not name.lower().endswith(".mp4") or not e.get("sha256") or not e.get("object"):
            continue
        got = have.get(key(e["sha256"])) or {}
        if got.get("preview") and got.get("storyboard"):
            log(f"[previews] {area}/{film}: {name} has them ({folder(e['sha256'])})")
            continue
        try:
            with tempfile.TemporaryDirectory(prefix="previews-") as d:
                src = os.path.join(d, "film.mp4")
                # the render as this version recorded it: a later render may have replaced the object since, and its
                # copy must not be filed under this content's name (preview names are create-only, kept for good)
                st.b.download(e["object"], src, e.get("generation") or None)
                if _sha256(src) != e["sha256"]:
                    raise ValueError(f"{e['object']} no longer holds this version's render (its sha256 differs)")
                files = make(src, os.path.join(d, "out"))
                for obj_name, path in files.items():
                    if obj_name == PREVIEW and got.get("preview") or obj_name != PREVIEW and got.get("storyboard"):
                        continue
                    try:
                        st.b.upload(folder(e["sha256"]) + obj_name, path=path, cache_control=CACHE)
                    except PreconditionFailed:
                        pass  # another run made it first
                size = os.path.getsize(files[PREVIEW])
        except (OSError, RuntimeError, ValueError, StoreError) as err:
            log(f"[previews] {area}/{film}: {name}: not made: {err}")
            failed.append(name)
            continue
        log(f"[previews] {area}/{film}: {name} -> {folder(e['sha256'])} (preview {size / 1e6:.1f} MB, "
            f"film {(e.get('bytes') or 0) / 1e6:.1f} MB)")
        made += 1
    with _lock:
        _cache.pop(getattr(st.b, "name", ""), None)
    return made, failed


__all__ = ["CACHE", "PREFIX", "cached_index", "ensure", "for_entry", "index", "make"]
