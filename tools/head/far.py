"""奥の輪郭（ほお〜あご先）を、動画の全コマに合わせる。使い方: far.py 作業フォルダー（jaw.py のあと、build.py の前）
ななめから見た奥のふちは、ほおの面そのものが外形になった線。コマごとに肌のふちを読み、面の外形との差が消えるよう、面の半径を（角度×高さ）のなめらかなずれで直す。
できる物: far.npz（ph, y, D = 半径の足し算）、far.jpg（赤 = 動画のふち、緑 = 直した面の外形。緑が波打っていたら合っていない）"""
import sys; from common import *; from hull import frames; import build as B
from scipy.sparse import csr_matrix, diags, kron, identity, vstack
from scipy.sparse.linalg import spsolve
PH, YG = np.arange(-96., 96.1, 3.), np.arange(640., 1000., 6.)

def surf(W):
    h = B.Head(W); h.back = h.skull(np.load(W + '/hair.npz')); h.edge = h.H.get('jaw_corner', True) is not False; h.jang = h.corner() if h.edge else None; return h, h.skin(h.back, 420 * h.u)

def rim(V, T, ph, t, ys, full=False):
    """面の、奥の側の外形: 高さごとの [横, そこの角度]"""
    q = np.radians(t); x = (V[:, 0] * np.cos(q) + V[:, 2] * np.sin(q)) * np.sign(t); E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0); a, b = E.T; ya, yb = V[a, 1], V[b, 1]; o = np.full((len(ys), 5 if full else 2), np.nan)
    for i, y in enumerate(ys):
        k = np.flatnonzero(((ya - y) * (yb - y) <= 0) & (np.abs(ya - yb) > 1e-6))
        if len(k): w = (y - ya[k]) / (yb[k] - ya[k]); X = x[a[k]] * (1 - w) + x[b[k]] * w; j = X.argmin(); q_ = [X[j], ph[a[k[j]]] * (1 - w[j]) + ph[b[k[j]]] * w[j]]; o[i] = q_ + [a[k[j]], b[k[j]], w[j]] if full else q_
    return o

def edge(I, t, m, ys, s, c0, thr, xin):
    """コマの肌のふち: 面の外形の少し内がわ（xin）から外へたどり、暗くなった所"""
    G = gb(I, .6) @ LUM; o = np.full(len(ys), np.nan)
    for j, y in enumerate(ys):
        if not np.isfinite(m[j]): continue
        u = np.arange(m[j] / s + c0 + xin[j], m[j] / s + c0 - 20, -.25); v = cv2.remap(G, u[None].astype('float32'), np.full((1, len(u)), y / s, 'float32'), 1)[0]; k = 1 + np.flatnonzero((v[1:] < thr) & (v[:-1] >= thr)); k = k[k > 3]   # 鼻や口の線も暗いので、いちばん近いふちを選ぶ
        if len(k): q = k[np.abs(u[k] - m[j] / s - c0).argmin()]; o[j] = (u[q] + .25 * (thr - v[q]) / max(v[q - 1] - v[q], 1e-3) - c0) * s
    f = np.isfinite(o); g = cv2.medianBlur(np.where(f, o, 0).astype('float32')[None], 5)[0]; return np.where(f & (np.abs(o - g) < 4 * s), o, np.nan)

def main(W, n=4):
    H = load(W); s = H['scale']; F, M, a = frames(H); a = (np.asarray(a, float) + 180) % 360 - 180; L = np.load(W + '/layers.npz'); hi, lo = L['skincol'] @ LUM, L['haircol'] @ LUM; thr = .5 * (hi + lo); c0 = (F.shape[2] - 1) / 2; out = W + '/far.npz'
    if os.path.exists(out): os.remove(out)
    if surf(W)[0].jcurve is None: print('NOT JUDGED: far edge of the face not fitted, because jaw.py found no jaw line. The head still builds, with a plain jaw. For a likeness, write "jaw_line" in head.json (stage 4) and run again'); return   # この段の補正は、あごの線と組で使う
    D = np.zeros((len(YG), len(PH)), float); I = np.flatnonzero((np.abs(a) >= 12) & (np.abs(a) <= 62)); ny, nx = D.shape; d2 = lambda k: diags([1, -2, 1], [0, 1, 2], shape=(k - 2, k)); Rg = vstack([kron(identity(ny), d2(nx)) * 3., kron(d2(ny), identity(nx)) * 3.]); pin = diags(np.where((np.abs(np.tile(PH, ny)) > 92) | (np.repeat(YG, nx) < 690), 30., .15))
    for it in range(n + 1):
        h, sk = surf(W); V, T, ph = sk['V'], sk['T'], sk['ph']; u = h.u; ys = np.arange(700 * 1., h.chin - 2, 4.); r, c, w, e, keep = [], [], [], [], {}; bot = float(np.array(h.C['jaw'])[:, 1].max())
        for i in I:
            t = a[i]; m = rim(V, T, ph, t, ys); J = F[i] if t > 0 else F[i][:, ::-1]; v = edge(J, t, m[:, 0], ys, s, c0, thr, np.where(ys > bot - 40, 30, 9)); keep[i] = v, m[:, 0]; d = m[:, 0] - v; k = np.isfinite(d) & (np.abs(d) < 17) & (ys < bot - 6) & (np.abs(m[:, 1]) < 93); sn = np.abs(np.sin(np.radians(m[:, 1] - t)))
            for j in np.flatnonzero(k):
                p, q = (m[j, 1] - PH[0]) / 3., (ys[j] - YG[0]) / 6.; p0, q0 = int(min(p, nx - 2)), int(min(q, ny - 2)); fp, fq = p - p0, q - q0; b = len(e); r += [b] * 4; c += [q0 * nx + p0, q0 * nx + p0 + 1, q0 * nx + nx + p0, q0 * nx + nx + p0 + 1]; w += [(1 - fp) * (1 - fq) * sn[j], fp * (1 - fq) * sn[j], (1 - fp) * fq * sn[j], fp * fq * sn[j]]; e.append(d[j])
        e = np.array(e); print('pass', it, 'readings', len(e), 'gap median', round(float(np.median(np.abs(e))), 2), '90%', round(float(np.percentile(np.abs(e), 90)), 2), 'max', round(float(np.abs(e).max()), 1), flush=True)
        if it == n: break
        A = csr_matrix((w, (r, c)), shape=(len(e), D.size)); y0 = e + A @ D.ravel(); x = D.ravel()
        for _ in range(6): g = np.abs(A @ x - y0); g = diags(1 / np.maximum(g, 1.)); x = spsolve((A.T @ g @ A + Rg.T @ Rg * 1.4 + pin.T @ pin * .02).tocsc(), A.T @ g @ y0)
        D = x.reshape(D.shape); np.savez(out, ph=PH, y=YG, D=D)
    # 2段目: あご先のまわりは、網の点を前後にだけ動かして合わせる（向き×高さの表では、あごの真下が粗すぎる）
    V, T, ph, y = sk['V'].copy(), sk['T'], sk['ph'], sk['y']; n = len(V) - 31; ed = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0); ed = ed[(ed < n).all(1)]; ln = np.linalg.norm(V[ed[:, 0]] - V[ed[:, 1]], axis=1) + .5; w = 1 / ln; Wm = csr_matrix((np.r_[w, w], (np.r_[ed[:, 0], ed[:, 1]], np.r_[ed[:, 1], ed[:, 0]])), shape=(n, n)); dg = np.asarray(Wm.sum(1)).ravel(); Lp = diags(1 / np.maximum(dg, 1e-9)) @ Wm - identity(n); fr = SM((V[:n, 1] - bot + 150) / 70.) * (1 - SM((np.abs(ph[:n]) - 92) / 16.)); pin = diags(np.where(fr > 0, .04 + 4 * (1 - fr), 60.)); jr = h.jrow; cs = np.r_[0, np.cumsum(np.linalg.norm(np.diff(V[jr], axis=0), axis=1))]; Ks = csr_matrix(d2(len(jr))) ; Jm = csr_matrix((np.ones(len(jr)), (np.arange(len(jr)), jr)), shape=(len(jr), n)); Kj = diags(1 + 5 * np.exp(-((cs[1:-1] - cs[int(V[jr, 1].argmax())]) / (34 * u)) ** 2)) @ Ks @ Jm;   # 先では特になめらかに（奥行きが折れると、ななめで先がとがる）
    Nj = Jm.T @ diags(H.get('jaw_keep', 40.) * (1 - np.exp(-((cs - cs[int(V[jr, 1].argmax())]) / (45 * u)) ** 2))) @ Jm;   # 手前から見たあごの線（jaw.py のなぞり）からも離れすぎない
    qj, yj = h.jpar; oj = np.argsort(qj); Tu = T[(y[T] <= np.interp(ph[T], qj[oj], yj[oj]) + .6 * u).all(1)]   # 外形は、あごの線から上の面だけで読む（裏の面は build.py が線より内に収める）
    z0 = V[:n, 2].copy(); dz = np.zeros(n); yt = np.arange(bot - 130, bot - 2.5, 2.5)
    for it in range(5):
        V[:n, 2] = z0 + dz; r, c, w, e = [], [], [], []
        for i in I:
            t = a[i]; m = rim(V, Tu, ph, t, yt, True); J = F[i] if t > 0 else F[i][:, ::-1]; v = edge(J, t, m[:, 0], yt, s, c0, thr, np.full(len(yt), 14)); sl = 1 / np.hypot(1, np.gradient(cv2.GaussianBlur(np.nan_to_num(m[:, 0]).astype('float32')[None], (0, 0), 2)[0], yt)); sn = abs(np.sin(np.radians(t)))
            for j in np.flatnonzero(np.isfinite(v) & (np.abs(m[:, 0] - v) * sl < 9) & (m[:, 2] < n) & (m[:, 3] < n)): b = len(e); r += [b, b]; c += [int(m[j, 2]), int(m[j, 3])]; w += [(1 - m[j, 4]) * sn * sl[j], m[j, 4] * sn * sl[j]]; e.append((v[j] - m[j, 0]) * sl[j])
        e = np.array(e); print('tip', it, 'readings', len(e), 'gap median', round(float(np.median(np.abs(e))), 2), '90%', round(float(np.percentile(np.abs(e), 90)), 2), flush=True)
        if it == 4: break
        A = csr_matrix((w, (r, c)), shape=(len(e), n)); y0 = e + A @ dz; x = dz
        for _ in range(5): g = np.abs(A @ x - y0); g = diags(1 / np.maximum(g, .5)); x = spsolve((A.T @ g @ A + Lp.T @ Lp * 40. + Kj.T @ Kj * 2500. + Nj + pin.T @ pin * .02).tocsc(), A.T @ g @ y0 - Kj.T @ (Kj @ z0) * 2500.)
        dz = dz + (x - dz) * .8
    np.savez(out, ph=PH, y=YG, D=D, dz=dz, vph=ph[:n], vy=y[:n])
    V[:n, 2] = z0 + dz; ys = np.arange(700., h.chin - 2, 4.); r = []
    for t in (20, 30, 40, 50, 60, -20, -30, -40, -50, -60):
        i = min(keep, key=lambda k: abs(a[k] - t)); v, m = keep[i][0], rim(V, T, ph, a[i], ys)[:, 0]; J = F[i] if t > 0 else F[i][:, ::-1]; k = 4; x0 = int(np.nanmin(m) / s + c0 - 15); f = cv2.resize(J[345:500, x0:x0 + 130], None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)
        for q, cc in ((v, (0, 0, 255)), (m, (0, 200, 0))): g = np.isfinite(q); cv2.polylines(f, [np.rint(np.c_[(q[g] / s + c0 - x0 + .5) * k, (ys[g] / s - 345 + .5) * k]).astype(int)], False, cc, 1, 16)
        cv2.putText(f, str(t), (300, 40), 0, 1.2, (255, 0, 0), 2); r.append(f)
    cv2.imwrite(W + '/far.jpg', np.vstack([np.hstack(r[:5]), np.hstack(r[5:])]))
if __name__ == '__main__': main(sys.argv[1])
