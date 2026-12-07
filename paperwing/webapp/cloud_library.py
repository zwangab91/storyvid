"""Paperwing's Google Drive panel and Drive Library, over the bucket (docs/ARCHITECTURE.md section 8).

Paperwing's own screens are shown as they are. Only Drive is swapped for Google Cloud Storage: the site's
paperwing/ui/overrides/cloudArchive.ts takes the place of upstream src/utils/googleDriveArchive.ts and calls these.
Where Drive kept one copy of a folder and moved replaced files to _history/, the bucket keeps every version, so:

- `archives`  Browse: the films of the story on screen (the film, and any copy a Sync saved in a new folder) as
              cards (Open in Google Cloud: its folder in Cloud Console; History; Lock as Golden Master; Load). Without
              a story, every film in films/.
- `takes`     History: each scene's earlier keyframes and clips, from the film's earlier versions (review.Takes).
- `restore`   Restore: a new version with that take back in its scene (Drive put the take back in the folder).
- `lock`      Lock as Golden Master: Sync and Restore into the film, and Promote into it, are refused until it is
              unlocked (renders/locks/<area>/<film>.json). Pipeline runs are not stopped by it.
- `plan`      Sync, first step: what saving would write to the destination folder (the confirm dialog's lists).
- `sync`      Sync: the film's draft becomes the folder's next version (PaperwingUI.commit). A destination that is not
              the film's own folder makes a copy there: a new film (version 1, its parent the version the changes
              started from), or the next version of another film of the same story. The film it came from stays as
              it was, without the changes (they went with the copy).
- `load`      Load: the story opens as that film from now on (renders/current/films.json, read by the Library).
"""
from __future__ import annotations

import json
import posixpath
import time
from concurrent.futures import ThreadPoolExecutor

from .. import store as S
from ..gcs import PreconditionFailed, StoreError, _epoch
from . import review as R
from .bucket import BucketFolder, console_url, key_of
from .model import KnobError
from .paperwing_ui import BadSave, LABEL_MAX

LOCKS = "renders/locks"
CURRENT = "renders/current/films.json"
CARRIED = ("spend.json", "studio.json")  # kept from the destination's own latest version, as Save Version does


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _ms(iso: str | None) -> int:
    t = _epoch(iso)
    return int(t * 1000) if t else 0


def lock_object(area: str, film: str) -> str:
    S.check_id(area, film)
    return f"{LOCKS}/{area}/{film}.json"


def is_locked(st: S.Store, area: str, film: str) -> bool:
    """Whether the film is locked as Golden Master. Raises StoreError when the lock cannot be read: whoever is about to
    save must not take "could not tell" for "unlocked"."""
    rec, _ = st.working(lock_object(area, film))
    return bool(rec and rec.get("state") == "locked")


def _locked_message(area: str, film: str) -> str:
    return f"{area}/{film} is locked as Golden Master: unlock it in Browse first."


def refuse_if_locked(st: S.Store, area: str, film: str):
    try:
        locked = is_locked(st, area, film)
    except StoreError as e:
        raise BadSave(503, f"Could not check whether {area}/{film} is locked as Golden Master ({e.message}); nothing "
                           "was saved. Try again in a minute.", locked=None)
    if locked:
        raise BadSave(409, _locked_message(area, film), locked=True)


def lock_guard(st: S.Store):
    """The hosted studio's store guard (store.Store.guard): every version the studio saves into a film, by whatever
    path (Save Version, Sync, an edit, a clear, a take put back, a restore, a promotion, retakes cleared before a run),
    is refused while the film is locked, and also when the lock cannot be read (fails closed). Runs in GitHub Actions
    save with their own store, without it: the lock does not stop them."""
    def guard(area: str, film: str):
        if area != "films":
            return
        try:
            locked = is_locked(st, area, film)
        except StoreError as e:
            raise S.Locked(f"Could not check whether {area}/{film} is locked as Golden Master ({e.message}); nothing "
                           "was saved. Try again in a minute.", status=503)
        if locked:
            raise S.Locked(_locked_message(area, film))
    return guard


def current_stories(st: S.Store) -> dict:
    """{project id: {"key", "at"}}: the film each story was last loaded or synced as (Load, a Sync to a new folder)."""
    try:
        rec, _ = st.working(CURRENT)
    except StoreError:
        return {}
    got = (rec or {}).get("stories")
    return got if isinstance(got, dict) else {}


def _project_of(rec: dict | None) -> dict:
    try:
        return json.loads(((rec or {}).get("records") or {}).get("project.json") or "{}")
    except ValueError:
        return {}


class CloudLibrary:
    def __init__(self, ui):
        self.ui = ui  # PaperwingUI
        self.app = ui.app
        self.st = ui.app.st

    def console(self, area: str, film: str) -> str | None:
        return console_url(getattr(self.st.b, "name", None), f"{area}/{film}")

    def _no_run(self, f: BucketFolder):
        try:
            active = self.app.active_run(f.key, fresh=True)
        except Exception as e:  # GitHub is unreachable: a run might be about to save over this, so do not guess
            raise BadSave(503, f"Could not check whether a run of this film is going ({e}); try again in a minute.")
        if active:
            raise BadSave(409, "A run of this film is going; its version comes first. Try again when it finishes.",
                          job=self.app.run_view(active, f.key))

    def _folder(self, key) -> BucketFolder:
        f = self.app.folder(str(key or ""), fresh=True)
        if not isinstance(f, BucketFolder):
            raise BadSave(404, "no such film")
        return f

    # ------------------------------------------------------------------ Browse
    def _locked_for_card(self, area: str, film: str) -> bool:
        try:
            return is_locked(self.st, area, film)
        except StoreError:  # shown as locked: every save into it is refused until the lock can be read
            return True

    def card(self, f: BucketFolder, p: dict) -> dict:
        scenes = p.get("scenes") or []
        chars = p.get("characters") or []
        lang = p.get("language") or "en"
        active = p.get("activeAudioLocale") or lang
        locales = [k for k in (p.get("audioLocales") or {}) if isinstance(k, str)]
        if active not in locales:
            locales.append(active)
        return {"series": f.area, "project": f.film, "archiveKey": f"{f.area}/{f.film}", "folderId": f.key,
                "folderUrl": self.console(f.area, f.film), "title": p.get("title") or f.film,
                "nativeTitle": p.get("nativeTitle") or p.get("title") or f.film, "subtitle": p.get("subtitle") or "",
                "language": lang, "activeAudioLocale": active, "availableLocales": locales,
                "sceneCount": len(scenes), "keyframesReady": sum(1 for s in scenes if s.get("keyframeImage")),
                "videosReady": sum(1 for s in scenes if s.get("videoClipUrl")),
                "voicesReady": sum(1 for s in scenes if s.get("narrationAudio")),
                "characterCount": len(chars),
                "characterSheetsReady": sum(1 for c in chars if c.get("referenceSheetImage")),
                "locked": self._locked_for_card(f.area, f.film), "updatedAt": _ms(f.rec.get("saved")),
                "version": f.version, "projectId": p.get("id")}

    def archives(self, role, story: str | None = None) -> dict:
        """The films of one story (by project id; every film in films/ without one) that the site lists, most recently
        saved first."""
        app = self.app
        names = [n for n in self.st.films("films") if app._listed(key_of("films", n))]

        def one(name):
            try:
                f = app.folder(key_of("films", name))
                return self.card(f, f.load()) if isinstance(f, BucketFolder) else None
            except (OSError, ValueError, KeyError, StoreError):
                return None
        with ThreadPoolExecutor(max_workers=8) as ex:
            cards = [c for c in ex.map(one, names) if c and (not story or c["projectId"] == story)]
        cards.sort(key=lambda c: -c["updatedAt"])
        return {"archives": cards, "readOnly": not app.can_edit(role)}

    def takes(self, key) -> dict:
        """History: the earlier keyframes and clips of each scene (not the ones in the film now), newest first."""
        f = self._folder(key)
        p = f.load()
        idx = self.app.takes.index(f.area, f.film)
        cur = R.current_takes(f.rec, p)
        found = []
        for n, s in enumerate(p.get("scenes") or [], 1):
            sid = s.get("id")
            for kind in R.KINDS:
                for t in (idx.get(sid) or {}).get(kind) or []:
                    if t["id"] != (cur.get(sid) or {}).get(kind):
                        found.append((n, s, kind, t))
        objs = list(dict.fromkeys(t["object"] for *_, t in found))
        with ThreadPoolExecutor(max_workers=16) as ex:
            urls = dict(zip(objs, ex.map(self.st.b.signed_url, objs)))
        out = []
        for n, s, kind, t in found:
            out.append({"fileId": f"{s.get('id')}:{kind}:{t['id']}", "parentFolderId": f.key,
                        "historyRelPath": f"version {t['version']}: {t['rel']}",
                        "activeRelPath": s.get(R.FIELD[kind]) or t["rel"], "version": f"v{t['version']:03d}",
                        "fileName": posixpath.basename(t["rel"]),
                        "department": f"Scene {n} · {'keyframe' if kind == 'keyframe' else 'clip'}",
                        "sizeBytes": t.get("bytes") or 0, "savedAt": _ms(t.get("saved")),
                        "webViewLink": urls.get(t["object"]), "mediaKind": "image" if kind == "keyframe" else "video",
                        "scene": s.get("id"), "kind": kind, "take": t["id"], "versionNumber": t["version"]})
        out.sort(key=lambda x: (-x["savedAt"], x["fileId"]))
        return {"key": f.key, "takes": out}

    def restore(self, body: dict, role) -> dict:
        """Put an earlier take back in its scene: the film's next version. Its draft, if it has one, is left as it is
        (Sync then says that a version was saved since it started)."""
        self.ui._editor(role)
        f = self.ui._film(body.get("key"))
        refuse_if_locked(self.st, f.area, f.film)
        self._no_run(f)
        scene, kind, take = body.get("scene"), body.get("kind"), body.get("take")
        for _ in range(2):
            f = self.ui._film(f.key)
            idx = self.app.takes.index(f.area, f.film)
            p = f.load()
            try:
                rec = R.use_take(f, p, idx, scene, kind, take)
            except KnobError as e:
                raise BadSave(400, str(e))
            if not rec:
                return {"key": f.key, "version": f.version, "changed": False}
            try:
                f.save(p, [rec])
            except S.Conflict:
                continue
            return {"key": f.key, "version": f.saved["version"], "changed": True}
        raise BadSave(409, "The film changed twice while restoring (a run may be saving); try again.")

    def lock(self, body: dict, role) -> dict:
        self.ui._editor(role)
        f = self.ui._film(body.get("key"))
        want = bool(body.get("locked"))
        self.st.put_working(lock_object(f.area, f.film), {
            "format": S.FORMAT, "kind": "lock", "state": "locked" if want else "unlocked", "area": f.area,
            "film": f.film, "base": f.version, "saved": _now(), "by": "studio",
            "what": f"locked as Golden Master at version {f.version}" if want else "unlocked"})
        return {"key": f.key, "locked": want}

    # ------------------------------------------------------------------ Load
    def set_current(self, project_id, key: str):
        if not project_id:
            return
        for _ in range(3):
            rec, gen = self.st.working(CURRENT)
            stories = dict((rec or {}).get("stories") or {})
            stories[str(project_id)] = {"key": key, "at": _now()}
            try:
                self.st.put_working(CURRENT, {"format": S.FORMAT, "kind": "current", "state": "open",
                                              "saved": _now(), "by": "studio", "stories": stories}, gen)
                return
            except PreconditionFailed:
                continue

    def load(self, body: dict, role) -> dict:
        if not self.app.can_read(role):
            raise BadSave(401, "Sign in to open the studio.", login=True)
        f = self._folder(body.get("key"))
        if f.area != "films":
            raise BadSave(400, "An experiment is opened from its film's versions page.")
        got = self.ui.project(f.key, None, role)
        if self.app.can_edit(role):
            self.set_current((got["project"].get("storyvidStorage") or {}).get("projectId")
                             or got["project"].get("id"), f.key)
        return got

    # ------------------------------------------------------------------ Sync
    def plan(self, body: dict, role) -> dict:
        """What Sync would write: the draft (or, with none, the version on screen) against the destination folder's
        latest version. Records the person did not change (the spend ledger, the edit log) are carried, not listed."""
        self.ui._editor(role)
        if not body.get("key"):
            raise BadSave(400, "Nothing to sync yet: this story is saved to Google Cloud with its first change.")
        src = self.ui._film(body.get("key"))
        target = str(body.get("folder") or "").strip() or src.film
        try:
            S.check_id("films", target)
        except StoreError:
            raise BadSave(400, f"{target!r} is not a folder name (letters, digits, - and _).")
        if not self.app._listed(key_of("films", target)):
            pats = ", ".join(self.app.s.folders or [])
            raise BadSave(400, f"This site lists only folders named {pats}: name the folder to match (e.g. "
                               f"pw_{target}).")
        d, gen = self.ui.draft_of(src)
        content = d if d is not None else src.rec
        base = (d.get("base") if d else None) or src.version
        same = target == src.film
        tf = None
        if not same:
            got = self.app.folder(key_of("films", target), fresh=True)
            tf = got if isinstance(got, BucketFolder) else None
            if tf is not None:
                mine, theirs = _project_of(content), _project_of(tf.rec)
                if mine.get("id") != theirs.get("id"):
                    raise BadSave(409, f"films/{target} holds another story ({theirs.get('title') or '?'}): choose a "
                                       "new folder name to save a copy there.")
        against = src.rec if same else (tf.rec if tf else None)
        create, update, unchanged, size = [], [], 0, 0
        theirs = (against or {}).get("records") or {}
        for name, text in sorted((content.get("records") or {}).items()):
            if against is not None and name in CARRIED:
                continue
            n = len((text or "").encode("utf-8"))
            if name not in theirs:
                create.append({"relPath": name, "sizeBytes": n})
                size += n
            elif theirs[name] != text:
                update.append({"file": {"relPath": name, "sizeBytes": n}})
                size += n
            else:
                unchanged += 1
        groups = [("files", (against or {}).get("files") or {})]
        if against is None:
            groups.append(("renders", {}))
        for group, have in groups:
            for rel, e in sorted((content.get(group) or {}).items()):
                a, n = have.get(rel), e.get("bytes") or 0
                if a is None:
                    create.append({"relPath": rel, "sizeBytes": n})
                    size += n
                elif a.get("sha256") != e.get("sha256"):
                    update.append({"file": {"relPath": rel, "sizeBytes": n}})
                    size += n
                else:
                    unchanged += 1
        notes = []
        stale = bool(same and d is not None and base != src.version)
        if stale:
            notes.append(f"These changes started from version {base}, and version {src.version} was saved since (a "
                         "run or another window). Syncing makes the film as you see it here the newest version; "
                         f"version {src.version} stays in the history.")
        if not same:
            notes.append(f"films/{src.film} stays as it is" + (", without these changes: they go to the new folder."
                                                               if d is not None else "."))
            if tf is not None:
                notes.append(f"films/{target} is another film of this story: this becomes its version "
                             f"{tf.version + 1}, and its versions so far stay in its history.")
        locked = self._locked_for_card("films", target)
        exists = same or tf is not None
        return {"key": src.key, "target": target, "archiveKey": f"films/{target}", "series": "films",
                "project": target, "folderDisplayPath": f"Cloud Storage / Paperwing / films / {target}",
                "toCreate": create, "toUpdate": update, "unchangedCount": unchanged, "totalUploadBytes": size,
                "renderNotices": notes, "isLockedInDrive": locked,
                "existingProjectFolderId": self.console("films", target) if exists else None,
                "folderUrl": self.console("films", target), "copy": not same, "create": not exists, "stale": stale,
                "draft": d is not None, "draftGen": gen, "base": base, "latest": src.version,
                "targetVersion": src.version if same else (tf.version if tf else 0)}

    def sync(self, body: dict, role) -> dict:
        """Sync: the draft becomes the destination folder's next version (see plan)."""
        plan = self.plan(body, role)
        if plan["isLockedInDrive"]:
            refuse_if_locked(self.st, "films", plan["target"])
        label = str(body.get("label") or "").strip()[:LABEL_MAX]
        src = self.ui._film(body.get("key"))
        if not plan["copy"]:
            out = self.ui.commit({"key": src.key, "draftGen": body.get("draftGen"), "label": label,
                                  "force": body.get("force")}, role)
            return {**out, "series": "films", "project": src.film, "folderUrl": plan["folderUrl"],
                    "syncedAt": _ms(out.get("saved")) or int(time.time() * 1000),
                    "createdCount": len(plan["toCreate"]), "updatedCount": len(plan["toUpdate"]),
                    "loaded": self.ui.project(src.key, None, role)["project"]}
        d, gen = self.ui._draft_now(src, body.get("draftGen"))
        content = d if d is not None else src.rec
        base = (d.get("base") if d else None) or src.version
        target = plan["target"]
        tf = self.app.folder(key_of("films", target), fresh=True)
        tf = tf if isinstance(tf, BucketFolder) else None
        if tf is not None:
            self._no_run(tf)
        # The next version of another film keeps that film's own renders: the copy's are not copied at all, so its
        # rendered film (which its versions record) is never overwritten.
        new = self.st.copy_into(content, "films", target, renders=tf is None)
        if tf is not None:  # the next version of that film: its own ledger and edit log stay its own
            for name in CARRIED:
                if name in (tf.rec.get("records") or {}):
                    new["records"][name] = tf.rec["records"][name]
            new["files"] = {**(tf.rec.get("files") or {}), **new["files"]}
            new["renders"] = dict(tf.rec.get("renders") or {})
        if label:
            new["label"] = label
        if d is not None and d.get("session"):
            new["session"] = d["session"]
        what = f"copied from films/{src.film}@{base}" + (f": {d['what']}" if d is not None and d.get("what") else "")
        try:
            n = self.st.save("films", target, new, tf.version if tf else 0, by="studio", what=what, exact=True,
                             parent={"area": "films", "film": src.film, "version": base},
                             commit=S.run_context()["commit"])
        except S.Conflict as e:
            raise BadSave(409, str(e))
        if d is not None:  # the changes went with the copy: the film they started on is its latest version again
            try:
                self.st.put_working(self.st.draft_object("films", src.film), {
                    "format": S.FORMAT, "kind": "draft", "state": "saved", "area": "films", "film": src.film,
                    "base": base, "savedAs": n, "savedTo": f"films/{target}", "saved": _now(),
                    "what": f"saved as films/{target}@{n}"}, gen)
            except (PreconditionFailed, StoreError):
                pass
        key = key_of("films", target)
        loaded = self.ui.project(key, None, role)["project"]
        self.set_current((loaded.get("storyvidStorage") or {}).get("projectId") or loaded.get("id"), key)
        now = _now()
        return {"key": key, "version": n, "changed": True, "created": tf is None, "saved": now, "label": label,
                "series": "films", "project": target, "folderUrl": plan["folderUrl"], "syncedAt": _ms(now),
                "createdCount": len(plan["toCreate"]), "updatedCount": len(plan["toUpdate"]), "loaded": loaded}


__all__ = ["CloudLibrary", "current_stories", "is_locked", "lock_object", "refuse_if_locked"]
