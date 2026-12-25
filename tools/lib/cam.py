# 一周動画のカメラを求める: コマごとの角度、回転軸の横位置、遠近と見下ろしの強さ。動画は輪としてつなぐ（最後のコマ＝最初のコマ）
# 固定した絵の角度（pins）は必ず守り、間は長く追えた点の動きで決める。使い方は video() を読む。確認: cam.py --test
import cv2, numpy as np, numba as nb, sys, json, os
import turn

def tracks(G, M, every=8, reach=110, n=500, fb=.5):  # 輪になった動画で、前へ追って戻れた点。返すのは (始めのコマ, 点×(x, y))
    N, H, W = G.shape; out = []; P = dict(winSize=(19, 19), maxLevel=3, criteria=(3, 30, .01)); er = [cv2.erode(m.astype('uint8'), np.ones((7, 7), 'uint8')) for m in M]
    for s in range(0, N, every):
        p = cv2.goodFeaturesToTrack(G[s], n, .004, min(H, W) / 100, mask=er[s], blockSize=5)
        if p is None: continue
        T = np.full((reach + 1, len(p), 2), np.nan, 'float32'); T[0] = p[:, 0]; idx = np.arange(len(p)); q = p.astype('float32')
        for d in range(1, reach + 1):
            i, j = (s + d - 1) % N, (s + d) % N; r, a, _ = cv2.calcOpticalFlowPyrLK(G[i], G[j], q, None, **P); b, c, _ = cv2.calcOpticalFlowPyrLK(G[j], G[i], r, None, **P); e = np.abs(b - q).max(2)[:, 0]; x = np.clip(np.rint(np.nan_to_num(r[:, 0])).astype(int), 0, [W - 1, H - 1]); ok = (a[:, 0] == 1) & (c[:, 0] == 1) & (e < fb) & (er[j][x[:, 1], x[:, 0]] > 0)
            idx, q = idx[ok], r[ok]
            if len(idx) < 4: break
            T[d, idx] = q[:, 0]
        L = np.isfinite(T[..., 0]).sum(0); out += [(s, T[:l, j].astype(float)) for j, l in enumerate(L) if l >= 16]
    return out

@nb.njit(cache=True)
def _normal(s0, ln, X, a, c, hub, cap):  # 点ごとの奥行きを消した正規方程式（角度だけ）。コマは輪
    N = len(a); H = np.zeros((N, N)); g = np.zeros(N); m = len(s0); XZ = np.zeros((m, 2)); R = np.zeros(m); ca, sa = np.cos(a), np.sin(a); L = X.shape[1]; e = np.zeros(L); w = np.zeros(L); d = np.zeros(L); f0 = np.zeros(L); f1 = np.zeros(L); I = np.zeros(L, np.int64)
    for j in range(m):
        n = ln[j]; P = Q = r = 0.
        for i in range(n): I[i] = (s0[j] + i) % N; w[i] = 1.
        for _ in range(4):
            A = B = D = p = q = 0.
            for i in range(n): u, v, x = ca[I[i]], sa[I[i]], X[j, i] - c; A += w[i] * u * u; B += w[i] * u * v; D += w[i] * v * v; p += w[i] * u * x; q += w[i] * v * x
            A += 1e-4; D += 1e-4; t = A * D - B * B; P, Q = (D * p - B * q) / t, (A * q - B * p) / t; r = 0.
            for i in range(n): e[i] = X[j, i] - c - P * ca[I[i]] - Q * sa[I[i]]; r += e[i] ** 2; w[i] = 1 / max(1., abs(e[i]) / hub)
        XZ[j, 0], XZ[j, 1] = P, Q; R[j] = np.sqrt(r / n); k = min(1., hub / max(R[j], 1e-6)) ** 2
        if P * P + Q * Q > cap * cap: continue
        A = B = D = 1e-4
        for i in range(n): w[i] *= k; u, v = ca[I[i]], sa[I[i]]; A += w[i] * u * u; B += w[i] * u * v; D += w[i] * v * v; d[i] = -P * v + Q * u
        t = A * D - B * B
        for i in range(n): u, v = ca[I[i]], sa[I[i]]; f0[i], f1[i] = (D * u - B * v) / t, (A * v - B * u) / t
        for i in range(n):
            g[I[i]] += w[i] * d[i] * e[i]
            for l in range(n): H[I[i], I[l]] += d[i] * d[l] * (-w[i] * w[l] * (f0[i] * ca[I[l]] + f1[i] * sa[I[l]]) + (w[i] if i == l else 0.))
    return H, g, XZ, R

def solve(tr, N, W, pins, a0, c=None, it=40, hub=.6, smooth=.05):  # pins = {コマ: 角度}。a0 = はじめの見当（度）
    a = np.radians(np.asarray(a0, float)); c = W / 2. if c is None else c; kf = np.array(sorted(pins)); s0 = np.array([s for s, _ in tr]); ln = np.array([len(p) for _, p in tr]); X = np.zeros((len(tr), ln.max()))
    for j, (_, p) in enumerate(tr): X[j, :len(p)] = p[:, 0]
    r = np.arange(N); D = np.zeros((N, N)); D[r, r] = -2; D[r, (r + 1) % N] = 1; D[r, (r - 1) % N] = 1; w = np.zeros(N); w[N - 1] = -2 * np.pi; w[0] = 2 * np.pi  # 輪のつなぎ目で 360 度進む
    for k in range(it):
        H, g, XZ, R = _normal(s0, ln, X, a, c, hub * (6 if k < 6 else 2 if k < 12 else 1), W * .75); la = smooth * np.median(np.diag(H)[np.diag(H) > 0]); H += la * D.T @ D; g -= la * D.T @ (D @ a - w); big = 1e4 * np.diag(H).max(); H[kf, kf] += big; g[kf] += big * (np.radians([pins[i] for i in kf]) - a[kf]); d = np.linalg.solve(H, g); a += np.clip(d, -.08, .08)
        if k > 14 and np.abs(d).max() < 1e-4: break
    _, _, XZ, R = _normal(s0, ln, X, a, c, hub, W * .75); return np.degrees(a), XZ, R

def start(tr, N, W, pins):  # はじめの見当: 動きの大きさから出した速さで、固定した角度の間を割り振る（輪）
    v = [[] for _ in range(N)]
    for s, p in tr:
        for i, q in enumerate(np.abs(np.diff(p[:, 0]))): v[(s + i) % N].append(q)
    v = np.array([np.mean(q) if len(q) > 5 else np.nan for q in v]); n = np.arange(N); ok = np.isfinite(v); v = np.interp(n, n[ok], v[ok]) + 1e-3; z = np.r_[0, np.cumsum(v)]; kn = {**pins, N: pins[0] + 360}; kf = sorted(kn); return np.interp(z, z[kf], [kn[i] for i in kf])[:N]

def lens(tr, a, c, XZ, R, H, k=1.):  # 上下の動きから、遠近 1/D と見下ろし（近いほど下がる割合）を出す
    a = np.radians(a); N = len(a); A, b = [], []
    for (s, p), (X, Z), r in zip(tr, XZ, R):
        if r > 1. or len(p) < 24: continue
        i = (s + np.arange(len(p))) % N; w = X * np.sin(a[i]) - Z * np.cos(a[i]); y = p[:, 1] - H / 2; A.append(np.c_[(w - w.mean()) * y.mean(), w - w.mean()]); b.append(y - y.mean())
    A, b = np.concatenate(A), np.concatenate(b); W = np.ones(len(b))
    for _ in range(15): q = np.linalg.lstsq(A * W[:, None], b * W, rcond=None)[0]; W = np.sqrt(1 / np.maximum(1, np.abs(b - A @ q) / .5))
    return dict(per_D=float(q[0]), pitch=float(q[1]), before=float(np.median(np.abs(b))), after=float(np.median(np.abs(b - A @ q))))

def video(F, pins, extra=None, tr=None):  # F = 輪にしたコマ（最後の重複は除く）。pins = {コマ: 角度}
    N, H, W = F.shape[:3]
    if tr is None: tr = tracks(np.array([cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in F]), turn.masks(F))
    a0 = start(tr, N, W, pins); a, XZ, R = solve(tr, N, W, pins, a0); return dict(a=a, a0=a0, XZ=XZ, R=R, tr=tr, lens=lens(tr, a, W / 2, XZ, R, H))

if __name__ == '__main__' and sys.argv[1] == '--test':
    for c in sys.argv[2:] or ['rigid', 'speed', 'sway', 'slide']:
        F = turn.fake(c, N=145)[:144]; n = np.arange(144); true = 360 * n / 144 + (6 * np.sin(np.radians(5 * n)) if c == 'speed' else 0); o = video(F, {0: 0.}); q = video(F, {0: 0., 108: true[108]}, tr=o['tr']); e = lambda z: round(float(np.abs(z - true).max()), 2)
        print(c, 'points', len(o['tr']), '| front anchor only: initial error', e(o['a0']), '→ solved error', e(o['a']), '| front and right anchors:', e(q['a0']), '→', e(q['a']), '| median error', round(float(np.median(o['R']) * 1024 / F.shape[2]), 2), '|', {k: round(v, 6) for k, v in o['lens'].items()}, flush=True)
