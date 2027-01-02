#!/usr/bin/env sh
# Cell Tide launcher for macOS and Linux: makes ./venv, installs the game into it,
# then runs the `celltide` command with whatever you typed (the Windows twin is Start-Game.bat).
#
#   ./start-game.sh                  play alone: a local world plus your species lab (celltide game)
#   ./start-game.sh server           host a world
#   ./start-game.sh client           join a world
#   ./start-game.sh service install  run the server as a service on a Linux server
#
# Anything after the first word goes to celltide. Installed with pip or npm, use `celltide` directly.
set -eu

ROOT=$(cd "$(dirname "$0")" && pwd)
VENV="$ROOT/venv"
say() { printf '[start] %s\n' "$*"; }

case "${1:-}" in -h|--help) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;; esac

if [ -x "$VENV/bin/python" ]; then PY="$VENV/bin/python"; else PY="$VENV/Scripts/python.exe"; fi

find_python() {
    for candidate in python3.13 python3.12 python3.11 python3.10 python3 python; do
        if command -v "$candidate" >/dev/null 2>&1 &&
            "$candidate" -c 'import sys, venv; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
            echo "$candidate"
            return 0
        fi
    done
    return 1
}

if [ ! -x "$PY" ]; then
    BASE=$(find_python) || { say "Python 3.10+ not found. Install it (on Debian/Ubuntu: sudo apt install python3 python3-venv) and run again."; exit 1; }
    say "first run: creating venv at $VENV ..."
    "$BASE" -m venv "$VENV" || { say "venv creation failed (on Debian/Ubuntu: sudo apt install python3-venv)."; exit 1; }
    if [ -x "$VENV/bin/python" ]; then PY="$VENV/bin/python"; else PY="$VENV/Scripts/python.exe"; fi
fi
if ! "$PY" -I -c 'import celltide.server, numpy, websockets' >/dev/null 2>&1; then
    say "first run: installing the game and its dependencies, this can take a few minutes ..."
    if [ "${1:-}" = service ]; then PIP_INDEX_URL="${PIP_INDEX_URL:-https://mirrors.aliyun.com/pypi/simple/}"; export PIP_INDEX_URL; fi
    "$PY" -m pip install -q -r "$ROOT/requirements.txt" && "$PY" -m pip install -q --no-deps -e "$ROOT" ||
        { say "pip install failed (set PIP_INDEX_URL to use another mirror)."; exit 1; }
fi

cd "$ROOT"
[ $# -gt 0 ] || set -- game
exec "$PY" -m celltide "$@"
