#!/bin/sh
set -eu
export PYTHONUTF8=1
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
if [ ! -x .venv/bin/python ]; then
  printf '%s\n' '请先按README.md创建.venv并安装requirements.txt。'
  exit 1
fi
exec .venv/bin/python scripts/launch.py "$@"
