"""Reviews, takes and the Golden Master: what the studio at /studio/ adds around Paperwing's pipeline
(docs/ARCHITECTURE.md, "The studio"). Everything here is for films in the bucket (STUDIO_STORE=gcs) and only ever adds
objects; nothing is replaced or deleted.

Takes      A take is one rendered keyframe or clip of a scene, named by its content (the first 12 hex digits of its
           sha256), so a re-render under the same file name is a new take. A film's takes are found in its versions:
           every version record lists its files, and every version's project.json says which file each scene used.
           `takes()` reads them once per version (records never change) and keeps, for each take, the scene fields
           to put back when you choose it again (`use_take`).

Reviews    A review is the studio's verdict on one take: approved, or retake (with a note and notes pinned to points of
           the clip). Each is its own small object, <area>/<film>/reviews/<time>-<random>.json, with the review in
           its metadata as well, so one listing reads them all. They are not part of a version: a run in progress
           cannot overwrite them, and approving takes makes no versions. The newest review of a take is its review.
           A retake is a mark: the next Run (`apply_retakes`) clears the marked keyframes and clips first, so the
           pipeline makes them again, and the film keeps the old take until then.

Golden     The version people get. Publishing copies that version's rendered films into
Master     films/<film>/masters/<NNNNNN>/ and writes films/<film>/masters/<NNNNNN>.json (both create-only), so a later
           render cannot change what was published. The newest master is the current one.
"""
from __future__ import annotations

import json
import os
import posixpath
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from .. import gcs as G
from .. import store as S
from .model import KnobError, clear_asset

KINDS = ("keyframe", "clip")
FIELD = {"keyframe": "keyframeImage", "clip": "videoClipUrl"}
# the scene fields that belong to a take: what choosing it again puts back
TAKE_FIELDS = {
    "keyframe": ["keyframeImage", "lastResolvedReferenceMode", "keyframeStatus", "keyframeError"],
    "clip": ["videoClipUrl", "videoDurationSec", "videoRenderedNarrationText", "videoInteractionId", "videoStatus",
             "motionMode", "videoError"],
}
# what the take was made from, shown beside it
SHOWN = {"keyframe": ["visualPrompt", "characterIds", "referenceMode", "backgroundTone"],
         "clip": ["motionPrompt", "narrationText", "durationSec"]}
STATUSES = ("approved", "retake")
NOTE_MAX = 2000
NOTES_MAX = 20
META_MAX = 7000  # bytes of review metadata (Cloud Storage allows 8 KiB of custom metadata per object)


def take_id_of(entry: dict | None) -> str | None:
    sha = (entry or {}).get("sha256")
    return sha[:12] if isinstance(sha, str) and len(sha) >= 12 else None


def current_takes(rec: dict, project: dict) -> dict:
    """{sceneId: {"keyframe": takeId|None, "clip": takeId|None}} for a version record and its project."""
    files = rec.get("files") or {}
    out = {}
    for s in project.get("scenes") or []:
        out[s.get("id")] = {k: take_id_of(files.get(s.get(FIELD[k]))) for k in KINDS}
    return out


# ----------------------------------------------------------------------------------------------- takes


class Takes:
    """A film's takes, from its versions. Cached per (area, film, latest version): a new version adds what it adds."""

    def __init__(self, st: S.Store):
        self.st = st
        self._cache: dict[tuple, dict] = {}
        self._lock = threading.Lock()

    def index(self, area: str, film: str) -> dict:
        hist = self.st.history(area, film)
        if not hist:
            return {}
        key = (area, film, hist[-1]["version"])
        with self._lock:
            got = self._cache.get(key)
        if got is not None:
            return got
        with ThreadPoolExecutor(max_workers=8) as ex:
            recs = list(ex.map(lambda h: self.st.record(area, film, h["version"]), hist))
        out: dict[str, dict] = {}
        for rec in recs:
            if not rec:
                continue
            try:
                p = json.loads((rec.get("records") or {}).get("project.json") or "{}")
            except ValueError:
                continue
            files = rec.get("files") or {}
            for s in p.get("scenes") or []:
                sid = s.get("id")
                for kind in KINDS:
                    rel = s.get(FIELD[kind])
                    e = files.get(rel) if isinstance(rel, str) else None
                    tid = take_id_of(e)
                    if not tid:
                        continue
                    lst = out.setdefault(sid, {"keyframe": [], "clip": []})[kind]
                    seen = next((t for t in lst if t["id"] == tid), None)
                    if seen:
                        seen["lastVersion"] = rec["version"]
                        continue
                    lst.append({"id": tid, "rel": rel, "object": e["object"], "sha256": e["sha256"],
                                "generation": e.get("generation"), "bytes": e.get("bytes"), "mtime": e.get("mtime"),
                                "version": rec["version"], "lastVersion": rec["version"], "saved": rec.get("saved"),
                                "by": rec.get("by"),
                                "fields": {f: s.get(f) for f in TAKE_FIELDS[kind] if s.get(f) is not None},
                                "shown": {f: s.get(f) for f in SHOWN[kind] if s.get(f) is not None}})
        with self._lock:
            if len(self._cache) > 200:
                self._cache.clear()
            self._cache[key] = out
        return out


def public_take(t: dict, url: str | None) -> dict:
    return {k: v for k, v in t.items() if k not in ("object", "sha256", "generation")} | {"url": url}


def use_take(folder, project: dict, takes: dict, scene_id: str, kind: str, take_id: str) -> dict:
    """Put an earlier take back in the film: the scene's fields as they were with it, and its file in the version's
    file map (under a name of its own when the scene's file name now holds another take). -> the edit record."""
    if kind not in KINDS:
        raise KnobError(f"kind is one of {', '.join(KINDS)}")
    scene = next((s for s in project.get("scenes") or [] if s.get("id") == scene_id), None)
    if not scene:
        raise KnobError(f"no scene {scene_id!r}")
    t = next((x for x in (takes.get(scene_id) or {}).get(kind) or [] if x["id"] == take_id), None)
    if not t:
        raise KnobError(f"scene {scene.get('index', scene_id)} has no {kind} take {take_id!r}")
    files = folder.rec.setdefault("files", {})
    if take_id_of(files.get(scene.get(FIELD[kind]))) == take_id:
        return {}
    rel = t["rel"]
    held = files.get(rel)
    if held and take_id_of(held) != take_id:  # the name now holds another take: keep both
        stem, ext = os.path.splitext(rel)
        rel = f"{stem}.take-{take_id[:8]}{ext}"
    files[rel] = {"object": t["object"], "sha256": t["sha256"], "generation": t.get("generation"),
                  "bytes": t.get("bytes"), "mtime": t.get("mtime")}
    old = {f: scene.get(f) for f in TAKE_FIELDS[kind] if scene.get(f) is not None}
    for f in TAKE_FIELDS[kind]:
        scene.pop(f, None)
    scene.update({f: v for f, v in t["fields"].items()})
    scene[FIELD[kind]] = rel
    return {"t": time.time(), "target": "scene", "id": scene_id, "field": f"take:{kind}", "old": old,
            "new": {**t["fields"], FIELD[kind]: rel, "take": take_id, "fromVersion": t["version"]}}


# ----------------------------------------------------------------------------------------------- reviews


def _prefix(area: str, film: str) -> str:
    return f"{area}/{film}/reviews/"


def clean_review(body: dict) -> dict:
    """The review a request asks for, checked: {scene, kind, take, status, note, notes}."""
    scene, kind, take = body.get("scene"), body.get("kind"), body.get("take")
    if not isinstance(scene, str) or not scene or len(scene) > 200:
        raise KnobError("say which scene")
    if kind not in KINDS:
        raise KnobError(f"kind is one of {', '.join(KINDS)}")
    if not isinstance(take, str) or not take or len(take) > 64:
        raise KnobError("say which take")
    status = body.get("status")
    if status not in (None, *STATUSES):
        raise KnobError('status is "approved", "retake" or none')
    note = body.get("note") or ""
    if not isinstance(note, str) or len(note) > NOTE_MAX:
        raise KnobError(f"a note is text up to {NOTE_MAX} characters")
    notes = body.get("notes") or []
    if not isinstance(notes, list) or len(notes) > NOTES_MAX:
        raise KnobError(f"up to {NOTES_MAX} notes")
    pinned = []
    for n in notes:
        at, text = (n or {}).get("at"), (n or {}).get("text")
        if not isinstance(at, (int, float)) or isinstance(at, bool) or not 0 <= at <= 1 or not isinstance(text, str) \
                or not text.strip() or len(text) > 500:
            raise KnobError("a pinned note is {at: 0 to 1 (where in the clip), text: up to 500 characters}")
        pinned.append({"at": round(float(at), 4), "text": text.strip()})
    pinned.sort(key=lambda n: n["at"])
    return {"scene": scene, "kind": kind, "take": take, "status": status, "note": note.strip(), "notes": pinned}


def save_review(st: S.Store, area: str, film: str, review: dict, by: str) -> dict:
    """Add a review object (create-only). -> the review as stored."""
    S.check_id(area, film)
    now = time.time()
    rec = {**review, "by": by, "t": now}
    name = (f"{_prefix(area, film)}{time.strftime('%Y%m%dT%H%M%S', time.gmtime(now))}-{int(now * 1000) % 1000:03d}-"
            f"{uuid.uuid4().hex[:8]}.json")
    meta = {"scene": review["scene"], "kind": review["kind"], "take": review["take"], "status": review["status"] or "",
            "note": review["note"], "notes": json.dumps(review["notes"], ensure_ascii=False, separators=(",", ":")),
            "by": by, "t": f"{now:.3f}"}
    if len(json.dumps(meta, ensure_ascii=False).encode("utf-8")) > META_MAX:  # too long for metadata: the body has it
        meta = {k: meta[k] for k in ("scene", "kind", "take", "status", "by", "t")} | {"long": "1"}
    try:
        st.b.upload(name, json.dumps(rec, ensure_ascii=False).encode("utf-8"), create_only=True, metadata=meta)
    except G.PreconditionFailed:  # the name is this review's own (time and a random part): a retry found it landed
        pass
    return rec


def reviews(st: S.Store, area: str, film: str) -> dict:
    """{"<scene>|<kind>|<take>": review} — the newest review of every take."""
    S.check_id(area, film)
    items, _ = st.b.list(_prefix(area, film))
    out = {}
    for it in sorted(items, key=lambda i: i["name"]):
        m = it.get("metadata") or {}
        if m.get("long") == "1":
            try:
                r = st.b.read_json(it["name"])
            except G.StoreError:
                continue
        else:
            try:
                notes = json.loads(m.get("notes") or "[]")
            except ValueError:
                notes = []
            r = {"scene": m.get("scene"), "kind": m.get("kind"), "take": m.get("take"),
                 "status": m.get("status") or None, "note": m.get("note") or "", "notes": notes, "by": m.get("by"),
                 "t": float(m["t"]) if (m.get("t") or "").replace(".", "", 1).isdigit() else None}
        if r.get("scene") and r.get("kind") in KINDS and r.get("take"):
            out[f"{r['scene']}|{r['kind']}|{r['take']}"] = r
    return out


def review_counts(project: dict, current: dict, revs: dict) -> dict:
    """How many scenes wait for a look, are marked for a retake, or are approved: by their newest take (the clip if
    there is one, else the keyframe). Once the film has clips, a scene without one is "missing": the next run makes it,
    and there is nothing to look at until then."""
    counts = {"waiting": 0, "retake": 0, "approved": 0, "missing": 0, "scenes": 0}
    clips = any((current.get(s.get("id")) or {}).get("clip") for s in project.get("scenes") or [])
    for s in project.get("scenes") or []:
        cur = current.get(s.get("id")) or {}
        kind = "clip" if cur.get("clip") else "keyframe" if cur.get("keyframe") else None
        if not kind:
            continue
        counts["scenes"] += 1
        r = revs.get(f"{s.get('id')}|{kind}|{cur[kind]}") or {}
        retake = r.get("status") == "retake" or (
            kind == "clip" and (revs.get(f"{s.get('id')}|keyframe|{cur.get('keyframe')}") or {}).get("status") == "retake")
        if not retake and kind == "keyframe" and clips:
            counts["missing"] += 1
            continue
        counts["retake" if retake else "approved" if r.get("status") == "approved" else "waiting"] += 1
    return counts


def pending_retakes(project: dict, current: dict, revs: dict) -> list[tuple[str, str]]:
    """(sceneId, kind) for every current take marked for a retake. A keyframe retake takes its clip with it."""
    out = []
    for s in project.get("scenes") or []:
        sid, cur = s.get("id"), current.get(s.get("id")) or {}
        kf = cur.get("keyframe") and (revs.get(f"{sid}|keyframe|{cur['keyframe']}") or {}).get("status") == "retake"
        cl = cur.get("clip") and (revs.get(f"{sid}|clip|{cur['clip']}") or {}).get("status") == "retake"
        if kf:
            out.append((sid, "keyframe"))
        if cl or (kf and cur.get("clip")):
            out.append((sid, "clip"))
    return out


def apply_retakes(project: dict, marked: list[tuple[str, str]]) -> list[dict]:
    """Clear the marked keyframes and clips so the pipeline makes them again. -> edit records."""
    return [clear_asset(project, kind, sid) for sid, kind in marked]


# ----------------------------------------------------------------------------------------------- Golden Master


def _masters_prefix(film: str) -> str:
    return f"films/{film}/masters/"


def masters(st: S.Store, film: str) -> list[dict]:
    """Every Golden Master of a film, oldest first: {master, version, saved, by, note, object}."""
    S.check_id("films", film)
    items, _ = st.b.list(_masters_prefix(film), delimiter="/")
    out = []
    for it in items:
        base = posixpath.basename(it["name"])
        if not base.endswith(".json") or not base[:-5].isdigit():
            continue
        m = it.get("metadata") or {}
        out.append({"master": int(base[:-5]), "version": int(m["version"]) if (m.get("version") or "").isdigit()
                    else None, "saved": m.get("saved"), "by": m.get("by"), "note": m.get("note") or "",
                    "object": it["name"]})
    return sorted(out, key=lambda m: m["master"])


def master_record(st: S.Store, film: str, n: int | None = None) -> dict | None:
    ms = masters(st, film)
    if not ms:
        return None
    m = ms[-1] if n is None else next((x for x in ms if x["master"] == n), None)
    if not m:
        return None
    try:
        return {**st.b.read_json(m["object"]), "count": len(ms)}
    except G.NotFound:
        return None


def publish(st: S.Store, film: str, version: int, by: str, note: str = "") -> dict:
    """Make a version of a film the Golden Master: copy its rendered films (as that version recorded them) into
    films/<film>/masters/<n>/ and write the master's record. Refused if the version has no render, or if its render
    was replaced by a later one (render that version again first).

    A publish that stopped after its copies (the function's time ran out before masters/<n>.json) leaves
    masters/<n>/ behind without a record. The next publish may take the same number: a copy already there is used
    only if it holds the same bytes (md5 and size), otherwise the number is skipped, so a master never records one
    version while holding another's film. Copies name the source generation the version recorded; the record carries
    a publish id, so a write whose reply was lost is not published again under the next number."""
    S.check_id("films", film)
    rec = st.record("films", film, version)
    if rec is None:
        raise G.NotFound(f"{film} has no version {version}")
    renders = {n: e for n, e in (rec.get("renders") or {}).items() if n.lower().endswith((".mp4", ".webm"))}
    if not renders:
        raise KnobError(f"version {version} has no rendered film; render it before publishing")
    replaced = KnobError(f"a rendered film of version {version} was replaced by a later render; publish the latest "
                         "version or render this one again")
    metas = {}
    for name, e in renders.items():
        meta = st.b.meta(e["object"])
        if not meta or (e.get("generation") and str(meta.get("generation")) != str(e["generation"])):
            raise replaced
        metas[name] = meta
    publish_id = uuid.uuid4().hex
    ms = masters(st, film)
    n = (ms[-1]["master"] if ms else 0) + 1
    for _ in range(8):
        folder = f"{_masters_prefix(film)}{n:06d}/"

        def one(item):
            name, e = item
            dst, src = folder + name, metas[name]
            gen = e.get("generation") or src.get("generation")
            try:
                res = st.b.copy(e["object"], dst, create_only=True, source_generation=gen)
            except G.NotFound:  # the render changed since it was checked
                raise replaced
            except G.PreconditionFailed:  # left by a publish that stopped: use it only if it is the same film
                res = st.b.meta(dst) or {}
                if (res.get("md5Hash"), str(res.get("size"))) != (src.get("md5Hash"), str(src.get("size"))):
                    return name, None
            return name, {"object": dst, "generation": str(res.get("generation") or ""), "bytes": e.get("bytes"),
                          "sha256": e.get("sha256"), "from": e["object"]}
        with ThreadPoolExecutor(max_workers=4) as ex:
            copied = dict(ex.map(one, sorted(renders.items())))
        if any(v is None for v in copied.values()):  # masters/<n>/ holds another film: skip the number
            n += 1
            continue
        saved = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        try:
            p = json.loads(rec["records"].get("project.json") or "{}")
        except ValueError:
            p = {}
        body = {"master": n, "film": film, "version": version, "saved": saved, "by": by, "note": note,
                "title": p.get("title"), "nativeTitle": p.get("nativeTitle"), "renders": copied,
                "versionSaved": rec.get("saved")}
        name = f"{_masters_prefix(film)}{n:06d}.json"
        try:
            st.b.upload(name, json.dumps(body, ensure_ascii=False).encode("utf-8"), create_only=True,
                        metadata={"version": str(version), "saved": saved, "by": by, "note": note[:300],
                                  "publishId": publish_id})
        except G.PreconditionFailed:
            got = (st.b.meta(name) or {}).get("metadata") or {}
            if got.get("publishId") == publish_id:  # ours: the reply was lost and the write retried
                return body
            ms = masters(st, film)  # someone published at the same moment: take the next number
            n = max(n, ms[-1]["master"] if ms else 0) + 1
            continue
        return body
    raise S.Conflict("could not find a free Golden Master number; try again")


__all__ = ["KINDS", "Takes", "apply_retakes", "clean_review", "current_takes", "master_record", "masters",
           "pending_retakes", "public_take", "publish", "review_counts", "reviews", "save_review", "take_id_of",
           "use_take"]
