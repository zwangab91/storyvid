#!/usr/bin/env bash
# Vercel's build of the hosted studio (vercel.json runs it; it also works locally). Every page is behind the sign-in
# (middleware.ts):
#   /paperwing/  Paperwing Studio's own screens, which / opens, built from paperwing/ui (see paperwing/ui/vite.config.ts
#                and plugin.ts): every story, its versions, the pipeline, edits saved to Google Cloud as versions
# The classic page (paperwing/webapp/static) is no longer on the site: /classic opens /paperwing/. It stays in the repo
# as the local web app (python -m paperwing studio --projects <dirs>).
# The unified studio (paperwing/ui/studio, docs/STUDIO.md) is retired: /studio/ opens /paperwing/, and it is no longer
# built here (npm run build:studio still builds it). The API is the Python function api/studio.py either way.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
cd "$here/paperwing/ui"
[ -d node_modules ] || npm ci --no-audit --no-fund
npm run build
rm -rf dist/classic  # left by an earlier build
echo "built paperwing/ui/dist: $(find dist -type f | wc -l) files"
