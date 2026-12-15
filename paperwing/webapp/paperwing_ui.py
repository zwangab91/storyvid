"""Paperwing's own screens on the hosted site (paperwing/ui, at /paperwing/), over the bucket.

A film's versions are deliberate: Sync or Save Version in the screens (`commit`), a run's end, a restore, a
promotion. Every change in the screens is kept automatically in the film's working draft (`save`), one object that
each change replaces (store.Store.draft_object, under renders/drafts/), until Sync or Save Version makes the draft
the next version or Discard drops it. A draft remembers the version it started from (`base`); if a version is saved
after that (a run), Sync or Save Version asks before putting the draft on top of it ("stale").

- `stories`: the Library. One project per story in Paperwing's own order: its pilots as paperwing/pilots.json lists
  them (the newest film of each, or the pilot as Paperwing ships it when there is no film yet, e.g. the caterpillar),
  then the other films, newest first; a film with unsaved changes comes as its draft. Media references become links
  the browser can load, and each project carries `storyvidStorage` (overrides/projectStorage.ts,
  overrides/cloudArchive.ts): its folder key, the version it is (or its draft started from), the latest version,
  whether it is a draft, the draft's generation (every write names the one it replaces, so two windows cannot
  silently overwrite each other) and whether this visitor may edit it.
- `versions`: a story's versions, newest first (the versions page, overrides/VersionsPage.tsx), its draft, and the
  experiments that started from it.
- `project`: the story to edit (its draft, or its latest version), or one version of it, read-only.
- `save`, `commit`, `discard`, `continue_from`: keep a change in the draft; save the draft as the next version (with
  an optional name); drop it; start a draft from an older version ("Continue from version N"). Links go back to the
  references they were made from (a signed link to the film's media file, Paperwing's pilot art). The first change to
  a pilot that has no film yet creates the film: version 1 is the pilot as Paperwing ships it, the change its draft.
"""
from __future__ import annotations

import json
import posixpath
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from .. import store as S
from ..gcs import PreconditionFailed, StoreError, _epoch
from ..studio import pilot_projects
from .bucket import BucketFolder, key_of
from .model import PILOT_PREFIX, locale_bundles, media_refs, newest_runs, summary, with_media_urls

ADDED = ("storyvidFolder", "storyvidStorage")  # what this site adds to a project; never saved
GCS_HOST = "storage.googleapis.com"
LABEL_MAX = 120
SIGNED = ("X-Goog-Signature=", "X-Goog-Credential=")  # a V4 signed link: never saved (it dies within 12 hours)
# fields that hold a media file wherever they appear (a language's own copy in audioLocales keeps the same names)
MEDIA_KEYS = {"referenceSheetImage", "coverImage", "musicAudio", "narrationAudio", "keyframeImage", "videoClipUrl",
              "audio"}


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
    for b in locale_bundles(p):
        tracks = b.get("masterNarrationTracks")
        if isinstance(tracks, dict):
            for k in list(tracks):
                one(tracks, k)
        for s in (b.get("scenes") or {}).values():
            one(s, "narrationAudio")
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

    def refs_back(self, f: BucketFolder | None, p: dict, added: dict | None = None) -> dict:
        """Undo `links`: every link to the film's files or to Paperwing's pilot art goes back to the reference it was
        made from, wherever it is in the project. `links` replaces a reference wherever its text appears, so a copy of
        it outside the media fields (a language's own copy in audioLocales, which holds the active language's voices a
        second time) comes back as a link too; and Paperwing's language switcher copies the live links in the browser.
        A link to a file a Generate button made (paperwing/service.py saves it under the film's media/ with its name
        in the project in its metadata) becomes that name, and its entry goes into `added` for the draft's file map.
        A signed link that is left over is refused: it would stop working within hours."""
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
                if rel is None and f is not None and added is not None:
                    rel = self._made_here(f, obj, added)
                    if rel:
                        by_object[obj] = rel
                if rel is None:
                    raise BadSave(400, f"{obj} is not one of this film's files.")
                return rel
            return v  # a reference already (or a link from elsewhere): kept as it is

        def walk(v, where: str, media: bool):
            if isinstance(v, dict):
                return {k: walk(x, f"{where}.{k}" if where else k,
                                k in MEDIA_KEYS or k == "masterNarrationTracks" or (media and where.endswith(
                                    "masterNarrationTracks"))) for k, x in v.items()}
            if isinstance(v, list):
                return [walk(x, f"{where}[{i}]", False) for i, x in enumerate(v)]
            if not isinstance(v, str) or not v:
                return v
            if v.startswith("data:"):
                return back(v) if media else v  # a file made in the browser is refused where a file goes
            if not v.startswith(("https://", "http://")):
                return v
            got = back(v)
            if any(s in got for s in SIGNED):
                raise BadSave(400, f"This change carries a link that stops working within hours ({where}); reload "
                                   "the story and make the change again.")
            return got
        return walk(map_media(p, back), "", False)

    def _made_here(self, f: BucketFolder, obj: str, added: dict) -> str | None:
        """The name in the project of a file the studio's Gemini service made for this film (paperwing/service.py
        Service.keep), from the file's metadata, checked against its object name (which holds its hash); None if obj is
        not one."""
        prefix = f"{f.area}/{f.film}/media/"
        if not obj.startswith(prefix):
            return None
        meta = self.app.st.b.meta(obj)
        md = (meta or {}).get("metadata") or {}
        rel, sha = md.get("rel"), md.get("sha256")
        if not (isinstance(rel, str) and isinstance(sha, str) and rel.startswith("media/studio-")):
            return None
        try:
            S.safe_rel(rel)
        except StoreError:
            return None
        if S.content_object(f"{f.area}/{f.film}", rel, sha) != obj:
            return None
        added[rel] = {"object": obj, "generation": str(meta.get("generation") or ""),
                      "bytes": int(meta.get("size") or 0), "sha256": sha}
        return rel

    # ------------------------------------------------------------------ the Library
    def storage(self, f: BucketFolder | None, p: dict, role: str | None, latest: int | None = None,
                draft: dict | None = None, gen: str = "0", draft_elsewhere: bool = False) -> dict:
        can = self.app.can_edit(role)
        if f is None:
            return {"where": "template", "key": None, "film": film_id_for(p), "version": 0, "latest": 0, "base": 0,
                    "canSave": can, "canEdit": can, "readOnly": not can, "projectId": p.get("id"), "films": [],
                    "draft": False, "draftGen": "0"}
        latest = f.version if latest is None else latest
        info = self.app.storage_info(f, p)
        # What is edited is the film's draft, or its latest version (the first change starts the draft). An older
        # version, or the latest while a draft holds unsaved changes, opens read-only; an experiment is never edited
        # here (promote it instead).
        editable = f.area == "films" and (draft is not None or (f.version == latest and not draft_elsewhere))
        ok = can and editable
        out = {**info, "key": f.key, "latest": latest, "base": f.version, "canSave": ok, "canEdit": can,
               "readOnly": not ok, "projectId": p.get("id"), "label": f.rec.get("label"),
               "usd": round(S.usd_of(f.rec), 4), "draft": draft is not None, "draftGen": gen,
               "hasDraft": bool(draft_elsewhere)}
        if draft is not None:
            out.update(stale=draft.get("base") != latest, restoredFrom=draft.get("restoredFrom"))
        return out

    def dress(self, f: BucketFolder | None, p: dict, role, latest: int | None = None, **draft) -> dict:
        out = self.links(f, p)
        out["storyvidFolder"] = f.key if f else None
        out["storyvidStorage"] = self.storage(f, p, role, latest, **draft)
        # Drive is off here (the panel is over the bucket), so the film's own archiveRef (its AI Studio Drive folder)
        # is kept aside and goes back on save.
        out["storyvidStorage"]["archiveRef"] = p.get("archiveRef")
        if f is None:
            # A pilot with no film yet: the panel names the film its first change creates (film_id_for, as _create
            # names it), never synced.
            out["archiveRef"] = {"series": "films", "project": film_id_for(p), "autoSave": False}
            return out
        # The Google Cloud panel's destination box (Paperwing's Drive panel): Cloud Storage / Paperwing / <area> /
        # <film>, synced when its version (for a draft: the version it started from) was saved, and by whom. Never
        # saved into the film (save() puts the film's own archiveRef back).
        rec = f.rec if draft.get("draft") is None else (self.app.st.record(f.area, f.film, f.version) or {})
        out["storyvidStorage"]["syncedBy"] = rec.get("by")
        out["archiveRef"] = {"series": f.area, "project": f.film, "autoSave": False,
                             "lastSyncedAt": int((_epoch(rec.get("saved")) or 0) * 1000) or None}
        return out

    def draft_of(self, f: BucketFolder) -> tuple[dict | None, str]:
        """The film's open draft (None if it has no unsaved changes) and the generation a write must replace."""
        if f.area != "films":
            return None, "0"
        d, gen = self.app.st.working(self.app.st.draft_object(f.area, f.film))
        return (d if d and d.get("state") == "open" else None), gen

    def draft_folder(self, f: BucketFolder, d: dict) -> BucketFolder:
        return BucketFolder(self.app.st, f.area, f.film, {**d, "version": d.get("base") or 0}, self.app.pilot_url)

    def editable(self, f: BucketFolder, role, d: dict | None = None, gen: str | None = None) -> dict:
        """The story as the pipeline edits it: its draft if it has one, else its latest version."""
        if gen is None:
            d, gen = self.draft_of(f)
        if d is not None:
            df = self.draft_folder(f, d)
            return self.dress(df, df.load(), role, f.version, draft=d, gen=gen)
        return self.dress(f, f.load(), role, f.version, gen=gen)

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
        all_drafts = app.st.drafts("films")  # one listing; only open ones are read
        drafts = {film: d for film, d in all_drafts.items() if d.get("state") == "open"}
        films = []
        for it in newest_runs(items):
            f = folders[it["key"]]
            films.append((f, f.load()))
        # A story opens as the film it was last loaded (Browse, Load) or synced to (Sync to a new folder), unless the
        # newest film of the story was saved after that (a run).
        from .cloud_library import current_stories
        for pid, ent in current_stories(app.st).items():
            k = (ent or {}).get("key")
            i = next((n for n, (f, p) in enumerate(films) if p.get("id") == pid), None)
            if i is None or k not in folders or films[i][0].key == k:
                continue
            if (ent.get("at") or "") < (films[i][0].rec.get("saved") or ""):
                continue
            films[i] = (folders[k], folders[k].load())
        open_drafts = {}

        def read_draft(f):
            return f.key, self.draft_of(f)
        with ThreadPoolExecutor(max_workers=8) as ex:
            for key, (d, gen) in ex.map(read_draft, [f for f, _ in films if f.film in drafts]):
                if d is not None:
                    open_drafts[key] = (d, gen)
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
            if f is not None and f.key in open_drafts:
                dr, gen = open_drafts[f.key]
                df = self.draft_folder(f, dr)
                d = self.dress(df, df.load(), role, f.version, draft=dr, gen=gen)
            elif f is not None:
                d = self.dress(f, p, role, gen=all_drafts.get(f.film, {}).get("generation") or "0")
            else:
                d = self.dress(None, p, role)
            if not d.get("id") or d["id"] in ids:
                d["id"] = f"{d.get('id') or 'project'}-{f.key if f else 'template'}"
            ids.add(d["id"])
            projects.append(d)
        return {"projects": projects, "readOnly": not app.can_edit(role)}

    # ------------------------------------------------------------------ versions
    EXP_ROW = ("version", "saved", "by", "what", "usd", "beats", "clips", "verdict", "verdictBy", "note", "check",
               "scores", "judge", "label", "link")
    _JUDGE: dict = {}  # (area, film, version) -> the film judge's eight scores: a saved version never changes

    def _fill_judge(self, rows: list[tuple[str, str, dict]]) -> None:
        """Versions saved before their summary carried the film judge's eight scores (`judge`): read them from the
        version's own review, for each version that shows a review (its `scores`); remembered, as versions never
        change."""
        st = self.app.st
        todo = [(a, n, x) for a, n, x in rows if "judge" not in x and x.get("scores") and x.get("version")]

        def one(item):
            a, n, x = item
            k = (a, n, int(x["version"]))
            if k not in self._JUDGE:
                try:
                    self._JUDGE[k] = S.judge_of(st.record(a, n, k[2]) or {})
                except (StoreError, ValueError, TypeError):
                    return
            if self._JUDGE[k]:
                x["judge"] = self._JUDGE[k]
        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(one, todo))

    @staticmethod
    def verdict_on(h: list[dict]) -> list:
        """For each version of an experiment (oldest first), the version its verdict was given on (None: no verdict).
        A verdict stays on an experiment's later versions (store.py carries it, so the experiment keeps its verdict);
        it was given where it changed, or where a mark recorded it ("verdict: ..." in what the version did)."""
        out, on, prev = [], None, {}
        for x in h:
            if not x.get("verdict"):
                on = None
            elif (on is None or x.get("verdict") != prev.get("verdict") or x.get("verdictBy") != prev.get("verdictBy")
                  or (x.get("what") or "").startswith("verdict:")):
                on = x.get("version")
            out.append(on)
            prev = x
        return out

    def versions(self, key: str) -> dict:
        """The story's versions, newest first, and its experiments as branches: each with the version it started
        from (`from`; an experiment may start from another experiment of this film), the film versions it was
        promoted as (`promotedAs`), `promoted`: the film version that already is its latest (Promote is refused), and
        `history`: each of its versions, newest first (a row each on the page). A version's own `parent` says where it
        came from (the one before, or the experiment promoted into it); `restoredFrom` / `basedOn` that its content
        started from an older version."""
        st = self.app.st
        f = self.app.folder(key)
        if f is None:
            raise BadSave(404, "no such film")
        hist = list(reversed(st.history(f.area, f.film)))
        exps = []
        if f.area == "films":
            def first_parent(name):
                try:
                    return name, (st.record("experiments", name, 1) or {}).get("parent")
                except StoreError:
                    return name, None
            with ThreadPoolExecutor(max_workers=8) as ex:
                parents = dict(ex.map(first_parent, st.films("experiments")))

            def root(name, seen=()):
                par = parents.get(name) or {}
                if par.get("area") == "films":
                    return par.get("film")
                if par.get("area") == "experiments" and par.get("film") not in seen + (name,):
                    return root(par.get("film"), seen + (name,))
                return None
            promoted: dict[str, list] = {}
            for h in hist:
                ref = h.get("parent") or ""
                if ref.startswith("experiments/"):
                    try:
                        _, name, v = S.parse_ref(ref)
                    except StoreError:
                        continue
                    promoted.setdefault(name, []).append({"version": h["version"], "from": v})
            mine = [n for n in parents if root(n) == f.film]
            with ThreadPoolExecutor(max_workers=8) as ex:
                hists = dict(zip(mine, ex.map(lambda n: st.history("experiments", n), mine)))
            def done(name):  # the film version that already is the experiment's latest (Promote would duplicate it)
                ups = promoted.get(name) or []
                last = hists[name][-1]["version"] if hists[name] else None
                if not ups or last is None:
                    return None
                if any(u["from"] == last for u in ups):
                    return max(u["version"] for u in ups if u["from"] == last)
                return st.already_promoted(name, f.film, history=hist)  # a verdict or note recorded since
            with ThreadPoolExecutor(max_workers=8) as ex:
                dones = dict(zip(mine, ex.map(done, mine)))
            self._fill_judge([("experiments", n, x) for n in mine for x in hists[n]] +
                             [(f.area, f.film, x) for x in hist])
            for name in mine:
                h = hists[name]
                if h:
                    last, par = h[-1], parents[name] or {}
                    on = self.verdict_on(h)
                    rows = [{k: x.get(k) for k in self.EXP_ROW if x.get(k) is not None} for x in h]
                    for x, given in zip(rows, on):
                        if x.get("verdict") and given != x["version"]:  # carried over from where it was given
                            x.pop("verdict"), x.pop("verdictBy", None)
                            x["verdictOn"] = given
                    exps.append({"key": key_of("experiments", name), "film": name, "versions": len(h),
                                 "from": {k: par.get(k) for k in ("area", "film", "version")},
                                 "promotedAs": promoted.get(name, []), "promoted": dones.get(name), **{
                                     k: last.get(k) for k in ("version", "saved", "by", "what", "usd", "beats",
                                                              "clips", "verdict", "verdictBy", "note", "check",
                                                              "scores", "judge")},
                                 # the version its verdict was given on, when newer versions came after it
                                 **({"verdictOn": on[-1]} if last.get("verdict") and on[-1] != last.get("version")
                                    else {}),
                                 # every version of it, newest first: the page draws each as a row on its line
                                 "history": rows[::-1]})
            exps.sort(key=lambda e: e.get("saved") or "", reverse=True)
        draft = None
        if f.area == "films":
            d = self.app.st.drafts("films").get(f.film)
            if d and d.get("state") == "open":
                draft = {k: d.get(k) for k in ("base", "saved", "what", "session", "restoredFrom", "by")}
                draft["stale"] = d.get("base") != f.version
        return {"key": f.key, "area": f.area, "film": f.film, "latest": f.version, "versions": hist,
                "experiments": exps, "draft": draft}

    def project(self, key: str, version: int | None, role) -> dict:
        app = self.app
        f = app.folder(key)
        if f is None:
            raise BadSave(404, "no such film")
        latest = f.version
        d, gen = self.draft_of(f)
        if version is None or (version == latest and d is None):
            return {"project": self.editable(f, role, d, gen)}
        if version != latest:
            rec = app.st.record(f.area, f.film, version)
            if rec is None:
                raise BadSave(404, f"{key} has no version {version}")
            f = BucketFolder(app.st, f.area, f.film, rec, app.pilot_url)
        return {"project": self.dress(f, f.load(), role, latest, gen=gen, draft_elsewhere=d is not None)}

    # ------------------------------------------------------------------ saves
    def _editor(self, role):
        if not self.app.can_edit(role):
            raise BadSave(403 if role else 401,
                          self.app.read_only_reason(role) or "Sign in with the studio password to save.")

    def _film(self, key) -> BucketFolder:
        f = self.app.folder(str(key or ""), fresh=True)
        if f is None:
            raise BadSave(404, "no such film")
        if f.area != "films":
            raise BadSave(400, "An experiment is not edited here: promote it into its film first.")
        return f

    def _draft_now(self, f: BucketFolder, gen) -> tuple[dict | None, str]:
        """The open draft and its generation, refusing a writer that read an older one (another window wrote since)."""
        d, cur = self.draft_of(f)
        if gen is not None and str(gen) != cur:
            raise BadSave(409, "This film's unsaved changes were changed in another window; reload to see them.",
                          conflict=True, draftGen=cur)
        return d, cur

    def _put_draft(self, f: BucketFolder, draft: dict, gen: str) -> str:
        try:
            return self.app.st.put_working(self.app.st.draft_object(f.area, f.film), draft, gen)
        except PreconditionFailed:
            raise BadSave(409, "This film's unsaved changes were changed in another window; reload to see them.",
                          conflict=True)

    @staticmethod
    def _clean(body: dict) -> dict:
        project = body.get("project")
        if not isinstance(project, dict) or not isinstance(project.get("scenes"), list):
            raise BadSave(400, "no project to save")
        storage = project.get("storyvidStorage") or {}
        project = {k: v for k, v in project.items() if k not in ADDED}
        if storage.get("projectId"):
            project["id"] = storage["projectId"]  # the Library may have renamed a duplicate id
        if "archiveRef" in storage:
            if storage["archiveRef"] is None:
                project.pop("archiveRef", None)
            else:
                project["archiveRef"] = storage["archiveRef"]
        return project

    def save(self, body: dict, role) -> dict:
        """Keep a change in the film's draft (the screens call this a moment after every change). No version is made."""
        self._editor(role)
        project = self._clean(body)
        session = str(body.get("session") or "")[:40]
        if not body.get("key"):
            return self._create(project, session)
        return self._keep(self._film(body["key"]), project, session, body.get("draftGen", "0"), body.get("base"))

    def _keep(self, f: BucketFolder, project: dict, session: str, draft_gen, base) -> dict:
        app = self.app
        d, gen = self._draft_now(f, draft_gen)
        if d is not None:
            base, on = d.get("base") or 0, d  # the draft's own file map resolves its links
            session = session or d.get("session") or ""
        else:
            if not isinstance(base, int) or isinstance(base, bool) or not 1 <= base <= f.version:
                base = f.version
            on = f.rec if base == f.version else app.st.record(f.area, f.film, base)
        made: dict = {}  # files the studio's Generate buttons made for this change (paperwing/service.py)
        new = self.refs_back(self.draft_folder(f, on) if d is not None else
                             BucketFolder(app.st, f.area, f.film, on, app.pilot_url), project, made)
        restored = d.get("restoredFrom") if d else None
        # what the change is measured against: the version the draft started from (or holds), never the draft itself
        if restored:
            ref = app.st.record(f.area, f.film, restored)
        elif base == f.version:
            ref = f.rec
        elif d is None or not base:
            ref = on
        else:  # a run saved a version since the draft started: still the draft's own base
            ref = app.st.record(f.area, f.film, base)
        what = describe(json.loads(ref["records"]["project.json"]), new)
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        if not what and not restored:  # back to the version it started from: nothing unsaved
            if d is not None:
                gen = self._put_draft(f, {**d, "state": "discarded", "saved": now, "what": "back to version "
                                          f"{base}"}, gen)
            return {"key": f.key, "base": base, "latest": f.version, "draft": False, "draftGen": gen,
                    "changed": False}
        if restored:
            what = f"from version {restored}" + (f"; {what}" if what else "")
        draft = {"format": S.FORMAT, "kind": "draft", "state": "open", "area": f.area, "film": f.film, "base": base,
                 "saved": now, "by": "studio", "what": what[:S.META_TEXT], "session": session,
                 "restoredFrom": restored,
                 "records": {**(on.get("records") or {}), "project.json": json.dumps(new, ensure_ascii=False,
                                                                                     indent=1)},
                 "files": {**(on.get("files") or {}), **made}, "renders": dict(on.get("renders") or {})}
        gen = self._put_draft(f, draft, gen)
        return {"key": f.key, "base": base, "latest": f.version, "draft": True, "draftGen": gen, "saved": now,
                "what": draft["what"], "stale": base != f.version, "changed": True}

    def commit(self, body: dict, role) -> dict:
        """Save Version: the film's draft becomes its next version, with an optional name."""
        app = self.app
        self._editor(role)
        f = self._film(body.get("key"))
        label = str(body.get("label") or "").strip()[:LABEL_MAX]
        d, gen = self._draft_now(f, body.get("draftGen"))
        if d is None:
            return {"key": f.key, "version": f.version, "changed": False, "draftGen": gen}
        from .cloud_library import refuse_if_locked
        refuse_if_locked(app.st, f.area, f.film)
        try:
            active = app.run_before_save(f.key)
        except Exception as e:  # Cloud Run or the bucket did not answer: a run might be about to save over this
            raise BadSave(503, f"Could not check whether a run of this film is going ({e}); try again in a minute.")
        if active:
            raise BadSave(409, "A run of this film is going; its version comes first. Your changes stay in the draft: "
                               "save them when it finishes.", job=app.run_view(active, f.key))
        base = d.get("base") or 0
        if base != f.version and not body.get("force"):
            raise BadSave(409, f"These changes started from version {base}, and version {f.version} was saved since. "
                               "Saving them makes the film as you see it here the newest version; version "
                               f"{f.version} stays in the history.", stale=True, base=base, latest=f.version)
        latest = f.rec
        rec = {"records": dict(d.get("records") or {}),
               "files": {**(latest.get("files") or {}), **(d.get("files") or {})},
               "renders": dict(latest.get("renders") or {})}
        for name in ("spend.json", "studio.json"):  # money spent stays spent, whatever the draft started from
            if name in (latest.get("records") or {}):
                rec["records"][name] = latest["records"][name]
        for k in ("note", "verdict"):
            if latest.get(k):
                rec[k] = latest[k]
        if label:
            rec["label"] = label
        if d.get("session"):
            rec["session"] = d["session"]
        if d.get("restoredFrom"):
            rec["restoredFrom"] = d["restoredFrom"]
        what = d.get("what") or "saved in the studio"
        if base != f.version:
            what = f"on version {base}: {what}"
            rec["basedOn"] = base  # its content started from that version, not from the one before it
        try:
            n = app.st.save(f.area, f.film, rec, f.version, by="studio", what=what, exact=True,
                            commit=S.run_context()["commit"])
        except S.Conflict as e:
            raise BadSave(409, str(e), latest=app.st.latest_number(f.area, f.film))
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        try:
            gen = app.st.put_working(app.st.draft_object(f.area, f.film), {
                "format": S.FORMAT, "kind": "draft", "state": "saved", "area": f.area, "film": f.film, "base": base,
                "savedAs": n, "saved": now, "what": what}, gen)
        except (PreconditionFailed, StoreError):  # the version is saved; a reload shows where the draft stands
            gen = None
        return {"key": f.key, "version": n, "base": n, "latest": n, "changed": True, "saved": now, "what": what,
                "label": label, "draftGen": gen, "draft": False}

    def discard(self, body: dict, role) -> dict:
        """Drop the draft: the film is its latest version again. The draft's object keeps the dropped changes until
        the next change replaces it (and the bucket's soft delete for 30 days after that)."""
        self._editor(role)
        f = self._film(body.get("key"))
        d, gen = self._draft_now(f, body.get("draftGen"))
        if d is not None:
            gen = self._put_draft(f, {**d, "state": "discarded",
                                      "saved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, gen)
        return {"key": f.key, "version": f.version, "draftGen": gen, "draft": False}

    def continue_from(self, body: dict, role) -> dict:
        """Continue from version N: a draft that holds version N, on top of the latest version. Save Version then
        makes it the newest; until then nothing changes. Unsaved changes are replaced only when the body says so."""
        app = self.app
        self._editor(role)
        f = self._film(body.get("key"))
        v = body.get("version")
        if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= f.version:
            raise BadSave(400, f"version must be one of {f.key}'s versions (1 to {f.version})")
        d, gen = self.draft_of(f)
        if d is not None and not body.get("replace"):
            raise BadSave(409, f"This film has unsaved changes ({d.get('what')}); continuing from version {v} replaces "
                               "them.", draftOpen=True, what=d.get("what"))
        old, latest = app.st.record(f.area, f.film, v), f.rec
        rec = {"records": dict(old.get("records") or {}),
               "files": {**(latest.get("files") or {}), **(old.get("files") or {})},
               "renders": dict(latest.get("renders") or {})}
        for name in ("spend.json", "studio.json"):
            if name in (latest.get("records") or {}):
                rec["records"][name] = latest["records"][name]
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        draft = {"format": S.FORMAT, "kind": "draft", "state": "open", "area": f.area, "film": f.film,
                 "base": f.version, "saved": now, "by": "studio", "what": f"from version {v}",
                 "session": str(body.get("session") or "")[:40], "restoredFrom": v, **rec}
        gen = self._put_draft(f, draft, gen)
        return {"key": f.key, "base": f.version, "draftGen": gen, "draft": True, "what": draft["what"]}

    def _create(self, project: dict, session: str) -> dict:
        """The first change to a pilot that has no film yet: version 1 is the pilot as Paperwing ships it, and the
        change is its draft. (A story that is not one of Paperwing's pilots is saved as it is, as version 1.)"""
        app = self.app
        film = film_id_for(project)
        if not app._listed(film):
            raise BadSave(400, f"{film} is not among the films this site lists (STUDIO_FOLDERS).")
        if app.st.latest_number("films", film):
            raise BadSave(409, f"{film} exists already; reload to open it.", key=film)
        pilot = next((p for p in pilot_projects() if p.get("id") == project.get("id")), None)
        first = self.refs_back(None, pilot if pilot is not None else project)
        rec = {"records": {"project.json": json.dumps(first, ensure_ascii=False, indent=1)}, "files": {},
               "renders": {}}
        if session:
            rec["session"] = session
        what = "the pilot as Paperwing ships it" if pilot is not None else "first saved in the studio"
        try:
            app.st.save("films", film, rec, 0, by="studio", what=what, exact=True, commit=S.run_context()["commit"])
        except S.Conflict:
            raise BadSave(409, f"{film} was created meanwhile; reload to open it.", key=film)
        key = key_of("films", film)
        out = {"key": key, "version": 1, "created": True, "what": what,
               "saved": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        if pilot is None:
            return {**out, "base": 1, "latest": 1, "draft": False, "draftGen": "0", "changed": True}
        got = self._keep(self._film(key), project, session, "0", 1)
        return {**got, "created": True, "version": 1}


def describe(old: dict, new: dict) -> str:
    """What changed, in a few words ("scene 3: words, motion prompt; style"), or "" if nothing did
    (store.describe_project: the same readable names as a run's notes)."""
    return S.describe_project(old, new)


__all__ = ["BadSave", "PaperwingUI", "describe", "film_id_for", "map_media"]
