"""One film run on Google Cloud Run (docs/CLOUD_RUN.md): how every film is made.

The Cloud Run job `paperwing-run` runs this with its inputs in the environment (paperwing/cloudrun.py starts it):

    MANIFEST          a Paperwing manifest in paperwing/runs/ (baked into the image)
    AREA              films (the official film, default) or experiments
    EXPERIMENT        the experiment's id (AREA=experiments)
    FROM              an experiment's start: films/<id>[@N] (default: the film's latest version), experiments/<id>[@N],
                      new (from scratch), or new:films/<id>[@N] (from scratch, as a branch of that version)
    NOTE              what an experiment changes; kept with its version
    PAPERWING_STAGES  only these Auto Produce stages (empty: all, as Paperwing)
    PAPERWING_RETAKE  beats whose clips to make again, e.g. "8" (empty: none; paperwing/manifest.py)
    PAPERWING_REMAKE  what to make again for the whole film, e.g. "sheets keyframes" (empty: nothing;
                      paperwing/manifest.py)
    PAPERWING_CLIPS   how the clips are asked for: "heroic", "native" (with a "clip_model"), or both
                      (empty: the manifest's "clips", else Paperwing's request; paperwing/manifest.py). For
                      experiments only: none was adopted, and films use Paperwing's request (CLAUDE.md, Next)
    PAPERWING_REVIEW  "on": review the film when the run ends; "free": only the free checks; "only": review the film
                      as it is, nothing else; "again" / "pairs": ask the clip judge again / judge each clip beside
                      the "compare_with" version's, on the film as it is (empty: the manifest's "review";
                      paperwing/review.py)
    PAPERWING_BEATS   how many beats a new storyboard is asked for: 5-60, or "story" (the whole manuscript; empty: the
                      manifest's "beats", else Paperwing's "5 to 8"; paperwing/manifest.py)
    DRY_RUN           true: print the plan and estimate only
    NEW               true: the film (or the experiment's start) has nothing in the bucket yet, and that is intended
    GEMINI_API_KEY    from Secret Manager (the job's own setting; not an input)
    FAL_KEY           from Secret Manager when the repository has the secret FAL_KEY: a manifest's "clip_model", or an
                      "image_model" of "fal:<name>", asks fal.ai with it (paperwing/fal.py; not an input)

A run the studio starts (paperwing/webapp/runs.py: Auto Produce, or the Screening Room's MP4 export) names the film
instead of a manifest, since a story made in the studio has none:

    FILM              the film (AREA=films) or experiment (AREA=experiments) to work on, as the bucket has it
    BUDGET_USD        the most this run may spend (the run's ledger cap is what the film had spent, plus this)
    MINUTES           its time limit (default 150)
    MODE              Auto Produce's mode: smart-complete (default: Complete Missing Steps) or fresh-rebuild
    PAPERWING_PARALLEL  optional: the most paid steps at once (1-8; the manifest's "parallel"); absent, one at a time
    EXPORT_ONLY       true: render the film as it is (WebM and MP4), no paid call

The job writes a "film" manifest for it (paperwing/manifest.py) beside the run's folder, after loading the film.

It (1) loads the film: an unfinished checkpoint of the same target first (a run that died before
its save: nothing paid is paid for again), else the target's latest version, else an experiment's start, and for a
manifest whose "locked_cast" copies sheets from other films, each such version's record and that one sheet, beside the
film's folder (fetch_cast; a version, character or sheet the bucket lacks refuses the run); (2) runs
`python -m paperwing make` on the manifest while a watcher uploads each paid file as it lands; (3) saves the run as
one version, then makes the Library card's preview copy. A film with no version in the bucket is refused unless
NEW=true, so a typo in a manifest's name does not quietly start a film from scratch.
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import threading
import time

from . import cloudrun as C
from .gcs import StoreError
from .store import Store, link_only, open_store, parse_ref, ref_text


class Refused(Exception):
    pass


def log(msg: str):
    print(msg, flush=True)


def load(st: Store, inputs: dict, out: str) -> tuple[str, str, dict | None]:
    """Write what the run starts from into `out`. -> (area, film, base record or None)."""
    area, film = C.target_of(inputs)
    dry = inputs["DRY_RUN"] == "true"
    media = not dry
    renders = media and inputs.get("PAPERWING_REVIEW") == "only"  # the review judges the rendered film too
    new = inputs["NEW"] == "true"
    name = film if inputs.get("FILM") else os.path.basename(inputs["MANIFEST"])[:-len(".json")]
    os.makedirs(out, exist_ok=True)
    if st.resume(area, film, out, media=media) is not None:
        log(f"Carrying on from the checkpoint of a run of {ref_text(area, film)} that stopped before it was saved")
        return area, film, None
    n = st.latest_number(area, film)
    if n:
        log(f"Continuing {ref_text(area, film)} from version {n}")
        st.pull(area, film, out, n, media=media, renders=renders)
        return area, film, None
    if inputs.get("FILM"):
        raise Refused(f"{ref_text(area, film)} has no versions in the bucket: the studio runs a film it has saved")
    if area == "experiments" and inputs["FROM"] != "new":
        frm = inputs["FROM"] or f"films/{name}"
        fresh = frm.startswith("new:")  # from scratch, linked to that version so its Versions page shows it
        sa, sf, sv = parse_ref(frm[len("new:"):] if fresh else frm)
        latest = st.latest_number(sa, sf)
        if latest:
            v = sv or latest
            if fresh:
                rec = st.record(sa, sf, v)
                if rec is None:
                    raise Refused(f"{ref_text(sa, sf, v)} does not exist")
                log(f"Starting {ref_text(area, film)} from scratch, as a branch of {ref_text(sa, sf, v)}")
                return area, film, link_only(rec)
            log(f"Starting {ref_text(area, film)} from {ref_text(sa, sf, v)}")
            if st.pull(sa, sf, out, v, media=media, renders=renders) is None:
                raise Refused(f"{ref_text(sa, sf, v)} does not exist")
            return area, film, st.record(sa, sf, v)
        if not (new or dry or fresh):
            raise Refused(f"{ref_text(sa, sf)} has no versions in the bucket, so {ref_text(area, film)} would start from "
                          "scratch and pay for everything again. Check the name; to start from scratch on purpose, "
                          "run with FROM=new (or FROM=new:films/<id> to show it as a branch of a film).")
        log(f"{ref_text(sa, sf)} has no versions; {ref_text(area, film)} starts from scratch")
        return area, film, None
    if area == "films" and not (new or dry):
        raise Refused(f"{ref_text(area, film)} has no versions in the bucket, so this run would make it from scratch. "
                      "Check the manifest's name; for a new film, start the run with from=new (NEW=true).")
    log(f"{ref_text(area, film)} is new" + (" (a dry run: its estimate is for a film made from scratch)" if dry else ""))
    return area, film, None


def fetch_cast(st: Store, manifest: str, folder: str, dry: bool) -> str | None:
    """A manifest's "locked_cast" sheets from other films ("sheet_from"): each version's record and that one sheet (the
    record only in a dry run) into `folder`, beside the film's so the version does not keep it, for the run to copy in
    (manifest.fetch_locked_sheets; the make command finds them through PAPERWING_LOCKED_SHEETS). -> the folder, or None
    when the manifest copies no sheet. Raises Refused for a version, character or sheet the bucket does not have."""
    import json
    with open(manifest, encoding="utf-8") as f:
        m = json.load(f)
    if not m.get("locked_cast"):
        return None
    from .manifest import ManifestError, fetch_locked_sheets, locked_cast_from  # the pipeline, only when needed
    try:
        locked = locked_cast_from(m)
        if not any(e.get("sheet_from") for e in locked):
            return None
        fetch_locked_sheets(locked, st, folder, media=not dry, log=log)
    except ManifestError as e:
        raise Refused(str(e)) from None
    return folder


def film_manifest(inputs: dict, out: str, path: str) -> str:
    """Write the manifest of a run the studio started (FILM) to `path`: the film in `out` as it is, this run's budget on
    top of what the film had spent (its spend.json), the time limit, Auto Produce's mode, export or export only."""
    import json
    spent = 0.0
    try:
        with open(os.path.join(out, "spend.json"), encoding="utf-8") as f:
            spent = sum(float(c.get("usd") or 0) for c in json.load(f).get("calls") or [])
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    m = {"kind": "paperwing", "film": True, "minutes": int(inputs.get("MINUTES") or C.RUN_MINUTES), "export": True,
         "mode": inputs.get("MODE") or "smart-complete", "export_only": inputs.get("EXPORT_ONLY") == "true"}
    if inputs.get("BUDGET_USD"):
        m["budget_usd"] = round(spent + float(inputs["BUDGET_USD"]), 4)
        log(f"[job] this run may spend ${float(inputs['BUDGET_USD']):.2f} (the film had spent ${spent:.2f})")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=1)
    return path


def save(st: Store, out: str, area: str, film: str, base: dict | None, note: str) -> bool:
    """One version of the run (three tries), then the Library card's preview copy."""
    if not os.path.isfile(os.path.join(out, "project.json")):
        log("Nothing to save.")
        return True
    for attempt in (1, 2, 3):
        try:
            st.push(out, area, film, base=base, note=note or None)
            for h in st.history(area, film)[-5:]:
                log(f"  v{h['version']:<4} {h.get('saved', '')}  ${float(h.get('usd') or 0):.2f}  {h.get('what', '')}")
            try:
                from . import previews
                failed = previews.ensure(st, area, film, log=log)[1]
                if failed:
                    log(f"[job] no preview copy made for {', '.join(failed)}")
            except Exception as e:  # the card plays the film itself without it
                log(f"[job] no preview copy made for {ref_text(area, film)}: {e}")
            return True
        except StoreError as e:
            log(f"[job] could not save {ref_text(area, film)} (try {attempt}): {e.message}")
            time.sleep(attempt * 10)
    log(f"[job] error: could not save {ref_text(area, film)} to the bucket; its checkpoint keeps the paid files, and "
        "running the same inputs again carries on from it")
    return False


def main(env=None, st: Store | None = None, cloud=None, workdir: str | None = None, make_cmd=None) -> int:
    env = dict(os.environ if env is None else env)
    try:
        inputs = C.check_inputs(env)
    except ValueError as e:
        log(f"[job] error: {e}")
        return 2
    manifest = inputs["MANIFEST"]
    film_run = bool(inputs["FILM"])
    if not film_run:
        if not os.path.isfile(manifest):
            log(f"[job] error: no such manifest in this image: {manifest} (deploy the commit that has it)")
            return 2
        import json
        with open(manifest, encoding="utf-8") as f:
            if (json.load(f) or {}).get("kind") != "paperwing":
                log(f"[job] error: {manifest} is not a Paperwing manifest (\"kind\": \"paperwing\")")
                return 2
    dry = inputs["DRY_RUN"] == "true"
    if not dry and not env.get("GEMINI_API_KEY"):
        log("[job] error: GEMINI_API_KEY is not set (the job's secret gemini-api-key; scripts/setup_cloud_run.sh)")
        return 2
    st = st or open_store(log=log)
    area, film = C.target_of(inputs)
    log(f"[job] {manifest or 'the film as saved'} -> {ref_text(area, film)}" + (" (dry run)" if dry else "")
        + (f"; budget ${inputs['BUDGET_USD']}" if inputs["BUDGET_USD"] else "")
        + (f"; {inputs['MODE']}" if inputs["MODE"] else "") + ("; render only" if inputs["EXPORT_ONLY"] == "true" else "")
        + (f"; stages: {inputs['PAPERWING_STAGES']}" if inputs["PAPERWING_STAGES"] else "")
        + (f"; retake: beat {inputs['PAPERWING_RETAKE']}" if inputs["PAPERWING_RETAKE"] else "")
        + (f"; remake: {inputs['PAPERWING_REMAKE']}" if inputs.get("PAPERWING_REMAKE") else "")
        + (f"; clips: {inputs['PAPERWING_CLIPS']}" if inputs["PAPERWING_CLIPS"] else "")
        + (f"; review: {inputs['PAPERWING_REVIEW']}" if inputs["PAPERWING_REVIEW"] else "")
        + (f"; beats: {inputs['PAPERWING_BEATS']}" if inputs.get("PAPERWING_BEATS") else "")
        + (f"; parallel: {inputs['PAPERWING_PARALLEL'] or env.get('PAPERWING_PARALLEL')}"
           if inputs["PAPERWING_PARALLEL"] or env.get("PAPERWING_PARALLEL") else ""))
    if not dry:  # two runs saving the same film would both pay and then race to save
        try:
            cloud = cloud or C.CloudRun(creds=st.b.creds)
            others = cloud.active(area, film, exclude=env.get("CLOUD_RUN_EXECUTION"))
        except StoreError as e:
            others = []
            log(f"[job] could not check for other runs of {ref_text(area, film)} ({e.message}); carrying on")
        if others:
            log(f"[job] error: {ref_text(area, film)} is already being made by {others[0]['execution']} "
                f"({others[0]['url']}); wait for it, or cancel it")
            return 3
    work = workdir or tempfile.mkdtemp(prefix="paperwing-")
    out = os.path.join(work, "film", film if film_run else os.path.basename(manifest)[:-5])
    try:
        area, film, base = load(st, inputs, out)
        cast = None if film_run else \
            fetch_cast(st, manifest, os.path.join(work, "film", f".{os.path.basename(out)}.cast"), dry)
    except Refused as e:
        log(f"[job] error: {e}")
        return 3
    if film_run:  # beside the film's folder, so the version does not keep it
        manifest = film_manifest(inputs, out, os.path.join(work, "film", f".{film}.manifest.json"))
    cmd = make_cmd or [sys.executable, "-m", "paperwing", "make"]
    args = cmd + [manifest, "--out", out]
    child_env = {**env, "PAPERWING_STAGES": inputs["PAPERWING_STAGES"], "PAPERWING_RETAKE": inputs["PAPERWING_RETAKE"],
                 "PAPERWING_REMAKE": inputs.get("PAPERWING_REMAKE") or "",
                 "PAPERWING_CLIPS": inputs["PAPERWING_CLIPS"], "PAPERWING_REVIEW": inputs["PAPERWING_REVIEW"],
                 "PYTHONUNBUFFERED": "1"}
    if inputs["PAPERWING_PARALLEL"]:
        child_env["PAPERWING_PARALLEL"] = inputs["PAPERWING_PARALLEL"]
    if inputs.get("PAPERWING_BEATS"):  # unset: the manifest's own "beats"
        child_env["PAPERWING_BEATS"] = inputs["PAPERWING_BEATS"]
    child_env.pop("PAPERWING_LOCKED_SHEETS", None)
    if cast:  # the locked cast's sheets from other films, fetched above
        child_env["PAPERWING_LOCKED_SHEETS"] = cast
    if dry:
        return subprocess.call(args + ["--dry-run"], env=child_env)

    stop = threading.Event()
    watcher = threading.Thread(target=st.watch, args=(out, area, film, stop),
                               kwargs={"interval": float(env.get("PAPERWING_WATCH_SECONDS") or 30.0), "base": base},
                               daemon=True)
    watcher.start()
    child = subprocess.Popen(args, env=child_env)

    def stopping(signum, _frame):  # Cloud Run cancels with SIGTERM: stop the run; its checkpoint keeps the paid files
        log(f"[job] stopping (signal {signum}): saving what is there")
        try:
            child.terminate()
        except OSError:
            pass
    old = {sig: signal.signal(sig, stopping) for sig in (signal.SIGTERM, signal.SIGINT)}
    try:
        rc = child.wait()
    finally:
        for sig, h in old.items():
            signal.signal(sig, h)
        stop.set()
        watcher.join(timeout=300)
    saved = save(st, out, area, film, base, inputs["NOTE"])
    if rc:
        log(f"[job] the run ended with an error (exit {rc}); what it made is saved" if saved else
            f"[job] the run ended with an error (exit {rc})")
    return rc or (0 if saved else 1)


if __name__ == "__main__":
    sys.exit(main())
