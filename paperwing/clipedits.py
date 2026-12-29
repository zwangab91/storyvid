"""Edit a beat's clip instead of making it again (a deviation, opt-in; Paperwing only ever makes a clip anew).

A "film" manifest names the one change each clip needs:

    "edit_clips": {"16": "Remove the white cloudy blob on the monkey's chest; his fur stays brown the whole time."}

The run sends the beat's clip as it is and that text to Omni's own edit task (KEEP_RULE is added, as Google's prompt
guide for edits advises: short, one change, "Keep everything else the same"), and the edited clip becomes the beat's.
No keyframe, character sheet or motion prompt goes with it. The whole edited clip is billed like a new one, by its
seconds of output, plus the clip sent in: an edit is worth it only when it keeps what a new take would lose.

Each edit is kept in the scene's "videoEdits" (the text, the clip it was made from, the lengths), and a manifest run
again does not pay twice: a beat whose last edit has the same text and is still its clip is left alone. An edit that
fails leaves the beat's clip as it was."""
from __future__ import annotations

from . import pipeline as P
from .genai import PRICES, GeminiError, StopRun, VIDEO_TOKENS_PER_SEC, b64, output_video
from .measure import measure_video_duration

MODEL = "gemini-omni-1.2-flash"
KEEP_RULE = "Keep everything else the same."
MAX_SEC = 15.0  # Omni edits clips of up to 15 s
SHORTER_SEC = 0.25  # an edited clip shorter than the one sent by more than this is worth a line in the log


class ClipEditError(ValueError):
    pass


def parse(m: dict) -> dict[int, str]:
    """The manifest's "edit_clips" as {beat: text}; raises ClipEditError."""
    v = m.get("edit_clips")
    if v is None:
        return {}
    if not isinstance(v, dict) or not v:
        raise ClipEditError('"edit_clips" must map beat numbers to the change to make, e.g. '
                            '{"16": "Remove the white blob on the monkey\'s chest."}')
    out = {}
    for b, text in v.items():
        try:
            beat = int(b)
        except (TypeError, ValueError):
            raise ClipEditError(f'"edit_clips": {b!r} is not a beat number') from None
        if not isinstance(text, str) or not text.strip():
            raise ClipEditError(f'"edit_clips": beat {beat} needs the change to make, in words')
        out[beat] = text.strip()
    return out


def done(scene: dict, text: str) -> bool:
    """The beat's clip is already this edit."""
    last = (scene.get("videoEdits") or [{}])[-1]
    return bool(last.get("clip")) and last["clip"] == scene.get("videoClipUrl") and last.get("text") == text


def check(project: dict, edits: dict[int, str]) -> None:
    """Raise ClipEditError unless every beat named has a clip short enough to edit."""
    scenes = project.get("scenes") or []
    for beat in sorted(edits):
        if not 1 <= beat <= len(scenes):
            raise ClipEditError(f'"edit_clips": the film has beats 1 to {len(scenes)}, not {beat}')
        s = scenes[beat - 1]
        if not s.get("videoClipUrl"):
            raise ClipEditError(f'"edit_clips": beat {beat} has no clip to edit')
        if float(s.get("videoDurationSec") or 0) > MAX_SEC + 0.1:
            raise ClipEditError(f'"edit_clips": beat {beat}\'s clip is {s["videoDurationSec"]:g} s; Omni edits clips of '
                                f"up to {MAX_SEC:g} s")


def clip_usd(seconds: float) -> float:
    """One edit's price: the edited clip's output, and the clip sent in counted at the same tokens a second."""
    p = PRICES[MODEL]
    return seconds * VIDEO_TOKENS_PER_SEC * (p["video_out"] + p["in"]) / 1e6


def usd(project: dict, edits: dict[int, str]) -> float:
    scenes = project["scenes"]
    return round(sum(clip_usd(float(scenes[b - 1].get("videoDurationSec") or 10)) for b, text in edits.items()
                     if not done(scenes[b - 1], text)), 2)


def edit_prompt(text: str) -> str:
    return text if text.endswith(KEEP_RULE) else f"{text} {KEEP_RULE}"


def edit_request(raw: bytes, text: str) -> dict:
    """The Interactions request that edits the MP4 `raw`: the clip and the change, as an edit."""
    return {"model": MODEL,
            "input": [{"type": "video", "mime_type": "video/mp4", "data": b64(raw)},
                      {"type": "text", "text": edit_prompt(text)}],
            "background": False, "store": False, "stream": False,
            "generation_config": {"video_config": {"task": "edit"}},
            "response_format": {"type": "video", "resolution": "720p"}}


def edit(ai, raw: bytes, text: str, seconds: float, what: str) -> tuple[str, str | None]:
    """-> (the edited clip as a data URL, the interaction's id). One paid call, never repeated."""
    price = clip_usd(seconds)
    ai.ledger.check(price, what)
    try:
        got = ai.interactions_create(edit_request(raw, text), purpose=what, timeout=300)
        part = output_video(got)
        if not part:
            raise GeminiError("The edit completed without returning a video output.")
        if part.get("data"):
            data = part["data"]
        elif part.get("uri"):
            data = b64(ai.fetch(part["uri"])[0])
        else:
            raise GeminiError("The edited video did not include data or a downloadable URI.")
    except StopRun:
        raise
    except Exception:
        # an accepted call whose answer was lost has no length in its request to be priced by: count it in full
        for rec in ai.ledger.records:
            if rec.get("unconfirmed") and rec.get("purpose") == what and not rec.get("usd"):
                ai.ledger.note(rec, {"usd": round(price, 5)})
        raise
    return f"data:video/mp4;base64,{data}", got.get("id")


def apply(studio, edits: dict[int, str], log) -> list[int]:
    """Edit each beat's clip, in order -> the beats edited. A failed edit is logged and leaves the clip; StopRun (the
    budget or the time limit) goes to the caller with the edits already made saved."""
    made = []
    for beat in sorted(edits):
        scene, text = studio.p["scenes"][beat - 1], edits[beat]
        if done(scene, text):
            log(f"[paperwing] beat {beat}: its clip is already this edit")
            continue
        before = scene["videoClipUrl"]
        path = studio.path(before)
        raw = P.data_url_bytes(path)[0] if path.startswith("data:") else open(path, "rb").read()
        seconds = float(scene.get("videoDurationSec") or measure_video_duration(path) or 10)
        log(f"[paperwing] beat {beat}: editing its clip ({seconds:g} s): {edit_prompt(text)}")
        try:
            url, interaction = edit(studio.ai, raw, text, seconds, f"clip edit (beat {beat}, {seconds:g}s)")
        except StopRun:
            raise
        except Exception as e:
            log(f"    failed: {e}; the beat keeps its clip")
            continue
        edits_so_far = list(scene.get("videoEdits") or [])
        clip = studio.media(url, f"video-{scene['id']}-edit{len(edits_so_far) + 1}")
        actual = measure_video_duration(url) or seconds
        if actual < seconds - SHORTER_SEC:
            log(f"    the edited clip is {actual:g} s, {seconds - actual:.2f} s shorter than the one sent")
        studio.update_scene(scene["id"], {
            "videoClipUrl": clip, "videoDurationSec": actual, "videoInteractionId": interaction, "videoTakes": None,
            "videoEdits": edits_so_far + [{"text": text, "from": before, "clip": clip, "fromSec": seconds,
                                           "durationSec": actual}]})
        made.append(beat)
    return made
