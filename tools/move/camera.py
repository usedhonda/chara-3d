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
    """不合格の理由の一覧を返す。空なら合格"""
    bad, S = [], C.get('shots', []); wide = turn = 0; near = 9.
    if not S: return ['shots が無い']
    for n, s in enumerate(S, 1):
        a, b = s['t']; w = f'{n}つ目（{a}〜{b}秒）'; at = s.get('at', 'chest'); L = at if isinstance(at, list) and not isinstance(at[0], (int, float)) else [at]
        if b - a < 1.2: bad.append(f'{w}: 短すぎる。1.2秒以上にする'); continue
        if any(isinstance(x, str) and x not in ('head', 'chest', 'hips', 'hands', 'feet') for x in L): bad.append(f'{w}: at は head・chest・hips・hands・feet か [x,y,z]')
        if n > 1 and abs(a - S[n - 2]['t'][1]) > 1e-6: bad.append(f'{w}: 前のカットの終わり {S[n - 2]["t"][1]} 秒と続いていない')
        u = ease(np.linspace(0, 1, max(8, int((b - a) * 30)))); yaw, up, see, mm = along(s['yaw'], u), along(s.get('up', 6), u), along(s['see'], u), along(s.get('mm', C.get('mm', 50)), u); d = see / 2 * mm / 12
        v = np.abs(np.gradient(yaw, (b - a) / (len(u) - 1))).max()
        if v > 120: bad.append(f'{w}: 回りこみが速い（最大 {v:.0f}度/秒）。120 まで。yaw の幅を減らすか、時間をのばす')
        if up.max() > 60 or up.min() < -5: bad.append(f'{w}: up は -5〜60 度')
        if mm.min() < 20 or mm.max() > 100: bad.append(f'{w}: mm は 20〜100')
        if d.min() < .45: bad.append(f'{w}: カメラが近すぎる（{d.min():.2f}m）。0.45m 以上。see か mm を大きくする')
        if 'head' in L:
            m = see < .85   # 顔の近くは、正面の近くから撮る。ななめ上や真横の大写しは、絵の顔とちがって見える
            if m.any() and (np.abs(yaw[m]).max() > 40 or up[m].max() > 18): bad.append(f'{w}: 顔の大写し（see 0.85 未満）は、yaw ±40 度、up 18 度まで')
        wide, near, turn = max(wide, see.max()), min(near, see.min()), max(turn, np.ptp(yaw))
    if S[0]['t'][0] > 0: bad.append('1つ目は 0 秒から始める')
    if not loop and S[-1]['t'][1] < seconds - .05: bad.append(f'動きの終わり {seconds:.1f} 秒まで、カットが無い')
    if wide < 1.8: bad.append('全身や部屋が見える引いた絵（see 1.8 以上）が無い')
    if near > .7: bad.append('手もとや顔の寄った絵（see 0.7 以下）が無い')
    if turn < 89.5: bad.append(f'大きく回りこむカットが無い（いちばん大きくて {turn:.0f}度）。90 度以上を1つは入れる')
    return bad
def clear(clip, C):
    """部屋の物が、見る先を隠したり、画面の手前に入ったりしていないか。だめな所では、空いている向き（yaw）も出す"""
    T = RM.tris(base64.b64decode(clip['room']['data']), clip['room']); bad = []; S = clip['spots']; st = 6 / clip['fps']
    if T is None: print('  カメラ: 部屋の GLB が圧縮されていて、手前の物の検査はできない。静止画で見る'); return bad
    M = RM.Room(T); spot = lambda a, t: np.array([np.interp(t, np.arange(len(S[a])) * st, v) for v in np.array(S[a]).T]) if isinstance(a, str) else np.array(a, float)
    for n, s in enumerate(C['shots'], 1):
        a, b = s['t']; t = np.linspace(a, b, max(6, int((b - a) / .25))); u = ease((t - a) / (b - a)); at = s.get('at', 'chest'); L = at if isinstance(at, list) and not isinstance(at[0], (int, float)) else [at]; K = [along(s['yaw'], u), along(s.get('up', 6), u), along(s['see'], u), along(s.get('mm', C.get('mm', 50)), u)]
        P = np.array([[along([float(spot(x, v)[j]) for x in L], u[i:i + 1])[0] for j in range(3)] for i, v in enumerate(t)]); V = [M.view(P[i], *[k[i] for k in K]) for i in range(len(t))]; no = lambda v: v[2] or v[0] > .20 or v[1] > .03; W = [i for i, v in enumerate(V) if no(v)]
        if not W: continue
        i = max(W, key=lambda i: V[i][2] + V[i][0] + V[i][1] * 3); c, e, h = V[i]; free = [y for y in range(-180, 180, 15) if not no(M.view(P[i], y, *[k[i] for k in K[1:]]))]
        bad.append(f'{n}つ目（{a}〜{b}秒）: {t[W[0]]:.1f}〜{t[W[-1]]:.1f}秒で、部屋の物が' + ('見る先を隠す' if h else f'すぐ前をかすめる（画面の{e * 100:.0f}%）' if e > .03 else f'手前をふさぐ（画面の{c * 100:.0f}%）') + f'。{t[i]:.1f}秒の up {K[1][i]:.0f} なら、空いている yaw は {free or "無い。up を上げるか、see と mm を小さくして物より近くへ寄る"}')
    return bad
def room(clip, q, base):
    """台本の room = {"file": 部屋.glb（台本から見た場所）, "pos": [x, y, z], "yaw": 度, "scale": 倍, "bg": "#色"} を、中身ごと動きのファイルへ入れる。ファイルの場所は残さない"""
    r = q.get('room')
    if not r: return clip.pop('room', None)
    b = open(os.path.join(base, r['file']), 'rb').read()
    if b[:4] != b'glTF': sys.exit(f'room の {r["file"]} は GLB ではない')
    clip['room'] = dict(pos=r.get('pos', [0, 0, 0]), yaw=r.get('yaw', 0), scale=r.get('scale', 1), **({'bg': r['bg']} if 'bg' in r else {}), data=base64.b64encode(b).decode())
def put(clip, q, base='.'):
    room(clip, q, base); C = q.get('camera')
    if not C: return True
    n = clip['frames']; bad = check(C, (n if clip['loop'] else n - 1) / clip['fps'], clip['loop']) + (clear(clip, C) if clip.get('room') else []); clip['camera'] = C
    for b in bad: print('  カメラ:', b)
    print('カメラ', '不合格' if bad else '合格', f'{len(C["shots"])}カット'); return not bad
if __name__ == '__main__': c = json.load(open(sys.argv[2])); ok = put(c, json.load(open(sys.argv[1])), os.path.dirname(sys.argv[1])); json.dump(c, open(sys.argv[2], 'w'), ensure_ascii=False, separators=(',', ':')); sys.exit(0 if ok else 1)
