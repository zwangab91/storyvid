#!/usr/bin/env bash
# Build this calibration's archive (archive/calibration/kuafu-judges-2026-12/ in the bucket) from the bucket's films,
# and check that every file is, byte for byte, the file its private page serves (pages.json):
#
#   bash docs/calibration/kuafu-judges-2026-12/archive.sh <out dir> [<work dir>]
#
#   <out dir>/record/   the frozen record page (EQsoBBqrWwAcC7a61tYMuD): index.html, asked.html (the questionnaire,
#                       KYTGedPF1mWgmbKnYKdWyh, as the owner saw it), items.json, record.json and the 76 clips/
#   <out dir>/report/   the findings report page (NnwS7RAkAc8vTKuDKrrN39): index.html
#
# It pulls experiments/kuafu-long@1, films/pw_kuafu_r3@13 (about 1.6 GB) and kuafu-long@27's records, rebuilds the
# clips (page/build.py, Ubuntu 24.04's ffmpeg 6.1.1-3ubuntu5), the key (page/key.py) and the record page
# (record/build.py), and exits non-zero if any file differs from pages.json. The workflow's archive task
# (.github/workflows/cloud-run.yml, -f task=archive) runs it and keeps <out dir> with python -m paperwing.store
# archive. Where the bucket cannot be read directly (a Claude Code session), set
# PAPERWING_STUDIO=https://paperwing-studio.vercel.app to read through the site.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${1:?usage: archive.sh <out dir> [<work dir>]}
WORK=${2:-$(mktemp -d)}
mkdir -p "$OUT" "$WORK"

python -m paperwing.store pull experiments/kuafu-long@1 "$WORK/v1"
python -m paperwing.store pull films/pw_kuafu_r3@13 "$WORK/final"
python -m paperwing.store pull --no-media experiments/kuafu-long@27 "$WORK/v27"

python3 "$HERE/page/build.py" --v1 "$WORK/v1" --final "$WORK/final" --out "$WORK/page"
python3 "$HERE/page/key.py" --v1 "$WORK/v1" --v27 "$WORK/v27"
python3 "$HERE/record/build.py" "$WORK/page" "$OUT/record"
mkdir -p "$OUT/report"
cp "$HERE/report/index.html" "$OUT/report/index.html"

python3 - "$HERE/pages.json" "$OUT" <<'EOF'
import hashlib, json, os, sys
pages = {p['url'].rsplit('/', 1)[1]: p for p in json.load(open(sys.argv[1], encoding='utf-8'))['pages']}
out = sys.argv[2]
want = {f'record/{k}': v['sha256'] for k, v in pages['EQsoBBqrWwAcC7a61tYMuD']['files'].items()}
want['report/index.html'] = pages['NnwS7RAkAc8vTKuDKrrN39']['files']['index.html']['sha256']
asked = pages['KYTGedPF1mWgmbKnYKdWyh']['files']
want_q = {('record/asked.html' if k == 'index.html' else f'record/{k}'): v['sha256'] for k, v in asked.items()}
have = {}
for root, _, files in os.walk(out):
    for f in files:
        p = os.path.join(root, f)
        have[os.path.relpath(p, out)] = hashlib.sha256(open(p, 'rb').read()).hexdigest()
bad = sorted(k for k in set(want) | set(have) if want.get(k) != have.get(k))
bad += sorted(k for k, v in want_q.items() if have.get(k) != v)
print(f'archive: {len(have)} files; {len(have) - len(set(bad))} are byte for byte the files the three pages serve')
for k in bad:
    print(f'  {k}: ' + ('missing' if k not in have else 'not in pages.json' if k not in want else 'other bytes'))
sys.exit(1 if bad else 0)
EOF
