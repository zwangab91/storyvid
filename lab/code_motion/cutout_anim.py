"""Option B: animate an existing keyframe with code only (no video model). Hand-tuned to one image (see BRIEF.md).

Splits the keyframe into paper / sun / mountains / character layers (segmentation model for the character,
colour rules for the rest), fills the holes, then moves each layer with code: camera push, sun spin,
mountain parallax and a running bounce for the cut-out figure. Usage: cutout_anim.py keyframe.jpg mask.png out.mp4
"""
import subprocess, sys
import cv2
import numpy as np

src, mask_path, out = sys.argv[1:4]
img = cv2.imread(src)  # BGR
H, W = img.shape[:2]
FPS, SECS = 24, 6.0
SUN_C = (1028.0, 250.0)

# character: segmentation mask, limited to the figure's side of the frame
m = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255
m[:, 790:] = 0
# the model leaves the legs and kilt half transparent: make the figure solid, then feather only its outline
solid = (m > 0.1).astype(np.uint8)
ff_mask = np.zeros((H + 2, W + 2), np.uint8)
outside = solid.copy()
cv2.floodFill(outside, ff_mask, (0, 0), 2)
solid[outside == 0] = 1  # interior holes
n, lab, stats, _ = cv2.connectedComponentsWithStats(solid)
keep = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
solid = (lab == keep).astype(np.float32)
char_a = cv2.GaussianBlur(solid, (3, 3), 0)
# clean plate: paint out the figure so the layers behind it have something under it
hole = (cv2.dilate((char_a > 0.05).astype(np.uint8), np.ones((15, 15), np.uint8)) * 255)
plate = cv2.inpaint(img, hole, 9, cv2.INPAINT_TELEA)

hsv = cv2.cvtColor(plate, cv2.COLOR_BGR2HSV).astype(np.float32)
hue, sat, val = hsv[..., 0] * 2, hsv[..., 1] / 255, hsv[..., 2] / 255
yy, xx = np.mgrid[0:H, 0:W]
paper = (sat < 0.16) & (val > 0.8)
dist = np.hypot(xx - SUN_C[0], yy - SUN_C[1])
warm = ((hue < 58) | (hue > 340)) & (sat > 0.35) & (val > 0.62)
sun = warm & (dist < 560) & ~paper
mount = ~paper & ~sun & (yy > 360) & (((hue > 35) & (hue < 120)) | (val < 0.55))
mount = cv2.morphologyEx(mount.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)).astype(bool) & ~sun
# a little closing so the cut edges are clean, then soft alpha
k = np.ones((3, 3), np.uint8)
sun_a = cv2.GaussianBlur(cv2.morphologyEx(sun.astype(np.uint8), cv2.MORPH_CLOSE, k).astype(np.float32), (3, 3), 0)
mount_a = cv2.GaussianBlur(cv2.morphologyEx(mount.astype(np.uint8), cv2.MORPH_CLOSE, k).astype(np.float32), (3, 3), 0)

# paper plate under everything: the median paper colour with the image's own grain
paper_col = np.median(plate[paper], axis=0)
rng = np.random.default_rng(3)
base = np.clip(paper_col + rng.normal(0, 3.0, (H, W, 1)), 0, 255).astype(np.float32)
base = np.where(paper[..., None], plate.astype(np.float32), base)
# mountains extend below the frame and a little past each side so parallax never shows an edge
pad = 60
mount_rgb = cv2.copyMakeBorder(plate, 0, 0, pad, pad, cv2.BORDER_REFLECT).astype(np.float32)
mount_a = cv2.copyMakeBorder(mount_a, 0, 0, pad, pad, cv2.BORDER_REFLECT)


def warp(rgb, a, M, size=(W, H)):
    return (cv2.warpAffine(rgb, M, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT),
            cv2.warpAffine(a, M, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT))


def over(dst, rgb, a):
    a = a[..., None]
    return dst * (1 - a) + rgb * a


def ease(x):
    return x * x * (3 - 2 * x)


ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
                       "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
img_f = img.astype(np.float32)
for i in range(int(FPS * SECS)):
    t = i / FPS
    p = ease(t / SECS)
    frame = base.copy()
    # sun: slow spin and a breathing pulse
    s = 1 + 0.02 * np.sin(t * 2.1)
    M = cv2.getRotationMatrix2D(SUN_C, -9 * p - 1.5 * np.sin(t * 0.9), s)
    frame = over(frame, *warp(plate.astype(np.float32), sun_a, M))
    # mountains: parallax drift to the left
    M = np.float32([[1, 0, -pad - 26 * p], [0, 1, 0]])
    frame = over(frame, *warp(mount_rgb, mount_a, M))
    # figure: running bounce, forward lean on each push, slow travel to the right
    stride = abs(np.sin(np.pi * 1.7 * t))
    cx, cy = 400 + 8 * p, 420 - 12 * stride
    M = cv2.getRotationMatrix2D((400, 700), -1.6 * stride + 0.6, 1.0)
    M[0, 2] += cx - 400
    M[1, 2] += cy - 420
    frame = over(frame, *warp(img_f, char_a, M))
    # camera: gentle push in toward the sun
    z = 1 + 0.06 * p
    M = cv2.getRotationMatrix2D((W * 0.58, H * 0.45), 0, z)
    frame = cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    ff.stdin.write(np.clip(frame, 0, 255).astype(np.uint8).tobytes())
    if i == 0:
        cv2.imwrite(out.replace(".mp4", "_layers.jpg"), np.vstack([np.hstack([plate, (np.dstack([sun_a] * 3) * 255).astype(np.uint8)]),
                                                                  np.hstack([(np.dstack([mount_a[:, pad:-pad]] * 3) * 255).astype(np.uint8), (np.dstack([char_a] * 3) * 255).astype(np.uint8)])]))
ff.stdin.close()
ff.wait()
print("wrote", out)
