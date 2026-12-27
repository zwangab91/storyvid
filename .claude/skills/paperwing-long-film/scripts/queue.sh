#!/bin/bash
# A queue of PAID fix runs for several films: dispatched one at a time through dispatch.py, at most MAXC (default 2)
# in flight, so one session can keep many films' rounds going (references/fix-rounds.md, step 4). Only queue runs
# whose dry run you have read and whose spending the owner has approved.
#
#   bash .claude/skills/paperwing-long-film/scripts/queue.sh <queue file>     # in the background (run_in_background)
#
# Each line of the queue file is one run:  <film>|<experiment>|<retake>|<note>|<from>[|<manifest>]
#   jack_beanstalk|jack_beanstalk-dense-r1|4 7 18|Round 3: tracking shot for 44's climb|experiments/jack_beanstalk-dense-r1
#   jack_beanstalk|jack_beanstalk-final-12271030||Final render after the put-backs|films/pw_jack_beanstalk
# <from> counts only for an experiment's first run: once it has versions, a run carries on from its latest one.
# <manifest> defaults to paperwing/runs/pw_<film>_long_fix.json; every run is area=experiments review=free
# dry_run=false. Append lines while it runs; delete a line to cancel it before it is dispatched. The note must not
# contain "|". The manifest must be committed and pushed (dispatch.py refuses otherwise; the line stays queued).
#
# A run is in flight from its dispatch until its experiment has a new version (a run saves one, at its end, also
# when it stops at its budget or time limit), or until MAXMIN minutes (default 180) pass, when it is dropped with a
# warning: check that run by hand. Before each dispatch it waits until no other cloud-run.yml run of this branch is
# in progress, because runs queued behind a deploy are cancelled by GitHub, all but the newest (CLAUDE.md).
# State beside the queue file: <queue>.active (experiment, versions at dispatch, dispatch time), <queue>.log (what was
# dispatched and what finished). It exits when the queue is empty and nothing is in flight. Run from the repo root.
q=${1:-}
[ -z "$q" ] && { sed -n 2,21p "$0"; exit 2; }
q=$(realpath "$q"); act=$q.active; log=$q.log
here=$(cd "$(dirname "$0")" && pwd)
studio=${PAPERWING_STUDIO:-https://paperwing-studio.vercel.app}
maxc=${MAXC:-2}; maxmin=${MAXMIN:-180}
touch "$q" "$act"
exec 9>"$q.lock"; flock -n 9 || { echo "another queue runner has $q"; exit 0; }
branch=$(git rev-parse --abbrev-ref HEAD)
url=$(git remote get-url origin); url=${url%.git}; rp=$(echo "$url" | tr ':' '/' | awk -F/ '{print $(NF-1)"/"$NF}')
say() { echo "$(date -u +%FT%TZ) $*" | tee -a "$log"; }
nver() {  # versions the experiment has now (-1 if the studio does not answer)
  local o
  for _ in 1 2 3; do
    if o=$(timeout 60 python -m paperwing.store --studio "$studio" history "experiments/$1" 2>/dev/null); then
      echo "$o" | grep -c -E '^v[0-9]+ '; return
    fi
    sleep 5
  done
  echo -1
}
while [ -s "$q" ] || [ -s "$act" ]; do
  : > "$act.new"
  while read -r e c t0; do
    [ -z "$e" ] && continue
    n=$(nver "$e")
    if [ "$n" -gt "$c" ]; then
      say "finished $e: $(timeout 60 python -m paperwing.store --studio "$studio" history "experiments/$e" | grep -E '^v[0-9]+ ' | tail -1)"
    elif [ $(( ($(date +%s) - t0) / 60 )) -ge "$maxmin" ]; then
      say "WARNING $e: no new version after $maxmin min; dropped from the queue's watch: check the run"
    else
      echo "$e $c $t0" >> "$act.new"
    fi
  done < "$act"
  mv "$act.new" "$act"
  if [ -s "$q" ] && [ "$(wc -l < "$act")" -lt "$maxc" ]; then
    busy=$(gh api "repos/$rp/actions/workflows/cloud-run.yml/runs?branch=$branch&per_page=10" \
      --jq '[.workflow_runs[] | select(.status != "completed")] | length' 2>/dev/null || echo 1)
    if [ "$busy" = 0 ]; then
      IFS='|' read -r film exp retake note from man < <(head -1 "$q")
      man=${man:-paperwing/runs/pw_${film}_long_fix.json}
      c=$(nver "$exp")
      if [ "$c" -ge 0 ] && out=$(python3 "$here/dispatch.py" task=run manifest="$man" area=experiments \
          experiment="$exp" from="$from" retake="$retake" review=free note="$note" dry_run=false 2>&1); then
        sed -i 1d "$q"
        echo "$exp $c $(date +%s)" >> "$act"
        say "dispatched $exp (had $c versions, retake \"$retake\"): $(echo "$out" | tail -1)"
        continue
      else
        say "not dispatched yet, $exp: $(echo "$out" | tail -1)"
      fi
    fi
  fi
  sleep 60
done
say "queue empty, nothing in flight"
