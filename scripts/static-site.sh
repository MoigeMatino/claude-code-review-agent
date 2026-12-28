#!/bin/sh
# Build the static public demo of second look (#50) into a folder (default: site/).
# The page and its files as they are, plus replay.js, which answers the page's calls from
# recording.json in the browser. No server, no key, nothing to read but the recording.
# Vercel runs this (vercel.json); `make static-site` runs it here.
set -eu
out="${1:-site}"
static="review_agent/web/static"
rm -rf "$out"
mkdir -p "$out"
cp -R "$static" "$out/static"
rm -rf "$out/static/node_modules"
# replay.js before app.js, so the page's first call is already answered from the recording.
sed 's|<script src="/static/app.js" defer></script>|<script src="/static/replay.js"></script><script src="/static/app.js" defer></script>|' \
  "$static/index.html" > "$out/index.html"
grep -q '/static/replay.js' "$out/index.html" || { echo "replay.js wasn't added to index.html" >&2; exit 1; }
echo "Built the static demo in $out/"
