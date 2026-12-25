#!/bin/bash
# 必要な物がpresentかを調べる: PY=使うPython check-env.sh   （足りない物の入れ方は character/00-setup.md）
T="$(cd "$(dirname "$0")" && pwd)"; P="${PY:-python3}"; ok=1
say() { if [ "$1" = 0 ]; then echo "Found: $2"; else echo "Missing: $2 → $3"; ok=0; fi; }
"$P" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; say $? "Python 3.11+ ($P)" "character/00-setup.md step 1"
"$P" -c 'import numpy, scipy, numba, cv2' 2>/dev/null; say $? "Python dependencies" "character/00-setup.md step 2"
command -v ffmpeg >/dev/null; say $? ffmpeg "character/00-setup.md step 1"
command -v node >/dev/null && node -e 'process.exit(+process.versions.node.split(".")[0] >= 22 ? 0 : 1)'; say $? "Node.js 22+" "character/00-setup.md step 1"
[ -d "$T/view/node_modules/three" ] && [ -d "$T/view/node_modules/meshoptimizer" ] && [ -x "$T/view/node_modules/.bin/esbuild" ]; say $? "Capture dependencies" "(cd $T/view && npm ci)"
C="${CHROME:-$([ "$(uname)" = Darwin ] && echo '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' || echo google-chrome)}"; command -v "$C" >/dev/null; say $? "Chrome ($C)" "Install Chrome or set the CHROME environment variable to its path"
[ $ok = 1 ] && echo PASS || { echo FAIL; exit 1; }
