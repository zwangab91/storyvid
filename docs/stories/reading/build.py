#!/usr/bin/env python3
"""Build the owner's reading page of a batch of manuscripts: every script beside its translation, what is ours marked
(except a last scene the owner has settled: "unmarked" in films.json gives its first paragraph), the old book's words behind each sentence, and the questions only the owner can answer.

    python3 docs/stories/reading/build.py <out dir>

Reads films.json (order, titles, questions), cores.json (each story's cultural core, from docs/stories/cores/), docs/stories/<id>.md (Facts, Lines) and paperwing/runs/<id>_long_*.txt.
Writes index.html and one <id>.json a film."""
import html, json, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
cells = lambda l: [c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', l.strip()[1:-1])]


def section(s, name):
    a = s.index(f'\n## {name}'); b = s.find('\n## ', a + 5)
    return s[a:b if b > 0 else None]


def split(par, sents):
    """The manuscript's own slices (line breaks kept) for the sentences of the Lines table."""
    out, i = [], 0
    for t in sents:
        want = re.sub(r'\s+', '', t); j = i; got = 0
        while got < len(want):
            c = par[j]
            if not c.isspace():
                assert c == want[got], (par[max(0, j - 20):j + 20], t)
                got += 1
            j += 1
        while j < len(par) and par[j].isspace():
            j += 1
        out.append(par[i:j]); i = j
    assert not par[i:].strip(), par[i:]
    return out


def seconds(path):
    r = subprocess.run([sys.executable, ROOT / '.claude/skills/paperwing-long-film/scripts/storylen.py', path], capture_output=True, text=True).stdout
    return int(re.findall(r'~(\d+) s read aloud', r)[-1]), float(re.findall(r'predicted film ~([\d.]+) min', r)[-1])


D = json.loads((HERE / 'films.json').read_text()); CORES = json.loads((HERE / 'cores.json').read_text())
for f in D['films']:
    n, l = f['id'], f['lang']; o = 'en' if l == 'zh' else 'zh'
    s = (ROOT / f'docs/stories/{n}.md').read_text()
    main = ROOT / f'paperwing/runs/{n}_long_{l}.txt'
    P = main.read_text().strip().split('\n\n'); C = (ROOT / f'paperwing/runs/{n}_long_{l}.{o}.txt').read_text().strip().split('\n\n')
    assert len(P) == len(C), n
    rows = [cells(x) for x in section(s, 'Lines').split('\n') if re.match(r'^\| \d+', x)]
    facts = {c[0]: c[1:4] for c in (cells(x) for x in s.split('\n') if re.match(r'^\| F\d+[a-z]? \|', x))}
    used, paras, count = set(), [], [0, 0, 0]
    for i, (p, c) in enumerate(zip(P, C), 1):
        rr = [r for r in rows if int(re.match(r'\d+', r[0])[0]) == i]; ss = []
        for r, t in zip(rr, split(p, [r[1] for r in rr])):
            src, _, ours = r[2].partition('ours:')
            ids = list(dict.fromkeys(re.findall(r'F\d+[a-z]?', src))); ids = [x for x in ids if x in facts]; used |= set(ids)
            k = 0 if not ours else (1 if ids else 2)
            if i >= f.get('unmarked', 999): k, ours = 0, ''
            else: count[k] += 1
            ours = re.sub(r'\s*\((?:Ours|For the owner|see )[^)]*\)', '', ours).strip()
            ours = re.sub(r'\s*\(F\d+[a-z]?(?:, F\d+[a-z]?)*\)|, F\d+[a-z]?(?=[);,.]|$)|F\d+[a-z]?: ', '', ours)
            ours = ours[:1].upper() + ours[1:]
            ss.append([t, k, ids, ours])
        paras.append([ss, c])
    f['sec'], f['min'] = seconds(main); f['count'] = count; f['core'] = CORES.get(n)
    clean = lambda t: re.sub(r'\*\*|`|^(?:Left out|Against the film): |\s*\(for the pictures only\)|, F\d+[a-z]?(?=[);,.]|$)|\s*\(F\d+[a-z]?\)', '', t)
    (OUT / f'{n}.json').write_text(json.dumps({'p': paras, 'f': {k: [clean(x) for x in v] for k, v in facts.items() if k in used}}, ensure_ascii=False, separators=(',', ':')))
    print(f"{f['n']:>2} {n:18} {f['min']} min  book {count[0]} partly {count[1]} ours {count[2]}")
page = (HERE / 'page.html').read_text()
assert page.count('/*DATA*/') == 1
(OUT / 'index.html').write_text(page.replace('/*DATA*/', json.dumps(D, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')))
