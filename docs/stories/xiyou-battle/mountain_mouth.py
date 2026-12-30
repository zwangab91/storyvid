"""悟空 under the mountain without the two fangs (the owner's wish, 2026-12-30), to match the battle picture.

    python mountain_mouth.py <keyframe-style-mountain.png of experiments/style-gpt-gongbi-xiyou> <out.png>

Only the two teeth are painted over: the lip's line, the dark of the mouth, the tongue and the skin beside it, with the paint's grain.
"""

import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

a = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(float)
H, W = a.shape[:2]


def mask(ps, blur=0.6):
    m = Image.new("L", (W * 4, H * 4), 0)
    d = ImageDraw.Draw(m)
    for p in ps:
        d.polygon([(x * 4, y * 4) for x, y in p], fill=255)
    return np.asarray(m.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(blur))).astype(float) / 255


L = [(470, 491), (474, 487), (482, 483), (485, 484), (485, 490), (483, 500), (481, 506), (477, 506), (473, 498)]
R = [(528.5, 466), (536, 459), (540, 461), (540, 477), (537.5, 485), (532.5, 483), (530, 474)]
Z = 8
X0, Y0, X1, Y1 = 440, 440, 560, 530
lay = Image.fromarray(a[Y0:Y1, X0:X1].astype(np.uint8)).resize(((X1 - X0) * Z, (Y1 - Y0) * Z), Image.BICUBIC)
d = ImageDraw.Draw(lay)
P = lambda p: [((x - X0) * Z, (y - Y0) * Z) for x, y in p]
LIP = [(466, 497.2), (469, 493.6), (472, 490.9), (476, 488.0), (480, 485.8), (484, 484.0), (488, 482.4)]
d.polygon(P([(462, 480), (488, 472)] + LIP[::-1]), fill=(229, 184, 153))  # the upper lip's skin
d.polygon(
    P(LIP + [(488, 488.0), (482, 490.6), (476, 494.4), (470, 499.4), (464, 503)]), fill=(104, 62, 50)
)  # the dark of the mouth
d.polygon(
    P([(488, 488.0), (482, 490.6), (476, 494.4), (470, 499.4), (464, 503), (466, 508), (488, 509)]), fill=(199, 113, 88)
)  # the tongue
d.line(P(LIP), fill=(112, 64, 48), width=int(0.9 * Z), joint="curve")
d.line(
    P([(488, 488.0), (482, 490.6), (476, 494.4), (470, 499.4)]), fill=(160, 86, 68), width=int(0.8 * Z), joint="curve"
)
# the far corner: skin from above to below, the muzzle's own edge against the fur
top, bot = np.array([226, 181, 150.0]), np.array([224, 172, 143.0])
for y in np.arange(458, 486, 1 / Z):
    u = (y - 458) / 28
    d.line(P([(529, y), (538.6, y)]), fill=tuple(int(v) for v in top * (1 - u) + bot * u), width=2)
d.polygon(
    P([(526, 466.6), (529.5, 466.6), (532.2, 467.0), (530.2, 469.4), (529.2, 474), (526, 474)]), fill=(116, 66, 54)
)
d.line(P([(526, 467.0), (529.5, 466.3), (532.4, 466.9)]), fill=(112, 64, 48), width=int(0.8 * Z), joint="curve")
d.line(
    P([(539.4, 455), (539.6, 463), (539.4, 472), (538.6, 484)]), fill=(150, 104, 72), width=int(0.8 * Z), joint="curve"
)
lay = np.asarray(lay.filter(ImageFilter.GaussianBlur(0.55 * Z)).resize((X1 - X0, Y1 - Y0), Image.LANCZOS)).astype(float)
hp = a - np.stack(
    [
        np.asarray(Image.fromarray(a[..., k].astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))).astype(float)
        for k in range(3)
    ],
    -1,
)
tex = hp[455:475, 480:500]
tex = np.tile(np.vstack([np.hstack([tex, tex[:, ::-1]]), np.hstack([tex[::-1], tex[::-1, ::-1]])]), (3, 4, 1))[
    : Y1 - Y0, : X1 - X0
]
tex = np.clip(tex, -9, 9) * 0.75  # the paint's grain, from the lip
new = a.copy()
new[Y0:Y1, X0:X1] = lay + tex
m = np.maximum(mask([L], 0.8), mask([R], 0.8))[..., None]
out = a * (1 - m) + new * m
r = np.clip(np.rint(out), 0, 255).astype(np.uint8)
Image.fromarray(r).save(sys.argv[2])
c = np.abs(r.astype(int) - a.astype(int)).max(-1) > 0
print("changed %.3f%%" % (100 * c.mean()))
