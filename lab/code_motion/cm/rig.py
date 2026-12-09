"""A cut-out character as a 2D skeletal puppet, built automatically from its alpha and body keypoints.

1. Bones from the keypoints (COCO-WholeBody: shoulders, elbows, wrists, hips, knees, ankles, face, hands, feet).
2. Parts by watershed: a marker along each bone, flooded over the painted picture's own edges, so each pixel goes to
   the bone whose paper piece it is on (a held staff floods from the hand that holds it).
3. Layers: the body (torso, legs, and whatever is not a moving part), each arm and the head. Where an arm or the head
   lay over the body, the body layer is filled with LaMa, so an arm can lift away without leaving a hole.
4. Skinning: inside a layer, each pixel follows a blend of its bones' transforms (weights are the part labels,
   blurred across joints), so an elbow bends smoothly instead of hinging. Rendering inverts the blended transform per
   pixel by fixed-point iteration (three steps are enough for the small angles used here).

    rig = Rig(scene.img, char)          # char from Scene.chars
    frame = rig.draw(canvas, pose)      # pose: {"root": (dx, dy, deg, scale), "l_upper": deg, ...}
"""
from __future__ import annotations

import math

import cv2
import numpy as np

from . import models

K = {n: i for i, n in enumerate(models.BODY)}
LHAND, RHAND = range(91, 112), range(112, 133)
FACE = range(23, 91)
LEYE, REYE = [23 + i for i in range(42, 48)], [23 + i for i in range(36, 42)]  # 68-point face: 36-41 right, 42-47 left
LFOOT, RFOOT = (17, 18, 19), (20, 21, 22)

# bone: (parent, pivot joint name). Angles are degrees, positive = counter-clockwise on screen.
BONES = {
    "root": (None, "pelvis"), "torso": ("root", "pelvis"), "head": ("torso", "neck"),
    "l_upper": ("torso", "l_shoulder"), "l_fore": ("l_upper", "l_elbow"),
    "r_upper": ("torso", "r_shoulder"), "r_fore": ("r_upper", "r_elbow"),
    "l_thigh": ("root", "l_hip"), "l_shin": ("l_thigh", "l_knee"),
    "r_thigh": ("root", "r_hip"), "r_shin": ("r_thigh", "r_knee"),
}
LAYERS = {"body": ["root", "torso", "l_thigh", "l_shin", "r_thigh", "r_shin"], "head": ["head"],
          "l_arm": ["l_upper", "l_fore"], "r_arm": ["r_upper", "r_fore"]}


def _rot(deg, about, scale=(1.0, 1.0)):
    """2x3 affine: scale then rotate (screen degrees, CCW positive) about a point."""
    a = math.radians(-deg)  # image y points down
    c, s = math.cos(a), math.sin(a)
    sx, sy = scale
    A = np.array([[c * sx, -s * sy], [s * sx, c * sy]])
    p = np.asarray(about, float)
    return np.hstack([A, (p - A @ p)[:, None]])


def _compose(M2, M1):
    """M2 after M1 (both 2x3)."""
    A = M2[:, :2] @ M1[:, :2]
    t = M2[:, :2] @ M1[:, 2] + M2[:, 2]
    return np.hstack([A, t[:, None]])


def _inv(M):
    return cv2.invertAffineTransform(M)


def _seg_dist(xx, yy, a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    L2 = max(1e-6, float(d @ d))
    t = np.clip(((xx - a[0]) * d[0] + (yy - a[1]) * d[1]) / L2, 0, 1)
    return np.hypot(xx - (a[0] + t * d[0]), yy - (a[1] + t * d[1]))


def _brown(img):
    """Staff-coloured pixels (dark, brownish), as a float mask."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0].astype(int), hsv[..., 1] / 255.0, hsv[..., 2] / 255.0
    return (((h <= 22) | (h >= 170)) & (s > 0.25) & (v < 0.62) & (v > 0.12)).astype(np.float32)


def refine_line(img, alpha, top, bot, band=26):
    """A straight prop (a staff) near a hand-given line: fit a line to the darker, browner pixels of the character
    within `band` px of it, and take its extent from them."""
    H, W = alpha.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    near = _seg_dist(xx, yy, top, bot) < band
    sel = near & (_brown(img) > 0) & (alpha > 0.25)
    ys, xs = np.where(sel)
    if len(xs) < 50:
        return np.asarray(top, float), np.asarray(bot, float)
    pts = np.stack([xs, ys], 1).astype(np.float32)
    vx, vy, x0, y0 = cv2.fitLine(pts, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
    d = np.array([vx, vy])
    if d @ (np.asarray(bot) - np.asarray(top)) < 0:
        d = -d
    proj = (pts - (x0, y0)) @ d
    lo, hi = np.percentile(proj, 0.5), np.percentile(proj, 99.5)
    c = np.array([x0, y0])
    return c + d * lo, c + d * hi


class Rig:
    def __init__(self, img, char, min_score=0.3, layers=("head", "l_arm", "r_arm"), fill=True, props=None):
        self.img = img
        self.props_spec = props or []
        self.alpha = char["alpha"]
        kp, sc = char["kp"], char["sc"]
        self.kp, self.sc = kp, sc
        H, W = self.alpha.shape
        self.H, self.W = H, W
        J = {n: kp[i] for n, i in K.items()}
        ok = {n: sc[i] >= min_score for n, i in K.items()}
        J["neck"] = (J["l_shoulder"] + J["r_shoulder"]) / 2
        J["pelvis"] = (J["l_hip"] + J["r_hip"]) / 2
        face = [J[n] for n in ("nose", "l_eye", "r_eye", "l_ear", "r_ear") if ok[n]] or [J["nose"]]
        J["head_c"] = np.mean(face, 0)
        J["head_top"] = J["head_c"] + (J["head_c"] - J["neck"]) * 0.9
        for side, hand in (("l", LHAND), ("r", RHAND)):
            good = [kp[i] for i in hand if sc[i] >= min_score]
            w, e = J[f"{side}_wrist"], J[f"{side}_elbow"]
            J[f"{side}_hand"] = np.mean(good, 0) if len(good) >= 4 else w + (w - e) * 0.3
        for side, foot in (("l", LFOOT), ("r", RFOOT)):
            good = [kp[i] for i in foot if sc[i] >= min_score]
            a, k = J[f"{side}_ankle"], J[f"{side}_knee"]
            J[f"{side}_foot"] = np.mean(good, 0) if good else a + (a - k) * 0.15
        self.J, self.ok = J, ok
        self.segs = {  # bone -> the segment its marker is drawn on (fractions keep markers off the joints)
            "torso": None, "head": (J["head_c"], J["head_top"]),
            "l_upper": (J["l_shoulder"], J["l_elbow"]), "l_fore": (J["l_elbow"], J["l_hand"]),
            "r_upper": (J["r_shoulder"], J["r_elbow"]), "r_fore": (J["r_elbow"], J["r_hand"]),
            "l_thigh": (J["l_hip"], J["l_knee"]), "l_shin": (J["l_knee"], J["l_foot"]),
            "r_thigh": (J["r_hip"], J["r_knee"]), "r_shin": (J["r_knee"], J["r_foot"]),
        }
        self._parts()
        self.layer_names = ["body"] + [l for l in layers if l in LAYERS and self._has(l)]
        self._layers(fill)

    # ------------------------------------------------------------------ parts

    def _has(self, layer):
        return any((self.labels == self.bone_ids[b]).any() for b in LAYERS[layer])

    def _parts(self):
        H, W, J = self.H, self.W, self.J
        names = ["torso", "head", "l_upper", "l_fore", "r_upper", "r_fore", "l_thigh", "l_shin", "r_thigh", "r_shin"]
        self.bone_ids = {n: i + 2 for i, n in enumerate(names)}
        markers = np.zeros((H, W), np.int32)
        inside = self.alpha > 0.1
        markers[~cv2.dilate(inside.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)] = 1
        size = float(np.linalg.norm(J["neck"] - J["pelvis"])) or 100.0
        th = max(3, int(size * 0.06))
        for n in names:
            m = np.zeros((H, W), np.uint8)
            if n == "torso":
                quad = np.array([J["l_shoulder"], J["r_shoulder"], J["r_hip"], J["l_hip"]], np.float32)
                c = quad.mean(0)
                cv2.fillPoly(m, [((quad - c) * 0.55 + c).astype(np.int32)], 1)
            elif n == "head":
                r = max(4, int(np.linalg.norm(J["head_c"] - J["neck"]) * 0.35))
                cv2.circle(m, tuple(int(v) for v in J["head_c"]), r, 1, -1)
            else:
                a, b = self.segs[n]
                lo, hi = (0.3, 0.8) if n.endswith(("upper", "thigh")) else (0.25, 1.0)
                p0, p1 = a + (b - a) * lo, a + (b - a) * hi
                cv2.line(m, tuple(int(v) for v in p0), tuple(int(v) for v in p1), 1, th)
            sel = (m > 0) & inside & (markers == 0)
            markers[sel] = self.bone_ids[n]
        lab = cv2.watershed(cv2.GaussianBlur(self.img, (3, 3), 0), markers.copy())
        # watershed boundaries (-1): give them the most common neighbouring label
        bad = lab == -1
        if bad.any():
            fix = lab.copy()
            fix[bad] = 0
            for _ in range(3):
                d = cv2.dilate(fix.astype(np.float32), np.ones((3, 3), np.uint8)).astype(np.int32)
                fix[bad & (fix == 0)] = d[bad & (fix == 0)]
            lab = fix
        lab[~inside] = 0
        lab[lab == 1] = 0
        # each part keeps only the piece that touches its own marker; stray islands (the far end of a staff, a lock of
        # hair cut off by the flood) and pixels the flood left unlabelled are grown in from their neighbours inside the
        # figure, so a held prop stays with the hand it passes through
        for v in range(2, int(lab.max()) + 1):
            sel = (lab == v).astype(np.uint8)
            if not sel.any():
                continue
            n, cc = cv2.connectedComponents(sel)
            if n > 2:
                seeds = set(np.unique(cc[(markers == v) & (sel > 0)])) - {0}
                for k in range(1, n):
                    if k not in seeds:
                        lab[cc == k] = 0
        todo = inside & (lab == 0)
        k3 = np.ones((3, 3), np.uint8)
        for _ in range(400):
            if not todo.any():
                break
            grown = cv2.dilate(lab.astype(np.float32), k3).astype(np.int32)
            take = todo & (grown > 0)
            if not take.any():
                break
            lab[take] = grown[take]
            todo &= ~take
        self.labels = lab

    # ------------------------------------------------------------------ layers

    def _props(self):
        """Held props (a staff) as rigid pieces of their own: a band around the prop's line (refined on the picture),
        within the character's alpha. The hand keeps its own pixels (a disc around it), so it is drawn over the prop."""
        H, W = self.H, self.W
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.props = []
        for i, spec in enumerate(self.props_spec):
            top, bot = (np.asarray(p, float) for p in spec["line"])
            if spec.get("refine", True):
                top, bot = refine_line(self.img, self.alpha, top, bot, spec.get("band", 26))
            w = spec.get("width", 24)
            w0, w1 = (w, w) if not isinstance(w, (list, tuple)) else w
            d = bot - top
            L2 = max(1e-6, float(d @ d))
            tt = np.clip(((xx - top[0]) * d[0] + (yy - top[1]) * d[1]) / L2, 0, 1)
            dist = np.hypot(xx - (top[0] + tt * d[0]), yy - (top[1] + tt * d[1]))
            half = (w0 + (w1 - w0) * tt) / 2
            band = np.clip(half + 1 - dist, 0, 1)
            m = band * (self.alpha > 0.25)
            side = spec.get("hand", "auto")
            if side == "auto":
                side = min(("l", "r"), key=lambda sd: _seg_dist(np.array([self.J[f"{sd}_hand"][0]]), np.array([self.J[f"{sd}_hand"][1]]), top, bot)[0])
            grip = np.zeros((H, W), np.float32)
            if side:
                g = self.J[f"{side}_hand"]
                r = spec.get("grip_r", 0.5 * float(np.linalg.norm(self.J[f"{side}_hand"] - self.J[f"{side}_elbow"])))
                grip = (np.hypot(xx - g[0], yy - g[1]) < r).astype(np.float32)
            only = m * (1 - grip)
            ys, xs = np.where(m > 0.02)
            mg = 8
            x0, y0 = max(0, xs.min() - mg), max(0, ys.min() - mg)
            x1, y1 = min(W, xs.max() + mg + 1), min(H, ys.max() + mg + 1)
            rgba = np.dstack([self.img[y0:y1, x0:x1].astype(np.float32), m[y0:y1, x0:x1] * 255]).astype(np.float32)
            self.props.append({"name": f"prop{i}", "top": top, "bot": bot, "side": side, "only": only,
                               "anchor": spec.get("anchor", "bottom"),
                               "layer": {"rgba": rgba, "off": (x0, y0), "bones": [f"prop{i}"],
                                         "w": np.ones((1, y1 - y0, x1 - x0), np.float32)}})

    def prop_mat(self, P, mats, pre=None):
        """Where a prop goes: anchored on its tip on the ground, it turns about that tip to pass through the hand's new
        place (the hand slides along it); anchor "hand": carried rigidly by the forearm; no hand: it stays put."""
        I = np.array([[1.0, 0, 0], [0, 1.0, 0]])
        pre = I if pre is None else pre
        if not P["side"]:
            return pre
        bone = f"{P['side']}_fore"
        if P["anchor"] == "hand":
            return mats[bone]
        g = self.J[f"{P['side']}_hand"]
        a = P["bot"] if P["anchor"] == "bottom" else P["top"]
        a2 = pre @ np.array([a[0], a[1], 1.0])
        g_pre = pre @ np.array([g[0], g[1], 1.0])
        g_new = mats[bone] @ np.array([g[0], g[1], 1.0])
        v0, v1 = g_pre - a2, g_new - a2
        phi = math.atan2(v1[1], v1[0]) - math.atan2(v0[1], v0[0])
        c, s_ = math.cos(phi), math.sin(phi)
        R = np.array([[c, -s_], [s_, c]])
        Rm = np.hstack([R, (a2 - R @ a2)[:, None]])
        return _compose(Rm, pre)

    def _layers(self, fill):
        H, W = self.H, self.W
        img = self.img.astype(np.float32)
        self._props()
        a = self.alpha
        if self.props:
            a = a * (1 - np.clip(sum(P["only"] for P in self.props), 0, 1))
        moving = np.zeros((H, W), bool)
        for P in self.props:
            moving |= P["only"] > 0.5
        for ln in self.layer_names[1:]:
            for b in LAYERS[ln]:
                moving |= self.labels == self.bone_ids[b]
        body_rgb = img.copy()
        body_a = a * (~moving)
        if fill and moving.any():
            # the body's own extent under the moving parts: close the remaining body silhouette
            body = (self.labels > 0) & ~moving
            size = int(max(9, np.linalg.norm(self.J["l_shoulder"] - self.J["r_shoulder"]) * 0.35)) | 1
            closed = cv2.morphologyEx(body.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((size, size), np.uint8)).astype(bool)
            under = closed & moving
            if under.any():
                src = self.img.copy()
                filled = models.inpaint(src, cv2.dilate(moving.astype(np.uint8), np.ones((5, 5), np.uint8)))
                body_rgb = np.where(under[..., None], filled.astype(np.float32), body_rgb)
                body_a = np.maximum(body_a, under * 1.0 * (a > 0.1))
        self.layers = {"body": self._layer(body_rgb, body_a, LAYERS["body"])}
        for ln in self.layer_names[1:]:
            sel = np.zeros((H, W), bool)
            for b in LAYERS[ln]:
                sel |= self.labels == self.bone_ids[b]
            sel_f = cv2.GaussianBlur(sel.astype(np.float32), (3, 3), 0)
            self.layers[ln] = self._layer(img, a * sel_f, LAYERS[ln])

    def _layer(self, rgb, alpha, bones):
        """Crop to the layer's box (+ margin), and make per-bone skinning weights (part labels blurred across joints)."""
        ys, xs = np.where(alpha > 0.02)
        if not len(xs):
            return None
        m = 160
        x0, y0 = max(0, xs.min() - m), max(0, ys.min() - m)
        x1, y1 = min(self.W, xs.max() + m + 1), min(self.H, ys.max() + m + 1)
        lab = self.labels[y0:y1, x0:x1]
        ws = []
        present = []
        for b in bones:
            if b == "root":
                continue
            w = (lab == self.bone_ids[b]).astype(np.float32)
            if w.any():
                present.append(b)
                ws.append(w)
        if not present:
            present, ws = ["root"], [np.ones_like(lab, np.float32)]
        # pixels labelled with no bone of this layer (fill, props off the skeleton) go to the nearest present part
        Wt = np.stack(ws)
        none = Wt.sum(0) == 0
        if none.any() and len(present) > 1:
            dist = np.stack([cv2.distanceTransform((1 - w).astype(np.uint8), cv2.DIST_L2, 5) for w in ws])
            near = dist.argmin(0)
            for i in range(len(present)):
                Wt[i][none & (near == i)] = 1
        elif none.any():
            Wt[0][none] = 1
        size = float(np.linalg.norm(self.J["neck"] - self.J["pelvis"])) or 100.0
        sig = max(2.0, size * 0.06)
        Wt = np.stack([cv2.GaussianBlur(w, (0, 0), sig) for w in Wt])
        Wt /= np.maximum(Wt.sum(0, keepdims=True), 1e-6)
        rgba = np.dstack([rgb[y0:y1, x0:x1], alpha[y0:y1, x0:x1] * 255]).astype(np.float32)
        return {"rgba": rgba, "off": (x0, y0), "bones": present, "w": Wt.astype(np.float32)}

    # ------------------------------------------------------------------ posing

    def world(self, pose, pre=None):
        """pose -> {bone: 2x3 affine in keyframe pixels}. pose["root"] = (dx, dy, deg, scale); pose["torso"] may be
        (deg, breathe) where breathe scales the torso vertically about the pelvis; other bones: degrees about their
        pivot, relative to the parent."""
        J = self.J
        out = {}
        dx, dy, deg, s = pose.get("root", (0, 0, 0, 1))
        piv = pose.get("root_pivot", J["pelvis"])
        M = _rot(deg, piv, (s, s))
        M[:, 2] += (dx, dy)
        out["root"] = M if pre is None else _compose(pre, M)
        for b, (parent, joint) in BONES.items():
            if b == "root":
                continue
            v = pose.get(b, 0.0)
            breathe = 1.0
            if isinstance(v, (tuple, list)):
                v, breathe = v
            local = _rot(v, J[joint], (1.0, breathe) if b == "torso" else (1.0, 1.0))
            out[b] = _compose(out[parent], local)
        return out

    def joint(self, name, mats, bone):
        p = self.J[name]
        return mats[bone] @ np.array([p[0], p[1], 1.0])

    def draw(self, canvas, pose, order=None, extra=None, opacity=1.0, pre=None, eyes="open"):
        """Draw the posed character over canvas (float32 BGR, H x W) in place. order: layer draw order (default: body,
        head, then arms). extra: {layer: fn(dst_x, dst_y, src_x, src_y) -> (src_x, src_y)} for secondary motion (hair)."""
        mats = self.world(pose, pre)
        names = list(order or self.layer_names)
        for P in getattr(self, "props", []):
            mats[P["name"]] = self.prop_mat(P, mats, pre)
            names.insert(names.index("body") + 1 if "body" in names else 0, P["name"])
        player = {P["name"]: P["layer"] for P in getattr(self, "props", [])}
        for ln in names:
            if ln in player:
                self._draw_layer(canvas, player[ln], mats, None, opacity)
                continue
            L = self.layers.get(ln)
            if L is not None and ln == "head" and eyes != "open" and getattr(self, "blink", None):
                L = dict(L, rgba=self.blink[eyes])
            if L is not None:
                self._draw_layer(canvas, L, mats, (extra or {}).get(ln), opacity)
        return mats

    def _draw_layer(self, canvas, L, mats, extra, opacity):
        rgba, (x0, y0), bones, Wt = L["rgba"], L["off"], L["bones"], L["w"]
        h, w = rgba.shape[:2]
        # destination window: where the layer's box lands, from its corners under each bone's transform
        corners = np.array([[x0, y0, 1], [x0 + w, y0, 1], [x0, y0 + h, 1], [x0 + w, y0 + h, 1]], float)
        pts = np.vstack([corners @ mats[b].T for b in bones])
        H, W = canvas.shape[:2]
        dx0, dy0 = int(max(0, np.floor(pts[:, 0].min()))), int(max(0, np.floor(pts[:, 1].min())))
        dx1, dy1 = int(min(W, np.ceil(pts[:, 0].max()))), int(min(H, np.ceil(pts[:, 1].max())))
        if dx1 <= dx0 or dy1 <= dy0:
            return
        yy, xx = np.mgrid[dy0:dy1, dx0:dx1].astype(np.float32)
        invs = [_inv(mats[b]) for b in bones]
        if len(bones) == 1:
            I = invs[0]
            sx = I[0, 0] * xx + I[0, 1] * yy + I[0, 2]
            sy = I[1, 0] * xx + I[1, 1] * yy + I[1, 2]
        else:
            cand = [(I[0, 0] * xx + I[0, 1] * yy + I[0, 2], I[1, 0] * xx + I[1, 1] * yy + I[1, 2]) for I in invs]
            sx, sy = cand[0]
            for _ in range(3):
                ws = [cv2.remap(Wt[i], (sx - x0).astype(np.float32), (sy - y0).astype(np.float32), cv2.INTER_LINEAR,
                                borderMode=cv2.BORDER_REPLICATE)
                      for i in range(len(bones))]
                tot = np.maximum(sum(ws), 1e-6)
                sx = sum(wi * c[0] for wi, c in zip(ws, cand)) / tot
                sy = sum(wi * c[1] for wi, c in zip(ws, cand)) / tot
        if extra is not None:
            sx, sy = extra(xx, yy, sx, sy)
        src = cv2.remap(rgba, (sx - x0).astype(np.float32), (sy - y0).astype(np.float32), cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        a = (src[..., 3:4] / 255.0) * opacity
        win = canvas[dy0:dy1, dx0:dx1]
        win[:] = win * (1 - a) + src[..., :3] * a

    def debug(self):
        """The part labels as colours over the keyframe, with the bones."""
        rng = np.random.default_rng(1)
        pal = rng.integers(40, 255, (20, 3))
        vis = self.img.copy()
        m = self.labels > 0
        vis[m] = (vis[m] * 0.35 + pal[self.labels[m]] * 0.65).astype(np.uint8)
        for b, seg in self.segs.items():
            if seg:
                cv2.line(vis, tuple(int(v) for v in seg[0]), tuple(int(v) for v in seg[1]), (255, 255, 255), 2)
        return vis


def add_blink(rig):
    """Eyelids for the head layer: two variants of it, eyes half shut and shut. Each lid is a cut-paper piece in the
    skin colour around the eye (sampled from a ring outside it, dark pixels left out), with a dark lash line, drawn
    over the eye found by the face landmarks. Sets rig.blink = {"half": rgba, "shut": rgba} (head layer crops)."""
    L = rig.layers.get("head")
    if L is None:
        return None
    rgba = L["rgba"]
    x0, y0 = L["off"]
    out = {}
    hsv = cv2.cvtColor(rig.img, cv2.COLOR_BGR2HSV)
    for name, cover in (("half", 0.55), ("shut", 1.0)):
        im = rgba.copy()
        for eye in (LEYE, REYE):
            pts = rig.kp[eye].astype(np.float32)
            if rig.sc[eye].min() < 0.4:
                continue
            c = pts.mean(0)
            w = pts[:, 0].max() - pts[:, 0].min()
            h = max(pts[:, 1].max() - pts[:, 1].min(), w * 0.32)
            # sample skin: a ring around the eye
            H, W = rig.img.shape[:2]
            yy, xx = np.mgrid[0:H, 0:W]
            d = np.hypot((xx - c[0]) / (w * 0.9), (yy - c[1]) / (h * 1.6))
            ring = (d > 1.15) & (d < 1.8) & (hsv[..., 2] > 90) & (rig.alpha > 0.5)
            if ring.sum() < 10:
                continue
            skin = np.median(rig.img[ring].astype(np.float32), axis=0)
            # the lid: an ellipse over the eye, cut off at `cover` of its height from the top
            lid = np.zeros(im.shape[:2], np.uint8)
            cx, cy = c[0] - x0, c[1] - y0
            ax, ay = w * 0.68, h * 0.95
            cv2.ellipse(lid, (int(cx * 4), int(cy * 4)), (int(ax * 4), int(ay * 4)), 0, 0, 360, 255, -1, cv2.LINE_AA, 2)
            top = cy - ay
            cut = top + 2 * ay * cover
            lid[int(np.ceil(cut)):] = 0
            lm = lid.astype(np.float32)[..., None] / 255
            im[..., :3] = im[..., :3] * (1 - lm) + skin * lm
            # the lash line along the lid's lower edge
            dark = np.percentile(rig.img[(np.hypot(xx - c[0], yy - c[1]) < w * 0.6)].astype(np.float32), 5, axis=0)
            line_y = cut if cover < 1 else cy + h * 0.15
            half = np.sqrt(max(0.0, 1 - ((line_y - cy) / ay) ** 2)) * ax
            p0 = (int((cx - half) * 4), int(line_y * 4))
            p1 = (int((cx + half) * 4), int(line_y * 4))
            pm = (int(cx * 4), int((line_y + (h * 0.18 if cover >= 1 else 0)) * 4))
            curve = np.array([p0, pm, p1], np.int32)
            cv2.polylines(im, [curve], False, tuple(float(v) for v in dark) + (255.0,), max(2, int(w * 0.07)), cv2.LINE_AA, 2)
        out[name] = im
    rig.blink = out
    return out
