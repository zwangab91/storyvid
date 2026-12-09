"""The budget of a film's one-scene fixes: the Generate buttons the site's pages send to the studio's Gemini service
(paperwing/service.py) instead of a whole run.

One ledger per film in the bucket, renders/fixes/<area>/<film>.json (renders/ is the part of the bucket that may be
rewritten; nothing is ever deleted):

    {"format": 1, "area": "films", "film": "pw_red", "capUsd": 5.0, "capSet": "<when>", "capBy": "studio",
     "calls": [<one record per paid call, as spend.json has them, plus "request" and "what">],
     "open": {"<request id>": {"usd": <estimate>, "what": "keyframe", "t": "<when>"}}}

What a fix may spend is the cap less what the fixes spent and what the ones still going are estimated at. A fix is
entered as "open" at its estimate before its first call (`reserve`, refused if that would pass the cap) and replaced by
its calls' real prices when it ends (`settle`), whether it worked or not. One that never ends (the service was
stopped mid-call) stays counted at its estimate, so the cap is never passed. Every write names the generation it
replaces, so two fixes at once cannot lose each other's records. Whole runs (Auto Produce, the Cloud Run job) have
their own budget per run and are recorded in the film's spend.json, not here.

Standard library plus gcs, so the site's function can read and set the cap.
"""
from __future__ import annotations

import json
import time

from .gcs import PreconditionFailed

FORMAT = 1
DEFAULT_CAP = 5.0  # what a film's fixes may spend until the owner sets another cap on the site
MAX_CAP = 50.0


class OverBudget(Exception):
    pass


def ledger_object(area: str, film: str) -> str:
    from .store import check_id
    check_id(area, film)
    return f"renders/fixes/{area}/{film}.json"


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def empty(area: str, film: str) -> dict:
    return {"format": FORMAT, "area": area, "film": film, "capUsd": DEFAULT_CAP, "calls": [], "open": {}}


def read(bucket, area: str, film: str) -> tuple[dict, str]:
    """The film's ledger (an empty one if it has none) and the generation a write must replace."""
    name = ledger_object(area, film)
    meta = bucket.meta(name)
    if meta is None:
        return empty(area, film), "0"
    gen = str(meta.get("generation"))
    try:
        led = bucket.read_json(name, gen)
    except Exception:  # replaced between the two reads
        return read(bucket, area, film)
    if not isinstance(led, dict):
        led = empty(area, film)
    led.setdefault("calls", [])
    led.setdefault("open", {})
    led.setdefault("capUsd", DEFAULT_CAP)
    return led, gen


def spent(led: dict) -> float:
    return round(sum(float(c.get("usd") or 0) for c in led.get("calls") or []), 4)


def running(led: dict, but: str | None = None) -> float:
    return round(sum(float(o.get("usd") or 0) for k, o in (led.get("open") or {}).items() if k != but), 4)


def summary(led: dict) -> dict:
    cap = float(led.get("capUsd") or 0)
    s, r = spent(led), running(led)
    return {"capUsd": round(cap, 2), "spentUsd": s, "runningUsd": r, "leftUsd": round(max(0.0, cap - s - r), 4),
            "fixes": len({c.get("request") for c in led.get("calls") or []}), "capSet": led.get("capSet"),
            "capBy": led.get("capBy")}


def update(bucket, area: str, film: str, change, tries: int = 10) -> dict:
    """Read the ledger, apply change(ledger) (which edits it in place or raises), and write it back if nobody wrote
    in between; otherwise read again and redo it. -> the ledger as written."""
    name = ledger_object(area, film)
    for _ in range(tries):
        led, gen = read(bucket, area, film)
        change(led)
        body = json.dumps(led, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        try:
            bucket.upload(name, body, create_only=False, if_generation=gen, cache_control="no-store")
            return led
        except PreconditionFailed:
            time.sleep(0.2)
    raise PreconditionFailed("the film's fix ledger kept changing; try again")


def reserve(bucket, area: str, film: str, request: str, usd: float, what: str) -> float:
    """Count a fix at its estimate before it starts. -> what its calls may spend in all (the cap less everything
    else, at least the estimate). OverBudget if the estimate does not fit."""
    room = {}

    def change(led):
        cap = float(led.get("capUsd") or 0)
        left = cap - spent(led) - running(led, request)
        if usd > left + 1e-9:
            raise OverBudget(f"This film's fixes have ${max(0.0, left):.2f} of their ${cap:.2f} budget left, and this "
                             f"{what} costs about ${usd:.2f}. Raise the fix budget (the Google Cloud panel) or run "
                             "Auto Produce, which has a budget of its own.")
        led["open"][request] = {"usd": round(usd, 4), "what": what, "t": _now()}
        room["left"] = left

    update(bucket, area, film, change)
    return round(room["left"], 4)


def settle(bucket, area: str, film: str, request: str, records: list[dict], what: str) -> dict:
    """The fix ended: its estimate gives way to its calls at their real prices."""
    def change(led):
        led["open"].pop(request, None)
        led["calls"].extend({**r, "request": request, "what": what} for r in records)
    return update(bucket, area, film, change)


def set_cap(bucket, area: str, film: str, usd: float, by: str = "studio") -> dict:
    if not isinstance(usd, (int, float)) or isinstance(usd, bool) or not 0 <= usd <= MAX_CAP:
        raise ValueError(f"the fix budget must be between $0 and ${MAX_CAP:.0f}")

    def change(led):
        led.update(capUsd=round(float(usd), 2), capSet=_now(), capBy=by)
    return update(bucket, area, film, change)


__all__ = ["DEFAULT_CAP", "MAX_CAP", "OverBudget", "ledger_object", "read", "reserve", "set_cap", "settle", "spent",
           "summary"]
