#!/bin/sh
base=$(dirname "$0")
python="$base/.venv/bin/python"
if [ ! -x "$python" ]; then
    python=python3
fi
exec "$python" "$base/src/main.py" "$@"
