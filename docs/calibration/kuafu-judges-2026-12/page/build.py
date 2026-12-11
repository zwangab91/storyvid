"""Rebuild the questionnaire page's 76 clips and its items.json, byte for byte, from the two film versions.

This is the build that made https://claude.ai/artifact/KYTGedPF1mWgmbKnYKdWyh on 2026-12-11, as one script (it ran
then as two steps: encode the clips as clips/a<beat>.mp4 and clips/f<beat>.mp4, then rename them to neutral names
so a file name could not tell which take is which). It needs the two versions' files, pulled from the bucket:

    python -m paperwing.store --studio https://paperwing-studio.vercel.app pull experiments/kuafu-long@1 <v1 dir>
    python -m paperwing.store --studio https://paperwing-studio.vercel.app pull films/pw_kuafu_r3@13 <final dir>
    python3 page/build.py --v1 <v1 dir> --final <final dir> --out <out dir>

("final" was read from experiments/kuafu-long@26, whose 42 clips and narration text are the same files as
films/pw_kuafu_r3@13's; v13 only changed three lines of the voice.)

What it does, as the original did:
  * The pairs are the beats whose v1 clip and final clip differ (34 of 42); every beat of the final film is a single.
  * Each clip is cut where the film cuts it (pageSeconds in clips.json: the automatic review's visibleSec, from
    kuafu-long v1's review for v1 and from the v26 cut's review for final), without sound, 640 wide, H.264.
  * random.Random(20261211) decides, beat by beat in order, whether v1 is on the left (random() < 0.5), then
    shuffles the pairs, then the singles.
  * A clip's page name is sha256("kuafu-calib-clips/a<beat>.mp4" or "...f<beat>.mp4")[:10].

It checks every source clip against sourceSha256, every rebuilt clip against sha256 in clips.json, and items.json
against page/items.json. The match was confirmed on 2026-12-11 with Ubuntu's ffmpeg 6.1.1-3ubuntu5 (libx264
0.164.3108) on 4 CPU cores. x264's output depends on its version and on its thread count, so --threads is pinned
to 6, what x264 chooses by itself on 4 cores (1.5 per core), and a different ffmpeg build can encode the same
pictures into different bytes: then only the sha256 check fails, and the clips still show the same frames.
"""
import argparse
import hashlib
import json
import os
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20261211


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def neutral(name):
    return 'clips/' + hashlib.sha256(('kuafu-calib-' + name).encode()).hexdigest()[:10] + '.mp4'


def encode(src, dst, seconds, threads):
    cmd = ['ffmpeg', '-v', 'error', '-y', '-i', src, '-t', f'{seconds:.2f}', '-an', '-vf', 'scale=640:-2',
           '-c:v', 'libx264', '-crf', '27', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
    if threads:
        cmd += ['-threads', str(threads)]
    subprocess.run(cmd + [dst], check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--v1', required=True, help='a pull of experiments/kuafu-long@1 (project.json and its clips)')
    ap.add_argument('--final', required=True, help='a pull of films/pw_kuafu_r3@13 (or experiments/kuafu-long@26)')
    ap.add_argument('--out', required=True, help='where to write items.json and clips/')
    ap.add_argument('--threads', type=int, default=6, help='x264 threads (6 = its own choice on 4 cores; 0 = auto)')
    ap.add_argument('--jobs', type=int, default=2, help='clips encoded at once')
    a = ap.parse_args()

    expected = json.load(open(os.path.join(HERE, 'clips.json')))
    scenes = {}
    for side, d in (('a', a.v1), ('f', a.final)):
        scenes[side] = {s['index']: s for s in json.load(open(os.path.join(d, 'project.json')))['scenes']}
    by_source = {(c['version'] != 'experiments/kuafu-long@1', c['beat']): (page, c) for page, c in expected.items()}

    def source(side, beat):
        d = a.v1 if side == 'a' else a.final
        return os.path.join(d, scenes[side][beat]['videoClipUrl'])

    # The order and sides, as the original drew them.
    rnd = random.Random(SEED)
    pairs, singles = [], []
    final = scenes['f']
    for i in sorted(scenes['a']):
        if sha(source('a', i)) == sha(source('f', i)):
            continue
        x, y = f'clips/a{i}.mp4', f'clips/f{i}.mp4'
        left_first = rnd.random() < 0.5
        pairs.append(dict(id=f'p{i}', part='pair', beat=i, caption=final[i].get('translationText'),
                          line=final[i].get('narrationText'),
                          left=neutral(x if left_first else y), right=neutral(y if left_first else x)))
    for i in sorted(final):
        singles.append(dict(id=f's{i}', part='single', beat=i, caption=final[i].get('translationText'),
                            line=final[i].get('narrationText'), clip=neutral(f'clips/f{i}.mp4')))
    rnd.shuffle(pairs)
    rnd.shuffle(singles)

    os.makedirs(os.path.join(a.out, 'clips'), exist_ok=True)
    items_path = os.path.join(a.out, 'items.json')
    with open(items_path, 'w') as f:
        json.dump(pairs + singles, f, ensure_ascii=False)

    # The clips.
    jobs, bad = [], []
    for side in ('a', 'f'):
        for i in sorted(scenes[side]):
            page = neutral(f'clips/{side}{i}.mp4')
            if page not in expected:
                continue
            want = expected[page]
            assert by_source[(side == 'f', i)][0] == page
            src = source(side, i)
            if sha(src) != want['sourceSha256']:
                bad.append(f'{page}: the source clip {src} is not the one the page was made from')
                continue
            jobs.append((src, os.path.join(a.out, page), want))
    with ThreadPoolExecutor(max(1, a.jobs)) as pool:
        list(pool.map(lambda j: encode(j[0], j[1], j[2]['pageSeconds'], a.threads), jobs))
    same = 0
    for src, dst, want in jobs:
        if sha(dst) == want['sha256'] and os.path.getsize(dst) == want['bytes']:
            same += 1
        else:
            bad.append(f'{os.path.relpath(dst, a.out)}: rebuilt, but not byte-identical (another ffmpeg or x264?)')
    items_same = sha(items_path) == sha(os.path.join(HERE, 'items.json'))
    print(f'clips: {same} of {len(expected)} byte-identical to the page; '
          f'items.json: {"identical" if items_same else "DIFFERENT"} to page/items.json')
    for b in bad:
        print('  ' + b)
    return 0 if same == len(expected) and items_same else 1


if __name__ == '__main__':
    sys.exit(main())
