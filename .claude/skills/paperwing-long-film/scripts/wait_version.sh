#!/bin/bash
# Wait until a film or experiment has a version newer than N, then print its history line (a run saves one version,
# at its end; a run that stops at its budget or time limit saves too). Run it in the background (Monitor), not in a
# foreground sleep loop.
#   bash .claude/skills/paperwing-long-film/scripts/wait_version.sh experiments/<name>-long <N> [<max minutes, 120>]
ref=$1; n=$2; max=${3:-120}
[ -z "$ref" ] || [ -z "$n" ] && { sed -n 2,5p "$0"; exit 2; }
studio=https://paperwing-studio.vercel.app
for _ in $(seq 1 "$max"); do
  last=$(timeout 60 python -m paperwing.store --studio "$studio" history "$ref" 2>/dev/null | grep -E '^v[0-9]+ ' | tail -1)
  v=$(echo "$last" | awk '{print $1}' | tr -d v)
  if [ -n "$v" ] && [ "$v" -gt "$n" ]; then echo "$last"; exit 0; fi
  sleep 60
done
echo "no version after v$n in $max minutes: check the run (python -m paperwing.cloudrun status, or the Cloud console link)"
exit 1
