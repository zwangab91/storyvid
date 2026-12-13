"""A round's plan from a version's automatic review: what the film judge and the clip judges found, by beat, with a
first move for each failing beat. Read it, then look at the contact strips before deciding anything.

    python3 -I .claude/skills/paperwing-long-film/scripts/triage.py <pulled version dir> [--before <older dir>]

<dir> is a folder `python -m paperwing.store ... pull` wrote (project.json + review.json; --no-media is enough).
--before compares two versions beat by beat: which new takes fixed a beat, which made it worse (put the old take back
with task=take), which did not change.
"""
import json
import sys
from pathlib import Path

# The first move for a failing clip, by the kind of its worst finding (from experiments/kuafu-long, rounds 1-15;
# references/directing.md has the wording that worked). Order = priority when a clip has several kinds.
MOVES = [
    ("sheet", "retake once (Omni pasted the character sheet; usually chance). Again: fewer characters in the motion"),
    ("extra-character", "group drawn from one sheet? visual: list each person's distinct features. Else retake"),
    ("identity", "visual: give each member of a group distinct features; keep the hero's sheet descriptors"),
    ("keyframe", "visual: draw the pose BEFORE the action; motion: 'Starting from <the keyframe's pose> ...'"),
    ("cut", "retake once (a cut inside the shot is chance). Again: one action that ends in a held pose"),
    ("prop", "motion: '<prop> stays in the same hand' (never name left/right); match the prop in neighbours' keyframes"),
    ("anatomy", "retake once. Again: a simpler action, fewer limbs crossing"),
    ("direction", "motion: ask for the shot Omni makes anyway (travel: camera tracks, or toward/away from camera)"),
    ("motion", "motion: one clear action that ends in a held pose; travel: tracking shot"),
    ("text", "visual/motion: no signs, writing or symbols"),
    ("other", "read the finding; often a negation helps ('there is only ever one sun')"),
]
ORDER = {k: i for i, (k, _) in enumerate(MOVES)}


def load(d):
    d = Path(d)
    rv = json.loads((d / "review.json").read_text(encoding="utf-8"))
    pj = json.loads((d / "project.json").read_text(encoding="utf-8")) if (d / "project.json").exists() else {}
    scenes = {int(s["index"]): s for s in pj.get("scenes") or []}
    return rv, scenes


def majors(b):
    return [f for f in b.get("findings") or [] if f.get("severity") == "major" and f.get("shown", True)]


def cut(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n - 1] + "…"


def report(d):
    rv, scenes = load(d)
    film = rv.get("film") or {}
    print(f"== {d}")
    print(cut(rv.get("summary"), 300))
    if film.get("minutes"):
        print(f"film {film['minutes']:.2f} min (target {film.get('target')}), loudness {film.get('loudness')} LUFS, "
              f"true peak {film.get('peak')} dBFS; review ${rv.get('usd') or 0:.2f}")
    print("scores:", rv.get("scores"))
    fj = film.get("judge") or {}
    if fj.get("scores"):
        print("\nFILM JUDGE (the bar: 4+ on all eight, no major issue)")
        for k, v in fj["scores"].items():
            print(f"  {k:10s} {v.get('score')}  {cut(v.get('why'), 150)}")
    issues = sorted(fj.get("issues") or [], key=lambda x: (x.get("severity") != "major", x.get("t") or 0))
    free = [f for f in film.get("findings") or [] if f.get("kind") != "duration" or f.get("severity") == "major"]
    if issues or free:
        print("\nFILM ISSUES (continuity/transition between beats -> cut fixes; see SKILL.md, Phase 5)")
        for x in issues + free:
            t = f"{x['t']:.0f}s" if isinstance(x.get("t"), (int, float)) else "  - "
            print(f"  {x.get('severity', ''):5s} {t:>5s} b{x.get('beat') or '-'} {x.get('kind'):10s} {cut(x.get('what'), 150)}")
    story = rv.get("story") or {}
    voice = rv.get("narration") or {}
    wrong = [r for r in voice.get("readings") or [] if not r.get("ok")]
    if story.get("issues") or wrong:
        print("\nSTORY AND VOICE (lines -> manifest \"lines\"; names -> \"pronunciation\")")
        for x in story.get("issues") or []:
            print(f"  {x.get('severity', ''):5s} b{x.get('beat') or '-'} {x.get('kind'):12s} {cut(x.get('what'), 140)}")
        for r in wrong:
            print(f"  voice b{r['beat']} {r['term']}: heard {r['heard']}, expected {r['expected']}")
    beats = rv.get("beats") or []
    bad = [b for b in beats if b.get("verdict") == "retake"]
    blind = [b for b in beats if b not in bad and unjudged(b)]
    print(f"\nCLIPS: {len(beats) - len(bad) - len(blind)} ok, {len(bad)} retake"
          + (f", {len(blind)} not judged (the judge's call failed: look at their frames): "
             + " ".join(str(b["index"]) for b in blind) if blind else ""))
    for b in bad:
        i = int(b["index"])
        ms = majors(b)
        kinds = sorted({f["kind"] for f in ms}, key=lambda k: ORDER.get(k, 99))
        j = b.get("judge") or {}
        op = (b.get("free") or {}).get("opening") or {}
        s = scenes.get(i, {})
        print(f"  b{i:<3d} dir={j.get('direction', '-')} open={op.get('likeness', '-')}  {cut(s.get('narrationText') or b.get('title'), 40)}")
        for f in ms:
            print(f"        {f['kind']}@{f.get('t')}: {cut(f.get('what'), 130)}")
        if kinds:
            print(f"     -> {dict(MOVES).get(kinds[0], MOVES[-1][1])}")
    print("\nretake candidates:", " ".join(str(b["index"]) for b in bad))
    return rv


def unjudged(b):
    """A clip the paid judge was asked about but did not answer (a refused call, e.g. a 429 spending cap): its
    verdict rests on the free checks alone, so "ok" means only that those found nothing."""
    j = b.get("judge")
    return isinstance(j, dict) and "error" in j


def compare(old_dir, new_dir):
    if not (Path(old_dir) / "review.json").exists():  # e.g. a version never rendered (clips missing): no review
        print(f"\n== {old_dir} has no review.json (never reviewed): compare its takes with {new_dir}'s by their frames")
        return
    old, _ = load(old_dir)
    new, _ = load(new_dir)
    ob = {int(b["index"]): b for b in old.get("beats") or []}
    better, worse, same, blind = [], [], [], []
    for b in new.get("beats") or []:
        i = int(b["index"])
        o = ob.get(i)
        if not o or o.get("clipSha") == b.get("clipSha"):
            continue
        a, z = len(majors(o)), len(majors(b))
        row = f"b{i}: {o.get('verdict')}({a} major) -> {b.get('verdict')}({z} major)"
        if unjudged(o) or unjudged(b):  # a failed judge call found nothing: no basis for better or worse
            blind.append((i, row + f" (judge failed on the {'old' if unjudged(o) else 'new'} take)"))
            continue
        (better if z < a else worse if z > a or (o.get("verdict") == "ok" and b.get("verdict") == "retake") else same).append((i, row))
    print(f"\n== new takes in {new_dir} against {old_dir}")
    for name, rows in (("better", better), ("worse: put the old take back (task=take)", worse), ("no better", same),
                       ("not comparable: compare their frames", blind)):
        print(f"{name}: {len(rows)}")
        for _, r in rows:
            print("   ", r)
    of, nf = (old.get("film") or {}).get("judge") or {}, (new.get("film") or {}).get("judge") or {}
    if of.get("scores") and nf.get("scores"):
        print("film judge:", " ".join(f"{k} {of['scores'][k]['score']}->{nf['scores'][k]['score']}"
                                       for k in nf["scores"] if k in of["scores"]),
              "(the film judge varies about ±1 between near-identical cuts)")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    before = None
    if "--before" in a:
        i = a.index("--before")
        before = a[i + 1]
        del a[i:i + 2]
    report(a[0])
    if before:
        compare(before, a[0])
