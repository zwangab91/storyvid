"""A CanvasRenderingContext2D stand-in on Skia (the library Chrome draws canvases with).

It covers the calls Paperwing's cinemaEngine makes: fillRect, strokeRect, drawImage with translate/rotate, linear and
radial gradients, globalAlpha, save/restore, and text (font shorthand, measureText, fillText with textAlign). Text is
shaped with HarfBuzz through Skia's paragraph module, falling back from family to family per character as the font
list in the CSS `font` value says, with the families resolved to the web fonts Paperwing's page loads (fonts.py).
Each drawing operation is blended on its own with the current globalAlpha, as the canvas does.
"""
from __future__ import annotations

import math
import re
from collections import OrderedDict

import numpy as np
import skia

from .fonts import FILES, axes_for, font_path

tl = skia.textlayout


def _tag(s: str) -> int:
    return int.from_bytes(s.encode(), "big")


def parse_color(s: str) -> tuple[float, float, float, float]:
    s = s.strip()
    if s.startswith("#"):
        h = s[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, 1.0
    m = re.match(r"rgba?\(([^)]*)\)", s)
    if m:
        parts = [p.strip() for p in m.group(1).split(",")]
        r, g, b = (float(p) / 255 for p in parts[:3])
        a = float(parts[3]) if len(parts) > 3 else 1.0
        return r, g, b, a
    raise ValueError(f"unsupported color {s!r}")


def _argb(c, alpha_mul=1.0) -> int:
    r, g, b, a = c
    return skia.ColorSetARGB(int(round(max(0, min(1, a * alpha_mul)) * 255)), int(round(r * 255)),
                             int(round(g * 255)), int(round(b * 255)))


class Gradient:
    def __init__(self, kind, args):
        self.kind, self.args, self.stops = kind, args, []

    def add_color_stop(self, offset: float, color: str):
        self.stops.append((float(offset), parse_color(color)))

    def shader(self, alpha: float):
        pos = [s[0] for s in self.stops]
        cols = [_argb(s[1], alpha) for s in self.stops]
        if self.kind == "linear":
            x0, y0, x1, y1 = self.args
            return skia.GradientShader.MakeLinear([skia.Point(x0, y0), skia.Point(x1, y1)], cols, pos)
        x0, y0, r0, x1, y1, r1 = self.args
        return skia.GradientShader.MakeTwoPointConical(skia.Point(x0, y0), r0, skia.Point(x1, y1), r1, cols, pos)


class FontBook:
    """Typeface instances for (family, weight, size), registered under unique names for the paragraph module."""

    def __init__(self):
        self.provider = tl.TypefaceFontProvider()
        self.collection = tl.FontCollection()
        self.collection.setDefaultFontManager(self.provider)
        self.unicode = skia.Unicode.ICU_Make()
        self.base: dict[str, skia.Typeface] = {}
        self.names: dict[tuple, str] = {}

    def alias(self, family: str, weight: int, size: float) -> str | None:
        if family not in FILES:
            return None  # e.g. "JetBrains Mono", Georgia, generic families: not loaded by the page
        ax = axes_for(family, weight, size)
        key = (family, tuple(sorted(ax.items())))
        if key not in self.names:
            if family not in self.base:
                self.base[family] = skia.Typeface.MakeFromFile(font_path(family))
            VP = skia.FontArguments.VariationPosition
            # keep every piece referenced until makeClone returns: the bindings hold raw pointers into them
            coords = VP.Coordinates([VP.Coordinate(_tag(k), float(v)) for k, v in ax.items()])
            pos = VP(coords)
            args = skia.FontArguments()
            args.setVariationDesignPosition(pos)
            face = self.base[family].makeClone(args)
            got = {c.axis: c.value for c in face.getVariationDesignPosition()}
            if any(abs(got.get(_tag(k), v) - v) > 1e-3 for k, v in ax.items()):
                raise RuntimeError(f"font variation not applied for {family} {ax}: {got}")
            name = f"pw{len(self.names)}-{family}"
            self.provider.registerTypeface(face, name)
            self._keep = getattr(self, "_keep", []) + [coords, pos, args, face]
            self.names[key] = name
        return self.names[key]


def parse_font(font: str):
    m = re.match(r"^\s*(\d+)\s+(\d+(?:\.\d+)?)px\s+(.+)$", font)
    if not m:
        raise ValueError(f"unsupported font {font!r}")
    fams = [f.strip().strip("\"'") for f in m.group(3).split(",")]
    return int(m.group(1)), float(m.group(2)), fams


class Ctx:
    def __init__(self, width: int, height: int, fonts: FontBook | None = None):
        self.width, self.height = width, height
        self.surface = skia.Surface(width, height)
        self.c = self.surface.getCanvas()
        self.fonts = fonts or FontBook()
        self.st = {"alpha": 1.0, "fill": "#000000", "stroke": "#000000", "line_width": 1.0,
                   "font": '400 10px "Plus Jakarta Sans"', "align": "start"}
        self.stack = []
        self._paras: OrderedDict = OrderedDict()
        self.sampling = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kNone)  # imageSmoothingQuality low

    # ------------------------------------------------------------------ state

    def save(self):
        self.stack.append(dict(self.st))
        self.c.save()

    def restore(self):
        self.st = self.stack.pop()
        self.c.restore()

    @property
    def global_alpha(self):
        return self.st["alpha"]

    @global_alpha.setter
    def global_alpha(self, v):
        if math.isfinite(v) and 0 <= v <= 1:  # the canvas ignores out-of-range values
            self.st["alpha"] = float(v)

    def set(self, **kw):
        for k, v in kw.items():
            self.st[k] = v

    def translate(self, x, y):
        self.c.translate(x, y)

    def rotate(self, rad):
        self.c.rotate(math.degrees(rad))

    # ------------------------------------------------------------------ shapes and images

    def _paint(self, style, stroke=False) -> skia.Paint:
        p = skia.Paint(AntiAlias=True)
        if isinstance(style, Gradient):
            p.setColor(0xFF000000)
            p.setShader(style.shader(self.st["alpha"]))
        else:
            p.setColor(_argb(parse_color(style), self.st["alpha"]))
        if stroke:
            p.setStyle(skia.Paint.kStroke_Style)
            p.setStrokeWidth(self.st["line_width"])
        return p

    def fill_rect(self, x, y, w, h):
        self.c.drawRect(skia.Rect.MakeXYWH(x, y, w, h), self._paint(self.st["fill"]))

    def stroke_rect(self, x, y, w, h):
        self.c.drawRect(skia.Rect.MakeXYWH(x, y, w, h), self._paint(self.st["stroke"], stroke=True))

    def draw_image(self, image: skia.Image, dx, dy, dw, dh):
        p = skia.Paint(AntiAlias=True)
        p.setAlphaf(self.st["alpha"])
        self.c.drawImageRect(image, skia.Rect.MakeXYWH(dx, dy, dw, dh), self.sampling, p)

    # ------------------------------------------------------------------ text

    def _para(self, text: str, color: int | None):
        key = (text, self.st["font"], color)
        hit = self._paras.get(key)
        if hit is not None:
            self._paras.move_to_end(key)
            return hit
        weight, size, fams = parse_font(self.st["font"])
        names = [n for n in (self.fonts.alias(f, weight, size) for f in fams) if n]
        ts = tl.TextStyle()
        ts.setFontFamilies(names)
        ts.setFontSize(size)
        paint = skia.Paint(AntiAlias=True)
        paint.setColor(color if color is not None else 0xFF000000)
        ts.setForegroundPaint(paint)
        ps = tl.ParagraphStyle()
        ps.setTextStyle(ts)
        b = tl.ParagraphBuilder.make(ps, self.fonts.collection, self.fonts.unicode)
        b.addText(text)
        para = b.Build()
        para.layout(1e7)
        self._paras[key] = para
        if len(self._paras) > 600:
            self._paras.popitem(last=False)
        return para

    def measure_text(self, text: str) -> float:
        return self._para(text, None).MaxIntrinsicWidth

    def fill_text(self, text: str, x: float, y: float):
        if not text:
            return
        color = _argb(parse_color(self.st["fill"]), self.st["alpha"])
        para = self._para(text, color)
        width = para.MaxIntrinsicWidth
        align = self.st["align"]
        if align == "center":
            x -= width / 2
        elif align in ("right", "end"):
            x -= width
        para.paint(self.c, x, y - para.AlphabeticBaseline)

    # ------------------------------------------------------------------ output

    def rgba(self) -> np.ndarray:
        return self.surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)


def image_from_rgba(arr: np.ndarray) -> skia.Image:
    return skia.Image.fromarray(np.ascontiguousarray(arr), colorType=skia.kRGBA_8888_ColorType)


def image_from_file(path: str) -> skia.Image:
    with open(path, "rb") as f:
        img = skia.Image.MakeFromEncoded(skia.Data.MakeWithCopy(f.read()))
    if img is None:
        raise ValueError(f"could not decode {path}")
    return img.makeRasterImage()
