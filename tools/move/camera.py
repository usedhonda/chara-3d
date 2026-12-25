"""台本の camera（見せるカメラ）を確かめて、動きのファイルへ入れる。act.py と walk.py が呼ぶ。1つで動かすと、カメラだけを確かめて入れ直す: camera.py 台本.json 動き.clip.json
どのカットも、数字は「立体に見えるか」「酔わないか」「顔が変に見えないか」のためのもの。書き方は guides/06-motion.md"""
import sys, os, json, base64
import numpy as np, room as RM
ease = lambda u: u * u * (3 - 2 * u)
def along(v, u):
    if not isinstance(v, (list, tuple)): return np.full_like(u, float(v))
    n = len(v) - 1
    if not n: return np.full_like(u, float(v[0]))
    x = np.minimum(u * n, n - 1e-9); i = np.floor(x).astype(int); f = x - i; a = np.array(v, float); g = lambda k: a[np.clip(k, 0, n)]
    return .5 * (2 * g(i) + (g(i + 1) - g(i - 1)) * f + (2 * g(i - 1) - 5 * g(i) + 4 * g(i + 1) - g(i + 2)) * f ** 2 + (3 * g(i) - g(i - 1) - 3 * g(i + 1) + g(i + 2)) * f ** 3)
def check(C, seconds, loop=False):
    """FAILの理由の一覧を返す。空ならPASS"""
    bad, S = [], C.get('shots', []); wide = turn = 0; near = 9.
    if not S: return ['No shots']
    for n, s in enumerate(S, 1):
        a, b = s['t']; w = f'Shot {n} ({a}–{b}s)'; at = s.get('at', 'chest'); L = at if isinstance(at, list) and not isinstance(at[0], (int, float)) else [at]
        if b - a < 1.2: bad.append(f'{w}: too short. Use at least 1.2 seconds.'); continue
        if any(isinstance(x, str) and x not in ('head', 'chest', 'hips', 'hands', 'feet') for x in L): bad.append(f'{w}: at must be head, chest, hips, hands, feet, or [x,y,z].')
        if n > 1 and abs(a - S[n - 2]['t'][1]) > 1e-6: bad.append(f'{w}: must begin where the previous shot ends at {S[n - 2]["t"][1]} seconds.')
        u = ease(np.linspace(0, 1, max(8, int((b - a) * 30)))); yaw, up, see, mm = along(s['yaw'], u), along(s.get('up', 6), u), along(s['see'], u), along(s.get('mm', C.get('mm', 50)), u); d = see / 2 * mm / 12
        v = np.abs(np.gradient(yaw, (b - a) / (len(u) - 1))).max()
        if v > 120: bad.append(f'{w}: camera orbit peaks at {v:.0f} deg/s (limit 120). Reduce the yaw range or extend the shot.')
        if up.max() > 60 or up.min() < -5: bad.append(f'{w}: up must be between -5 and 60 degrees.')
        if mm.min() < 20 or mm.max() > 100: bad.append(f'{w}: mm must be between 20 and 100.')
        if d.min() < .45: bad.append(f'{w}: camera too close ({d.min():.2f} m, minimum 0.45 m). Increase see or mm.')
        if 'head' in L:
            m = see < .85   # 顔の近くは、正面の近くから撮る。ななめ上や真横の大写しは、絵の顔とちがって見える
            if m.any() and (np.abs(yaw[m]).max() > 40 or up[m].max() > 18): bad.append(f'{w}: facial close-up (see below 0.85) requires yaw within ±40 degrees and up at most 18 degrees.')
        wide, near, turn = max(wide, see.max()), min(near, see.min()), max(turn, np.ptp(yaw))
    if S[0]['t'][0] > 0: bad.append('The first shot must start at 0 seconds')
    if not loop and S[-1]['t'][1] < seconds - .05: bad.append(f'Camera shots do not cover the motion through {seconds:.1f} seconds.')
    if wide < 1.8: bad.append('Missing a wide shot of the character or room (see at least 1.8)')
    if near > .7: bad.append('Missing a close-up of hands or face (see at most 0.7)')
    if turn < 89.5: bad.append(f'Largest orbit is {turn:.0f} degrees. Include at least one orbit of 90 degrees or more.')
    return bad
def clear(clip, C):
    """部屋の物が、見る先を隠したり、画面の手前に入ったりしていないか。だめな所では、空いている向き（yaw）も出す"""
    T = RM.tris(base64.b64decode(clip['room']['data']), clip['room']); bad = []; S = clip['spots']; st = 6 / clip['fps']
    if T is None: print('  Camera: compressed room GLB prevents obstruction checks. Inspect still frames.'); return bad
    M = RM.Room(T); spot = lambda a, t: np.array([np.interp(t, np.arange(len(S[a])) * st, v) for v in np.array(S[a]).T]) if isinstance(a, str) else np.array(a, float)
    for n, s in enumerate(C['shots'], 1):
        a, b = s['t']; t = np.linspace(a, b, max(6, int((b - a) / .25))); u = ease((t - a) / (b - a)); at = s.get('at', 'chest'); L = at if isinstance(at, list) and not isinstance(at[0], (int, float)) else [at]; K = [along(s['yaw'], u), along(s.get('up', 6), u), along(s['see'], u), along(s.get('mm', C.get('mm', 50)), u)]
        P = np.array([[along([float(spot(x, v)[j]) for x in L], u[i:i + 1])[0] for j in range(3)] for i, v in enumerate(t)]); V = [M.view(P[i], *[k[i] for k in K]) for i in range(len(t))]; no = lambda v: v[2] or v[0] > .20 or v[1] > .03; W = [i for i, v in enumerate(V) if no(v)]
        if not W: continue
        i = max(W, key=lambda i: V[i][2] + V[i][0] + V[i][1] * 3); c, e, h = V[i]; free = [y for y in range(-180, 180, 15) if not no(M.view(P[i], y, *[k[i] for k in K[1:]]))]
        bad.append(f'Shot {n} ({a}–{b}s): at {t[W[0]]:.1f}–{t[W[-1]]:.1f}s, room geometry ' + ('blocks the target' if h else f'passes close to the camera ({e * 100:.0f}% of the frame)' if e > .03 else f'obstructs the foreground ({c * 100:.0f}% of the frame)') + f'. At {t[i]:.1f}s and up={K[1][i]:.0f}, clear yaw: {free or "none. Raise up or reduce see and mm to move in front of the obstruction."}')
    return bad
def room(clip, q, base):
    """台本の room = {"file": 部屋.glb（台本から見た場所）, "pos": [x, y, z], "yaw": 度, "scale": 倍, "bg": "#色"} を、中身ごと動きのファイルへ入れる。ファイルの場所は残さない"""
    r = q.get('room')
    if not r: return clip.pop('room', None)
    b = open(os.path.join(base, r['file']), 'rb').read()
    if b[:4] != b'glTF': sys.exit(f'Room file {r["file"]} is not a GLB.')
    clip['room'] = dict(pos=r.get('pos', [0, 0, 0]), yaw=r.get('yaw', 0), scale=r.get('scale', 1), **({'bg': r['bg']} if 'bg' in r else {}), data=base64.b64encode(b).decode())
def put(clip, q, base='.'):
    room(clip, q, base); C = q.get('camera')
    if not C: return True
    n = clip['frames']; bad = check(C, (n if clip['loop'] else n - 1) / clip['fps'], clip['loop']) + (clear(clip, C) if clip.get('room') else []); clip['camera'] = C
    for b in bad: print('  Camera:', b)
    print('Camera', 'FAIL' if bad else 'PASS', f'{len(C["shots"])} shots'); return not bad
if __name__ == '__main__': c = json.load(open(sys.argv[2])); ok = put(c, json.load(open(sys.argv[1])), os.path.dirname(sys.argv[1])); json.dump(c, open(sys.argv[2], 'w'), ensure_ascii=False, separators=(',', ':')); sys.exit(0 if ok else 1)
