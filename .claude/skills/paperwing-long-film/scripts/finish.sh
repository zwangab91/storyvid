#!/bin/bash
# Finish a film whose fix experiment passed your recheck: record the verdict, promote it, and if the film needs takes
# from an earlier film version, put them back on the film (references/fix-rounds.md, step 6). Free.
# Promotion is the owner's call: run this only once the owner has said so ("promote it if it passes" counts).
#
#   bash .claude/skills/paperwing-long-film/scripts/finish.sh <film> <experiment> "<verdict note>" ["<takes>"]
#   bash .claude/skills/paperwing-long-film/scripts/finish.sh jack_beanstalk jack_beanstalk-dense-r1 \
#       "v6: 21 and 28 pass; 4 7 18 back from the posted film" "4@3k 7@3k 18@3k"
#
# 1. task=mark verdict=pass marked_by=claude on the experiment, 2. task=promote into films/pw_<film>, waiting for
# each to show as a new version. 3. With <takes> ("N@V[k]": film version V's clip of beat N, k with its keyframe):
# task=take on films/pw_<film>. The film then holds the takes but no render of them: render it with a NEW experiment
# from the film, <film>-final-<date and time> (a queue.sh line, printed; with QUEUE=<queue file> it is put at the top
# of that queue): an experiment that already has versions carries on from its own latest one and ignores `from`.
# Dry-run it first (expect 0 s of video), check it with takes.py, then run this script again on it, without takes.
# `task=take area=experiments` reaches only that experiment's own versions: a take from the posted film can only go
# back after promotion, which is why step 3 exists. Run from the repo root.
set -euo pipefail
film=${1:-}; exp=${2:-}; note=${3:-}; takes=${4:-}
[ -z "$film" ] || [ -z "$exp" ] || [ -z "$note" ] && { sed -n 2,17p "$0"; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
studio=${PAPERWING_STUDIO:-https://paperwing-studio.vercel.app}
latest() { timeout 60 python -m paperwing.store --studio "$studio" history "$1" 2>/dev/null \
  | grep -E '^v[0-9]+ ' | tail -1 | awk '{print $1}' | tr -d v || true; }
waitfor() {  # <ref> <version>: until the ref has that version (30 min at most)
  for _ in $(seq 1 60); do
    n=$(latest "$1"); [ -n "$n" ] && [ "$n" -ge "$2" ] && { echo "  $1 v$n"; return 0; }
    sleep 30
  done
  echo "timed out waiting for $1 v$2: check the run"; exit 1
}
d() { python3 "$here/dispatch.py" "$@" | tail -1; }
ev=$(latest "experiments/$exp"); fv=$(latest "films/pw_$film"); fv=${fv:-0}
[ -z "$ev" ] && { echo "experiments/$exp has no versions"; exit 1; }
echo "mark experiments/$exp v$ev pass"
d task=mark experiment="$exp" verdict=pass note="$note" marked_by=claude
waitfor "experiments/$exp" $((ev + 1))
echo "promote experiments/$exp into films/pw_$film (now v$fv)"
d task=promote experiment="$exp" film="pw_$film"
waitfor "films/pw_$film" $((fv + 1))
if [ -n "$takes" ]; then
  echo "take $takes on films/pw_$film"
  d task=take film="pw_$film" retake="$takes" marked_by=claude
  waitfor "films/pw_$film" $((fv + 2))
  line="$film|$film-final-$(date -u +%m%d%H%M)||Final render of films/pw_$film after the put-backs ($takes)|films/pw_$film"
  if [ -n "${QUEUE:-}" ]; then
    { echo "$line"; cat "$QUEUE" 2>/dev/null || true; } > "$QUEUE.tmp" && mv "$QUEUE.tmp" "$QUEUE"
    echo "queued at the top of $QUEUE: $line"
  else
    echo "render it next (a queue.sh line; dry-run first, expect 0 s of video): $line"
  fi
fi
echo "done"
