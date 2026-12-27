#!/bin/bash
# After a fix run: pull the version it made, with its render, say which beats' clips and keyframes changed since the
# last pull into the same folder, and make the dense-inspection sheets of the remade beats and their neighbours (the
# cuts in and out), ready for the recheck (references/fix-rounds.md, step 5).
#
#   bash .claude/skills/paperwing-long-film/scripts/pull_render.sh experiments/<name>-dense-r1 /tmp/pw/<name> "4 7 18"
#   bash .claude/skills/paperwing-long-film/scripts/pull_render.sh films/pw_<name> /tmp/pw/<name> all
#
# <dir> gets the latest version (media and the render; webm left out). An earlier pull in <dir> is kept as
# <dir>.prev (its media are linked back in, so only new files download) and compared by file hash. The sheets go to
# <dir>-sheets-v<N> (index.tsv, bNN_K.jpg, glitch.tsv: sheets.py). Beats: the beats to sheet, each with its
# neighbours; "all" for the whole film; none for no sheets. Run from the repo root.
set -euo pipefail
ref=${1:-}; dir=${2:-}; beats=${3:-}
[ -z "$ref" ] || [ -z "$dir" ] && { sed -n 2,12p "$0"; exit 2; }
studio=${PAPERWING_STUDIO:-https://paperwing-studio.vercel.app}
here=$(cd "$(dirname "$0")" && pwd)
dir=${dir%/}
if [ -d "$dir" ]; then
  rm -rf "$dir.prev"; mv "$dir" "$dir.prev"
  mkdir -p "$dir"; cp -rl "$dir.prev/." "$dir/"; rm -f "$dir"/*.mp4 "$dir"/*.webm
else
  mkdir -p "$dir"
fi
ok=
for i in 1 2 3; do
  if python -m paperwing.store --studio "$studio" pull "$ref" "$dir" --renders >/dev/null; then ok=1; break; fi
  sleep 10
done
[ -z "$ok" ] && { echo "pull of $ref failed three times"; exit 1; }
rm -f "$dir"/*.webm
n=$(python -m paperwing.store --studio "$studio" history "$ref" | grep -E '^v[0-9]+ ' | tail -1 | awk '{print $1}')
mp4=$(ls "$dir"/*.mp4 2>/dev/null | head -1 || true)
echo "$ref $n in $dir${mp4:+, render $mp4}"
if [ -d "$dir.prev" ]; then
  python3 -I - "$dir" "$dir.prev" <<'PY'
import hashlib, json, os, sys
def takes(d):
    with open(os.path.join(d, "project.json"), encoding="utf-8") as f:
        scenes = sorted(json.load(f)["scenes"], key=lambda s: int(s["index"]))
    def h(p):
        p = os.path.join(d, p or "")
        return hashlib.sha256(open(p, "rb").read()).hexdigest()[:12] if os.path.isfile(p) else None
    return {int(s["index"]): (h(s.get("videoClipUrl")), h(s.get("keyframeImage"))) for s in scenes}
new, old = takes(sys.argv[1]), takes(sys.argv[2])
cl = [b for b in new if new[b][0] != old.get(b, (None, None))[0]]
kf = [b for b in new if new[b][1] != old.get(b, (None, None))[1]]
print("since the previous pull: clips changed in", " ".join(map(str, cl)) or "none",
      "; keyframes changed in", " ".join(map(str, kf)) or "none")
PY
fi
[ -z "$beats" ] && exit 0
[ -z "$mp4" ] && { echo "no render in $ref $n: no sheets"; exit 1; }
if [ "$beats" = all ]; then
  sel=""
else
  sel=$(python3 -I - "$dir/project.json" "$beats" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as f:
    last = max(int(s["index"]) for s in json.load(f)["scenes"])
want = {int(x) for x in sys.argv[2].split()}
print(" ".join(str(y) for y in sorted({y for x in want for y in (x - 1, x, x + 1) if 1 <= y <= last})))
PY
)
fi
out="$dir-sheets-$n"; rm -rf "$out"
python3 -I "$here/sheets.py" "$dir" "$mp4" "$out" --fps 8 ${sel:+--beats "$sel"} | tail -1
echo "sheets in $out${sel:+ (beats $sel)}"
