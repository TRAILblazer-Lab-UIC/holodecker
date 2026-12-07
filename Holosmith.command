#!/usr/bin/env bash
# Holosmith one-click launcher (macOS: double-click in Finder)
cd "$(dirname "$0")" || exit 1
PY=$(command -v python3 || command -v python)
if [ -z "$PY" ]; then echo "Python 3.10+ is required: install from https://www.python.org/downloads/"; read -r; exit 1; fi
"$PY" launcher.py "$@" || read -r -p "Press Enter to close"
