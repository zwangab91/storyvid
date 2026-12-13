"""The slice of @google/genai that Paperwing Studio uses, over plain REST, sending the same request bodies.

`ai.models.generateContent({model, contents, config})` in the JavaScript SDK becomes `generate_content(model,
contents, config, api_version)`: contents are normalised the way the SDK does (a string becomes one user turn; an object
with `parts` becomes a user turn), and `config` is split into `generationConfig`, `systemInstruction` and `tools`.
`generateContentStream` is `streamGenerateContent?alt=sse`, and `ai.interactions.create` is `POST /v1beta/interactions`.

Every call is recorded in a spend ledger (`Ledger`), priced from the response's usage metadata where it has one. A paid
call is recorded as soon as Gemini accepts it (an HTTP 200), at an estimated price and flagged `unconfirmed`, and
priced from its usage once its answer is read: a poll, stream or parse that fails after Gemini took the job leaves the
spend in the ledger, so the budget check and the next run see it.

Like Paperwing (whose SDK client is built without `retryOptions`, so @google/genai 3.7.0 never retries), a failed call
is not retried: the error goes to the caller at once. `Client(retries=N)` opts in to retrying 429/5xx answers and
network errors up to N more times (waits of 15, 30, 45 s and 10, 20, 30 s) and to polling a video URI until it can be
downloaded; that is a deviation from Paperwing and is off by default, including in the manifest runs in CI.

Both are safe to share between threads (studio.run's `parallel`): the ledger is locked, and its budget check counts
the calls other threads have checked and not yet recorded (`Ledger.check` reserves each call's estimate until it is
recorded or fails), so calls that start together cannot overshoot the budget. A Client that makes its own HTTP session
makes one per thread; a session passed in is shared as it is.
"""
from __future__ import annotations

import base64
import json
import os
import threading
import time

BASE = "https://generativelanguage.googleapis.com"
USER_AGENT = "aistudio-build"  # Paperwing's getAiClient sets this header

# USD per million tokens (input, output) and flat prices, Gemini API standard tier. gemini-4-hydrogen,
# gemini-3.1-flash-lite and gemini-omni-1.2-flash prices are estimates (no public price seen), and their ledger records
# say so (`price_is_estimate`); everything else as storyvid already uses.
PRICES = {
    "gemini-4-hydrogen": {"in": 2.00, "out": 12.00, "estimate": True},
    "gemini-3.1-flash-lite": {"in": 0.10, "out": 0.40, "estimate": True},
    "gemini-3.8-flash-tts": {"in": 0.50, "out": 9.00},
    "gemini-nano-banana-2.1": {"in": 1.50, "out": 7.50, "image_out": 30.00},
    "gemini-3.1-flash-lite-image": {"in": 0.10, "out": 0.40, "image_out": 30.00, "estimate": True},
    "gemini-omni-1.2-flash": {"in": 1.50, "out": 9.00, "video_out": 12.00, "estimate": True},
    "lyria-3-clip-preview": {"flat": 0.04},
}

# rough cost of one call, for the budget check before it starts (and the price of an accepted call until it is read)
UPCOMING = {"gemini-4-hydrogen": 0.08, "gemini-3.1-flash-lite": 0.002, "gemini-3.8-flash-tts": 0.03,
            "gemini-nano-banana-2.1": 0.05, "gemini-3.1-flash-lite-image": 0.045, "lyria-3-clip-preview": 0.04}
VIDEO_TOKENS_PER_SEC = 5792  # Omni bills a clip's video output at this many tokens per second of 720p video


class GeminiError(Exception):
    pass


class StopRun(GeminiError):
    """The run's budget or deadline is reached: stop starting paid calls, keep what is done."""


class Ledger:
    """Spend log: one record per call, kept in <out>/spend.json. Thread-safe: the records are read and written under
    one lock, and `check` counts the calls other threads are about to make (their reservations)."""

    def __init__(self, path: str | None = None, budget_usd: float | None = None, deadline: float | None = None):
        self.path = path
        self.budget = budget_usd
        self.deadline = deadline  # epoch seconds after which no new call starts
        self.on_record = None  # optional callable(record), called after each new record is saved
        self.records: list[dict] = []
        self._lock = threading.RLock()
        self._reserved: dict[int, float] = {}  # thread -> estimate of the call it checked and has not recorded yet
        if path and os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                self.records = json.load(f).get("calls", [])

    @property
    def total(self) -> float:
        with self._lock:
            return round(sum(r.get("usd", 0.0) for r in self.records), 4)

    def in_flight(self) -> float:
        """What the calls other threads have checked and not recorded yet would cost, at their estimates."""
        me = threading.get_ident()
        with self._lock:
            return sum(v for k, v in self._reserved.items() if k != me)

    def check(self, upcoming_usd: float = 0.0, what: str = ""):
        """Raise StopRun if the call about to start is past the deadline or would take the spend past the budget,
        counting the calls other threads have in flight; otherwise reserve its estimate for this thread until the call
        is recorded (`add`) or given up (`release`). With one thread nothing is reserved by another, so the test is
        spent + upcoming > budget, as it always was."""
        with self._lock:
            if self.deadline is not None and time.time() > self.deadline:
                raise StopRun(f"time limit reached before {what or 'the next call'}")
            others = self.in_flight()
            if self.budget is not None and self.total + others + upcoming_usd > self.budget:
                raise StopRun(f"budget ${self.budget:.2f} would be exceeded by {what or 'this call'} "
                              f"(spent ${self.total:.2f}, next about ${upcoming_usd:.2f}"
                              + (f", ${others:.2f} more in flight" if others else "") + ")")
            me = threading.get_ident()
            if upcoming_usd > self._reserved.get(me, 0.0):  # a second check of the same call keeps the larger one
                self._reserved[me] = upcoming_usd

    def release(self):
        """This thread's checked call will not be recorded (it failed, or was never made): drop its reservation."""
        with self._lock:
            self._reserved.pop(threading.get_ident(), None)

    def add(self, model: str, purpose: str, usage: dict | None = None, extra: dict | None = None):
        usd, tokens = price_of(model, usage or {})
        rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "model": model, "purpose": purpose,
               "usd": round(usd, 5), "tokens": tokens}
        if PRICES.get(model, {}).get("estimate"):
            rec["price_is_estimate"] = True
        if extra:
            rec.update(extra)
        with self._lock:
            self.records.append(rec)
            self._reserved.pop(threading.get_ident(), None)  # the call is counted in the records now
            self.save()
        if self.on_record:  # outside the lock: the callback may take the studio's lock
            self.on_record(rec)
        return rec

    def accepted(self, model: str, purpose: str, usd: float, extra: dict | None = None) -> dict:
        """A paid call Gemini has accepted whose answer is not read yet: recorded at once at an estimated price and
        flagged `unconfirmed`, so a failure while reading it still leaves the spend in the ledger. `settle` prices
        it."""
        return self.add(model, purpose, None, {"usd": round(usd, 5), "unconfirmed": True, **(extra or {})})

    def settle(self, rec: dict, usage: dict | None, extra: dict | None = None) -> dict:
        """The answer of an accepted call was read: price the record from its usage, as `add` does, and confirm it."""
        usd, tokens = price_of(rec["model"], usage or {})
        with self._lock:
            rec.update({"usd": round(usd, 5), "tokens": tokens, **(extra or {})})
            rec.pop("unconfirmed", None)
            self.save()
        return rec

    def note(self, rec: dict, extra: dict) -> dict:
        """Add fields to a record already saved (an interaction's id), and save."""
        with self._lock:
            rec.update(extra)
            self.save()
        return rec

    def save(self):
        """Write spend.json whole: to a temporary file first, then moved over the old one, so a run killed mid-write
        (or a record that cannot be written) never leaves a torn ledger that the next run would read as no spend."""
        if not self.path:
            return
        with self._lock:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            by_model: dict[str, float] = {}
            for r in self.records:
                by_model[r["model"]] = round(by_model.get(r["model"], 0.0) + r.get("usd", 0.0), 4)
            tmp = f"{self.path}.tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump({"total_usd": self.total, "by_model": by_model, "calls": self.records}, f, indent=1)
                os.replace(tmp, self.path)
            finally:
                if os.path.exists(tmp):
                    os.remove(tmp)


def price_of(model: str, usage: dict) -> tuple[float, dict]:
    """-> (usd, token counts) from generateContent usageMetadata or Interactions usage."""
    p = PRICES.get(model, {"in": 2.0, "out": 12.0, "estimate": True})
    if "flat" in p:
        return p["flat"], {}
    if "total_input_tokens" in usage or "output_tokens_by_modality" in usage:  # Interactions API
        vid = sum(x.get("tokens", 0) for x in usage.get("output_tokens_by_modality", []) if x.get("modality") == "video")
        tin = usage.get("total_input_tokens", 0)
        tout = usage.get("total_output_tokens", 0) - vid + usage.get("total_thought_tokens", 0)
        usd = (tin * p.get("in", 0) + vid * p.get("video_out", 0) + max(0, tout) * p.get("out", 0)) / 1e6
        return usd, {"in": tin, "video_out": vid, "other_out": max(0, tout)}
    tin = usage.get("promptTokenCount", 0)
    img = 0
    for d in usage.get("candidatesTokensDetails", []) or []:
        if d.get("modality") == "IMAGE":
            img += d.get("tokenCount", 0)
    tout = usage.get("candidatesTokenCount", 0) - img + usage.get("thoughtsTokenCount", 0)
    usd = (tin * p.get("in", 0) + img * p.get("image_out", 0) + max(0, tout) * p.get("out", 0)) / 1e6
    return usd, {"in": tin, "image_out": img, "other_out": max(0, tout)}


# --------------------------------------------------------------------------- request shaping (as the JS SDK does)

def to_contents(contents) -> list[dict]:
    if isinstance(contents, str):
        return [{"role": "user", "parts": [{"text": contents}]}]
    if isinstance(contents, dict):  # the SDK passes a single Content through as it is, without adding a role
        return [dict(contents)]
    out = []
    for c in contents:
        if isinstance(c, str):
            out.append({"role": "user", "parts": [{"text": c}]})
        else:
            c = dict(c)
            c.setdefault("role", "user")
            out.append(c)
    return out


GEN_CONFIG_KEYS = ("responseMimeType", "responseSchema", "imageConfig", "thinkingConfig", "responseModalities",
                   "speechConfig", "temperature", "topP", "topK", "maxOutputTokens", "candidateCount", "seed")


def build_body(contents, config: dict | None) -> dict:
    config_given = config is not None
    config = dict(config or {})
    body: dict = {"contents": to_contents(contents)}
    si = config.pop("systemInstruction", None)
    if si:  # the SDK sends a string system instruction as a user-role Content
        body["systemInstruction"] = {"parts": [{"text": si}], "role": "user"} if isinstance(si, str) else si
    tools = config.pop("tools", None)
    if tools:
        body["tools"] = tools
    gen = {k: config.pop(k) for k in GEN_CONFIG_KEYS if k in config}
    if config_given:  # the SDK sends generationConfig (even empty) whenever a config object is passed
        body["generationConfig"] = gen
    return body


def response_text(data: dict) -> str:
    """The SDK's `response.text`: the first candidate's text parts that are not thoughts, joined."""
    cand = (data.get("candidates") or [{}])[0]
    parts = (cand.get("content") or {}).get("parts") or []
    texts = [p["text"] for p in parts if isinstance(p.get("text"), str) and not p.get("thought")]
    return "".join(texts)


def inline_parts(data: dict) -> list[dict]:
    cand = (data.get("candidates") or [{}])[0]
    out = []
    for p in (cand.get("content") or {}).get("parts") or []:
        inline = p.get("inlineData") or p.get("inline_data")
        if inline and inline.get("data"):
            out.append({"data": inline["data"], "mimeType": inline.get("mimeType") or inline.get("mime_type")})
    return out


# --------------------------------------------------------------------------- client

class Client:
    def __init__(self, api_key: str | None = None, ledger: Ledger | None = None, session=None, log=print,
                 retries: int = 0):
        self.api_key = api_key if api_key is not None else os.environ.get("GEMINI_API_KEY", "")
        self.ledger = ledger or Ledger()
        self.log = log
        self.retries = max(0, int(retries or 0))  # 0: one attempt per call, as Paperwing makes
        self._local = threading.local()
        self._shared = session  # a session passed in (a test's stand-in) serves every thread as it is
        # requests.Session is not documented as thread-safe: one per thread (the others made on first use)
        if session is None:
            self._local.session = self._new_session()

    @staticmethod
    def _new_session():
        import requests
        return requests.Session()

    @property
    def http(self):
        if self._shared is not None:
            return self._shared
        s = getattr(self._local, "session", None)
        if s is None:
            s = self._local.session = self._new_session()
        return s

    @http.setter
    def http(self, session):
        self._shared = session

    def _headers(self) -> dict:
        if not self.api_key:
            raise GeminiError("GEMINI_API_KEY is not configured. Please attach your Gemini API key in Settings > Secrets.")
        return {"x-goog-api-key": self.api_key, "Content-Type": "application/json", "User-Agent": USER_AGENT}

    def _post(self, url: str, body: dict, timeout: float = 600, stream: bool = False):
        last = ""
        headers = self._headers()  # no key: fail at once, not as a network error
        attempts = 1 + self.retries
        for k in range(attempts):
            more = k < attempts - 1
            try:
                r = self.http.post(url, headers=headers, json=body, timeout=timeout, stream=stream)
            except Exception as e:  # network trouble: the SDK's fetch would throw
                last = f"network error: {e}"
                if more:  # opt-in retries only (Client(retries=N)); Paperwing has none
                    time.sleep(10 * (k + 1))
                    continue
                break
            if r.status_code == 200:
                return r
            try:
                answer = r.json()  # not `body`: that is the request, sent again on a retry
                if isinstance(answer, list) and answer:  # some refusals come wrapped in a list: [{"error": {...}}]
                    answer = answer[0]
                err = (answer.get("error") if isinstance(answer, dict) else None) or {}
                if not isinstance(err, dict):
                    err = {"message": str(err)}
                msg = f"{r.status_code} {err.get('status', '')}: {err.get('message', '') or r.text[:300]}"
            except ValueError:
                msg = f"{r.status_code}: {r.text[:300]}"
            last = msg
            if r.status_code in (429, 500, 502, 503, 504) and more:
                time.sleep(15 * (k + 1))
                continue
            break
        raise GeminiError(last)

    def generate_content(self, model: str, contents, config: dict | None = None, api_version: str = "v1beta",
                         purpose: str = "") -> dict:
        url = f"{BASE}/{api_version}/models/{model}:generateContent"
        try:
            self.ledger.check(UPCOMING.get(model, 0.05), purpose or model)
            r = self._post(url, build_body(contents, config))
        except BaseException:
            self.ledger.release()  # not accepted: nothing to record, nothing in flight
            raise
        rec = self.ledger.accepted(model, purpose, UPCOMING.get(model, 0.05))
        data = r.json()
        self.ledger.settle(rec, data.get("usageMetadata"))
        return data

    def generate_content_stream(self, model: str, contents, config: dict | None = None, api_version: str = "v1beta",
                                purpose: str = "") -> list[dict]:
        url = f"{BASE}/{api_version}/models/{model}:streamGenerateContent?alt=sse"
        try:
            self.ledger.check(UPCOMING.get(model, 0.05), purpose or model)
            r = self._post(url, build_body(contents, config), stream=True)
        except BaseException:
            self.ledger.release()
            raise
        rec = self.ledger.accepted(model, purpose, UPCOMING.get(model, 0.05))
        chunks, usage = [], None
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if not payload:
                continue
            chunk = json.loads(payload)
            chunks.append(chunk)
            usage = chunk.get("usageMetadata") or usage
        self.ledger.settle(rec, usage)
        return chunks

    def interactions_create(self, body: dict, purpose: str = "", timeout: float = 300) -> dict:
        """POST /v1beta/interactions, then poll it while it is in progress. The clip is recorded as paid the moment the
        POST is accepted, with the interaction's id (and its video URI, when it has one) kept in its ledger record."""
        url = f"{BASE}/v1beta/interactions"
        try:  # generate_scene_video's own check reserved the clip's estimate; this one keeps it
            self.ledger.check(0.0, purpose or "interaction")
            r = self._post(url, body, timeout=max(timeout, 900))
        except BaseException:
            self.ledger.release()
            raise
        rec = self.ledger.accepted(body.get("model", "?"), purpose, interaction_estimate(body))
        data = r.json()
        if data.get("id"):
            self.ledger.note(rec, {"interaction": data["id"]})
        t0 = time.time()
        while data.get("id") and data.get("status") in ("in_progress", "pending", "queued") and not _find_block(data, "video"):
            if time.time() - t0 > 900:
                raise GeminiError("interaction did not finish in time")
            time.sleep(10)
            g = self.http.get(f"{url}/{data['id']}", headers=self._headers(), timeout=120)
            if g.status_code != 200:  # not an answer: the record stays unconfirmed rather than read as a $0 clip
                raise GeminiError(f"Polling interaction {data['id']} failed ({g.status_code}).")
            data = g.json()
        video = output_video(data) or {}
        self.ledger.settle(rec, data.get("usage"), {"video_uri": video["uri"]} if video.get("uri") else None)
        return data

    def fetch(self, uri: str) -> tuple[bytes, str]:
        """extractVideoDataUrl's download of a video URI: one GET, as Paperwing does (polled with retries=N)."""
        tries = 60 if self.retries else 1
        for k in range(tries):
            r = self.http.get(uri, headers={"x-goog-api-key": self.api_key} if self.api_key else None, timeout=300)
            if r.status_code == 200 and r.content:
                return r.content, r.headers.get("content-type", "")
            if k < tries - 1:
                time.sleep(10)
        raise GeminiError(f"Failed to retrieve generated video stream ({r.status_code}).")


def interaction_estimate(body: dict) -> float:
    """An Omni clip request's price before its usage is known: its video output at the list price."""
    secs = "".join(ch for ch in str((body.get("response_format") or {}).get("duration") or "") if ch.isdigit())
    return int(secs or 0) * VIDEO_TOKENS_PER_SEC * PRICES.get(body.get("model"), {}).get("video_out", 0.0) / 1e6


def _find_block(obj, kind: str):
    if isinstance(obj, dict):
        if obj.get("type") == kind and (obj.get("data") or obj.get("uri")):
            return obj
        for v in obj.values():
            hit = _find_block(v, kind)
            if hit:
                return hit
    elif isinstance(obj, list):
        for v in obj:
            hit = _find_block(v, kind)
            if hit:
                return hit
    return None


def output_video(interaction: dict) -> dict | None:
    """The SDK's `interaction.output_video`: the video block of the interaction's outputs."""
    for key in ("output_video", "outputVideo"):
        if isinstance(interaction.get(key), dict):
            return interaction[key]
    return _find_block(interaction.get("outputs") or interaction.get("steps") or interaction, "video")


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()
