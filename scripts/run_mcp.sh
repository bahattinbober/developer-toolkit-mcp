#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"

export PYTHONPATH="$PROJECT_ROOT/src"

if [[ -z "${DEVTOOLKIT_WORKSPACE:-}" ]]; then
    echo "DEVTOOLKIT_WORKSPACE must be configured." >&2
    exit 1
fi

exec "$PROJECT_ROOT/.venv/bin/python" \
    -m developer_toolkit.server
