#!/bin/sh
set -eu

project_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$project_root"

if [ -n "${VIRTUAL_ENV:-}" ] && [ -x "${VIRTUAL_ENV}/bin/python" ]; then
  python_bin="${VIRTUAL_ENV}/bin/python"
elif [ -x "$project_root/.venv/bin/python" ]; then
  python_bin="$project_root/.venv/bin/python"
elif [ -x "${HOME}/.venv/bin/python" ]; then
  python_bin="${HOME}/.venv/bin/python"
else
  echo "Không tìm thấy Python virtualenv đã cài LiquidityGuard." >&2
  exit 2
fi

PYTHONPATH=src "$python_bin" -m data.quality_report
PYTHONPATH=src "$python_bin" -m data.coverage_report
PYTHONPATH=src "$python_bin" -m data.replay
PYTHONPATH=src "$python_bin" -m data.acceptance_status
