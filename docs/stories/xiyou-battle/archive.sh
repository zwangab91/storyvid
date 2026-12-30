#!/usr/bin/env bash
# Keep the owner's choice for 悟空战哪吒 in the bucket (archive/stories/xiyou-battle/), the standard for 西游记's look:
#
#   bash docs/stories/xiyou-battle/archive.sh <out dir> [<work dir>]
#
#   battle.png          the finished picture: the original with 悟空's six hands on three staffs (finish.py)
#   battle-by-the-book.png   the same with his yellow fur, his fangs and the cloud shoes (by_the_book.py): the one to use
#   original.png        the picture as first drawn, and as the owner saw and chose it
#   sheet-wukong.png, sheet-nezha.png   the two character sheets it was drawn from
#
# The workflow's archive task (.github/workflows/cloud-run.yml, -f task=archive) runs it and keeps <out dir>: free.
# Where the bucket cannot be read directly (a Claude Code session), set
# PAPERWING_STUDIO=https://paperwing-studio.vercel.app to read through the site.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${1:?usage: archive.sh <out dir> [<work dir>]}
WORK=${2:-$(mktemp -d)}
mkdir -p "$OUT" "$WORK"

python -m paperwing.store pull experiments/style-gpt-gongbi-2@1 "$WORK/first"
python -m paperwing.store pull experiments/style-touch-battle-2@1 "$WORK/touched"
python -m venv "$WORK/venv"
"$WORK/venv/bin/pip" install -q numpy==2.5.3 pillow==13.0.0

cp "$WORK/first/media/keyframe-style-battle.png" "$OUT/original.png"
cp "$WORK/first/media/sheet-wukong.png" "$WORK/first/media/sheet-nezha.png" "$OUT/"
"$WORK/venv/bin/python" "$HERE/finish.py" "$OUT/original.png" \
  "$WORK/touched/media/keyframe-style-battle-touch1-3.png" "$OUT/battle.png"

"$WORK/venv/bin/python" "$HERE/by_the_book.py" "$OUT/battle.png" "$OUT/battle-by-the-book.png"

# the very pictures that were looked at, pixel for pixel
"$WORK/venv/bin/python" - "$OUT" <<'EOF'
import hashlib, os, sys
from PIL import Image
WANT = {'battle.png': '93d07a5ee88abadb6d39bf6df8b14131b7a7382af2b7eb2031ef20a56f4d6c93',
        'battle-by-the-book.png': '404c28e814518ce18aa000067bb73e6c457ed9472e0f2ba8c485d1f464bed0fe'}
bad = 0
for name, want in WANT.items():
    have = hashlib.sha256(Image.open(os.path.join(sys.argv[1], name)).convert('RGB').tobytes()).hexdigest()
    print(f'{name}: ' + ('the picture that was looked at' if have == want else f'other pixels ({have})'))
    bad += have != want
sys.exit(bad)
EOF
