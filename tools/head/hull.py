"""髪と頭の外形を、一周動画から読む。使い方: hull.py 作業フォルダー [毛先の下の高さ（絵の画素。省略すると自動）]
1) 全コマの輪郭で外形を削り出す  2) まわりの角度×高さごとに、となりのコマとの視差で本当の奥行きを読む（横の髪束は外形より内がわにあるため）
できる物: hull.npz（O 軸, th 角度, R 半径, G 位置, rows 行の高さ）、frames.npz（そろえたコマ）、hull.jpg"""
import sys; from common import *; import turn, vol, numba as nb

def frames(H):
    W = H['W']; f = W + '/frames.npz'
    if os.path.exists(f): z = np.load(f); return z['F'], z['M'], z['a']
    d = np.load(H['face'] + '/face.npz'); r = np.load(H['face'] + '/read2.npz'); F, _ = turn.read(H['video']); F = F[:len(r['a'])]; N = len(F); a, t = backside(d, r, F)
    n = F.shape[2]; F = np.stack([cv2.warpAffine(x, np.float32([[1, 0, -q], [0, 1, 0]]), (n, n), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE) for x, q in zip(F, t)]); M = turn.masks(F)
    # 動画の色を、選ばれた絵の色にそろえる（色ごとの倍率と足し算）
    A = cv2.resize(cv2.imread(W + '/art.png'), (n, n), interpolation=cv2.INTER_AREA); k = M[0] & (np.abs(gb(A, 1) - gb(F[0], 1)).max(2) < 40); G = np.empty_like(F)
    for c in range(3): x, y = gb(F[0], 1)[..., c][k], gb(A, 1)[..., c][k]; g, o = np.polyfit(x, y, 1); print('color match', 'BGR'[c], round(g, 3), round(o, 1)); G[..., c] = cv2.LUT(F[..., c].reshape(-1, n), (np.arange(256) * g + o).clip(0, 255).astype('uint8')).reshape(F.shape[:3])
    F = G; np.savez(f, F=F, M=M, a=a); return F, M, a

def backside(d, r, F):
    """顔が見えない後ろ半分の角度とhorizontal offset。角度は前からなめらかにつなぎ、horizontal offsetは、真逆の向きのコマの輪郭が鏡写しになることから出す"""
    from scipy.ndimage import gaussian_filter1d as gf
    N = len(F); f = d['f']; k = np.where(f < 0, f + 360, f); k[:3] = f[:3]; a = np.unwrap(np.radians(r['a'])) * 180 / np.pi; a -= a[0]; a *= 360 / (a[-1] + a[-1] - a[-2]); lim = 88; q = np.where((k <= lim) | (k >= 360 - lim), k, np.nan); ok = np.isfinite(q); i0 = np.flatnonzero(ok[:N//2])[-1]; i1 = N//2 + np.flatnonzero(ok[N//2:])[0]; ix = np.arange(N); g = q.copy(); m = (ix > i0) & (ix < i1); u = (a - a[i0]) / (a[i1] - a[i0]); g[m] = (a + (q[i0] - a[i0]) * (1 - u) + (q[i1] - a[i1]) * u)[m]; g = gf(np.r_[g - 360, g, g + 360], 3)[N:2*N]; g[0] = 0
    M = turn.masks(F); n = F.shape[2]; rows = np.arange(int(.09 * n), int(.34 * n), 6); mid = np.full((N, len(rows)), np.nan); K = np.ones((15, 15), 'uint8')
    for i in range(N):
        s = cv2.morphologyEx(M[i].astype('uint8'), cv2.MORPH_OPEN, K)
        for j, y in enumerate(rows):
            x = np.flatnonzero(s[y]); mid[i, j] = (x[0] + x[-1]) / 2 - n / 2 if len(x) else np.nan
    mid = mid[:, np.isfinite(mid).all(0)]; G3 = np.r_[g - 360, g, g + 360]; at = lambda v, x: np.interp(x, G3, np.r_[v, v, v]); mm = gf(mid, 2, axis=0, mode='wrap'); S = np.median(np.stack([mm[:, j] + at(mm[:, j], (g + 180) % 360) for j in range(mm.shape[1])], 1), 1); ft = d['t']; A = (g + 180) % 360 - 180; w = np.clip((np.abs(A) - 84) / 12, 0, 1); t = np.where(np.abs(A) < 96, ft, 0) * (1 - w) + (S - at(ft, (g + 180) % 360)) * w; return g, gf(t, 3, mode='wrap')

@nb.njit(cache=True, parallel=True, fastmath=True)
def sweep(I, ca, sa, idx, off, th, ys, Rmax, Rmin, nr, step, Ox, Oz, cx):
    """角度 th・高さ ys の点の半径を nr 通り試し、前後のコマの色のばらつき（小さいほど合う）を返す。I: コマ×高さ×横×特徴"""
    nt, ny, m, C = len(th), len(ys), idx.shape[1], I.shape[3]; o = np.full((ny, nt, nr), 1e3, np.float32)
    for j in nb.prange(nt):
        s, c = np.sin(th[j]), -np.cos(th[j]); v = np.zeros((m, C), np.float32)
        for i in range(ny):
            for r in range(nr):
                q = Rmax[i, j] - r * step
                if q < Rmin[i, j]: break
                X, Z = Ox + q * s, Oz + q * c; good = True
                for k in range(m):
                    f = idx[j, k]; u = cx + X * ca[f] + Z * sa[f]; a = int(u); t = u - a
                    if a < 0 or a + 1 >= I.shape[2]: good = False; break
                    for e in range(C): v[k, e] = I[f, ys[i], a, e] * (1 - t) + I[f, ys[i], a + 1, e] * t
                if not good: continue
                t0 = 0.
                for e in range(C):
                    b = v[m // 2, e]
                    for k in range(m): d = abs(v[k, e] - b); t0 += min(d, 40.)
                o[i, j, r] = t0 / (m * C)
    return o

def main(W, tip=None):
    H = load(W); F, M, a = frames(H); N, n = len(F), F.shape[2]; s = H['scale']; C = curves(W); L = np.load(W + '/layers.npz'); hair = L['hair']; cfg = H.get('hull', {})
    # 毛先: 正面の絵の髪のかたまりの、いちばん下
    big_ = biggest(cv2.morphologyEx(hair.astype('uint8'), cv2.MORPH_OPEN, el(int(9 * C['unit']) | 1))); r = np.flatnonzero(big_.sum(1) > 12); tip = float(tip or cfg.get('tip') or r[-1]); top = float(np.flatnonzero(M[0].any(1))[0] * s); H['tip'] = tip; print('top and bottom of hair (image pixels)', top, tip); h_ = 4.; nth = 360
    Mo = np.stack([cv2.morphologyEx(m.astype('uint8'), cv2.MORPH_OPEN, el(9)) > 0 for m in M]); step = 4; k = np.arange(0, N, 3); D = np.stack([vol.signed(Mo[i]) for i in k])[:, ::2]; q = int(n / 2 // step); X = np.arange(-q, q + 1.) * step; ra = np.radians(a[k]); V = vol._carve(np.ascontiguousarray(D), np.cos(ra), np.sin(ra), n / 2, X, X, 1., 3); V = vol.Vol(np.maximum(V, -20), X[0], 0, X[0], step); V.h = step
    # 高さは2画素おき（_carve は D の行ごと）。補間しやすいよう行の間隔を合わせる
    def at(P): p = P.copy(); p[..., 1] = p[..., 1] * step / 2; return V.at(p)
    yc = (top / s) * .55 + (C['fx'] * 0 + H['marks']['irisL'][1] / s) * .45; Yy = np.arange(top / s, tip / s, 2.); area = [(V.V[min(int(y / 2), V.V.shape[0] - 1)] > 0) for y in Yy]; j = int(np.abs(Yy - yc).argmin()); z, x = np.nonzero(area[j]); O = np.array([x.mean() * step + X[0], yc, z.mean() * step + X[0]]); th = np.radians(np.arange(nth) * 360 / nth - 180); hd = np.stack([np.sin(th), 0 * th, -np.cos(th)], -1); ncap = 40; ph = np.radians(np.linspace(90, 0, ncap)); Dc = np.cos(ph)[:, None, None] * hd + np.sin(ph)[:, None, None] * np.array([0, -1., 0]); rows = np.arange(yc + h_ / 2, tip / s + 1, h_ / 2); Dr = np.broadcast_to(hd, (len(rows), nth, 3)); Or = np.broadcast_to(O, Dr.shape).copy(); Or[..., 1] = rows[:, None]
    def hit(Ob, Db):
        t = np.arange(n * .55, 0, -1.); out = np.full(Ob.shape[:-1], np.nan)
        for i in range(len(Ob)):
            v = at(Ob[i][:, None] + Db[i][:, None] * t[None, :, None]); g = np.argmax(v > 0, 1); ok = (v > 0).any(1); g0 = np.maximum(g - 1, 0); b = np.arange(len(v)); v1, v0 = v[b, g], v[b, g0]; f = np.where(v1 - v0 > 1e-6, -v0 / np.maximum(v1 - v0, 1e-6), 0).clip(0, 1); out[i] = np.where(ok, t[g0] - f, np.nan)
        return out
    R = np.concatenate([hit(np.broadcast_to(O, Dc.shape).copy(), Dc), hit(Or, Dr)])
    for i in range(1, len(R)): R[i] = np.where(np.isfinite(R[i]), R[i], R[i-1])
    R[0] = np.nanmean(R[0]); p = np.concatenate([R[:, -12:], R, R[:, :12]], 1).astype('float32'); Rh = cv2.GaussianBlur(cv2.medianBlur(p, 5), (0, 0), 1.6)[:, 12:-12].astype(float)
    # 視差: 正面から±110度の、目の少し上から毛先まで
    ns = np.interp(rows, [yc, H['marks']['irisL'][1] / s], [0, 1]); Rs = Rh[ncap:]; I = np.stack([np.dstack([cv2.GaussianBlur(x, (0, 0), .8).astype('float32'), ]) for x in F]); g = np.stack([cv2.GaussianBlur(x, (0, 0), 6).astype('float32') for x in F]); G_ = np.clip((I - g) * 2, -60, 60); I = np.concatenate([I * .5, G_], -1)
    dt = np.array([-14., -9, -5, 0, 5, 9, 14]); idx = np.stack([[int(np.abs((a - np.degrees(t) - q + 180) % 360 - 180).argmin()) for q in dt] for t in th]); r_ = np.radians(a); ys = np.clip(np.rint(rows).astype(int), 0, n - 1); nr = 70; E = sweep(I, np.cos(r_), np.sin(r_), idx, 0, th, ys, Rs, Rs - 90 * n / 720, nr, 1.4 * n / 720, O[0], O[2], n / 2)
    E = np.minimum(E, 40.); B = np.stack([cv2.blur(np.concatenate([E[:, -8:, i], E[:, :, i], E[:, :8, i]], 1), (7, 9))[:, 8:-8] for i in range(nr)], -1); pen = np.arange(nr) * .012; B = B + pen
    # なめらかさを入れて選ぶ（上下左右4方向の動的計画法の和）
    S = np.zeros_like(B)
    for ax, rev in ((0, 0), (0, 1), (1, 0), (1, 1)): S += dp(np.ascontiguousarray(np.moveaxis(B, ax, 0)[::-1] if rev else np.moveaxis(B, ax, 0)), .35, 3.0)[::-1 if rev else 1].transpose((0, 1, 2) if ax == 0 else (1, 0, 2))
    r = S.argmin(-1).astype('float32') * 1.4 * n / 720; r = cv2.medianBlur(np.concatenate([r[:, -8:], r, r[:, :8]], 1), 5)[:, 8:-8]; deg = np.abs(np.degrees(th)); zone = 1 - SM((deg - 95) / 25.); r = r * zone[None] * SM((rows - yc - 8) / 30.)[:, None]
    np.savez_compressed(W + '/hull.npz', O=O, th=th, Rh=Rh, depth=r, rows=rows, ncap=ncap, Dc=Dc, tip=tip, top=top, a=a, n=n); v = np.hstack([cv2.applyColorMap((np.clip(r / 90, 0, 1) * 255).astype('uint8'), cv2.COLORMAP_TURBO)]); cv2.imwrite(W + '/hull.jpg', cv2.resize(v, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)); print('silhouette center', O.round(1), 'radii front, back, left, right', Rs[len(Rs)//3, [180, 0, 270, 90]].round(1), 'maximum rearward adjustment', r.max().round(1))
@nb.njit(cache=True, parallel=True)
def dp(C, p1, p2):
    n, m, K = C.shape; L = np.empty_like(C); L[0] = C[0]
    for j in nb.prange(m):
        for i in range(1, n):
            mn = L[i-1, j].min()
            for k in range(K):
                b = L[i-1, j, k]
                if k > 0: b = min(b, L[i-1, j, k-1] + p1)
                if k < K-1: b = min(b, L[i-1, j, k+1] + p1)
                L[i, j, k] = C[i, j, k] + min(b, mn + p2) - mn
    return L
if __name__ == '__main__': main(sys.argv[1], *(float(x) for x in sys.argv[2:3]))
