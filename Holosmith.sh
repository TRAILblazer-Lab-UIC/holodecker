#!/usr/bin/env bash
# Holosmith one-click launcher (Linux)
cd "$(dirname "$0")" || exit 1
PY=$(command -v python3 || command -v python)
if [ -z "$PY" ]; then echo "Python 3.10+ is required (e.g. sudo apt install python3 python3-venv)"; exit 1; fi
exec "$PY" launcher.py "$@"
