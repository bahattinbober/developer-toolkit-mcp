#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"

export PYTHONPATH="$PROJECT_ROOT/src"
# Never import modules from the current directory: MCP clients often start
# the server inside the (untrusted) workspace, and "python -m" would put the
# working directory first on sys.path (a json.py there would run).
export PYTHONSAFEPATH=1

if [[ -z "${DEVTOOLKIT_WORKSPACE:-}" ]]; then
    echo "DEVTOOLKIT_WORKSPACE must be configured." >&2
    exit 1
fi

exec "$PROJECT_ROOT/.venv/bin/python" -P \
    -m developer_toolkit.server
