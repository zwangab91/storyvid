"""After several rounds: each beat's best take across versions, by its review, and the `task=take` picks that put the
best ones back. Free to run; the take task itself is free; the next run renders the film with them.

    python -m paperwing.store --studio https://paperwing-studio.vercel.app pull experiments/<id>@N <root>/N --no-media
    python3 -I .claude/skills/paperwing-long-film/scripts/besttakes.py <root>/1 <root>/2 ... [--since 10,12:6] [--why]

Each folder is one pulled version, named by its version number. A take is a beat's clip (clipSha); its rank is the
judges' findings the viewer would see: severe ones first (the sheet pasted in, an extra or off-model character,
anatomy, a cut), then other visible majors (props, direction, motion), then all majors, then the judge's direction
score. --since 10,12:6 counts beats 10 and 12's takes only from version 6 on: use it for beats whose line, picture or
direction changed there (an older take belongs to the old keyframe or line and must not come back). --why prints the
findings and motion prompt of each pick.

Read the picks before putting them back: a better-scored old take may belong to a keyframe you redrew on purpose,
or have a fault the judge missed. Kuafu's final cut mixed takes from 15 versions.
"""
import json
import os
import sys

SEVERE = ("sheet", "extra-character", "identity", "anatomy", "cut")
VIS = SEVERE + ("prop", "other", "direction", "motion")  # majors a viewer sees ("keyframe": the keyframe is never shown)


def main(argv):
    args, since, why = list(argv), {}, False
    if "--why" in args:
        args.remove("--why")
        why = True
    while "--since" in args:
        i = args.index("--since")
        beats, v = args[i + 1].split(":")
        del args[i:i + 2]
        for b in beats.split(","):
            since[int(b)] = int(v)
    if not args:
        sys.exit(__doc__)
    takes, where = {}, {}
    for d in sorted(args, key=lambda p: int(os.path.basename(p.rstrip("/")))):
        v = os.path.basename(d.rstrip("/"))
        with open(os.path.join(d, "review.json"), encoding="utf-8") as f:
            r = json.load(f)
        for b in r["beats"]:
            if int(v) < since.get(b["index"], 0):
                continue
            sha = b.get("clipSha")
            maj = [f for f in b.get("findings") or [] if f.get("severity") == "major" and f.get("shown", True)]
            info = {"v": v, "severe": sum(f["kind"] in SEVERE for f in maj), "vis": sum(f["kind"] in VIS for f in maj),
                    "majors": len(maj), "dir": (b.get("judge") or {}).get("direction") or 0,
                    "what": "; ".join(f"{f['kind']}@{f['t']}" for f in maj), "maj": maj}
            takes.setdefault(b["index"], {}).setdefault(sha, info)  # first version that had this take
            where[(b["index"], v)] = d

    def rank(i):
        return (-i["severe"], -i["vis"], -i["majors"], i["dir"])

    need, picks = [], []
    for beat in sorted(takes):
        ts = sorted(takes[beat].values(), key=rank, reverse=True)
        best = ts[0]
        if best["vis"]:
            need.append(beat)
        picks.append((beat, best))
        others = "" if len(ts) == 1 else "   | others: " + ", ".join(
            f"v{t['v']}(sev{t['severe']} vis{t['vis']} d{t['dir']})" for t in ts[1:])
        print(f"b{beat:2d} {'OK ' if not best['vis'] else 'BAD'} best v{best['v']} sev={best['severe']} vis={best['vis']} "
              f"maj={best['majors']} dir={best['dir']} {best['what'][:60]}{others}")
    print("\nstill need a new direction or picture:", " ".join(map(str, need)), f"({len(need)})")
    print("picks (task=take retake input):", " ".join(f"{b}@{t['v']}" for b, t in picks))
    if why:
        for beat, t in picks:
            d = where[(beat, t["v"])]
            with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
                s = next(s for s in json.load(f)["scenes"] if int(s["index"]) == beat)
            print(f"\n== {beat}@{t['v']} {s.get('narrationText', '')[:40]}\n   motion: {s.get('motionPrompt', '')[:200]}")
            for f in t["maj"]:
                print(f"   {f['kind']}@{f['t']}: {f.get('what', '')[:160]}")


if __name__ == "__main__":
    main(sys.argv[1:])
