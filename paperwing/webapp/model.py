"""What the site reads from a film's project.json (Paperwing's StoryProject): its media references, a summary for the
story list, and which run of a story is the newest. Where the film is kept is `bucket.BucketFolder`'s business.
"""
from __future__ import annotations

import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT_ASSETS = os.path.join(os.path.dirname(HERE), "pilot_assets")
PILOT_PREFIX = "/src/assets/images/"  # how Paperwing's pilots refer to their bundled art


class BadRequest(ValueError):
    """A request the site cannot carry out as asked (answered 400)."""


def pilot_asset(rel: str) -> str | None:
    """The bundled file for a reference to Paperwing's pilot art (/src/assets/images/...), if there is one."""
    p = os.path.join(PILOT_ASSETS, os.path.basename(rel.split("?")[0]))
    return p if os.path.isfile(p) else None


def locale_bundles(p: dict) -> list[dict]:
    """Each language's own copy of its narration (audioLocales): the voices and masters of a language the film is not
    set to right now (a dub) are only there, and Paperwing's language switcher plays them from there."""
    return [b for b in (p.get("audioLocales") or {}).values() if isinstance(b, dict)]


def media_refs(p: dict) -> list[str]:
    """Every media reference in a project (sheets, cover, voices, masters, keyframes, clips, cues), the voices and
    masters of every language included."""
    refs = [p.get("referenceSheetImage"), p.get("coverImage"), p.get("musicAudio")]
    refs += list((p.get("masterNarrationTracks") or {}).values())
    for c in p.get("characters") or []:
        refs.append(c.get("referenceSheetImage"))
    for s in p.get("scenes") or []:
        refs += [s.get("narrationAudio"), s.get("keyframeImage"), s.get("videoClipUrl")]
    for cue in (p.get("musicCues") or {}).values():
        refs.append((cue or {}).get("audio"))
    for b in locale_bundles(p):
        refs += list((b.get("masterNarrationTracks") or {}).values())
        refs += [(s or {}).get("narrationAudio") for s in (b.get("scenes") or {}).values()]
    out = []
    for r in refs:
        if isinstance(r, str) and r and not r.startswith("data:") and r not in out:
            out.append(r)
    return out


def with_media_urls(p: dict, url_for) -> dict:
    """A copy of the project with every media reference (media_refs) replaced by url_for(ref); None if missing."""
    refs = set(media_refs(p))

    def walk(v):
        if isinstance(v, str):
            return url_for(v) if v in refs else v
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        return v
    return walk(p)


def run_number(key: str) -> int:
    """A film's run: pw_kuafu_r3 is run 3; a film without an _rN suffix is run 1."""
    m = re.search(r"_r(\d+)$", key)
    return int(m.group(1)) if m else 1


def newest_runs(items: list[dict]) -> list[dict]:
    """One project summary per story (same title and native title): the highest _rN, then the latest updatedAt."""
    best: dict[tuple, tuple] = {}
    order: list[tuple] = []
    for it in items:
        if it.get("error"):
            continue
        story = (it.get("title") or it["key"], it.get("nativeTitle") or "")
        rank = (run_number(it["key"]), it.get("updatedAt") or 0, it["key"])
        if story not in best:
            order.append(story)
        if story not in best or rank > best[story][0]:
            best[story] = (rank, it)
    return [best[s][1] for s in order]


def summary(folder) -> dict:
    p = folder.load()
    scenes = p.get("scenes") or []
    cover = p.get("coverImage") or next((s.get("keyframeImage") for s in scenes if s.get("keyframeImage")), None)
    return {"key": folder.key, "id": p.get("id"), "title": p.get("title"), "nativeTitle": p.get("nativeTitle"),
            "language": p.get("language"), "isPilot": bool(p.get("isPilot")), "beats": len(scenes),
            "clips": sum(1 for s in scenes if s.get("videoClipUrl")), "cover": cover,
            "palette": [sw.get("hex") for sw in (p.get("styleProfile") or {}).get("palette") or []][:5],
            "updatedAt": p.get("updatedAt")}
