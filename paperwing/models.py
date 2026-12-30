"""The models a run may ask for besides Paperwing's own: paperwing/models.toml, read and checked once, at import.

PICTURES (name -> settings) are the models a manifest's "image_model" may name: Gemini ones by their Gemini name,
fal.ai ones as "fal:<name>". CLIPS (name -> settings) are the models its "clip_model" may name. Paperwing's own
models are not listed: its ported code chooses them (pipeline.py), as the parity check requires. What each setting
means is written in models.toml.

This module reads data only (it imports nothing of the pipeline), so fal.py and choices.py can both build on it.
"""
from __future__ import annotations

import os
import tomllib

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models.toml")


class ModelsError(ValueError):
    """models.toml has an entry the pipeline cannot use."""


NUMBER = (int, float)
# provider -> {setting: (type, required)}, for each kind of model
PICTURE_SETTINGS = {
    "gemini": {"provider": (str, True), "prices": (dict, True), "upcoming_usd": (NUMBER, True)},
    "fal": {"provider": (str, True), "edit": (str, True), "t2i": (str, True), "max_refs": (int, True),
            "usd": (NUMBER, True), "usd_per_ref": (NUMBER, True), "estimate": (bool, False), "mask": (str, False),
            "args": (dict, True)},
}
CLIP_SETTINGS = {
    "fal": {"provider": (str, True), "endpoint": (str, True), "usd_per_sec": (NUMBER, True), "frame": (str, True),
            "seconds": (list, True), "duration": (str, True), "sheets": (str, False), "max_prompt": (int, False),
            "args": (dict, True)},
}
DURATIONS = ("text", "number")  # how a clip's length is sent: "8" or 8
SHEETS = ("elements",)  # how a clip model takes the characters' sheets beside the first frame
GEMINI_PRICES = ("in", "out", "image_out")  # dollars per million tokens, as genai.PRICES has them


def _checked(kind: str, name: str, spec, settings: dict) -> dict:
    where = f"models.toml [{kind}.\"{name}\"]"
    if not isinstance(spec, dict):
        raise ModelsError(f"{where} must be a table of settings")
    provider = spec.get("provider")
    if provider not in settings:
        raise ModelsError(f"{where}: provider must be one of {', '.join(settings)}, not {provider!r}")
    allowed = settings[provider]
    unknown = [k for k in spec if k not in allowed]
    if unknown:
        raise ModelsError(f"{where}: unknown setting {', '.join(unknown)} (a {provider} model takes "
                          f"{', '.join(allowed)})")
    for key, (typ, required) in allowed.items():
        if key not in spec:
            if required:
                raise ModelsError(f"{where}: {key} is missing")
            continue
        value = spec[key]
        if isinstance(value, bool) and typ is not bool or not isinstance(value, typ):
            raise ModelsError(f"{where}: {key} has the wrong kind of value: {value!r}")
        if isinstance(value, NUMBER) and not isinstance(value, bool) and value < 0:
            raise ModelsError(f"{where}: {key} cannot be negative: {value!r}")
    return dict(spec)


def _picture(name: str, spec) -> dict:
    spec = _checked("pictures", name, spec, PICTURE_SETTINGS)
    where = f"models.toml [pictures.\"{name}\"]"
    if (spec["provider"] == "fal") != name.startswith("fal:"):
        raise ModelsError(f"{where}: a fal.ai picture model is named \"fal:<name>\", and only one is")
    if spec["provider"] == "gemini":
        prices = spec["prices"]
        bad = [k for k in prices if k not in GEMINI_PRICES or isinstance(prices[k], bool)
               or not isinstance(prices[k], NUMBER) or prices[k] < 0]
        if bad or not prices:
            raise ModelsError(f"{where}: prices takes dollars per million tokens for {', '.join(GEMINI_PRICES)}")
    elif spec["max_refs"] < 1:
        raise ModelsError(f"{where}: max_refs must be at least 1")
    return spec


def _clip(name: str, spec) -> dict:
    spec = _checked("clips", name, spec, CLIP_SETTINGS)
    where = f"models.toml [clips.\"{name}\"]"
    secs = spec["seconds"]
    if len(secs) != 2 or not all(isinstance(s, int) and not isinstance(s, bool) for s in secs) \
            or not 1 <= secs[0] <= secs[1]:
        raise ModelsError(f"{where}: seconds must be [shortest, longest], whole seconds, not {secs!r}")
    spec["seconds"] = tuple(secs)
    if spec["duration"] not in DURATIONS:
        raise ModelsError(f"{where}: duration must be one of {', '.join(DURATIONS)}, not {spec['duration']!r}")
    if "sheets" in spec and spec["sheets"] not in SHEETS:
        raise ModelsError(f"{where}: sheets must be one of {', '.join(SHEETS)}, not {spec['sheets']!r}")
    if spec.get("max_prompt", 1) < 1:
        raise ModelsError(f"{where}: max_prompt must be at least 1")
    return spec


def load(path: str = PATH) -> tuple[dict, dict]:
    """-> (PICTURES, CLIPS) from models.toml at `path`, each entry checked; raises ModelsError."""
    with open(path, "rb") as f:
        try:
            data = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise ModelsError(f"models.toml: {e}") from None
    unknown = [k for k in data if k not in ("pictures", "clips")]
    if unknown:
        raise ModelsError(f"models.toml: unknown table {', '.join(unknown)} (it has [pictures] and [clips])")
    pictures = {name: _picture(name, spec) for name, spec in data.get("pictures", {}).items()}
    clips = {name: _clip(name, spec) for name, spec in data.get("clips", {}).items()}
    return pictures, clips


PICTURES, CLIPS = load()
