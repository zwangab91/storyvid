"""Every number in README.md, computed from the files beside this script (no network, no paid calls):

  items.json    the 76 items the owner judged, unblinded: which side showed which take, the source clips' sha256, and
                the clip judge's stored verdict for each (from the kuafu-long review that judged that clip)
  answers.json  the owner's answers from the calibration page (choice, note, time)
  pairs.json    the pair judge (experiments/kuafu-judge-pairs v1: review=pairs, Kuafu v13 against kuafu-long@1)
  rejudge.json  the clip judge asked again, twice, about each of v13's 42 clips (experiments/kuafu-judge-again v1)

    python3 analyze.py > results.md
"""
import json
import os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


items, answers, pairs, rejudge = load("items.json"), load("answers.json"), load("pairs.json"), load("rejudge.json")
pair_items = {x["beat"]: x for x in items if x["part"] == "pair"}
single_items = {x["beat"]: x for x in items if x["part"] == "single"}
pj = {b["index"]: b for b in pairs["beats"]}
rj = {b["index"]: b for b in rejudge["beats"]}


def sign(x):
    return (x > 0) - (x < 0)


def owner_pair(beat):
    """+1: the owner prefers the final take (Kuafu v13), -1: the first take (kuafu-long v1), 0: about the same."""
    it, c = pair_items[beat], answers[f"p{beat}"]["choice"]
    return 0 if c == "same" else (1 if it[c] == "final" else -1)


def owner_single(beat):
    return answers[f"s{beat}"]["choice"]  # keep / retake / unsure


def fresh(beat):
    return [j for j in rj[beat]["judgments"] if "verdict" in j]


def pct(a, b):
    return f"{a}/{b} ({100 * a / b:.0f} %)" if b else f"{a}/0"


out = []
p = out.append

# ---------------------------------------------------------------- the owner's own calls
op = Counter(owner_pair(b) for b in pair_items)
os_ = Counter(owner_single(b) for b in single_items)
p("## 1. The owner's calls\n")
p(f"- Pairs ({len(pair_items)} beats whose clip changed between kuafu-long v1 and the final film): the final take is "
  f"better on {op[1]}, the first take on {op[-1]}, about the same on {op[0]}.")
p(f"- Single clips (the final film's {len(single_items)}): keep {os_['keep']}, remake {os_['retake']}, "
  f"unsure {os_['unsure']}. Remake: beats {sorted(b for b in single_items if owner_single(b) == 'retake')}.")
p(f"- Notes written: {sum(1 for a in answers.values() if a.get('note'))} of {len(answers)}.\n")

# ---------------------------------------------------------------- which take is better
p("## 2. Which take plays the beat better (the pairs)\n")
decisive = [b for b in sorted(pair_items) if owner_pair(b) != 0]
p(f"Scored on the {len(decisive)} pairs where the owner picked a side ({op[0]} 'about the same' left out).\n")
p("| Judge | Agrees with the owner | Disagrees | No preference |")
p("|---|---|---|---|")


def row(name, call):
    r = Counter()
    for b in decisive:
        c = call(b)
        r["none" if c in (0, None) else ("ok" if c == owner_pair(b) else "bad")] += 1
    p(f"| {name} | {r['ok']} | {r['bad']} | {r['none']} |")
    return r


def clip_verdicts(b):
    s = pair_items[b]["storedClipJudge"]
    return (s["final"]["verdict"] == "ok") - (s["v1"]["verdict"] == "ok")


def clip_direction(b):
    s = pair_items[b]["storedClipJudge"]
    return sign((s["final"]["direction"] or 0) - (s["v1"]["direction"] or 0))


row("Pair judge (both orders averaged)", lambda b: sign(pj[b]["preference"]))
row("Pair judge, only where both orders chose the same side",
    lambda b: sign(pj[b]["preference"]) if pj[b]["agree"] else None)
row("Pair judge, first call only (one call a beat)", lambda b: sign(pj[b]["calls"][0]["toward"]))
row("Clip judge, stored verdicts (passes one take, fails the other)", clip_verdicts)
row("Clip judge, stored direction score (1-5)", clip_direction)
row("Pair judge and clip judge verdicts, where both decide and agree",
    lambda b: clip_verdicts(b) if clip_verdicts(b) and clip_verdicts(b) == sign(pj[b]["preference"]) else None)
both_agree = [b for b in decisive if pj[b]["agree"]]
p("")
p(f"The pair judge's two orders chose the same side on {pct(sum(1 for b in pj if pj[b]['agree']), len(pj))} beats. "
  f"Position bias (mean answer toward the clip shown second, -2..+2): {pairs['summary']['positionBias']}.")
wrong = [b for b in decisive if sign(pj[b]["preference"]) not in (0, owner_pair(b))]
p(f"Beats where the pair judge chose against the owner: {wrong}.")
wrong_c = [b for b in decisive if clip_verdicts(b) and clip_verdicts(b) != owner_pair(b)]
p(f"Beats where the clip judge's verdicts chose against the owner: {wrong_c}.")
# Pair 20: the owner chose the first take, but the note praises the other clip ("Love the angle change in the right
# video"; the right was the final take). The answer stands as given; this line shows what a misclick would change.
flip = {20: -owner_pair(20)}


def tally(call):
    r = Counter()
    for b in decisive:
        c, o = call(b), flip.get(b, owner_pair(b))
        r["none" if c in (0, None) else ("ok" if c == o else "bad")] += 1
    return f"{r['ok']} agree, {r['bad']} disagree, {r['none']} no preference"


p(f"If pair 20 was a misclick: the owner prefers the final take on {op[1] + 1} and the first on {op[-1] - 1}; "
  f"pair judge {tally(lambda b: sign(pj[b]['preference']))}; clip judge verdicts {tally(clip_verdicts)}.\n")

# ---------------------------------------------------------------- would you remake this clip
p("## 3. Would you remake this clip (the final film's 42)\n")
p("A judge 'remakes' a clip when it reports a major problem in what the film shows. Precision: of the clips it would "
  "remake, how many the owner would. Recall: of the owner's remakes, how many it would.\n")
p("| Judge | Remakes | Both remake | Judge only | Owner only | Both keep | Agreement | Precision | Recall |")
p("|---|---|---|---|---|---|---|---|---|")
singles = [b for b in sorted(single_items) if owner_single(b) in ("keep", "retake")]


def table(name, says):
    c = Counter()
    for b in singles:
        j, o = says(b), owner_single(b) == "retake"
        if j is None:
            continue
        c[(j, o)] += 1
    tp, fp, fn, tn = c[(True, True)], c[(True, False)], c[(False, True)], c[(False, False)]
    n = tp + fp + fn + tn
    prec = f"{100 * tp / (tp + fp):.0f} %" if tp + fp else "-"
    rec = f"{100 * tp / (tp + fn):.0f} %" if tp + fn else "-"
    p(f"| {name} | {tp + fp} | {tp} | {fp} | {fn} | {tn} | {100 * (tp + tn) / n:.0f} % of {n} | {prec} | {rec} |")


def stored(b):
    return single_items[b]["storedClipJudge"]["verdict"] == "retake"


def rnd(r):
    return lambda b: next((j["verdict"] == "retake" for j in fresh(b) if j["round"] == r), None)


def votes(b):
    return [stored(b)] + [j["verdict"] == "retake" for j in fresh(b)]


def keep_calls(b):
    return [c["keepThis"] for c in pj[b]["calls"]] if b in pj else None


table("Clip judge, stored", stored)
table("Clip judge, fresh round 1", rnd(1))
table("Clip judge, fresh round 2", rnd(2))
table("Clip judge, majority of the three", lambda b: sum(votes(b)) >= 2)
table("Clip judge, all three say remake", lambda b: all(votes(b)))
table("Clip judge, any of the three says remake", lambda b: any(votes(b)))
table("Pair judge, 'would not keep' in both calls (34 beats)",
      lambda b: (not any(keep_calls(b))) if keep_calls(b) else None)
table("Pair judge, 'would not keep' in either call (34 beats)",
      lambda b: (not all(keep_calls(b))) if keep_calls(b) else None)
table("Remake nothing", lambda b: False)
p("")
dirs = {o: Counter(single_items[b]["storedClipJudge"]["direction"] for b in singles if owner_single(b) == o)
        for o in ("keep", "retake")}
for o, c in dirs.items():
    n = sum(c.values())
    p(f"- Stored direction score on the clips the owner would {o}: mean "
      f"{sum(k * v for k, v in c.items()) / n:.2f}, {dict(sorted(c.items()))}.")
p("")

# ---------------------------------------------------------------- repeatability
p("## 4. How steady the judges are\n")
st = rejudge["stability"]
three_way = [b for b in sorted(rj) if len(set(votes(b))) > 1]
longer = sorted(b for b in rj if rj[b]["visibleSec"] - single_items[b]["pageSeconds"] > 0.01)
stored_vs_r1 = [b for b in sorted(rj) if fresh(b) and stored(b) != (fresh(b)[0]["verdict"] == "retake")]
p(f"- Clip judge, the same clip asked twice afresh: the verdict changed on {pct(len(st['freshFlips']), st['beats'])} "
  f"({st['freshFlips']}); the direction score on {len(st['directionChanged'])} (by one point each); retakes per round "
  f"{st['retakes']}.")
p(f"- Clip judge, the stored judgment against the first fresh one: the verdict changed on "
  f"{pct(len(stored_vs_r1), len(rj))} ({stored_vs_r1}). Across all three judgments, {pct(len(three_way), len(rj))} "
  f"clips got both verdicts ({three_way}). The stored judgments (and the page) used the kuafu-long v27 cut; the fresh "
  f"ones the film's current cut, where the seam pause shows up to 0.8 s more of "
  f"{len(longer)} clips ({longer}), which can move a problem into what the film shows.")
kinds = Counter()
for b in rj:
    f = fresh(b)
    if len(f) >= 2:
        for k in set(f[0]["majors"]) ^ set(f[1]["majors"]):
            kinds[k] += 1
kinds = dict(sorted(kinds.items(), key=lambda kv: (-kv[1], kv[0])))  # the same order on every run
p(f"- Kinds of major finding reported in one fresh round only: {kinds}.")
p(f"- Pair judge: both orders chose the same side on {pct(sum(1 for b in pj if pj[b]['agree']), len(pj))}; where "
  f"they did, it matched the owner on {sum(1 for b in both_agree if sign(pj[b]['preference']) == owner_pair(b))} of "
  f"{len(both_agree)} decisive calls.\n")

# ---------------------------------------------------------------- per beat
p("## 5. Every beat\n")
p("Owner pair: F = the final take better, 1 = the first take better, = about the same. Pair judge: mean of the two "
  "orders toward the final take (-2..+2), * where the orders disagreed. Clip judge: stored verdict of v1 / final, "
  "then the two fresh verdicts of the final clip (R = remake, ok). Keep: the pair judge's 'keep the final clip' in its "
  "two calls.\n")
p("| Beat | Owner pair | Pair judge | Clip judge v1 / final | Fresh | Owner single | Keep | Owner's note |")
p("|---|---|---|---|---|---|---|---|")


def vv(v):
    return "R" if v == "retake" else "ok"


for b in sorted(single_items):
    pi = pair_items.get(b)
    o = {1: "F", -1: "1", 0: "="}[owner_pair(b)] if pi else ""
    pref = f"{pj[b]['preference']:+.1f}{'' if pj[b]['agree'] else '*'}" if b in pj else ""
    cj = (f"{vv(pi['storedClipJudge']['v1']['verdict'])} / " if pi else "– / ") + vv(
        single_items[b]["storedClipJudge"]["verdict"])
    fr = " ".join(vv(j["verdict"]) for j in fresh(b))
    keep = " ".join("y" if k else "n" for k in (keep_calls(b) or []))
    notes = "; ".join(x for x in (answers.get(f"p{b}", {}).get("note", ""), answers[f"s{b}"].get("note", "")) if x)
    notes = notes.replace("|", "/").replace("\n", " ")
    p(f"| {b} | {o} | {pref} | {cj} | {fr} | {owner_single(b)} | {keep} | {notes} |")

p("")
p(f"Spend: pair judge ${pairs['usd']:.2f}, clip judge asked again ${rejudge['usd']:.2f}, total "
  f"${pairs['usd'] + rejudge['usd']:.2f}.")
print("\n".join(out))
