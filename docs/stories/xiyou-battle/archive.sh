#!/usr/bin/env bash
# Keep the owner's choice for 悟空战哪吒 in the bucket (archive/stories/xiyou-battle/), the standard for 西游记's look:
#
#   bash docs/stories/xiyou-battle/archive.sh <out dir> [<work dir>]
#
#   battle.png          the finished picture: the original with 悟空's six hands on three staffs (finish.py)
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

# the very picture that was looked at, pixel for pixel
"$WORK/venv/bin/python" - "$OUT/battle.png" <<'EOF'
import hashlib, sys
from PIL import Image
have = hashlib.sha256(Image.open(sys.argv[1]).convert('RGB').tobytes()).hexdigest()
want = '93d07a5ee88abadb6d39bf6df8b14131b7a7382af2b7eb2031ef20a56f4d6c93'
print('battle.png: the picture that was looked at' if have == want else f'battle.png: other pixels ({have})')
sys.exit(have != want)
EOF
