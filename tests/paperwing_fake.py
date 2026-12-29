"""A stand-in for the Gemini API, for testing the Paperwing port end to end without spending anything.

It answers the same endpoints with media of the right kinds: PNG images, RIFF WAV speech (tone bursts per sentence
with pauses between them, so silence detection and alignment have something real to work on), MP4 clips from ffmpeg,
an MP3 music cue over SSE, and JSON that follows each request's response schema.
"""
from __future__ import annotations

import base64
import io
import json
import math
import re
import subprocess
import tempfile
import threading
import zlib

import numpy as np

SR = 24000


def _sentences(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"(?<=[.!?。！？])\s*", text) if p.strip()]
    return parts or [text]


def _speech_seconds(sentence: str) -> float:
    cjk = len(re.findall(r"[一-鿿]", sentence))
    words = len(sentence.split()) if not cjk else 0
    return max(0.6, cjk / 4.2 + words / 2.6)


GAP = 0.55
LEAD = 0.12


def speech_wav(text: str) -> bytes:
    chunks = [np.zeros(int(LEAD * SR))]
    for i, s in enumerate(_sentences(text)):
        d = _speech_seconds(s)
        t = np.arange(int(d * SR)) / SR
        env = 0.5 + 0.5 * np.sin(2 * np.pi * 3.0 * t) ** 2
        chunks.append(0.3 * env * np.sin(2 * np.pi * (180 + 20 * (i % 4)) * t))
        chunks.append(np.zeros(int(GAP * SR)))
    pcm = (np.concatenate(chunks) * 32767).astype("<i2")
    from paperwing.pipeline import encode_pcm16_to_wav
    return encode_pcm16_to_wav(pcm, SR)


def scene_timings(texts: list[str]) -> list[tuple[float, float]]:
    """Where speech_wav(" ".join(texts)) puts each scene, when every scene ends with a full stop."""
    t, out = LEAD, []
    for text in texts:
        start = t
        for s in _sentences(text):
            t += _speech_seconds(s) + GAP
        out.append((start, t - GAP))
    return out


def png(w=1376, h=768, seed=0) -> bytes:
    from PIL import Image, ImageDraw
    rng = np.random.default_rng(seed)
    img = Image.new("RGB", (w, h), tuple(int(x) for x in rng.integers(120, 240, 3)))
    d = ImageDraw.Draw(img)
    for _ in range(12):
        x, y = rng.integers(0, w), rng.integers(0, h)
        r = int(rng.integers(30, 160))
        d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(int(c) for c in rng.integers(0, 255, 3)))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def mp4(seconds: int) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".mp4") as f:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size=1280x720:rate=24:d={seconds}",
                        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", f.name], check=True)
        return open(f.name, "rb").read()


def mp3(seconds: int = 30) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".mp3") as f:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=330:d={seconds}:r=48000",
                        "-ac", "2", "-b:a", "128k", f.name], check=True)
        return open(f.name, "rb").read()


class Resp:
    def __init__(self, data=None, status=200, lines=None, content=b"", ctype="application/json"):
        self.status_code, self._data, self._lines = status, data, lines
        self.content, self.headers = content, {"content-type": ctype}
        self.text = json.dumps(data) if data is not None else ""

    def json(self):
        return self._data

    def iter_lines(self, decode_unicode=True):
        yield from self._lines or []


def _gen(parts, usage=None):
    return {"candidates": [{"content": {"parts": parts}}],
            "usageMetadata": usage or {"promptTokenCount": 1000, "candidatesTokenCount": 500}}


class FakeGemini:
    """`fail(model, url, body)`, when given, picks calls to answer with an HTTP error instead (`fail_status`, default
    500), so tests can follow Paperwing's failure paths. Safe to call from several threads. With `seed_by_request`,
    each image is drawn from its request body rather than from how many images came before, so runs that send the same
    requests in another order (studio.run's `parallel`) get the same images."""

    def __init__(self, long_first_beat=True, fail=None, fail_status=500, seed_by_request=False):
        self.calls = []
        self.long_first_beat = long_first_beat
        self.n_img = 0
        self.fail = fail
        self.fail_status = fail_status
        self.seed_by_request = seed_by_request
        self.lock = threading.Lock()

    # -------------------------------------------------------------- endpoints
    def post(self, url, headers=None, json=None, timeout=None, stream=False):
        body = json
        model = re.search(r"models/([^:]+):", url).group(1) if "models/" in url else body.get("model")
        with self.lock:
            self.calls.append((model, url, body))
            n_calls = len(self.calls)
        if self.fail and self.fail(model, url, body):
            return Resp({"error": {"code": self.fail_status, "status": "INTERNAL", "message": f"fake failure ({model})"}},
                        status=self.fail_status)
        if url.endswith("/interactions"):
            # an edit of a clip gives no length: it comes back as long as the clip sent (here, always 8 s)
            dur = int((body["response_format"].get("duration") or "8s").rstrip("s"))
            data = base64.b64encode(mp4(dur)).decode()
            return Resp({"id": f"int-{n_calls}", "status": "completed",
                         "outputs": [{"type": "video", "mime_type": "video/mp4", "data": data}],
                         "usage": {"total_input_tokens": 3000, "total_output_tokens": dur * 5792,
                                   "output_tokens_by_modality": [{"modality": "video", "tokens": dur * 5792}]}})
        if "streamGenerateContent" in url:
            b = base64.b64encode(mp3()).decode()
            chunk = _gen([{"inlineData": {"mimeType": "audio/mpeg", "data": b}}])
            return Resp(lines=["data: " + __import__("json").dumps(chunk)])
        if "tts" in model:
            text = body["contents"][0]["parts"][0]["text"]
            wav = base64.b64encode(speech_wav(text)).decode()
            return Resp(_gen([{"inlineData": {"mimeType": "audio/wav", "data": wav}}]))
        if "image" in model or "banana" in model:
            with self.lock:
                self.n_img += 1
                seed = self.n_img
            if self.seed_by_request:
                seed = zlib.crc32(__import__("json").dumps(body, sort_keys=True).encode())
            b = base64.b64encode(png(seed=seed)).decode()
            return Resp(_gen([{"inlineData": {"mimeType": "image/png", "data": b}}],
                             {"promptTokenCount": 2000, "candidatesTokenCount": 1290,
                              "candidatesTokensDetails": [{"modality": "IMAGE", "tokenCount": 1290}]}))
        if any("googleSearch" in t for t in body.get("tools") or []):  # storyboard's search-grounding research call
            r = _gen([{"text": "Hares are brown; tortoises have domed shells."}])
            r["candidates"][0]["groundingMetadata"] = {"groundingChunks": [{"web": {"uri": "https://example.org/aesop",
                                                                                     "title": "Aesop"}}]}
            return Resp(r)
        schema = (body.get("generationConfig") or {}).get("responseSchema") or {}
        props = schema.get("properties", {})
        text = "".join(p.get("text", "") for c in body["contents"] for p in c["parts"])
        if "scenes" in props:
            return Resp(_gen([{"text": __import__("json").dumps(self.storyboard(text))}]))
        if "beats" in props:
            n = int(re.search(r"into exactly (\d+)", text).group(1))
            narr = re.search(r"Original Narration \([^)]*\): (.*)", text).group(1)
            sents = _sentences(narr)
            per = max(1, math.ceil(len(sents) / n))
            groups = [" ".join(sents[i:i + per]) for i in range(0, len(sents), per)][:n]
            while len(groups) < n:
                groups.append(groups[-1])
            beats = [{"title": f"Part {i + 1}", "narrationText": g, "translationText": "译文", "visualPrompt": "v",
                      "motionPrompt": "m", "backgroundTone": "daylight-paper", "musicMood": "heroic-warm",
                      "characterIds": ["hare"], "referenceMode": "full", "durationSec": 8} for i, g in enumerate(groups)]
            return Resp(_gen([{"text": __import__("json").dumps({"beats": beats})}]))
        if "segments" in props:
            items = re.findall(r'\d+\. \[sceneId="([^"]+)"\]: (.*)', text)
            times = scene_timings([t for _, t in items])
            segs = [{"sceneId": sid, "startSec": round(a, 2), "endSec": round(b, 2)} for (sid, _), (a, b) in zip(items, times)]
            return Resp(_gen([{"text": __import__("json").dumps({"segments": segs})}]))
        if "useCharacterReference" in props:
            return Resp(_gen([{"text": '{"useCharacterReference": true}'}]))
        if "keepA" in props:  # its pair judge (review.compare)
            return Resp(_gen([{"text": __import__("json").dumps(self.judge_pair(body))}]))
        if "opensOnKeyframe" in props:  # the automatic review's clip judge (paperwing/review.py)
            return Resp(_gen([{"text": __import__("json").dumps(self.judge_clip(body))}]))
        if "readings" in props:  # its narration check
            return Resp(_gen([{"text": __import__("json").dumps(self.judge_voice(body))}]))
        if "storyScores" in props:  # its story judge
            return Resp(_gen([{"text": __import__("json").dumps(self.judge_story(body))}]))
        if "scores" in props:  # its whole-film judge
            return Resp(_gen([{"text": __import__("json").dumps(self.judge_film(body))}]))
        raise AssertionError(f"unexpected call {url}")

    # -------------------------------------------------------------- the automatic review's judge (tests replace these)
    def judge_clip(self, body) -> dict:
        return {"opensOnKeyframe": True, "issues": [], "props": "", "motion": 4, "summary": "fine"}

    def judge_pair(self, body) -> dict:
        return {"clipA": "", "clipB": "", "decisive": "", "keepA": True, "keepB": True, "verdict": "the same"}

    def judge_voice(self, body) -> dict:
        return {"readings": [], "score": 5, "delivery": "warm"}

    def judge_story(self, body) -> dict:
        return {"storyScores": [{"dimension": d, "score": 4, "why": "good"} for d in
                                ("plot", "faithfulness", "language")], "issues": [], "summary": "fine"}

    def judge_film(self, body) -> dict:
        return {"scores": [{"dimension": d, "score": 4, "why": "good"} for d in
                           ("identity", "coherence", "style", "engaging", "aesthetics", "music", "narration", "match")],
                "issues": [], "summary": "fine"}

    def get(self, url, headers=None, timeout=None):
        raise AssertionError(f"unexpected GET {url}")

    # -------------------------------------------------------------- storyboard
    def storyboard(self, prompt: str) -> dict:
        src = prompt.split("Source Story:\n", 1)[1].split("\n\nVerified Canonical Fact Sheet", 1)[0]
        src = src.split("\n\nLOCKED RECURRING CHARACTER CAST", 1)[0]  # a locked cast follows the story
        sents = _sentences(src)
        beats, i = [], 0
        while i < len(sents):
            take = 6 if (self.long_first_beat and not beats) else 2
            beats.append(" ".join(sents[i:i + take]))
            i += take
        moods = ["heroic-warm", "heroic-warm", "somber-tense", "joyful-finale"]
        scenes = []
        for k, b in enumerate(beats):
            scenes.append({"title": f"Beat {k + 1}", "narrationText": b, "translationText": f"第{k + 1}拍",
                           "visualPrompt": "A hare under a tree", "motionPrompt": "The hare hops left to right",
                           "backgroundTone": "warm-dusk" if k % 3 == 2 else "daylight-paper",
                           "musicMood": moods[min(k, 3)] if k < len(beats) - 1 else "joyful-finale",
                           "characterIds": ["Hare", "tortoise"] if k % 2 == 0 else [],
                           "referenceMode": "full", "durationSec": 8})
        return {"characters": [{"id": "Hare", "name": "Hare", "role": "Protagonist", "description": "Brown hare"},
                               {"id": "tortoise", "name": "Tortoise", "role": "Hero", "description": "Green tortoise"}],
                "characterBible": "Hare and Tortoise", "styleNotes": "Paper", "musicPrompt": "Glockenspiel",
                "musicCuePrompts": {"heroicWarm": "warm", "somberTense": "somber", "joyfulFinale": "joy"},
                "palette": [{"name": "Red", "hex": "#D63A2A", "usage": "accents"}], "scenes": scenes}
