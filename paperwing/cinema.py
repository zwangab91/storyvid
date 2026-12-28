"""Port of Paperwing's src/utils/cinemaEngine.ts: the Screening Room's "Export Story Film".

Paperwing draws every frame on a 1280×720 canvas in requestAnimationFrame, plays the voiceover and the looping mood
cues through Web Audio, and records both with MediaRecorder (canvas.captureStream(30), VP9 + Opus, 4.5 Mbps). This
module draws the same frames with the same functions (on Skia, via canvas.py) at exact 1/30 s steps instead of wall
clock time, schedules the same audio graph (AudioParam automation in audio_param.py) and renders it offline at 48 kHz,
and encodes with ffmpeg to the same formats (VP9 4.5 Mbps + Opus in WebM), plus an H.264 MP4 for the web.

Timing follows the export loop: a 2.6 s title card, each scene for getEffectiveSceneDuration, then a 3.5 s end card.
Each AI clip starts at its scene's start, plays once, keeps playing under the next scene's dissolve and then stops.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import tempfile

import numpy as np

from .audio_param import AudioParam
from .canvas import Ctx, FontBook, Gradient, image_from_file, image_from_rgba
from .moods import compute_music_transition_profile, get_scene_music_mood, resolve_audio_for_mood
from .pipeline import js_round, local_asset

CANVAS_WIDTH = 1280
CANVAS_HEIGHT = 720
CROSSFADE_DURATION_SEC = 0.9
NARRATION_PREROLL_SEC = 0.15
TITLE_CARD_DURATION_SEC = 2.6
TITLE_CARD_CROSSFADE_SEC = 0.85
END_CARD_DURATION_SEC = 3.5
END_CARD_CROSSFADE_SEC = 1.1
SAMPLE_RATE = 48000

FONT_DISPLAY_600 = lambda px: f'600 {px}px "Fraunces", "Noto Serif SC", Georgia, serif'  # noqa: E731
FONT_SANS_400_22 = '400 22px "Plus Jakarta Sans", "Noto Sans SC", sans-serif'


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def get_scene_one_take_span(scene: dict, masters: dict | None):
    tid = scene.get("oneTakeTrackId")
    if not tid:
        return None
    url = (masters or {}).get(tid)
    if not url:
        return None
    a, b = scene.get("oneTakeStartSec"), scene.get("oneTakeEndSec")
    if not _num(a) or not _num(b) or b <= a + 0.1:
        return None
    return {"trackId": tid, "trackUrl": url, "startSec": a, "endSec": b}


def is_contiguous_one_take_pair(prev: dict | None, nxt: dict | None, masters) -> bool:
    if not prev or not nxt:
        return False
    a, b = get_scene_one_take_span(prev, masters), get_scene_one_take_span(nxt, masters)
    if not a or not b:
        return False
    return a["trackId"] == b["trackId"] and abs(b["startSec"] - a["endSec"]) <= 0.08


def get_effective_scene_duration(scene: dict, is_final: bool = False, masters=None) -> float:
    tail = 0.45 if is_final else 0
    span = get_scene_one_take_span(scene, masters)
    if span:
        return max(2.0, js_round((span["endSec"] - span["startSec"] + tail) * 100) / 100)
    nd = scene.get("narrationDurationSec")
    narration_end = nd + NARRATION_PREROLL_SEC + tail if nd and nd > 0 else 0
    if narration_end > 0:
        return max(2.5, js_round(narration_end * 100) / 100)
    if scene.get("motionMode") == "ai-video" and scene.get("videoClipUrl") and scene.get("videoDurationSec"):
        lead = 0.45 if is_final else 0.65
        return max(3, js_round(max(3, scene["videoDurationSec"] - lead) * 100) / 100)
    return max(4, scene.get("durationSec") or 6)


# ---- seam pauses (a deviation, opt-in: a project's "seamPause", set by a manifest's "seam_pause" or for one export by
# `export --seam-pause`). Paperwing records the narration in One-Take chapters of up to six beats and gives each scene
# exactly its slice of the take: inside a chapter the cut falls in the middle of the narrator's own pause between two
# beats, but where one chapter ends and the next begins the slices are trimmed to 0.14 s after the last word and
# 0.08 s before the first, so the next beat's voice starts about 0.1 s after the last one stops (every sixth beat or
# so, eight times in Kuafu's 42 beats). With a seam pause each such seam gets the film's own pause between beats.

SEAM_PAUSE_RANGE = (0.3, 2.0)  # seconds a manifest may ask for
NATURAL_PAUSE_RANGE = (0.6, 1.5)  # "natural": the median of the narrator's recorded pauses, held to this range
NATURAL_PAUSE_DEFAULT = 1.0  # "natural" when no pause was recorded (no chapter of two beats or more)


def resolve_seam_pause(project: dict, override=None) -> float | None:
    """The pause in seconds to add at each One-Take chapter seam, or None (Paperwing's timing). `override` (export
    --seam-pause) wins over the project's "seamPause": True or "natural" -> the median of the beats' recorded
    pauseAfterSec (the narrator's own pause between two beats of a chapter, which Paperwing measures and stores but
    does not use), a number -> that many seconds, False / 0 / "off" -> none."""
    v = project.get("seamPause") if override is None else override
    if v is None or v is False or v == "off" or v == 0:
        return None
    if v is True or v == "natural":
        ps = sorted(float(s["pauseAfterSec"]) for s in project.get("scenes") or [] if _num(s.get("pauseAfterSec")))
        if not ps:
            return NATURAL_PAUSE_DEFAULT
        mid = (ps[(len(ps) - 1) // 2] + ps[len(ps) // 2]) / 2
        return round(max(NATURAL_PAUSE_RANGE[0], min(NATURAL_PAUSE_RANGE[1], mid)), 2)
    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0:
        return float(v)
    raise ValueError(f"seam pause must be true, \"natural\", a number of seconds or off (got {v!r})")


def _narrated(scene: dict, masters) -> bool:
    """The beat plays a voice: a One-Take span, or a line recorded on its own (a pickup: a one-beat chapter, a
    re-recorded line)."""
    if get_scene_one_take_span(scene, masters):
        return True
    nd = scene.get("narrationDurationSec")
    return bool(scene.get("narrationAudio") and _num(nd) and nd > 0)


def is_one_take_seam(prev: dict, nxt: dict, masters) -> bool:
    """Two narrated beats whose voices were not read in one take, so nothing but the slices' 0.14 s and 0.08 s trims
    (or a pickup's 0.15 s preroll) lies between them: a chapter ends between them, or one of them is a pickup."""
    return bool(_narrated(prev, masters) and _narrated(nxt, masters)
                and not is_contiguous_one_take_pair(prev, nxt, masters))


def scene_timings(project: dict, masters=None, seam_pause=None) -> list[dict]:
    """Each scene's place in the export: {"durationSec", "padBeforeSec", "clipDelaySec"}. Without a seam pause it is
    Paperwing's getEffectiveSceneDuration and nothing else. With one (resolve_seam_pause), at each chapter seam the
    pause is shared out so no clip runs out: up to half of it lengthens the scene before the seam, as far as that
    beat's clip reaches (the clip also keeps playing under the next dissolve); the rest is silence at the start of the
    scene after, its voice starting that much later. If that beat's clip is too short for the extra time as well, it
    starts that much later too (at most the pause), holding its first frame (the keyframe) under the dissolve.
    Clip lengths are the project's videoDurationSec, so the review's timeline (review.timeline) is the same as the
    render's."""
    scenes = project["scenes"]
    masters = project.get("masterNarrationTracks") if masters is None else masters
    n = len(scenes)
    base = [get_effective_scene_duration(s, i == n - 1, masters) for i, s in enumerate(scenes)]
    pad_before, pad_after, delay = [0.0] * n, [0.0] * n, [0.0] * n
    if seam_pause:
        def clip_len(k):
            s = scenes[k]
            v = s.get("videoDurationSec")
            if s.get("motionMode") == "ai-video" and s.get("videoClipUrl") and _num(v):
                return float(v)
            return math.inf  # a still: never runs out

        def room(k):  # how much longer scene k can run before its clip runs out
            cross = END_CARD_CROSSFADE_SEC if k == n - 1 else CROSSFADE_DURATION_SEC
            return clip_len(k) + delay[k] - (base[k] + pad_before[k] + pad_after[k] + cross)

        for i in range(n - 1):
            if not is_one_take_seam(scenes[i], scenes[i + 1], masters):
                continue
            a = min(seam_pause / 2, max(0.0, room(i)))
            pad_after[i] = a
            pad_before[i + 1] = seam_pause - a
            delay[i + 1] = min(pad_before[i + 1], max(0.0, -room(i + 1)))
    return [{"durationSec": js_round((base[k] + pad_before[k] + pad_after[k]) * 100) / 100,
             "padBeforeSec": round(pad_before[k], 3), "clipDelaySec": round(delay[k], 3)} for k in range(n)]


# ---- seamless music loops (a deviation, opt-in: a project's "musicLoop": "seamless", set by a manifest's "music_loop"
# or for one export by `export --music-loop`). Paperwing plays each mood cue as a looping buffer on the film's clock
# (an AudioBufferSourceNode with loop = true; here buf[i % len(buf)]). Lyria's cue mp3s carry the encoder's padding: a
# decoded cue opens with about 50 ms of digital silence, and most cues end at full level (about -14 dB), so every
# ~30.8 s the music drops out for 50 ms and starts its phrase again with a click. Seamless: each decoded cue is
# trimmed of its near-silent ends and looped with an equal-power crossfade of its tail into its head.

MUSIC_LOOP_MODES = ("seamless",)
LOOP_SILENCE_DB = -60.0  # a cue's ends quieter than this (sample peak, dBFS) are padding
LOOP_TRIM_MAX_SEC = 0.25  # ... but never more than this is trimmed from either end
LOOP_CROSSFADE_SEC = 1.5  # the tail fades into the head over this long (at most a quarter of the trimmed cue)


def resolve_music_loop(project: dict, override=None) -> str | None:
    """How the mood cues loop: "seamless", or None (Paperwing's loop). `override` (export --music-loop seamless|off)
    wins over the project's "musicLoop"; any value but "seamless" is Paperwing's loop."""
    v = project.get("musicLoop") if override is None else override
    return v if v in MUSIC_LOOP_MODES else None


LOUDNESS_RANGE = (-24.0, -10.0)  # LUFS a film's "loudnessTarget" may ask for
LOUDNESS_CEILING = -2.0  # dBFS: the peak ceiling a loudness target brings with it when the film sets no peak_limit


def resolve_loudness(project: dict, override=None) -> float | None:
    """The integrated loudness (LUFS) the soundtrack is brought to, or None (as mixed, Paperwing's). `override`
    (export --loudness LUFS|off) wins over the project's "loudnessTarget"."""
    v = project.get("loudnessTarget") if override is None else override
    if v is None or v == "off" or isinstance(v, bool):
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if LOUDNESS_RANGE[0] <= v <= LOUDNESS_RANGE[1] else None


def measure_loudness(mix: np.ndarray, tmp: str) -> float | None:
    """The integrated loudness (LUFS, ffmpeg's EBU R128 meter, as the review measures it) of a float mix, or None."""
    wav = os.path.join(tmp, "loudness_check.wav")
    _write_wav_f32(wav, mix.astype(np.float32), SAMPLE_RATE)
    try:
        err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", wav, "-af", "ebur128", "-f", "null", "-"],
                             capture_output=True, text=True).stderr
    finally:
        os.remove(wav)
    m = re.search(r"Integrated loudness:\s*I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", err)
    return float(m.group(1)) if m else None


def trim_cue_silence(buf: np.ndarray, sr: int = SAMPLE_RATE, floor_db: float = LOOP_SILENCE_DB,
                     max_sec: float = LOOP_TRIM_MAX_SEC) -> np.ndarray:
    """The cue without the near-silence (every channel below floor_db) at its start and end, at most max_sec from
    each end. A cue that is silent throughout is returned as it is."""
    loud = np.nonzero(np.abs(buf).max(axis=1) > 10 ** (floor_db / 20))[0] if len(buf) else []
    if not len(loud):
        return buf
    most = int(round(max_sec * sr))
    head = min(int(loud[0]), most)
    tail = min(len(buf) - 1 - int(loud[-1]), most)
    return buf[head:len(buf) - tail]


def seamless_loop(cue: np.ndarray, n: int, sr: int = SAMPLE_RATE, crossfade_sec: float = LOOP_CROSSFADE_SEC) -> np.ndarray:
    """n samples of the cue looped without a seam: the cue once from its start, then, over and over, a body whose
    first xf samples are the cue's head fading in (sin) mixed with its tail fading out (cos), equal power, then the
    rest of the cue up to that tail. With c the cue (length m): sample i is c[i] for i < m - xf, else
    L[(i - (m - xf)) % len(L)] with L = concat(c[:xf] * fade_in + c[m - xf:] * fade_out, c[xf:m - xf]), so the signal
    is continuous where the first play hands over to the loop and wherever the loop comes round again."""
    m = len(cue)
    xf = min(int(round(crossfade_sec * sr)), m // 4)
    if xf < 2:  # too short to crossfade: Paperwing's loop of the (trimmed) cue
        return cue[np.arange(n) % m]
    t = (np.arange(xf, dtype=np.float64) / xf)[:, None] * (math.pi / 2)
    joint = cue[:xf] * np.sin(t) + cue[m - xf:] * np.cos(t)
    body = np.concatenate([joint.astype(cue.dtype), cue[xf:m - xf]])
    first = min(n, m - xf)
    out = np.empty((n,) + cue.shape[1:], dtype=cue.dtype)
    out[:first] = cue[:first]
    if n > first:
        out[first:] = body[np.arange(n - first) % len(body)]
    return out


# Paperwing's caption choices (StageScreeningRoom's CAPTION_OPTIONS, types/studio.ts CaptionMode): the active
# language's line alone ("native"), both lines ("bilingual", Paperwing's default), English or Chinese alone, or none.
CAPTION_MODES = ("native", "bilingual", "en", "zh", "off")


def get_scene_caption_lines(scene: dict, caption_mode: str, language: str) -> list[str]:
    if caption_mode == "off":
        return []
    native = scene.get("narrationText") or ""
    trans = scene.get("translationText") or ""
    en = native if language == "en" else trans
    zh = native if language == "zh" else trans
    if caption_mode == "en":
        return [x for x in [en or native] if x]
    if caption_mode == "zh":
        return [x for x in [zh or native] if x]
    if caption_mode == "native":
        return [x for x in [native] if x]
    arr = [native, trans]
    return [line for i, line in enumerate(arr) if line and arr.index(line) == i]


def wrap_canvas_text(ctx: Ctx, text: str, max_width: float) -> list[str]:
    import re
    has_spaces = re.search(r"\s", text) is not None
    tokens = re.split(r"(\s+)", text) if has_spaces else list(text)
    lines, cur = [], ""
    for tok in tokens:
        test = cur + tok
        if ctx.measure_text(test) > max_width and cur.strip():
            lines.append(cur.strip())
            cur = tok.lstrip()
        else:
            cur = test
    if cur.strip():
        lines.append(cur.strip())
    lines = keep_punctuation_attached(lines)
    return balance_last_line(ctx, lines, max_width) if not has_spaces else lines


# A deviation (always on): Paperwing's wrapCanvasText breaks Chinese text before any character, so a caption line could
# start with a closing mark (愚公 v22 beat 6: a line "、王屋？”"; beat 31: "。" alone on the second line). As Chinese
# typesetting does (禁则), a closing mark stays at the end of the line before, and an opening mark goes down with the
# word it opens. English text breaks at spaces and is never touched.
NO_LINE_START = set("，。、！？；：”’）》」』】〕〉…·%,.!?;:)]}")
NO_LINE_END = set("“‘（《「『【〔〈([{")


def keep_punctuation_attached(lines: list[str]) -> list[str]:
    """Move a closing mark that starts a line to the end of the line before, and an opening mark that ends a line to
    the start of the next (the lines a width-based wrap gave) -> the lines; a line left empty is dropped."""
    out = list(lines)
    for i in range(1, len(out)):
        while out[i] and out[i][0] in NO_LINE_START and out[i - 1]:
            out[i - 1], out[i] = out[i - 1] + out[i][0], out[i][1:]
        while len(out[i - 1]) > 1 and out[i - 1][-1] in NO_LINE_END and out[i]:
            out[i - 1], out[i] = out[i - 1][:-1], out[i - 1][-1] + out[i]
    return [ln for ln in out if ln.strip()]


# A deviation (always on): the width-based wrap fills each line, so a Chinese caption can end on a line of one or two
# characters (后羿 beat 50 "个。", 渔夫 beat 26 "了。”", beat 15 "有了。”"; 夸父's and 嫦娥's captions had none). When
# the last line would hold fewer than MIN_LAST_LINE Han characters, the last two lines are split again: at a
# sentence's end if one falls near the middle, else at a comma or colon, else where they are most even. English
# captions are untouched.
MIN_LAST_LINE = 3
_HAN = re.compile(r"[\u4e00-\u9fff]")
_SENTENCE_END = set("。！？…")
_PAUSE = set("，、；：")


def _break_strength(a: str) -> int:
    """2 after a sentence's end (its closing quote included), 1 after a comma or colon, else 0."""
    last = a[-2] if len(a) > 1 and a[-1] in "”’）" else a[-1]
    return 2 if last in _SENTENCE_END else 1 if last in _PAUSE else 0


def balance_last_line(ctx: Ctx, lines: list[str], max_width: float) -> list[str]:
    """The caption's lines with its last two split again when the last would hold fewer than MIN_LAST_LINE Han
    characters. Of the splits that keep both within max_width (with no closing mark at a line's start and no opening
    mark at its end), one after a sentence's end, then one after a comma or colon, is preferred when the shorter line
    still holds a third of the text; among equals, the most even. -> the lines (unchanged when no split fits)."""
    if len(lines) < 2 or len(_HAN.findall(lines[-1])) >= MIN_LAST_LINE:
        return lines
    text = lines[-2] + lines[-1]
    fits = []
    for k in range(1, len(text)):
        a, b = text[:k], text[k:]
        if b[0] in NO_LINE_START or a[-1] in NO_LINE_END or len(_HAN.findall(b)) < MIN_LAST_LINE:
            continue
        wa, wb = ctx.measure_text(a), ctx.measure_text(b)
        if wa <= max_width and wb <= max_width:
            strength = _break_strength(a) if min(wa, wb) >= (wa + wb) / 3 else 0
            fits.append((-strength, abs(wa - wb), k))
    if not fits:
        return lines
    k = min(fits)[2]
    return lines[:-2] + [text[:k], text[k:]]


def _tone_fill(scene: dict) -> str:
    t = scene.get("backgroundTone")
    return "#162038" if t == "moonlit-indigo" else "#F7EFE4" if t == "warm-dusk" else "#FAF8F3"


def _smooth(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# --------------------------------------------------------------------------- media


class StillMedia:
    is_video = False

    def __init__(self, path: str):
        self.image = image_from_file(path)
        self.width, self.height = self.image.width(), self.image.height()


class VideoMedia:
    """An <video> element: decoded front to back through ffmpeg; frame shown at time t is the last one at or before t."""
    is_video = True

    def __init__(self, path: str):
        self.path = path
        info = json.loads(subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
             "stream=width,height,r_frame_rate,avg_frame_rate,nb_read_packets,color_space,color_range:format=duration",
             "-of", "json", path], capture_output=True, text=True, check=True).stdout)
        st = info["streams"][0]
        self.width, self.height = int(st["width"]), int(st["height"])
        num, den = (st.get("avg_frame_rate") or st.get("r_frame_rate") or "24/1").split("/")
        self.fps = float(num) / float(den) if float(den) else 24.0
        self.n = int(st.get("nb_read_packets") or 0) or None
        self.duration = float(info.get("format", {}).get("duration") or 0)
        cs = st.get("color_space") or ""
        self.vf = ("scale=in_color_matrix=auto:in_range=auto,format=rgba" if cs and cs != "unknown"
                   else "scale=in_color_matrix=bt709:in_range=tv,format=rgba")
        self.proc = None
        self.idx = -1
        self.frame = None
        self.image = None
        self.eof = False

    def _open(self):
        self.close()
        self.proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", self.path, "-vf", self.vf, "-f", "rawvideo",
                                      "-pix_fmt", "rgba", "-"], stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL)
        self.idx, self.eof = -1, False

    def close(self):
        if self.proc:
            self.proc.stdout.close()
            self.proc.kill()
            self.proc.wait()
            self.proc = None

    def seek(self, t: float):
        target = max(0, int(math.floor(t * self.fps + 1e-6)))
        if self.n:
            target = min(target, self.n - 1)
        if self.proc is None or target < self.idx:
            self._open()
        size = self.width * self.height * 4
        changed = False
        while self.idx < target and not self.eof:
            buf = self.proc.stdout.read(size)
            if len(buf) < size:
                self.eof = True
                break
            self.frame = buf
            self.idx += 1
            changed = True
        if changed or self.image is None:
            if self.frame is None:
                return
            arr = np.frombuffer(self.frame, dtype=np.uint8).reshape(self.height, self.width, 4)
            self.image = image_from_rgba(arr)


# --------------------------------------------------------------------------- drawing (cinemaEngine.ts)


def draw_scene_visual_layer(ctx: Ctx, scene: dict, scene_progress: float, media, story_title: str, alpha: float):
    w, h = CANVAS_WIDTH, CANVAS_HEIGHT
    ctx.save()
    ctx.global_alpha = max(0.0, min(1.0, alpha))
    ctx.set(fill=_tone_fill(scene))
    ctx.fill_rect(0, 0, w, h)
    if media is not None and media.image is not None:
        nat_w, nat_h = media.width or w, media.height or h
        if nat_w > 0 and nat_h > 0:
            cover = max(w / nat_w, h / nat_h)
            draw_scale, ox, oy, rot = cover, 0.0, 0.0, 0.0
            if not media.is_video:
                p = max(0.0, min(1.15, scene_progress))
                stepped = math.floor(p * 48) / 48
                direction = -1 if scene["index"] % 2 == 0 else 1
                draw_scale = cover * (1.03 + 0.045 * p)
                ox = direction * (p - 0.5) * 32
                oy = math.sin(stepped * math.pi * 2) * 5
                rot = direction * math.sin(stepped * math.pi) * 0.0045
            dw, dh = nat_w * draw_scale, nat_h * draw_scale
            ctx.translate(w / 2 + ox, h / 2 + oy)
            if rot != 0:
                ctx.rotate(rot)
            ctx.draw_image(media.image, -dw / 2, -dh / 2, dw, dh)
    else:
        ctx.set(stroke="rgba(24, 24, 27, 0.12)", line_width=2)
        ctx.stroke_rect(48, 48, w - 96, h - 96)
        ctx.set(fill="#F4F1EA" if scene.get("backgroundTone") == "moonlit-indigo" else "#27272A",
                font=FONT_DISPLAY_600(34), align="center")
        ctx.fill_text(f"Scene {scene['index']}: {scene['title']}", w / 2, h / 2 - 18)
        ctx.set(fill="rgba(244,241,234,0.72)" if scene.get("backgroundTone") == "moonlit-indigo" else "#57534E",
                font='400 20px "Plus Jakarta Sans", "Noto Sans SC", sans-serif')
        ctx.fill_text(f'Generate collage keyframe in Stage 3 to illustrate "{story_title}"', w / 2, h / 2 + 24)
    ctx.restore()


def _frame_edge(ctx: Ctx):
    ctx.save()
    ctx.set(stroke="rgba(24, 24, 27, 0.08)", line_width=1)
    ctx.stroke_rect(0.5, 0.5, CANVAS_WIDTH - 1, CANVAS_HEIGHT - 1)
    ctx.restore()


def _veil(ctx: Ctx, alpha: float, stops):
    w, h = CANVAS_WIDTH, CANVAS_HEIGHT
    ctx.save()
    ctx.global_alpha = alpha
    g = Gradient("radial", (w / 2, h / 2, 120, w / 2, h / 2, w * 0.62))
    for off, col in stops:
        g.add_color_stop(off, col)
    ctx.set(fill=g)
    ctx.fill_rect(0, 0, w, h)
    ctx.set(stroke="rgba(24, 24, 27, 0.1)", line_width=1)
    ctx.stroke_rect(36, 36, w - 72, h - 72)
    ctx.restore()


# ---- the title order (a deviation, opt-in: a project's "titleOrder": "narration", set by a manifest's "title_order"
# or export --title-order). Paperwing's title and end cards lead with the Chinese title ("nativeTitle") whatever the
# narration's language, so an English film with bilingual captions opens on 杰克与魔豆 with "Jack and the Beanstalk"
# small below it. "narration" leads with the title in the narration's language and puts the other one below.
TITLE_ORDERS = ("narration",)


def resolve_title_order(project: dict, override=None) -> str | None:
    """Which title leads the title and end cards: "narration", or None (Paperwing's). `override` (export
    --title-order narration|off) wins over the project's "titleOrder"."""
    v = project.get("titleOrder") if override is None else override
    return v if v in TITLE_ORDERS else None


def _titles(caption_mode, story_title, native_title, language=None, title_order=None):
    """-> (the large title, the small one under it or None)."""
    both = bool(story_title and native_title and story_title.strip() != native_title.strip())
    if title_order == "narration" and language and language != "zh":
        return story_title or native_title, (native_title if both and caption_mode not in ("en", "native", "zh")
                                             else None)
    primary = story_title if caption_mode == "en" else (native_title or story_title)
    secondary = both and caption_mode not in ("en", "native", "zh")
    return primary, (story_title if secondary else None)


def draw_title_card_frame(ctx: Ctx, story_title, native_title, language, caption_mode, title_progress,
                          first_scene=None, first_media=None, is_playing=False, title_order=None):
    w, h = CANVAS_WIDTH, CANVAS_HEIGHT
    ctx.set(fill="#FAF8F3")
    ctx.fill_rect(0, 0, w, h)
    dissolve_start = (TITLE_CARD_DURATION_SEC - TITLE_CARD_CROSSFADE_SEC) / TITLE_CARD_DURATION_SEC
    raw = (max(0.0, min(1.0, (title_progress - dissolve_start) / (1 - dissolve_start)))
           if title_progress > dissolve_start else 0.0)
    blend = raw * raw * (3 - 2 * raw)
    if first_scene:
        draw_scene_visual_layer(ctx, first_scene, 0, first_media, story_title, 0.1 + blend * 0.9)
    plate = 1 - blend
    if plate > 0.01:
        _veil(ctx, plate, [(0, "rgba(250, 248, 243, 0.95)"), (0.65, "rgba(250, 248, 243, 0.88)"),
                           (1, "rgba(244, 240, 232, 0.93)")])
    enter = 1.0 if (not is_playing and title_progress <= 0.02) else _smooth(title_progress / 0.18)
    exit_a = max(0.0, min(1.0, 1 - blend * 1.35))
    text_alpha = enter * exit_a
    float_y = (1 - enter) * 8
    if text_alpha > 0.01:
        ctx.save()
        ctx.global_alpha = text_alpha
        ctx.set(align="center")
        primary, secondary = _titles(caption_mode, story_title, native_title, language, title_order)
        if language == "zh":
            kicker = ("P A P E R W I N G   P I C T U R E   B O O K" if caption_mode == "en" else
                      "纸 翼 拼 贴 绘 本" if caption_mode in ("zh", "native") else "纸 翼 绘 本   ·   P A P E R W I N G")
        else:
            kicker = "P A P E R W I N G   P I C T U R E   B O O K"
        cy = h / 2 + float_y
        ctx.set(fill="#78716C", font='500 14px "JetBrains Mono", "Noto Sans SC", monospace')
        ctx.fill_text(kicker, w / 2, cy - 82)
        ctx.set(fill="#D63A2A")
        ctx.fill_rect(w / 2 - 28, cy - 56, 56, 2.5)
        ctx.set(fill="#18181B", font=FONT_DISPLAY_600(50))
        ctx.fill_text(primary, w / 2, cy + 6)
        if secondary:
            ctx.set(fill="#57534E", font=FONT_SANS_400_22)
            ctx.fill_text(secondary, w / 2, cy + 48)
        ctx.restore()
    _frame_edge(ctx)


def draw_story_frame(ctx: Ctx, scene, scene_progress, media, caption_mode, language, story_title, outgoing_scene=None,
                     outgoing_media=None, outgoing_progress=1.0, crossfade_progress=1.0, is_final=False):
    w, h = CANVAS_WIDTH, CANVAS_HEIGHT
    ctx.set(fill=_tone_fill(scene))
    ctx.fill_rect(0, 0, w, h)
    if outgoing_scene and crossfade_progress < 1:
        draw_scene_visual_layer(ctx, outgoing_scene, outgoing_progress, outgoing_media, story_title, 1)
        draw_scene_visual_layer(ctx, scene, scene_progress, media, story_title, _smooth(crossfade_progress))
    else:
        draw_scene_visual_layer(ctx, scene, scene_progress, media, story_title, 1)
    _frame_edge(ctx)

    incoming = get_scene_caption_lines(scene, caption_mode, language)
    outgoing = (get_scene_caption_lines(outgoing_scene, caption_mode, language)
                if outgoing_scene and crossfade_progress < 1 else [])
    crossfading = bool(outgoing_scene and crossfade_progress < 1)
    blend = _smooth(crossfade_progress)
    final_fade = max(0.0, min(1.0, (0.98 - scene_progress) / 0.1)) if is_final and scene_progress > 0.88 else 1.0
    out_alpha = max(0.0, 1 - blend * 2) if crossfading and outgoing else 0.0
    in_alpha = (((max(0.0, min(1.0, (blend - 0.35) / 0.65)) if crossfading else 1.0) * final_fade)
                if incoming else 0.0)
    if incoming and outgoing:
        base_scrim = 1.0
    elif incoming:
        base_scrim = blend if crossfading else 1.0
    elif outgoing:
        base_scrim = 1 - blend
    else:
        base_scrim = 0.0
    scrim = base_scrim * (final_fade if is_final and not crossfading else 1.0)
    if scrim > 0.01:
        ctx.save()
        ctx.global_alpha = scrim
        g = Gradient("linear", (0, h - 220, 0, h))
        g.add_color_stop(0, "rgba(18, 18, 22, 0)")
        g.add_color_stop(0.45, "rgba(18, 18, 22, 0.52)")
        g.add_color_stop(1, "rgba(18, 18, 22, 0.84)")
        ctx.set(fill=g)
        ctx.fill_rect(0, h - 220, w, 220)
        ctx.restore()

    def draw_caption_text(lines, alpha):
        if not lines or alpha <= 0.01:
            return
        ctx.save()
        ctx.global_alpha = max(0.0, min(1.0, alpha))
        ctx.set(align="center")
        blocks = []
        for idx, raw in enumerate(lines):
            sec = idx > 0
            ctx.set(font=FONT_SANS_400_22 if sec else FONT_DISPLAY_600(28))
            for line in wrap_canvas_text(ctx, raw, w - 180):
                blocks.append((line, sec))
        heights = [30 if sec else 38 for _, sec in blocks]
        y = h - 34 - sum(heights) + (heights[0] if heights else 34)
        for i, (text, sec) in enumerate(blocks):
            ctx.set(font=FONT_SANS_400_22 if sec else FONT_DISPLAY_600(28),
                    fill="rgba(250, 250, 248, 0.86)" if sec else "#FFFFFF")
            ctx.fill_text(text, w / 2, y)
            y += heights[i]
        ctx.restore()

    draw_caption_text(outgoing, out_alpha)
    draw_caption_text(incoming, in_alpha)


def draw_end_card_frame(ctx: Ctx, story_title, native_title, language, caption_mode, end_progress,
                        outgoing_scene=None, outgoing_media=None, crossfade_progress=1.0, title_order=None):
    w, h = CANVAS_WIDTH, CANVAS_HEIGHT
    ctx.set(fill="#FAF8F3")
    ctx.fill_rect(0, 0, w, h)
    blend = _smooth(crossfade_progress)
    if outgoing_scene:
        draw_scene_visual_layer(ctx, outgoing_scene, 1 + end_progress * 0.08, outgoing_media, story_title,
                                max(0.08, 1 - blend * 0.92))
    _veil(ctx, blend, [(0, "rgba(250, 248, 243, 0.94)"), (0.65, "rgba(250, 248, 243, 0.86)"),
                       (1, "rgba(244, 240, 232, 0.92)")])
    tf = max(0.0, min(1.0, (end_progress - 0.14) / 0.3))
    text_alpha = tf * tf * (3 - 2 * tf)
    float_y = (1 - text_alpha) * 10
    if text_alpha > 0.01:
        ctx.save()
        ctx.global_alpha = text_alpha
        ctx.set(align="center")
        primary, secondary = _titles(caption_mode, story_title, native_title, language, title_order)
        if language == "zh":
            label = ("T H E   E N D" if caption_mode == "en" else "完" if caption_mode in ("zh", "native")
                     else "完   ·   T H E   E N D")
        else:
            label = "T H E   E N D"
        cy = h / 2 + float_y
        ctx.set(fill="#D63A2A")
        ctx.fill_rect(w / 2 - 28, cy - 64, 56, 2.5)
        ctx.set(fill="#18181B", font=FONT_DISPLAY_600(46))
        ctx.fill_text(primary, w / 2, cy - 6)
        if secondary:
            ctx.set(fill="#57534E", font=FONT_SANS_400_22)
            ctx.fill_text(secondary, w / 2, cy + 34)
        ctx.set(fill="#78716C", font='500 16px "JetBrains Mono", "Noto Sans SC", monospace')
        ctx.fill_text(label, w / 2, cy + (82 if secondary else 52))
        ctx.restore()
    _frame_edge(ctx)


# --------------------------------------------------------------------------- the film


def decode_audio(path: str, sr: int = SAMPLE_RATE) -> np.ndarray | None:
    """decodeAudioData: -> (samples, 2) float32 at the context rate; mono is up-mixed to both channels."""
    try:
        ch = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels",
                                 "-of", "csv=p=0", path], capture_output=True, text=True, check=True).stdout.strip() or 1)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ar", str(sr), "-ac", str(ch), "-"],
                             capture_output=True, check=True).stdout
    except (subprocess.CalledProcessError, ValueError):
        return None
    a = np.frombuffer(raw, dtype=np.float32).reshape(-1, ch)
    if ch == 1:
        a = np.repeat(a, 2, axis=1)
    elif ch > 2:
        a = a[:, :2]
    return np.ascontiguousarray(a)


class Film:
    def __init__(self, project: dict, root: str, log=print, peak_limit: float | None = None, seam_pause=None,
                 music_loop=None, loudness=None, title_order=None, caption_mode=None):
        if caption_mode is not None:  # export --captions, or a dub's "captions": the Screening Room's choice for once
            if caption_mode not in CAPTION_MODES:
                raise ValueError(f"captions must be one of {', '.join(CAPTION_MODES)}")
            project = {**project, "captionMode": caption_mode}
        self.p, self.root, self.log = project, root, log
        # a deviation, off unless the project's "titleOrder" (or `title_order`, export --title-order) asks for it
        self.title_order = resolve_title_order(project, title_order)
        self.peak_limit = peak_limit  # a deviation, off by default: limit_peaks() on the mix before it is encoded
        # a deviation, off unless the project's "loudnessTarget" (or `loudness`, export --loudness) asks for it
        self.loudness = resolve_loudness(project, loudness)
        # a deviation, off unless the project's "musicLoop" (or `music_loop`, export --music-loop) asks for it
        self.music_loop = resolve_music_loop(project, music_loop)
        scenes = project["scenes"]
        if not scenes:
            raise ValueError("No scenes available to export.")
        masters = {k: self._path(v) for k, v in (project.get("masterNarrationTracks") or {}).items()}
        self.masters = masters
        # a deviation, off unless the project's "seamPause" (or `seam_pause`, export --seam-pause) asks for it
        self.seam_pause = resolve_seam_pause(project, seam_pause)
        timings = scene_timings(project, masters, self.seam_pause)
        self.assets = []
        for idx, s in enumerate(scenes):
            visual = None
            if s.get("motionMode") == "ai-video" and s.get("videoClipUrl"):
                try:
                    visual = VideoMedia(self._path(s["videoClipUrl"]))
                except Exception:
                    visual = self._still(s)
            elif s.get("keyframeImage"):
                visual = self._still(s)
            span = get_scene_one_take_span(s, masters)
            mood = get_scene_music_mood(s)
            track = resolve_audio_for_mood(project, mood)
            self.assets.append({"scene": s, "visual": visual, "masterSpan": span,
                                "narrationPath": None if span or not s.get("narrationAudio") else self._path(s["narrationAudio"]),
                                "mood": mood, "musicKey": track["key"] if track else None,
                                "musicUrl": self._path(track["url"]) if track else None, **timings[idx]})
        self.starts = []
        t = TITLE_CARD_DURATION_SEC
        for a in self.assets:
            self.starts.append(t)
            t += a["durationSec"]
        self.end_start = t
        self.total = t + END_CARD_DURATION_SEC
        self.ctx = Ctx(CANVAS_WIDTH, CANVAS_HEIGHT, FontBook())

    def _path(self, rel):
        if not rel:
            return rel
        if rel.startswith("/src/"):
            return local_asset(rel)
        return rel if os.path.isabs(rel) else os.path.join(self.root, rel)

    def _still(self, s):
        try:
            return StillMedia(self._path(s["keyframeImage"])) if s.get("keyframeImage") else None
        except Exception:
            return None

    # ------------------------------------------------------------------ frames

    def _seek(self, asset, t):
        v = asset["visual"]
        if v is not None and v.is_video:
            v.seek(t)
        return v

    def frame(self, t: float) -> np.ndarray:
        p, ctx = self.p, self.ctx
        first = self.assets[0]
        if t < TITLE_CARD_DURATION_SEC:
            media = self._seek(first, 0.0)  # paused at currentTime 0 under the title card
            draw_title_card_frame(ctx, p["title"], p["nativeTitle"], p["language"], p["captionMode"],
                                  min(1.0, t / TITLE_CARD_DURATION_SEC), first["scene"], media, True,
                                  self.title_order)
            return ctx.rgba()
        if t < self.end_start:
            i = max(k for k, s in enumerate(self.starts) if s <= t + 1e-9)
            a = self.assets[i]
            local = t - self.starts[i]
            dur = a["durationSec"]
            prev = self.assets[i - 1] if i > 0 else None
            cf = min(CROSSFADE_DURATION_SEC, dur * 0.35)
            cfp = min(1.0, local / cf) if prev and cf > 0 else 1.0
            out_media = None
            if prev and cfp < 1:  # outgoing clip keeps playing
                out_media = self._seek(prev, prev["durationSec"] - prev["clipDelaySec"] + local)
            media = self._seek(a, max(0.0, local - a["clipDelaySec"]))  # a seam pause may hold the first frame
            for k in range(0, i - 1):  # release decoders no longer needed
                v = self.assets[k]["visual"]
                if v is not None and v.is_video:
                    v.close()
            draw_story_frame(ctx, a["scene"], min(1.0, local / dur), media, p["captionMode"], p["language"], p["title"],
                             prev["scene"] if prev else None, out_media, 1 + (local / max(1.0, dur)) * 0.12, cfp,
                             i == len(self.assets) - 1)
            return ctx.rgba()
        last = self.assets[-1]
        local = t - self.end_start
        cfp = min(1.0, local / END_CARD_CROSSFADE_SEC)
        media = self._seek(last, last["durationSec"] - last["clipDelaySec"]
                           + min(local, END_CARD_CROSSFADE_SEC))  # paused after the dissolve
        draw_end_card_frame(ctx, p["title"], p["nativeTitle"], p["language"], p["captionMode"],
                            min(1.0, local / END_CARD_DURATION_SEC), last["scene"], media, cfp, self.title_order)
        return ctx.rgba()

    # ------------------------------------------------------------------ audio

    def audio(self, sr: int = SAMPLE_RATE) -> np.ndarray:
        """The film's soundtrack as Paperwing mixes it (and, with peak_limit, its peaks limited), float32 in [-1, 1]."""
        mix = self.mix(sr)
        if self.peak_limit is not None:
            mix = limit_peaks(mix, self.peak_limit)
        return np.clip(mix, -1.0, 1.0).astype(np.float32)

    def match_loudness(self, mix: np.ndarray, tmp: str) -> np.ndarray:
        """The mix scaled to the film's loudness target (a deviation: Paperwing exports the mix at whatever loudness
        its gains give: about -13 LUFS for a Chinese film, -17.4 for an English one). Peaks are limited afterwards."""
        got = measure_loudness(mix, tmp)
        if got is None or not math.isfinite(got):
            self.log("[export] loudness not measured: the mix is left as it is")
            return mix
        gain = self.loudness - got
        self.log(f"[export] loudness {got:g} LUFS, {gain:+.2f} dB to {self.loudness:g} LUFS (a deviation: Paperwing "
                 "exports the mix as it comes)")
        return mix * (10 ** (gain / 20))

    def mix(self, sr: int = SAMPLE_RATE) -> np.ndarray:
        """The voices and the music cues mixed (float64), before any limiting or clipping."""
        p = self.p
        n_total = int(math.ceil(self.total * sr))
        vol = p.get("musicVolume", 0.28)
        music: dict[str, np.ndarray] = {}
        for a in self.assets:
            if a["musicKey"] and a["musicKey"] not in music and a["musicUrl"]:
                buf = decode_audio(a["musicUrl"], sr)
                if buf is not None and self.music_loop:
                    buf = trim_cue_silence(buf, sr)
                if buf is not None and len(buf):
                    music[a["musicKey"]] = buf
        gains = {k: AudioParam(0.0001, sr, n_total) for k in music}

        def crossfade_music_to(now, key, target, kind, fade_out, dip_hold, fade_in):
            safe = max(0.0001, min(0.85, target))
            for k, g in gains.items():
                g.advance(now)
                cur = max(0.0001, g.value_at(now))
                g.cancel_scheduled_values(now)
                g.set_value_at_time(cur, now)
                if key and k == key:
                    if kind == "v-fade" and cur < safe * 0.25:
                        swell = now + fade_out + dip_hold
                        g.set_value_at_time(cur, swell)
                        g.linear_ramp_to_value_at_time(safe, swell + fade_in)
                    else:
                        g.linear_ramp_to_value_at_time(safe, now + fade_in)
                else:
                    g.linear_ramp_to_value_at_time(0.0001, now + fade_out)

        voices = []  # (path, start, offset, duration or None, stop)
        decoded_masters = {}
        for a in self.assets:
            sp = a["masterSpan"]
            if sp and sp["trackId"] not in decoded_masters:
                buf = decode_audio(sp["trackUrl"], sr)
                if buf is not None:
                    decoded_masters[sp["trackId"]] = buf
        pickups = {a["narrationPath"]: decode_audio(a["narrationPath"], sr) for a in self.assets if a["narrationPath"]}

        first = self.assets[0]
        if first["musicKey"]:
            crossfade_music_to(0.0, first["musicKey"], max(0.05, vol * 0.72), "hold", 0.4, 0, 1.0)

        active = None  # {"trackId", "runEnd", "voice"}
        for i, a in enumerate(self.assets):
            now = self.starts[i]
            dur = a["durationSec"]
            prev = self.assets[i - 1] if i > 0 else None
            nxt = self.assets[i + 1] if i + 1 < len(self.assets) else None
            sp = a["masterSpan"]
            pick = pickups.get(a["narrationPath"]) if a["narrationPath"] else None
            has_voice = pick is not None or bool(sp and sp["trackId"] in decoded_masters)
            target = max(0.04, vol * 0.45) if has_voice else max(0.05, vol * 0.75)
            changed = bool(prev and prev["musicKey"] != a["musicKey"])
            prof = (compute_music_transition_profile(prev["mood"] if prev else None, a["mood"]) if changed else
                    {"kind": "hold", "fadeOutSec": 0.45, "dipHoldSec": 0, "fadeInSec": 0.45, "preLeadSec": 0})
            crossfade_music_to(now, a["musicKey"], target, prof["kind"],
                               0.55 if prof["kind"] == "v-fade" else 1.45 if prof["kind"] == "crossfade" else 0.45,
                               prof["dipHoldSec"], prof["fadeInSec"])
            if nxt and nxt["musicKey"] != a["musicKey"] and a["musicKey"] and a["musicKey"] in gains:
                ex = compute_music_transition_profile(a["mood"], nxt["mood"])
                lead = min(ex["preLeadSec"], max(0.3, dur * 0.25))
                taper = now + max(0.1, dur - lead)
                floor = max(0.0001, target * (0.28 if ex["kind"] == "v-fade" else 0.62))
                g = gains[a["musicKey"]]
                g.set_value_at_time(target, taper)
                g.linear_ramp_to_value_at_time(floor, taper + lead)

            standalone = None
            if sp and sp["trackId"] in decoded_masters:
                continuing = active and active["trackId"] == sp["trackId"] and i <= active["runEnd"]
                if not continuing:
                    if active:
                        active["voice"][4] = now
                    run_end = i
                    while run_end + 1 < len(self.assets) and is_contiguous_one_take_pair(
                            self.assets[run_end]["scene"], self.assets[run_end + 1]["scene"], self.masters):
                        run_end += 1
                    run_dur = max(0.1, self.assets[run_end]["masterSpan"]["endSec"] - sp["startSec"])
                    v = [decoded_masters[sp["trackId"]], now + a["padBeforeSec"], sp["startSec"], run_dur, math.inf]
                    voices.append(v)
                    active = {"trackId": sp["trackId"], "runEnd": run_end, "voice": v}
            else:
                if active:
                    active["voice"][4] = now
                    active = None
                if pick is not None:
                    standalone = [pick, now + a["padBeforeSec"] + NARRATION_PREROLL_SEC, 0.0, None, math.inf]
                    voices.append(standalone)
            end = now + dur
            if standalone:
                standalone[4] = end
            if active and i >= active["runEnd"]:
                active["voice"][4] = end
                active = None
        if active:
            active["voice"][4] = self.end_start

        now = self.end_start
        last = self.assets[-1]
        swell = max(0.05, min(0.85, vol * 0.75))
        for k, g in gains.items():
            g.advance(now)
            cur = max(0.0001, g.value_at(now))
            g.cancel_scheduled_values(now)
            g.set_value_at_time(cur, now)
            if last["musicKey"] and k == last["musicKey"]:
                g.linear_ramp_to_value_at_time(swell, now + 0.6)
                g.linear_ramp_to_value_at_time(0.0001, now + END_CARD_DURATION_SEC - 0.15)
            else:
                g.linear_ramp_to_value_at_time(0.0001, now + 0.4)

        mix = np.zeros((n_total, 2), dtype=np.float64)
        idx = np.arange(n_total)
        for k, buf in music.items():
            looped = seamless_loop(buf, n_total, sr) if self.music_loop else buf[idx % len(buf)]
            mix += looped * gains[k].finish()[:, None]
        for buf, start, offset, duration, stop in voices:
            s0 = int(round(start * sr))
            o0 = int(round(offset * sr))
            length = len(buf) - o0
            if duration is not None:
                length = min(length, int(round(duration * sr)))
            if math.isfinite(stop):
                length = min(length, int(round(stop * sr)) - s0)
            length = min(length, n_total - s0)
            if length > 0 and o0 >= 0:
                mix[s0:s0 + length] += buf[o0:o0 + length]
        return mix

    # ------------------------------------------------------------------ encode

    def export(self, out_webm: str, out_mp4: str | None = None, fps: int = 30):
        n_frames = int(math.ceil(self.total * fps))
        self.log(f"[export] {self.p['title']}: {len(self.assets)} scenes, {self.total:.1f}s, {n_frames} frames")
        with tempfile.TemporaryDirectory() as tmp:
            wav = os.path.join(tmp, "mix.wav")
            if self.peak_limit is None and self.loudness is None:
                mix = self.audio()
            else:
                raw = self.mix()
                if self.loudness is not None:
                    raw = self.match_loudness(raw, tmp)
                ceiling = self.peak_limit if self.peak_limit is not None else LOUDNESS_CEILING
                mix = fit_true_peak(raw, ceiling, tmp, self.log, mp4=bool(out_mp4))
                if self.loudness is not None:
                    got = measure_loudness(mix, tmp)
                    if got is not None:
                        self.log(f"[export] loudness {got:g} LUFS after peak limiting")
            _write_wav_f32(wav, mix, SAMPLE_RATE)
            cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s",
                   f"{CANVAS_WIDTH}x{CANVAS_HEIGHT}", "-r", str(fps), "-i", "-", "-i", wav,
                   "-map", "0:v", "-map", "1:a", "-c:v", "libvpx-vp9", "-b:v", "4500k", "-qmin", "4", "-qmax", "56", "-deadline", "good",
                   "-cpu-used", "4", "-row-mt", "1", "-pix_fmt", "yuv420p", "-c:a", "libopus", "-b:a", "128k",
                   "-shortest", out_webm]
            if out_mp4:  # deliberate deviation: Paperwing transcodes its WebM (server.ts:400-470, libx264 veryfast
                # crf 19 high@4.0, cfr 30, aac 48 kHz); the port encodes the same frames directly, at higher quality
                cmd += ["-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                        "-shortest", out_mp4]
            enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            step = max(1, n_frames // 10)
            try:
                for k in range(n_frames):
                    enc.stdin.write(self.frame(k / fps).tobytes())
                    if k % step == 0:
                        self.log(f"  frame {k}/{n_frames}")
            finally:
                enc.stdin.close()
                enc.wait()
                for a in self.assets:
                    v = a["visual"]
                    if v is not None and v.is_video:
                        v.close()
            if enc.returncode:
                raise RuntimeError("ffmpeg failed")
        self.log(f"[export] wrote {out_webm}" + (f" and {out_mp4}" if out_mp4 else ""))


def limit_peaks(mix: np.ndarray, ceiling_db: float, block: int = 64, hold: int = 12, smooth: int = 10) -> np.ndarray:
    """A look-ahead peak limiter (a deviation, opt-in: a manifest's "peak_limit", `export --peak-limit`): no sample of
    the mix goes above ceiling_db dBFS. Paperwing's Web Audio graph has none, so its loudest moments (a music swell
    under a line read loudly) reach about -0.5 dBFS and, after AAC or Opus, a true peak near -0.7, above the -1 a
    delivery wants. The gain is worked out per block of samples: each block's gain is the lowest any block within
    `hold` blocks needs, then averaged over `smooth` blocks either side (hold > smooth, so the average never lets a
    peak through), then drawn sample by sample between block centres. At 48 kHz, 64-sample blocks with hold 12 and
    smooth 10 start to duck about 30 ms before a peak and are back about 30 ms after it: only the peaks are touched."""
    c = 10 ** (ceiling_db / 20)
    n = len(mix)
    if n == 0:
        return mix
    nb = -(-n // block)
    pad = np.zeros((nb * block, mix.shape[1]), dtype=np.float64)
    pad[:n] = mix
    need = np.minimum(1.0, c / np.maximum(np.abs(pad).reshape(nb, block, -1).max(axis=(1, 2)), 1e-12))
    if need.min() >= 1.0:
        return mix
    held = need.copy()
    for k in range(1, hold + 1):
        held[k:] = np.minimum(held[k:], need[:-k])
        held[:-k] = np.minimum(held[:-k], need[k:])
    gain = np.convolve(np.pad(held, smooth, mode="edge"), np.ones(2 * smooth + 1) / (2 * smooth + 1), mode="valid")
    per_sample = np.interp(np.arange(n), np.arange(nb) * block + block / 2, gain)
    return mix * np.minimum(per_sample, 1.0)[:, None]


TRUE_PEAK_TARGET = -1.0  # dBTP: where the automatic review's sound check draws the line (review.py), as deliveries do


def encoded_true_peak(mix: np.ndarray, tmp: str, mp4: bool = True) -> float | None:
    """The true peak (dBTP, ffmpeg's EBU R128 meter, as the review measures it) of the soundtrack once encoded as the
    export encodes it: Opus 128k for the WebM and AAC 192k for the MP4, audio only, the higher of the two. None when
    ffmpeg gives no reading."""
    wav = os.path.join(tmp, "peak_check.wav")
    _write_wav_f32(wav, mix, SAMPLE_RATE)
    outs = [(os.path.join(tmp, "peak_check.webm"), ["-c:a", "libopus", "-b:a", "128k"])]
    if mp4:
        outs.append((os.path.join(tmp, "peak_check.m4a"), ["-c:a", "aac", "-b:a", "192k"]))
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", wav]
    for path, codec in outs:
        cmd += ["-map", "0:a", *codec, path]
    subprocess.run(cmd, check=True)
    peaks = []
    for path, _ in outs:
        err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true",
                              "-f", "null", "-"], capture_output=True, text=True).stderr
        m = re.search(r"True peak:\s*Peak:\s*(-?\d+(?:\.\d+)?)", err)
        if m:
            peaks.append(float(m.group(1)))
    for path in [wav] + [o[0] for o in outs]:
        if os.path.exists(path):
            os.remove(path)
    return max(peaks) if peaks else None


def fit_true_peak(mix: np.ndarray, ceiling_db: float, tmp: str, log=print, mp4: bool = True,
                  target: float = TRUE_PEAK_TARGET, passes: int = 4, measure=None) -> np.ndarray:
    """limit_peaks at ceiling_db, then the soundtrack checked as the export will encode it (part of the deviation
    "peak_limit"). An encoder overshoots: 美猴王's mix limited to -2 dBFS came out of AAC with samples at -1.2 and a
    true peak of -0.8 (a loud film, -12.4 LUFS; Kuafu's, at -15.8, came out at -1.4). While the encoded true peak is
    over `target`, the ceiling goes down by the excess and 0.1 dB more and the mix is limited again (a few seconds a
    pass: only the sound is encoded). -> the float32 mix to encode."""
    measure = measure or (lambda m: encoded_true_peak(m, tmp, mp4))
    ceiling = ceiling_db
    for k in range(passes):
        out = np.clip(limit_peaks(mix, ceiling), -1.0, 1.0).astype(np.float32)
        if k == passes - 1:
            break
        tp = measure(out)
        if tp is None or tp <= target:
            break
        lower = ceiling - (tp - target) - 0.1
        log(f"[export] true peak {tp:g} dBTP once encoded, over {target:g}: peaks limited to {lower:.2f} dBFS "
            f"instead of {ceiling:.2f}")
        ceiling = lower
    if ceiling != ceiling_db:
        log(f"[export] peaks limited to {ceiling:.2f} dBFS so that the encoded film stays under {target:g} dBTP")
    return out


def _write_wav_f32(path: str, data: np.ndarray, sr: int):
    import struct
    ch = data.shape[1]
    raw = data.astype("<f4").tobytes()
    hdr = (b"RIFF" + struct.pack("<I", 36 + len(raw)) + b"WAVE" + b"fmt " +
           struct.pack("<IHHIIHH", 16, 3, ch, sr, sr * ch * 4, ch * 4, 32) + b"data" + struct.pack("<I", len(raw)))
    with open(path, "wb") as f:
        f.write(hdr + raw)


def export_story_film(project_dir: str, out_webm: str | None = None, out_mp4: str | None = None, log=print,
                      peak_limit: float | None = None, seam_pause=None, music_loop=None, loudness=None,
                      title_order=None, caption_mode=None) -> str:
    """Export Story Film. `seam_pause` (export --seam-pause) overrides the project's "seamPause" for this export,
    `music_loop` (export --music-loop) its "musicLoop", `title_order` (export --title-order) its "titleOrder" and
    `caption_mode` (export --captions, a dub's "captions") its "captionMode", the Screening Room's Captions choice."""
    with open(os.path.join(project_dir, "project.json"), encoding="utf-8") as f:
        project = json.load(f)
    out_webm = out_webm or os.path.join(project_dir, f"{project['slug']}.webm")
    if peak_limit is not None:
        log(f"[export] peaks limited to {peak_limit:g} dBFS (a deviation: Paperwing's mix has no limiter)")
    film = Film(project, project_dir, log, peak_limit=peak_limit, seam_pause=seam_pause, music_loop=music_loop,
                loudness=loudness, title_order=title_order, caption_mode=caption_mode)
    if caption_mode is not None:
        log(f"[export] captions: {caption_mode} (the Screening Room's Captions choice, for this film)")
    if film.title_order:
        log("[export] title and end cards lead with the narration's title (a deviation: Paperwing leads with the "
            "Chinese title whatever the narration's language)")
    if film.music_loop:
        log("[export] mood cues looped seamlessly: padding trimmed, tail crossfaded into head (a deviation: "
            "Paperwing loops each cue as decoded, with a short silence and a restart at every loop)")
    if film.seam_pause:
        seams = sum(1 for a in film.assets if a["padBeforeSec"] > 0)
        log(f"[export] {film.seam_pause:g} s at each of {seams} One-Take chapter seams (a deviation: Paperwing joins "
            f"the chapters with about 0.1 s between the two voices)")
    film.export(out_webm, out_mp4)
    return out_webm
