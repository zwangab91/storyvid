"""悟空's fur, fangs and shoes put right by the book, in the finished battle picture (battle.png, from finish.py).

    python by_the_book.py <battle.png> <out.png> [--black-boots] [--no-fangs]

The owner asked for the yellow fur and the fangs of the pale mountain picture they like (experiments/style-gpt-gongbi-xiyou):
「一身黃毛」 (ch. 75), 「獠牙向外生」 (ch. 58). And in this fight he wears 「紫金冠 … 黃金甲 … 步雲鞋」 (ch. 4), the 「藕絲步雲履」 of ch. 3,
where the picture model had drawn black boots, which are ch. 2's 「烏靴」: --black-boots leaves those as they were,
--no-fangs his mouths.

Nothing is drawn again. A strand of fur keeps its place and its rank from dark to light and takes the colour the same rank has
in the mountain picture, deeper here because the ground is gold too. The boots' black becomes pale grey-blue silk below the
ankle and a white legging above it, under the picture's own gold clouds. The fangs are the only new shapes. All points are in
the picture's own pixels."""

import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SRC, OUT = sys.argv[1:3]
im = Image.open(SRC).convert("RGB")
a = np.asarray(im).astype(np.float64)
H, W = a.shape[:2]
FUR = {
    "head1": [
        (224, 262),
        (236, 255),
        (246, 261),
        (253, 268),
        (261, 280),
        (272, 271.5),
        (284, 265),
        (298, 261.5),
        (312, 262),
        (322, 267),
        (328, 259),
        (334, 267),
        (339, 280),
        (341, 300),
        (341, 325),
        (330, 334),
        (318, 338),
        (311, 352),
        (306, 362),
        (297, 362),
        (290, 353),
        (277, 337),
        (262, 329),
        (246, 321),
        (230, 308),
        (222, 300),
    ],
    "head2": [
        (335, 340),
        (341, 320),
        (341, 279),
        (350, 270),
        (362, 263),
        (378, 259.5),
        (394, 260.5),
        (404, 265),
        (411, 274),
        (414, 262),
        (420, 268),
        (422, 284),
        (420, 300),
        (418, 322),
        (408, 340),
        (400, 352),
        (392, 352),
        (384, 366),
        (372, 366),
        (362, 356),
        (350, 338),
    ],
    "head3": [
        (412, 264),
        (424, 268),
        (431, 279),
        (441, 271),
        (455, 264.5),
        (470, 261.5),
        (482, 265),
        (492, 272),
        (500, 284),
        (503, 320),
        (497, 333),
        (484, 337),
        (474, 346),
        (462, 344),
        (446, 341),
        (434, 333),
        (420, 336),
        (411, 338),
        (416, 322),
        (420, 300),
        (420, 284),
    ],
    "tuft1": [(253, 256), (256, 244), (268, 237), (284, 235), (284, 242), (272, 247), (266, 258), (260, 262)],
    "tuft2": [
        (337, 257),
        (338, 243),
        (350, 236),
        (346, 228),
        (362, 229),
        (367, 238),
        (362, 243),
        (350, 248),
        (348, 260),
    ],
    "tuft2r": [(384, 232), (388, 226), (400, 232), (405, 240), (398, 240), (388, 238)],
    "tuft3": [(424, 250), (428, 240), (444, 238), (448, 244), (438, 248), (434, 258), (428, 256)],
    "armA": [
        (178, 230),
        (208, 234),
        (204, 243),
        (199, 262),
        (195, 280),
        (180, 284),
        (168, 282),
        (158, 273),
        (164, 252),
    ],
    "armB": [
        (195, 400),
        (198, 391),
        (206, 385),
        (216, 382),
        (226, 385),
        (236, 394),
        (243, 408),
        (252, 424),
        (243, 428),
        (228, 424),
        (226, 436),
        (214, 426),
        (202, 414),
    ],
    "armC": [
        (515, 345),
        (520, 337),
        (540, 331),
        (560, 325),
        (570, 321),
        (568, 334),
        (561, 356),
        (545, 366),
        (530, 374),
        (520, 378),
        (516, 373),
        (513, 360),
        (513, 350),
    ],
    "armD": [
        (454, 424),
        (457, 417),
        (464, 411),
        (472, 406),
        (490, 406),
        (510, 409),
        (530, 410),
        (541, 411),
        (536, 422),
        (532, 434),
        (530, 442),
        (500, 445),
        (470, 446),
        (460, 440),
        (455, 433),
    ],
    "arm5": [
        (468, 196),
        (478, 186),
        (484, 188),
        (494, 204),
        (504, 218),
        (508, 223),
        (503, 236),
        (500, 239),
        (493, 232),
        (483, 215),
        (473, 204),
    ],
    "arm6": [
        (405, 470),
        (412, 459),
        (420, 455),
        (432, 455),
        (439, 459),
        (439, 468),
        (433, 484),
        (428, 498),
        (424, 498),
        (420, 489),
        (410, 487),
        (400, 490),
        (401, 478),
    ],
    "tailb": [(174, 471), (182, 467), (190, 468), (200, 478), (205, 482), (190, 480), (180, 475)],
    "tailc": [(151, 486.5), (160, 487), (178, 489), (172, 491), (163, 495), (154, 496)],
    "tail": [
        (33, 424),
        (38, 394),
        (58, 374),
        (80, 364),
        (106, 364),
        (128, 376),
        (142, 398),
        (152, 425),
        (161, 451),
        (156, 455),
        (147, 460),
        (136, 450),
        (125, 425),
        (114, 399),
        (98, 388),
        (80, 388),
        (68, 398),
        (60, 424),
        (50, 428),
    ],
}


def mask(pts, z=4):
    m = Image.new("L", (W * z, H * z), 0)
    ImageDraw.Draw(m).polygon([(x * z, y * z) for x, y in pts], fill=255)
    return np.asarray(m.resize((W, H), Image.BOX)).astype(float) / 255


def smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


b = np.asarray(im.filter(ImageFilter.GaussianBlur(0.8))).astype(float)
sat = (b[..., 0] - b[..., 2]) / np.maximum(b[..., 0], 1)
gr = b[..., 1] / np.maximum(b[..., 0], 1)
L = a @ [0.299, 0.587, 0.114]
Lb = b @ [0.299, 0.587, 0.114]
w = np.zeros((H, W))
for p in FUR.values():
    w = np.maximum(w, mask(p))
dark = 1 - smooth(Lb, 95, 125)  # the dark strands are brown, not saturated
kind = (
    np.maximum(smooth(sat, 0.60, 0.665), dark)
    * smooth(gr, 0.53, 0.59)
    * (1 - smooth(gr, 0.72, 0.76) * smooth(Lb, 150, 175))
)
w = w * kind
NOT = [  # skin, ears, eyes and the crowns' gold inside those outlines
    [(238, 281), (250, 282), (262, 291), (265, 300), (266, 312), (269, 322), (256, 322), (246, 312), (239, 298)],
    [
        (284, 284),
        (302, 279),
        (320, 290),
        (327, 280),
        (333, 281),
        (337, 283),
        (344, 297),
        (343, 300),
        (348, 316),
        (346, 322),
        (336, 321),
        (334, 302),
        (326, 304),
        (300, 306),
        (286, 300),
    ],
    [(358, 290), (372, 286), (392, 295), (406, 284), (417, 281), (418, 306), (396, 312), (364, 306)],
    [(420, 283), (430, 284), (438, 294), (439, 310), (442, 316), (434, 320), (424, 314), (419, 300)],
    [(454, 286), (470, 281), (488, 286), (496, 280), (503, 290), (503, 322), (470, 306), (456, 300)],
    [(250, 240), (258, 247), (267, 260), (262, 266), (252, 262), (246, 254)],
    [(330, 236), (341, 246), (350, 259), (348, 264), (336, 262)],
    [(360, 226), (371, 226), (371, 236), (362, 236)],
    [(352, 240), (358, 238), (363, 241), (357, 247), (350, 252)],
]
nm = np.zeros((H, W))
for q in NOT:
    nm = np.maximum(nm, mask(q))
w = w * (
    1
    - np.asarray(Image.fromarray((nm * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))).astype(float) / 255
)
# ---- yellow: the strand of the same rank in the mountain picture's fur, in this picture's older, warmer light
REF = np.array(
    [
        [0, (60, 38, 24)],
        [60, (88, 57, 32)],
        [80, (118, 77, 38)],
        [100, (154, 102, 46)],
        [113, (181, 124, 54)],
        [121, (194, 135, 58)],
        [130, (205, 146, 64)],
        [140, (215, 158, 74)],
        [150, (224, 170, 87)],
        [165, (233, 184, 104)],
        [200, (242, 208, 140)],
    ],
    dtype=object,
)
xs = np.array([r[0] for r in REF], float)
cs = np.array([r[1] for r in REF], float)
new = np.stack([np.interp(L, xs, cs[:, i]) for i in range(3)], -1)
# deeper than under the mountain: the ground here is gold too
new = new * np.array([0.99, 0.935, 0.70])
out = a * (1 - w[..., None]) + new * w[..., None]
# ---- the shoes: lotus-root silk, pale grey-blue, the painting's own gold clouds on it
SHOES = dict(
    L=[
        (133.5, 592),
        (138.5, 592),
        (140, 600),
        (146, 605),
        (155, 605.5),
        (158, 609),
        (161, 613),
        (166, 616),
        (158, 624),
        (142, 635),
        (132, 642),
        (131, 648),
        (128, 650),
        (124, 656),
        (116, 667),
        (113, 676),
        (112, 684),
        (109, 687),
        (105, 684),
        (98, 679),
        (92, 678),
        (86, 681),
        (79, 683),
        (76, 682),
        (78, 674),
        (82, 667),
        (92, 655),
        (98, 644),
        (101, 635),
        (105, 631),
        (110, 628),
        (118, 614),
    ],
    R=[
        (371, 553),
        (376, 553),
        (377, 560),
        (382, 565),
        (390, 567),
        (398, 573),
        (392, 578),
        (380, 581),
        (364, 589),
        (360, 594),
        (355, 598),
        (351, 601),
        (345, 609),
        (338, 622),
        (335, 622),
        (327, 616),
        (326, 619),
        (324, 630),
        (318, 628),
        (315.5, 620),
        (317, 609),
        (324, 600),
        (327, 592),
        (328, 580),
        (332, 573),
        (343, 571),
        (352, 569),
        (360, 564),
    ],
)
FOOT = dict(
    L=[(60, 700), (60, 640), (99.5, 640), (108, 645), (120, 645), (133, 638), (150, 652), (150, 700)],
    R=[(300, 560), (346, 560), (345, 571), (349, 581), (355, 590), (364, 595), (350, 650), (300, 650)],
)
SILK = np.array([176, 178, 168.0])
SOCK = np.array([222, 193, 155.0])
sm = np.zeros((H, W))
ft = np.zeros((H, W))
for q in SHOES.values():
    sm = np.maximum(sm, mask(q))
for q in FOOT.values():
    ft = np.maximum(ft, mask(q))
blur = (
    lambda x, r: np.asarray(
        Image.fromarray((np.clip(x, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))
    ).astype(float)
    / 255
)
core = (
    np.asarray(Image.fromarray((sm * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))).astype(float) / 255
)  # an ink edge of the old black stays
gold = smooth(a[..., 0] - a[..., 2] * 1.0, 58, 105) * smooth(L, 105, 150)
near = blur(gold, 1.1) * (1 - gold)
tex = (L - blur(L / 255, 2.2) * 255) * (1 - gold)
side = blur(core, 4.0)  # rounder: a little darker toward its edges


def cloth(c):
    return np.clip(c * (1 - 0.30 * near[..., None]) * (0.88 + 0.12 * side[..., None]) + tex[..., None] * 0.5, 0, 255)


base = cloth(SOCK) * (1 - ft[..., None]) + cloth(SILK) * ft[..., None]
line = np.clip(blur(ft, 0.6) * (1 - blur(ft, 0.6)) * 4, 0, 1)  # the shoe's own edge at the ankle
base = base * (1 - 0.62 * line[..., None])
g2 = a * np.array([0.93, 0.90, 0.80])
silk = base * (1 - gold[..., None]) + g2 * gold[..., None]
if "--black-boots" not in sys.argv:
    out = out * (1 - core[..., None]) + silk * core[..., None]
# ---- fangs: two white eye-teeth from the upper lip, outside the closed mouth
Z = 16
F = [  # corner x,y ; tip dx,dy ; half width
    (315.4, 320.0, -0.2, 5.0, 1.45),
    (327.0, 321.2, 0.3, 4.2, 1.2),
    (386.0, 327.9, -0.3, 5.2, 1.55),
    (406.8, 327.6, 0.4, 4.8, 1.4),
    (487.4, 316.0, -0.1, 5.2, 1.5),
    (498.6, 318.0, 0.4, 4.2, 1.2),
]


def fangs(out):
    x0, y0, x1, y1 = 300, 305, 512, 345
    lay = Image.new("RGBA", ((x1 - x0) * Z, (y1 - y0) * Z), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for x, y, dx, dy, hw in F:
        P = lambda u, v: ((x + u - x0) * Z, (y + v - y0) * Z)
        n = 14
        lf = [P(-hw * (1 - (k / n) ** 1.6) + dx * (k / n), dy * k / n) for k in range(n + 1)]
        rt = [P(hw * (1 - (k / n) ** 1.6) + dx * (k / n), dy * k / n) for k in range(n + 1)]
        pts = lf + rt[::-1]
        d.polygon(pts, fill=(243, 231, 206, 255))
        d.polygon(rt + [P(hw * 0.35, 0)], fill=(224, 202, 170, 255))
        d.line(lf + rt[::-1], fill=(112, 66, 46, 255), width=int(0.45 * Z), joint="curve")
        d.line([P(-hw - 0.2, 0), P(hw + 0.2, 0)], fill=(120, 66, 44, 255), width=int(0.5 * Z))
    lay = lay.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    c = Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8)).convert("RGBA")
    c.alpha_composite(lay, (x0, y0))
    return np.asarray(c.convert("RGB")).astype(float)


if __name__ == "__main__":
    if "--no-fangs" not in sys.argv:
        out = fangs(out)
    r = np.clip(np.rint(out), 0, 255).astype(np.uint8)
    Image.fromarray(r).save(OUT)
    ch = np.abs(r.astype(int) - a.astype(int)).max(-1) > 0
    print("changed %.2f%%" % (100 * ch.mean()))
