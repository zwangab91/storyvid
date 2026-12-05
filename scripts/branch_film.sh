#!/usr/bin/env bash
# Check out one film's folder from the generated-assets branch, for its first save to the bucket (docs/STORAGE.md):
# with the branch's history (so each file keeps the date of the commit that made it) but without the other folders'
# files (a blobless fetch and a sparse checkout; the whole branch is over 2 GB).
#
#   scripts/branch_film.sh <film id> <work dir>      -> prints <work dir>/<film id>; exits 1 if the branch has no such
#                                                       folder (or no project.json in it)
#
# Several films can share one work dir. GH_TOKEN, if set, is used to fetch (needed only if the repository is private).
set -euo pipefail
film="$1"
work="$2"
repo="${GITHUB_REPOSITORY:-zwangab91/storyvid}"
case "$film" in ''|*/*|.*) echo "not a film id: $film" >&2; exit 2;; esac

if [ ! -d "$work/.git" ]; then
  mkdir -p "$work"
  git init -q "$work"
  git -C "$work" remote add origin "https://github.com/$repo"
  if [ -n "${GH_TOKEN:-}" ]; then
    git -C "$work" config http.https://github.com/.extraheader \
      "AUTHORIZATION: basic $(printf 'x-access-token:%s' "$GH_TOKEN" | base64 -w0)"
  fi
  if ! git -C "$work" fetch -q --filter=blob:none origin generated-assets; then
    echo "no generated-assets branch" >&2
    exit 1
  fi
  git -C "$work" sparse-checkout set --no-cone "/$film/"
  git -C "$work" checkout -q --detach FETCH_HEAD
else
  git -C "$work" sparse-checkout add "/$film/"
fi
[ -f "$work/$film/project.json" ] || { echo "generated-assets has no $film/project.json" >&2; exit 1; }
echo "$work/$film"
