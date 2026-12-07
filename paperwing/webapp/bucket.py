"""The studio over the bucket (docs/STORAGE.md, STUDIO_STORE=gcs): a film's latest version as a project folder.

`BucketFolder` is `model.ProjectFolder` over one version record of paperwing.store: project.json, studio.json and
spend.json are the record's texts, a media reference is looked up in its file map, and an edit is saved as the next
version (refused with store.Conflict if someone else saved first, so the caller reloads and tries again). Media is
served from the bucket through signed links (paperwing.gcs.Bucket.signed_url), signed in parallel and cached for hours.

Folder keys: an official film's key is its id (pw_kuafu_r3); an experiment's is "exp~<id>", so the two areas can
hold the same id without clashing and a key never contains a slash.
"""
from __future__ import annotations

import functools
import posixpath
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from .. import gcs as G
from .. import store as S
from ..gcs import StoreError, _epoch
from .model import PILOT_PREFIX, ProjectFolder, pilot_asset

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


class BucketFolder(ProjectFolder):
    def __init__(self, st: S.Store, area: str, film: str, rec: dict, pilot_url=None):
        self.st = st
        self.area = area
        self.film = film
        self.rec = rec
        self.key = key_of(area, film)
        self.version = rec["version"]
        self.pilot_url = pilot_url  # name -> URL of Paperwing's bundled pilot art
        self.history_error: str | None = None
        self.saved: dict | None = None

    @property
    def revision(self) -> str:
        return f"v{self.version}"

    def _entry(self, rel) -> dict | None:
        if not isinstance(rel, str) or not rel or rel.startswith("data:") or rel.startswith(PILOT_PREFIX):
            return None
        rel = rel.split("?")[0]
        return ((self.rec.get("files") if "/" in rel else self.rec.get("renders")) or {}).get(rel)

    # ---- storage
    def read_text(self, name: str) -> str | None:
        return (self.rec.get("records") or {}).get(name)

    def stat(self, rel: str | None) -> dict | None:
        if isinstance(rel, str) and rel.startswith(PILOT_PREFIX):
            return {"bytes": None, "mtime": None} if pilot_asset(rel) else None
        e = self._entry(rel)
        return {"bytes": e.get("bytes"), "mtime": e.get("mtime")} if e else None

    def top_files(self) -> list[dict]:
        saved = _epoch(self.rec.get("saved"))
        out = [{"name": n, "bytes": len(t.encode("utf-8")), "mtime": saved}
               for n, t in (self.rec.get("records") or {}).items()]
        out += [{"name": n, "bytes": e.get("bytes"), "mtime": e.get("mtime")}
                for n, e in (self.rec.get("renders") or {}).items()]
        return out

    def _store(self, project_text: str, sidecar_text: str | None, edits: list[dict]):
        rec = {"records": dict(self.rec.get("records") or {}), "files": dict(self.rec.get("files") or {}),
               "renders": dict(self.rec.get("renders") or {})}
        for k in ("note", "verdict"):
            if self.rec.get(k):
                rec[k] = self.rec[k]
        rec["records"]["project.json"] = project_text
        if sidecar_text is not None:
            rec["records"]["studio.json"] = sidecar_text
        fields = sorted({S.field_name(e.get("field")) for e in edits if e.get("field")})
        what = "studio edit" + (": " + ", ".join(fields[:6]) + (" …" if len(fields) > 6 else "") if fields else "")
        ctx = S.run_context()
        n = self.st.save(self.area, self.film, rec, self.version, by="studio", what=what, exact=True,
                         commit=ctx["commit"])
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
