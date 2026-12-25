#!/bin/bash
# 必要な物がそろっているかを調べる: PY=使うPython check-env.sh   （足りない物の入れ方は guides/00-setup.md）
T="$(cd "$(dirname "$0")" && pwd)"; P="${PY:-python3}"; ok=1
say() { if [ "$1" = 0 ]; then echo "ある   $2"; else echo "ない   $2 → $3"; ok=0; fi; }
"$P" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; say $? "Python 3.11 以上（$P）" "guides/00-setup.md の 1"
"$P" -c 'import numpy, scipy, numba, cv2' 2>/dev/null; say $? "Python の部品" "guides/00-setup.md の 2"
command -v ffmpeg >/dev/null; say $? ffmpeg "guides/00-setup.md の 1"
command -v node >/dev/null && node -e 'process.exit(+process.versions.node.split(".")[0] >= 22 ? 0 : 1)'; say $? "Node.js 22 以上" "guides/00-setup.md の 1"
[ -d "$T/view/node_modules/three" ] && [ -d "$T/view/node_modules/meshoptimizer" ] && [ -x "$T/view/node_modules/.bin/esbuild" ]; say $? "撮影の部品" "(cd $T/view && npm ci)"
C="${CHROME:-$([ "$(uname)" = Darwin ] && echo '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' || echo google-chrome)}"; command -v "$C" >/dev/null; say $? "Chrome（$C）" "Chrome を入れるか、環境変数 CHROME に場所を書く"
[ $ok = 1 ] && echo 合格 || { echo 不合格; exit 1; }
