#!/bin/zsh
export PYTHONUTF8=1
cd -- "$(dirname -- "$0")" || exit 1
if [[ ! -x ".venv/bin/python" ]]; then
  print "尚未准备Python 3.12环境。请先按README.md的首次安装说明安装依赖。"
  read "?按回车关闭窗口…"
  exit 1
fi
exec ".venv/bin/python" "scripts/launch.py"
