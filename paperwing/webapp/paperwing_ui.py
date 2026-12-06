"""Paperwing's own screens on the hosted site (paperwing/ui, at /paperwing/), over the bucket.

- `stories`: the Library. One project per story in Paperwing's own order: its pilots as paperwing/pilots.json lists
  them (the newest film of each, or the pilot as Paperwing ships it when there is no film yet, e.g. the caterpillar),
  then the other films, newest first. Media references become links the browser can load, and each project carries
  `storyvidStorage` (overrides/StoragePanel.tsx, overrides/projectStorage.ts): its folder key, its version, the
  latest version, and whether this visitor may save.
- `versions`: a story's versions, newest first (the versions page, overrides/VersionsPage.tsx), and the experiments
  that started from it.
- `project`: one version of a story, for the pipeline. Any version but the latest opens read-only.
- `save`: what the screens hand to their own saveProjectToDb becomes the film's next version. Links go back to the
  references they were made from (a signed link to the film's media file, Paperwing's pilot art). The first save of
  a pilot that has no film yet creates the film.

Each save records the browser session (`session`) and an optional name (`label`); the versions page groups one
session's saves into one row.
"""
from __future__ import annotations

import json
import posixpath
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from .. import store as S
from ..gcs import StoreError
from ..studio import pilot_projects
from .bucket import BucketFolder, key_of
from .model import PILOT_PREFIX, media_refs, newest_runs, summary, with_media_urls

ADDED = ("storyvidFolder", "storyvidStorage")  # what this site adds to a project; never saved
GCS_HOST = "storage.googleapis.com"
LABEL_MAX = 120


class BadSave(Exception):
    def __init__(self, status: int, message: str, **extra):
        super().__init__(message)
        self.status, self.message, self.extra = status, message, extra


def map_media(p: dict, fn) -> dict:
    """A copy of the project with fn applied to every media field (the fields media_refs reads)."""
    p = json.loads(json.dumps(p))

    def one(d: dict, k: str):
        if isinstance(d, dict) and isinstance(d.get(k), str) and d[k]:
            d[k] = fn(d[k])
    for k in ("referenceSheetImage", "coverImage", "musicAudio"):
        one(p, k)
    tracks = p.get("masterNarrationTracks")
    if isinstance(tracks, dict):
        for k in list(tracks):
            one(tracks, k)
    for c in p.get("characters") or []:
        one(c, "referenceSheetImage")
    for s in p.get("scenes") or []:
        for k in ("narrationAudio", "keyframeImage", "videoClipUrl"):
            one(s, k)
    for cue in (p.get("musicCues") or {}).values():
        one(cue, "audio")
    return p


def film_id_for(project: dict) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(project.get("slug") or project.get("title") or "story").lower()).strip("_")
    return ("pw_" + (slug or "story"))[:60]


class PaperwingUI:
    def __init__(self, app):
        self.app = app

    # ------------------------------------------------------------------ links
    def raw_pilot_prefix(self) -> str:
        return self.app.pilot_url("x")[:-1]  # .../paperwing/pilot_assets/

    def links(self, f: BucketFolder | None, p: dict) -> dict:
        if f is None:  # a pilot as Paperwing ships it: only its bundled art
            return with_media_urls(p, lambda rel: self.app.pilot_url(posixpath.basename(rel.split("?")[0]))
                                   if rel.startswith(PILOT_PREFIX) else rel)
        f.media_urls(media_refs(p))
        return with_media_urls(p, lambda rel: f.media_url(rel))

    def refs_back(self, f: BucketFolder | None, p: dict) -> dict:
        """Undo `links`: every media link goes back to the reference it was made from."""
        bucket = self.app.st.b.name
        by_object = {}
        if f is not None:
            for m in ("files", "renders"):
                for rel, e in (f.rec.get(m) or {}).items():
                    by_object[e.get("object")] = rel
        raw = self.raw_pilot_prefix()
        raw_any = raw.split("/paperwing/pilot_assets/")[0].rsplit("/", 1)[0] + "/"  # any commit of the repo

        def back(v: str) -> str:
            if v.startswith(PILOT_PREFIX):
                return v
            if v.startswith("data:"):
                raise BadSave(400, "This change carries a picture or sound made in the browser; saving those is not "
                                   "supported yet.")
            if v.startswith(raw_any) and "/paperwing/pilot_assets/" in v:
                return PILOT_PREFIX + posixpath.basename(urllib.parse.urlsplit(v).path)
            u = urllib.parse.urlsplit(v)
            if u.scheme == "https" and u.netloc == GCS_HOST and u.path.startswith(f"/{bucket}/"):
                obj = urllib.parse.unquote(u.path[len(bucket) + 2:])
                rel = by_object.get(obj)
                if rel is None:
                    raise BadSave(400, f"{obj} is not one of this film's files.")
                return rel
            return v  # a reference already (or a link from elsewhere): kept as it is
        return map_media(p, back)

    # ------------------------------------------------------------------ the Library
    def storage(self, f: BucketFolder | None, p: dict, role: str | None, latest: int | None = None) -> dict:
        can = self.app.can_edit(role)
        if f is None:
            return {"where": "template", "key": None, "film": film_id_for(p), "version": 0, "latest": 0,
                    "canSave": can, "canEdit": can, "readOnly": not can, "projectId": p.get("id"), "films": []}
        latest = f.version if latest is None else latest
        info = self.app.storage_info(f, p)
        # Saves go on top of a film's newest version: an older one, or an experiment (promote it instead), is read-only.
        ok = can and f.version == latest and f.area == "films"
        return {**info, "key": f.key, "latest": latest, "canSave": ok, "canEdit": can, "readOnly": not ok,
                "projectId": p.get("id"),
                "label": f.rec.get("label"),
                "usd": round(S.usd_of(f.rec), 4)}

    def dress(self, f: BucketFolder | None, p: dict, role, latest: int | None = None) -> dict:
        out = self.links(f, p)
        out["storyvidFolder"] = f.key if f else None
        out["storyvidStorage"] = self.storage(f, p, role, latest)
        if f is not None:
            # Drive is off here; if it is ever turned on, these must not land on AI Studio's archives. The film's own
            # archiveRef goes back on save.
            out["storyvidStorage"]["archiveRef"] = p.get("archiveRef")
            out["archiveRef"] = {"series": "storyvid", "project": f.key, "autoSave": False}
        return out

    def stories(self, role) -> dict:
        app = self.app
        got, _ = app.all_folders(("films",))
        folders = {f.key: f for f in got}

        def one(f):
            try:
                return summary(f)
            except (OSError, ValueError, KeyError, StoreError) as e:
                return {"key": f.key, "error": str(e)}
        with ThreadPoolExecutor(max_workers=8) as ex:
            items = list(ex.map(one, folders.values()))
        films = []
        for it in newest_runs(items):
            f = folders[it["key"]]
            films.append((f, f.load()))
        by_pilot = {p.get("id"): (f, p) for f, p in films}
        out = []
        for pilot in pilot_projects():  # Paperwing's own order
            f, p = by_pilot.pop(pilot["id"], (None, pilot))
            out.append((f, p))
        rest = [(f, p) for f, p in films if p.get("id") not in {q.get("id") for _, q in out}]
        rest.sort(key=lambda fp: -(fp[1].get("updatedAt") or 0))
        out += rest
        ids, projects = set(), []
        for f, p in out:
            d = self.dress(f, p, role)
            if not d.get("id") or d["id"] in ids:
                d["id"] = f"{d.get('id') or 'project'}-{f.key if f else 'template'}"
            ids.add(d["id"])
            projects.append(d)
        return {"projects": projects, "readOnly": not app.can_edit(role)}

    # ------------------------------------------------------------------ versions
    def versions(self, key: str) -> dict:
        f = self.app.folder(key)
        if not isinstance(f, BucketFolder):
            raise BadSave(404, "no such film")
        hist = list(reversed(self.app.st.history(f.area, f.film)))
        exps = []
        if f.area == "films":
            def origin(name):
                try:
                    first = self.app.st.record("experiments", name, 1) or {}
                except StoreError:
                    return None
                par = first.get("parent") or {}
                return name if par.get("area") == "films" and par.get("film") == f.film else None
            names = self.app.st.films("experiments")
            with ThreadPoolExecutor(max_workers=8) as ex:
                mine = [n for n in ex.map(origin, names) if n]
            for name in mine:
                h = self.app.st.history("experiments", name)
                if h:
                    last = h[-1]
                    exps.append({"key": key_of("experiments", name), "film": name, "versions": len(h), **{
                        k: last.get(k) for k in ("version", "saved", "by", "what", "usd", "beats", "clips",
                                                 "verdict", "note")}})
            exps.sort(key=lambda e: e.get("saved") or "", reverse=True)
        return {"key": f.key, "area": f.area, "film": f.film, "latest": f.version, "versions": hist,
                "experiments": exps}

    def project(self, key: str, version: int | None, role) -> dict:
        app = self.app
        f = app.folder(key)
        if not isinstance(f, BucketFolder):
            raise BadSave(404, "no such film")
        latest = f.version
        if version is not None and version != latest:
            rec = app.st.record(f.area, f.film, version)
            if rec is None:
                raise BadSave(404, f"{key} has no version {version}")
            f = BucketFolder(app.st, f.area, f.film, rec, app.pilot_url)
        return {"project": self.dress(f, f.load(), role, latest)}

    # ------------------------------------------------------------------ saves
    def save(self, body: dict, role) -> dict:
        app = self.app
        if not app.can_edit(role):
            raise BadSave(403 if role else 401, app.read_only_reason(role) or "Sign in with the studio password to save.")
        project = body.get("project")
        if not isinstance(project, dict) or not isinstance(project.get("scenes"), list):
            raise BadSave(400, "no project to save")
        key = body.get("key") or None
        session = str(body.get("session") or "")[:40]
        label = str(body.get("label") or "").strip()[:LABEL_MAX]
        force = bool(body.get("force"))
        storage = project.get("storyvidStorage") or {}
        project = {k: v for k, v in project.items() if k not in ADDED}
        if storage.get("projectId"):
            project["id"] = storage["projectId"]  # the Library may have renamed a duplicate id
        if "archiveRef" in storage:
            if storage["archiveRef"] is None:
                project.pop("archiveRef", None)
            else:
                project["archiveRef"] = storage["archiveRef"]
        if key is None:
            return self._create(project, session, label)
        f = app.folder(key, fresh=True)
        if not isinstance(f, BucketFolder):
            raise BadSave(404, "no such film")
        if f.area != "films":
            raise BadSave(400, "An experiment is not edited here: promote it into its film first.")
        base = body.get("base")
        if base != f.version:
            raise BadSave(409, f"Version {f.version} of this film was saved after the one open here "
                               f"(version {base}); reload to see it.", latest=f.version)
        try:
            active = app.active_run(key, fresh=True)
        except Exception as e:  # GitHub is unreachable: a run might be about to save over this, so do not guess
            raise BadSave(503, f"Could not check whether a run of this film is going ({e}); try again in a minute.")
        if active:
            raise BadSave(409, "A run of this film is going; its save comes first, so edits wait until it finishes.",
                          job=app.run_view(active, key))
        new = self.refs_back(f, project)
        old = json.loads(f.rec["records"]["project.json"])
        what = describe(old, new)
        if not what and not label and not force:
            return {"key": f.key, "version": f.version, "changed": False, "saved": f.rec.get("saved")}
        rec = {"records": dict(f.rec.get("records") or {}), "files": dict(f.rec.get("files") or {}),
               "renders": dict(f.rec.get("renders") or {})}
        for k in ("note", "verdict"):
            if f.rec.get(k):
                rec[k] = f.rec[k]
        rec["records"]["project.json"] = json.dumps(new, ensure_ascii=False, indent=1)
        if session:
            rec["session"] = session
        if label:
            rec["label"] = label
        what = what or ("named: " + label if label else "saved")
        try:
            n = app.st.save(f.area, f.film, rec, f.version, by="studio", what=what, exact=True,
                            commit=S.run_context()["commit"])
        except S.Conflict as e:
            raise BadSave(409, str(e), latest=app.st.latest_number(f.area, f.film))
        return {"key": f.key, "version": n, "changed": True, "saved": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                                                    time.gmtime()), "what": what,
                "label": label}

    def _create(self, project: dict, session: str, label: str) -> dict:
        app = self.app
        film = film_id_for(project)
        if not app._listed(film):
            raise BadSave(400, f"{film} is not among the films this site lists (STUDIO_FOLDERS).")
        if app.st.latest_number("films", film):
            raise BadSave(409, f"{film} exists already; reload to open it.", key=film)
        new = self.refs_back(None, project)
        rec = {"records": {"project.json": json.dumps(new, ensure_ascii=False, indent=1)}, "files": {},
               "renders": {}}
        if session:
            rec["session"] = session
        if label:
            rec["label"] = label
        try:
            n = app.st.save("films", film, rec, 0, by="studio", what="first saved in the studio", exact=True,
                            commit=S.run_context()["commit"])
        except S.Conflict:
            raise BadSave(409, f"{film} was created meanwhile; reload to open it.", key=film)
        return {"key": key_of("films", film), "version": n, "changed": True, "created": True,
                "saved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "what": "first saved in the studio"}


SCENE_WORDS = {"narrationText": "words", "translationText": "translation", "visualPrompt": "picture prompt",
               "motionPrompt": "motion prompt", "keyframeImage": "keyframe", "videoClipUrl": "clip",
               "narrationAudio": "voice"}


def describe(old: dict, new: dict) -> str:
    """What changed, in a few words ("scene 3: words, motion prompt; style"), or "" if nothing did."""
    skip = {"updatedAt"}
    parts = []
    os_, ns = old.get("scenes") or [], new.get("scenes") or []
    if len(os_) != len(ns):
        parts.append(f"scenes {len(os_)} → {len(ns)}")
    for i, (a, b) in enumerate(zip(os_, ns), 1):
        if a == b:
            continue
        keys = sorted({k for k in set(a) | set(b) if a.get(k) != b.get(k)})
        words = list(dict.fromkeys(SCENE_WORDS.get(k, k) for k in keys))
        parts.append(f"scene {i}: " + ", ".join(words[:4]) + (" …" if len(words) > 4 else ""))
    top = sorted(k for k in set(old) | set(new) if k not in skip | {"scenes"} and old.get(k) != new.get(k))
    named = {"styleProfile": "style", "characters": "cast", "sourceText": "story", "musicCues": "music",
             "musicAudio": "music"}
    tops = list(dict.fromkeys(named.get(k, k) for k in top))
    if tops:
        parts.append(", ".join(tops[:5]) + (" …" if len(tops) > 5 else ""))
    text = "; ".join(parts[:4]) + ("; …" if len(parts) > 4 else "")
    return text[:S.META_TEXT]


__all__ = ["BadSave", "PaperwingUI", "describe", "film_id_for", "map_media"]
