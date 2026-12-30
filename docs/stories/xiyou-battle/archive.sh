#!/usr/bin/env bash
# Keep the owner's choice for 悟空战哪吒 in the bucket (archive/stories/xiyou-battle/), the standard for 西游记's look:
#
#   bash docs/stories/xiyou-battle/archive.sh <out dir> [<work dir>]
#
#   battle.png          the finished picture: the original with 悟空's six hands on three staffs (finish.py)
#   battle-owners-look.png   the owner's look (2026-12-30): yellow fur, fangs, black boots, the crown as first drawn: the one to use
#   sheet-wukong-owners-look.png   his character sheet with the same fur and fangs (sheet.py): the one to use
#   mountain.png        悟空 under the mountain, pale ground, as drawn: the one to use
#   battle-plumes-fangs.png, battle-plumes.png, mountain-no-fangs.png   plumes on the crowns (plumes.py), no fangs
#                       (mountain_mouth.py): tried, not chosen
#   battle-by-the-book.png   by the book: yellow fur, fangs and cloud shoes (by_the_book.py); not the owner's choice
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
python -m paperwing.store pull experiments/style-gpt-gongbi-xiyou@1 "$WORK/mountain"
python -m venv "$WORK/venv"
"$WORK/venv/bin/pip" install -q numpy==2.5.3 pillow==13.0.0

cp "$WORK/first/media/keyframe-style-battle.png" "$OUT/original.png"
cp "$WORK/first/media/sheet-wukong.png" "$WORK/first/media/sheet-nezha.png" "$OUT/"
"$WORK/venv/bin/python" "$HERE/finish.py" "$OUT/original.png" \
  "$WORK/touched/media/keyframe-style-battle-touch1-3.png" "$OUT/battle.png"

"$WORK/venv/bin/python" "$HERE/by_the_book.py" "$OUT/battle.png" "$OUT/battle-by-the-book.png"
"$WORK/venv/bin/python" "$HERE/by_the_book.py" "$OUT/battle.png" "$WORK/plain.png" --black-boots --no-fangs
"$WORK/venv/bin/python" "$HERE/plumes.py" "$WORK/plain.png" "$OUT/battle-plumes.png"
"$WORK/venv/bin/python" "$HERE/by_the_book.py" "$OUT/battle.png" "$OUT/battle-owners-look.png" --black-boots
"$WORK/venv/bin/python" "$HERE/plumes.py" "$OUT/battle-owners-look.png" "$OUT/battle-plumes-fangs.png"
cp "$WORK/mountain/media/keyframe-style-mountain.png" "$OUT/mountain.png"
"$WORK/venv/bin/python" "$HERE/sheet.py" "$OUT/sheet-wukong.png" "$OUT/sheet-wukong-owners-look.png"
"$WORK/venv/bin/python" "$HERE/mountain_mouth.py" "$WORK/mountain/media/keyframe-style-mountain.png" \
  "$OUT/mountain-no-fangs.png"

# the very pictures that were looked at, pixel for pixel
"$WORK/venv/bin/python" - "$OUT" <<'EOF'
import hashlib, os, sys
from PIL import Image
WANT = {'battle.png': '93d07a5ee88abadb6d39bf6df8b14131b7a7382af2b7eb2031ef20a56f4d6c93',
        'battle-by-the-book.png': '404c28e814518ce18aa000067bb73e6c457ed9472e0f2ba8c485d1f464bed0fe',
        'battle-plumes.png': '3e9db1592ab75c6cdd9fb7f05d0b96018edbeb86b9ae913f480b74db4bfac44d',
        'battle-owners-look.png': 'ae7970d1f06c594626275f8f6722d952be2a2ed9af9499df4c761161dea9b111',
        'sheet-wukong-owners-look.png': '93c2a7a9558baceeb2f12f917fe4d1a878c68e7e1e03b718f95ef87f0ec55120',
        'battle-plumes-fangs.png': 'da83da75d5a1020895cc0a42f2cf6bda8a85ab07001c9ddabb418e30b9cabedb',
        'mountain.png': 'aeb9b6b9583bfb033e4d223292dcc51f7bf5ab52b58c45321680704d0a36e16b',
        'mountain-no-fangs.png': '06d9d49f28ff9db2c7879b13c693512df6e13fe8e799f104487ee1f9ae71cb8a'}
bad = 0
for name, want in WANT.items():
    have = hashlib.sha256(Image.open(os.path.join(sys.argv[1], name)).convert('RGB').tobytes()).hexdigest()
    print(f'{name}: ' + ('the picture that was looked at' if have == want else f'other pixels ({have})'))
    bad += have != want
sys.exit(bad)
EOF
