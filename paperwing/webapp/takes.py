"""A scene's takes: every keyframe and clip it has had, found in the film's versions (Paperwing's Drive Library over
the bucket, cloud_library.py, shows them and puts one back).

A take is one rendered keyframe or clip of a scene, named by its content (the first 12 hex digits of its sha256), so a
re-render under the same file name is a new take. Every version record lists its files, and every version's
project.json says which file each scene used. `Takes` reads them once per version (records never change) and keeps,
for each take, the scene fields to put back when it is chosen again (`use_take`). Nothing is replaced or deleted:
putting a take back is a new version.
"""
from __future__ import annotations

import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from .. import store as S
from .model import BadRequest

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


def use_take(folder, project: dict, takes: dict, scene_id: str, kind: str, take_id: str) -> dict:
    """Put an earlier take back in the film: the scene's fields as they were with it, and its file in the version's
    file map (under a name of its own when the scene's file name now holds another take). -> the edit record."""
    if kind not in KINDS:
        raise BadRequest(f"kind is one of {', '.join(KINDS)}")
    scene = next((s for s in project.get("scenes") or [] if s.get("id") == scene_id), None)
    if not scene:
        raise BadRequest(f"no scene {scene_id!r}")
    t = next((x for x in (takes.get(scene_id) or {}).get(kind) or [] if x["id"] == take_id), None)
    if not t:
        raise BadRequest(f"scene {scene.get('index', scene_id)} has no {kind} take {take_id!r}")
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


# ------------------------------------------------------------------------------------- put back by beat


def parse_picks(words) -> list[tuple[int, int, bool]]:
    """["9@1", "13@2k"] -> [(9, 1, False), (13, 2, True)]: beat 9's clip as version 1 had it, beat 13's clip and the
    keyframe it opened on as version 2 had them (a "k" after the version)."""
    out = []
    for w in (x for word in words for x in str(word).replace(",", " ").split()):
        beat, _, ver = w.partition("@")
        kf = ver.endswith("k")
        ver = ver[:-1] if kf else ver
        if not (beat.isascii() and beat.isdigit() and ver.isascii() and ver.isdigit() and int(beat) and int(ver)):
            raise BadRequest(f"not a beat and a version: {w!r} (e.g. 9@1: beat 9's clip as version 1 had it; 9@1k: "
                             "its clip and keyframe)")
        out.append((int(beat), int(ver), kf))
    beats = [b for b, _, _ in out]
    dup = sorted({b for b in beats if beats.count(b) > 1})
    if dup:
        raise BadRequest(f"beat {', '.join(map(str, dup))} is given twice")
    return out


def put_back(st: S.Store, area: str, film: str, picks: list[tuple[int, int, bool]], by: str) -> int | None:
    """Put each (beat, version, keyframe) pick's clip back in the film, and with keyframe also the keyframe it opened
    on in that version, as the Drive Library's Restore does one take: the film's next version, or None if every beat
    already has them. The keyframe keeps the beat's opening check honest (the free review compares a clip's first
    frames with the beat's keyframe) and gives a later retake of the beat the picture this clip was made from; the
    beat's visual prompt is left as it is, so no run draws it again. For a Claude session or the workflow's take task, which
    choose the best clip each beat has had after rounds of retakes. The film is not rendered again here: the next run
    (or the studio's export) renders it with these clips."""
    from .bucket import BucketFolder  # the site's own version of a film (bucket.py imports this module's peers)
    for _ in range(2):
        rec = st.record(area, film)
        if not rec:
            raise BadRequest(f"{area}/{film} has no versions")
        folder = BucketFolder(st, area, film, rec)
        project = folder.load()
        idx = Takes(st).index(area, film)
        by_index = {s.get("index"): s for s in project.get("scenes") or []}
        edits, said = [], []
        for beat, version, with_keyframe in picks:
            scene = by_index.get(beat)
            if not scene:
                raise BadRequest(f"{area}/{film} has no beat {beat}")
            old = st.record(area, film, version)
            if not old:
                raise BadRequest(f"{area}/{film} has no version {version}")
            then = next((s for s in json.loads((old.get("records") or {}).get("project.json") or "{}").get("scenes")
                         or [] if s.get("id") == scene.get("id")), None)
            take = take_id_of((old.get("files") or {}).get((then or {}).get(FIELD["clip"])))
            if not take:
                raise BadRequest(f"beat {beat} had no clip in version {version}")
            made = [use_take(folder, project, idx, scene["id"], "clip", take)]
            if with_keyframe:
                kf = take_id_of((old.get("files") or {}).get((then or {}).get(FIELD["keyframe"])))
                if not kf:
                    raise BadRequest(f"beat {beat} had no keyframe in version {version}")
                made.append(use_take(folder, project, idx, scene["id"], "keyframe", kf))
            made = [e for e in made if e]
            if made:
                edits += made
                said.append(f"{beat} from v{version}" + (" (with its keyframe)" if with_keyframe else ""))
        if not edits:
            return None
        try:
            folder.save(project, edits, by=by, what="clips put back: beat " + ", ".join(said))
        except S.Conflict:
            continue
        return folder.saved["version"]
    raise S.Conflict("the film changed twice while putting the clips back (a run may be saving); try again")
