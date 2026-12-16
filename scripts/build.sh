#!/usr/bin/env bash
# Builds a single-file pressroom binary and installs it.
#
#   scripts/build.sh              build, install to ~/.local/bin
#   scripts/build.sh --no-install build only (dist/pressroom-VERSION-PLATFORM)
#   scripts/build.sh --prefix DIR install to DIR instead
#   scripts/build.sh --clean      remove build/ and dist/ first
#   scripts/build.sh --deps       install the Python packages first
#
# Uses $PYTHON, else the active virtual environment, else python3. --deps installs
# what is missing into it.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
PREFIX="${HOME}/.local/bin"
INSTALL=1
CLEAN=0
DEPS=0
while [ $# -gt 0 ]; do
    case "$1" in
        --no-install) INSTALL=0 ;;
        --prefix) PREFIX="${2:?--prefix needs a folder}"; shift ;;
        --clean) CLEAN=1 ;;
        --deps) DEPS=1 ;;
        -h|--help) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "unknown option: $1" >&2; exit 2 ;;
    esac
    shift
done

cd "$ROOT"
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
if [ -n "${PYTHON:-}" ]; then PY=$PYTHON
elif [ -n "${VIRTUAL_ENV:-}" ]; then PY="$VIRTUAL_ENV/bin/python"
else PY=$(command -v python3 || true); fi
[ -n "$PY" ] || { echo 'python3 not found' >&2; exit 1; }
"$PY" -c 'import sys; sys.exit(sys.version_info < (3, 11))' || { echo 'python 3.11+ required' >&2; exit 1; }
VERSION=$(tr -d '[:space:]' < version)
[[ "$VERSION" =~ ^[0-9]{8}$ ]] || { echo "version file '$VERSION' is not YYYYMMDD" >&2; exit 1; }
case "$(uname -s)" in
    Linux) PLATFORM=linux ;;
    Darwin) PLATFORM=macos ;;
    *) PLATFORM=$(uname -s | tr '[:upper:]' '[:lower:]') ;;
esac
NAME="pressroom-${VERSION}-${PLATFORM}"

if [ "$CLEAN" = 1 ]; then rm -rf build dist; fi

NEEDED=(pyinstaller textual PyYAML Jinja2 markdown-it-py mdit-py-plugins Pillow rich tzdata paramiko 'PySide6-Essentials>=6.10.1')
if [ "$DEPS" = 1 ]; then "$PY" -m pip install "${NEEDED[@]}"; fi
MISSING=$("$PY" -c 'import importlib.util as u
print(" ".join(m for m in ("PyInstaller", "textual", "yaml", "jinja2", "markdown_it", "mdit_py_plugins", "PIL", "rich", "paramiko", "PySide6") if u.find_spec(m) is None))')
[ -z "$MISSING" ] || { echo "$PY is missing: $MISSING (scripts/build.sh --deps installs them)" >&2; exit 1; }

echo "building $NAME"
rm -f dist/pressroom dist/pressroom-*
"$PY" -m PyInstaller --noconfirm --clean --onefile --log-level ERROR \
    --name "$NAME" \
    --distpath dist --workpath build/pyi --specpath build \
    --paths "$ROOT/src" \
    --add-data "$ROOT/version:pressroom" \
    --add-data "$ROOT/src/pressroom/assets:pressroom/assets" \
    --add-data "$ROOT/src/pressroom/themes:pressroom/themes" \
    --add-data "$ROOT/src/pressroom/host:pressroom/host" \
    --add-data "$ROOT/docs:pressroom/docs" \
    --add-data "$ROOT/THIRD-PARTY-NOTICES.md:pressroom" \
    --collect-data pressroom.plugins --collect-data pressroom.gui \
    --collect-submodules paramiko \
    --hidden-import PySide6.QtSvg \
    --exclude-module tkinter \
    --collect-submodules pressroom \
    --collect-submodules mdit_py_plugins \
    --collect-all textual \
    --collect-submodules rich \
    --collect-data tzdata \
    scripts/entry.py

BIN="$ROOT/dist/$NAME"
"$BIN" --version

if [ "$INSTALL" = 1 ]; then
    mkdir -p "$PREFIX"
    install -m 0755 "$BIN" "$PREFIX/pressroom"
    echo "installed $PREFIX/pressroom"
    case ":$PATH:" in
        *":$PREFIX:"*) ;;
        *) echo "note: $PREFIX is not on PATH" ;;
    esac
fi
