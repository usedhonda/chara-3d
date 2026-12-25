# 一周動画の検査。絵の中の点を追い、短い区間ごとに「1つの固い形の回転」に合うかを測る。回った角度も、絵の動きだけから計算する
# 使い方: turn.py 動画 出力フォルダー @秒=角度 ... 角度=絵 ...（@は、その時刻の角度が分かっているとき。例: @0=0 @3=90 @12=360 0=front.png）  /  turn.py --test
import cv2, numpy as np, json, os, sys

def read(f):
    c = cv2.VideoCapture(f); fps = c.get(cv2.CAP_PROP_FPS); o = []
    while True:
        ok, i = c.read()
        if not ok: break
        o.append(i)
    if not o: raise SystemExit('Cannot read video: ' + f)
    return np.array(o), fps

def masks(F, thr=18):
    o = np.zeros(F.shape[:3], bool)
    for n, i in enumerate(F):
        s = i.shape[1] // 24; bg = np.median(np.r_[i[:s, :s].reshape(-1, 3), i[:s, -s:].reshape(-1, 3)], 0); k = (np.abs(i.astype(int) - bg).max(2) > thr).astype('uint8'); k = cv2.morphologyEx(k, cv2.MORPH_OPEN, np.ones((5, 5), 'uint8'))
        c, _ = cv2.findContours(k, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if c: m = np.zeros_like(k); cv2.drawContours(m, [q for q in c if cv2.contourArea(q) > .01 * k.size], -1, 1, -1); o[n] = m > 0
    return o

def tracks(G, M, every=6, reach=72, n=600):  # 前へ追って、後ろへ戻ってこられた点だけを残す
    N, H, W = G.shape; out = []; P = dict(winSize=(17, 17), maxLevel=3, criteria=(3, 30, .01)); er = [cv2.erode(m.astype('uint8'), np.ones((7, 7), 'uint8')) for m in M]
    for s in range(0, N - 10, every):
        p = cv2.goodFeaturesToTrack(G[s], n, .004, min(H, W) / 110, mask=er[s], blockSize=5)
        if p is None: continue
        p = p.astype('float32'); T = np.full((reach + 1, len(p), 2), np.nan, 'float32'); T[0] = p[:, 0]; live = np.ones(len(p), bool); q = p
        for d in range(1, min(reach, N - 1 - s) + 1):
            r, a, _ = cv2.calcOpticalFlowPyrLK(G[s + d - 1], G[s + d], q, None, **P); b, c, _ = cv2.calcOpticalFlowPyrLK(G[s + d], G[s + d - 1], r, None, **P); e = np.abs(b - q).max(2)[:, 0]; x = np.clip(np.rint(np.nan_to_num(r[:, 0])).astype(int), 0, [W - 1, H - 1])
            live &= (a[:, 0] == 1) & (c[:, 0] == 1) & (e < .4) & (er[s + d][x[:, 1], x[:, 0]] > 0); T[d, live] = r[live, 0]; q = r
            if live.sum() < 5: break
        L = np.isfinite(T[..., 0]).sum(0); out += [(s, T[:l, j].astype(float)) for j, l in enumerate(L) if l >= 10]
    return out

def rigid(X, it=30, hub=.5):  # X = 点×コマ の横位置。horizontal offsetと回転だけで説明する。返すのは、点ごとのずれ、コマごとの角度、点の位置 (横, 奥行き)、長さ一定の条件からのずれ
    w = np.ones(len(X))
    for _ in range(it): m = np.average(X, axis=0, weights=w); U, S, V = np.linalg.svd((X - m) * np.sqrt(w)[:, None], full_matrices=False); B = V[:2]; r = np.sqrt((((X - m) - (X - m) @ B.T @ B) ** 2).mean(1)); w = 1 / np.maximum(1, r / hub) ** 2
    M = B.T; A = np.c_[M[:, 0] ** 2, 2 * M[:, 0] * M[:, 1], M[:, 1] ** 2]; q = np.linalg.lstsq(A, np.ones(len(M)), rcond=None)[0]; C = np.array([[q[0], q[1]], [q[1], q[2]]])
    if np.linalg.eigvalsh(C).min() <= 0: return r, None, None, 1.
    Q = np.linalg.cholesky(C); D = M @ Q; t = np.unwrap(np.arctan2(D[:, 1], D[:, 0])); s = np.sign(t[-1] - t[0]); t = (t - t[0]) * s; return r, t, (X - m) @ B.T @ np.linalg.inv(Q).T, np.abs(A @ q - 1).max()

def windows(tr, N, k, L=36, step=12, sel=None, least=20, minturn=8.):  # 区間ごとの結果
    o = []
    for a in range(0, N - 1, step):
        b = min(a + L, N - 1)
        if b - a < L // 2: break
        X = np.array([p[a - s:b - s + 1, 0] for j, (s, p) in enumerate(tr) if s <= a and s + len(p) - 1 >= b and (sel is None or sel[j])])
        if len(X) < least: o.append(dict(a=a, b=b, n=len(X))); continue
        r, t, _, e = rigid(X); g = t is not None and e < .25 and np.degrees(t[-1]) > minturn; o.append(dict(a=a, b=b, n=len(X), px=float(np.median(r) * k), near=float((r * k < 1.5).mean()), turn=float(np.degrees(t[-1])) if t is not None else None, t=t if g else None))
    return o

def pace(tr, N):  # コマごとの動きの大きさ（回る速さにほぼ比例する）
    v = [[] for _ in range(N - 1)]
    for s, p in tr:
        for i, q in enumerate(np.abs(np.diff(p[:, 0]))): v[s + i].append(q)
    v = np.array([np.mean(q) if len(q) > 5 else np.nan for q in v]); n = np.arange(N - 1); ok = np.isfinite(v); return np.interp(n, n[ok], v[ok]) + 1e-4

def angles(tr, N, win, known=None, turn=360.):  # 区間の角度から速さを出し、分からないコマは動きの大きさで補い、分かっている角度の間を割り振る
    v = pace(tr, N); s = [[] for _ in range(N - 1)]
    for w in win:
        if w.get('t') is not None:
            for i, d in enumerate(np.degrees(np.diff(w['t']))): s[w['a'] + i].append(d)
    m = np.array([np.median(q) if q else np.nan for q in s]); ok = np.isfinite(m); f = np.median(m[ok] / v[ok]) if ok.any() else 1.; m = np.where(ok, m, v * f); raw = float(m.sum()); z = np.r_[0, np.cumsum(np.maximum(m, 1e-4))]; kn = known or {0: 0., N - 1: turn}; kf = sorted(kn); return np.interp(z, z[kf], [kn[i] for i in kf]), raw, m

def mirror(M, dg, k):  # 半周あとの輪郭は左右反対になるはず。ずらして合わせた重なり
    N, H, W = M.shape; o = []
    for n in range(0, N, 4):
        j = int(np.argmin(np.abs((dg - dg[n] - 180 + 180) % 360 - 180))); g = M[j][:, ::-1]; cx = lambda m: (np.where(m.any(0))[0][[0, -1]]).mean(); s0 = int(round(cx(M[n]) - cx(g))); b = 0
        for s in range(s0 - 12, s0 + 13, 2): h = np.roll(g, s, 1); b = max(b, (M[n] & h).sum() / (M[n] | h).sum())
        o.append((b, dg[n]))
    return np.array(o)

def backward(tr, N, v):
    """途中で向きを変えて逆に回った角度。区間ごとの角度は向きを正にそろえてあるので、それだけでは分からない。見えている面の点は、いつも回る向きと同じ側へ動く。その向きが、いちばん長く続いた向きと反対の間に回った角度を足す"""
    s = [[] for _ in range(N - 1)]
    for a, p in tr:
        for i, q in enumerate(np.diff(p[:, 0])): s[a + i].append(q)
    m = np.array([np.median(q) if len(q) > 5 else np.nan for q in s]); ok = np.isfinite(m); m = np.interp(np.arange(N - 1), np.flatnonzero(ok), m[ok]); m = np.convolve(np.r_[[m[0]] * 4, m, [m[-1]] * 4], np.ones(9) / 9, 'valid'); w = np.maximum(v, 0); d = np.sign((np.sign(m) * w).sum()) or 1.; bad = np.sign(m) == -d; q = np.flatnonzero(np.diff(np.r_[0, bad.astype(int), 0])); R = [(float(w[a:b].sum()), int(a), int(b)) for a, b in zip(q[::2], q[1::2])]
    return max(R) if R else (0., 0, 0)

def still(v, fps):
    """止まっている時間（毎秒3度より遅い、いちばん長い所）と、逆に回った角度"""
    d = np.convolve(np.r_[[v[0]] * 2, v, [v[-1]] * 2], np.ones(5) / 5, 'valid'); q = np.flatnonzero(np.diff(np.r_[0, (d * fps < 3).astype(int), 0])); R = [(b - a, a) for a, b in zip(q[::2], q[1::2])]; n, a = max(R) if R else (0, 0)
    return dict(still_s=round(n / fps, 2), still_at_s=round(a / fps, 2), reverse_deg=round(float(-np.minimum(d, 0).sum()), 1))

def analyse(F, fps=24., pins={}, known=None, turn=360., tr=None):
    N, H, W = F.shape[:3]; k = 1024 / W; M = masks(F)  # 長さは横1024画素に直して書く
    if tr is None: tr = tracks(np.array([cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in F]), M)
    win = windows(tr, N, k); dg, raw, v = angles(tr, N, win, known, turn); g = [w for w in win if 'px' in w]; sp = np.diff(dg) * fps; top = np.array([np.where(q.any(1))[0][0] for q in M]) * k; mi = mirror(M, dg, k)
    o = dict(frames=N, size=[W, H], fps=fps, tracks=len(tr), rigid_px=dict(median=round(float(np.median([w['px'] for w in g])), 2), worst=round(max(w['px'] for w in g), 2), near=round(float(np.mean([w['near'] for w in g])), 2)), turn_from_pattern=round(raw, 1), speed_deg_per_s=dict(min=round(float(sp.min()), 1), max=round(float(sp.max()), 1)), mirror=dict(mean=round(float(mi[:, 0].mean()), 4), min=round(float(mi[:, 0].min()), 4), at=round(float(mi[mi[:, 0].argmin(), 1]))), top_px=[round(float(top.min()), 1), round(float(top.max()), 1)], **still(v, fps))
    b = backward(tr, N, v); o['reverse_deg'] = round(max(o['reverse_deg'], b[0]), 1); o['reverse_s'] = [round(b[1] / fps, 2), round(b[2] / fps, 2)]
    o['windows'] = [[w['a'], w['n'], round(w.get('px', -1), 2), round(w.get('near', -1), 2), round(w['turn'], 1) if w.get('turn') is not None else None, round(float(dg[w['b']] - dg[w['a']]), 1)] for w in win]
    for t, f in pins.items():
        p = cv2.resize(cv2.imread(f), (W, H), interpolation=cv2.INTER_AREA); c = np.where(np.abs((dg - t + 180) % 360 - 180) < 30)[0]; d = [np.abs(cv2.GaussianBlur(F[n], (0, 0), 1).astype(int) - cv2.GaussianBlur(p, (0, 0), 1)).mean() for n in c]; b = int(np.argmin(d)); o.setdefault('pins', {})[f'{t:g}'] = dict(diff=round(float(d[b]), 2), at_deg=round(float(dg[c[b]]), 1), at_s=round(c[b] / fps, 2))
    return o, dict(dg=dg, tr=tr, win=win, M=M)

def sheet(F, dg, f, n=16, w=300):
    H, W = F.shape[1:3]; t = []
    for q in range(n): b = 360 * q / n; i = int(np.argmin(np.abs(dg - b))); s = cv2.resize(F[i], (w, w * H // W), interpolation=cv2.INTER_AREA); cv2.putText(s, f'{b:.0f}', (6, 22), 0, .6, (0, 0, 200), 2); t.append(s)
    cv2.imwrite(f, np.vstack([np.hstack(t[i:i + n // 2]) for i in range(0, n, n // 2)]), [1, 88])

def strip(F, box, f, step=5, w=200, cols=12):  # 1か所（目など）だけを全部のコマで見る。まばたき探し用
    x0, y0, x1, y1 = box; t = []
    for n in range(0, len(F), step): s = cv2.resize(F[n][y0:y1, x0:x1], (w, w * (y1 - y0) // (x1 - x0)), interpolation=cv2.INTER_AREA); cv2.putText(s, str(n), (3, 13), 0, .4, (0, 0, 200), 1); t.append(s)
    t += [np.zeros_like(t[0])] * (-len(t) % cols); cv2.imwrite(f, np.vstack([np.hstack(t[i:i + cols]) for i in range(0, len(t), cols)]), [1, 85])

def fake(case, N=145, S=640):  # 確かめ用: 髪の土台の面に細い線の模様を付けて回す
    from shell import base; import lib
    P, _ = base(); P = P[::3, ::4]; nv, nu = P.shape[:2]; rg = np.random.default_rng(3); tex = np.full((nv, nu), 70.)
    for _ in range(150): u0, amp, y0, l = rg.integers(nu), rg.normal(0, 2), rg.integers(nv), rg.integers(30, 120); y = np.arange(y0, min(y0 + l, nv)); x = (u0 + amp * np.sin((y - y0) / 20)).astype(int) % nu; tex[y, x] = rg.integers(10, 200)
    T = lib.grid(nv, nu, True); out = []; q = P.reshape(-1, 3); col = np.repeat(tex.reshape(-1, 1), 3, 1); q = q - [0, 0, 180]
    for n in range(N):
        a = 360 * n / (N - 1); p = q.copy()
        if case == 'speed': a += 6 * np.sin(np.radians(2 * a))
        if case == 'sway': p[:, 0] += 14 * np.sin(np.radians(3 * a)) * np.clip((p[:, 1] - 300) / 400, 0, 1)
        if case == 'slide': r = np.radians(-.1 * a); p = np.stack([p[:, 0] * np.cos(r) - p[:, 2] * np.sin(r), p[:, 1], p[:, 0] * np.sin(r) + p[:, 2] * np.cos(r)], 1)  # 模様だけが1割遅れて回る
        b = lib.Buf().add(p, T, (a, 512.)); i = np.where((b.t >= 0)[..., None], b.get(col, T), lib.BG); out.append(cv2.resize(i.astype('uint8'), (S, S), interpolation=cv2.INTER_AREA))
    return np.array(out)

if __name__ == '__main__':
    if sys.argv[1] == '--test':
        for c in sys.argv[2:] or ['rigid', 'speed', 'sway', 'slide']: o, d = analyse(fake(c)); n = np.arange(145); e = d['dg'] - 360 * n / 144 - (6 * np.sin(np.radians(5 * n)) if c == 'speed' else 0); print(c, json.dumps({k: o[k] for k in ('tracks', 'rigid_px', 'turn_from_pattern', 'speed_deg_per_s', 'mirror')}), 'maximum angle error', round(float(np.abs(e).max()), 2), flush=True)
    else:
        F, fps = read(sys.argv[1]); O = sys.argv[2]; os.makedirs(O, exist_ok=True); pin = {float(s.split('=')[0]): s.split('=', 1)[1] for s in sys.argv[3:] if s[0] != '@'}; kn = {min(int(round(float(s[1:].split('=')[0]) * fps)), len(F) - 1): float(s.split('=')[1]) for s in sys.argv[3:] if s[0] == '@'}
        o, d = analyse(F, fps, pin, kn or None); json.dump(o, open(O + '/turn.json', 'w'), ensure_ascii=False, indent=1); sheet(F, d['dg'], O + '/turn.jpg'); np.savez_compressed(O + '/angles.npz', dg=d['dg']); print(json.dumps(o, ensure_ascii=False))
        r, t, sp = o['rigid_px'], o['turn_from_pattern'], o['speed_deg_per_s']; ok = r['median'] <= 1. and r['worst'] <= 2.5 and 335 <= t <= 385 and o['reverse_deg'] < 3 and o['still_s'] <= 1.5; print(f"Tracking error median {r['median']} (max 1.0), worst {r['worst']} (max 2.5), rotation {t:.0f}° (335–385), speed {sp['min']:.0f}–{sp['max']:.0f}°/s, reverse {o['reverse_deg']:.0f}° at {o['reverse_s'][0]}–{o['reverse_s'][1]}s (max 3), longest standstill {o['still_s']}s at {o['still_at_s']}s (max 1.5; the angles are read from the picture, so a short one does no harm) →", 'PASS. Inspect turn.jpg for blinking and compare the first and last frames.' if ok else 'FAIL')
