"""Films in the bucket (docs/STORAGE.md): versions, pull and push, the run-time watcher, promotion and restore.

Layout
    films/<id>/versions/000001.json        every save of an official film, written once and never changed
    films/<id>/media/<stem>.<hash8><ext>   its paid files, named by content: never overwritten, kept forever
    experiments/<id>/...                   the same for pipeline iterations (their own area in the studio)
    renders/films/<id>/<name>              the latest rendered film (free to rebuild, so only the latest is kept);
                                           renders/experiments/ are deleted after 30 days by the bucket's one rule.
                                           A promotion or copy never writes over a film's render: it puts its own
                                           beside it, as <stem>.<hash8><ext>, if the name is taken
    renders/drafts/films/<id>.json         the studio's working draft of a film: its unsaved changes (paperwing_ui.py)
    renders/checkpoints/<area>/<id>.json   a running run's progress, until its end saves the run as one version
    archive/<name>/<path>                  files kept as a record that the public repository may not hold (a
                                           calibration's clips), each written once with its sha256; not on the site

A version is a deliberate checkpoint: a run's end, Save Version in the studio, a restore, a promotion. What happens in
between is kept in one working copy per film (a draft, a checkpoint), replaced as it changes. Working copies live under
renders/ because that is the one prefix the bucket's service account may overwrite (scripts/setup_storage.sh); the
bucket's 30-day soft delete keeps every replaced copy for a month.

A version record is one JSON object:
    {"format": 1, "area", "film", "version", "parent": {"area", "film", "version"} | null,
     "saved", "by", "what", "commit", "link", "note", "verdict", "verdictBy", "restoredFrom", "basedOn", "label",
     "session",
     "records": {"project.json": text, "spend.json": text, "studio.json": text, "review.json": text},
     "files":   {"media/x.mp4": {"object", "bytes", "sha256", "mtime", "generation"}},
     "renders": {"<slug>.mp4": {... the same}}}
and carries a short summary as object metadata, so a film's History is one listing.

The local folder is the port's project folder as it is today (project.json, spend.json, studio.json, media/, the
rendered films): pull writes a version into one, push saves one as the next version. project.json keeps Paperwing's own
references (media/<stem><ext>); the version's file map says which object holds each. A version is written with
ifGenerationMatch=0, so two saves cannot both become version N: a studio edit that finds its number taken fails
(Conflict) and asks for a reload; a run's own save goes on top of whatever is latest.

Nothing is deleted. A file that disappears from the folder keeps its entry (Paperwing never deletes media; a cleared
reference is a project.json change). Restore saves an old version again as the newest, keeping the latest spend
ledger and edit log (money spent stays spent) and the latest renders.

While a run goes, `Store.watch` uploads each paid file as it lands and keeps the run's checkpoint (paperwing/job.py
runs it beside the pipeline); the run's final `push` saves one version and closes the checkpoint. If a run dies before its final push, `resume` writes the checkpoint into
the next run's folder, so nothing paid is paid for again; if a version was saved after it meanwhile (the studio), the
checkpoint is carried onto that version first (carry_checkpoint).

CLI (python -m paperwing.store):
    films [--area experiments]                     list films with their latest version
    exists films/<id>                              print its latest version number (exit 1: none)
    history films/<id>                             every version: time, who, what, cost
    pull films/<id>[@N] <dir> [--renders]          write a version into a folder (--no-media: records only)
    push <dir> films/<id> [--by ..] [--what ..]    save a folder as the next version (if anything changed)
    resume films/<id> <dir>                        write a run's unfinished checkpoint into a folder (exit 1: none)
    verify films/<id> <dir> [--download]           compare a version with a folder, byte for byte
    promote experiments/<id>[@N] films/<id>        make an experiment the next version of a film
    copy films/<id>[@N] experiments/<new>          start a new film or experiment from a version (refused if taken)
    restore films/<id>@N                           make an old version current again (as a new version)
    take experiments/<id> 9@1 13@2                 put back clips beats had in earlier versions (beat 9's of v1,
                                                   beat 13's of v2) as the next version, as the Library's Restore
    mark experiments/<id> --verdict pass --note .. record an experiment's verdict and note
    previews films/<id> [...]                      make the Library cards' small preview copies (paperwing/previews.py)
    archive <dir> <name>                           keep a folder's files as archive/<name>/ (each written once; one
                                                   already there with other bytes is refused)
    unarchive <name> <dir>                         write an archive into a folder, checking every file's sha256

    --studio <url> (or PAPERWING_STUDIO) reads through the hosted studio instead of the bucket, for a machine with no
    Google Cloud identity (a Claude Code session): films, history, exists, pull and verify only. The studio needs
    STUDIO_READ_TOKEN set; send it as PAPERWING_STUDIO_TOKEN, or let a proxy add the Authorization header.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid

from .gcs import LINK_EXPIRES, Bucket, NotFound, PreconditionFailed, StoreError, open_bucket

AREAS = ("films", "experiments")
# review.json, rejudge.json and pairs.json: paperwing/review.py (the last two only in an experiment that measured the
# clip judge: PAPERWING_REVIEW=again or pairs)
RECORDS = ("project.json", "spend.json", "studio.json", "review.json", "rejudge.json", "pairs.json")
FORMAT = 1
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,100}$")
WORKERS = 6
META_TEXT = 300  # characters of "what" and "note" kept in the version's object metadata
DRAFTS = "renders/drafts"  # working copies: the bucket's service account may replace objects under renders/ only
CHECKPOINTS = "renders/checkpoints"
# files kept as a record that the (public) repository may not hold, e.g. a calibration's clips: written once, never
# replaced, never shown on the site (Store.archive)
ARCHIVE = "archive"
ARCHIVE_RE = re.compile(r"[a-z0-9][a-z0-9_.-]*(/[a-z0-9][a-z0-9_.-]*)*")
# a content-named file never changes, so a browser may keep it for as long as one signed link to it lives (gcs.py:
# LINK_EXPIRES); without it Cloud Storage serves private objects as "private, max-age=0" and every view asks again
MEDIA_CACHE = f"private, max-age={LINK_EXPIRES}, immutable"


class Conflict(StoreError):
    def __init__(self, message: str):
        super().__init__(409, message)


class Locked(StoreError):
    """A save the store's guard refused (the studio's Golden Master lock; 503: the lock could not be read)."""

    def __init__(self, message: str, status: int = 409):
        super().__init__(status, message)


def same_content(a: dict, b: dict) -> bool:
    """Two version records hold the same film: the same records (project.json, spend.json, ...) and the same files by
    content, wherever they are stored (a promotion copies them into the film's own folder)."""
    def files(r):
        return {k: e.get("sha256") for k, e in (r.get("files") or {}).items()}
    return bool(a) and bool(b) and dict(a.get("records") or {}) == dict(b.get("records") or {}) and files(a) == files(b)


# ---------------------------------------------------------------------------------------------- names
def check_id(area: str, film: str):
    if area not in AREAS:
        raise StoreError(400, f"area must be one of {', '.join(AREAS)}, not {area!r}")
    if not isinstance(film, str) or not ID.match(film) or ".." in film:
        raise StoreError(400, f"not a film id: {film!r} (letters, digits, _ . -)")


def parse_ref(text: str, default_area: str = "films") -> tuple[str, str, int | None]:
    """'films/pw_kuafu_r3@4' -> ('films', 'pw_kuafu_r3', 4); 'pw_kuafu_r3' -> (default_area, 'pw_kuafu_r3', None)."""
    ref, _, v = text.strip().partition("@")
    area, sep, film = ref.partition("/")
    if not sep:
        area, film = default_area, ref
    if v and not v.isdigit():
        raise StoreError(400, f"not a version number: {v!r}")
    check_id(area, film)
    return area, film, int(v) if v else None


def _review_of(rec: dict) -> dict | None:
    """The version's automatic review (review.json, paperwing/review.py), if it is about the clips the version holds:
    a review whose clips have since been made again says nothing about the film, and is left out."""
    recs = rec.get("records") or {}
    try:
        review, project = json.loads(recs.get("review.json") or "null"), json.loads(recs.get("project.json") or "null")
    except ValueError:
        return None
    if not isinstance(review, dict) or not isinstance(project, dict):
        return None
    clips = {s.get("index"): s.get("videoClipUrl") for s in project.get("scenes") or []}
    shas = {rel: e.get("sha256") for rel, e in (rec.get("files") or {}).items() if isinstance(e, dict)}
    for b in review.get("beats") or []:  # the same clip: the same file and, a retake keeping the name, the same content
        if clips.get(b.get("index")) != b.get("clip") or (b.get("clipSha") and shas.get(b.get("clip"))
                                                          and shas[b["clip"]] != b["clipSha"]):
            return None
    return review


def check_of(rec: dict) -> str:
    """The automatic review's one-line summary, for the versions page ("" when there is none, or it is stale)."""
    review = _review_of(rec)
    return str(review.get("summary") or "")[:META_TEXT] if review else ""


def scores_of(rec: dict) -> str:
    """Its scores per evaluation dimension, compact: "identity=4,correctness=2,..." ("" as check_of)."""
    review = _review_of(rec)
    return str(review.get("scores") or "")[:META_TEXT] if review else ""


JUDGE_DIMS = ("identity", "coherence", "style", "engaging", "aesthetics", "music", "narration", "match")


def judge_of(rec: dict) -> str:
    """The film judge's eight 1-5 scores (paperwing/review.py, film.judge), compact: "identity=4,coherence=3,..."; the
    long-film bar is 4 or more on all eight. "" as check_of: no review, or one about clips the version no longer holds."""
    review = _review_of(rec)
    sc = (((review or {}).get("film") or {}).get("judge") or {}).get("scores") or {}
    out = []
    for k in JUDGE_DIMS:
        v = sc.get(k)
        v = v.get("score") if isinstance(v, dict) else v
        if isinstance(v, (int, float)) and 1 <= v <= 5:
            out.append(f"{k}={int(v)}")
    return ",".join(out) if len(out) == len(JUDGE_DIMS) else ""


def ref_text(area: str, film: str, version: int | None = None) -> str:
    return f"{area}/{film}" + (f"@{version}" if version else "")


def skipped(rel: str) -> bool:
    """Scratch that is never saved: hidden files, temp and backup files, partial downloads, caches."""
    parts = rel.split("/")
    name = parts[-1]
    return (any(p.startswith(".") or p in ("__pycache__", "node_modules") for p in parts)
            or name.endswith((".tmp", ".bak", ".part", ".pyc", ".lock")) or ".part-" in name or ".tmp." in name)


def kind_of(rel: str) -> str:
    """record (top-level JSON the version holds as text), render (any other top-level file), file (in a folder)."""
    if "/" not in rel:
        return "record" if rel in RECORDS else "render"
    return "file"


def safe_rel(rel: str) -> str:
    norm = os.path.normpath(rel).replace(os.sep, "/")
    if not rel or norm.startswith(("../", "/")) or norm == ".." or os.path.isabs(rel) or norm != rel:
        raise StoreError(400, f"unsafe file name in a version: {rel!r}")
    return rel


def content_object(prefix: str, rel: str, sha: str) -> str:
    """media/beat-03-clip.mp4 + sha -> <prefix>/media/beat-03-clip.1a2b3c4d.mp4"""
    d, name = rel.rsplit("/", 1) if "/" in rel else ("", rel)
    stem, ext = os.path.splitext(name)
    return f"{prefix}/{d + '/' if d else ''}{stem}.{sha[:8]}{ext}"


def render_object(area: str, film: str, rel: str) -> str:
    return f"renders/{area}/{film}/{rel}"


def local_files(root: str) -> dict[str, tuple[int, float]]:
    """rel -> (bytes, mtime) for every file in the folder that is saved (see `skipped`)."""
    out = {}
    if not os.path.isdir(root):
        return out
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in ("__pycache__", "node_modules"))
        for name in files:
            full = os.path.join(d, name)
            if os.path.islink(full):
                continue
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if skipped(rel):
                continue
            try:
                st = os.stat(full)
            except OSError:
                continue
            out[rel] = (st.st_size, st.st_mtime)
    return out


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _copy(rec: dict) -> dict:
    return json.loads(json.dumps(rec))


def _json_ok(text: str) -> bool:
    try:
        json.loads(text)
        return True
    except ValueError:
        return False


def usd_of(rec: dict | None) -> float:
    try:
        return float(json.loads((rec or {}).get("records", {}).get("spend.json") or "{}").get("total_usd") or 0.0)
    except (ValueError, AttributeError):
        return 0.0


def beats_of(rec: dict | None) -> tuple[int, int]:
    try:
        p = json.loads((rec or {}).get("records", {}).get("project.json") or "{}")
    except ValueError:
        return 0, 0
    scenes = p.get("scenes") or []
    return len(scenes), sum(1 for s in scenes if isinstance(s, dict) and s.get("videoClipUrl"))


def _same_record(name: str, a: str | None, b: str | None) -> bool:
    """Equal texts, or two project.json that differ only in updatedAt (every run's start re-saves the project)."""
    if a == b:
        return True
    if name != "project.json" or a is None or b is None:
        return False
    try:
        pa, pb = json.loads(a), json.loads(b)
    except ValueError:
        return False
    if isinstance(pa, dict) and isinstance(pb, dict):
        pa.pop("updatedAt", None)
        pb.pop("updatedAt", None)
    return pa == pb


def diff(old: dict | None, new: dict) -> dict:
    """What changed between two records: {"records": [...], "files": [...], "renders": [...]}."""
    old = old or {}
    out = {}
    for key in ("records", "files", "renders"):
        a, b = old.get(key) or {}, new.get(key) or {}
        if key == "records":
            out[key] = sorted(k for k in b if not _same_record(k, a.get(k), b[k]))
        else:
            out[key] = sorted(k for k in b if (a.get(k) or {}).get("sha256") != b[k].get("sha256"))
    return out


# ---- what a version holds, in words (its "what": History, the versions page, `store history`)
FIELD_NAMES = {
    # a scene's
    "narrationText": "words", "translationText": "translation", "visualPrompt": "picture prompt",
    "motionPrompt": "motion prompt", "keyframeImage": "keyframe", "keyframeStatus": "keyframe",
    "keyframeError": "keyframe", "videoClipUrl": "clip", "videoStatus": "clip", "videoError": "clip",
    "videoDurationSec": "clip", "narrationAudio": "voice", "narrationStatus": "voice", "narrationError": "voice",
    "narrationDurationSec": "voice", "durationSec": "length", "pronunciationGuide": "pronunciation",
    "recordedNarrationText": "voice", "recordedPronunciationGuide": "voice", "oneTakeTrackId": "voice",
    "oneTakeStartSec": "voice", "oneTakeEndSec": "voice", "pauseAfterSec": "pause", "motionMode": "motion",
    "characterIds": "cast in the scene", "useCharacterReference": "cast in the scene",
    # the film's
    "styleProfile": "style", "characters": "cast", "sourceText": "story", "musicCues": "music", "musicAudio": "music",
    "musicPrompt": "music", "musicStatus": "music", "musicError": "music", "nativeTitle": "title",
    "referenceSheetImage": "style sheet", "referenceSheetStatus": "style sheet", "referenceSheetError": "style sheet",
    "coverImage": "cover", "audioLocales": "languages", "audioLocale": "language", "masterNarrationTracks": "narration",
    "narrationVoice": "voice", "archiveRef": "Drive folder",
}


def field_name(key) -> str:
    """A project field as people say it: FIELD_NAMES, else its camelCase split into words ("castLocked" -> "cast
    locked"); the edit log's "clear:clip" and "styleProfile.palette" read "clip cleared" and "style palette"."""
    k = str(key)
    if k in FIELD_NAMES:
        return FIELD_NAMES[k]
    if ":" in k:
        act, what = k.split(":", 1)
        w = field_name(what)
        return {"clear": f"{w} cleared", "take": f"earlier {w} put back"}.get(act, f"{field_name(act)} {w}")
    if "." in k:
        return " ".join(dict.fromkeys(field_name(x) for x in k.split(".") if x))
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", k).replace("_", " ").lower().split()
    if len(words) > 1 and words[-1] in ("url", "sec", "id", "ids"):
        words = words[:-1]
    return " ".join(words) or k


def describe_project(old: dict, new: dict) -> str:
    """What changed in a project, in a few words ("scene 3: words, motion prompt; style"), or "" if nothing did."""
    skip = {"updatedAt"}
    parts = []
    os_, ns = old.get("scenes") or [], new.get("scenes") or []
    if len(os_) != len(ns):
        parts.append(f"scenes {len(os_)} → {len(ns)}")
    for i, (a, b) in enumerate(zip(os_, ns), 1):
        if a == b or not isinstance(a, dict) or not isinstance(b, dict):
            continue
        keys = sorted({k for k in set(a) | set(b) if a.get(k) != b.get(k)})
        words = list(dict.fromkeys(field_name(k) for k in keys))
        parts.append(f"scene {i}: " + ", ".join(words[:4]) + (" …" if len(words) > 4 else ""))
    top = sorted(k for k in set(old) | set(new) if k not in skip | {"scenes"} and old.get(k) != new.get(k))
    tops = list(dict.fromkeys(field_name(k) for k in top))
    if tops:
        parts.append(", ".join(tops[:5]) + (" …" if len(tops) > 5 else ""))
    text = "; ".join(parts[:4]) + ("; …" if len(parts) > 4 else "")
    return text[:META_TEXT]


# what each kind of paid file is called, in the order a note lists them: singular -> plural
MEDIA_KINDS = {"clip": "clips", "keyframe": "keyframes", "voice": "voices", "narration take": "narration takes",
               "cast sheet": "cast sheets", "style sheet": "style sheets", "cover": "covers", "music cue": "music cues",
               "music track": "music tracks", "new file": "new files"}


def media_kinds(p: dict) -> dict[str, str]:
    """{media reference in project.json: what it is ("clip", "keyframe", ...)}."""
    out: dict[str, str] = {}

    def put(v, kind):
        if isinstance(v, str) and v and not v.startswith(("data:", "http:", "https:")):
            out.setdefault(v, kind)

    def scenes(xs):
        for s in xs if isinstance(xs, list) else []:
            if isinstance(s, dict):
                put(s.get("videoClipUrl"), "clip")
                put(s.get("keyframeImage"), "keyframe")
                put(s.get("narrationAudio"), "voice")
    scenes(p.get("scenes"))
    for c in p.get("characters") or []:
        if isinstance(c, dict):
            put(c.get("referenceSheetImage"), "cast sheet")
    cues = p.get("musicCues")
    for c in cues.values() if isinstance(cues, dict) else []:
        if isinstance(c, dict):
            put(c.get("audio"), "music cue")
    put(p.get("musicAudio"), "music track")
    put(p.get("referenceSheetImage"), "style sheet")
    put(p.get("coverImage"), "cover")
    tracks = p.get("masterNarrationTracks")
    for t in tracks.values() if isinstance(tracks, dict) else tracks if isinstance(tracks, list) else []:
        if isinstance(t, dict):
            put(t.get("audio"), "narration take")
    locales = p.get("audioLocales")
    for loc in locales.values() if isinstance(locales, dict) else []:
        if isinstance(loc, dict):
            scenes(loc.get("scenes"))
    return out


def made(rels, p: dict) -> str:
    """The new files of a version by what they are: "3 clips, 1 music cue, 2 new files"."""
    kinds = media_kinds(p)
    n: dict[str, int] = {}
    for rel in rels:
        k = kinds.get(rel, "new file")
        n[k] = n.get(k, 0) + 1
    return ", ".join(f"{n[k]} {k if n[k] == 1 else plural}" for k, plural in MEDIA_KINDS.items() if n.get(k))


def plain_error(text) -> str:
    """A model's error message in a few words ("refused by the safety filter")."""
    t = str(text or "").strip()
    low = t.lower()
    if any(w in low for w in ("prohibited use", "filtered out", "safety", "blocked", "responsible ai", "raimedia",
                              "rai_", "violat")):
        return "refused by the safety filter"
    if "exceeds maximum duration" in low:
        return "the clip was too long for the model"
    if "429" in low or "resource_exhausted" in low or "quota" in low or "rate limit" in low:
        return "too many requests (rate limited)"
    if "keyframe illustration failed" in low:
        return "no keyframe to start from"
    if "without returning a video" in low:
        return "no video came back"
    if "timed out" in low or "timeout" in low or "deadline exceeded" in low:
        return "timed out"
    if any(w in low for w in ("503", "500 ", "unavailable", "internal error", "connection")):
        return "the model's service failed"
    t = re.sub(r"^\d{3}\s*:\s*", "", t)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t).split(". ")[0].strip().rstrip(".")
    return t if len(t) <= 80 else t[:79].rstrip() + "…"


def failures(p: dict, before: dict | None = None) -> list[str]:
    """What failed in a project, as the run left it ("scene 3 clip failed: refused by the safety filter"): every
    error the pipeline recorded in project.json that `before` (the version the run started from) did not have."""
    before = before or {}
    out = []

    def check(now, was, key: str, what: str):
        err = now.get(key) if isinstance(now, dict) else None
        if err and err != (was.get(key) if isinstance(was, dict) else None):
            out.append(f"{what} failed: {plain_error(err)}")
    old_scenes = {s.get("id"): s for s in before.get("scenes") or [] if isinstance(s, dict)}
    for i, s in enumerate(p.get("scenes") or [], 1):
        if isinstance(s, dict):
            was = old_scenes.get(s.get("id")) or {}
            for key, what in (("narrationError", "voice"), ("keyframeError", "keyframe"), ("videoError", "clip")):
                check(s, was, key, f"scene {i} {what}")
    old_chars = {c.get("id"): c for c in before.get("characters") or [] if isinstance(c, dict)}
    for c in p.get("characters") or []:
        if isinstance(c, dict):
            check(c, old_chars.get(c.get("id")) or {}, "referenceSheetError", f"{c.get('name') or 'a'} cast sheet")
    check(p, before, "referenceSheetError", "the style sheet")
    check(p, before, "musicError", "the music")
    cues, old_cues = p.get("musicCues"), before.get("musicCues")
    for mood, c in cues.items() if isinstance(cues, dict) else []:
        check(c, old_cues.get(mood) if isinstance(old_cues, dict) else {}, "error", f"the {mood} music cue")
    return out


def _project(rec: dict | None) -> dict:
    try:
        p = json.loads(((rec or {}).get("records") or {}).get("project.json") or "{}")
    except ValueError:
        return {}
    return p if isinstance(p, dict) else {}


def describe(old: dict | None, new: dict) -> str:
    """A run's (or a push's) version in words: what it made, rendered and spent, what changed in the project, and what
    failed: "3 clips, 1 music cue; rendered kuafu.mp4; $2.40 spent; scene 3 clip failed: refused by the safety
    filter"."""
    ch = diff(old, new)
    p, before = _project(new), _project(old)
    parts = []
    if ch["files"]:
        parts.append(made(ch["files"], p))
    if ch["renders"]:
        parts.append("rendered " + ", ".join(ch["renders"]))
    spent = usd_of(new) - usd_of(old)
    if spent > 0.00005:
        parts.append(f"${spent:.2f} spent")
    if "project.json" in ch["records"] and not ch["files"]:
        parts.append(describe_project(before, p) or "project updated")
    if "studio.json" in ch["records"]:
        parts.append("edit log")
    if "review.json" in ch["records"]:
        parts.append("automatic check")
    if "rejudge.json" in ch["records"]:
        parts.append("clip judge asked again")
    if "pairs.json" in ch["records"]:
        parts.append("clips judged side by side")
    failed = failures(p, before)
    if failed:
        parts.append("; ".join(failed[:3]) + (f"; {len(failed) - 3} more failed" if len(failed) > 3 else ""))
    return "; ".join(parts) or "no changes"


_MISSING = object()


def _ids(xs) -> list | None:
    """The ids of a list of objects that each have a distinct one (scenes, characters), else None."""
    if not isinstance(xs, list) or not all(isinstance(x, dict) and isinstance(x.get("id"), (str, int)) for x in xs):
        return None
    ids = [x["id"] for x in xs]
    return ids if len(set(ids)) == len(ids) else None


def link_only(rec: dict | None) -> dict | None:
    """A version as the start of an experiment that starts from scratch (a workflow `from` of new:<area>/<id>[@N]):
    the link to it without its files, so the experiment's first save records where it branched from (its Versions
    page draws it there) while holding only what its own run made."""
    if rec is None:
        return None
    return {"area": rec["area"], "film": rec["film"], "version": rec["version"], "records": {}, "files": {},
            "renders": {}, "fresh": True}


def merge3(base, latest, mine):
    """Three-way merge of JSON values: what `mine` changed since `base` goes on top of `latest`, wherever `latest`
    did not change the same thing; where both did, `latest` wins. Objects merge key by key, and lists of objects with
    ids (scenes, characters) item by item while neither side added, removed or reordered them."""
    if mine == base:
        return latest
    if latest == base or latest == mine:
        return mine
    if isinstance(base, dict) and isinstance(latest, dict) and isinstance(mine, dict):
        out = {}
        for k in list(latest) + [k for k in mine if k not in latest]:
            v = merge3(base.get(k, _MISSING), latest.get(k, _MISSING), mine.get(k, _MISSING))
            if v is not _MISSING:
                out[k] = v
        return out
    ids = _ids(base)
    if ids is not None and ids == _ids(latest) == _ids(mine):
        return [merge3(b, lt, m) for b, lt, m in zip(base, latest, mine)]
    return latest


def _merge_spend(base: str | None, latest: str | None, mine: str | None) -> str | None:
    """The latest ledger plus the calls the checkpoint's run paid for (money spent stays spent)."""
    def calls(text):
        try:
            got = json.loads(text or "{}").get("calls") or []
        except (ValueError, AttributeError):
            return []
        return [c for c in got if isinstance(c, dict)]
    key = lambda c: json.dumps(c, sort_keys=True)  # noqa: E731
    have = {key(c) for c in calls(base)} | {key(c) for c in calls(latest)}
    extra = [c for c in calls(mine) if key(c) not in have]
    if not extra:
        return latest if latest is not None else mine
    out = calls(latest) + extra
    by_model: dict[str, float] = {}
    for c in out:  # as genai.Ledger.save writes it
        by_model[str(c.get("model"))] = round(by_model.get(str(c.get("model")), 0.0) + (c.get("usd") or 0.0), 4)
    return json.dumps({"total_usd": round(sum(c.get("usd") or 0.0 for c in out), 4), "by_model": by_model,
                       "calls": out}, indent=1)


def carry_checkpoint(cp: dict, base: dict | None, latest: dict) -> dict:
    """A run's checkpoint that a later version overtook (the run died, then the studio saved a version), carried onto
    that version: the run's paid files, its project changes (merge3 of project.json against the version it started
    from) and its ledger's calls go on top of the latest version, so the next run pays for none of them again. Where
    both changed the same thing, the latest version wins; renders are the latest version's."""
    base = base or {}
    br, lr, cr = base.get("records") or {}, latest.get("records") or {}, cp.get("records") or {}
    records = {}
    for name in list(lr) + [n for n in cr if n not in lr]:
        b, lt, m = br.get(name), lr.get(name), cr.get(name)
        if name == "spend.json":
            got = _merge_spend(b, lt, m)
        elif name == "project.json" and lt is not None and m is not None:
            try:
                got = json.dumps(merge3(json.loads(b) if b else {}, json.loads(lt), json.loads(m)),
                                 ensure_ascii=False, indent=1)
            except ValueError:
                got = lt
        elif _same_record(name, m, b):
            got = lt
        elif _same_record(name, lt, b):
            got = m
        else:
            got = lt
        if got is not None:
            records[name] = got
    sha = lambda e: (e or {}).get("sha256")  # noqa: E731
    bf, lf, cf_ = base.get("files") or {}, latest.get("files") or {}, cp.get("files") or {}
    files = {}
    for rel in list(lf) + [r for r in cf_ if r not in lf]:
        b, lt, m = bf.get(rel), lf.get(rel), cf_.get(rel)
        files[rel] = (lt if sha(m) == sha(b) or (lt and sha(lt) != sha(b)) else m) or m
    out = {k: v for k, v in cp.items() if k not in ("records", "files", "renders")}
    out.update({"records": records, "files": files, "renders": dict(latest.get("renders") or {}),
                "base": latest.get("version"), "carriedFrom": cp.get("base") or 0,
                "what": f"carried onto version {latest.get('version')} from version {cp.get('base') or 0}: "
                        f"{cp.get('what') or ''}".rstrip(": ")})
    return out


def run_context() -> dict:
    """Who is saving: the Cloud Run execution (with a link) or this machine, and the code commit (a Cloud Run image has
    no .git: its build sets PAPERWING_COMMIT)."""
    env = os.environ
    commit = env.get("PAPERWING_COMMIT")
    if not commit:
        try:
            commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10,
                                    cwd=os.path.dirname(os.path.abspath(__file__))).stdout.strip() or None
        except (OSError, subprocess.SubprocessError):
            commit = None
    if env.get("CLOUD_RUN_EXECUTION"):
        from .cloudrun import execution_link
        return {"by": f"Cloud Run execution {env['CLOUD_RUN_EXECUTION']}", "link": execution_link(
            env["CLOUD_RUN_EXECUTION"]), "commit": commit}
    return {"by": "local", "link": None, "commit": commit}


# ---------------------------------------------------------------------------------------------- the store
class Store:
    def __init__(self, bucket: Bucket, log=print, guard=None):
        self.b = bucket
        self.log = log
        # guard(area, film): asked before every version is saved, whoever saves it (an edit, Save Version, a restore,
        # a promotion, a take put back); raises Locked to refuse. The hosted studio sets it to the Golden Master lock
        # (webapp/cloud_library.lock_guard); runs save without one.
        self.guard = guard
        self._records: dict[str, dict] = {}  # version object -> record (versions never change)
        self._sha: dict[tuple, str] = {}
        self._lock = threading.Lock()

    # ---- reading
    @staticmethod
    def version_object(area: str, film: str, n: int) -> str:
        return f"{area}/{film}/versions/{n:06d}.json"

    def history(self, area: str, film: str) -> list[dict]:
        """Every version, oldest first: {"version", "object", "generation", "saved", "by", "what", "usd", ...}."""
        check_id(area, film)
        items, _ = self.b.list(f"{area}/{film}/versions/")
        out = []
        for it in items:
            m = re.search(r"/versions/(\d+)\.json$", it["name"])
            if not m:
                continue
            meta = dict(it.get("metadata") or {})
            for k in ("usd",):
                try:
                    meta[k] = float(meta[k])
                except (KeyError, ValueError):
                    pass
            for k in ("beats", "clips"):
                try:
                    meta[k] = int(meta[k])
                except (KeyError, ValueError):
                    pass
            out.append({**meta, "version": int(m.group(1)), "object": it["name"], "generation": it.get("generation"),
                        "bytes": int(it.get("size") or 0)})
        out.sort(key=lambda h: h["version"])
        return out

    def latest_number(self, area: str, film: str) -> int:
        h = self.history(area, film)
        return h[-1]["version"] if h else 0

    def record(self, area: str, film: str, version: int | None = None) -> dict | None:
        """A version's record (the latest if version is None), or None if the film has none. Returns a copy."""
        check_id(area, film)
        if version is None:
            version = self.latest_number(area, film)
            if not version:
                return None
        name = self.version_object(area, film, version)
        with self._lock:
            rec = self._records.get(name)
        if rec is None:
            try:
                rec = self.b.read_json(name)
            except NotFound:
                return None
            with self._lock:
                self._records[name] = rec
        return _copy(rec)

    def films(self, area: str = "films") -> list[str]:
        if area not in AREAS:
            raise StoreError(400, f"area must be one of {', '.join(AREAS)}")
        _, prefixes = self.b.list(f"{area}/", delimiter="/")
        return sorted(p[len(area) + 1:].rstrip("/") for p in prefixes)

    # ---- working copies: one per film, replaced as it changes (a studio draft, a running run's checkpoint)
    @staticmethod
    def draft_object(area: str, film: str) -> str:
        check_id(area, film)
        return f"{DRAFTS}/{area}/{film}.json"

    @staticmethod
    def checkpoint_object(area: str, film: str) -> str:
        check_id(area, film)
        return f"{CHECKPOINTS}/{area}/{film}.json"

    def working(self, name: str) -> tuple[dict | None, str]:
        """A working copy and its generation, or (None, "0") if there is none. "state" says whether it is "open"
        (holds work that is not a version yet) or was "saved" or "discarded"."""
        meta = self.b.meta(name)
        if meta is None:
            return None, "0"
        gen = str(meta.get("generation"))
        try:
            return self.b.read_json(name, gen), gen
        except NotFound:  # replaced between the two reads
            return self.working(name)

    def put_working(self, name: str, rec: dict, generation: str | None = None) -> str:
        """Write a working copy. generation: replace only that generation of it ("0": only if there is none), else
        PreconditionFailed; None: whatever is there. -> its new generation."""
        body = json.dumps(rec, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        meta = {k: rec.get(k) for k in ("state", "base", "saved", "by", "session", "label", "savedAs", "restoredFrom")}
        meta["what"] = (rec.get("what") or "")[:META_TEXT]
        meta = {k: v for k, v in meta.items() if v not in ("", None)}
        meta["saveId"] = save_id = uuid.uuid4().hex
        try:
            res = self.b.upload(name, body, create_only=False, if_generation=generation, metadata=meta)
        except PreconditionFailed:
            got = self.b.meta(name) if generation is not None else None
            if got and (got.get("metadata") or {}).get("saveId") == save_id:  # it landed; its reply was lost
                return str(got.get("generation") or "")
            raise
        return str(res.get("generation") or "")

    def drafts(self, area: str = "films") -> dict[str, dict]:
        """film -> the metadata of its draft (state, base, saved, what, generation), in one listing."""
        items, _ = self.b.list(f"{DRAFTS}/{area}/")
        out = {}
        for it in items:
            m = re.search(r"/([^/]+)\.json$", it["name"])
            if m:
                meta = dict(it.get("metadata") or {})
                try:
                    meta["base"] = int(meta.get("base") or 0)
                except ValueError:
                    meta["base"] = 0
                out[m.group(1)] = {**meta, "generation": str(it.get("generation") or "")}
        return out

    def checkpoint(self, area: str, film: str) -> dict | None:
        """A run's unfinished checkpoint, on top of the film's latest version, or None if there is none. One that a
        later version overtook (the run died before saving, then the studio saved a version) is carried onto the
        latest version (carry_checkpoint): its paid files are never paid for again, whatever version it started on."""
        cp, _ = self.working(self.checkpoint_object(area, film))
        if not cp or cp.get("state") != "open":
            return None
        latest = self.latest_number(area, film)
        started = cp.get("base") or 0
        if started == latest:
            return cp
        if started > latest:  # not a version of this film's history
            return None
        self.log(f"[store] the unsaved checkpoint of {ref_text(area, film)} started on version {started}; carrying "
                 f"it onto version {latest}")
        return carry_checkpoint(cp, self.record(area, film, started) if started else None,
                                self.record(area, film, latest))

    # ---- saving
    def sha(self, path: str, size: int, mtime: float) -> str:
        key = (path, size, mtime)
        with self._lock:
            got = self._sha.get(key)
        if got:
            return got
        got = sha256_file(path)
        with self._lock:
            self._sha[key] = got
        return got

    def _upload_file(self, area: str, film: str, rel: str, full: str, size: int, sha: str) -> dict:
        if kind_of(rel) == "render":
            name = render_object(area, film, rel)
            res = self.b.upload(name, path=full, create_only=False)
        else:
            name = content_object(f"{area}/{film}", rel, sha)
            try:
                res = self.b.upload(name, path=full, create_only=True, cache_control=MEDIA_CACHE)
            except PreconditionFailed:  # the same content was saved before (the name holds its hash)
                res = self.b.meta(name) or {}
                if int(res.get("size") or -1) != size:
                    raise StoreError(500, f"{name} exists with a different size; not overwriting it")
        return {"object": name, "generation": str(res.get("generation") or ""), "bytes": size, "sha256": sha}

    def snapshot(self, root: str, area: str, film: str, base: dict | None, stable: set | None = None,
                 renders: bool = True) -> dict:
        """The folder as a record on top of `base` (whose entries carry over), uploading the files that are new.
        stable: only consider these rel paths (the watcher passes the files that stopped changing)."""
        check_id(area, film)
        rec = {"records": dict((base or {}).get("records") or {}), "files": dict((base or {}).get("files") or {}),
               "renders": dict((base or {}).get("renders") or {})}
        if base and base.get("area") == area and base.get("film") == film:
            for k in ("note", "verdict", "verdictBy"):
                if base.get(k):
                    rec[k] = base[k]
        local = local_files(root)
        todo = []
        for rel, (size, mtime) in sorted(local.items()):
            if stable is not None and rel not in stable:
                continue
            k = kind_of(rel)
            if k == "record":
                try:
                    with open(os.path.join(root, rel), encoding="utf-8") as f:
                        text = f.read()
                except (OSError, UnicodeDecodeError):
                    continue
                if _json_ok(text):  # a half-written ledger is skipped until it is whole
                    rec["records"][rel] = text
            elif k == "render" and not renders:
                continue
            else:
                todo.append((rel, size, mtime))

        def one(item):
            rel, size, mtime = item
            full = os.path.join(root, rel)
            sha = self.sha(full, size, mtime)
            maps = rec["files"] if kind_of(rel) == "file" else rec["renders"]
            old = maps.get(rel)
            if old and old.get("sha256") == sha:
                return rel, None
            entry = self._upload_file(area, film, rel, full, size, sha)
            entry["mtime"] = mtime
            return rel, entry

        with cf.ThreadPoolExecutor(WORKERS) as pool:
            for rel, entry in pool.map(one, todo):
                if entry:
                    (rec["files"] if kind_of(rel) == "file" else rec["renders"])[rel] = entry
        return rec

    def save(self, area: str, film: str, rec: dict, base_version: int, by: str, what: str | None = None,
             exact: bool = False, parent: dict | None = None, commit: str | None = None,
             link: str | None = None) -> int:
        """Write `rec` as version base_version + 1. exact: that number or nothing (Conflict), for an edit made on what
        the editor saw; otherwise the record goes on top of whatever is latest (a run's own state). -> the number."""
        check_id(area, film)
        if self.guard is not None:
            self.guard(area, film)
        n = base_version + 1
        save_id = uuid.uuid4().hex  # in the version's metadata: a retried upload whose first try landed finds it
        for _ in range(8):
            rec.update({"format": FORMAT, "area": area, "film": film, "version": n,
                        "parent": parent if parent is not None else
                        ({"area": area, "film": film, "version": n - 1} if n > 1 else None),
                        "saved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "by": by,
                        "what": what or "", "commit": commit, "link": link})
            name = self.version_object(area, film, n)
            body = json.dumps(rec, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            try:
                self.b.upload(name, body, create_only=True, metadata={**self.summary(rec), "saveId": save_id})
            except PreconditionFailed:
                if self._ours(name, save_id):  # this save landed; only its reply was lost (and the upload retried)
                    with self._lock:
                        self._records[name] = _copy(rec)
                    return n
                if exact:
                    raise Conflict(f"{ref_text(area, film)} was saved by someone else since it was opened "
                                   f"(version {n} exists); reload and try again")
                n = self.latest_number(area, film) + 1
                parent = None if parent and parent.get("film") == film and parent.get("area") == area else parent
                continue
            with self._lock:
                self._records[name] = _copy(rec)
            return n
        raise Conflict(f"could not find a free version number for {ref_text(area, film)}")

    def _ours(self, name: str, save_id: str) -> bool:
        """The object holds the write that carried this save id: an upload whose reply was lost (a timeout, a 5xx)
        landed, and its retry was refused only because it had."""
        try:
            meta = self.b.meta(name)
        except StoreError:
            return False
        return bool(meta) and (meta.get("metadata") or {}).get("saveId") == save_id

    @staticmethod
    def summary(rec: dict) -> dict:
        beats, clips = beats_of(rec)
        p = rec.get("parent")
        meta = {"saved": rec.get("saved"), "by": rec.get("by"), "what": (rec.get("what") or "")[:META_TEXT],
                "usd": f"{usd_of(rec):.4f}", "beats": beats, "clips": clips,
                "parent": ref_text(p["area"], p["film"], p["version"]) if p else "",
                "commit": (rec.get("commit") or "")[:12], "link": rec.get("link") or "",
                "verdict": rec.get("verdict") or "", "verdictBy": (rec.get("verdictBy") or "")[:80],
                "note": (rec.get("note") or "")[:META_TEXT], "check": check_of(rec), "scores": scores_of(rec), "judge": judge_of(rec),
                "restoredFrom": rec.get("restoredFrom") or "", "basedOn": rec.get("basedOn") or "",
                "label": (rec.get("label") or "")[:META_TEXT],
                "session": (rec.get("session") or "")[:40]}
        return {k: v for k, v in meta.items() if v not in ("", None)}

    def push(self, root: str, area: str, film: str, by: str | None = None, what: str | None = None,
             base: dict | None = None, renders: bool = True, force: bool = False,
             note: str | None = None) -> int | None:
        """Save the folder as the next version if it differs from the latest (or, for a film's first version, from
        `base`: the version an experiment started from). -> the new version, or None if nothing changed."""
        ctx = run_context()
        latest = self.record(area, film)
        cp = self.checkpoint(area, film)  # this run's (or a run that died before saving): its uploads are reused
        if latest is None and base is None and cp and cp.get("parent"):  # a resumed experiment's first save
            p = cp["parent"]
            base = self.record(p["area"], p["film"], p["version"])
            if cp.get("fresh"):
                base = link_only(base)
        start = latest or base
        rec = self.snapshot(root, area, film, cp or start, renders=renders)
        for k in ("kind", "state", "base"):
            rec.pop(k, None)
        if note:
            rec["note"] = note
        if not rec["records"].get("project.json"):
            raise StoreError(400, f"{root} has no project.json; nothing to save")
        if start and not force and not any(diff(start, rec).values()) and latest and \
                rec.get("note") == latest.get("note"):
            self.log(f"[store] {ref_text(area, film)}: nothing new since version {latest['version']}")
            self.close_checkpoint(area, film, cp, latest["version"])
            return None
        parent = None
        if not latest and base:
            parent = {"area": base["area"], "film": base["film"], "version": base["version"]}
        n = self.save(area, film, rec, latest["version"] if latest else 0, by or ctx["by"],
                      what or describe(start, rec), parent=parent, commit=ctx["commit"], link=ctx["link"])
        self.log(f"[store] saved {ref_text(area, film, n)}: {rec['what']}")
        self.close_checkpoint(area, film, cp, n)
        return n

    def close_checkpoint(self, area: str, film: str, cp: dict | None, version: int):
        """The run is saved as `version`: its checkpoint is no longer work in progress."""
        if not cp:
            return
        try:
            self.put_working(self.checkpoint_object(area, film), {
                "format": FORMAT, "kind": "checkpoint", "state": "saved", "area": area, "film": film,
                "base": cp.get("base"), "savedAs": version,
                "saved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        except StoreError as e:  # harmless: a later version makes it stale anyway
            self.log(f"[store] could not close the checkpoint of {ref_text(area, film)} ({e.message})")

    def watch(self, root: str, area: str, film: str, stop: threading.Event | None = None, interval: float = 30.0,
              project_every: float = 120.0, base: dict | None = None, by: str | None = None) -> int:
        """Keep a run's checkpoint while it writes into the folder: every `interval` seconds, files that stopped
        changing are uploaded, and the checkpoint is replaced when a paid file or the ledger changed, or the project
        changed and `project_every` seconds have passed since the last one. The run's final push saves the version.
        Errors are logged and retried next round: saving never stops a run. Rendered films are left to the final push.
        -> checkpoints written."""
        stop = stop or threading.Event()
        ctx = run_context()
        latest = self.record(area, film)
        resumed = self.checkpoint(area, film)  # a resumed run carries on from the checkpoint it resumed
        if latest is None and base is None and resumed and resumed.get("parent"):
            p = resumed["parent"]
            base = self.record(p["area"], p["film"], p["version"])
            if resumed.get("fresh"):
                base = link_only(base)
        start = latest or base
        parent = None
        if latest is None and base is not None:
            parent = {"area": base["area"], "film": base["film"], "version": base["version"]}
        current = resumed or start
        name = self.checkpoint_object(area, film)
        seen: dict = {}
        last = time.time()
        saved = 0
        while True:
            stopping = stop.wait(interval)
            scan = local_files(root)
            stable = {rel for rel, st in scan.items() if seen.get(rel) == st}
            seen = scan
            try:
                rec = self.snapshot(root, area, film, current, stable=stable, renders=False)
                ch = diff(current, rec)
                due = ch["files"] or "spend.json" in ch["records"] or \
                    (ch["records"] and time.time() - last >= project_every)
                if due and rec["records"].get("project.json"):
                    rec.update({"format": FORMAT, "kind": "checkpoint", "state": "open", "area": area, "film": film,
                                "base": latest["version"] if latest else 0, "parent": parent,
                                **({"fresh": True} if parent and base.get("fresh") else {}),
                                "saved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "by": by or ctx["by"],
                                "what": describe(start, rec), "commit": ctx["commit"], "link": ctx["link"]})
                    self.put_working(name, rec)
                    self.log(f"[store] checkpoint of {ref_text(area, film)}: {rec['what']}")
                    current, last, saved = rec, time.time(), saved + 1
            except StoreError as e:
                self.log(f"[store] could not save {ref_text(area, film)} this round ({e.message}); trying again")
            except Exception as e:  # never let saving end the run
                self.log(f"[store] saving failed this round: {e!r}; trying again")
            if stopping:
                return saved

    # ---- loading
    def pull(self, area: str, film: str, root: str, version: int | None = None, renders: bool = False,
             media: bool = True) -> dict | None:
        """Write a version (default: the latest) into the folder: its records, and every file that is not already
        there with the same content. Renders only if asked (they are free to rebuild); media=False writes the records
        alone (enough for a dry run's estimate). -> the record, or None."""
        rec = self.record(area, film, version)
        if rec is None:
            return None
        return self.write_folder(rec, root, renders=renders, media=media,
                                 what=ref_text(area, film, rec["version"]))

    def resume(self, area: str, film: str, root: str, media: bool = True) -> dict | None:
        """Write a run's unfinished checkpoint into the folder (the run stopped before its final push saved it), so
        the next run carries on from it without paying again. -> the checkpoint, or None if there is none."""
        cp = self.checkpoint(area, film)
        if cp is None:
            return None
        return self.write_folder(cp, root, media=media, what=f"the unsaved checkpoint of {ref_text(area, film)} "
                                                             f"({cp.get('saved')}: {cp.get('what')})")

    def write_folder(self, rec: dict, root: str, renders: bool = False, media: bool = True, what: str = "") -> dict:
        os.makedirs(root, exist_ok=True)
        jobs = [(rel, e, False) for rel, e in (rec.get("files") or {}).items()] if media else []
        if renders:
            jobs += [(rel, e, True) for rel, e in (rec.get("renders") or {}).items()]

        def one(job):
            rel, e, is_render = job
            path = os.path.join(root, safe_rel(rel))
            if os.path.isfile(path) and os.path.getsize(path) == e["bytes"] and \
                    sha256_file(path) == e["sha256"]:
                pass
            else:
                try:
                    self.b.download(e["object"], path, e.get("generation") if is_render else None)
                except NotFound:
                    if is_render:
                        self.log(f"[store] {rel}: that render has been replaced or expired; render the film again")
                        return 0
                    raise StoreError(502, f"{e['object']} is missing from the bucket")
                got = sha256_file(path)
                if got != e["sha256"]:
                    os.remove(path)
                    raise StoreError(502, f"{e['object']} does not match its version record")
            if e.get("mtime"):
                os.utime(path, (e["mtime"], e["mtime"]))
            return e["bytes"]

        with cf.ThreadPoolExecutor(WORKERS) as pool:
            total = sum(pool.map(one, jobs))
        for name, text in (rec.get("records") or {}).items():
            if name not in RECORDS:
                continue
            tmp = os.path.join(root, name + ".pull.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(tmp, os.path.join(root, name))
        self.log(f"[store] pulled {what} into {root} ({len(jobs)} files, {total / 1e6:.1f} MB)")
        return rec

    def verify(self, area: str, film: str, root: str, version: int | None = None, download: bool = False) -> list[str]:
        """Compare a version with a folder byte for byte (and, with download, every object with its record).
        -> the problems found (empty: identical)."""
        rec = self.record(area, film, version)
        if rec is None:
            return [f"{ref_text(area, film)} has no versions"]
        problems = []
        local = local_files(root)
        maps = {**(rec.get("files") or {}), **(rec.get("renders") or {})}
        for rel, (size, mtime) in sorted(local.items()):
            if kind_of(rel) == "record":
                with open(os.path.join(root, rel), encoding="utf-8") as f:
                    if f.read() != (rec.get("records") or {}).get(rel):
                        problems.append(f"{rel}: differs")
                continue
            e = maps.get(rel)
            if not e:
                problems.append(f"{rel}: not in the version")
            elif e["bytes"] != size or e["sha256"] != self.sha(os.path.join(root, rel), size, mtime):
                problems.append(f"{rel}: differs")
        for rel in sorted(set(maps) - set(local)):
            problems.append(f"{rel}: in the version, not in the folder")
        for name in sorted(set(rec.get("records") or {}) - set(local)):
            problems.append(f"{name}: in the version, not in the folder")
        if download:
            def check(item):
                rel, e = item
                try:
                    data = self.b.read(e["object"], e.get("generation") or None)
                except NotFound:
                    return f"{rel}: {e['object']} is missing"
                if hashlib.sha256(data).hexdigest() != e["sha256"]:
                    return f"{rel}: {e['object']} does not match its record"
                return None
            with cf.ThreadPoolExecutor(WORKERS) as pool:
                problems += [p for p in pool.map(check, sorted(maps.items())) if p]
        return problems

    # ---- deliberate actions
    def restore(self, area: str, film: str, version: int, by: str) -> int:
        """Save an old version again as the newest. The spend ledger, the edit log and the renders stay as they are now."""
        old, latest = self.record(area, film, version), self.record(area, film)
        if old is None or latest is None:
            raise NotFound(f"{ref_text(area, film, version)} does not exist")
        rec = {"records": dict(old["records"]), "files": dict(old["files"]), "renders": dict(latest.get("renders") or {}),
               "restoredFrom": version}
        for name in ("spend.json", "studio.json"):
            if name in latest.get("records", {}):
                rec["records"][name] = latest["records"][name]
        for k in ("note", "verdict", "verdictBy"):
            if latest.get(k):
                rec[k] = latest[k]
        ctx = run_context()
        return self.save(area, film, rec, latest["version"], by, f"restored version {version}", exact=True,
                         commit=ctx["commit"])

    def set_story(self, area: str, film: str, text: str, by: str, source: str = "") -> int:
        """Save the film's latest version again with this story text (Paperwing's "Source Story Manuscript", which a
        Rebuild From Scratch sends to the Director), nothing else changed. Refused while the film has unsaved changes
        on the site: its draft would be saved on top and bring the old text back. -> the version (the latest one,
        unchanged, when it already has this text)."""
        text = text.strip()
        if not text:
            raise StoreError(400, "the story text is empty")
        latest = self.record(area, film)
        if latest is None:
            raise NotFound(f"{ref_text(area, film)} does not exist")
        d, _ = self.working(self.draft_object(area, film))
        if d and d.get("state") == "open":
            raise Conflict(f"{ref_text(area, film)} has unsaved changes on the site (its draft, from version "
                           f"{d.get('base')}): save or discard them there first, then set the story text")
        project = json.loads((latest.get("records") or {}).get("project.json") or "{}")
        if not project:
            raise StoreError(400, f"{ref_text(area, film, latest['version'])} has no project.json")
        if (project.get("sourceText") or "").strip() == text:
            return latest["version"]
        project["sourceText"] = text
        project["updatedAt"] = int(time.time() * 1000)
        rec = {k: latest[k] for k in ("records", "files", "renders") if k in latest}
        rec["records"] = {**rec.get("records", {}), "project.json": json.dumps(project, ensure_ascii=False, indent=1)}
        for k in ("note", "verdict", "verdictBy"):
            if latest.get(k):
                rec[k] = latest[k]
        return self.save(area, film, rec, latest["version"], by,
                         f"story text{f' from {source}' if source else ''}", exact=True,
                         commit=run_context()["commit"])

    # ---- archives: files the repository may not hold, kept as they are (archive/<name>/...)
    @staticmethod
    def archive_prefix(name: str) -> str:
        if not ARCHIVE_RE.fullmatch(name or "") or ".." in name.split("/"):
            raise StoreError(400, f"not an archive name: {name!r} (lowercase letters, digits, - _ . and /)")
        return f"{ARCHIVE}/{name}/"

    def archive(self, src: str, name: str, by: str) -> dict:
        """Keep every file under `src` as archive/<name>/<path>, each written once and never replaced. A file already
        there with the same sha256 is left as it is; one with other bytes is refused (StoreError, after the others
        are saved): an archive is a record, so a changed file belongs in a new archive.
        -> {"saved", "kept", "files"}."""
        prefix = self.archive_prefix(name)
        local = {}
        for root, dirs, files in os.walk(src):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for f in sorted(files):
                if f.startswith("."):
                    continue
                p = os.path.join(root, f)
                local[os.path.relpath(p, src).replace(os.sep, "/")] = p
        if not local:
            raise StoreError(400, f"{src} holds no files")

        def one(item):
            rel, p = item
            sha = sha256_file(p)
            try:
                self.b.upload(prefix + rel, path=p, metadata={"sha256": sha, "by": by})
                return rel, "saved", None
            except PreconditionFailed:
                theirs = (self.b.meta(prefix + rel) or {}).get("metadata", {}).get("sha256")
                return rel, ("kept" if theirs == sha else "differs"), theirs

        out = {"saved": [], "kept": [], "files": len(local)}
        differs = []
        with cf.ThreadPoolExecutor(WORKERS) as pool:
            for rel, what, theirs in pool.map(one, sorted(local.items())):
                if what == "differs":
                    differs.append(f"{rel} (the archive's sha256 is {theirs})")
                else:
                    out[what].append(rel)
        # Read back what the bucket now holds, so a lost reply cannot pass for a saved file.
        held = {it["name"][len(prefix):]: it for it in self.b.list(prefix)[0]}
        missing = [rel for rel, p in local.items() if rel not in held or
                   int(held[rel].get("size") or -1) != os.path.getsize(p)]
        if differs or missing:
            raise StoreError(409, "; ".join(
                ([f"{len(differs)} file(s) differ from the archive, which is never overwritten: " + ", ".join(differs)]
                 if differs else []) + ([f"not in the bucket after saving: {', '.join(missing)}"] if missing else [])))
        return out

    def unarchive(self, name: str, dst: str) -> int:
        """Write archive/<name>/ into a folder, checking each file against the sha256 it was saved with. -> files."""
        prefix = self.archive_prefix(name)
        items = self.b.list(prefix)[0]
        if not items:
            raise NotFound(f"there is no archive {name}")

        def one(it):
            rel = it["name"][len(prefix):]
            p = os.path.join(dst, *rel.split("/"))
            self.b.download(it["name"], p)
            want = (it.get("metadata") or {}).get("sha256")
            if want and sha256_file(p) != want:
                raise StoreError(500, f"{rel}: downloaded, but its sha256 is not the one it was saved with")
            return rel

        with cf.ThreadPoolExecutor(WORKERS) as pool:
            return len(list(pool.map(one, items)))

    def mark(self, area: str, film: str, by: str, verdict: str | None = None, note: str | None = None) -> int:
        """Record an experiment's verdict or note as a new version (the files are the same)."""
        latest = self.record(area, film)
        if latest is None:
            raise NotFound(f"{ref_text(area, film)} does not exist")
        rec = {k: latest[k] for k in ("records", "files", "renders") if k in latest}
        for k, v in (("verdict", verdict if verdict is not None else latest.get("verdict")),
                     ("verdictBy", by if verdict else latest.get("verdictBy")),
                     ("note", note if note is not None else latest.get("note"))):
            if v:
                rec[k] = v
        what = "; ".join(x for x in (f"verdict: {verdict}" if verdict else "", "note" if note else "") if x)
        return self.save(area, film, rec, latest["version"], by, what or "marked", exact=True)

    def already_promoted(self, exp: str, film: str, version: int | None = None, history: list | None = None,
                         rec: dict | None = None) -> int | None:
        """The version of `film` that already is what experiment `exp` holds (its `version`, default the latest): a
        version it was promoted as, with nothing but verdicts and notes recorded on the experiment since. None:
        promoting it would give the film something new. `history` (the film's, any order) and `rec` (the experiment's
        record) save reading them again."""
        rec = rec or self.record("experiments", exp, version)
        if rec is None:
            return None
        hist = history if history is not None else self.history("films", film)
        done = None
        for h in sorted(hist, key=lambda h: h["version"]):
            try:
                area, name, v = parse_ref(h.get("parent") or "")
            except StoreError:
                continue
            if area != "experiments" or name != exp or not v:
                continue
            if v == rec["version"] or same_content(self.record("experiments", exp, v) or {}, rec):
                done = h["version"]
        return done

    def promote(self, exp: str, film: str, by: str, version: int | None = None) -> int:
        """Make an experiment the next version of a film; refused when the film already has exactly that (promoting
        twice would only add a copy of a version it has: going back to it is a restore)."""
        n = self.already_promoted(exp, film, version)
        if n:
            raise Conflict(f"{ref_text('experiments', exp, version)} is already {ref_text('films', film, n)}: "
                           f"nothing new to promote. To go back to it, restore or continue from version {n}.")
        return self.transfer("experiments", exp, "films", film, by, version)

    def transfer(self, src_area: str, src: str, dst_area: str, dst: str, by: str, version: int | None = None,
                 new_only: bool = False, what: str | None = None) -> int:
        """Make a version of one film the next version of another (promote: experiment -> film), or the first version
        of a new one (new_only: refused if `dst` exists). Files are copied inside the bucket, never regenerated."""
        rec = self.record(src_area, src, version)
        if rec is None:
            raise NotFound(f"{ref_text(src_area, src, version)} does not exist")
        latest = self.record(dst_area, dst)
        if new_only and latest:
            raise Conflict(f"{ref_text(dst_area, dst)} already exists; choose another name")
        if dst_area == src_area and dst == src:
            raise StoreError(400, "that is the same film")
        new = self.copy_into(rec, dst_area, dst)
        parent = {"area": src_area, "film": src, "version": rec["version"]}
        label = "promoted from" if dst_area == "films" and src_area == "experiments" else "copied from"
        ctx = run_context()
        n = self.save(dst_area, dst, new, latest["version"] if latest else 0, by,
                      what or f"{label} {ref_text(src_area, src, rec['version'])}", exact=new_only, parent=parent,
                      commit=ctx["commit"])
        self.log(f"[store] {ref_text(src_area, src, rec['version'])} -> {ref_text(dst_area, dst, n)}")
        return n

    def copy_into(self, rec: dict, dst_area: str, dst: str, renders: bool = True) -> dict:
        """A version's records, files and renders as a version of another film: each file copied into that film's own
        folder (content-named, so a copy that is there already is reused), each render (the generation the version
        recorded, or none: a render that is gone, replaced or expired, is left out) to its renders/ name if nothing
        is there yet, else beside it under a content-named one (renders/<area>/<film>/<stem>.<hash8><ext>): a render
        the other film's versions record is never overwritten, so a copy that is not saved in the end (a refusal, a
        time limit) changes nothing. renders=False: no renders (the caller keeps the other film's own).
        -> {"records", "files", "renders"}."""
        check_id(dst_area, dst)
        prefix = f"{dst_area}/{dst}"
        new = {"records": dict(rec.get("records") or {}), "files": {}, "renders": {}}

        def one_file(item):
            rel, e = item
            if e["object"].startswith(prefix + "/"):
                return rel, e
            name = content_object(prefix, rel, e["sha256"])
            try:
                res = self.b.copy(e["object"], name, create_only=True)
            except PreconditionFailed:
                res = self.b.meta(name) or {}
            return rel, {**e, "object": name, "generation": str(res.get("generation") or "")}

        def one_render(item):
            rel, e = item
            name = render_object(dst_area, dst, rel)
            if e["object"].startswith(f"renders/{dst_area}/{dst}/"):
                return rel, e
            gen = e.get("generation") or None
            try:
                try:
                    res = self.b.copy(e["object"], name, create_only=True, source_generation=gen)
                except PreconditionFailed:  # the film has a render there: put this one beside it
                    name = content_object(f"renders/{dst_area}/{dst}", rel, e["sha256"])
                    try:
                        res = self.b.copy(e["object"], name, create_only=True, source_generation=gen)
                    except PreconditionFailed:  # the same content was copied there before
                        res = self.b.meta(name) or {}
                        if int(res.get("size") or -1) != int(e.get("bytes") or -2):
                            return rel, None
            except NotFound:
                return rel, None
            return rel, {**e, "object": name, "generation": str(res.get("generation") or "")}

        with cf.ThreadPoolExecutor(WORKERS) as pool:
            for rel, e in pool.map(one_file, sorted((rec.get("files") or {}).items())):
                new["files"][rel] = e
            for rel, e in pool.map(one_render, sorted((rec.get("renders") or {}).items()) if renders else []):
                if e:
                    new["renders"][rel] = e
                else:
                    self.log(f"[store] {rel}: its render is gone (replaced or expired); render the film again")
        return new


def open_store(log=print, **kw) -> Store:
    return Store(open_bucket(**kw), log=log)


def guarded(st: Store, guard) -> Store:
    """The same store (bucket and caches shared) with `guard` asked before every version it saves."""
    g = copy.copy(st)
    g.guard = guard
    return g


def respecting_lock(st: Store) -> Store:
    """`st` asking the Golden Master lock (the Library's Lock on the site) before it saves into an official film, as the
    site's own saves do: the CLI's promote, copy and restore. Pipeline runs save without it."""
    from .webapp.cloud_library import lock_guard  # the lock lives with the Library that sets it
    return guarded(st, lock_guard(st))


class _StudioLinks:
    """The `bucket` of a StudioReader: objects are read through the signed links the studio gave with the record."""

    def __init__(self, reader: "StudioReader"):
        self.r = reader
        self.name = reader.url

    def read(self, name: str, generation=None) -> bytes:
        url = self.r.links.get(name)
        if not url:
            raise NotFound(f"no link for {name}: read its version record first")
        resp = self.r.session.get(url, timeout=600)
        if resp.status_code == 404:
            raise NotFound(name)
        if resp.status_code != 200:
            raise StoreError(resp.status_code, f"reading {name} answered {resp.status_code}")
        return resp.content

    def download(self, name: str, path: str, generation=None) -> int:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        data = self.read(name, generation)
        tmp = f"{path}.part-{os.getpid()}-{threading.get_ident()}"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        return len(data)


class StudioReader(Store):
    """Read-only access to the bucket through the hosted studio, for a machine with no Google Cloud identity (such as
    a Claude Code session). GET /api/projects/<key>/record answers a version record with a signed link per file;
    pull and verify then work as on the bucket, checking every file against its sha256. Writes are refused."""

    def __init__(self, url: str, token: str | None = None, session=None, log=print):
        import requests
        self.url = url.rstrip("/")
        self.token = token
        self.session = session or requests.Session()
        self.links: dict[str, str] = {}
        self._drafts: dict[str, dict] = {}
        super().__init__(_StudioLinks(self), log=log)

    @staticmethod
    def key(area: str, film: str) -> str:
        check_id(area, film)
        return film if area == "films" else f"exp~{film}"

    def _get(self, path: str, params=None) -> dict:
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        r = self.session.get(self.url + path, params=params, headers=headers, timeout=120)
        try:
            body = r.json()
        except ValueError:
            body = {}
        if r.status_code == 200:
            return body
        msg = (body.get("error") if isinstance(body, dict) else None) or f"the studio answered {r.status_code}"
        if r.status_code == 404:
            raise NotFound(msg)
        raise StoreError(r.status_code, f"{self.url}: {msg}")

    def record(self, area: str, film: str, version: int | None = None) -> dict | None:
        try:
            rec = self._get(f"/api/projects/{self.key(area, film)}/record",
                            {"version": str(version)} if version else None)
        except NotFound:
            return None
        for m in ("files", "renders"):
            for e in (rec.get(m) or {}).values():
                url = e.pop("url", None)
                if url:
                    self.links[e["object"]] = url
        return rec

    def history(self, area: str, film: str) -> list[dict]:
        try:
            got = self._get(f"/api/projects/{self.key(area, film)}/history")
        except NotFound:
            return []
        if got.get("draft"):
            self._drafts.setdefault(area, {})[film] = got["draft"]
        return list(reversed(got["versions"]))

    def drafts(self, area: str = "films") -> dict[str, dict]:
        return dict(self._drafts.get(area) or {})  # the ones history() has seen (the studio answers them with it)

    def films(self, area: str = "films") -> list[str]:
        if area not in AREAS:
            raise StoreError(400, f"area must be one of {', '.join(AREAS)}")
        return sorted(self._get("/api/films", {"area": area}).get("films") or [])

    def save(self, *a, **kw):
        raise StoreError(403, "reading through the studio is read-only")


# ---------------------------------------------------------------------------------------------- CLI
def _when(saved: str | None) -> str:
    return (saved or "").replace("T", " ").replace("Z", "")


def main(argv=None, store: Store | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m paperwing.store", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("films")
    s.add_argument("--area", default="films", choices=AREAS)
    s = sub.add_parser("history")
    s.add_argument("ref")
    s = sub.add_parser("exists", help="print the latest version number; exit 1 if the film has none")
    s.add_argument("ref")
    s = sub.add_parser("pull")
    s.add_argument("ref")
    s.add_argument("dir")
    s.add_argument("--renders", action="store_true")
    s.add_argument("--no-media", action="store_true", help="the records only (for a dry run)")
    s.add_argument("--if-exists", action="store_true", help="exit 0 without pulling when the film has no versions")
    s = sub.add_parser("resume", help="write a run's unfinished checkpoint into a folder; exit 1 if there is none")
    s.add_argument("ref")
    s.add_argument("dir")
    s.add_argument("--no-media", action="store_true")
    s = sub.add_parser("push")
    s.add_argument("dir")
    s.add_argument("ref")
    s.add_argument("--by")
    s.add_argument("--what")
    s.add_argument("--note")
    s.add_argument("--base", help="the version an experiment started from (area/id@N), for its first save")
    s.add_argument("--fresh", action="store_true", help="with --base: the experiment started from scratch; "
                                                        "record the link to --base without its files")
    s.add_argument("--no-renders", action="store_true")
    s = sub.add_parser("verify")
    s.add_argument("ref")
    s.add_argument("dir")
    s.add_argument("--download", action="store_true")
    for name in ("promote", "copy"):
        s = sub.add_parser(name)
        s.add_argument("src")
        s.add_argument("dst")
        s.add_argument("--by")
    s = sub.add_parser("restore")
    s.add_argument("ref")
    s.add_argument("--by")
    s = sub.add_parser("previews", help="make the Library cards' preview and storyboard of each film's rendered MP4 "
                                         "(paperwing/previews.py), where missing")
    s.add_argument("refs", nargs="+", metavar="ref")
    s = sub.add_parser("story", help="save the film again with this story text (a file), for Rebuild From Scratch")
    s.add_argument("ref")
    s.add_argument("file")
    s.add_argument("--by")
    s = sub.add_parser("take", help="put the clips beats had in earlier versions back, e.g. 9@1 13@2k (beat 9's clip "
                                     "as version 1 had it; beat 13's clip and its keyframe as version 2 had them): "
                                     "the film's next version, rendered by its next run")
    s.add_argument("ref")
    s.add_argument("picks", nargs="+", metavar="beat@version[k]")
    s.add_argument("--by")
    s = sub.add_parser("mark")
    s.add_argument("ref")
    s.add_argument("--verdict")
    s.add_argument("--note")
    s.add_argument("--by")
    s = sub.add_parser("archive", help="keep a folder's files as archive/<name>/ (written once, never replaced)")
    s.add_argument("dir")
    s.add_argument("name")
    s.add_argument("--by")
    s = sub.add_parser("unarchive", help="write archive/<name>/ into a folder, checking every file's sha256")
    s.add_argument("name")
    s.add_argument("dir")
    ap.add_argument("--studio", default=os.environ.get("PAPERWING_STUDIO") or None,
                    help="read through this hosted studio instead of the bucket (films, history, exists, pull, verify)")
    a = ap.parse_args(argv)

    if a.studio and not store:
        if a.cmd not in ("films", "history", "exists", "pull", "verify"):
            print(f"[store] {a.cmd} needs the bucket itself; through the studio only films, history, exists, pull "
                  "and verify work", file=sys.stderr)
            return 2
        store = StudioReader(a.studio, token=os.environ.get("PAPERWING_STUDIO_TOKEN") or None)
    st = store or open_store()
    by = getattr(a, "by", None) or run_context()["by"]
    try:
        if a.cmd == "films":
            for film in st.films(a.area):
                h = st.history(a.area, film)
                last = h[-1] if h else {}
                print(f"{a.area}/{film}  v{last.get('version', 0)}  {_when(last.get('saved'))}  "
                      f"${float(last.get('usd') or 0):.2f}  {last.get('clips', 0)}/{last.get('beats', 0)} clips"
                      + (f"  [{last['verdict']}]" if last.get("verdict") else ""))
        elif a.cmd == "history":
            area, film, _ = parse_ref(a.ref)
            for h in st.history(area, film):
                print(f"v{h['version']:<4} {_when(h.get('saved'))}  ${float(h.get('usd') or 0):8.2f}  "
                      f"{h.get('by', '')}: " + (f"\"{h['label']}\" " if h.get("label") else "") + h.get("what", ""))
            d = st.drafts(area).get(film) if area == "films" else None
            if d and d.get("state") == "open":
                print(f"draft {_when(d.get('saved'))}  unsaved studio changes on v{d.get('base')}: {d.get('what', '')}"
                      " (Save Version in the studio makes them a version; runs start from the latest version)")
        elif a.cmd == "exists":
            area, film, _ = parse_ref(a.ref)
            n = st.latest_number(area, film)
            if not n:
                return 1
            print(n)
        elif a.cmd == "pull":
            area, film, v = parse_ref(a.ref)
            if st.pull(area, film, a.dir, v, renders=a.renders, media=not a.no_media) is None:
                print(f"[store] {ref_text(area, film, v)} has no versions")
                return 0 if a.if_exists else 1
        elif a.cmd == "resume":
            area, film, _ = parse_ref(a.ref)
            if st.resume(area, film, a.dir, media=not a.no_media) is None:
                return 1
        elif a.cmd == "push":
            area, film, _ = parse_ref(a.ref)
            base = None
            if a.base:
                ba, bf, bv = parse_ref(a.base)
                base = st.record(ba, bf, bv)
                if base is None:
                    raise NotFound(f"{a.base} does not exist")
                if a.fresh:
                    base = link_only(base)
            st.push(a.dir, area, film, by=a.by, what=a.what, base=base, renders=not a.no_renders, note=a.note)
        elif a.cmd == "verify":
            area, film, v = parse_ref(a.ref)
            problems = st.verify(area, film, a.dir, v, download=a.download)
            for p in problems:
                print(p)
            print("identical" if not problems else f"{len(problems)} difference(s)")
            return 1 if problems else 0
        elif a.cmd in ("promote", "copy"):
            sa, sf, sv = parse_ref(a.src)
            da, df, _ = parse_ref(a.dst)
            if a.cmd == "promote" and da != "films":
                raise StoreError(400, "promote makes a version of an official film: give films/<id>")
            st = respecting_lock(st)
            if a.cmd == "promote" and sa == "experiments":
                n = st.promote(sf, df, by, sv)
            else:
                n = st.transfer(sa, sf, da, df, by, sv, new_only=a.cmd == "copy")
            print(f"{ref_text(da, df, n)}")
        elif a.cmd == "restore":
            area, film, v = parse_ref(a.ref)
            if not v:
                raise StoreError(400, "say which version: films/<id>@N")
            print(ref_text(area, film, respecting_lock(st).restore(area, film, v, by)))
        elif a.cmd == "previews":
            from . import previews
            failed = []
            for ref in a.refs:
                area, film, v = parse_ref(ref)
                failed += [f"{area}/{film}: {n}" for n in previews.ensure(st, area, film, v or None)[1]]
            if failed:
                raise StoreError(500, "no preview made for " + ", ".join(failed))
        elif a.cmd == "story":
            area, film, _ = parse_ref(a.ref)
            with open(a.file, encoding="utf-8") as f:
                text = f.read()
            print(ref_text(area, film, respecting_lock(st).set_story(area, film, text, by, a.file)))
        elif a.cmd == "take":
            from .webapp import takes as T  # the Drive Library's Restore, by beat (paperwing/webapp/takes.py)
            from .webapp.model import BadRequest
            area, film, _ = parse_ref(a.ref)
            try:
                n = T.put_back(respecting_lock(st), area, film, T.parse_picks(a.picks), by)
            except BadRequest as e:
                raise StoreError(400, str(e))
            print(ref_text(area, film, n) if n else f"[store] {ref_text(area, film, None)}: every beat already has "
                  "those takes; nothing saved")
        elif a.cmd == "mark":
            area, film, _ = parse_ref(a.ref)
            print(ref_text(area, film, st.mark(area, film, by, a.verdict, a.note)))
        elif a.cmd == "archive":
            r = st.archive(a.dir, a.name, by)
            print(f"{ARCHIVE}/{a.name}/: {r['files']} files, {len(r['saved'])} saved, {len(r['kept'])} already there "
                  "with the same bytes")
        elif a.cmd == "unarchive":
            print(f"{ARCHIVE}/{a.name}/: {st.unarchive(a.name, a.dir)} files written to {a.dir}, every sha256 checked")
    except StoreError as e:
        print(f"[store] {e.message}", file=sys.stderr)
        return 2
    except Exception as e:  # anything else is also "could not tell": never exit 1, which `exists` uses for "none"
        import traceback
        traceback.print_exc()
        print(f"[store] {e!r}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
