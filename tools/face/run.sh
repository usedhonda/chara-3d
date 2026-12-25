#!/bin/bash
# 顔の立体を作って検査する: run.sh 設定.json 出力フォルダー  （read は設定の read が変わった時だけやり直す）
set -eo pipefail; T="$(cd "$(dirname "$0")"; pwd)"; P="${PY:-python3}"; C="$1"; O="$2"; mkdir -p "$O"
"$P" -I - "$C" "$O" <<'P'
import json,sys,os
c=json.load(open(sys.argv[1]))
for k in ('read','one','two'):
    f=f'{sys.argv[2]}/{k}.json'; s=json.dumps(c[k],indent=1)
    if not os.path.exists(f) or open(f).read()!=s: open(f,'w').write(s)
P
[ "$O/read.npz" -nt "$O/read.json" ] || "$P" -I "$T/face/read_face.py" "$O/read.json" "$O/read.npz"
"$P" -I "$T/face/fit_face.py" "$O/read.npz" "$O/one.json" "$O/fit1.npz"
"$P" -I "$T/face/trace.py" "$O/read.npz" "$O/fit1.npz" "$O/two.json" "$O/read2.npz"
"$P" -I "$T/face/fit2.py" "$O/read2.npz" "$O/fit1.npz" "$O/two.json" "$O/face.npz"
echo '=== Checks'; "$P" -I "$T/check/relief.py" "$O/read2.npz" "$O/face.npz" "$O/two.json" "$O/relief.jpg"
