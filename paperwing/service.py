"""The studio's Gemini service: Paperwing's /api/pipeline/* for the site's pages, on Cloud Run (service paperwing-api).

Paperwing's screens call /api/pipeline/<step> for every Generate button (a storyboard, a cast list, a beat split, a
character sheet, a keyframe, a clip, a voice, a One-Take session, a mood cue). On the site those calls come here, with
a ticket (paperwing/ticket.py) the site's API gives a signed-in editor for one film. Each one:

1. takes the request exactly as Paperwing's server.ts does (the same defaults and checks, the same messages), and
   calls the port's function for it (paperwing/pipeline.py), which sends Gemini what Paperwing sends;
2. is counted against the film's fix budget first (paperwing/fixes.py: refused if its estimate does not fit, then
   settled at its real price);
3. answers as Paperwing does, except that each picture, clip or sound is saved in the bucket as the film's file
   (<area>/<film>/media/studio-<kind>-<hash>.<ext>, never overwritten) and comes back as a signed link to it, not as
   a data URL. When the page saves the change, the site takes the link back to that file (paperwing_ui.refs_back
   reads the file's name in the project from its metadata) and the draft holds it like any run's file.

Pictures a request names (a keyframe, a character sheet) come as signed links to the bucket's files, which are read
here with the service's own account, or as Paperwing's pilot art (its link in this repository: read from
paperwing/pilot_assets/ as Paperwing reads src/assets/images/); anything else is refused. No judge, no retries: one
press is one request, as in Paperwing.

Runs as `python -m paperwing.service` in the job's image (cloudrun/Dockerfile), with GEMINI_API_KEY from Secret
Manager. It has no Cloud Run invoker check (the browser calls it directly, and a CORS preflight carries no credentials):
the ticket is the check. Locally: PAPERWING_GCS_TOKEN, GEMINI_API_KEY and `python -m paperwing.service --port 8080`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import posixpath
import re
import sys
import time
import traceback
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import fixes, ticket
from . import gcs as G
from . import pipeline as P
from .estimate import CLIP_USD_PER_SEC, CUE_USD, DUB_CHAPTER_USD, IMAGE_USD, storyboard_usd
from .genai import Client, GeminiError, Ledger, StopRun
from .store import MEDIA_CACHE, content_object

ORIGINS = ("https://paperwing-studio.vercel.app", "http://127.0.0.1:8765", "http://localhost:8765",
           "http://localhost:5173", "http://localhost:4173")
MAX_BODY = 30 * 1024 * 1024  # Cloud Run takes at most 32 MiB in a request
MAX_IMAGE = 25 * 1024 * 1024
RAW_PILOT = re.compile(r"^https://raw\.githubusercontent\.com/[^/]+/[^/]+/[^/]+/paperwing/pilot_assets/"
                       r"([A-Za-z0-9._-]+)$")
PILOT_ART = "/src/assets/images/"
EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "audio/wav": ".wav", "audio/x-wav": ".wav",
       "audio/mpeg": ".mp3", "audio/mp3": ".mp3", "video/mp4": ".mp4"}  # as Studio.media names them
TONES = ("moonlit-indigo", "warm-dusk")
MOODS = ("somber-tense", "joyful-finale", "heroic-warm")
STEPS = ("storyboard", "split-beat", "extract-cast", "style-sheet", "keyframe", "animate", "narration",
         "narration-session", "music")
WHAT = {"storyboard": "storyboard", "split-beat": "beat split", "extract-cast": "cast list",
        "style-sheet": "character sheet", "keyframe": "keyframe", "animate": "clip", "narration": "voice",
        "narration-session": "One-Take session", "music": "mood cue"}


class Refused(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


# ---------------------------------------------------------------------------------------------- as server.ts reads
def js_str(v, default: str = "") -> str:
    """String(v || default)."""
    if v is None or v is False or v == "" or (isinstance(v, (int, float)) and not isinstance(v, bool) and v == 0):
        return default
    if v is True:
        return "true"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return v if isinstance(v, str) else json.dumps(v) if isinstance(v, (dict, list)) else str(v)


def tone(v) -> str:
    return v if v in TONES else "daylight-paper"


def mood_or_none(v):
    return v if v in MOODS else None


def lang(v) -> str:
    return "zh" if v == "zh" else "en"


def text_or_none(v):
    return v if isinstance(v, str) else None


def is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def story_beats_asked(raw, source_text: str, language: str) -> int | None:
    """The storyboard step's "beats" (the site's Film length, overrides/StoryboardLength.tsx; a deviation,
    docs/ARCHITECTURE.md): absent, null or "paperwing" asks for Paperwing's 5 to 8 (its own request); "story" for as
    many as the story text needs (pipeline.story_beats); a whole number from 5 to 60 for that many."""
    if raw is None or raw == "" or raw == "paperwing":
        return None
    if raw == "story":
        return P.story_beats(source_text, language)
    if isinstance(raw, int) and not isinstance(raw, bool) and P.BEATS_RANGE[0] <= raw <= P.BEATS_RANGE[1]:
        return raw
    raise Refused(400, f'beats is "story", "paperwing" or a whole number from {P.BEATS_RANGE[0]} to '
                       f'{P.BEATS_RANGE[1]}.')


class Service:
    """The requests, apart from HTTP (tests call `handle`)."""

    def __init__(self, bucket, cfg: dict, keys: ticket.PublicKeys | None = None, api_key: str | None = None,
                 client=None, log=print):
        self.b = bucket
        self.cfg = cfg
        self.issuer = cfg["serviceAccount"]  # the storage account signs the site's tickets
        self.keys = keys or ticket.PublicKeys(self.issuer)
        self.api_key = os.environ.get("GEMINI_API_KEY", "") if api_key is None else api_key
        self.client = client or (lambda ledger: Client(api_key=self.api_key, ledger=ledger, log=self._quiet))
        self.log = log

    @staticmethod
    def _quiet(*_a, **_k):
        pass

    # ---- pictures in
    def image(self, v):
        """A picture a request names, as the port's pipeline reads it: a data URL, or Paperwing's pilot art path.
        Not a string: None (as server.ts's `typeof ... === 'string'`)."""
        if not isinstance(v, str) or not v:
            return None
        if v.startswith("data:"):
            return v
        if v.startswith(PILOT_ART):
            name = v.split("?")[0][len(PILOT_ART):]
            if re.fullmatch(r"[A-Za-z0-9._-]+", name) and P.local_asset(PILOT_ART + name):
                return PILOT_ART + name
            raise Refused(400, "That picture is not one of Paperwing's pilot pictures.")
        u = urllib.parse.urlsplit(v)
        m = RAW_PILOT.match(f"{u.scheme}://{u.netloc}{u.path}")
        if m:
            return self.image(PILOT_ART + m.group(1))
        if u.scheme == "https" and u.netloc == "storage.googleapis.com" and u.path.startswith(f"/{self.b.name}/"):
            obj = urllib.parse.unquote(u.path[len(self.b.name) + 2:])
            if not obj or ".." in obj.split("/"):
                raise Refused(400, "That picture is not one of the studio's files.")
            try:
                raw = self.b.read(obj)
            except G.NotFound:
                raise Refused(400, f"{obj} is not in the bucket any more; reload the page.")
            if len(raw) > MAX_IMAGE:
                raise Refused(400, f"{obj} is too large to send.")
            ext = posixpath.splitext(obj)[1].lower()
            mime = {".png": "image/png", ".webp": "image/webp"}.get(ext, "image/jpeg")  # pipeline._file_inline
            return f"data:{mime};base64,{P.b64(raw)}"
        raise Refused(400, "That picture is not one of the studio's files (a link to the film's files or to "
                           "Paperwing's pilot pictures).")

    def refs(self, v) -> list | None:
        if not isinstance(v, list):
            return None
        out = []
        for c in v:
            c = c if isinstance(c, dict) else {}
            out.append({"id": js_str(c.get("id")), "name": js_str(c.get("name")),
                        "description": js_str(c.get("description")), "image": self.image(c.get("image"))})
        return out

    # ---- each step: (what it costs at most, the call), as server.ts reads its body
    def plan(self, step: str, b: dict):
        if step == "storyboard":
            src = b.get("sourceText")
            if not isinstance(src, str) or not src.strip():
                raise Refused(400, "Please provide story text before generating a storyboard.")
            if len(src) > 40_000:
                raise Refused(400, "Story text is too long (maximum 40,000 characters).")
            locked = b.get("lockedCharacters")
            locked = [{"id": js_str(c.get("id")), "name": js_str(c.get("name")),
                       "role": js_str(c.get("role"), "Story character"), "description": js_str(c.get("description"))}
                      for c in (x if isinstance(x, dict) else {} for x in locked)] if isinstance(locked, list) else None
            title = js_str(b.get("title"), "Untitled Story")[:200]
            native = js_str(b.get("nativeTitle") or b.get("title"), "Untitled Story")[:200]
            beats = story_beats_asked(b.get("beats"), src.strip(), lang(b.get("language")))
            return storyboard_usd(beats), lambda ai: P.generate_storyboard(
                ai, title, native, lang(b.get("language")), src.strip(), bool(b.get("useSearchGrounding")),
                preserve_locked_cast=bool(b.get("preserveLockedCast")), locked_characters=locked,
                **({"beats": beats} if beats else {}))
        if step == "split-beat":
            s = b.get("scene")
            if not isinstance(s, dict) or not s.get("narrationText") or not isinstance(s.get("narrationText"), str):
                raise Refused(400, "Beat narration text is required to split a scene.")
            scene = {"title": js_str(s.get("title"), "Scene"), "narrationText": s["narrationText"].strip(),
                     "translationText": js_str(s.get("translationText")), "visualPrompt": js_str(s.get("visualPrompt")),
                     "motionPrompt": js_str(s.get("motionPrompt")), "backgroundTone": tone(s.get("backgroundTone")),
                     "musicMood": s.get("musicMood") if s.get("musicMood") in MOODS[:2] else "heroic-warm",
                     "characterIds": s.get("characterIds") if isinstance(s.get("characterIds"), list) else None}
            chars = b.get("characters") if isinstance(b.get("characters"), list) else None
            parts = b.get("targetParts") if is_number(b.get("targetParts")) else None
            return 0.1, lambda ai: P.split_story_beat(ai, js_str(b.get("storyTitle"), "Storybook"),
                                                      lang(b.get("language")), js_str(b.get("characterBible")),
                                                      scene, chars, parts)
        if step == "extract-cast":
            scenes = b.get("scenes")
            if not isinstance(scenes, list) or not scenes:
                raise Refused(400, "At least one scene is required to extract cast characters.")
            scenes = [{"id": js_str(s.get("id")), "title": js_str(s.get("title")),
                       "narrationText": js_str(s.get("narrationText")), "visualPrompt": js_str(s.get("visualPrompt"))}
                      for s in (x if isinstance(x, dict) else {} for x in scenes)]
            return 0.1, lambda ai: P.extract_story_cast(ai, js_str(b.get("storyTitle"), "Storybook"),
                                                        js_str(b.get("characterBible")), scenes)
        if step == "style-sheet":
            if not b.get("styleProfile"):
                raise Refused(400, "Missing style profile.")
            c = b.get("character")
            char = {"id": js_str(c.get("id"), "character"), "name": js_str(c.get("name"), "Character"),
                    "role": js_str(c.get("role"), "Story character"),
                    "description": js_str(c.get("description"))} if isinstance(c, dict) else None
            anchor = self.image(b.get("styleAnchorImage"))
            return IMAGE_USD + 0.01, lambda ai: P.generate_style_sheet(
                ai, js_str(b.get("title"), "Untitled Story"), b["styleProfile"],
                "high" if b.get("imageQuality") == "high" else "standard", char, anchor)
        if step == "keyframe":
            vp = b.get("visualPrompt")
            if not vp or not isinstance(vp, str):
                raise Refused(400, "Scene visual prompt is required.")
            refs = self.refs(b.get("characterReferences"))
            sheet, prev = self.image(b.get("referenceSheetImage")), self.image(b.get("previousKeyframeImage"))
            mode = b.get("referenceMode") if b.get("referenceMode") in ("style-only", "full") else "auto"
            return IMAGE_USD + 0.02, lambda ai: P.generate_scene_keyframe(
                ai, js_str(b.get("storyTitle"), "Storybook"), js_str(b.get("sceneTitle"), "Scene"), vp,
                tone(b.get("backgroundTone")), b.get("styleProfile"),
                "high" if b.get("imageQuality") == "high" else "standard", use_cast_mode=bool(b.get("useCastMode")),
                character_references=refs, reference_sheet_image=sheet, previous_keyframe_image=prev,
                reference_mode=mode)
        if step == "animate":
            kf = b.get("keyframeImage")
            if not kf or not isinstance(kf, str):
                raise Refused(400, "Generate a scene keyframe before rendering AI video.")
            kf = self.image(kf)
            dur = P.normalize_omni_duration_sec(b["durationSec"] if "durationSec" in b else b.get("duration"))
            refs = self.refs(b.get("characterReferences"))
            return CLIP_USD_PER_SEC * dur + 0.01, lambda ai: P.generate_scene_video(
                ai, kf, js_str(b.get("motionPrompt"), "Expressive 2D paper cutout stop-motion animation."), dur,
                b.get("styleProfile"), visual_prompt=text_or_none(b.get("visualPrompt")),
                narration_text=text_or_none(b.get("narrationText")),
                translation_text=text_or_none(b.get("translationText")), language=lang(b.get("language")),
                character_references=refs)
        if step == "narration":
            text = b.get("text")
            if not isinstance(text, str) or not text.strip():
                raise Refused(400, "Narration text is required.")
            guide = b.get("pronunciationGuide")
            guide = guide.strip() if isinstance(guide, str) and guide.strip() else None
            return 0.03, lambda ai: P.generate_scene_narration(ai, text.strip(), lang(b.get("language")),
                                                               js_str(b.get("voiceName"), "Kore"),
                                                               mood_or_none(b.get("mood")), guide)
        if step == "narration-session":
            scenes = b.get("scenes")
            if not isinstance(scenes, list) or not scenes:
                raise Refused(400, "Provide at least one scene to record a One-Take session.")
            scenes = [{"id": js_str(s.get("id")), "title": js_str(s.get("title")),
                       "narrationText": js_str(s.get("narrationText")), "musicMood": mood_or_none(s.get("musicMood")),
                       "pronunciationNotes": text_or_none(s.get("pronunciationNotes"))}
                      for s in (x if isinstance(x, dict) else {} for x in scenes)]
            guide = b.get("pronunciationGuide")
            guide = guide.strip() if isinstance(guide, str) and guide.strip() else None
            return DUB_CHAPTER_USD * max(1, math.ceil(len(scenes) / 5)), \
                lambda ai: P.generate_one_take_story_narration(ai, scenes, lang(b.get("language")),
                                                               js_str(b.get("voiceName"), "Kore"), guide)
        if step == "music":
            prompt = b.get("musicPrompt")
            if not isinstance(prompt, str) or not prompt.strip():
                raise Refused(400, "Music prompt is required.")
            return CUE_USD, lambda ai: P.generate_acoustic_music(ai, prompt.strip(), mood_or_none(b.get("mood")))
        raise Refused(404, "no such step")

    # ---- files out
    def keep(self, area: str, film: str, url, kind: str):
        """A data URL the step made -> a signed link to it, saved as one of the film's files."""
        if not isinstance(url, str) or not url.startswith("data:"):
            return url
        raw, mime = P.data_url_bytes(url)
        sha = hashlib.sha256(raw).hexdigest()
        rel = f"media/studio-{kind}-{sha[:12]}{EXT.get(mime.lower(), '.bin')}"
        name = content_object(f"{area}/{film}", rel, sha)
        try:
            self.b.upload(name, raw, create_only=True, cache_control=MEDIA_CACHE,
                          metadata={"rel": rel, "sha256": sha, "bytes": len(raw), "by": "studio"})
        except G.PreconditionFailed:  # the same file was made before (its name holds its hash)
            pass
        return self.b.signed_url(name)

    def answer(self, step: str, res: dict, area: str, film: str) -> dict:
        """Paperwing's answer for the step: the port's extra `prompt` dropped, files as links."""
        res = {k: v for k, v in res.items() if k != "prompt"}
        kind = {"style-sheet": "sheet", "keyframe": "keyframe", "animate": "clip", "narration": "voice",
                "music": "cue"}.get(step)
        if kind:
            for k in ("imageDataUrl", "videoDataUrl", "audioDataUrl"):
                if k in res:
                    res[k] = self.keep(area, film, res[k], kind)
        if step == "narration-session":
            res["masterTracks"] = [{**t, "audioDataUrl": self.keep(area, film, t.get("audioDataUrl"), "take")}
                                   for t in res.get("masterTracks") or []]
            res["segments"] = [{**s, "audioDataUrl": self.keep(area, film, s.get("audioDataUrl"), "voice")}
                               for s in res.get("segments") or []]
        return res

    # ---- one request
    def handle(self, step: str, body, claims: dict) -> tuple[int, dict]:
        area, film = claims["area"], claims["film"]
        if not isinstance(body, dict):
            body = {}
        try:
            usd, call = self.plan(step, body)
        except Refused as e:
            return e.status, {"error": e.message}
        what = WHAT[step]
        request = uuid.uuid4().hex[:12]
        try:
            room = fixes.reserve(self.b, area, film, request, usd, what)
        except fixes.OverBudget as e:
            return 402, {"error": str(e)}
        ledger = Ledger(None, budget_usd=room)
        started = time.time()
        status, out = 200, None
        try:
            res = call(self.client(ledger))
            out = self.answer(step, res, area, film)
        except StopRun as e:
            status, out = 402, {"error": f"This {what} would pass the film's fix budget: {e}"}
        except Refused as e:
            status, out = e.status, {"error": e.message}
        except Exception as e:  # Gemini's errors, as server.ts reports them
            f = P.format_gemini_error(e)
            status, out = f["status"], {"error": f["message"]}
            if not isinstance(e, GeminiError):
                self.log(json.dumps({"severity": "ERROR", "message": traceback.format_exc()[-2000:]}))
        finally:
            try:
                fixes.settle(self.b, area, film, request, ledger.records, what)
            except Exception as e:  # the spend stays counted at its estimate (fixes.py)
                self.log(json.dumps({"severity": "ERROR", "message": f"could not settle {request}: {e}"}))
        self.log(json.dumps({"severity": "INFO" if status == 200 else "WARNING", "film": f"{area}/{film}",
                             "step": step, "request": request, "status": status, "usd": round(sum(
                                 r.get("usd", 0) for r in ledger.records), 4), "seconds": round(time.time() - started, 1),
                             "message": f"{what} for {area}/{film}: {status}"}))
        return status, out

    def check(self, header: str | None) -> dict:
        if not header or not header.startswith("Bearer "):
            raise Refused(401, "Sign in with the studio password to make anything (no ticket).")
        try:
            return ticket.verify(header[7:].strip(), self.keys, self.issuer)
        except ticket.TicketError as e:
            raise Refused(401, f"Sign in again: {e}.")


# ---------------------------------------------------------------------------------------------- HTTP
def origins() -> set[str]:
    extra = [o.strip().rstrip("/") for o in os.environ.get("PAPERWING_ORIGINS", "").split(",") if o.strip()]
    return set(ORIGINS) | set(extra)


def make_handler(svc: Service, allowed: set[str]):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "paperwing-api"

        def log_message(self, *_a):  # one JSON line per request is logged by Service.handle
            pass

        def _cors(self):
            origin = self.headers.get("Origin")
            if origin and origin in allowed:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")

        def _send(self, status: int, payload: dict):
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self._cors()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):
            origin = self.headers.get("Origin")
            self.send_response(204 if origin in allowed else 403)
            self._cors()
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "authorization, content-type")
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            path = urllib.parse.urlsplit(self.path).path
            if path in ("/api/health", "/"):
                return self._send(200, {"ok": True, "hasKey": bool(svc.api_key), "service": "paperwing-api"})
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            path = urllib.parse.urlsplit(self.path).path
            step = path[len("/api/pipeline/"):] if path.startswith("/api/pipeline/") else ""
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                self.close_connection = True
                return self._send(413, {"error": "The request is too large."})
            raw = self.rfile.read(n) if n else b""
            if step not in STEPS:
                return self._send(404, {"error": "not found"})
            if self.headers.get("Origin") and self.headers.get("Origin") not in allowed:
                return self._send(403, {"error": "This page may not call the studio's service."})
            try:
                claims = svc.check(self.headers.get("Authorization"))
                body = json.loads(raw.decode("utf-8")) if raw else {}
            except Refused as e:
                return self._send(e.status, {"error": e.message})
            except ValueError:
                return self._send(400, {"error": "The request is not JSON."})
            status, payload = svc.handle(step, body, claims)
            return self._send(status, payload)

    return Handler


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT") or 8080))
    a = ap.parse_args(argv)
    cfg = G.load_config()
    if not cfg:
        sys.exit("paperwing/store.json is missing")
    bucket = G.open_bucket(cfg)
    # Media links are signed by the service's own account (Cloud Run's metadata server gives its tokens; it signs
    # with IAM signBlob on itself, which scripts/setup_cloud_run.sh allows).
    run_sa = (cfg.get("cloudRun") or {}).get("runServiceAccount")
    if run_sa and (os.environ.get("K_SERVICE") or os.environ.get("PAPERWING_SIGN_AS_RUN")):
        bucket.creds.service_account = run_sa
    svc = Service(bucket, cfg)
    server = ThreadingHTTPServer(("0.0.0.0", a.port), make_handler(svc, origins()))
    server.daemon_threads = True
    print(json.dumps({"severity": "INFO", "message": f"paperwing-api listening on :{a.port}"}), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
