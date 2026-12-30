"""悟空's character sheet with the look the owner settled on (2026-12-30): the battle picture's yellow fur and small fangs.

    python sheet.py <sheet-wukong.png of experiments/style-gpt-gongbi-2> <out.png>

Nothing is drawn again: a strand of fur keeps its place and its rank from dark to light and takes the colour that rank has in
the settled battle picture (battle-owners-look.png), in this sheet's own, slightly dimmer light. The fangs are the only new
shapes. Crown, mail, robe, sash and black boots stay as first drawn. All points are in the sheet's own pixels."""

import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

FUR = [  # the fur's outer bounds: the bust, then the standing figure (head, arms, tail)
    [(236, 150), (243, 122), (262, 106), (275, 92), (300, 84), (322, 86), (327, 98), (318, 108), (312, 116), (304, 126)]
    + [(290, 124), (272, 130), (258, 145), (254, 168)],
    [(446, 150), (442, 122), (425, 104), (412, 92), (395, 84), (368, 88), (358, 88), (366, 104), (376, 118), (382, 130)]
    + [(400, 122), (420, 130), (430, 145), (434, 170)],
    [(218, 228), (212, 200), (206, 178), (180, 158), (145, 200), (136, 290), (140, 350), (165, 390), (185, 410)]
    + [(200, 430), (225, 448), (245, 458), (262, 464), (279, 464), (284, 486), (300, 504), (318, 518), (332, 535)]
    + [(341, 556), (345, 566), (351, 574), (357, 566), (362, 545), (375, 522), (392, 504), (408, 488), (413, 466)]
    + [(435, 466), (455, 460), (472, 444), (490, 424), (502, 408), (518, 388), (534, 368), (550, 335), (554, 300)]
    + [(554, 240), (546, 208), (522, 183), (506, 160), (478, 172), (474, 192), (469, 226), (455, 215), (440, 208)]
    + [(420, 203), (402, 200), (385, 190), (360, 184), (342, 183), (320, 185), (300, 192), (285, 199), (262, 203)]
    + [(240, 212), (225, 224)],
    [(838, 72), (838, 52), (850, 38), (868, 40), (870, 52), (858, 62), (856, 76)],
    [(842, 104), (852, 92), (866, 82), (882, 75), (900, 73), (916, 78), (930, 84), (938, 96), (942, 104), (950, 105)]
    + [(950, 122), (962, 124), (958, 155), (946, 174), (930, 184), (918, 181), (905, 190), (893, 203), (886, 214)]
    + [(882, 200), (876, 186), (868, 182), (856, 188), (838, 179), (822, 168), (812, 148), (804, 122), (804, 102)]
    + [(822, 90), (834, 104)],
    [(694, 216), (706, 222), (717, 240), (716, 268), (704, 258), (694, 238)],
    [(731, 230), (738, 226), (750, 236), (762, 252), (758, 270), (752, 286), (742, 294), (729, 284), (730, 262)],
    [(966, 304), (984, 298), (998, 304), (1005, 318), (994, 336), (980, 348), (966, 365), (957, 356), (945, 355)]
    + [(928, 354), (930, 344), (945, 339), (955, 327), (964, 313)],
    [(958, 428), (972, 431), (990, 429), (1002, 418), (1009, 400), (1014, 380), (1022, 358), (1036, 340), (1056, 328)]
    + [(1080, 324), (1102, 334), (1116, 355), (1113, 376), (1096, 377), (1092, 362), (1078, 354), (1062, 356)]
    + [(1050, 370), (1044, 392), (1036, 414), (1024, 434), (1006, 449), (985, 458), (966, 455), (958, 440)],
]
SKIN = [  # faces and ears, which stay as they are
    [(250, 255), (265, 252), (290, 262), (320, 277), (340, 294), (352, 297), (364, 287), (385, 264), (410, 250)]
    + [(432, 252), (446, 262), (448, 300), (446, 330), (430, 350), (412, 362), (412, 390), (418, 412), (404, 438)]
    + [(385, 453), (352, 461), (320, 453), (302, 435), (292, 410), (296, 385), (292, 362), (268, 350), (248, 330)]
    + [(244, 290), (246, 265)],
    [(160, 240), (172, 236), (190, 244), (199, 262), (205, 290), (207, 330), (212, 345), (209, 362), (196, 360)]
    + [(178, 345), (165, 310), (155, 280), (154, 258)],
    [(528, 238), (537, 246), (538, 262), (534, 290), (524, 320), (512, 345), (498, 363), (486, 365), (478, 352)]
    + [(480, 330), (483, 300), (486, 285), (492, 262), (502, 248), (515, 240)],
    [(866, 100), (880, 95), (905, 95), (915, 99), (925, 90), (936, 97), (940, 112), (942, 128), (941, 142), (932, 160)]
    + [(918, 167), (905, 164), (898, 150), (893, 138), (878, 134), (868, 122)],
    [(822, 115), (834, 112), (844, 120), (850, 133), (855, 150), (853, 157), (842, 158), (830, 148), (824, 134)],
    [(941, 102), (947, 102), (949, 112), (946, 124), (941, 126)],
]
REF = [  # a strand's brightness here, and its colour in the settled battle picture
    (0, (54, 33, 16)),
    (62, (78, 49, 22)),
    (78, (112, 70, 28)),
    (90, (148, 93, 33)),
    (102, (181, 118, 40)),
    (112, (199, 135, 46)),
    (122, (212, 149, 55)),
    (136, (223, 165, 72)),
    (170, (234, 190, 104)),
]
FANGS = [  # corner x, y; tip dx, dy; half width
    (326.5, 417.0, -0.8, 14.0, 4.1),
    (386.0, 417.6, 0.9, 13.4, 3.9),
    (911.8, 143.6, -0.2, 5.4, 1.5),
    (932.6, 142.4, 0.3, 4.8, 1.35),
]
Z = 8


def main(src, out_path):
    a = np.asarray(Image.open(src).convert("RGB")).astype(np.float64)
    H, W = a.shape[:2]

    def soft(x, r):
        return np.asarray(Image.fromarray((x * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))) / 255.0

    def mask(polys, r):
        m = Image.new("L", (W * 4, H * 4), 0)
        d = ImageDraw.Draw(m)
        for p in polys:
            d.polygon([(x * 4, y * 4) for x, y in p], fill=255)
        return soft(np.asarray(m.resize((W, H), Image.LANCZOS)) / 255.0, r)

    def smooth(x, lo, hi):
        t = np.clip((x - lo) / (hi - lo), 0, 1)
        return t * t * (3 - 2 * t)

    b = np.asarray(Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))).astype(np.float64)
    L, Lb = a.mean(-1), b.mean(-1)
    sat = (b[..., 0] - b[..., 2]) / np.maximum(b[..., 0], 1)
    gr = b[..., 1] / np.maximum(b[..., 0], 1)
    # fur is browner than silk and skin, less yellow than the crown's gold, less red than the robe
    kind = np.maximum(smooth(sat, 0.585, 0.65), 1 - smooth(Lb, 98, 124)) * smooth(gr, 0.54, 0.59)
    kind *= 1 - smooth(gr, 0.70, 0.74) * smooth(Lb, 118, 136)
    kind *= smooth(sat, 0.40, 0.50)
    w = mask(FUR, 0.6) * (1 - mask(SKIN, 1.4)) * kind
    xs = np.array([k for k, _ in REF], float)
    new = np.stack([np.interp(L, xs, [c[i] for _, c in REF]) for i in range(3)], -1)
    out = a * (1 - w[..., None]) + new * w[..., None]

    lay = Image.new("RGBA", (W * Z, 460 * Z), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for x, y, dx, dy, hw in FANGS:
        t = np.linspace(0, 1, 24)
        half = hw * (1 - t**1.6)
        left = [((x - h + dx * k) * Z, (y + dy * k) * Z) for h, k in zip(half, t)]
        right = [((x + h + dx * k) * Z, (y + dy * k) * Z) for h, k in zip(half, t)]
        line = int((0.30 + 0.17 * hw) * Z)
        d.polygon(left + right[::-1], fill=(238, 222, 190, 255))
        d.polygon(right + [((x + hw * 0.30) * Z, y * Z)], fill=(219, 194, 156, 255))
        d.line(left + right[::-1], fill=(116, 68, 44, 255), width=line, joint="curve")
    lay = np.asarray(lay.resize((W, 460), Image.LANCZOS)).astype(np.float64)
    al = lay[..., 3:] / 255
    grain = L[:460] / np.maximum(soft(L / 255, 1.5)[:460] * 255, 1)  # the silk's grain goes on over the teeth
    out[:460] = out[:460] * (1 - al) + lay[..., :3] * (1 + (np.clip(grain, 0.95, 1.05)[..., None] - 1)) * al
    r = np.clip(np.rint(out), 0, 255).astype(np.uint8)
    Image.fromarray(r).save(out_path)
    print("changed %.2f%%" % (100 * (r != a.astype(np.uint8)).any(-1).mean()))


if __name__ == "__main__":
    main(*sys.argv[1:3])
