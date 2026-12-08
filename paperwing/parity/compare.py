"""Parity check: Paperwing's real TypeScript server functions vs this port, request by request.

    python paperwing/parity/compare.py --paperwing ../paperwing-studio --project generated/pw_tortoise
    python paperwing/parity/compare.py --paperwing <a b6556b2 checkout> --project ... --version b6556b2

With --version b6556b2 the port sends the Nov 30 requests (a manifest's "paperwing": "b6556b2"): compare it with a
checkout of b6556b2 (`git worktree add <dir> b6556b2`). That Paperwing had no locked cast, so that case is skipped.

Copies Paperwing's server/ and src/types/ into a work folder, installs @google/genai and tsx there (needs node and
npm; common.py), then calls each of Paperwing's Gemini functions and the port's equivalent with the same inputs (a finished
project's real keyframes and character sheets) and the same canned API replies. Every HTTP request each side sends is
captured and compared field by field: URL, JSON body, and the API key, user-agent and content-type headers.
"""
import argparse
import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
from common import REPO, canned, diff, norm, run_py  # noqa: E402
from paperwing import pipeline as P  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--paperwing", required=True, help="a checkout of zwangab91/paperwing-studio")
ap.add_argument("--project", required=True, help="a finished port project folder with at least 9 beats and a cast (e.g. the Tortoise)")
ap.add_argument("--work", default=os.path.expanduser("~/.cache/paperwing/parity"))
ap.add_argument("--version", default=P.PAPERWING, choices=P.PAPERWING_VERSIONS,
                help="the Paperwing whose requests the port sends (match it to the checkout)")
cli = ap.parse_args()
V = cli.version
WORK = cli.work
C.setup_work(cli.paperwing, WORK)
TH = cli.project
proj = json.load(open(f"{TH}/project.json"))
chars = {c["id"]: c for c in proj["characters"]}
sc = {s["index"]: s for s in proj["scenes"]}
style = proj["styleProfile"]


def durl(path):
    mime = "image/jpeg" if path.endswith(".jpg") else "image/png"
    return f"data:{mime};base64,{base64.b64encode(open(os.path.join(TH, path), 'rb').read()).decode()}"


def run_ts(fn, args, replies):
    return C.run_ts(WORK, fn, args, replies)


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
