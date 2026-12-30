"""A run's choices of model and clip request, where they are not Paperwing's: every deviation a manifest can switch on
for its pictures and clips, in one place. A run that sets none of them is Paperwing's, and the studio never calls in
here (Studio.choices is None).

- "image_model": draw the sheets and keyframes with a [pictures] model of models.toml. A Gemini one (by name) gets
  Paperwing's own request; a fal.ai one ("fal:<name>") gets the same request through fal.ImageRouter.
- "clip_model": make the clips with a [clips] model of models.toml through fal.ai (fal.generate_scene_video), from the
  same keyframe, text and length.
- "clips", how each clip is asked (CLIP_WORDS): "heroic" asks for the action played big (pipeline.HEROIC_RULE);
  "native", with a clip_model, sends that model its own kind of prompt (fal.native_clip_prompt) in place of
  Paperwing's Omni text.
- "takes": make each clip 2 to 4 times, check each take as the automatic review checks a clip (review.py) and keep
  the best (TAKE_SEVERE first).
- "art_style": ask for the pictures and clips in another art style (art_style.toml) than painted paper, for trials.

Each is a deviation from Paperwing (docs/ARCHITECTURE.md, Deviations). manifest.py reads them (Choices.from_manifest,
which PAPERWING_CLIPS and --clips override for "clips"), prices them into the run's estimate and gives them to the
studio, which asks Choices.painter, Choices.drawn_with and Choices.render_clip where Paperwing would ask Gemini.
"""
from __future__ import annotations

import copy
import os
import re

from . import art_style as A
from . import fal as F
from . import genai as G
from . import models
from .estimate import CLIP_USD_PER_SEC, REVIEW_CLIP_USD
from .genai import StopRun
from .measure import measure_video_duration
from . import pipeline as P


class ManifestError(Exception):
    """A manifest (or its environment) asks for something a run cannot do. manifest.py raises it too."""


CLIP_WORDS = ("heroic", "native")  # the clip request's opt-in changes, for experiments; none: Paperwing's
PAPERWING_CLIPS = {"heroic": False, "native": False}  # Paperwing's clip request
MAX_TAKES = 4
# a take's major problems that rule it out before any other is weighed (Choices._use_take): the character sheet in the
# picture, a second copy of a character, a character off-model, broken anatomy. On Kuafu's first takes (Dec 9) a tie
# on the count of majors let movement pick beat 3's take that opened on the sheet over a stiffer clean one.
TAKE_SEVERE = ("sheet", "extra-character", "identity", "anatomy")


# ----------------------------------------------------------------------------------------- reading a manifest

def clip_words(raw, where: str) -> tuple[str, ...]:
    """'heroic native' (or a JSON list of the words) -> the words, sorted; refuses any other word."""
    if raw is None:
        return ()
    if isinstance(raw, str):
        words = [w for w in re.split(r"[\s,]+", raw) if w]
    elif isinstance(raw, list) and all(isinstance(w, str) for w in raw):
        words = [w.strip() for w in raw if w.strip()]
    else:
        raise ManifestError(f"{where} must be a list of clip options ({', '.join(CLIP_WORDS)}), got {raw!r}")
    bad = [w for w in words if w not in CLIP_WORDS]
    if bad:
        raise ManifestError(f"{where}: not a clip option: {', '.join(bad)} (options: {', '.join(CLIP_WORDS)})")
    return tuple(sorted(set(words)))


def clips_from(m: dict, env=None, given: str | None = None) -> dict:
    """-> how each beat's clip is asked for: {"heroic", "native"}, each a bool. `given` (the command
    line's --clips, "" for none) overrides PAPERWING_CLIPS (environment, the Cloud Run workflow's `clips` input), which
    overrides the manifest's "clips" when set; all are words from CLIP_WORDS, e.g. "heroic". None:
    PAPERWING_CLIPS, Paperwing's request."""
    raw = ((env if env is not None else os.environ).get("PAPERWING_CLIPS") or "").strip()
    if given is not None:
        words = clip_words(given, "--clips")
    elif raw:
        words = clip_words(raw, "PAPERWING_CLIPS")
    else:
        words = clip_words(m.get("clips"), 'the manifest\'s "clips"')
    return {w: w in words for w in CLIP_WORDS}


def clips_text(clips: dict) -> str:
    """The clip options a run uses, in CLIP_WORDS' words ("" for Paperwing's request)."""
    return " ".join(w for w in CLIP_WORDS if clips.get(w))


def takes_from(m: dict) -> int:
    """-> how many takes of each clip a run makes: the manifest's "takes" (1-4), or 1, Paperwing's one clip."""
    v = m.get("takes", 1)
    if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= MAX_TAKES:
        raise ManifestError(f'"takes" must be a whole number from 1 to {MAX_TAKES}, not {v!r}')
    return v


def image_model_from(m: dict) -> str | None:
    """-> the manifest's "image_model" (a [pictures] entry of models.toml), or None: Paperwing's choice."""
    v = m.get("image_model")
    if v is not None and v not in models.PICTURES:
        raise ManifestError(f'"image_model" must be one of {list(models.PICTURES)} (models.toml), not {v!r}')
    return v


def clip_model_from(m: dict) -> str | None:
    """-> the manifest's "clip_model" (a [clips] entry of models.toml), or None: Omni, as Paperwing."""
    v = m.get("clip_model")
    if v is not None and v not in models.CLIPS:
        raise ManifestError(f'"clip_model" must be one of {list(models.CLIPS)} (models.toml), not {v!r}')
    return v


# ------------------------------------------------------------------------------------------- a run's choices

class Choices:
    """What a run asks its pictures and clips of. Every setting unset (the default) is Paperwing's run."""

    def __init__(self, image_model: str | None = None, clip_model: str | None = None, clips: dict | None = None,
                 takes: int = 1, art_style: str | None = None):
        self.image_model = image_model
        self.art_style = art_style
        self.clip_model = clip_model
        self.clips = {**PAPERWING_CLIPS, **(clips or {})}
        self.takes = takes
        self.fal = None  # a fal.Fal, once the run uses a fal.ai model (for_run)
        if self.clips["native"] and not clip_model:
            raise ManifestError('the clip option "native" asks for a clip_model\'s own kind of prompt: give '
                                '"clip_model"')
        if art_style and clip_model and (self.clips["native"] or models.CLIPS[clip_model].get("max_prompt")):
            raise ManifestError(f'"art_style" changes Paperwing\'s own clip text: it does not go with the clip option '
                                f'"native", or with a clip_model that takes only a short text ({clip_model})')

    @classmethod
    def from_manifest(cls, m: dict, env=None, given: str | None = None) -> "Choices":
        """The manifest's "image_model", "clip_model", "clips" (clips_from: PAPERWING_CLIPS and `given`, the command
        line's --clips, override it), "takes" and "art_style", checked; raises ManifestError."""
        try:
            style = A.style_from(m)
        except A.StyleError as e:
            raise ManifestError(str(e)) from None
        return cls(image_model_from(m), clip_model_from(m), clips_from(m, env, given), takes_from(m), style)

    @property
    def paperwing_clips(self) -> bool:
        """The clips are Paperwing's: Omni, its request, one take."""
        return not self.clip_model and self.clips == PAPERWING_CLIPS and self.takes == 1 and not self.art_style

    @property
    def paperwing(self) -> bool:
        return self.paperwing_clips and not self.image_model

    @property
    def fal_picture(self) -> str | None:
        """The fal.IMAGE_MODELS name of the run's picture model, when it is drawn through fal.ai."""
        return self.image_model[4:] if self.image_model and self.image_model.startswith("fal:") else None

    # ------------------------------------------------------------------ the estimate and the run's log

    def clip_usd_per_sec(self) -> float:
        return models.CLIPS[self.clip_model]["usd_per_sec"] if self.clip_model else CLIP_USD_PER_SEC

    def prices(self) -> dict:
        """estimate.estimate's prices for this run: unset ones are Paperwing's models'."""
        return {"clip_usd_per_sec": models.CLIPS[self.clip_model]["usd_per_sec"] if self.clip_model else None,
                "image_usd": F.image_usd(self.fal_picture, 2) if self.fal_picture else None}

    def add_takes(self, est: dict, project: dict):
        """Every take is paid for and judged: their price is added to the estimate (est["takes_usd"])."""
        if self.takes > 1 and est["video_seconds"]:
            clips_made = sum(1 for s in project["scenes"] if not s.get("videoClipUrl")) or est["beats"]
            est["takes_usd"] = round((self.takes - 1) * est["video_seconds"] * self.clip_usd_per_sec()
                                     + self.takes * clips_made * REVIEW_CLIP_USD, 2)
            est["usd"] = round(est["usd"] + est["takes_usd"], 2)

    def video_word(self) -> str:
        return "clip" if self.clip_model else "Omni"

    def describe(self, est: dict) -> str:
        """The run's choices as its log line says them ("" for Paperwing's)."""
        fal_picture = self.fal_picture
        return ((f"; art style: {self.art_style} ({A.STYLES[self.art_style]['name']})" if self.art_style else "")
                + (f"; clips: {clips_text(self.clips)}" if clips_text(self.clips) else "")
                + (f"; {self.takes} takes of each clip, the judge picks one (~${est.get('takes_usd', 0):.2f} of it)"
                   if self.takes > 1 else "")
                + (f"; pictures drawn with {self.image_model}" if self.image_model and not fal_picture else "")
                + (f"; pictures drawn by {fal_picture} through fal.ai (~${F.image_usd(fal_picture, 2):.3f} each)"
                   if fal_picture else "")
                + (f"; clips made by {self.clip_model} through fal.ai "
                   f"(${models.CLIPS[self.clip_model]['usd_per_sec']}/s)" if self.clip_model else ""))

    # ------------------------------------------------------------------ a paid run

    def for_run(self, log=print) -> "Choices | None":
        """These choices, ready for a paid run (None for Paperwing's run): a fal.ai model needs FAL_KEY (raises
        ManifestError before anything is paid for), and a Gemini picture model's prices join the ledger's."""
        if self.paperwing:
            return None
        if self.clip_model or self.fal_picture:
            if not os.environ.get("FAL_KEY"):
                which = f'"clip_model": {self.clip_model}' if self.clip_model else f'"image_model": {self.image_model}'
                raise ManifestError(f"{which} is asked through fal.ai, and FAL_KEY is not set (the repository secret "
                                    f"FAL_KEY, which the deploy copies into Secret Manager as fal-api-key)")
            self.fal = F.Fal(log=log)
        spec = models.PICTURES.get(self.image_model or "")
        if spec and spec["provider"] == "gemini":
            G.PRICES.setdefault(self.image_model, spec["prices"])
            G.UPCOMING.setdefault(self.image_model, spec["upcoming_usd"])
        return self

    # ------------------------------------------------------------------ the studio's pictures

    def painter(self, ai):
        """The client Paperwing's picture requests go to: Gemini, or for a fal.ai picture model a router that sends
        only those pictures to fal (fal.ImageRouter) and every other call to Gemini; in the run's art style, if it
        has one (art_style.Styled)."""
        return self.styled(F.ImageRouter(ai, self.fal) if self.fal_picture else ai)

    def styled(self, ai):
        return A.Styled(ai, self.art_style) if self.art_style else ai

    def drawn_with(self) -> dict:
        """The picture model, as keyword arguments of pipeline's picture requests; unset: none, Paperwing's choice."""
        return {"image_model": self.image_model} if self.image_model else {}

    # ------------------------------------------------------------------ the studio's clips

    def render_clip(self, studio, scene: dict, keyframe: str, target: int, refs: list[dict]):
        """Studio.render_single_shot_video's clip, made as the run chose: each take (one, or "takes") is asked of Omni
        or the clip model; with more than one, each is checked and the best becomes the beat's clip."""
        many = self.takes > 1
        takes, error = [], None
        for k in range(1, self.takes + 1):  # each take a planned clip, not a retry
            try:
                res = self._clip(studio, scene, keyframe, target, refs)
            except Exception as e:
                if isinstance(e, StopRun):
                    if takes:  # the takes already paid for are kept: the best of them becomes the clip
                        self._use_take(studio, scene, takes)
                    raise
                error = e
                studio.log(f"    failed: {e}" + (f" (take {k} of {self.takes})" if many else ""))
                continue
            actual = measure_video_duration(res["videoDataUrl"]) or res["durationSec"] or target
            take = {"clip": studio.media(res["videoDataUrl"], f"video-{scene['id']}" + (f"-take{k}" if many else "")),
                    "durationSec": actual, "interactionId": res.get("interactionId")}
            takes.append(take)
            if many:
                try:
                    take.update(self._judge_take(studio, scene, take["clip"]))
                except Exception as e:
                    if isinstance(e, StopRun):
                        self._use_take(studio, scene, takes)
                        raise
                    take["judgeError"] = str(e)[:300]
                    studio.log(f"    take {k}: not judged: {e}")
        if not takes:
            studio.update_scene(scene["id"], {"videoStatus": "error", "videoError": str(error)})
            return
        self._use_take(studio, scene, takes)

    def _clip(self, studio, scene: dict, keyframe: str, target: int, refs: list[dict]) -> dict:
        """One clip of the beat: Omni (Paperwing's request, with the run's clip options), or the run's clip model
        through fal.ai with the same inputs."""
        p, c = studio.p, self.clips
        extra = {"heroic": True} if c["heroic"] else {}
        if self.clip_model:  # another video model through fal.ai (fal.py), with the same inputs
            return F.generate_scene_video(studio.ai.ledger, self.fal, self.clip_model, studio.path(keyframe),
                                          scene["motionPrompt"], target, p["styleProfile"],
                                          visual_prompt=scene["visualPrompt"], narration_text=scene["narrationText"],
                                          translation_text=scene.get("translationText"), language=p["language"],
                                          character_references=refs or None, **extra,
                                          **({"native": True} if c["native"] else {}),
                                          **({"restyle": lambda t: A.restyle(t, self.art_style)}
                                             if self.art_style else {}))
        return P.generate_scene_video(self.styled(studio.ai), studio.path(keyframe), scene["motionPrompt"], target,
                                      p["styleProfile"], visual_prompt=scene["visualPrompt"],
                                      narration_text=scene["narrationText"],
                                      translation_text=scene.get("translationText"), language=p["language"],
                                      character_references=refs or None, **extra)

    def _judge_take(self, studio, scene: dict, clip: str) -> dict:
        """One take checked as the automatic review checks a beat's clip (review.free_checks and the clip judge, whose
        call the ledger records): its verdict, the major problems in what the film shows, and how faithfully it
        performs the beat's direction (the judge's direction score)."""
        from . import review as R  # review imports nothing of the studio; here only when a run makes takes
        with studio.lock:
            project = copy.deepcopy(studio.p)
        s = next(x for x in project["scenes"] if x.get("id") == scene["id"])
        s["videoClipUrl"] = clip

        def file(rel):  # a pilot's pictures are the app's own (/src/...): the review opens files
            got = studio.path(rel)
            return got if got and not got.startswith("data:") and os.path.isfile(got) else None
        s["keyframeImage"] = file(s.get("keyframeImage"))
        for c in project.get("characters") or []:
            c["referenceSheetImage"] = file(c.get("referenceSheetImage"))
        free = R.free_checks(project, s, studio.out)
        judged = R.judge_clip(studio.ai, project, s, studio.out, free["visibleSec"])
        findings = R.free_findings(free) + judged["issues"]
        shown = [f for f in findings if f["severity"] == "major" and f["shown"]]
        return {"verdict": R.beat_verdict(findings), "majors": len(shown),
                "severe": sum(1 for f in shown if f["kind"] in TAKE_SEVERE), "direction": judged.get("direction"),
                "summary": judged.get("summary"),
                "findings": [f"{f['t']:g}s {f['severity']} {f['kind']}: {f['what']}" for f in findings if f["shown"]]}

    def _use_take(self, studio, scene: dict, takes: list[dict]):
        """The beat's clip from its takes: the one clip, or the best take (the fewest major problems a viewer cannot
        unsee, TAKE_SEVERE; then an ok verdict, the fewest major problems the film shows, and the direction followed
        best: still where the beat asks for stillness, not the most movement; an unjudged take ranks last), the rest
        kept in the scene's "videoTakes"."""
        def rank(t):
            judged = "verdict" in t
            return (judged, -t.get("severe", 0), t.get("verdict") == "ok", -t.get("majors", 0), t.get("direction") or 0)
        best = max(takes, key=rank)
        patch = {"videoClipUrl": best["clip"], "videoDurationSec": best["durationSec"],
                 "videoRenderedNarrationText": scene["narrationText"], "videoInteractionId": best["interactionId"],
                 "motionMode": "ai-video", "videoStatus": "ready", "videoError": None,
                 "videoTakes": None}  # one clip: an earlier run's takes no longer describe it
        if self.takes > 1:
            patch["videoTakes"] = [{**{k: v for k, v in t.items() if k != "interactionId"}, "chosen": t is best}
                                   for t in takes]
            n = takes.index(best) + 1
            studio.log(f"    take {n} of {len(takes)} chosen" + (
                f": {best['verdict']}, {best['majors']} major, direction {best.get('direction')}"
                if "verdict" in best else " (not judged)") + "".join(
                f"; take {i}: {t['verdict']}, {t['majors']} major, direction {t.get('direction')}" if "verdict" in t else
                f"; take {i}: not judged" for i, t in enumerate(takes, 1) if t is not best))
        studio.update_scene(scene["id"], patch)
