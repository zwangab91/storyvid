"""Clips and pictures from other models, through fal.ai's queue: the manifest's "clip_model", and an "image_model" of
"fal:<name>" (IMAGE_MODELS, drawn from Paperwing's own picture requests by ImageRouter); both deviations, off unless
set.

Paperwing animates each keyframe with Gemini Omni (pipeline.generate_scene_video). A run whose manifest names a
"clip_model" from MODELS asks that model instead, with the same inputs where the model takes them: the keyframe as the
first frame, Paperwing's clip text (pipeline.clip_prompt, the same words Omni gets), the same length in seconds, and,
for a model that takes reference images beside the first frame (Kling's "elements"), the tagged characters' sheets,
which the text then names as that model does (@Element1, ...). The clip's own sound is not asked for where a model
lets it be turned off: the film's sound is the narration and the music (cinema.py), as with Omni.

fal's queue (https://fal.ai/docs/model-apis/model-endpoints/queue): POST https://queue.fal.run/<endpoint> with the
input as JSON and `Authorization: Key <FAL_KEY>` answers a request_id with its status_url and response_url; the status
reads IN_QUEUE, IN_PROGRESS, then COMPLETED (with `error` when it failed); the response holds video.url, a file that
expires, so it is downloaded at once. Images go up first to fal's storage (POST https://rest.fal.ai/storage/upload/
initiate, then a PUT of the bytes, as fal's own Python client uploads), else as a data: URI in the request.

Spend: each clip is recorded in the run's ledger as `fal:<name>` at the model's list price for the seconds asked
(MODELS' usd_per_sec, from fal's model pages on 2026-12-09), when fal accepts the request; the budget check before it
counts that price. fal does not report a price per request, so the record says `price_source`.
"""
from __future__ import annotations

import base64
import os
import re
import time

import requests

from . import pipeline as P
from .genai import GeminiError, Ledger, StopRun  # noqa: F401 (StopRun re-raised by callers)

QUEUE = "https://queue.fal.run"
REST = "https://rest.fal.ai"

# name -> the fal endpoint and how it is asked. "frame": the first-frame field; "seconds": the lengths it takes, and
# "duration" how it is sent (Seedance and Kling take "8", Wan and MiniMax 8); "args": the rest of the request (720p or
# the nearest size the model makes; no generated sound); "sheets": "elements" for Kling's reference images;
# "max_prompt": the longest text the model takes (Kling 3.0 refuses more than 2,500 characters with a 422, which its
# schema does not say), for which a longer Paperwing text is sent in its compact form (compact_clip_prompt).
MODELS = {
    "seedance-2.5": {"endpoint": "bytedance/seedance-2.5/us/image-to-video", "usd_per_sec": 0.473,
                     "frame": "image_url", "seconds": (4, 30), "duration": str,
                     "args": {"resolution": "720p", "generate_audio": False}},
    "seedance-2.5-flash": {"endpoint": "bytedance/seedance-2.5/flash/image-to-video", "usd_per_sec": 0.3024,
                           "frame": "image_url", "seconds": (4, 30), "duration": str,
                           "args": {"resolution": "720p", "generate_audio": False}},
    "kling-3.0": {"endpoint": "fal-ai/kling-video/v3/pro/image-to-video", "usd_per_sec": 0.112,
                  "frame": "start_image_url", "seconds": (3, 15), "duration": str,
                  "args": {"generate_audio": False}, "sheets": "elements", "max_prompt": 2500},
    "wan-3.0": {"endpoint": "alibaba/wan-3.0/image-to-video", "usd_per_sec": 0.10,
                "frame": "start_image_url", "seconds": (2, 30), "duration": int,
                "args": {"resolution": "720p", "aspect_ratio": "16:9", "audio": False}},
    "minimax-h3": {"endpoint": "minimax/h3/image-to-video", "usd_per_sec": 0.06,
                   "frame": "image_url", "seconds": (5, 15), "duration": int,
                   "args": {"resolution": "768P"}},
}
# Image models a run may draw its sheets and keyframes with (the manifest's "image_model" as "fal:<name>", a deviation,
# off unless set), from fal's schemas and model pages on 2026-12-09. Each gets Paperwing's own picture request
# (pipeline.generate_style_sheet / generate_scene_keyframe): the same text, and the same attached pictures in the same
# order ("Attached Image 1" is the first of image_urls), at 16:9 near 1K. "edit": the endpoint for a request with
# pictures, "t2i" for one without; "max_refs": the most pictures it takes; "args": the rest of the request (prompt
# expansion off where a model has it); "usd" + "usd_per_ref" × pictures: the list price of one picture, which the
# ledger records ("estimate": a token-priced model whose price per picture fal does not publish).
SIZE_16_9 = {"width": 1344, "height": 768}
IMAGE_MODELS = {
    "gpt-image-2.6": {"edit": "openai/gpt-image-2.6/sunburst/edit", "t2i": "openai/gpt-image-2.6/sunburst/text-to-image",
                      "max_refs": 16, "usd": 0.06, "usd_per_ref": 0.008, "estimate": True,
                      "args": {"image_size": SIZE_16_9, "quality": "high", "output_format": "png", "num_images": 1}},
    "mai-image-2.7": {"edit": "microsoft/mai-image-2.7/edit", "t2i": "microsoft/mai-image-2.7/text-to-image",
                      "max_refs": 5, "usd": 0.05, "usd_per_ref": 0.006, "estimate": True,
                      "args": {"image_size": "landscape_16_9", "resolution": "1K", "output_format": "png"}},
    "flux-3.1": {"edit": "blackforestlabs/flux-3.1/edit-image", "t2i": "blackforestlabs/flux-3.1/text-to-image",
                 "max_refs": 10, "usd": 0.03, "usd_per_ref": 0.0,
                 "args": {"aspect_ratio": "16:9", "resolution": "1k", "output_format": "png",
                          "enable_prompt_expansion": False}},
    "seedream-5.5": {"edit": "bytedance/seedream/v5.5/edit", "t2i": "bytedance/seedream/v5.5/text-to-image",
                     "max_refs": 10, "usd": 0.03, "usd_per_ref": 0.012,
                     "args": {"image_size": SIZE_16_9, "output_format": "png", "num_images": 1}},
    "kling-image-4": {"edit": "kling/v4/image-to-image", "t2i": "kling/v4/text-to-image",
                      "max_refs": 10, "usd": 0.063, "usd_per_ref": 0.003,  # its smallest picture is 2K
                      "args": {"aspect_ratio": "16:9", "resolution": "2K", "num_images": 1}},
}
POLL_SECONDS = 5.0
WAIT_SECONDS = 20 * 60  # the longest a clip may take, queue included, before the run gives up on it


class FalError(GeminiError):
    pass


def seconds_for(name: str, duration_sec) -> int:
    """The length a model is asked for: Omni's (pipeline.normalize_omni_duration_sec), within the model's range."""
    lo, hi = MODELS[name]["seconds"]
    return max(lo, min(hi, P.normalize_omni_duration_sec(duration_sec)))


def usd_for(name: str, seconds: int) -> float:
    return round(MODELS[name]["usd_per_sec"] * seconds, 4)


class Fal:
    """fal's queue and storage over plain REST. `key`: FAL_KEY (environment); `session`: a requests.Session (tests
    pass a fake)."""

    def __init__(self, key: str | None = None, session=None, log=print, sleep=time.sleep, clock=time.time):
        self.key = key if key is not None else os.environ.get("FAL_KEY", "")
        self.http = session or requests.Session()
        self.log = log
        self.sleep = sleep
        self.clock = clock

    def _headers(self, json_body: bool = True) -> dict:
        if not self.key:
            raise FalError("FAL_KEY is not set: the fal.ai key (the repository secret FAL_KEY, which the deploy copies "
                           "into Secret Manager as fal-api-key)")
        h = {"Authorization": f"Key {self.key}", "Accept": "application/json"}
        if json_body:
            h["Content-Type"] = "application/json"
        return h

    def _json(self, r, what: str) -> dict:
        if r.status_code >= 400:
            raise FalError(f"fal {what}: HTTP {r.status_code}: {(r.text or '')[:500]}")
        try:
            return r.json()
        except ValueError:
            raise FalError(f"fal {what}: not JSON: {(r.text or '')[:200]}") from None

    def upload(self, data: bytes, mime: str, name: str) -> str:
        """-> a URL fal's models can read the file at: fal's storage, else a data: URI (the models take both)."""
        try:
            init = self._json(self.http.post(f"{REST}/storage/upload/initiate?storage_type=gcs",
                                             json={"file_name": name, "content_type": mime}, headers=self._headers(),
                                             timeout=60), "upload")
            r = self.http.put(init["upload_url"], data=data, headers={"Content-Type": mime}, timeout=300)
            if r.status_code >= 400:
                raise FalError(f"fal upload: HTTP {r.status_code}")
            return init["file_url"]
        except (FalError, KeyError, requests.RequestException) as e:
            self.log(f"    fal upload failed ({e}); sending {name} in the request")
            return f"data:{mime};base64,{base64.b64encode(data).decode()}"

    def submit(self, endpoint: str, args: dict) -> dict:
        return self._json(self.http.post(f"{QUEUE}/{endpoint}", json=args, headers=self._headers(), timeout=120),
                          f"submit to {endpoint}")

    def wait(self, sub: dict, what: str) -> dict:
        """Poll a submitted request until it completes; -> its response (raises FalError if it failed)."""
        start = self.clock()
        while True:
            st = self._json(self.http.get(sub["status_url"], headers=self._headers(False), timeout=60), "status")
            status = st.get("status")
            if status == "COMPLETED":
                if st.get("error"):
                    raise FalError(f"fal: {what} failed: {st.get('error')} ({st.get('error_type') or 'error'})")
                break
            if status not in ("IN_QUEUE", "IN_PROGRESS"):
                raise FalError(f"fal: {what}: unexpected status {status!r}")
            if self.clock() - start > WAIT_SECONDS:
                raise FalError(f"fal: {what} did not finish in {WAIT_SECONDS // 60} minutes (request "
                               f"{sub.get('request_id')}, left running)")
            self.sleep(POLL_SECONDS)
        return self._json(self.http.get(sub["response_url"], headers=self._headers(False), timeout=120), "result")

    def download(self, url: str) -> tuple[bytes, str]:
        r = self.http.get(url, timeout=300)
        if r.status_code >= 400:
            raise FalError(f"fal: downloading the clip: HTTP {r.status_code}")
        return r.content, (r.headers.get("Content-Type") or "video/mp4").split(";")[0]


def _bytes(image: str) -> tuple[bytes, str] | None:
    d = P.resolve_image_to_inline_data(image)
    return (base64.b64decode(d["data"]), d["mimeType"]) if d else None


def request_for(name: str, frame_url: str, prompt: str, seconds: int, sheet_urls: list[str]) -> dict:
    """The input fal's endpoint for `name` is sent."""
    m = MODELS[name]
    args = {"prompt": prompt, m["frame"]: frame_url, "duration": m["duration"](seconds), **m["args"]}
    if sheet_urls and m.get("sheets") == "elements":
        args["elements"] = [{"frontal_image_url": u, "reference_image_urls": [u]} for u in sheet_urls]
    return args


def generate_scene_video(ledger: Ledger, fal: Fal, name: str, keyframe_image: str, motion_prompt: str, duration_sec,
                         style_profile: dict, visual_prompt: str | None = None, narration_text: str | None = None,
                         translation_text: str | None = None, language: str = "en",
                         character_references: list[dict] | None = None, settle: bool = False,
                         heroic: bool = False, native: bool = False) -> dict:
    """pipeline.generate_scene_video's clip, made by `name` (MODELS) through fal; the same answer. `heroic` adds
    pipeline.HEROIC_RULE (play the action big); `native` (a deviation, off by default) sends native_clip_prompt, the
    same beat written the way video models like Seedance are prompted, instead of Paperwing's Omni text."""
    if name not in MODELS:
        raise FalError(f"not a fal clip model: {name} (models: {', '.join(MODELS)})")
    m = MODELS[name]
    kf = _bytes(keyframe_image)
    if not kf:
        raise GeminiError("A valid scene keyframe image is required before rendering AI video.")
    seconds = seconds_for(name, duration_sec)
    active = (character_references or [])[:4]
    sheets, sheet_files = [], []
    if m.get("sheets"):
        for ref in active:
            got = _bytes(ref["image"]) if ref.get("image") else None
            if got:
                sheets.append(ref["name"])
                sheet_files.append(got)
    label = (lambda n: f"@Element{n - 1}") if m.get("sheets") == "elements" else None
    rest = "the @Element sheets" if label else "Image 2+"
    if native:
        prompt = native_clip_prompt(motion_prompt, seconds, visual_prompt, narration_text, translation_text, language,
                                    active, sheets, settle, heroic, label=label)
        full_chars = len(prompt)
    else:
        prompt = P.clip_prompt(motion_prompt, seconds, visual_prompt, narration_text, translation_text, language,
                               active, sheets, settle, label=label, rest=rest, heroic=heroic)
        full_chars = len(prompt)
        if m.get("max_prompt") and full_chars > m["max_prompt"]:
            prompt = compact_clip_prompt(m["max_prompt"], motion_prompt, seconds, visual_prompt, narration_text,
                                         translation_text, language, active, sheets, settle, label=label, rest=rest,
                                         heroic=heroic)
    usd = usd_for(name, seconds)
    ledger.check(usd, f"a {seconds}s {name} clip")
    try:
        frame_url = fal.upload(kf[0], kf[1], "keyframe" + (".png" if kf[1] == "image/png" else ".jpg"))
        sheet_urls = [fal.upload(b, mime, f"sheet-{i}" + (".png" if mime == "image/png" else ".jpg"))
                      for i, (b, mime) in enumerate(sheet_files, 1)]
        sub = fal.submit(m["endpoint"], request_for(name, frame_url, prompt, seconds, sheet_urls))
    except Exception:
        ledger.release()
        raise
    rec = ledger.add(f"fal:{name}", f"video ({seconds}s)", None,
                     {"usd": usd, "seconds": seconds, "endpoint": m["endpoint"], "request_id": sub.get("request_id"),
                      "price_source": f"fal list price ${m['usd_per_sec']}/s",
                      **({"prompt": f"compact: {len(prompt)} of Paperwing's {full_chars} characters"}
                         if len(prompt) < full_chars else {"prompt": "native"} if native else {})})
    try:
        res = fal.wait(sub, f"the {seconds}s {name} clip")
        video = (res.get("video") or {}).get("url")
        if not video:
            raise FalError(f"fal: the {name} clip came back without a video")
        raw, mime = fal.download(video)
    except FalError as e:  # fal does not say whether a failed request is charged: the record keeps its price
        ledger.note(rec, {"failed": str(e)[:300]})
        raise
    return {"videoDataUrl": f"data:{mime};base64,{base64.b64encode(raw).decode()}", "mimeType": mime,
            "interactionId": f"fal:{sub.get('request_id')}", "durationSec": seconds, "prompt": prompt}


def compact_clip_prompt(limit: int, motion_prompt: str, dur: int, visual_prompt: str | None = None,
                        narration_text: str | None = None, translation_text: str | None = None, language: str = "en",
                        active: list[dict] | None = None, sheets: list[str] | None = None, settle: bool = False,
                        label=None, rest: str = "Image 2+", heroic: bool = False) -> str:
    """Paperwing's clip text (pipeline.clip_prompt) in at most `limit` characters, for a model that takes no more: the
    same parts in the same order, the scene's own words (choreography, characters, story beat) whole and the fixed
    rules said shortly. If that is still too long, the character descriptions are cut to share what is left, then the
    story beat line."""
    label = label or (lambda n: f"Image {n}")
    narr, trans = (narration_text or "").strip(), (translation_text or "").strip()
    context = (trans or narr) if language == "zh" else (narr or trans)
    active = active or []
    head = (f"Animate Image 1 (this exact hand-painted acrylic tissue-paper collage illustration) as ONE continuous "
            f"{dur}-second 2D paper-cutout animation in the handcrafted spirit of classic 2D Eric Carle cut-paper "
            f"animation.")
    roles = ["Image 1 is the exact opening frame: stay inside its painted scene, environment and lighting."]
    roles += [f'{label(n)}: model sheet of "{name}", identity reference only (anatomy, proportions, colors, markings, '
              f"face, attire, silhouette)." for n, name in enumerate(sheets or [], 2)]
    if sheets:
        roles.append(f"Never cut, fade or morph into the blank sheet layout of {rest}.")
    action = f"Action: {motion_prompt}"
    alive = (P.SETTLE_RULE.format(dur=dur) if settle else
             f"Keep the paper subjects and scene genuinely moving for all {dur} seconds (jointed limbs, posture, "
             f"gestures, head turns, expressions, drifting paper layers) from Start -> Middle -> End. No mere pan or "
             f"zoom of a still, no freezing, no snapping back, no loop, no cut.")
    if heroic:
        alive += (" Play it BIG, as a myth: clear wind-ups, full-body commitment and weighty follow-through; mighty "
                  "characters move with the power of their legend and the world visibly answers; never small or timid.")
    identity = ("Through every move and turn keep each subject's exact species, anatomy, proportions, face, colors, "
                "markings, attire and props; never morph, never 3D CGI, never add text, captions or watermarks.")

    def build(descs: list[str], beat: str) -> str:
        if active:
            specs = "\n".join(["Characters (lock every detail):"] + [f"- {r['name']}: {d}" for r, d in zip(active, descs)])
        elif visual_prompt:
            specs = f"Scene (keep Frame 0's designs): {visual_prompt}"
        else:
            specs = ""
        beat_line = (f'Story beat, acted purely visually (no speech, narration or on-screen text): "{beat}"' if beat
                     else "Purely visual: no speech, narration or on-screen text.")
        return "\n".join(x for x in [head, " ".join(roles), specs, beat_line, action, alive, identity] if x)

    descs = [(r.get("description") or "").strip() or "match Image 1." for r in active]
    text = build(descs, context)
    if len(text) > limit and descs:  # share what is left among the character descriptions
        room = max(40, (sum(map(len, descs)) - (len(text) - limit)) // len(descs))
        descs = [d if len(d) <= room else d[:room - 1].rstrip() + "…" for d in descs]
        text = build(descs, context)
    if len(text) > limit and context:
        keep = max(0, len(context) - (len(text) - limit) - 1)
        text = build(descs, context[:keep].rstrip() + "…" if keep else "")
    return text[:limit]


PHASES = re.compile(r"\b(Start|Middle|End)\s*:\s*", re.I)


def phases(motion_prompt: str) -> list[str] | None:
    """Paperwing's choreography "Start: ... Middle: ... End: ..." -> its three parts, or None if it is not in that
    form."""
    parts = PHASES.split(motion_prompt or "")
    got = {parts[i].lower(): parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}
    return [got[k] for k in ("start", "middle", "end")] if all(got.get(k) for k in ("start", "middle", "end")) else None


def native_clip_prompt(motion_prompt: str, dur: int, visual_prompt: str | None = None,
                       narration_text: str | None = None, translation_text: str | None = None, language: str = "en",
                       active: list[dict] | None = None, sheets: list[str] | None = None, settle: bool = False,
                       heroic: bool = False, label=None) -> str:
    """The beat's clip asked for in the way image-to-video models such as Seedance 2.5 are prompted (fal's and
    Runware's Seedance 2.5 guides, Dec 2026), not in Paperwing's Omni text: what to make first, the camera as a plain
    clause (a locked-off shot unless the choreography moves it), the characters, the story moment, the choreography
    as a timeline in seconds ("0-2 seconds: ...", from Paperwing's Start / Middle / End), what stays the same, and
    the "No ..." constraints at the end. The same inputs as Paperwing's text: the motion and visual prompts, the
    narration (its translation for a Chinese film), the tagged characters' descriptions, and the sheets' names when
    the model takes them (`label`, as fal.MODELS' "sheets")."""
    narr, trans = (narration_text or "").strip(), (translation_text or "").strip()
    context = (trans or narr) if language == "zh" else (narr or trans)
    active = active or []
    names = [r["name"] for r in active]
    who = ", ".join(names) if names else "the characters"
    moves_camera = "camera" in (motion_prompt or "").lower()
    lines = [f"Use the first frame as the exact opening frame of one continuous {dur}-second shot and animate "
             f"forward from it: a hand-painted acrylic tissue-paper collage in flat 2D cut-paper animation, every "
             f"shape staying flat paper with crisp scissor-cut edges."]
    lines.append("Camera: follow the camera move the timeline names; otherwise hold the first frame's framing."
                 if moves_camera else
                 f"Camera: static, locked-off shot holding the first frame's framing. The camera does not move at all; "
                 f"all motion is {who} and the paper scenery. Keep {who} fully in frame.")
    if sheets:
        tag = label or (lambda n: f"Image {n}")
        lines.append("References: " + "; ".join(f"{tag(n)} is {name}'s model sheet, for identity only (never shown)"
                                                for n, name in enumerate(sheets, 2)) + ".")
    if active:
        lines += [f"{r['name']}: {(r.get('description') or '').strip() or 'as in the first frame'}" for r in active]
    elif visual_prompt:
        lines.append(f"Scene: {visual_prompt}")
    if context:
        lines.append(f'Story moment, told only in pictures: "{context}"')
    got = phases(motion_prompt)
    if got:
        a = max(1, round(dur * 0.25))
        b = max(a + 1, round(dur * (2 / 3 if settle else 0.75)))
        end = got[2] + (f" Then hold that final pose alive (breathing, blinking, hair and paper layers drifting) "
                        f"until {dur} seconds." if settle else "")
        lines += ["Timeline:", f"0-{a} seconds: {got[0]}", f"{a}-{b} seconds: {got[1]}", f"{b}-{dur} seconds: {end}"]
    else:
        lines.append(f"Action: {motion_prompt}" + (" Finish it by two thirds of the shot, then hold the final pose "
                                                    "alive." if settle else ""))
    if heroic:
        verb = "moves" if len(names) == 1 else "move"
        lines.append(f"Performance: a myth told as a picture book, played big. Each action has a clear wind-up, a "
                     f"full-body commitment (torso, shoulders, arms, head, hair and clothing all move) and a weighty "
                     f"follow-through; {who} {verb} with the scale and power of their legend, and the world visibly "
                     f"answers each action (water surging, wind whipping, dust and paper scraps flying).")
    lines.append(f"Continuity: keep {who} exactly as in the first frame throughout: the same face, hair, build, "
                 f"clothing, colours and accessories, each on the same side of the body, and every held prop in the "
                 f"same hand unless the timeline passes it.")
    lines.append(("No cuts, no zoom, no close-ups, " if not moves_camera else "No cuts, ")
                 + "no duplicated characters, no morphing, no 3D look, no text, subtitles or watermarks, no speech."
                 + (" No small, timid or frozen acting." if heroic else ""))
    return "\n".join(lines)


def image_usd(name: str, refs: int) -> float:
    m = IMAGE_MODELS[name]
    return round(m["usd"] + m["usd_per_ref"] * min(refs, m["max_refs"]), 4)


def image_request(name: str, prompt: str, ref_urls: list[str]) -> tuple[str, dict]:
    """-> (endpoint, input) of the picture `name` (IMAGE_MODELS) is asked for."""
    m = IMAGE_MODELS[name]
    args = {"prompt": prompt, **m["args"]}
    if ref_urls:
        args["image_urls"] = ref_urls[:m["max_refs"]]
        return m["edit"], args
    return m["t2i"], args


def draw_image(ledger: Ledger, fal: Fal, name: str, parts: list[dict], purpose: str) -> dict:
    """Paperwing's picture request (a Gemini `parts` list: the attached pictures, then the text) drawn by `name`
    through fal; -> the answer as Gemini gives it (one inline picture), so pipeline reads it as its own."""
    if name not in IMAGE_MODELS:
        raise FalError(f"not a fal image model: {name} (models: {', '.join(IMAGE_MODELS)})")
    m = IMAGE_MODELS[name]
    refs = [(base64.b64decode(p["inlineData"]["data"]), p["inlineData"].get("mimeType") or "image/png")
            for p in parts if p.get("inlineData")][:m["max_refs"]]
    prompt = "\n".join(p["text"] for p in parts if p.get("text"))
    usd = image_usd(name, len(refs))
    ledger.check(usd, f"{purpose} ({name})")
    try:
        urls = [fal.upload(b, mime, f"reference-{i}" + (".png" if mime == "image/png" else ".jpg"))
                for i, (b, mime) in enumerate(refs, 1)]
        endpoint, args = image_request(name, prompt, urls)
        sub = fal.submit(endpoint, args)
    except Exception:
        ledger.release()
        raise
    rec = ledger.add(f"fal:{name}", purpose, None,
                     {"usd": usd, "endpoint": endpoint, "request_id": sub.get("request_id"), "references": len(refs),
                      "price_source": (f"estimated from fal's token prices" if m.get("estimate") else
                                       f"fal list price ${m['usd']} + ${m['usd_per_ref']} a reference")})
    try:
        res = fal.wait(sub, f"the {name} picture for {purpose}")
        url = ((res.get("images") or [{}])[0] or {}).get("url")
        if not url:
            raise FalError(f"fal: {name} returned no picture for {purpose}")
        raw, mime = fal.download(url)
    except FalError as e:  # fal does not say whether a failed request is charged: the record keeps its price
        ledger.note(rec, {"failed": str(e)[:300]})
        raise
    if not mime.startswith("image/"):
        mime = "image/png" if raw[:4] == b"\x89PNG" else "image/jpeg"
    return {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": mime,
                                                                  "data": base64.b64encode(raw).decode()}}]}}]}


class ImageRouter:
    """The Gemini client as pipeline's picture functions see it when a run draws with a fal model: generate_content
    for the model "fal:<name>" draws through fal (draw_image); every other call (the reference-mode decision, ...) goes
    to Gemini unchanged. pipeline._api asks again on "v1" after an error that mentions "not found": that second ask is
    not sent to fal again (it was a fal answer, not a Gemini API version); it raises the first error."""

    def __init__(self, ai, fal: Fal):
        self.ai = ai
        self.fal = fal
        self._failed: dict[str, Exception] = {}

    def __getattr__(self, k):
        return getattr(self.ai, k)

    def generate_content(self, model: str, contents, config: dict | None = None, api_version: str = "v1beta",
                         purpose: str = "") -> dict:
        if not model.startswith("fal:"):
            return self.ai.generate_content(model, contents, config, api_version, purpose)
        if api_version != "v1beta" and purpose in self._failed:
            raise self._failed.pop(purpose)
        parts = contents.get("parts") if isinstance(contents, dict) else contents
        try:
            out = draw_image(self.ai.ledger, self.fal, model[4:], parts or [], purpose)
        except FalError as e:
            self._failed[purpose] = e
            raise
        self._failed.pop(purpose, None)
        return out
