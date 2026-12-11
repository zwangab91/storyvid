"""Assemble the answered questionnaire: the page as it was asked, its 76 clips, the owner's answers and the key.

    python3 record/build.py <clips dir> <out dir>

<clips dir> holds the page's 76 clips (clips/<name>.mp4, from page/build.py or a copy of the published page); each is
checked against page/clips.json. <out dir> gets the files of the private record page
(https://claude.ai/artifact/EQsoBBqrWwAcC7a61tYMuD):

  index.html   record/index.html: each item as it was asked, the owner's call and note, then which take was which
               and what the judges said; a log of all 76 below
  asked.html   page/index.html unchanged: the questionnaire exactly as the owner saw it (answers typed there now stay
               in that browser)
  items.json   page/items.json unchanged (what asked.html loads)
  record.json  the key: items.json + answers.json + the pair judge (pairs.json) + the clip judge (rejudge.json)
  clips/       the 76 clips
"""
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load(*p):
    with open(os.path.join(ROOT, *p), encoding='utf-8') as f:
        return json.load(f)


def main(clips_dir, out):
    asked = load('page', 'items.json')
    key = {x['id']: x for x in load('items.json')}
    answers = load('answers.json')
    pj = {b['index']: b for b in load('pairs.json')['beats']}
    rj = {b['index']: b for b in load('rejudge.json')['beats']}
    expected = load('page', 'clips.json')

    def take(toward):
        return 'final' if toward > 0 else 'v1' if toward < 0 else 'same'

    rec = []
    for n, a in enumerate(asked):
        k, b = key[a['id']], a['beat']
        r = dict(id=a['id'], part=a['part'], beat=b, line=a['line'], caption=a['caption'], answer=answers[a['id']])
        if a['part'] == 'pair':
            assert k['pageClips'] == {'left': a['left'], 'right': a['right']}
            p = pj[b]
            r.update(left=dict(clip=a['left'], take=k['left'], seconds=k['pageSeconds'][k['left']]),
                     right=dict(clip=a['right'], take=k['right'], seconds=k['pageSeconds'][k['right']]),
                     clipJudge=k['storedClipJudge'],
                     pairJudge=dict(prefers=take(p['preference']), preference=p['preference'], agree=p['agree'],
                                    calls=[dict(finalFirst=c['first'] == 'this', prefers=take(c['toward']),
                                                strength=abs(c['toward']), verdict=c['verdict'],
                                                decisive=c['decisive'], keepFinal=c['keepThis'], keepV1=c['keepOther'])
                                           for c in p['calls']]))
        else:
            assert k['pageClip'] == a['clip']
            r.update(clip=a['clip'], seconds=k['pageSeconds'], clipJudge=k['storedClipJudge'],
                     fresh=[dict(round=j['round'], verdict=j['verdict'], summary=j.get('summary'),
                                 majors=j.get('majors') or []) for j in rj[b]['judgments'] if 'verdict' in j],
                     pairJudgeKeeps=[c['keepThis'] for c in pj[b]['calls']] if b in pj else None)
        rec.append(r)

    os.makedirs(os.path.join(out, 'clips'), exist_ok=True)
    for page, want in expected.items():
        src = os.path.join(clips_dir, page)
        with open(src, 'rb') as f:
            if hashlib.sha256(f.read()).hexdigest() != want['sha256']:
                sys.exit(f'{src} is not the clip the page showed')
        shutil.copyfile(src, os.path.join(out, page))
    shutil.copyfile(os.path.join(HERE, 'index.html'), os.path.join(out, 'index.html'))
    shutil.copyfile(os.path.join(ROOT, 'page', 'index.html'), os.path.join(out, 'asked.html'))
    shutil.copyfile(os.path.join(ROOT, 'page', 'items.json'), os.path.join(out, 'items.json'))
    with open(os.path.join(out, 'record.json'), 'w', encoding='utf-8') as f:
        json.dump(rec, f, ensure_ascii=False)
    print(f'{len(rec)} items, {len(expected)} clips checked -> {out}')


if __name__ == '__main__':
    main(*sys.argv[1:3])
