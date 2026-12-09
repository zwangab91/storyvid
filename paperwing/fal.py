"""Clips from other video models, through fal.ai's queue: the manifest's "clip_model" (a deviation, off unless set).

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
import time

import requests

from . import pipeline as P
from .genai import GeminiError, Ledger, StopRun  # noqa: F401 (StopRun re-raised by callers)

QUEUE = "https://queue.fal.run"
REST = "https://rest.fal.ai"

# name -> the fal endpoint and how it is asked. "frame": the first-frame field; "seconds": the lengths it takes, and
# "duration" how it is sent (Seedance and Kling take "8", Wan and MiniMax 8); "args": the rest of the request (720p or
# the nearest size the model makes; no generated sound); "sheets": "elements" for Kling's reference images.
MODELS = {
    "seedance-2.5": {"endpoint": "bytedance/seedance-2.5/us/image-to-video", "usd_per_sec": 0.473,
                     "frame": "image_url", "seconds": (4, 30), "duration": str,
                     "args": {"resolution": "720p", "generate_audio": False}},
    "seedance-2.5-flash": {"endpoint": "bytedance/seedance-2.5/flash/image-to-video", "usd_per_sec": 0.3024,
                           "frame": "image_url", "seconds": (4, 30), "duration": str,
                           "args": {"resolution": "720p", "generate_audio": False}},
    "kling-3.0": {"endpoint": "fal-ai/kling-video/v3/pro/image-to-video", "usd_per_sec": 0.112,
                  "frame": "start_image_url", "seconds": (3, 15), "duration": str,
                  "args": {"generate_audio": False}, "sheets": "elements"},
    "wan-3.0": {"endpoint": "alibaba/wan-3.0/image-to-video", "usd_per_sec": 0.10,
                "frame": "start_image_url", "seconds": (2, 30), "duration": int,
                "args": {"resolution": "720p", "aspect_ratio": "16:9", "audio": False}},
    "minimax-h3": {"endpoint": "minimax/h3/image-to-video", "usd_per_sec": 0.06,
                   "frame": "image_url", "seconds": (5, 15), "duration": int,
                   "args": {"resolution": "768P"}},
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
                         character_references: list[dict] | None = None, settle: bool = False) -> dict:
    """pipeline.generate_scene_video's clip, made by `name` (MODELS) through fal; the same answer."""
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
    prompt = P.clip_prompt(motion_prompt, seconds, visual_prompt, narration_text, translation_text, language, active,
                           sheets, settle, label=label, rest="the @Element sheets" if label else "Image 2+")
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
                      "price_source": f"fal list price ${m['usd_per_sec']}/s"})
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
