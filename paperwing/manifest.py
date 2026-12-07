"""Run the Paperwing port from an asset manifest ("kind": "paperwing"), as storyvid's "Generate assets" workflow does.

    {
      "kind": "paperwing",
      "pilot": "pilot-jingwei",                       # one of Paperwing's pilots, with its own storyboard
      "custom": {"title": "...", "nativeTitle": "...", "language": "en", "source": "tortoise_and_hare.txt"},
      "mode": "fresh-rebuild",                        # Auto Produce mode: "smart-complete" (default) keeps a pilot's
                                                      # storyboard; "fresh-rebuild" re-runs the Director on the
                                                      # manuscript and makes everything new (first run only)
      "budget_usd": 12,                               # stop starting paid calls past this spend (required)
      "minutes": 150,                                 # ... or after this long, so the run can save and be resumed
                                                      # (required; PAPERWING_MINUTES overrides it)
      "export": true,                                 # render the film (WebM as Paperwing exports it, plus MP4)
      "dub": ["en"]                                   # optional: after the main stages, record each listed audio
                                                      # locale's One-Take narration over the same picture and export
                                                      # it as master_<locale>.webm/.mp4; an entry may also be
                                                      # {"locale": "en", "voice": "Puck"}
    }

Give either "pilot" or "custom" ("source" is relative to the manifest). A paid run needs "budget_usd" and "minutes",
both above 0 (a dry run only warns without them). The output folder holds project.json, media/,
spend.json and the film; running the manifest again resumes and pays only for what is missing (a fresh rebuild that
stopped part-way continues as "smart-complete", so nothing already made is paid for twice; a dub whose every beat is
already recorded is not recorded again).

PAPERWING_STAGES (environment; the workflow's `stages` input) limits a run to some of Auto Produce's stages, e.g.
"storyboard voices sheets keyframes music" (the studio's Make pictures) or "videos" (Make clips). Unset, a run is
Auto Produce's whole order, exactly as Paperwing runs it; set, the chosen stages still run in that order and the rest
are skipped (a deviation the studio asks for, off unless set: docs/ARCHITECTURE.md, "Deviations"). A story that has no
storyboard yet (a new custom story's one placeholder beat) refuses stages without "storyboard". A fresh rebuild of
stages without "storyboard" is recorded in the project once it starts paying, so a re-run continues as
"smart-complete"; the first run that includes the storyboard still rebuilds it.
"""
from __future__ import annotations

import json
import os
import time

import math

from .genai import Client, Ledger, StopRun
from .locales import LOCALES, get_project_audio_locale, is_locale_recorded
from .measure import estimate_speech_seconds
from .studio import MODES, STAGES, Studio, custom_project, is_placeholder_custom_storyboard, now_ms, pilot_project, \
    run as run_studio


class ManifestError(Exception):
    pass


def stages_from_env(env=None) -> tuple[str, ...] | None:
    """PAPERWING_STAGES as Auto Produce stages in Paperwing's order, or None (all of them, unchanged)."""
    raw = ((env if env is not None else os.environ).get("PAPERWING_STAGES") or "").replace(",", " ").split()
    if not raw:
        return None
    bad = [x for x in raw if x not in STAGES]
    if bad:
        raise ManifestError(f"PAPERWING_STAGES: unknown stage {', '.join(bad)} (stages: {', '.join(STAGES)})")
    return tuple(s for s in STAGES if s in raw)


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    if m.get("kind") != "paperwing":
        raise ManifestError("not a paperwing manifest")
    if bool(m.get("pilot")) == bool(m.get("custom")):
        raise ManifestError('give exactly one of "pilot" or "custom"')
    if m.get("mode", "smart-complete") not in MODES:
        raise ManifestError(f'"mode" must be one of {list(MODES)}')
    m["_dir"] = os.path.dirname(os.path.abspath(path))
    m["_dub"] = dubs(m)
    return m


def caps(m: dict, env=None) -> tuple[float, float]:
    """-> (budget_usd, minutes) for a paid run: the manifest's spend cap and time limit (PAPERWING_MINUTES overrides
    the time limit). Both must be numbers above 0; without them a run would start paid calls with no cap."""
    def positive(field: str, v, where: str = "the manifest"):
        if v is None:
            raise ManifestError(f'{where} has no "{field}": a paid run needs a spend cap ("budget_usd") and a time '
                                f'limit ("minutes"), both above 0')
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v < float("inf"):
            raise ManifestError(f'"{field}" must be a number above 0 (got {v!r} in {where})')
        return float(v)
    budget = positive("budget_usd", m.get("budget_usd"))
    minutes = positive("minutes", m.get("minutes"))
    override = ((env if env is not None else os.environ).get("PAPERWING_MINUTES") or "").strip()
    if override:
        try:
            value = float(override)
        except ValueError:
            value = override
        minutes = positive("minutes", value, "PAPERWING_MINUTES")
    return budget, minutes


def base_locale(m: dict) -> str:
    """The language the film's picture is made in: the pilot's, or the custom story's."""
    return pilot_project(m["pilot"])["language"] if m.get("pilot") else m["custom"].get("language", "en")


def dubs(m: dict) -> list[dict]:
    """The manifest's "dub" entries as [{"locale", "voice"}]."""
    raw = m.get("dub") or []
    if not isinstance(raw, list):
        raise ManifestError('"dub" must be a list of locales, e.g. ["en"]')
    out, base = [], base_locale(m)
    for d in raw:
        d = {"locale": d} if isinstance(d, str) else dict(d) if isinstance(d, dict) else {}
        loc = d.get("locale")
        if loc not in LOCALES:
            raise ManifestError(f'"dub" locales must be among {list(LOCALES)}')
        if loc == base:
            raise ManifestError(f'"dub": {loc} is the language the film is made in')
        if any(o["locale"] == loc for o in out):
            raise ManifestError(f'"dub": {loc} is listed twice')
        out.append({"locale": loc, "voice": d.get("voice")})
    return out


def new_project(m: dict) -> dict:
    if m.get("pilot"):
        return pilot_project(m["pilot"])
    c = m["custom"]
    with open(os.path.join(m["_dir"], c["source"]), encoding="utf-8") as f:
        text = f.read().strip()
    return custom_project(c["title"], c.get("nativeTitle") or c["title"], c.get("language", "en"), text)


def run_mode(m: dict, project: dict, stages=None) -> str:
    """The manifest's Auto Produce mode for a run of these stages (None: all): a fresh rebuild happens once per output
    folder. The project records it (`autoProduce`) when the rebuilt storyboard lands, or, for a run whose stages leave
    out the storyboard, as soon as that run starts paying; later runs continue as "smart-complete". A fresh pass that
    left out the storyboard does not count for a run that includes it: that run still has the Director rebuild it."""
    mode = m.get("mode", "smart-complete")
    done = project.get("autoProduce") or {}
    if mode == "fresh-rebuild" and done.get("mode") == "fresh-rebuild":
        if "storyboardAt" in done or "storyboard" not in (stages or STAGES):
            return "smart-complete"
    return mode


def needs_storyboard(project: dict) -> bool:
    """No storyboard yet: no beats, or a new custom story's one placeholder beat (Auto Produce's own test)."""
    return not project.get("scenes") or is_placeholder_custom_storyboard(project)


def _record_fresh_pass(studio: Studio, ledger: Ledger, stages) -> None:
    """A fresh rebuild of stages without the storyboard: record it in the project with the run's first paid call, so a
    re-run of the manifest continues as "smart-complete" instead of paying for every asset of those stages again."""
    def mark(_rec):
        if (studio.p.get("autoProduce") or {}).get("mode") != "fresh-rebuild":
            studio.p["autoProduce"] = {"mode": "fresh-rebuild", "stages": list(stages), "startedAt": now_ms()}
            studio.save()
    ledger.on_record = mark


DUB_CHAPTER_USD = 0.11  # one One-Take chapter: a TTS take (~$0.01 seen) and its alignment pass (~$0.015), with room
                       # for pickups; no image or video calls


def estimate(project: dict, mode: str = "smart-complete", dub: list | tuple = ()) -> dict:
    lang = project["language"]
    storyboard = mode == "fresh-rebuild" or not project.get("isPilot")
    if not storyboard:
        secs = [estimate_speech_seconds(s["narrationText"], lang) for s in project["scenes"]]
    else:  # the Director aims at 5–8 beats of 6–10 s (more for a long manuscript)
        total = estimate_speech_seconds(project["sourceText"], lang)
        secs = [8.0] * max(5, round(total / 8.0))
    video = sum(min(15, s + 1) for s in secs)
    images = len(secs) + len(project.get("characters") or []) + (3 if storyboard else 0)
    usd = video * 12.0 * 5792 / 1e6 + images * 0.045 + 0.6 + 0.12
    # a dub is one One-Take session per locale: chapters of <= 6 beats / ~55 s, TTS + alignment only
    chapters = max(math.ceil(len(secs) / 6), math.ceil(sum(secs) / 55), 1)
    dub_usd = len(dub) * chapters * DUB_CHAPTER_USD
    return {"beats": len(secs), "video_seconds": round(video), "images": images, "dub_usd": round(dub_usd, 2),
            "usd": round(usd + dub_usd, 2)}


def run(manifest_path: str, out_dir: str, dry_run: bool = False, api_key: str | None = None, log=print) -> dict:
    m = load(manifest_path)
    os.makedirs(out_dir, exist_ok=True)
    pj = os.path.join(out_dir, "project.json")
    fresh = not os.path.isfile(pj)
    project = new_project(m) if fresh else json.load(open(pj, encoding="utf-8"))
    stages = stages_from_env()
    if stages and "storyboard" not in stages and needs_storyboard(project):
        raise ManifestError(f"{project['title']} has no storyboard yet, so the stages {' '.join(stages)} have nothing "
                            f"to work on: run the storyboard stage first (the studio's Make pictures)")
    mode = run_mode(m, project, stages)
    est = estimate(project, mode, m["_dub"])
    try:
        budget, minutes = caps(m)
        capped = None
    except ManifestError as e:
        budget, minutes, capped = None, None, e
    log(f"[paperwing] {project['title']} ({project['nativeTitle']}), {'pilot ' + project['id'] if project.get('isPilot') else 'custom story'}, {mode}: "
        f"about {est['beats']} beats, {est['video_seconds']} s of Omni video, {est['images']} images"
        + (f", {'/'.join(d['locale'] for d in m['_dub'])} dub (~${est['dub_usd']:.2f})" if m["_dub"] else "")
        + f"; estimated ${est['usd']:.2f}" + (f", budget ${budget:.2f}" if budget else "")
        + (f"; stages: {' '.join(stages)} only" if stages else ""))
    if dry_run:
        if capped:
            log(f"[paperwing] warning: {capped}; a paid run of this manifest is refused")
        return {"estimated_usd": est["usd"], "spent_usd": 0.0}
    if capped:
        raise capped
    ledger = Ledger(os.path.join(out_dir, "spend.json"), budget, time.time() + minutes * 60)
    before = ledger.total
    ai = Client(api_key=api_key, ledger=ledger, log=log)  # no retries, as Paperwing: a re-run is the retry
    studio = Studio(project, out_dir, ai, log) if fresh else Studio.open(out_dir, ai, log)
    if mode == "fresh-rebuild" and stages and "storyboard" not in stages:
        _record_fresh_pass(studio, ledger, stages)
    base = base_locale(m)
    if get_project_audio_locale(studio.p) != base:  # a run that stopped mid-dub: the picture's own locale first
        log(f"[paperwing] switching audio back to {base}")
        studio.switch_audio_locale(base)
    stopped = None
    try:
        if stages:
            run_studio(studio, stages=stages, mode=mode)
        else:
            run_studio(studio, mode=mode)
    except StopRun as e:
        stopped = str(e)
        log(f"[paperwing] stopped: {e}. Run the manifest again to continue.")
    p = studio.p
    done = all(s.get("videoClipUrl") for s in p["scenes"])
    log(f"[paperwing] {len(p['scenes'])} beats, {sum(1 for s in p['scenes'] if s.get('videoClipUrl'))} clips; "
        f"spent ${ledger.total - before:.2f} this run, ${ledger.total:.2f} in all")
    slug = p["slug"]
    failed = []  # (film, error) for every export that failed
    if m.get("export", True) and done:  # free, so also after a budget or time stop once every beat has its clip
        _export(studio, None, f"{slug}.webm", f"{slug}.mp4", log, failed)
    dubbed = []
    for d in m["_dub"] if not stopped and (not stages or "videos" in stages) else []:
        try:  # AudioLocaleSwitcher: the dub's One-Take only (TTS + alignment); the picture stays as it is
            studio.dub(d["locale"], voice=d["voice"])
        except StopRun as e:
            stopped = str(e)
            log(f"[paperwing] stopped during the {d['locale']} dub: {e}. Run the manifest again to continue.")
            break
        dubbed.append(d["locale"])
        if m.get("export", True) and done:
            _export(studio, d["locale"], f"master_{d['locale']}.webm", f"master_{d['locale']}.mp4", log, failed)
    if dubbed:
        log(f"[paperwing] dub {', '.join(dubbed)}: spent ${ledger.total - before:.2f} this run in all")
    if failed:
        report_failed_exports(failed, out_dir, log)
    return {"estimated_usd": est["usd"], "spent_usd": round(ledger.total - before, 4), "stopped": stopped,
            "dubbed": dubbed, "export_failed": [f"{name}: {err}" for name, err in failed]}


def _export(studio: Studio, locale: str | None, webm: str, mp4: str, log, failed: list | None = None):
    """Export Story Film for one audio locale (StageScreeningRoom names a locale's film master_<locale>), leaving the
    project in the locale it was in. A failure is logged and added to `failed`, not raised, so the run carries on and
    saves everything; manifest.run reports it at the end (report_failed_exports) and the run command then fails."""
    from . import cinema
    base = get_project_audio_locale(studio.p)
    try:
        if locale and locale != base:
            studio.switch_audio_locale(locale)
            if not is_locale_recorded(studio.p):
                log(f"[paperwing] {locale}: not every beat is recorded; no master_{locale} film")
                return
        cinema.export_story_film(studio.out, os.path.join(studio.out, webm), os.path.join(studio.out, mp4), log)
    except Exception as e:
        log(f"[paperwing] export failed: {e}")
        if failed is not None:
            failed.append((webm, str(e) or type(e).__name__))
    finally:
        if get_project_audio_locale(studio.p) != base:
            studio.switch_audio_locale(base)


def report_failed_exports(failed: list[tuple[str, str]], out_dir: str, log, env=None):
    """Make failed exports visible in GitHub Actions: an error annotation per film (in the log, where Actions reads
    workflow commands) and a section in the step summary ($GITHUB_STEP_SUMMARY) when there is one."""
    env = env if env is not None else os.environ

    def command_text(text: str) -> str:  # a workflow command's message is one line, with these escaped
        return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    for name, err in failed:
        log(f"::error title=Paperwing export failed::{command_text(f'{name} was not rendered: {err}')}")
    summary = env.get("GITHUB_STEP_SUMMARY")
    if summary:
        lines = ["### Paperwing: the film was not rendered", ""]
        lines += [f"- `{name}`: {err}".replace("\n", " ") for name, err in failed]
        lines += ["", f"The paid work is saved; render it again with `python -m paperwing export {out_dir}`.", ""]
        try:
            with open(summary, "a", encoding="utf-8") as f:
                f.write("\n".join(lines))
        except OSError as e:
            log(f"[paperwing] could not write the step summary: {e}")
