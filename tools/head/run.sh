#!/bin/bash
# 頭を最初から最後まで作る。使い方: run.sh 作業フォルダー（先に prep.py を動かしておく）。PY = 使う Python
set -e; T="$(cd "$(dirname "$0")" && pwd)"; P="${PY:-python3}"
rm -f "$1/far.npz" "$1/depth.json"   # 前回のずれを、前の段に混ぜない
for s in trace paint hull ear hair jaw far depth build shell; do echo "=== $s"; "$P" "$T/$s.py" "$1"; done
