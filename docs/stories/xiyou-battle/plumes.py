"""Two long pheasant plumes with yellow tufts on each of 悟空's crowns (tried on 2026-12-30, as the
television series has him; the owner took them off again).

    python plumes.py <picture from by_the_book.py --black-boots> <out.png>

The book gives the 鳳翅紫金冠 no plumes. They are the stage's: in use in Ming plays, and 悟空's in the 西游 plays (yzwb.net, 2026-03-15).
The crown, its wings and its purple and gold stay as painted. The plumes are painted at eight times the size and scaled down,
with the silk's own grain, and pass behind the raised staff and the hands."""

import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SRC, OUT = sys.argv[1:3]
im = Image.open(SRC).convert("RGB")
a = np.asarray(im).astype(float)
H, W = a.shape[:2]
Z = 8
X0, Y0, X1, Y1 = 80, 20, 680, 300
rng = np.random.default_rng(4)


def curve(pts, n=260):
    p = np.array(pts, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        t = np.linspace(0, 1, n // (len(p) - 1), endpoint=False)[:, None]
        a0, b, c, d = q[i - 1], q[i], q[i + 1], q[i + 2]
        out.append(0.5 * (2 * b + (c - a0) * t + (2 * a0 - 5 * b + 4 * c - d) * t**2 + (3 * b - a0 - 3 * c + d) * t**3))
    o = np.vstack(out + [p[-1:]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(o, axis=0).T))]
    k = np.arange(0, s[-1], 0.5)
    return np.c_[np.interp(k, s, o[:, 0]), np.interp(k, s, o[:, 1])], s[-1]


def P(p):
    return [((x - X0) * Z, (y - Y0) * Z) for x, y in p]


def feather(d, pts, w0=3.2):
    c, l = curve(pts)
    g = np.gradient(c, axis=0)
    g /= np.hypot(*g.T)[:, None]
    nrm = np.c_[-g[:, 1], g[:, 0]]
    s = np.linspace(0, 1, len(c))
    w = w0 * np.interp(s, [0, 0.05, 0.30, 0.75, 0.95, 1], [0.50, 0.80, 1, 0.66, 0.30, 0.06])
    w *= 1 + 0.05 * np.interp(
        np.arange(len(c)), np.arange(0, len(c) + 9, 9), rng.standard_normal(len(np.arange(0, len(c) + 9, 9)))
    )
    L, R = c + nrm * w[:, None], c - nrm * w[:, None]
    d.polygon(P(np.vstack([L, R[::-1]])), fill=(158, 100, 48, 255))
    for sgn in (1, -1):
        d.line(P(c + nrm * (w * 0.66 * sgn)[:, None]), fill=(206, 152, 82, 255), width=int(0.55 * Z), joint="curve")
    k = 6.0
    while k < l - 4:  # the dark bars, each half a little apart, none quite alike
        u = k / l
        for q in (L, R):
            i = int(k * 2 + rng.normal(0, 1.0))
            i = min(max(i, 2), len(c) - 4)
            f = 0.96 if rng.random() > 0.15 else 0.7
            a_, b_ = c[i + 2], c[i - 1] + (q[i - 1] - c[i - 1]) * f
            d.line(P([a_, b_]), fill=(66, 38, 26, 255), width=int(Z * (1.55 - 0.85 * u) * rng.uniform(0.8, 1.15)))
        k += np.interp(u, [0, 1], [7.6, 4.6]) * rng.uniform(0.88, 1.14)
    d.line(P(c), fill=(92, 56, 34, 255), width=int(0.45 * Z), joint="curve")
    for q in (L, R):
        d.line(P(q), fill=(80, 47, 30, 255), width=int(0.45 * Z), joint="curve")


def tuft(d, a0, a1, w=4.6):
    """a fluffy yellow tuft in three soft tiers, in a small gold holder"""
    a0, a1 = np.array(a0, float), np.array(a1, float)
    ax = (a1 - a0) / np.hypot(*(a1 - a0))
    n = np.array([-ax[1], ax[0]])
    l = np.hypot(*(a1 - a0))
    th = np.linspace(0, 2 * np.pi, 400)
    d.polygon(
        P([a0 - ax * 3.5 - n * 1.7, a0 - ax * 3.5 + n * 1.7, a0 + ax * 2 + n * 2.5, a0 + ax * 2 - n * 2.5]),
        fill=(214, 160, 62, 255),
        outline=(96, 58, 30, 255),
        width=int(0.4 * Z),
    )
    m = 7
    tiers = []
    for k in range(m):
        c = a0 + ax * (l * (k + 0.45) / m)
        r = w * [0.86, 1, 0.98, 1, 0.94, 0.86, 0.62][k]
        ph = rng.uniform(0, 6)
        rr = r * (
            1
            + 0.13 * np.abs(np.sin(9 * th + ph))
            + 0.05 * np.interp(th, np.linspace(0, 2 * np.pi, 14), rng.standard_normal(14))
        )
        tiers.append((c, r, c + (np.cos(th) * rr)[:, None] * n + (np.sin(th) * rr * 0.74)[:, None] * ax))
    for c, r, ring in tiers:
        d.line(P(np.vstack([ring, ring[:1]])), fill=(126, 76, 32, 255), width=int(1.1 * Z), joint="curve")
    for k, (c, r, ring) in enumerate(tiers):  # soft tiers that grow into one another
        d.polygon(P(ring), fill=(228, 172, 58, 255))
        for _ in range(34):
            q = rng.uniform(0, 2 * np.pi)
            v = np.cos(q) * n + np.sin(q) * 0.74 * ax
            lit = np.sin(q) > 0.15
            d.line(
                P([c + v * r * rng.uniform(0.0, 0.4), c + v * r * rng.uniform(0.8, 1.08)]),
                fill=(
                    [(250, 217, 122, 255), (240, 192, 82, 255)][rng.integers(2)]
                    if lit
                    else [(188, 126, 42, 255), (214, 154, 50, 255)][rng.integers(2)]
                ),
                width=int(0.38 * Z),
            )


PLUMES = [  # root, tuft's end, then the plume's points, half width
    ((354, 243), (343, 217), [(335, 176), (316, 152), (282, 140), (242, 144), (206, 164)], 3.2),
    ((301, 243), (306, 220), [(294, 184), (266, 165), (226, 161), (182, 174), (148, 202)], 3.1),
    ((268, 246), (256, 223), [(240, 199), (214, 187), (180, 186), (144, 198), (112, 226)], 3.0),
    ((393, 240), (401, 215), [(420, 166), (437, 118), (470, 74), (522, 54), (576, 72), (610, 112)], 3.3),
    ((436, 247), (425, 222), [(442, 180), (480, 128), (528, 98), (578, 104), (618, 142)], 3.1),
    ((466, 243), (471, 219), [(486, 186), (514, 154), (552, 138), (592, 148), (626, 184)], 3.0),
]
FRONT = [
    [
        (120, 223),
        (128, 220),
        (188, 211),
        (192, 206),
        (200, 203),
        (214, 203),
        (222, 205),
        (226, 210),
        (438, 176),
        (440, 168),
        (448, 164),
        (464, 164),
        (472, 171),
        (526, 162),
        (533, 168),
        (533, 176),
        (526, 181),
        (480, 188),
        (490, 197),
        (500, 212),
        (507, 227),
        (490, 240),
        (487, 224),
        (476, 204),
        (462, 202),
        (446, 199),
        (441, 195),
        (226, 229),
        (222, 236),
        (208, 236),
        (194, 233),
        (128, 240),
        (120, 236),
    ]
]
lay = Image.new("RGBA", ((X1 - X0) * Z, (Y1 - Y0) * Z), (0, 0, 0, 0))
d = ImageDraw.Draw(lay)
for root, end, pts, w in PLUMES:
    feather(d, [end] + pts, w)
for root, end, pts, w in PLUMES:
    tuft(d, root, end)
lay = lay.resize((X1 - X0, Y1 - Y0), Image.LANCZOS)
l = np.asarray(lay).astype(float)
fr = Image.new("L", (W * 4, H * 4), 0)
fd = ImageDraw.Draw(fr)
for q in FRONT:
    fd.polygon([(x * 4, y * 4) for x, y in q], fill=255)
fr = np.asarray(fr.resize((W, H), Image.LANCZOS)).astype(float) / 255
al = np.zeros((H, W))
col = np.zeros((H, W, 3))
al[Y0:Y1, X0:X1] = l[..., 3] / 255
col[Y0:Y1, X0:X1] = l[..., :3]
al *= 1 - fr
silk = a[60:150, 520:640].mean(-1)
tex = silk / np.asarray(Image.fromarray(silk.astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))).astype(float)
tex = np.vstack([np.hstack([tex, tex[:, ::-1]]), np.hstack([tex[::-1], tex[::-1, ::-1]])])
tex = np.tile(tex, (H // tex.shape[0] + 1, W // tex.shape[1] + 1))[:H, :W]
col = np.clip(col * (1 + (tex[..., None] - 1) * 0.9) * np.array([0.98, 0.965, 0.94]), 0, 255)
out = a * (1 - al[..., None]) + col * al[..., None]
r = np.clip(np.rint(out), 0, 255).astype(np.uint8)
Image.fromarray(r).save(OUT)
ch = np.abs(r.astype(int) - a.astype(int)).max(-1) > 0
ys, xs = np.where(ch)
print("changed %.2f%%" % (100 * ch.mean()), xs.min(), ys.min(), xs.max(), ys.max())
