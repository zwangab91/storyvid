"""The web fonts Paperwing's index.html loads from Google Fonts, as local variable-font files.

    family=Fraunces:ital,opsz,wght@0,9..144,500;0,9..144,600;0,9..144,700;1,9..144,400
    family=IBM+Plex+Mono:wght@400;500        (not used by the canvas; "JetBrains Mono" is never loaded)
    family=Noto+Sans+SC:wght@400;500;600
    family=Noto+Serif+SC:wght@500;600;700
    family=Plus+Jakarta+Sans:wght@400;500;600;700

The files are the upstream variable fonts from github.com/google/fonts, cached under $PAPERWING_FONTS (default
~/.cache/paperwing/fonts). Weights resolve with the CSS font-matching rules against the weights the page loads, and
Fraunces gets optical sizing from the font size, as Chrome's font-optical-sizing: auto does; its SOFT and WONK axes,
which the page does not request, stay at the font's defaults.
"""
from __future__ import annotations

import os
import urllib.parse
import urllib.request

FILES = {
    "Fraunces": ("ofl/fraunces/Fraunces[SOFT,WONK,opsz,wght].ttf", (500, 600, 700)),
    "Noto Serif SC": ("ofl/notoserifsc/NotoSerifSC[wght].ttf", (500, 600, 700)),
    "Noto Sans SC": ("ofl/notosanssc/NotoSansSC[wght].ttf", (400, 500, 600)),
    "Plus Jakarta Sans": ("ofl/plusjakartasans/PlusJakartaSans[wght].ttf", (400, 500, 600, 700)),
}
RAW = "https://raw.githubusercontent.com/google/fonts/main/"


def font_dir() -> str:
    return os.environ.get("PAPERWING_FONTS") or os.path.expanduser("~/.cache/paperwing/fonts")


def font_path(family: str) -> str:
    rel, _ = FILES[family]
    root = font_dir()
    for cand in (os.path.join(root, rel), os.path.join(root, os.path.basename(rel))):
        if os.path.isfile(cand):
            return cand
    dest = os.path.join(root, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    url = RAW + urllib.parse.quote(rel)
    with urllib.request.urlopen(url, timeout=120) as r, open(dest + ".part", "wb") as f:
        f.write(r.read())
    os.replace(dest + ".part", dest)
    return dest


def match_weight(desired: int, available) -> int:
    """CSS Fonts 4 §5.2 weight matching."""
    av = sorted(available)
    if desired in av:
        return desired
    if 400 <= desired <= 500:
        up = [w for w in av if desired < w <= 500]
        if up:
            return up[0]
        down = [w for w in av if w < desired]
        if down:
            return down[-1]
        return [w for w in av if w > 500][0]
    if desired < 400:
        down = [w for w in av if w < desired]
        return down[-1] if down else av[0]
    up = [w for w in av if w > desired]
    return up[0] if up else av[-1]


def axes_for(family: str, weight: int, size_px: float) -> dict:
    w = match_weight(weight, FILES[family][1])
    ax = {"wght": w}
    if family == "Fraunces":
        ax.update({"opsz": max(9.0, min(144.0, float(size_px))), "SOFT": 0.0, "WONK": 1.0})
    return ax
