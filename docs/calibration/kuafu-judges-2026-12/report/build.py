"""Build the published calibration report page (report/index.html) from the record in this folder:
    python3 report/build.py . report/index.html"""
import json
import os
import sys

D = sys.argv[1]
OUT = sys.argv[2]


def load(n):
    with open(os.path.join(D, n), encoding="utf-8") as f:
        return json.load(f)


items, answers, pairs, rejudge = load("items.json"), load("answers.json"), load("pairs.json"), load("rejudge.json")
pi = {x["beat"]: x for x in items if x["part"] == "pair"}
si = {x["beat"]: x for x in items if x["part"] == "single"}
pj = {b["index"]: b for b in pairs["beats"]}
rj = {b["index"]: b for b in rejudge["beats"]}
beats = []
for b in sorted(si):
    op = None
    if b in pi:
        c = answers[f"p{b}"]["choice"]
        op = 0 if c == "same" else (1 if pi[b][c] == "final" else -1)
    cv = None
    if b in pi:
        s = pi[b]["storedClipJudge"]
        cv = (s["final"]["verdict"] == "ok") - (s["v1"]["verdict"] == "ok")
    fr = [j["verdict"] == "retake" for j in rj[b]["judgments"] if "verdict" in j]
    notes = [x for x in (answers.get(f"p{b}", {}).get("note", ""), answers[f"s{b}"].get("note", "")) if x]
    beats.append({
        "b": b, "line": si[b]["line"], "cap": si[b]["caption"],
        "op": op, "pref": pj[b]["preference"] if b in pj else None, "agree": pj[b]["agree"] if b in pj else None,
        "cv": cv, "os": answers[f"s{b}"]["choice"],
        "cs": si[b]["storedClipJudge"]["verdict"] == "retake", "fr": fr,
        "keep": [c["keepThis"] for c in pj[b]["calls"]] if b in pj else None,
        "notes": notes})
data = json.dumps(beats, ensure_ascii=False).replace("</", "<\\/")
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.html"), encoding="utf-8") as f:
    html = f.read()
html = html.replace("__DATA__", data).replace("__USD__", f"{pairs['usd'] + rejudge['usd']:.2f}")
with open(OUT, "w", encoding="utf-8") as f:
    f.write(html)
print(len(beats), "beats", len(html), "bytes")
