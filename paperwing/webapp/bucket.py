"""A film in the bucket (docs/STORAGE.md) as the site sees it: one version record of paperwing.store.

`BucketFolder` reads project.json, studio.json and spend.json from the record's texts and looks a media reference up in
its file map; a change is saved as the next version (refused with store.Conflict if someone else saved first, so the
caller reloads and tries again). Media is served from the bucket through signed links
(paperwing.gcs.Bucket.signed_url), signed in parallel and cached for hours.

Folder keys: an official film's key is its id (pw_kuafu_r3); an experiment's is "exp~<id>", so the two areas can
hold the same id without clashing and a key never contains a slash.
"""
from __future__ import annotations

import functools
import json
import posixpath
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from .. import gcs as G
from .. import store as S
from ..gcs import StoreError
from .model import PILOT_PREFIX, pilot_asset

EXP = "exp~"


def key_of(area: str, film: str) -> str:
    return film if area == "films" else f"{EXP}{film}"


@functools.lru_cache(maxsize=1)
def _gcp_project() -> str | None:
    return (G.load_config() or {}).get("project")


def console_url(bucket: str | None, prefix: str) -> str | None:
    """A folder of the bucket in Google Cloud Console's Storage browser (the Google Cloud panel's Open link and the
    Library's Open in Google Cloud). It opens only for a Google account with access to the bucket's project
    (paperwing/store.json)."""
    if not bucket:
        return None
    project = _gcp_project()
    q = f"?project={urllib.parse.quote(project)}" if project else ""
    return f"https://console.cloud.google.com/storage/browser/{urllib.parse.quote(bucket)}/{urllib.parse.quote(prefix)}{q}"


def parse_key(key: str) -> tuple[str, str] | None:
    """-> (area, film), or None if the key is not a valid folder key."""
    area, film = ("experiments", key[len(EXP):]) if key.startswith(EXP) else ("films", key)
    try:
        S.check_id(area, film)
    except StoreError:
        return None
    return area, film


class BucketFolder:
    def __init__(self, st: S.Store, area: str, film: str, rec: dict, pilot_url=None):
        self.st = st
        self.area = area
        self.film = film
        self.rec = rec
        self.key = key_of(area, film)
        self.version = rec["version"]
        self.pilot_url = pilot_url  # name -> URL of Paperwing's bundled pilot art
        self.saved: dict | None = None

    def _entry(self, rel) -> dict | None:
        if not isinstance(rel, str) or not rel or rel.startswith("data:") or rel.startswith(PILOT_PREFIX):
            return None
        rel = rel.split("?")[0]
        return ((self.rec.get("files") if "/" in rel else self.rec.get("renders")) or {}).get(rel)

    def read_text(self, name: str) -> str | None:
        """A text of the version (project.json, studio.json, spend.json), or None if it has none."""
        return (self.rec.get("records") or {}).get(name)

    def load(self) -> dict:
        text = self.read_text("project.json")
        if text is None:
            raise FileNotFoundError(f"{self.key}/project.json")
        return json.loads(text)

    def films(self, project: dict) -> list[dict]:
        """The version's rendered films, the story's own first (named after its slug), MP4 before WebM."""
        slug = project.get("slug") or ""
        out = []
        for name, e in (self.rec.get("renders") or {}).items():
            low = name.lower()
            if low.endswith(".mp4") or low.endswith(".webm"):
                out.append({"file": name, "format": low.rsplit(".", 1)[1], "bytes": e.get("bytes"),
                            "mtime": e.get("mtime"), "main": name.startswith(slug) if slug else False})
        out.sort(key=lambda f: (not f["main"], f["format"] != "mp4", f["file"]))
        return out

    def save(self, project: dict, edits: list[dict], by: str = "studio", what: str | None = None):
        """Save the project as the film's next version, logging the edits in studio.json (store.Conflict if someone
        saved since this version was read). `by` and `what` are the version's history line (the site's: "studio",
        and the fields edited)."""
        project["updatedAt"] = int(time.time() * 1000)
        try:
            side = json.loads(self.read_text("studio.json") or "{}")
        except ValueError:
            side = {}
        side = side if isinstance(side, dict) else {}
        side["edits"] = ([*(side.get("edits") or []), *edits])[-2000:]
        rec = {"records": dict(self.rec.get("records") or {}), "files": dict(self.rec.get("files") or {}),
               "renders": dict(self.rec.get("renders") or {})}
        for k in ("note", "verdict"):
            if self.rec.get(k):
                rec[k] = self.rec[k]
        rec["records"]["project.json"] = json.dumps(project, ensure_ascii=False, indent=1)
        rec["records"]["studio.json"] = json.dumps(side, ensure_ascii=False, indent=1)
        fields = sorted({S.field_name(e.get("field")) for e in edits if e.get("field")})
        what = what or "studio edit" + (": " + ", ".join(fields[:6]) + (" …" if len(fields) > 6 else "") if fields else "")
        n = self.st.save(self.area, self.film, rec, self.version, by=by, what=what, exact=True,
                         commit=S.run_context()["commit"])
        self.saved = {"version": n, "date": time.time()}

    # ---- URLs for the page
    def media_url(self, rel) -> str | None:
        if not isinstance(rel, str) or not rel:
            return None
        if rel.startswith(PILOT_PREFIX):
            name = posixpath.basename(rel.split("?")[0])
            return self.pilot_url(name) if self.pilot_url and pilot_asset(rel) else None
        e = self._entry(rel)
        return self.st.b.signed_url(e["object"]) if e else None

    def media_urls(self, rels) -> dict:
        """Sign many links at once (each new one is an IAM call); later media_url calls hit the cache."""
        rels = [r for r in dict.fromkeys(rels) if isinstance(r, str)]
        with ThreadPoolExecutor(max_workers=16) as ex:
            return {r: u for r, u in zip(rels, ex.map(self.media_url, rels)) if u}

    def download_url(self, name: str) -> str | None:
        e = self._entry(name)
        if not e:
            return None
        safe = posixpath.basename(name).replace('"', "")
        return self.st.b.signed_url(e["object"], disposition=f'attachment; filename="{safe}"')


__all__ = ["EXP", "BucketFolder", "console_url", "key_of", "parse_key"]
