#!/usr/bin/env python3
"""facts.py <docs/stories/name.md> <manuscript.txt> --src <folder>: check a story file (references/facts.md).

Every quotation in the Facts table is in the source texts word for word (`…` marks a gap; spaces, line breaks, page
numbers and source notes in 〈〉【】 or [] don't count), the Lines table is the manuscript word for word, and every id
used exists. Prints the share of sentences with something of ours. Exit 1 when there is a problem."""
import argparse, pathlib, re, sys

NOTE = re.compile(r"〈[^〉]*〉|【[^】]*】|\[\d+\]")


def norm(s, notes=False):
    """Without spaces, quotation marks and, unless `notes`, the source notes set in its lines."""
    s = (s if notes else NOTE.sub("", s)).replace("’", "'").replace("‘", "'")
    return re.sub(r"[\s\u3000\u200b\ufeff_*]+|[“”„\"「」『』《》〈〉【】]", "", s)


def table(text, title):
    m = re.search(rf"^## {title}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        return None
    rows = [[c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", l.strip().strip("|"))]
            for l in m[1].splitlines() if l.strip().startswith("|")]
    return [r for r in rows[1:] if not all(re.fullmatch(r":?-+:?", c) for c in r)]


def check(story, manuscript, sources):
    bad = []
    facts, lines = table(story, "Facts"), table(story, "Lines")
    for title in ("Sources", "Characters", "Places and things", "Ours", "Left out", "Not what people remember"):
        if not re.search(rf"^## {title}\s*$", story, re.M):
            bad.append(f'no "## {title}" section')
    if not facts or not lines:
        return bad + ["no Facts or no Lines table"], 0, 0, 0
    src = norm("\n".join(sources)) + "\n" + norm("\n".join(sources), notes=True)
    ids = set()
    for r in facts:
        if len(r) != 4:
            bad.append(f"Facts row with {len(r)} cells: {' | '.join(r)[:80]}")
            continue
        if r[0] in ids:
            bad.append(f"{r[0]} is used twice")
        ids.add(r[0])
        parts = [norm(p, notes=True) for p in re.split(r"…+|\.\.\.", r[2])]
        parts = [p for p in parts if p]
        if not parts:
            bad.append(f"{r[0]} has no quotation")
        for p in parts:
            if p not in src:
                bad.append(f"{r[0]}: not in the sources: {p[:70]}")
    ours = 0
    for r in lines:
        if len(r) != 3:
            bad.append(f"Lines row with {len(r)} cells: {' | '.join(r)[:80]}")
            continue
        used = re.findall(r"\bF\d+[a-z]?\b", r[2].split("ours")[0])
        bad += [f"unknown {i} at: {r[1][:40]}" for i in used if i not in ids]
        if "ours" in r[2]:
            ours += 1
            if not re.search(r"ours: *\S", r[2]):
                bad.append(f"ours without a reason: {r[1][:40]}")
        elif not used:
            bad.append(f"no source and not ours: {r[1][:40]}")
    flat = lambda s: re.sub(r"\s+", "", s)
    a, b = flat("".join(r[1] for r in lines if len(r) == 3)), flat(manuscript)
    if a != b:
        k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        bad.append(f"Lines is not the manuscript, from: table {a[max(0, k-12):k+25]!r}, text {b[max(0, k-12):k+25]!r}")
    return bad, len(facts), len(lines), ours


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story"); ap.add_argument("manuscript"); ap.add_argument("--src", required=True)
    a = ap.parse_args()
    read = lambda p: pathlib.Path(p).read_text(encoding="utf-8")
    bad, f, n, ours = check(read(a.story), read(a.manuscript), [read(p) for p in sorted(pathlib.Path(a.src).glob("*.txt"))])
    for b in bad:
        print("!!", b)
    print(f"{f} facts, {n} lines: {n - ours} wholly from the book, {ours} with something of ours; {len(bad)} problem(s)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
