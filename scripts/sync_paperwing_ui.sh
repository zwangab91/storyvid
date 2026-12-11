#!/usr/bin/env bash
# Copy Paperwing Studio's screens (the React app in zwangab91/paperwing-studio) into paperwing/ui/upstream, unchanged,
# at one commit. The hosted studio builds them with paperwing/ui/vite.config.ts, which swaps in a few modules
# (paperwing/ui/overrides) and patches a few strings, so these files stay exactly as upstream has them.
#
#   scripts/sync_paperwing_ui.sh <paperwing-studio checkout> [commit]   (default: the checkout's HEAD)
#
# Left out on purpose: the server (server.ts, server/; paperwing/webapp/paperwing_ui.py and hosted.py answer its API
# here), public/ (its own archive media) and Firebase config. The site serves these screens only behind its sign-in
# (middleware.ts), so the caterpillar pilot and the prompts' Eric Carle wording stay private (CLAUDE.md, Stories).
set -euo pipefail
src=${1:?usage: sync_paperwing_ui.sh <paperwing-studio checkout> [commit]}
commit=$(git -C "$src" rev-parse "${2:-HEAD}")
here=$(cd "$(dirname "$0")/.." && pwd)
dest="$here/paperwing/ui/upstream"
rm -rf "$dest" && mkdir -p "$dest"
git -C "$src" archive "$commit" index.html tsconfig.json src | tar -x -C "$dest"
printf 'zwangab91/paperwing-studio %s\n' "$commit" > "$here/paperwing/ui/UPSTREAM"
echo "paperwing/ui/upstream <- zwangab91/paperwing-studio@${commit:0:7} ($(find "$dest" -type f | wc -l) files)"
