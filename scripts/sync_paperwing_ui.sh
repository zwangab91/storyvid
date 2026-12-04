#!/usr/bin/env bash
# Copy Paperwing Studio's screens (the React app in zwangab91/paperwing-studio) into paperwing/ui/upstream, unchanged,
# at one commit. The hosted studio builds them with paperwing/ui/vite.config.ts, which swaps in a few modules
# (paperwing/ui/overrides) and patches a few strings, so these files stay exactly as upstream has them.
#
#   scripts/sync_paperwing_ui.sh <paperwing-studio checkout> [commit]   (default: the checkout's HEAD)
#
# Left out on purpose: the server (server.ts, server/), public/ (its own archive media), Firebase config, and the
# caterpillar pilot (src/data/pilotStories.ts and its cover image): CLAUDE.md says never publish it.
set -euo pipefail
src=${1:?usage: sync_paperwing_ui.sh <paperwing-studio checkout> [commit]}
commit=$(git -C "$src" rev-parse "${2:-HEAD}")
here=$(cd "$(dirname "$0")/.." && pwd)
dest="$here/paperwing/ui/upstream"
rm -rf "$dest" && mkdir -p "$dest"
git -C "$src" archive "$commit" index.html tsconfig.json src | tar -x -C "$dest"
rm -f "$dest/src/data/pilotStories.ts" "$dest"/src/assets/images/pilot_caterpillar_*
if grep -rIl -i "very hungry caterpillar\|in the light of the moon a little egg" "$dest/src/data" "$dest/src/assets" 2>/dev/null; then
  echo "caterpillar text still present in the files above; extend the exclusions" >&2; exit 1
fi
printf 'zwangab91/paperwing-studio %s\n' "$commit" > "$here/paperwing/ui/UPSTREAM"
echo "paperwing/ui/upstream <- zwangab91/paperwing-studio@${commit:0:7} ($(find "$dest" -type f | wc -l) files)"
