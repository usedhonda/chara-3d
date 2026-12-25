#!/bin/bash
# VRM と動きを、外からの読みこみが無いページ1枚にまとめる: pack.sh キャラ.vrm config.json 出力.html 動き1.json 動き2.json ...
set -e
[ $# -ge 3 ] || { sed -n 2p "$0"; exit 1; }
H="$(cd "$(dirname "$0")" && pwd)"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
"$H/node_modules/.bin/esbuild" "$H/page/view.js" --bundle --minify --format=iife --outfile="$T/view.js" --log-level=error --legal-comments=eof
python3 -I - "$H/page/view.html" "$T/view.js" "$@" <<'PY'
import base64, hashlib, html, json, os, sys
tpl, js, vrm, cfg, out, *clips = sys.argv[1:]
C = json.load(open(cfg, encoding='utf-8')); safe = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
page = open(tpl, encoding='utf-8').read().replace('__TITLE__', html.escape(C['title'])).replace('__BG__', html.escape(C['BG']))
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); clips = [json.load(open(p, encoding='utf-8')) for p in clips]; rooms = {}
for c in clips:   # 同じ部屋は1回だけ入れる
    if c.get('room'): k = hashlib.sha1(c['room']['data'].encode()).hexdigest()[:12]; rooms[k] = c['room']['data']; c['room']['data'] = k
with open(out, 'w', encoding='utf-8') as f:
    f.write(page)
    f.write('<script type="text/plain" id="vrm">' + base64.b64encode(open(vrm, 'rb').read()).decode() + '</script>')
    f.write('<script type="application/json" id="config">' + safe(C) + '</script>')
    f.write('<script type="application/json" id="clips">' + safe(clips) + '</script>')
    f.write('<script type="application/json" id="rooms">' + safe(rooms) + '</script>')
    f.write('<script>' + open(js, encoding='utf-8').read().replace('</script', '<\\/script') + '</script></html>\n')
print(os.path.getsize(out), out)
PY
