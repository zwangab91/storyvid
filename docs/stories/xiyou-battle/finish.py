"""悟空战哪吒, the golden-silk picture the owner chose, with 悟空's six hands on three staffs (ch. 4: 六隻手拿著三條棒架住).

    python finish.py <original.png> <touched-up take.png> <out.png>

The original (experiments/style-gpt-gongbi-2) had four hands and more than three staffs. The paid touch-up
(experiments/style-touch-battle-2, take 3) drew the two missing arms and left marks: the outlines of the staffs taken away, a
staff with no upper half, two sleeves with blurred edges. This finishes it by hand at twice the size, and free: silk, staffs,
gold ends and the sixth hand are copied from the original's own pixels; the two sleeves' missing edges are painted in. Then it
goes back to the original's size, and every pixel outside the finished places is the original's, unchanged.

Points are measured on enlarged crops: c() takes a point of the crop (360,140)-(900,540) at 3.5 times, v() one of its lower
left corner at 1.85 times that."""

import math
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

K = 2  # worked at twice the picture's size


def twice(path):
    im = Image.open(path).convert("RGB")
    return im.resize((im.width * K, im.height * K), Image.LANCZOS)


O1 = Image.open(sys.argv[1]).convert("RGB")
OLD, T3 = twice(sys.argv[1]), twice(sys.argv[2])
W, H = OLD.size


def c(x, y):
    return ((360 + x / 3.5) * K, (140 + y / 3.5) * K)  # a point of looks/t3.png


def poly(pts, soft=1.0, crop=True):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([c(*p) if crop else (p[0] * K, p[1] * K) for p in pts], fill=255)
    return m.filter(ImageFilter.GaussianBlur(soft * K)) if soft else m


def arr(im):
    return np.asarray(im).astype(np.float64)


def img(a):
    return Image.fromarray(np.clip(np.rint(a), 0, 255).astype(np.uint8))


def over(base, top, m):
    return Image.composite(top, base, m)


def blur(a, r):
    return arr(img(a).filter(ImageFilter.GaussianBlur(r)))


# ---- clean silk: the weave of a bare patch of the painting, on the local colour of the silk


def silk_plate(im, holes, r=26):
    """`im` with everything in `holes` (bool) replaced: the colour around it, and the weave of bare silk."""
    a = arr(im)
    w = (~holes).astype(np.float64)

    def box(x):
        for ax in (0, 1):
            n = x.shape[ax]
            pad = [(0, 0)] * x.ndim
            pad[ax] = (r + 1, r)
            s = np.cumsum(np.pad(x, pad, mode="edge"), axis=ax)
            x = (np.take(s, range(2 * r + 1, 2 * r + 1 + n), ax) - np.take(s, range(n), ax)) / (2 * r + 1)
        return x

    def g(x):
        return box(box(x))

    top, bot = g(a * w[..., None]), g(w[..., None])
    rough = (a * w[..., None]).sum((0, 1)) / w.sum()
    low = (top + rough * 0.02) / (bot + 0.02)
    x0, y0, x1, y1 = [v * K for v in (560, 20, 760, 140)]  # bare silk between the two companies
    p = a[y0:y1, x0:x1]
    hf = p - blur(p, 8 * K)
    tile = np.concatenate([np.concatenate([hf, hf[:, ::-1]], 1), np.concatenate([hf, hf[:, ::-1]], 1)[::-1]], 0)
    ty, tx = tile.shape[:2]
    tex = np.tile(tile, (H // ty + 1, W // tx + 1, 1))[:H, :W]
    return img(low + tex)


# ---- the staff of the painting, laid straight: its left gold end, black shaft, right gold end


def staff():
    x1, y1, x2, y2 = [v * K for v in (124, 232.5, 457, 182)]
    ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
    L = int(math.hypot(x2 - x1, y2 - y1))
    h = 13 * K
    r = OLD.rotate(ang, resample=Image.BICUBIC, center=(x1, y1))
    return r.crop((int(x1), int(y1 - h), int(x1 + L), int(y1 + h)))


def shape(w, h, fn, soft=0.7):
    m = Image.new("L", (w, h), 0)
    fn(ImageDraw.Draw(m))
    return m.filter(ImageFilter.GaussianBlur(soft))


def straight(length):
    """The whole staff, its hand taken out and the shaft made `length` long (2x pixels); -> picture, mask."""
    s = staff()
    parts = [(0, 146), (206, 673)]
    more = length - sum(b - a for a, b in parts)
    parts = [(0, 146), (206, 400)] + ([(300, 300 + more)] if more > 0 else []) + [(400, 673)]
    out = Image.new("RGB", (sum(b - a for a, b in parts), s.height))
    x = 0
    for a, b in parts:
        out.paste(s.crop((a, 0, b, s.height)), (x, 0))
        x += b - a
    w = out.width

    def fn(d):
        d.rectangle((60, 14, w - 60, 37), fill=255)
        d.rounded_rectangle((2, 10, 129, 40), 12, fill=255)
        d.rounded_rectangle((w - 101, 12, w - 3, 41), 8, fill=255)

    return out, shape(w, s.height, fn)


def lay(base, pic, m, x1, y1, x2, y2):
    """`pic` (level, left to right) along the line from (x1,y1) to (x2,y2), 2x pixels; -> picture, mask on the canvas."""
    ang = -math.degrees(math.atan2(y2 - y1, x2 - x1))
    P = Image.new("RGB", (W, H))
    M = Image.new("L", (W, H), 0)
    at = (int(round(x1)), int(round(y1 - pic.height / 2)))
    P.paste(pic, at)
    M.paste(m, at)
    return P.rotate(ang, resample=Image.BICUBIC, center=(x1, y1)), M.rotate(
        ang, resample=Image.BICUBIC, center=(x1, y1)
    )


def minus(m, n):
    return Image.fromarray((np.asarray(m).astype(float) * (255 - np.asarray(n).astype(float)) / 255).astype(np.uint8))


def times(m, n):
    return Image.fromarray((np.asarray(m).astype(float) * np.asarray(n).astype(float) / 255).astype(np.uint8))


def finish():
    im = T3.copy()
    # 1. the marks the taken-away staffs left on the silk
    wipe = [
        [(965, 705), (1175, 362), (1262, 350), (1284, 398), (1255, 425), (1010, 712)],
        [(826, 700), (1000, 640), (1078, 712), (1050, 800), (1048, 900), (830, 968)],
        [(1096, 850), (1290, 798), (1365, 808), (1385, 842), (1290, 842), (1100, 900)],
        [(1428, 822), (1600, 850), (1688, 870), (1684, 892), (1570, 884), (1442, 864)],
        [(500, 1140), (520, 1072), (600, 1058), (592, 1120), (560, 1160)],
        [(757, 725), (800, 722), (835, 730), (790, 900), (745, 900), (722, 905)],
        [(655, 1060), (720, 1040), (740, 1100), (650, 1270), (612, 1250)],
        [(560, 1150), (600, 1100), (612, 1250), (560, 1255)],
    ]
    busy = np.zeros((H, W), bool)
    for q in wipe:
        busy |= np.asarray(poly(q, 0)) > 0
    lf = blur(arr(im), 30 * K)
    far = np.abs(arr(im) - lf).max(-1) > 26
    far = np.asarray(Image.fromarray((far * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) > 0
    clean = silk_plate(im, busy | far)
    for q in wipe:
        im = over(im, clean, poly(q, 1.2))
    im = over(
        im, OLD, poly([(500, 1262), (655, 1240), (690, 1330), (470, 1330)], 1.5)
    )  # the cloud the staff's foot covered
    # 2. the third staff, whole, through the two hands
    axis = lambda y: (713.5 + (810 - y) * 0.268, y)
    pic, m = straight(636)
    a, b = c(*axis(1238)), c(*axis(162))
    P, M = lay(im, pic, m, *a, *b)
    lower = poly(
        [
            (585, 985),
            (598, 935),
            (640, 908),
            (690, 905),
            (728, 935),
            (724, 985),
            (712, 1010),
            (690, 1032),
            (668, 1020),
            (640, 1012),
            (610, 1008),
        ],
        0.35,
    )
    upper = poly(
        [
            (738, 660),
            (748, 640),
            (760, 633),
            (775, 640),
            (785, 628),
            (792, 610),
            (812, 610),
            (818, 650),
            (808, 690),
            (790, 722),
            (765, 718),
            (745, 704),
        ],
        0.35,
    )
    M = minus(minus(M, lower), upper)
    im = over(im, P, M)
    # 3. the right gold end of the raised staff
    st = staff()
    e = st.crop((548, 0, 673, 52))
    em = shape(
        125, 52, lambda d: (d.rectangle((0, 12, 40, 38), fill=255), d.rounded_rectangle((23, 10, 123, 42), 8, fill=255))
    )
    A = c(388, 139.6)
    P, M = lay(im, e, em, *A, A[0] + 1000, A[1] - 151.7)
    im = over(im, P, M)
    # 4. the staff under the sixth hand, and the stub of the one taken away
    im = over(im, OLD, poly([(140, 1303), (226, 1335), (230, 1352), (138, 1316)], 0.5))
    # (the cloud 38 px to its right covers the stub)
    dx, dy = int(38 * K), int(5 * K)
    moved = Image.new("RGB", (W, H))
    moved.paste(OLD, (-dx, -dy))
    im = over(
        im,
        moved,
        poly(
            [(318, 1346), (338, 1312), (352, 1300), (400, 1322), (398, 1352), (372, 1384), (362, 1358), (345, 1348)],
            0.8,
        ),
    )
    return im


def curve(pts, n=24):
    """A smooth line through the points (Catmull-Rom)."""
    q = [pts[0], *pts, pts[-1]]
    out = []
    for a, b, d, e in zip(q, q[1:], q[2:], q[3:]):
        for k in range(n):
            s = k / n
            out.append(
                tuple(
                    0.5
                    * (
                        (2 * b[i])
                        + (-a[i] + d[i]) * s
                        + (2 * a[i] - 5 * b[i] + 4 * d[i] - e[i]) * s * s
                        + (-a[i] + 3 * b[i] - 3 * d[i] + e[i]) * s**3
                    )
                    for i in (0, 1)
                )
            )
    return out + [pts[-1]]


def line(pts, width, soft=0.35):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).line([c(*p) for p in curve(pts)], fill=255, width=width, joint="curve")
    return m.filter(ImageFilter.GaussianBlur(soft * K))


def bare(im, box, thr):
    """Where `im` shows bare silk inside `box` (crop points): close to the silk's colour, away from any line."""
    a = arr(im)
    x0, y0, x1, y1 = (int(v) for v in (*c(*box[:2]), *c(*box[2:])))
    m = np.zeros((H, W), np.uint8)
    ref = np.median(arr(im.crop(tuple(int(v) for v in (*c(590, 250), *c(680, 420))))).reshape(-1, 3), 0)
    d = np.abs(blur(a[y0:y1, x0:x1], 1.2) - ref).max(-1)
    m[y0:y1, x0:x1] = (d < thr) * 255
    k = Image.fromarray(m).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(5))
    return k.filter(ImageFilter.GaussianBlur(0.8))


def v(x, y):
    return (x / 1.85, 880 + y / 1.85)  # a point of looks/old_new6.png's left half, as a crop point


def vp(pts):
    return [v(*q) for q in pts]


def shifted(im, dx, dy):
    o = Image.new(im.mode, im.size)
    o.paste(im, (int(round(dx * K)), int(round(dy * K))))
    return o


def sleeves(im):
    grain = arr(silk_plate(OLD, np.zeros((H, W), bool)))
    grain = grain - blur(grain, 5 * K)
    ref = np.median(arr(T3.crop(tuple(int(q) for q in (*c(545, 440), *c(566, 540))))).reshape(-1, 3), 0)
    red = img(np.broadcast_to(ref, (H, W, 3)) + grain * 0.7)
    shade = img(np.broadcast_to(ref * 0.78, (H, W, 3)) + grain * 0.6)
    ink = Image.new("RGB", (W, H), (92, 48, 34))
    soft = lambda m, k: m.point(lambda q: int(q * k))
    # the fifth arm's sleeve goes on behind the right-hand head
    inner = [(500, 346), (491, 376), (480, 404), (466, 430), (452, 450)]
    head = poly(
        [
            (400, 380),
            (432, 402),
            (448, 420),
            (464, 438),
            (478, 461),
            (487, 482),
            (490, 502),
            (494, 522),
            (496, 545),
            (501, 565),
            (508, 583),
            (508, 600),
            (501, 614),
            (400, 640),
        ],
        0.4,
    )
    p5 = minus(
        poly(
            curve(inner)
            + [(460, 560), (505, 600), (520, 612), (530, 604), (541, 560), (545, 480), (536, 420), (522, 372)],
            0.5,
        ),
        head,
    )
    solid = poly([(534, 345), (600, 345), (600, 630), (522, 630), (541, 560), (545, 470)], 3)
    im = over(im, red, minus(p5, solid))
    im = over(
        im,
        shade,
        soft(
            times(
                poly(
                    curve(inner) + [(470, 480), (500, 560), (512, 600), (506, 540), (492, 470), (497, 410), (509, 356)],
                    2.5,
                ),
                p5,
            ),
            0.75,
        ),
    )
    im = over(im, ink, soft(minus(line(inner, 2), head), 0.85))
    im = over(im, ink, soft(times(line([(536, 470), (520, 500), (508, 540)], 2, 0.5), p5), 0.6))
    # the sixth arm: the original painting back in place, then the arm, then the hand he already has on this very staff
    back = poly(
        vp(
            [
                (-40, -60),
                (720, -60),
                (720, 420),
                (690, 560),
                (650, 700),
                (596, 800),
                (572, 836),
                (585, 868),
                (560, 900),
                (395, 905),
                (-40, 720),
            ]
        ),
        0.8,
    )
    im = over(im, OLD, back)
    dx, dy = -12, -8
    q = lambda pts: [(x + dx * 3.5 * 1.85, y + dy * 3.5 * 1.85) for x, y in pts]
    left = q([(372, 205), (330, 262), (296, 330), (272, 400), (262, 455), (268, 505), (290, 540), (330, 560)])
    body = poly(
        vp(
            curve(left)
            + q(
                [
                    (374, 541),
                    (388, 562),
                    (372, 620),
                    (338, 692),
                    (330, 740),
                    (420, 780),
                    (480, 775),
                    (494, 745),
                    (517, 700),
                    (549, 640),
                    (575, 565),
                    (592, 515),
                    (600, 476),
                    (603, 462),
                    (595, 424),
                    (563, 378),
                    (503, 342),
                    (440, 322),
                ]
            )
        ),
        0.45,
    )
    above = poly(
        vp(
            [
                (228, -60),
                (228, 116),
                (300, 185),
                (372, 226),
                (410, 275),
                (416, 312),
                (452, 347),
                (530, 361),
                (600, 349),
                (640, 330),
                (720, 338),
                (888, 338),
                (888, -60),
            ]
        ),
        0.4,
    )
    body = minus(body, above)
    arm = over(
        shifted(T3, dx, dy),
        red,
        minus(
            poly(
                vp(
                    q(
                        [
                            (360, 150),
                            (230, 330),
                            (220, 560),
                            (300, 560),
                            (300, 520),
                            (330, 440),
                            (420, 372),
                            (470, 330),
                            (470, 250),
                        ]
                    )
                ),
                3,
            ),
            Image.new("L", (W, H), 0),
        ),
    )
    arm = over(
        arm,
        shade,
        soft(
            poly(
                vp(
                    [
                        (228, 110),
                        (300, 180),
                        (372, 222),
                        (410, 275),
                        (420, 320),
                        (470, 352),
                        (400, 372),
                        (330, 352),
                        (262, 340),
                    ]
                ),
                5,
            ),
            0.8,
        ),
    )
    im = over(im, arm, body)
    im = over(im, ink, soft(minus(line(vp(left), 2), above), 0.9))
    for fold in (
        [(330, 250), (330, 320), (352, 390)],
        [(296, 350), (312, 410), (300, 470)],
        [(372, 262), (392, 310), (440, 346)],
    ):
        im = over(im, ink, soft(times(line(vp(q(fold)), 2, 0.45), body), 0.55))
    hx, hy = 172, 66.5
    hand = [
        (224, 430),
        (227, 424),
        (232, 421),
        (240, 421),
        (246, 424.5),
        (253, 431),
        (258, 437),
        (261.2, 443),
        (260, 446.5),
        (255.5, 444.5),
        (253.5, 444),
        (251.5, 450),
        (251, 455.5),
        (254, 457.5),
        (250, 460.7),
        (246, 460.3),
        (242, 459.3),
        (238, 457.7),
        (233, 455.3),
        (229, 452.6),
        (226, 448.4),
        (224, 444.5),
        (224.3, 436),
    ]
    im = over(im, shifted(OLD, hx, hy), shifted(poly(hand, 0.35, False), hx, hy))
    return im


if __name__ == "__main__":
    im = sleeves(finish())
    d = np.abs(arr(im) - arr(OLD)).max(-1) > 3
    m = Image.fromarray((d * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    m1 = m.resize(O1.size, Image.BOX).point(lambda q: 255 if q else 0)
    fin = Image.composite(im.resize(O1.size, Image.LANCZOS), O1, m1)
    fin.save(sys.argv[3])
    ch = np.abs(arr(fin) - arr(O1)).max(-1) > 0
    ys, xs = np.where(ch)
    print(
        f"{ch.mean():.2%} of the picture changed, inside ({xs.min()},{ys.min()})-({xs.max()},{ys.max()}); every other pixel is the original's"
    )
