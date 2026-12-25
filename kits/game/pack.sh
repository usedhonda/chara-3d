#!/bin/bash
# Build the playable page as one offline file: pack.sh character.vrm config.json fight_folder game.json output.html ["Title"]
set -e
[ $# -ge 5 ] || { sed -n 2p "$0"; exit 1; }
H="$(cd "$(dirname "$0")" && pwd)"; V="$H/../../tools/view"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
NODE_PATH="$V/node_modules" "$V/node_modules/.bin/esbuild" "$H/play.js" --bundle --minify --format=iife --outfile="$T/play.js" --log-level=error --legal-comments=eof
python3 -I - "$H/play.html" "$T/play.js" "$@" <<'PY'
import base64, html, json, os, sys
tpl, js, vrm, cfg, fight, game, out, *title = sys.argv[1:]
BASE = 'stance walk_f walk_b dash backstep duck block win'.split()
C = json.load(open(cfg, encoding='utf-8')); M = json.load(open(fight + '/moves.json', encoding='utf-8')); have = {m['name'] for m in M['moves']}
if not {'stance', 'walk_f', 'walk_b'} <= have: sys.exit('stance, walk_f, and walk_b are required. Run tools/move/fight.py and check its report.')
G = json.load(open(game, encoding='utf-8')); info = {m['name']: m for m in M['moves']}; keys = [a['key'] for a in G['attacks']]; ids = [a['id'] for a in G['attacks']]
for a in G['attacks']:
    for n in a['moves']:
        if n not in info: sys.exit(f"{a['id']}: no move named {n}. Available strikes: " + ' '.join(k for k, m in info.items() if m.get('hit')))
        if not info[n].get('hit'): sys.exit(f"{a['id']}: {n} is not a strike.")
    bad = [n for n in a['moves'] if not info[n].get('pass', True)]; a['moves'] = [n for n in a['moves'] if n not in bad]
    if bad: print(f"Left out of {a['id']} because fight.py failed them: {' '.join(bad)}")
    if not a['moves']: sys.exit(f"{a['id']}: no passing move left. Choose another one in {game}.")
if len(set(keys)) < len(keys) or any(len(k) != 1 or not k.isalpha() or k != k.upper() or k in 'WASDGB' for k in keys): sys.exit('Each attack needs its own key: one capital letter other than W A S D G B.')
if len(set(ids)) < len(ids) or set(ids) & {'fwd', 'back', 'down', 'guard', 'dash', 'backstep', 'win'}: sys.exit('Each attack needs its own id, different from fwd back down guard dash backstep win.')
USE = BASE + [n for n in info if any(n in a['moves'] for a in G['attacks'])]
clips = [json.load(open(f'{fight}/{n}.clip.json', encoding='utf-8')) for n in USE if n in have]; safe = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
page = open(tpl, encoding='utf-8').read().replace('__TITLE__', html.escape(title[0] if title else C['title'])).replace('__BG__', html.escape(C['BG'])); os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
with open(out, 'w', encoding='utf-8') as f:
    f.write(page + '<script type="text/plain" id="vrm">' + base64.b64encode(open(vrm, 'rb').read()).decode() + '</script>')
    for k, v in dict(config=C, clips=clips, moves=M, game=G).items(): f.write(f'<script type="application/json" id="{k}">{safe(v)}</script>')
    f.write('<script>' + open(js, encoding='utf-8').read().replace('</script', '<\\/script') + '</script></html>\n')
print(os.path.getsize(out), out)
PY
