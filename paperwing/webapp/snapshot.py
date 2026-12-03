"""A static, read-only build of the studio app: no server, works from file:// and as a hosted page.

    python -m paperwing studio --snapshot OUT_DIR --projects DIR [DIR ...] [--fit-mb 30] [--video-kbps N]

OUT_DIR gets index.html, static/, data.js (every project's project.json, derived status, spend and manifests as
window.__STUDIO_SNAPSHOT__) and the media each project references, under p/<folder>/ with the same relative paths, plus
Paperwing's bundled pilot art under pilot/. Clip frames at 0/35/65/97 % are drawn once into p/<folder>/_frames/.

Media is reused as it is (hard-linked when OUT_DIR is on the same disk, else copied): MP4 films and clips, JPEG images,
WAV/MP3 audio. WebM films are left out (the MP4 has the same picture). A video larger than --fit-mb is re-encoded
(H.264, AAC) to fit, since hosted pages cap a file's size; --video-kbps re-encodes every clip and film for a lighter
build. Images in another format are converted to JPEG. Re-encodes are cached in ~/.cache/paperwing/studio-snapshot.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time

from . import jobs as J
from .model import PILOT_ASSETS, PILOT_PREFIX, Folder, derive, discover, summary
from .server import FRAME_PCTS, STATIC, _branch, _duration, extract_frame, manifests_for

CACHE = os.path.join(os.path.expanduser("~"), ".cache", "paperwing", "studio-snapshot")
IMAGE_EXT = {".jpg", ".jpeg"}
VIDEO_EXT = {".mp4", ".webm", ".mov", ".m4v"}
CONVERT_IMAGE_EXT = {".png", ".webp", ".gif", ".bmp"}


def _place(src: str, dst: str):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        os.remove(dst)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def _cache_key(src: str, *extra) -> str:
    st = os.stat(src)
    return hashlib.sha1("|".join(map(str, (os.path.abspath(src), st.st_mtime, st.st_size) + extra)).encode()).hexdigest()[:20]


def _encode(src: str, dst: str, kbps: int) -> bool:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".tmp.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-map", "0:v:0", "-map", "0:a:0?",
           "-c:v", "libx264", "-preset", "medium", "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.4)}k",
           "-bufsize", f"{kbps * 2}k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
           tmp]
    r = subprocess.run(cmd, capture_output=True, timeout=3600)
    if r.returncode != 0 or not os.path.isfile(tmp):
        if os.path.exists(tmp):
            os.remove(tmp)
        return False
    os.replace(tmp, dst)
    return True


def _video(src: str, dst: str, fit_mb: float, video_kbps: int, log) -> str:
    """Place a video at dst (always .mp4). -> how it was placed."""
    size = os.path.getsize(src)
    is_mp4 = src.lower().endswith(".mp4")
    limit = fit_mb * 1024 * 1024 if fit_mb and fit_mb > 0 else None
    if is_mp4 and not video_kbps and (limit is None or size <= limit):
        _place(src, dst)
        return "kept"
    dur = _duration(src) or 0
    if video_kbps:
        kbps = int(video_kbps)
    elif limit and dur:
        kbps = int((limit * 0.92 * 8 / dur - 128_000) / 1000)
    else:
        kbps = 2500
    kbps = max(250, kbps)
    for attempt in range(3):
        cached = os.path.join(CACHE, _cache_key(src, kbps) + ".mp4")
        if not os.path.isfile(cached):
            log(f"[snapshot] re-encoding {os.path.basename(src)} ({size / 1048576:.1f} MB) at {kbps} kb/s")
            if not _encode(src, cached, kbps):
                raise RuntimeError(f"ffmpeg could not re-encode {src}")
        if limit is None or os.path.getsize(cached) <= limit or attempt == 2:
            _place(cached, dst)
            return f"re-encoded at {kbps} kb/s"
        kbps = int(kbps * 0.85)
    return "re-encoded"


def _image(src: str, dst: str) -> None:
    """Place an image as JPEG."""
    if os.path.splitext(src)[1].lower() in IMAGE_EXT:
        _place(src, dst)
        return
    cached = os.path.join(CACHE, _cache_key(src, "jpg") + ".jpg")
    if not os.path.isfile(cached):
        os.makedirs(CACHE, exist_ok=True)
        try:
            from PIL import Image
            with Image.open(src) as im:
                im.convert("RGB").save(cached + ".tmp.jpg", "JPEG", quality=88, optimize=True)
            os.replace(cached + ".tmp.jpg", cached)
        except Exception:
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-q:v", "3", cached], capture_output=True)
            if r.returncode != 0:
                raise RuntimeError(f"could not convert {src} to JPEG")
    _place(cached, dst)


def _refs(p: dict) -> list[str]:
    """Every media reference in a project."""
    refs = [p.get("referenceSheetImage"), p.get("coverImage"), p.get("musicAudio")]
    refs += list((p.get("masterNarrationTracks") or {}).values())
    for c in p.get("characters") or []:
        refs.append(c.get("referenceSheetImage"))
    for s in p.get("scenes") or []:
        refs += [s.get("narrationAudio"), s.get("keyframeImage"), s.get("videoClipUrl")]
    for cue in (p.get("musicCues") or {}).values():
        refs.append((cue or {}).get("audio"))
    out = []
    for r in refs:
        if isinstance(r, str) and r and not r.startswith("data:") and r not in out:
            out.append(r)
    return out


def _safe_rel(rel: str) -> str:
    parts = [re.sub(r"[^A-Za-z0-9_.\-]+", "_", x) for x in rel.replace("\\", "/").split("/") if x not in ("", ".", "..")]
    return "/".join(parts) or "file"


def build(dirs: list[str], out_dir: str, fit_mb: float = 30.0, video_kbps: int = 0, log=print) -> dict:
    folders = discover(dirs)
    if not folders:
        raise SystemExit(f"no project folders (folders holding project.json) under {', '.join(dirs)}")
    out_dir = os.path.abspath(out_dir)
    if os.path.isdir(out_dir) and os.listdir(out_dir) and not os.path.isfile(os.path.join(out_dir, "data.js")):
        raise SystemExit(f"{out_dir} is not empty and is not an earlier snapshot; choose another folder")
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.time()

    # the app itself
    os.makedirs(os.path.join(out_dir, "static"), exist_ok=True)
    for name in ("app.css", "app.js"):
        shutil.copy2(os.path.join(STATIC, name), os.path.join(out_dir, "static", name))
    with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as f:
        html = f.read()
    html = html.replace("<!--snapshot-data-->", '<script src="data.js"></script>')
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)

    data = {"builtAt": int(time.time() * 1000), "projects": {}, "media": {}, "pilot": {}, "frames": {}, "estimates": {}}
    summaries = []
    pilots_done: set[str] = set()
    for key, folder in folders.items():
        p = folder.load()
        d = derive(folder, p)
        media: dict[str, str] = {}
        base = f"p/{key}"
        for rel in _refs(p):
            src = folder.file(rel)
            if not src:
                continue
            ext = os.path.splitext(src)[1].lower()
            if rel.startswith(PILOT_PREFIX):
                name = os.path.splitext(os.path.basename(src))[0] + ".jpg"
                out_rel = f"pilot/{_safe_rel(name)}"
                if out_rel not in pilots_done:
                    _image(src, os.path.join(out_dir, out_rel))
                    pilots_done.add(out_rel)
                data["pilot"][os.path.basename(rel.split("?")[0])] = out_rel
                continue
            out_rel = f"{base}/{_safe_rel(rel)}"
            if ext in VIDEO_EXT:
                out_rel = os.path.splitext(out_rel)[0] + ".mp4"
                how = _video(src, os.path.join(out_dir, out_rel), fit_mb, video_kbps, log)
                if how != "kept":
                    log(f"[snapshot] {key}/{rel}: {how}")
            elif ext in CONVERT_IMAGE_EXT:
                out_rel = os.path.splitext(out_rel)[0] + ".jpg"
                _image(src, os.path.join(out_dir, out_rel))
            else:
                _place(src, os.path.join(out_dir, out_rel))
            media[rel] = out_rel
        # films: the MP4s next to project.json (WebM left out)
        films = []
        for film in d["films"]:
            if film["format"] != "mp4":
                continue
            src = os.path.join(folder.path, film["file"])
            out_rel = f"{base}/{_safe_rel(film['file'])}"
            how = _video(src, os.path.join(out_dir, out_rel), fit_mb, video_kbps, log)
            log(f"[snapshot] {key}: film {film['file']} {how}")
            media[film["file"]] = out_rel
            films.append({**film, "bytes": os.path.getsize(os.path.join(out_dir, out_rel)),
                          "sourceBytes": film["bytes"]})
        d["films"] = films
        # clip frames, drawn once
        frames: dict[str, dict] = {}
        for s in p.get("scenes") or []:
            rel = s.get("videoClipUrl")
            src = folder.file(rel)
            if not src:
                continue
            frames[rel] = {}
            for pct in FRAME_PCTS:
                out_rel = f"{base}/_frames/{_safe_rel(str(s.get('id')))}_{pct}.jpg"
                cached = os.path.join(CACHE, "frames", _cache_key(src, pct) + ".jpg")
                if os.path.isfile(cached) or extract_frame(src, pct, cached):
                    _place(cached, os.path.join(out_dir, out_rel))
                    frames[rel][pct] = out_rel
        data["media"][key] = media
        data["frames"][key] = frames
        data["estimates"][key] = {m: J.estimate_run(p, d, list(J.STAGE_ORDER), m) for m in J.MODES}
        data["projects"][key] = {"key": key, "project": p, "derived": d, "manifests": manifests_for(key),
                                 "hasKey": False, "readOnly": True, "job": None}
        summaries.append(summary(folder))
        log(f"[snapshot] {key}: {len(media)} media files, {sum(len(v) for v in frames.values())} frames")

    data["state"] = {"mode": "snapshot", "readOnly": True, "hasKey": False, "projects": summaries,
                     "moods": list(J.MOODS), "branch": _branch()}
    with open(os.path.join(out_dir, "data.js"), "w", encoding="utf-8") as f:
        f.write("window.__STUDIO_SNAPSHOT__ = ")
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    total, count, largest = 0, 0, (0, "")
    for root, _, names in os.walk(out_dir):
        for n in names:
            full = os.path.join(root, n)
            sz = os.path.getsize(full)
            total += sz
            count += 1
            if sz > largest[0]:
                largest = (sz, os.path.relpath(full, out_dir))
    log(f"[snapshot] {out_dir}: {count} files, {total / 1048576:.1f} MB; largest {largest[1]} "
        f"({largest[0] / 1048576:.1f} MB); {time.time() - t0:.0f} s")
    return {"dir": out_dir, "files": count, "bytes": total, "largest": largest[1], "largest_bytes": largest[0]}


__all__ = ["build"]
