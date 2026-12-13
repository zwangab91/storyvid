"""Parity check for a run that starts from a Paperwing Studio archive (a manifest's "archive"): every keyframe and clip
request the port's run sends, against what Paperwing's Auto Produce asks its server for with the same project.

    python paperwing/parity/archive_check.py --paperwing <b6556b2 checkout> paperwing/runs/pw_kuafu_aistudio.json
    python paperwing/parity/archive_check.py --paperwing <b6556b2 checkout> paperwing/runs/pw_kuafu_aistudio_keyframes.json

The port's side is the real run (`python -m paperwing make`'s code path, one step at a time) over canned replies.
Paperwing's side follows Auto Produce's own argument building, transcribed from src/utils/autoPipelineRunner.ts
(keyframes, STEP 4; animation, STEP 5), takes each clip's length from its computeTargetVideoDurationSec
(src/utils/apiClient.ts), and sends every request through its real server functions (server/geminiPipeline.ts, via
harness.ts) with the same canned replies, so a redrawn keyframe feeds the next beat's request on both sides. The
archive's images reach Paperwing's side as Paperwing's "Load from Drive" holds them: data URLs of the files' bytes,
typed by extension (googleDriveArchive.ts, EXT_TO_MIME). Use a checkout of the manifest's "paperwing" version.
"""
import argparse
import atexit
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
from common import canned, diff, norm  # noqa: E402
from paperwing import archive as A, cinema, manifest as M, pipeline as P  # noqa: E402
from paperwing.genai import Client  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--paperwing", required=True, help="a checkout of the manifest's Paperwing version")
ap.add_argument("manifest", help='a Paperwing manifest with "archive"')
ap.add_argument("--work", default=os.path.expanduser("~/.cache/paperwing/parity-archive"))
cli = ap.parse_args()

m = M.load(cli.manifest)
if not m.get("archive"):
    sys.exit('the manifest has no "archive"')
V = m.get("paperwing") or P.PAPERWING
head = subprocess.run(["git", "-C", cli.paperwing, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
if head and not head.startswith(V):
    print(f"warning: the manifest sends Paperwing {V}'s requests but the checkout is at {head[:7]}")
WORK = C.setup_work(cli.paperwing, cli.work, extra=("src/utils/apiClient.ts",))
REPLIES = canned()
EXT_TO_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def ts_durations(scenes, language):
    """Paperwing's computeTargetVideoDurationSec(scene, 'auto', language) for each scene."""
    args = [{k: s.get(k) for k in ("durationSec", "narrationDurationSec", "narrationText")} for s in scenes]
    code = ("import { computeTargetVideoDurationSec as f } from './src/utils/apiClient.ts';"
            f"const a = {json.dumps(args)};"
            f"console.log(JSON.stringify(a.map((s) => f(s, 'auto', {json.dumps(language)}))));")
    script = os.path.join(WORK, "durations.ts")
    with open(script, "w") as f:
        f.write(code)
    out = subprocess.run(["npx", "tsx", script], cwd=WORK, capture_output=True, text=True, timeout=300)
    if out.returncode:
        raise RuntimeError(out.stderr[-2000:])
    return json.loads(out.stdout)


# ------------------------------------------------------------------ the port: the run itself
port_dir = tempfile.mkdtemp(prefix="paperwing-archive-check-")
atexit.register(shutil.rmtree, port_dir, ignore_errors=True)  # ~32 MB of the run's media a check
cap = C.Capture(REPLIES)
M.Client = lambda **kw: Client(session=cap, **{**kw, "api_key": "test-key"})
cinema.export_story_film = lambda *a, **k: None
os.environ["PAPERWING_PARALLEL"] = "1"
for var in ("PAPERWING_STAGES", "PAPERWING_RETAKE", "PAPERWING_CLIPS"):
    os.environ.pop(var, None)
M.run(cli.manifest, os.path.join(port_dir, "out"), log=lambda *a, **k: None)
port = [norm(r) for r in cap.requests]

# ------------------------------------------------------------------ Paperwing: Auto Produce's arguments
base = os.path.join(port_dir, "imported")
working = A.prepare(A.load_project(m["_archive"], base), M.base_locale(m), m.get("remake") or ())


def held(rel):
    """An image as Paperwing holds it after "Load from Drive": a data URL of the file's bytes, typed by extension."""
    if not rel or rel.startswith("data:"):
        return rel
    with open(os.path.join(base, rel), "rb") as f:
        data = base64.b64encode(f.read()).decode()
    return f"data:{EXT_TO_MIME[os.path.splitext(rel)[1].lower()]};base64,{data}"


def send(fn, args):
    res = C.run_ts(WORK, fn, json.loads(json.dumps(args)), REPLIES)  # through JSON, as the browser posts it
    if res.get("error"):  # what it made of the canned reply; the request it sent is what is compared
        print(f"   ({fn} on Paperwing's side ended with: {res['error']})")
    return [norm(r) for r in res["requests"]]


paperwing, labels = [], []
scenes = working["scenes"]
chars = working.get("characters") or []
has_cast = len(chars) > 0
drawn = f"data:image/png;base64,{C.IMG}"  # what Paperwing's generateSceneKeyframe returns for the canned image
for idx, scene in enumerate(scenes):  # STEP 4, smart-complete: the beats without a keyframe, in order
    if scene.get("keyframeImage"):
        continue
    tagged = scene.get("characterIds") or []
    prev = None
    if idx > 0 and has_cast and tagged:
        for cand in reversed(scenes[:idx]):
            if cand.get("keyframeImage") and any(c in tagged for c in (cand.get("characterIds") or [])):
                prev = cand["keyframeImage"]
                break
    elif idx > 0 and not has_cast:
        raise SystemExit("this check covers archives with a cast (Auto Produce's cast mode)")
    refs = [{"id": c["id"], "name": c["name"], "description": c["description"], "image": held(c.get("referenceSheetImage"))}
            for t in tagged for c in chars if c["id"] == t]
    paperwing += send("generateSceneKeyframe", {
        "storyTitle": working["title"], "sceneTitle": scene["title"], "visualPrompt": scene["visualPrompt"],
        "backgroundTone": scene["backgroundTone"], "styleProfile": working["styleProfile"], "imageQuality": "high",
        "useCastMode": True, "characterReferences": refs, "previousKeyframeImage": held(prev),
        "referenceMode": "full" if tagged else "style-only"})
    labels.append(f"keyframe, beat {scene['index']}")
    scene["keyframeImage"] = drawn

targets = [s for s in scenes if s.get("keyframeImage") and not s.get("videoClipUrl")]  # STEP 5, smart-complete
for scene, dur in zip(targets, ts_durations(targets, working["language"])):
    refs = [{"id": c["id"], "name": c["name"], "description": c["description"], "image": held(c.get("referenceSheetImage"))}
            for t in (scene.get("characterIds") or []) for c in chars if c["id"] == t]
    args = {"keyframeImage": held(scene["keyframeImage"]), "motionPrompt": scene["motionPrompt"],
            "visualPrompt": scene["visualPrompt"], "narrationText": scene["narrationText"],
            "translationText": scene.get("translationText"), "language": working["language"],
            "styleProfile": working["styleProfile"], "characterReferences": refs or None, "durationSec": dur}
    paperwing += send("generateSceneVideo", {k: v for k, v in args.items() if v is not None})
    labels.append(f"clip, beat {scene['index']} ({dur} s)")

# ------------------------------------------------------------------ compare
print(f"{m['archive']} ({working['language']}, remaking {' '.join(m.get('remake') or ()) or 'nothing'}), "
      f"Paperwing {V}: {len(paperwing)} Paperwing request(s), {len(port)} port request(s)")
ok = len(paperwing) == len(port)
if not ok:
    print(f"   different number of requests: Paperwing {len(paperwing)} vs port {len(port)}")
for i, (a, b) in enumerate(zip(paperwing, port)):
    d = diff(a, b)
    ok &= not d
    print(f"== {labels[i] if i < len(labels) else i}: {'IDENTICAL' if not d else f'{len(d)}+ differences'}")
    for line in d:
        print("   " + line)
print("\nSUMMARY:", "all identical" if ok else "DIFFERENT")
sys.exit(0 if ok else 1)
