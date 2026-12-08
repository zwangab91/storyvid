"""What the parity checks share (compare.py, archive_check.py): a work folder with Paperwing's server code and
harness.ts, canned Gemini replies, a capturing stand-in for the HTTP session, and a field-by-field request diff."""
import base64
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tests"))
from paperwing.genai import Client, Ledger  # noqa: E402
from paperwing_fake import png, speech_wav  # noqa: E402


def setup_work(paperwing: str, work: str, extra=()) -> str:
    """Copy Paperwing's server/ and src/types/ (and `extra` files under src/) from a checkout into `work`, with
    harness.ts; install @google/genai and tsx there once (needs node and npm)."""
    os.makedirs(os.path.join(work, "src"), exist_ok=True)
    for sub in ("server", "src/types"):
        shutil.rmtree(os.path.join(work, sub), ignore_errors=True)
        shutil.copytree(os.path.join(paperwing, sub), os.path.join(work, sub))
    for rel in extra:
        os.makedirs(os.path.dirname(os.path.join(work, rel)), exist_ok=True)
        shutil.copy(os.path.join(paperwing, rel), os.path.join(work, rel))
    shutil.copy(os.path.join(HERE, "harness.ts"), work)
    if not os.path.isdir(os.path.join(work, "node_modules", "@google", "genai")):
        with open(os.path.join(work, "package.json"), "w") as f:
            json.dump({"name": "paperwing-parity", "private": True, "type": "module"}, f)
        subprocess.run(["npm", "install", "--no-audit", "--no-fund", "--loglevel=error", "@google/genai@^3.6.1",
                        "tsx@^4.21.0"], cwd=work, check=True)
    return work


IMG = base64.b64encode(png(64, 36)).decode()
WAV_ONE = base64.b64encode(speech_wav("One two three four five. Six seven eight nine ten eleven.")).decode()
SMALL_MP4 = base64.b64encode(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64).decode()


def gen(parts, usage=None):
    return {"candidates": [{"content": {"role": "model", "parts": parts}, "finishReason": "STOP"}],
            "usageMetadata": usage or {"promptTokenCount": 10, "candidatesTokenCount": 10}}


def canned(storyboard=None, split=None, align=None, tts=WAV_ONE):
    return {
        "image": gen([{"inlineData": {"mimeType": "image/png", "data": IMG}}]),
        "interactions": {"id": "int-1", "status": "completed",
                         "outputs": [{"type": "video", "mime_type": "video/mp4", "data": SMALL_MP4}]},
        "tts": gen([{"inlineData": {"mimeType": "audio/wav", "data": tts}}]),
        "stream": gen([{"inlineData": {"mimeType": "audio/mpeg", "data": base64.b64encode(b"ID3" + b"\0" * 64).decode()}}]),
        "refmode": gen([{"text": '{"useCharacterReference": true}'}]),
        "storyboard": gen([{"text": json.dumps(storyboard or {})}]),
        "split": gen([{"text": json.dumps(split or {"beats": []})}]),
        "align": gen([{"text": json.dumps(align or {"segments": []})}]),
        "generate": gen([{"text": json.dumps({"characters": [], "sceneTags": []})}],),
    }


class Capture:
    def __init__(self, replies):
        self.replies, self.requests = replies, []

    def post(self, url, headers=None, json=None, timeout=None, stream=False):
        self.requests.append({"method": "POST", "url": url, "body": json, "headers": {k.lower(): v for k, v in (headers or {}).items()}})
        b = json or {}
        gc = b.get("generationConfig") or {}
        props = (gc.get("responseSchema") or {}).get("properties") or {}
        key = ("interactions" if url.endswith("/interactions") else "stream" if "streamGenerateContent" in url else
               "tts" if "AUDIO" in (gc.get("responseModalities") or []) else "align" if "segments" in props else
               "split" if "beats" in props else "storyboard" if "scenes" in props else
               "refmode" if "useCharacterReference" in props else "image" if "imageConfig" in gc else "generate")
        data = self.replies.get(key, self.replies["generate"])

        class R:
            status_code = 200
            headers = {"content-type": "application/json"}
            text = ""

            def json(self_inner):
                return data

            def iter_lines(self_inner, decode_unicode=True):
                yield "data: " + __import__("json").dumps(data)
        return R()

    def get(self, url, headers=None, timeout=None):
        raise AssertionError(url)


def run_ts(work, fn, args, replies):
    spec = {"fn": fn, "args": args, "canned": replies}
    case = os.path.join(work, "case.json")  # in the work folder, so two checks (e.g. --version) can run at once
    with open(case, "w") as f:
        json.dump(spec, f)
    out = subprocess.run(["npx", "tsx", "harness.ts", case], cwd=work,
                         capture_output=True, text=True, timeout=300)
    if out.returncode:
        raise RuntimeError(out.stderr[-2000:])
    return json.loads(out.stdout)


def run_py(call, replies):
    cap = Capture(replies)
    ai = Client(api_key="test-key", ledger=Ledger(), session=cap, log=lambda *a: None)
    err = res = None
    try:
        res = call(ai)
    except Exception as e:  # noqa: BLE001
        err = str(e)
    return {"requests": cap.requests, "error": err, "result": res}


def diff(a, b, path="$", out=None, limit=12):
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"{path}.{k}: only in Python = {short(b[k])}")
            elif k not in b:
                out.append(f"{path}.{k}: only in Paperwing = {short(a[k])}")
            else:
                diff(a[k], b[k], f"{path}.{k}", out, limit)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: length Paperwing {len(a)} vs Python {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            diff(x, y, f"{path}[{i}]", out, limit)
    elif a != b:
        if isinstance(a, str) and isinstance(b, str):
            i = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
            out.append(f"{path}: differs at char {i}: Paperwing …{a[max(0, i - 40):i + 60]!r} | Python …{b[max(0, i - 40):i + 60]!r}")
        else:
            out.append(f"{path}: Paperwing {short(a)} vs Python {short(b)}")
    return out


def short(v):
    s = json.dumps(v, ensure_ascii=False)
    return s if len(s) < 160 else s[:150] + f"…({len(s)})"


HEADER_KEYS = ("x-goog-api-key", "user-agent", "content-type")


def norm(req):
    url = req["url"].replace("https://generativelanguage.googleapis.com", "")
    h = req.get("headers") or {}
    return {"method": req.get("method"), "url": url, "body": req["body"],
            "headers": {k: h.get(k) for k in HEADER_KEYS}}


