"""The Paperwing house look for people (a deviation, off by default): paperwing/house_look.toml, read and checked once,
at import.

A manifest's "house_look" names an entry: one of NAMES ("people", or a folk such as "chinese"), or OFF. text(name) is
what the film is drawn with: PEOPLE, followed by that folk's text for a folk entry. The film keeps it in its
styleProfile (KEY: the text; NAME_KEY: the name), so later runs and the site's Generate buttons send it, and
pipeline.compile_carle_style_block adds it to the style block of every picture request (the character sheets and the
keyframes). put() gives a styleProfile its house look, or takes it away.

This module reads data only (it imports nothing of the pipeline), so manifest.py and studio.py can both use it.
"""
from __future__ import annotations

import os
import tomllib

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "house_look.toml")
PEOPLE_ONLY = "people"  # the people text alone, for a story with no particular folk
OFF = "off"  # a manifest's "house_look": "off" takes a film's saved house look away
KEY, NAME_KEY = "houseLook", "houseLookName"  # where a film keeps it, in its styleProfile


class HouseLookError(ValueError):
    """house_look.toml has something the pipeline cannot use."""


def _text(v, where: str) -> str:
    if not isinstance(v, str) or not v.strip():
        raise HouseLookError(f"house_look.toml: {where} must be a text")
    return v.strip()


def load(path: str = PATH) -> tuple[str, dict[str, str]]:
    """-> (PEOPLE, FOLK: folk name -> its text) from house_look.toml at `path`, checked; raises HouseLookError."""
    with open(path, "rb") as f:
        try:
            data = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise HouseLookError(f"house_look.toml: {e}") from None
    unknown = [k for k in data if k not in ("people", "folk")]
    if unknown:
        raise HouseLookError(f"house_look.toml: unknown {', '.join(unknown)} (it has people and [folk.<name>])")
    people = _text(data.get("people"), "people")
    tables = data.get("folk") or {}
    if not isinstance(tables, dict):
        raise HouseLookError("house_look.toml: folk must be tables, [folk.<name>] with a text")
    folk = {}
    for name, entry in tables.items():
        where = f"[folk.{name}]"
        if name in (PEOPLE_ONLY, OFF) or not name.isascii() or not name.replace("-", "").isalnum() \
                or name != name.lower():
            raise HouseLookError(f"house_look.toml: {where}: a folk is named in lower-case letters, and not "
                                 f"{PEOPLE_ONLY!r} or {OFF!r}")
        if not isinstance(entry, dict) or set(entry) != {"text"}:
            raise HouseLookError(f"house_look.toml: {where} must have a text, and only that")
        folk[name] = _text(entry["text"], f"{where} text")
    return people, folk


PEOPLE, FOLK = load()
NAMES = (PEOPLE_ONLY, *FOLK)  # what a manifest's "house_look" may name, besides OFF


def text(name: str) -> str:
    """The house look `name` (one of NAMES) as the film keeps it: the people text, then the folk's."""
    if name not in NAMES:
        raise KeyError(f"no house look {name!r} (house_look.toml has {', '.join(NAMES)})")
    return PEOPLE if name == PEOPLE_ONLY else f"{PEOPLE} {FOLK[name]}"


def put(style_profile: dict, name: str) -> bool:
    """Give a film's styleProfile the house look `name` (one of NAMES), or take it away (OFF), in place. -> whether
    anything changed."""
    if name == OFF:
        changed = KEY in style_profile or NAME_KEY in style_profile
        style_profile.pop(KEY, None)
        style_profile.pop(NAME_KEY, None)
        return changed
    want = {KEY: text(name), NAME_KEY: name}
    changed = any(style_profile.get(k) != v for k, v in want.items())
    style_profile.update(want)
    return changed


def described(style_profile: dict | None) -> str | None:
    """How a run's plan line names the house look a styleProfile has ("chinese"; "" for a text with no name), or
    None for none."""
    sp = style_profile or {}
    if not (isinstance(sp.get(KEY), str) and sp[KEY].strip()):
        return None
    return sp.get(NAME_KEY) if isinstance(sp.get(NAME_KEY), str) else ""
