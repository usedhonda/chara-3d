"""目と眉の奥行きを動画から読む。使い方: depth.py 作業フォルダー → depth.json（build.py が読む）と depth.jpg
正面の絵で決めた目のふちと眉の点を、±62度まで1コマずつ追いかけ、回る点の式 x = p cos a + q sin a に合わせる。q が奥行き。
決め打ちの奥行きだと、横を向くほど黒目が耳の側へ流れ、奥の目が髪にかくれる"""
from common import *
from hull import frames
LIM = 62.
def follow(g, a, P, step):
    """点 P を step の向きへ追う。行って戻って 1.5 画素よりずれた点は、そこで見失ったことにする"""
    lk = dict(winSize=(13, 13), maxLevel=2, criteria=(3, 40, .005)); p = np.float32(P)[:, None]; O = {0: p[:, 0].copy()}; k = 0; n = len(g)
    while len(O) < n // 2 and abs(a[(k + step) % n]) <= LIM:
        m = (k + step) % n; q, s, _ = cv2.calcOpticalFlowPyrLK(g[k], g[m], p, None, **lk); b, _, _ = cv2.calcOpticalFlowPyrLK(g[m], g[k], q, None, **lk)
        q = np.where((s[..., None] > 0) & (np.linalg.norm(b - p, axis=2, keepdims=True) < 1.5), q, np.nan).astype('float32'); O[m] = q[:, 0].copy(); p = np.nan_to_num(q, nan=-99); k = m
    return O
def read(P, g, a, k):
    """点ごとの [横, 奥行き, 合わせた線からのずれ, 追えた角度の幅]"""
    T = {**follow(g, a, P * k, 1), **follow(g, a, P * k, -1)}; K = sorted(T); A = np.radians(a[K]); R = []
    for j in range(len(P)):
        x = np.array([T[i][j, 0] / k for i in K]) - CX; m = np.isfinite(x)
        if m.sum() < 20: R.append((np.nan,) * 4); continue
        M = np.c_[np.cos(A[m]), np.sin(A[m])]; y = x[m]; c = np.linalg.lstsq(M, y, rcond=None)[0]
        for _ in range(3): w = abs(M @ c - y); q = w < max(2, 2 * np.median(w)); c = np.linalg.lstsq(M[q], y[q], rcond=None)[0]
        R.append((*c, float(np.median(abs(M @ c - y))), float(np.degrees(np.ptp(A[m][q])))))
    return np.array(R)
def iris(e, C, F, a, k, z0):
    """黒目の奥行き。黒目は回るほど細く描かれ、点では追いきれない。左右のふちの真ん中を角度ごとに読み、式に戻す"""
    ex, ey, rx, ry = C['eye'][e]['iris']; X = ex - CX; sg = 1 if e == 'L' else -1; L = cv2.cvtColor(cv2.resize(F[0], (1440, 1440), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(float); yy, xx = np.mgrid[:1440, :1440]; r = np.hypot((xx - ex) / rx, (yy - ey) / ry); m = polymask(C['eye'][e]['ring'], 1440, 1440) > .9; hi, lo = np.median(L[m & (r > 1.15)]), np.median(L[m & (r < .8)]); Z = []
    if hi - lo < 25: return np.array([])   # 白目と黒目の明るさの差が小さい目は、読まない
    for i in np.flatnonzero((a * sg > 35) & (a * sg < 82)):
        q = np.radians(a[i]); c = X * np.cos(q) + z0 * np.sin(q) + CX; x0, x1 = int((c - 1.4 * rx) * k), int((c + 1.4 * rx) * k); g = gb(F[i][int((ey - .5 * ry) * k):int((ey + .6 * ry) * k), max(x0, 0):x1].astype('float32') @ LUM, 1.); n = np.median(g, 0) < (hi + lo) / 2; b = np.flatnonzero(np.diff(np.r_[0, n.astype(int), 0])).reshape(-1, 2); b = b[(b[:, 1] - b[:, 0]) / k > .25 * rx]
        if len(b): p = min(b, key=lambda v: abs(v.mean() - len(n) / 2)); Z.append((((p.mean() - .5) + max(x0, 0)) / k - CX - X * np.cos(q)) / np.sin(q))
    return np.array(Z)
if __name__ == '__main__':
    W = sys.argv[1]; H = load(W); C = curves(W); u = C['unit']; F, _, a = frames(H); a = (np.asarray(a) + 180) % 360 - 180; g = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in F]; k = len(F[0]) / 1440.; out = []; I = cv2.resize(F[0], (1440, 1440)); bad = 0; tot = 0; gap = []
    for name in ('eye', 'brow'):
        for e in 'LR':
            r = np.array(C[name][e]['ring'] if name == 'eye' else C[name][e], float); P = r[::max(1, len(r) // 20)]; R = read(P, g, a, k); ok = np.isfinite(R[:, 1]) & (R[:, 2] < 4) & (R[:, 3] > 45); x = P[:, 0] - CX
            for _ in range(3):   # となりの点の並び（横へのゆるい曲線）から外れた点は、髪やまつ毛を追ってしまった点
                if ok.sum() < 5: break
                c = np.polyfit(x[ok], R[ok, 1], 2); d = abs(np.polyval(c, x) - R[:, 1]); ok &= d < max(10 * u, 2.5 * np.median(d[ok]))
            tot += len(P); bad += int((~ok).sum()); print(name, e, 'used', int(ok.sum()), 'of', len(P), 'depth', R[ok, 1].round()[[0, -1]] if ok.any() else None, 'inner to outer', np.round(np.polyval(np.polyfit(x[ok], R[ok, 1], 1), [x[abs(x).argmin()], x[abs(x).argmax()]])) if ok.sum() > 4 else None)
            for p, q, o in zip(P, R, ok): cv2.circle(I, tuple(np.rint(p).astype(int)), 4, (0, 160, 0) if o else (0, 0, 255), -1); out += [[name, float(p[0] - CX), float(p[1]), float(q[1])]] if o else []
            if name == 'eye' and ok.sum() > 4:
                M = lambda q: np.c_[np.ones(len(q)), q[:, 0] - CX, (q[:, 0] - CX) ** 2, q[:, 1]]; c = np.linalg.lstsq(M(P[ok]), R[ok, 1], rcond=None)[0]; q = np.concatenate([r.mean(0) + (P - r.mean(0)) * v for v in (.7, .4, .1)]); out += [[name, float(v[0] - CX), float(v[1]), float(w)] for v, w in zip(q, M(q) @ c)]   # 目の内側は、ふちの読みから割り出す。点がないと真ん中の面がくぼみ、黒目が奥へ下がる
                X = C['eye'][e]['iris'][0] - CX; z0 = float(np.polyval(np.polyfit(x[ok], R[ok, 1], 1), X)); Z = iris(e, C, F, a, k, z0); gap += [np.median(Z) - 4 * u - z0] if len(Z) > 15 else []; print('iris', e, 'frames', len(Z), 'eyelid', round(z0), 'iris', np.percentile(Z, [20, 50, 80]).round() if len(Z) else None)
    d = float(np.clip(np.mean(gap), -25 * u, 0)) if len(gap) == 2 else 0.; print('eyes moved forward', round(-d, 1)); out = [[round(x, 1), round(y, 1), round(z + d * (n == 'eye'), 1)] for n, x, y, z in out]   # 目をまるごと、黒目が合う所まで前へ
    y0 = int(min(C['brow'][e][i][1] for e in 'LR' for i in range(len(C['brow'][e])))) - 60; y1 = int(max(max(np.array(C['eye'][e]['ring'])[:, 1]) for e in 'LR')) + 60; cv2.imwrite(W + '/depth.jpg', I[y0:y1, 400:1040]); json.dump(out, open(W + '/depth.json', 'w')); print('points', len(out), 'dropped', bad)
    if bad > tot * .4: print('WARNING: more than 40% of the points were lost. Open depth.jpg: red points are the lost ones')
