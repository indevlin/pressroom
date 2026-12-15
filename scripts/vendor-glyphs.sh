#!/bin/sh
# Copies the built glyph set into the package.
#   scripts/vendor-glyphs.sh [path/to/glyphs]     default: ../glyphs
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="${1:-$ROOT/../glyphs}"
(cd "$SRC" && python3 build.py)
DEST="$ROOT/src/pressroom/assets/glyphs"
rm -rf "$DEST" && mkdir -p "$DEST"
cp -r "$SRC/dist/svg" "$DEST/svg"
cp "$SRC/dist/version" "$DEST/version"
echo "glyphs $(cat "$DEST/version"): $(find "$DEST/svg" -name '*.svg' | wc -l) icons"
