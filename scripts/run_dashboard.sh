#!/bin/sh
set -eu
project_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$project_root"

if [ -n "${VIRTUAL_ENV:-}" ] && [ -x "${VIRTUAL_ENV}/bin/streamlit" ]; then
  streamlit_bin="${VIRTUAL_ENV}/bin/streamlit"
elif [ -x "$project_root/.venv/bin/streamlit" ]; then
  streamlit_bin="$project_root/.venv/bin/streamlit"
elif [ -x "${HOME}/.venv/bin/streamlit" ]; then
  streamlit_bin="${HOME}/.venv/bin/streamlit"
else
  echo "Không tìm thấy Streamlit. Cài dự án bằng: python -m pip install -e '.[app,dev]'" >&2
  exit 2
fi

exec env PYTHONPATH=src "$streamlit_bin" run app.py \
  --server.port 8503 --server.headless true
