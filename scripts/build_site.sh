#!/usr/bin/env bash
# Vercel's build of the hosted studio (vercel.json runs it; it also works locally). Every page is behind the sign-in
# (middleware.ts):
#   /paperwing/  Paperwing Studio's own screens, which / opens, built from paperwing/ui (see paperwing/ui/vite.config.ts
#                and plugin.ts): every story, its versions, the pipeline, edits saved to Google Cloud as versions
#   /classic/    this repo's earlier studio page, paperwing/webapp/static, as it is (retired)
# The unified studio (paperwing/ui/studio, docs/STUDIO.md) is retired: /studio/ opens /paperwing/, and it is no longer
# built here (npm run build:studio still builds it). The API is the Python function api/studio.py either way.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
cd "$here/paperwing/ui"
[ -d node_modules ] || npm ci --no-audit --no-fund
npm run build
mkdir -p dist/classic
cp -R "$here"/paperwing/webapp/static/. dist/classic/
echo "built paperwing/ui/dist: $(find dist -type f | wc -l) files, classic studio in dist/classic"
