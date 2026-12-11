"""Rebuild the key (items.json in this folder: which take each page clip shows, and the clip judge's stored verdicts)
byte for byte, from the page and the two kuafu-long reviews in the bucket, and check page/clips.json against them.

    python -m paperwing.store --studio https://paperwing-studio.vercel.app pull --no-media experiments/kuafu-long@1 <v1>
    python -m paperwing.store --studio https://paperwing-studio.vercel.app pull --no-media \
        experiments/kuafu-long@27 <v27>
    python3 page/key.py --v1 <v1> --v27 <v27> [--out <file>]

Where each field comes from:
  * the items, their order and sides: page/items.json (page/build.py rebuilds it from the films);
  * which take a page clip shows, its source clip's sha256 and its seconds: page/clips.json. That file is checked
    here too: every source sha256 against the review that judged the clip; pageSeconds against that review's
    visibleSec (v1's review for v1, v27's for the final takes: v27 reviewed v26, the cut the page used); filmSeconds
    against v1's visibleSec, and for the final takes against rejudge.json's (the current cut, films/pw_kuafu_r3@13);
  * storedClipJudge: the review's verdict and the judge's direction score; for the final film's clips also the
    major findings, as worded.
No --studio needed where the bucket itself can be read. Exit 0 only if the key and clips.json both check out.
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
V1 = 'experiments/kuafu-long@1'


def load(*p):
    with open(os.path.join(*p), encoding='utf-8') as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--v1', required=True, help='a pull of experiments/kuafu-long@1 (review.json is enough)')
    ap.add_argument('--v27', required=True, help='a pull of experiments/kuafu-long@27 (review.json is enough)')
    ap.add_argument('--out', help='also write the rebuilt key here')
    a = ap.parse_args()

    asked = load(HERE, 'items.json')
    clips = load(HERE, 'clips.json')
    review = {v: {b['index']: b for b in load(d, 'review.json')['beats']} for v, d in (('v1', a.v1), ('v27', a.v27))}
    current = {b['index']: b for b in load(ROOT, 'rejudge.json')['beats']}

    bad = []
    for page, c in clips.items():
        i, first = c['beat'], c['version'] == V1
        r = review['v1' if first else 'v27'][i]
        film = r['free']['visibleSec'] if first else current[i]['visibleSec']
        if c['sourceSha256'] != r['clipSha'] or (not first and c['sourceSha256'] != current[i]['clipSha']):
            bad.append(f'{page}: its source clip is not the one the review judged')
        if (c['pageSeconds'], c['filmSeconds']) != (r['free']['visibleSec'], film):
            bad.append(f'{page}: seconds {c["pageSeconds"]}/{c["filmSeconds"]}, the reviews say '
                       f'{r["free"]["visibleSec"]}/{film}')

    def take(page):
        return 'v1' if clips[page]['version'] == V1 else 'final'

    def judged(b, majors):
        d = {'verdict': b['verdict'], 'direction': b['judge'].get('direction')}
        if majors:
            d['majors'] = [f['what'] for f in b['findings'] if f['severity'] == 'major']
        return d

    key = []
    for x in asked:
        i = x['beat']
        y = dict(id=x['id'], part=x['part'], beat=i, line=x['line'], caption=x['caption'])
        if x['part'] == 'pair':
            on = {take(x['left']): x['left'], take(x['right']): x['right']}
            y.update(left=take(x['left']), right=take(x['right']),
                     pageClips={'left': x['left'], 'right': x['right']},
                     clipSha={t: clips[on[t]]['sourceSha256'] for t in ('final', 'v1')},
                     storedClipJudge={'v1': judged(review['v1'][i], False), 'final': judged(review['v27'][i], False)},
                     filmSeconds={t: clips[on[t]]['filmSeconds'] for t in ('final', 'v1')},
                     pageSeconds={t: clips[on[t]]['pageSeconds'] for t in ('final', 'v1')})
        else:
            c = clips[x['clip']]
            y.update(shows=take(x['clip']), pageClip=x['clip'], clipSha=c['sourceSha256'],
                     storedClipJudge=judged(review['v27'][i], True), filmSeconds=c['filmSeconds'],
                     pageSeconds=c['pageSeconds'])
        key.append(y)
    text = json.dumps(key, ensure_ascii=False, indent=1).encode('utf-8')
    if a.out:
        with open(a.out, 'wb') as f:
            f.write(text)
    with open(os.path.join(ROOT, 'items.json'), 'rb') as f:
        same = hashlib.sha256(f.read()).hexdigest() == hashlib.sha256(text).hexdigest()
    print(f'page/clips.json: {len(clips) - len({b.split(":")[0] for b in bad})} of {len(clips)} clips agree with the '
          f'reviews; items.json: {"identical" if same else "DIFFERENT"} to the key rebuilt from them')
    for b in bad:
        print('  ' + b)
    return 0 if same and not bad else 1


if __name__ == '__main__':
    sys.exit(main())
