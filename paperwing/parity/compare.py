"""Parity check: Paperwing's real TypeScript server functions vs this port, request by request.

    python paperwing/parity/compare.py --paperwing ../paperwing-studio --project generated/pw_tortoise
    python paperwing/parity/compare.py --paperwing <a b6556b2 checkout> --project ... --version b6556b2

With --version b6556b2 the port sends the Nov 30 requests (a manifest's "paperwing": "b6556b2"): compare it with a
checkout of b6556b2 (`git worktree add <dir> b6556b2`). That Paperwing had no locked cast, so that case is skipped.

Copies Paperwing's server/ and src/types/ into a work folder, installs @google/genai and tsx there (needs node and
npm), then calls each of Paperwing's Gemini functions and the port's equivalent with the same inputs (a finished
project's real keyframes and character sheets) and the same canned API replies. Every HTTP request each side sends is
captured and compared field by field: URL, JSON body, and the API key, user-agent and content-type headers.
"""
import argparse
import shutil
import base64
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tests"))
from paperwing import pipeline as P  # noqa: E402
from paperwing.genai import Client, Ledger  # noqa: E402
from paperwing_fake import png, speech_wav  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--paperwing", required=True, help="a checkout of zwangab91/paperwing-studio")
ap.add_argument("--project", required=True, help="a finished port project folder with at least 9 beats and a cast (e.g. the Tortoise)")
ap.add_argument("--work", default=os.path.expanduser("~/.cache/paperwing/parity"))
ap.add_argument("--version", default=P.PAPERWING, choices=P.PAPERWING_VERSIONS,
                help="the Paperwing whose requests the port sends (match it to the checkout)")
cli = ap.parse_args()
V = cli.version
WORK = cli.work
os.makedirs(os.path.join(WORK, "src"), exist_ok=True)
for sub, dst in (("server", "server"), ("src/types", "src/types")):
    shutil.rmtree(os.path.join(WORK, dst), ignore_errors=True)
    shutil.copytree(os.path.join(cli.paperwing, sub), os.path.join(WORK, dst))
shutil.copy(os.path.join(HERE, "harness.ts"), WORK)
if not os.path.isdir(os.path.join(WORK, "node_modules", "@google", "genai")):
    with open(os.path.join(WORK, "package.json"), "w") as f:
        json.dump({"name": "paperwing-parity", "private": True, "type": "module"}, f)
    subprocess.run(["npm", "install", "--no-audit", "--no-fund", "--loglevel=error", "@google/genai@^3.6.1",
                    "tsx@^4.21.0"], cwd=WORK, check=True)
TH = cli.project
proj = json.load(open(f"{TH}/project.json"))
chars = {c["id"]: c for c in proj["characters"]}
sc = {s["index"]: s for s in proj["scenes"]}
style = proj["styleProfile"]


def durl(path):
    mime = "image/jpeg" if path.endswith(".jpg") else "image/png"
    return f"data:{mime};base64,{base64.b64encode(open(os.path.join(TH, path), 'rb').read()).decode()}"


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


def run_ts(fn, args, replies):
    spec = {"fn": fn, "args": args, "canned": replies}
    case = os.path.join(WORK, "case.json")  # in the work folder, so two checks (e.g. --version) can run at once
    with open(case, "w") as f:
        json.dump(spec, f)
    out = subprocess.run(["npx", "tsx", "harness.ts", case], cwd=WORK,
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


def beats_of(result):
    """What the port must return the same way as Paperwing: each beat's timing, cast tags and reference mode."""
    return [{k: s.get(k) for k in ("durationSec", "characterIds", "referenceMode")}
            for s in (result or {}).get("scenes") or (result or {}).get("beats") or []]


def compare(name, fn, ts_args, py_call, replies, check_beats=False):
    ts = run_ts(fn, ts_args, replies)
    py = run_py(py_call, replies)
    a = [norm(r) for r in ts["requests"]]
    b = [norm(r) for r in py["requests"]]
    d = diff(a, b)
    if check_beats:
        d += diff(beats_of(ts.get("result")), beats_of(py.get("result")), "$result.beats")
    status = "IDENTICAL" if not d else f"{len(d)}+ differences"
    extra = f", returned beats {[x['durationSec'] for x in beats_of(ts.get('result'))]}" if check_beats else ""
    print(f"\n== {name}: {len(a)} Paperwing request(s), {len(b)} Python request(s){extra}: {status}")
    if ts.get("error") or py.get("error"):
        print(f"   errors: Paperwing={ts.get('error')!r} Python={py.get('error')!r}")
    for line in d:
        print("   " + line)
    return not d


# ------------------------------------------------------------------ cases
s8, s7 = sc[8], sc[7]
refs8 = [{"id": c, "name": chars[c]["name"], "description": chars[c]["description"],
          "image": durl(chars[c]["referenceSheetImage"])} for c in s8["characterIds"]]
results = {}

results["video"] = compare(
    "Omni clip, Tortoise beat 8 (keyframe + hare and tortoise sheets, 15 s)", "generateSceneVideo",
    {"keyframeImage": durl(s8["keyframeImage"]), "motionPrompt": s8["motionPrompt"], "visualPrompt": s8["visualPrompt"],
     "narrationText": s8["narrationText"], "translationText": s8["translationText"], "language": "en",
     "styleProfile": style, "characterReferences": refs8, "durationSec": 15},
    lambda ai: P.generate_scene_video(ai, durl(s8["keyframeImage"]), s8["motionPrompt"], 15, style,
                                      visual_prompt=s8["visualPrompt"], narration_text=s8["narrationText"],
                                      translation_text=s8["translationText"], language="en", character_references=refs8),
    canned())

results["keyframe"] = compare(
    "Keyframe, cast mode, Tortoise beat 8 (sheets + previous shared-cast frame)", "generateSceneKeyframe",
    {"storyTitle": proj["title"], "sceneTitle": s8["title"], "visualPrompt": s8["visualPrompt"],
     "backgroundTone": s8["backgroundTone"], "styleProfile": style, "imageQuality": "high", "useCastMode": True,
     "characterReferences": refs8, "previousKeyframeImage": durl(s7["keyframeImage"]), "referenceMode": "full"},
    lambda ai: P.generate_scene_keyframe(ai, proj["title"], s8["title"], s8["visualPrompt"], s8["backgroundTone"], style,
                                         "high", use_cast_mode=True, character_references=refs8,
                                         previous_keyframe_image=durl(s7["keyframeImage"]), reference_mode="full",
                                         paperwing=V),
    canned())

results["keyframe-scenery"] = compare(
    "Keyframe, cast mode, scenery-only beat with previous frame", "generateSceneKeyframe",
    {"storyTitle": proj["title"], "sceneTitle": "Empty meadow", "visualPrompt": "A meadow at dusk",
     "backgroundTone": "warm-dusk", "styleProfile": style, "imageQuality": "high", "useCastMode": True,
     "characterReferences": [], "previousKeyframeImage": durl(s7["keyframeImage"]), "referenceMode": "style-only"},
    lambda ai: P.generate_scene_keyframe(ai, proj["title"], "Empty meadow", "A meadow at dusk", "warm-dusk", style, "high",
                                         use_cast_mode=True, character_references=[],
                                         previous_keyframe_image=durl(s7["keyframeImage"]), reference_mode="style-only",
                                         paperwing=V),
    canned())

results["keyframe-legacy"] = compare(
    "Keyframe, legacy mode with the reference-mode classifier", "generateSceneKeyframe",
    {"storyTitle": proj["title"], "sceneTitle": s8["title"], "visualPrompt": s8["visualPrompt"],
     "backgroundTone": s8["backgroundTone"], "styleProfile": style, "imageQuality": "high",
     "referenceSheetImage": durl(chars["hare"]["referenceSheetImage"]), "previousKeyframeImage": durl(s7["keyframeImage"]),
     "referenceMode": "auto"},
    lambda ai: P.generate_scene_keyframe(ai, proj["title"], s8["title"], s8["visualPrompt"], s8["backgroundTone"], style,
                                         "high", reference_sheet_image=durl(chars["hare"]["referenceSheetImage"]),
                                         previous_keyframe_image=durl(s7["keyframeImage"]), reference_mode="auto",
                                         paperwing=V),
    canned())

tort = chars["tortoise"]
results["sheet"] = compare(
    "Character sheet, tortoise, anchored on the hare's sheet", "generateStyleSheet",
    {"title": proj["title"], "styleProfile": style, "imageQuality": "high",
     "character": {k: tort[k] for k in ("id", "name", "role", "description")},
     "styleAnchorImage": durl(chars["hare"]["referenceSheetImage"])},
    lambda ai: P.generate_style_sheet(ai, proj["title"], style, "high", {k: tort[k] for k in ("id", "name", "role", "description")},
                                      durl(chars["hare"]["referenceSheetImage"])),
    canned())

results["sheet-master"] = compare(
    "Master reference sheet (no cast)", "generateStyleSheet",
    {"title": proj["title"], "styleProfile": style, "imageQuality": "high"},
    lambda ai: P.generate_style_sheet(ai, proj["title"], style, "high"), canned())

results["narration"] = compare(
    "Pickup narration with a pronunciation guide", "generateSceneNarration",
    {"text": "精卫衔石填东海。", "language": "zh", "voiceName": "Kore", "mood": "somber-tense", "pronunciationGuide": "精卫=jīng wèi，衔 (xián)"},
    lambda ai: P.generate_scene_narration(ai, "精卫衔石填东海。", "zh", "Kore", "somber-tense", "精卫=jīng wèi，衔 (xián)",
                                          paperwing=V),
    canned())

sb = {"characters": [{"id": "Hare", "name": "Hare", "role": "Protagonist", "description": "Brown hare"}],
      "characterBible": "b", "styleNotes": "s", "musicPrompt": "m",
      "musicCuePrompts": {"heroicWarm": "a", "somberTense": "b", "joyfulFinale": "c"},
      "palette": [{"name": "Red", "hex": "#D63A2A", "usage": "x"}],
      "scenes": [{"title": "T", "narrationText": " ".join(["word"] * 40), "translationText": "t", "visualPrompt": "v",
                  "motionPrompt": "m", "backgroundTone": "daylight-paper", "musicMood": "heroic-warm",
                  "characterIds": ["hare"], "referenceMode": "full", "durationSec": 8}]}
split = {"beats": [{"title": f"P{i}", "narrationText": "word " * 10, "translationText": "t", "visualPrompt": "v",
                    "motionPrompt": "m", "backgroundTone": "daylight-paper", "musicMood": "heroic-warm",
                    "characterIds": ["hare"], "referenceMode": "full", "durationSec": 6} for i in range(2)]}
src = open(os.path.join(REPO, "paperwing", "runs", "tortoise_and_hare.txt")).read().strip()
for grounding in (False, True):
    results[f"storyboard-{grounding}"] = compare(
        f"Storyboard (search grounding {'on' if grounding else 'off'}), with its own split of an over-long beat",
        "generateStoryboard",
        {"title": proj["title"], "nativeTitle": proj["nativeTitle"], "language": "en", "sourceText": src,
         "useSearchGrounding": grounding},
        lambda ai, g=grounding: P.generate_storyboard(ai, proj["title"], proj["nativeTitle"], "en", src, g, paperwing=V),
        canned(storyboard=sb, split=split), check_beats=True)

# Story Beats with "Keep cast locked": the locked cast goes into the prompt and the system instruction (a Chinese
# manuscript, so beats are timed with the Chinese estimate)
locked = [{k: c[k] for k in ("id", "name", "role", "description")} for c in proj["characters"]]
zh_src = "远古时候，北方住着一位身材高大、心地善良的巨人夸父。他看见太阳每天东升西落，便决心追上太阳。"
sb_zh = {**sb, "scenes": [{**sb["scenes"][0], "narrationText": "夸父迈开大步跨过高山与峡谷，一路向西奔跑。", "durationSec": 9.6},
                          {**sb["scenes"][0], "narrationText": "桃林", "characterIds": [], "durationSec": "x"}]}
if V == P.PAPERWING:  # b6556b2 had no locked cast
  results["storyboard-locked"] = compare(
    "Storyboard with a locked cast (Chinese, search grounding on)", "generateStoryboard",
      {"title": "Kuafu Chases the Sun", "nativeTitle": "夸父逐日", "language": "zh", "sourceText": zh_src,
       "useSearchGrounding": True, "preserveLockedCast": True, "lockedCharacters": locked},
      lambda ai: P.generate_storyboard(ai, "Kuafu Chases the Sun", "夸父逐日", "zh", zh_src, True,
                                       preserve_locked_cast=True, locked_characters=locked),
      canned(storyboard=sb_zh, split=split), check_beats=True)
else:  # the same Chinese storyboard without the locked cast: the zh schema description and beat timing
  results["storyboard-zh"] = compare(
      "Storyboard (Chinese, search grounding on)", "generateStoryboard",
      {"title": "Kuafu Chases the Sun", "nativeTitle": "夸父逐日", "language": "zh", "sourceText": zh_src,
       "useSearchGrounding": True},
      lambda ai: P.generate_storyboard(ai, "Kuafu Chases the Sun", "夸父逐日", "zh", zh_src, True, paperwing=V),
      canned(storyboard=sb_zh, split=split), check_beats=True)

results["split"] = compare(
    "Split beat", "splitStoryBeat",
    {"storyTitle": proj["title"], "language": "en", "characterBible": style["characterBible"],
     "characters": [{k: c[k] for k in ("id", "name", "role", "description")} for c in proj["characters"]], "targetParts": 3,
     "scene": {k: s8[k] for k in ("title", "narrationText", "translationText", "visualPrompt", "motionPrompt",
                                   "backgroundTone", "musicMood", "characterIds")}},
    lambda ai: P.split_story_beat(ai, proj["title"], "en", style["characterBible"],
                                  {k: s8[k] for k in ("title", "narrationText", "translationText", "visualPrompt",
                                                      "motionPrompt", "backgroundTone", "musicMood", "characterIds")},
                                  [{k: c[k] for k in ("id", "name", "role", "description")} for c in proj["characters"]], 3),
    canned(split={"beats": split["beats"] * 2}))

ot_scenes = [{"id": s["id"], "title": s["title"], "narrationText": s["narrationText"], "musicMood": s["musicMood"]}
             for s in proj["scenes"][:3]]
results["one-take"] = compare(
    "One-Take session (chapter TTS + alignment), first three Tortoise beats", "generateOneTakeStoryNarration",
    {"scenes": ot_scenes, "language": "en", "voiceName": "Zephyr", "pronunciationGuide": "Aesop=EE-sop"},
    lambda ai: P.generate_one_take_story_narration(ai, ot_scenes, "en", "Zephyr", "Aesop=EE-sop", paperwing=V),
    canned(align={"segments": [{"sceneId": s["id"], "startSec": i * 2.0, "endSec": i * 2.0 + 1.5}
                               for i, s in enumerate(ot_scenes)]}))

# seven ~10 s beats (19 words each): chapters of <= 55 s and <= 6 beats are 5 + 2 beats; b6556b2's ~65 s, 6 + 1
words = "the hare ran over the hill and down to the river where the tortoise was still walking slowly along".split()
ch_scenes = [{"id": f"beat-{i + 1}", "title": f"Beat {i + 1}", "musicMood": "heroic-warm",
              "narrationText": " ".join([f"Beat{i + 1}"] + words[:18])} for i in range(7)]
results["one-take-chapters"] = compare(
    "One-Take session, seven ~10 s beats (chapter limits)", "generateOneTakeStoryNarration",
    {"scenes": ch_scenes, "language": "en", "voiceName": "Charon"},
    lambda ai: P.generate_one_take_story_narration(ai, ch_scenes, "en", "Charon", paperwing=V),
    canned(align={"segments": [{"sceneId": s["id"], "startSec": i * 2.0, "endSec": i * 2.0 + 1.5}
                               for i, s in enumerate(ch_scenes)]}))

results["music"] = compare(
    "Lyria mood cue", "generateAcousticMusic", {"musicPrompt": "warm glockenspiel", "mood": "somber-tense"},
    lambda ai: P.generate_acoustic_music(ai, "warm glockenspiel", "somber-tense"), canned())

cast_scenes = [{"id": s["id"], "title": s["title"], "narrationText": s["narrationText"], "visualPrompt": s["visualPrompt"]}
               for s in proj["scenes"][:2]]
results["cast"] = compare(
    "Extract cast", "extractStoryCast",
    {"storyTitle": proj["title"], "characterBible": style["characterBible"], "scenes": cast_scenes},
    lambda ai: P.extract_story_cast(ai, proj["title"], style["characterBible"], cast_scenes), canned())

print("\nSUMMARY:", {k: "identical" if v else "DIFFERENT" for k, v in results.items()})
sys.exit(0 if all(results.values()) else 1)
