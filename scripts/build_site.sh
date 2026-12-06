#!/usr/bin/env bash
# Vercel's build of the hosted studio (vercel.json runs it; it also works locally):
#   /studio/     the studio, which / opens (vercel.json): Library, scenes with reviews and takes, Run, Golden Master
#                (paperwing/ui/studio, vite.studio.config.ts; docs/STUDIO.md)
#   /paperwing/  Paperwing Studio's own screens, built from paperwing/ui (see paperwing/ui/vite.config.ts)
#   /classic/    this repo's earlier studio page, paperwing/webapp/static, as it is (retired)
# The API is the Python function api/studio.py either way.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
cd "$here/paperwing/ui"
[ -d node_modules ] || npm ci --no-audit --no-fund
npm run build
mkdir -p dist/classic
cp -R "$here"/paperwing/webapp/static/. dist/classic/
echo "built paperwing/ui/dist: $(find dist -type f | wc -l) files, classic studio in dist/classic"
