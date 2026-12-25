"""頭を部品に組み立てる。使い方: build.py 作業フォルダー [出力.pkl]
先に prep → trace → paint → hull → hair を動かしておく。部品: 顔（目の穴と口の切れ目のある網。頭の横と後ろまで一続き）、白目、iris、まつ毛、鼻の線、口の中、髪の表と裏、外の線。
表情は頂点のずれ。長さは「両目の間隔が289画素の顔」を1とした倍率 u と、目・口の実際の幅で割った数で決めるので、別の顔にもそのまま使える。
座標は正面の絵の画素（X = x-720 右が＋、Y 下が＋、Z 奥が＋）"""
import sys, pickle; from common import *
from hull import frames
from mouth import MOUTH
from scipy.spatial import Delaunay, cKDTree
WU = pc([0, 2, 8, 16, 26, 40], [1, .95, .42, .30, .12, 0]); WW = pc([0, 3, 12, 26], [1, 1, .55, 0]); WL = pc([0, 2.6, 6, 12, 24], [1, 1, .7, .35, 0]); WJ = pc([0, 3, 10, 24, 48, 70], [1, 1, .75, .4, .12, 0])
A_ = pc([0, 14, 34, 60], [1, 1, .35, 0]); B_ = pc([0, 14, 34, 60, 95, 140], [0, .05, .42, .40, .34, .2]); U_ = pc([0, 8, 20, 32], [1, .9, .3, 0])
CLOSE = (1., 1., 'yb', 0., WJ); SMILE = (1., 1., 'yj', 0., WJ); both = lambda q: dict(L=q, R=q)
# 表情の型。e = まぶた（上のふち・下のふちが閉じた線へ動く割合、どの線へ、見開き）、b = まゆ（内がわ・外がわの上下、＋が下）、m = 口
FORM = dict(
    blink=dict(e=both(CLOSE)), closeLeft=dict(e=dict(L=CLOSE)), closeRight=dict(e=dict(R=CLOSE)),
    blinkLeft=dict(e=dict(L=SMILE), b1=dict(L=(5, 7), R=(-8, -5)), m=dict(lip='w5m', k=.8)), blinkRight=dict(e=dict(R=SMILE), b1=dict(R=(5, 7), L=(-8, -5)), m=dict(lip='w5', k=.8)),
    aa=dict(m=dict(lip='aa')), ih=dict(m=dict(lip='ih')), ou=dict(m=dict(lip='ou', out=5.)), ee=dict(m=dict(lip='ee')), oh=dict(m=dict(lip='oh', out=3.)),
    happy=dict(e=both((.10, 1.7, 'yc')), b=(-6, -4), m=dict(lip='smile')), laugh=dict(e=both((.14, 1.9, 'yc')), b=(-8, -6), m=dict(lip='laugh')), joy=dict(e=both(SMILE), b=(-7, -3), m=dict(lip='joy')),
    relaxed=dict(e=both((.34, .34, 'yc')), b=(-6, 4), m=dict(smile=4.5, sx=1.5)), angry=dict(e=both(((.42, .03), .20, 'yc')), b=(13, -7, -5), m=dict(cy=12., sw=.86)), sad=dict(e=both(((.02, .44), .0, 'yc')), b=(-13, 8, -3), m=dict(cy=12., sw=.82)),
    surprised=dict(e=both((0., 0., 'yc', 5.)), b=(-13, -12), m=dict(sw=.52, drop=26, lift=6., cy=10.)),
    Fcl_BRW_Joy=dict(b=(-9, -6)), Fcl_BRW_Surprised=dict(b=(-17, -15)), Fcl_MTH_Up=dict(m=dict(smile=8., sx=2.)))
LOOK = dict(lookLeft=(1, 0), lookRight=(-1, 0), lookUp=(0, -1), lookDown=(0, 1))

class Head:
    def __init__(s, W):
        s.H = H = load(W); s.C = C = curves(W); s.W = W; s.u = C['unit']; s.Q = 1.42 * s.u; s.fx = C['fx'] - CX; L = C['lip']; s.lmx, s.lhw = L['mid'] - CX, L['half']; s.lx = np.array(L['x']) - CX; s.ly = np.array(L['y'], float); s.lip = lambda x: np.interp(x, s.lx, s.ly); s.qm = s.lhw / 54.5; s.lay = np.load(W + '/layers.npz')
        k = H['scale']; d = np.load(H['face'] + '/face.npz'); P = d['P'] * k; s.Y = Y = d['Y'] * k; s.ph = d['ph'].astype(float); M = H['marks']; s.chin = float(M['chin_y']); m = len(s.ph) // 2; z = P[..., 2]; s.Xc = float(P[:, m, 0].mean()); c = np.cos(np.radians(s.ph)); j = np.argmin(np.abs(s.ph - 60)); r = (P[:, j, 0] - s.Xc) / np.sin(np.radians(s.ph[j])); s.Z0 = float(np.median(z[:, j] + r * c[j])); s.R = np.hypot(P[..., 0] - s.Xc, z - s.Z0)
        # おでこは、まゆの高さの面より前へ出さない（髪の厚みにつられた分を戻す）
        yb = min(np.array(C['brow'][e])[:, 1].min() for e in 'LR') + 8 * s.u; r0 = np.array([np.interp(yb, Y, s.R[:, q]) for q in range(s.R.shape[1])]); lim = r0[None] + 6 * s.u * SM((yb - Y) / (80 * s.u))[:, None]; s.R = np.where((Y < yb)[:, None], np.minimum(s.R, lim), s.R); s.roundnose(); s.fitjaw(); s.setS()
        for e in 'LR': setattr(s, 'E' + e, s.lids(e))
        s.dent()
    def roundnose(s):
        """鼻の先の丸み。動画から読んだ面は先が角ばりやすいので、先のまわりだけを小さくならす（記入: nose_round。0 = しない）"""
        k = s.H.get('nose_round', 1.); u = s.u
        if k <= 0: return
        m = np.abs(s.ph) < 30; y0 = float(s.H['marks'].get('nose_tip_y', s.H['marks']['nose_y'])); w = np.abs(s.Y - y0) < 70 * u; i = np.flatnonzero(w)[np.argmax((s.R * np.cos(np.radians(s.ph)))[w][:, m].max(1))]; dy, dp = np.median(np.diff(s.Y)), np.median(np.diff(s.ph)); B = cv2.GaussianBlur(s.R.astype('float32'), (0, 0), sigmaX=3.2 * k / dp, sigmaY=9. * u * k / dy, borderType=cv2.BORDER_REPLICATE).astype(float); q = np.exp(-(((s.Y[:, None] - s.Y[i]) / (26 * u)) ** 2 + (s.ph[None] / 13.) ** 2) ** 1.5); s.R = s.R * (1 - q) + B * q
    def fitjaw(s):
        """あごの先の丸みを、絵のあごの線に合わせる。下の行ほど幅が合わなくなるので、行ごとに横幅を絵へそろえる"""
        J = np.array(s.C['jaw']) - [CX, 0]; b = J[:, 1].argmax(); s.chin = min(s.chin, float(J[b, 1]) + 1.5); t = np.radians(s.ph); top = J[:, 1].min() + 4; Lx, Rx = J[J[:, 0] > J[b, 0]], J[J[:, 0] <= J[b, 0]]; f = lambda Q, y: float(np.interp(y, np.sort(Q[:, 1]), Q[np.argsort(Q[:, 1]), 0])); cx = J[b, 0]
        for i, y in enumerate(s.Y):
            if y < top: continue
            x, z = s.Xc + s.R[i] * np.sin(t), s.Z0 - s.R[i] * np.cos(t); e = min(y, s.chin - .5); mid = s.Xc + (cx - s.Xc) * SM((y - top) / (s.chin - top)); kl, kr = (f(Lx, e) - mid) / max(x.max() - mid, 1), (mid - f(Rx, e)) / max(mid - x.min(), 1); w = SM((y - top) / (30 * s.u)); k = 1 + (np.clip(np.where(x > mid, kl, kr), .12, 1.15) - 1) * w; x2 = mid + (x - mid) * k; kz = np.minimum(k, 1) ** .3; z2 = s.Z0 + (z - s.Z0) * np.where(np.abs(s.ph) < 90, kz, 1); a = np.degrees(np.unwrap(np.arctan2(x2 - s.Xc, s.Z0 - z2))); r = np.hypot(x2 - s.Xc, z2 - s.Z0); o = np.argsort(a); s.R[i] = np.interp(s.ph, a[o], r[o])
    def setS(s):
        t = np.radians(s.ph); X = s.Xc + s.R * np.sin(t); Z = s.Z0 - s.R * np.cos(t); s.x = np.arange(-340, 341.); s.y = np.arange(s.Y[0], s.Y[-1] + 1.); f = np.abs(s.ph) <= 88; M = np.stack([np.interp(s.x, X[i][f], Z[i][f]) for i in range(len(s.Y))]); M = np.stack([np.interp(s.y, s.Y, M[:, q]) for q in range(M.shape[1])], 1); s.S_ = cv2.GaussianBlur(M.astype('float32'), (0, 0), 1.2)
    def S(s, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        if not x.size: return np.zeros(x.shape)
        q = lambda v: np.pad(v.ravel(), (0, -v.size % 2048)).reshape(-1, 2048).astype('float32'); return cv2.remap(s.S_, q(x + 340), q(y - s.y[0]), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).ravel()[:x.size].reshape(x.shape).astype(float)
    def dent(s):
        """目頭を、瞳の内がわのはしと同じ奥行きまで引っこめ、目じりは奥へ回りこませる。真横から見た時に、瞳より前に白目が残るのを防ぐ。正面の見た目は変わらない"""
        u = s.u; X, Y = np.meshgrid(s.x, s.y); S0 = s.S_.copy(); D = np.zeros(X.shape); f = s.fx
        for e in 'LR':
            sg = 1 if e == 'L' else -1; c, _, (a, c2) = getattr(s, 'E' + e); ring = s.ring[e]; y0, y1 = ring[:, 1].min(), ring[:, 1].max(); q = (X - f) * sg; b = a + 30 * u; lim = s.S(np.full(X.shape, f + sg * b), Y); d = np.where(q < b, lim - S0, 0); corner = s.S(f + sg * a, s.y); d = np.where(q < a, (s.S(f + sg * np.full(len(s.y), b), s.y) - corner)[:, None] * SM((q - (a - 62 * u)) / (62. * u)), d); D = np.maximum(D, np.clip(d, 0, None) * SM((Y - y0 + 14 * u) / (40. * u)) * (1 - SM((Y - y1 - 8 * u) / (46. * u))) * (q > 0))
            D = D + 18 * u * SM((q - (c2 - 60 * u)) / (52. * u)) * (1 - SM((q - (c2 - 4 * u)) / (30. * u))) * SM((Y - y0 + 34 * u) / (50. * u)) * (1 - SM((Y - y1 + 8 * u) / (36. * u)))
        D = cv2.GaussianBlur(D.astype('float32'), (0, 0), 4. * u); s.S_ = S0 + D; y, ph = np.meshgrid(s.Y, s.ph, indexing='ij'); t = np.radians(ph); r = s.R.copy(); o = lambda A, x: cv2.remap(A.astype('float32'), (x + 340).astype('float32'), (y - s.y[0]).astype('float32'), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(float); x0, z0 = s.Xc + r * np.sin(t), s.Z0 - r * np.cos(t); e0 = z0 - o(S0, x0); lo, hi = r - 60 * u, r + 15.
        for _ in range(26): n = (lo + hi) / 2; k = s.Z0 - n * np.cos(t) - o(s.S_, s.Xc + n * np.sin(t)) - e0 > 0; lo = np.where(k, n, lo); hi = np.where(k, hi, n)
        s.R = np.where((np.abs(ph) < 88) & (o(D, x0) + o(D, s.Xc + n * np.sin(t)) > .02), n, r)
    def rad(s, ph, y):
        ph, y = np.asarray(ph, float), np.asarray(y, float); q = lambda v: np.pad(v.ravel(), (0, -v.size % 2048)).reshape(-1, 2048).astype('float32'); return cv2.remap(s.R.astype('float32'), q(np.interp(ph, s.ph, np.arange(len(s.ph)))), q(np.interp(y, s.Y, np.arange(len(s.Y)))), cv2.INTER_LINEAR).ravel()[:ph.size].reshape(ph.shape).astype(float)
    def pos(s, ph, y, r): t = np.radians(ph); return np.stack([s.Xc + r * np.sin(t), np.asarray(y, float), s.Z0 - r * np.cos(t)], -1)
    def phi(s, x, y): return np.degrees(np.arctan2(np.asarray(x) - s.Xc, -(s.S(x, y) - s.Z0)))
    def skull(s, hair):
        """顔より外（頭の横・後ろ・てっぺん）の半径 back(角度, 高さ)。髪の面の内がわに収まる、だ円の頭"""
        G, O = hair['G'], hair['O']; u = s.u; ytop = float(G[..., 1].min()); ey = np.mean([s.C['eye'][e]['iris'][1] for e in 'LR']); yy = np.arange(ytop, s.chin + 60); half = np.interp(yy, s.Y, .5 * (s.R[:, np.argmin(np.abs(s.ph - 84))] + s.R[:, np.argmin(np.abs(s.ph + 84))])); hc = [np.abs(G[..., 0]).max(1), G[..., 2].max(1)]; gy = G[..., 1].mean(1); hx, hz = [np.interp(yy, gy, cv2.GaussianBlur(v[None].astype('float32'), (0, 0), 2, borderType=cv2.BORDER_REPLICATE)[0]) for v in hc]
        top = np.interp(yy, gy, np.r_[0, np.minimum.accumulate(np.ones(len(gy) - 1))]) * 0 + 1; wx = np.minimum(half * .985, .9 * hx); neck = s.neck(); k = SM((yy - ey - 60 * u) / (200 * u)); wz = np.minimum(.84 * hz, 1e9) * (1 - k) + (neck['cz'] + neck['rz']) * k; wx = wx * (1 - k) + np.maximum(np.minimum(wx, half), neck['rx'] * .98) * k
        def back(ph, y):
            t = np.radians(ph); a, b = np.interp(y, yy, wx), np.interp(y, yy, wz); dx, dz = np.sin(t), -np.cos(t); ox, oz = 0., s.Z0; A = (dx / a) ** 2 + (dz / b) ** 2; B = 2 * oz * dz / b ** 2; Cc = (oz / b) ** 2 - 1; q = np.maximum(B * B - 4 * A * Cc, 0); return np.maximum((-B + np.sqrt(q)) / (2 * A), 4.)
        return back
    def hairline(s):
        """ひたいの生え際の高さ: 前髪の分け目のいちばん上より、少し上。目の高さからつながる肌だけを見る（髪のつやを肌と読まない）"""
        u = s.u; ye = np.mean([s.C['eye'][e]['iris'][1] for e in 'LR']); xs = int(CX + s.fx); f = s.lay['hair'][:int(ye), xs - int(130 * u):xs + int(130 * u)]; l = cv2.connectedComponents((~f).astype('uint8'))[1]; q = np.flatnonzero((np.isin(l, np.unique(l[-1])) & (l > 0)).any(1) & (np.arange(len(f)) > np.flatnonzero(f.any(1))[0] + 40)); return min(ye - 215 * u, float(q[0]) - 24 * u)
    def neck(s):
        n = s.H.get('neck', {}); return dict(rx=n.get('rx', 125 * s.u), rz=n.get('rz', 118 * s.u), cz=n.get('cz', 26 * s.u), cx=n.get('cx', 0.))
    # ---------------------------------------- 目
    def lids(s, e):
        if not hasattr(s, 'ring'): s.ring = {}
        E = s.C['eye'][e]; p = np.array(E['ring'], float) - [CX, 0]; s.ring[e] = p; sg = 1 if e == 'L' else -1; q = (p[:, 0] - s.fx) * sg; i, j = q.argmin(), q.argmax(); n = len(p); A, B = p[[(i + k) % n for k in range((j - i) % n + 1)]], p[[(j + k) % n for k in range((i - j) % n + 1)]]; up, lo = (A, B) if A[:, 1].mean() < B[:, 1].mean() else (B, A)
        def f(P): x = (P[:, 0] - s.fx) * sg; o = np.argsort(x); g = np.linspace(x[o][0], x[o][-1], 90); z = np.interp(g, x[o], P[o, 1]); return lambda v: np.interp(v, g, z)
        yu, yl = f(up), f(lo); qa, qb = float(q[i]), float(q[j]); g, t = map(np.array, E['lashtop']); g = (g - CX - s.fx) * sg; o = np.argsort(g); g, t = g[o], t[o]; yt = lambda v: np.interp(v, g, t); T = lambda v: np.clip((v - qa) / (qb - qa), 0, 1); w = (qb - qa) / 130.; h = w
        yc = lambda v: yu(v) + (yl(v) - yu(v)) * .80; yj = lambda v: yu(qa) + (yu(qb) - yu(qa)) * T(v) + 20 * h - 30 * h * np.sin(np.pi * T(v)) ** .65; yb = lambda v: np.minimum(yu(qa) + (yu(qb) - yu(qa)) * T(v) + 5 * h + 27 * h * np.sin(np.pi * T(v)) ** .9, yl(v) + 3. * h); return dict(yu=yu, yl=yl, yt=yt, yc=yc, yj=yj, yb=yb), sg, (qa, qb)
    def lid(s, e, x, y, up, lo, to='yc', wide=0., fall=None):
        c, sg, (a, b) = getattr(s, 'E' + e); Q = s.Q; q = (x - s.fx) * sg; up = np.interp(q, [a, b], up) if isinstance(up, tuple) else up; ex = np.where(q < a, SM(1 - (a - q) / (16 * Q)), np.where(q > b, 1 - SM((q - b - 14 * Q) / (16 * Q)), 1.)); X = np.clip(q, a, b); u, l, k = c['yu'](X), c['yl'](X), c[to](X); l = np.maximum(l, u); ov = 2. * SM((q - (a + 7 * Q)) / (6 * Q)) * SM((b - q) / (6 * Q)); du = (k - u + ov) * up; dl = (k - l) * lo; w = WU(np.maximum(u - y, 0) / Q); above = du * w - wide * Q * WW(np.maximum(u - y, 0) / Q); below = dl * (fall or WL)(np.maximum(y - l, 0) / Q); mid = np.where(y - u < l - y, (k - y + ov) * up - wide * Q, (k - y) * lo)
        return np.where(y <= u, above, np.where(y >= l, below, mid)) * ex, np.where(y <= u, 1., np.where(y >= l, 0., (y - u < l - y) * 1.)) * ex
    def brow(s, e, x, y, inn, out, dx=0.):
        B = np.array(s.C['brow'][e]) - [CX, 0]; sg = 1 if e == 'L' else -1; u = s.u; q = (x - s.fx) * sg; bq = (B[:, 0] - s.fx) * sg; a, b, y0, y1 = bq.min(), bq.max(), B[:, 1].min(), B[:, 1].max(); w = SM((q - a + 34 * u) / (26 * u)) * (1 - SM((q - b - 8 * u) / (30 * u))) * SM((y - y0 + 80 * u) / (66 * u)) * (1 - SM((y - y1 - 3 * u) / (44 * u))); return dx * sg * w * s.Q, (inn + (out - inn) * np.clip((q - a) / (b - a), 0, 1)) * w * s.Q
    # ---------------------------------------- 口
    def shape(s, n, k=1.):
        m = n.endswith('m') and n not in MOUTH; d = {a: np.array(v) for a, v in MOUTH[n[:-1] if m else n].items()}
        if m: d = {a: (-v[::-1] if a == 'x' else v[::-1]) for a, v in d.items()}
        r = np.linspace(-1, 1, 33); X = r + (d['x'] - r) * k; ly = s.lip(s.lmx + r * s.lhw); y = lambda a: ly + d[a] * k * s.lhw; return s.lmx + X * s.lhw, y('up'), y('lo'), y('teeth'), y('tongue')
    def mouth(s, x, y, ph, side, sw=1., drop=0., lift=0., cy=0., smile=0., sx=0., out=0.):
        QM = s.qm * 1.; X = (x - s.lmx) / QM; r = (x - s.lmx) / s.lhw; h = (y - s.lip(x)) / QM; lo = np.where(side == 0, h >= 0, side > 0); pr = np.sqrt(np.clip(1 - r * r, 0, 1)); H_ = np.abs(h); near = (1 - SM((np.abs(r) - 1.) / .75)) * (1 - SM((H_ - 16) / 34.)); dx = -(1 - sw) * X * near; back = 1 - SM((np.abs(ph) - 45) / 40.); J = np.exp(-(X / 78.) ** 2); dy = np.where(lo, drop * (pr * A_(H_) + J * B_(H_)) * back, -lift * pr * U_(H_)); rr = np.clip(np.abs(r), 0, 1.6); cor = rr ** 2 * np.exp(-np.maximum(rr - 1, 0) * 3.2) * (1 - SM((H_ - 7) / 40.)) * (1 - SM((np.abs(r) - 1.15) / 1.1)); dy = dy + cy * cor - smile * np.clip(rr, 0, 1) ** 2.2 * np.exp(-np.maximum(rr - 1, 0) * 2.6) * (1 - SM((H_ - 10) / 34.)); dx = dx + sx * np.sign(X) * cor
        return dx * QM, dy * QM, (-out * np.exp(-(r / .8) ** 2) * np.exp(-(h / 14.) ** 2) + drop * .10 * np.where(lo, B_(H_), 0) * J * back) * QM
    def lipmove(s, x, y, side, name, out=0., k=1.):
        g = s.lhw / 78.3; X, U, L, _, _ = s.shape(name, k); lx = np.linspace(s.lmx - s.lhw, s.lmx + s.lhw, 33); dX, dU, dL = X - lx, U - s.lip(lx), L - s.lip(lx); q = np.linspace(-1, 1, 33); r = np.clip((x - s.lmx) / s.lhw, -1, 1); h = y - s.lip(x); lo = np.where(side == 0, h >= 0, side > 0); H_ = np.abs(h) * (side == 0) / g; e = np.maximum(np.abs(x - s.lmx) - s.lhw, 0) / g; lat = 1 - SM(e / 66.)
        f = lat * np.where(lo, 1 - SM((H_ - 32) / 96.), 1 - .17 * SM(H_ / 11.) - .83 * SM((H_ - 7) / 64.)); dy = np.where(lo, np.interp(r, q, dL), np.interp(r, q, dU)) * f; dx = np.interp(r, q, dX) * (1 - SM((np.hypot(e, 1.6 * np.maximum(H_ - 10, 0))) / 54.)); return dx, dy, np.where(lo, .10 * np.maximum(dy, 0), 0) - out * g * np.exp(-(r / .8) ** 2) * np.exp(-(H_ / 22.) ** 2) * lat
    # ---------------------------------------- 表情ごとの頂点のずれ
    def move(s, V, ph, side, f):
        x, y = V[:, 0], V[:, 1]; dx, dy, dz = [np.zeros(len(V)) for _ in range(3)]; front = np.abs(ph) < 88; ymax = s.H['marks']['nose_y'] + 30 * s.u; yb = min(s.ring[e][:, 1].min() for e in 'LR') + 10 * s.u
        for e, q in f.get('e', {}).items():
            k = ((x - s.fx) * (1 if e == 'L' else -1) > 28 * s.u) & front & (y < ymax)
            if k.any(): d, up = s.lid(e, x[k], y[k], *q); dy[k] += d; dz[k] += s.S(x[k], y[k] + d) - s.S(x[k], y[k]) - 2. * up * max(np.max(q[0]), 0) - np.minimum(np.abs(d) * .13, 6. * s.u)
        for e, q in {**({'L': f['b'], 'R': f['b']} if 'b' in f else {}), **f.get('b1', {})}.items(): k = front & (y < yb) & ((x - s.fx) * (1 if e == 'L' else -1) > 0); a, b = s.brow(e, x[k], y[k], *q); z0 = s.S(x[k], y[k]); dx[k] += a; dy[k] += b; dz[k] += s.S(x[k] + a, y[k] + b) - z0
        if 'm' in f:
            k = np.abs(ph) < 80; m = f['m']
            if 'lip' in m: a, b, c = s.lipmove(x, y, side, m['lip'], m.get('out', 0.), m.get('k', 1.)); s0 = s.S(x + a, y); c = c + np.where(k, np.clip(s0 - s.S(x, y), -1.2 * np.abs(a), 1.2 * np.abs(a)) + np.clip(.5 * (s.S(x + a, y + b) - s0), -.5 * np.abs(b), .5 * np.abs(b)), 0)
            else: a, b, c = s.mouth(x, y, ph, side, **m); c = c + np.where(k, s.S(x + a, y) - s.S(x, y), 0)
            k = y < s.chin + 1; dx += a * k; dy += b * k; dz += c * k
        return np.stack([dx, dy, dz], 1)
    # ---------------------------------------- 顔の網
    def skin(s, back, ytop):
        u = s.u; K = 4.2; chin = min(s.chin, s.Y[-1]); box = []
        for e in 'LR': r = s.ring[e]; box.append((r[:, 0].min() - 60 * u, r[:, 0].max() + 62 * u, r[:, 1].min() - 66 * u, r[:, 1].max() + 60 * u))
        box.append((s.lmx - s.lhw - 42 * u, s.lmx + s.lhw + 42 * u, s.lip(s.lmx) - 50 * u, s.lip(s.lmx) + 54 * u)); nx = s.fx; box.append((nx - 60 * u, nx + 60 * u, box[0][2], box[2][2])); xm = np.abs(s.R * np.sin(np.radians(s.ph)))[:, np.abs(s.ph) <= 90].max(1); ok = lambda x, y: np.abs(x - s.Xc) < .90 * np.interp(y, s.Y, xm); inbox = lambda x, y: ok(x, y) & np.any([(x > a) & (x < b) & (y > c) & (y < d) for a, b, c, d in box], 0); st = 5.6 * u; fr = []
        for i, (a, b, c, d) in enumerate(box):
            A, B = np.meshgrid(np.arange(a, b + .1, st), np.arange(c, d + .1, st)); A = A + (np.arange(len(A))[:, None] % 2) * st / 2; p = np.c_[A.ravel(), B.ravel()]
            for a2, b2, c2, d2 in box[:i]: p = p[~((p[:, 0] > a2 - 3) & (p[:, 0] < b2 + 3) & (p[:, 1] > c2 - 3) & (p[:, 1] < d2 + 3))]
            fr.append(p)
        fr = np.concatenate(fr); fr = fr[ok(fr[:, 0], fr[:, 1])]; ring = {e: resample(s.ring[e], 5. * u) for e in 'LR'}; lx = np.linspace(s.lmx - s.lhw, s.lmx + s.lhw, 33); con = np.concatenate([ring['L'], ring['R'], np.c_[lx, s.lip(lx)]]); fr = fr[cKDTree(con).query(fr)[0] > 4.4 * u]; pf = np.concatenate([con, fr]); phf = s.phi(pf[:, 0], pf[:, 1])
        g = np.r_[np.arange(-180, -62, 6.), np.arange(-60, 60.1, 3.), np.arange(66, 180.1, 6.)]; cap = 5; yy = np.r_[np.linspace(ytop, s.Y[0] - 8, 14), np.arange(s.Y[0], chin - 4, 10.), chin, chin + 12 * np.arange(1, cap + 1)]; a, b = np.meshgrid(g, yy); a, b = a.ravel(), b.ravel(); x = s.pos(a, b, s.rad(np.clip(a, -100, 100), np.clip(b, s.Y[0], chin)))[:, 0]; k = ~((np.abs(a) < 88) & inbox(x, b)); a, b = a[k], b[k]; k = cKDTree(np.c_[phf * K, pf[:, 1]]).query(np.c_[a * K, b])[0] > 4.5; ph, y = np.r_[phf, a[k]], np.r_[pf[:, 1], b[k]]
        V = s.surface(ph, y, back, chin, cap); V[:len(pf), 0] = pf[:, 0]; V[:len(pf), 2] = s.S(pf[:, 0], pf[:, 1]); T = Delaunay(np.c_[ph * K, y]).simplices; c = V[T][:, :, :2].mean(1); fz = (np.abs(ph[T]) < 88).all(1); hole = np.zeros(len(T), bool)
        for e in 'LR': hole |= fz & inside(ring[e], c[:, 0], c[:, 1])
        T, c = T[~hole], c[~hole]; p = np.stack([ph[T] * K, y[T]], -1); e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]; cr = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]; k = np.abs(cr) > 1e-3; T, c, cr = T[k], c[k], cr[k]; T = np.where((cr > 0)[:, None], T[:, ::-1], T); nr = len(ring['L']) + len(ring['R']); L = np.arange(nr + 1, nr + 32); low = np.isin(T, L).any(1) & (c[:, 1] > s.lip(c[:, 0])); mp = np.arange(len(V)); mp[L] = len(V) + np.arange(31); T[low] = mp[T[low]]; side = np.zeros(len(V) + 31); side[L] = -1; side[len(V):] = 1; V = np.r_[V, V[L]]; ph = np.r_[ph, ph[L]]; y = np.r_[y, y[L]]
        n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); q = (np.abs(ph[T]).max(1) < 40) & (y[T].mean(1) < chin - 60); T = T if n[q][:, 2].sum() < 0 else T[:, ::-1]; return dict(V=V, T=T, ph=ph, y=y, side=side, lip=np.r_[nr, L, nr + 32])
    def surface(s, ph, y, back, chin, cap=5):
        ph, y = np.asarray(ph, float), np.asarray(y, float); yc = np.minimum(y, chin); yf = np.maximum(yc, s.Y[0]); w = SM((np.abs(ph) - 74) / 26.); Rf = s.rad(np.clip(ph, s.ph[0], s.ph[-1]), yf); Rb = back(ph, yc); up = y < s.Y[0]; Rf = np.where(up, Rf * np.clip(back(ph, yc) / np.maximum(back(ph, np.full(len(y), s.Y[0])), 1), 0, 1), Rf); R = Rf * (1 - w) + Rb * w + s.earbump(ph, y); V = s.pos(ph, yc, R); f = np.clip((y - chin) / (12 * cap), 0, 1); q = 1 - .45 * f; k = 1. if s.H.get('jaw_rise', 125.) > 0 else q; V[:, 0] = s.Xc + (V[:, 0] - s.Xc) * k; V[:, 2] = s.Z0 + 30 * s.u + (V[:, 2] - s.Z0 - 30 * s.u) * k; V[:, 1] = yc; return s.jawline(V, ph, yc, f)
    def jawline(s, V, ph, y, f):
        """あごの線を、あごの先から耳へ向かって後ろへ流す。動かすのは奥行きだけなので、正面から見た輪郭は絵のまま。線より後ろは、あごの裏の面として首へつなぐ
        （記入: jaw_rise = 真横で見て、耳の下であごの線が先より上がる量。u の倍数。0 = しない）"""
        u = s.u; h = s.H.get('jaw_rise', 125.) * u
        if h <= 0: return V
        n = s.neck(); a = np.abs(ph); t = np.radians(ph); zf = s.Z0 - s.rad(np.zeros(len(y)), np.maximum(y, s.Y[0])); k = SM((y - s.chin + h * 1.25) / (h * 1.25)); lim = 1.25 - .93 * k; D = np.maximum(s.Z0 - zf, 1.); r = np.clip((V[:, 2] - zf) / D, 0, None)
        z = np.where(k > 0, zf + D * r / (1 + (r / lim) ** 5) ** .2, V[:, 2]); g = SM((a - 91) / 17.); V[:, 2] = z * (1 - g) + V[:, 2] * g; V[:, 1] -= g * np.maximum(y - s.chin + 62 * u, 0)
        # あごの裏: 先のふちから首の中まで
        q = f; N = np.c_[n['cx'] + .8 * n['rx'] * np.sin(t), np.full(len(y), s.chin - 58 * u), n['cz'] - .8 * n['rz'] * np.cos(t)]; return V * (1 - q[:, None]) + N * q[:, None]
    def earbox(s):
        E = s.H.get('ear', {}); u = s.u; ey = np.mean([s.C['eye'][e]['iris'][1] for e in 'LR']); return E.get('ph', 108.), E.get('y0', ey + 4 * u), E.get('y1', s.H['marks']['nose_y'] + 52 * u)
    def earbump(s, ph, y): c, y0, y1 = s.earbox(); a = np.abs(ph); v = np.clip(1 - ((y - (y0 + y1) / 2) / ((y1 - y0) / 2)) ** 2, 0, 1); return 26 * s.u * SM((a - c + 17) / 15.) * (1 - SM((a - c - 3) / 6.)) * np.sqrt(v)

def resample(P, s): P = np.r_[P, P[:1]]; t = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; q = np.linspace(0, t[-1], int(t[-1] / s) + 1)[:-1]; return np.stack([np.interp(q, t, P[:, i]) for i in (0, 1)], 1)
def strip(m): i = np.arange(m - 1); return np.concatenate([np.stack([i, i + 1, i + m], 1), np.stack([i + 1, i + m + 1, i + m], 1)])

def paintskin(h, back, ytop, Tw=2560):
    """顔から頭の後ろまで一続きの絵。正面は選ばれた絵、横は動画のコマ、髪でかくれた所は暗いhair color（顔の範囲だけはskin color）"""
    H, u = h.H, h.u; chin = min(h.chin, h.Y[-1]); y1 = chin + 60; Th = int(round((y1 - ytop) * Tw / 2560)); T = (np.arange(Tw) + .5) / Tw * 360 - 180; yv = ytop + (np.arange(Th) + .5) / Th * (y1 - ytop); a, b = np.meshgrid(T, yv); step = 4; A, B = a[::step, ::step], b[::step, ::step]; P = h.surface(A.ravel(), B.ravel(), back, chin).reshape(*A.shape, 3).astype('float32'); P = cv2.resize(P, (Tw, Th), interpolation=cv2.INTER_LINEAR)
    # 口や鼻の細かい高さの差は S から直す
    skin = cv2.imread(h.W + '/skin.png').astype('float32'); fr = cv2.remap(skin, P[..., 0] + CX, P[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).clip(0, 255); F, M, ang = frames(H); from hair import sample
    j = np.abs(yv - H['marks']['nose_y']) < 60 * u; az = np.degrees(np.unwrap(np.arctan2(P[j][..., 0].mean(0), -P[j][..., 2].mean(0)))); # 見る向き = 頭の中心から見た方角
    Q = P.copy().astype(float); vid = np.concatenate([sample(F, ang, H['scale'], Q[:, i:i + 320], az[i:i + 320], Tw) for i in range(0, Tw, 320)], 1); hc, sk = h.lay['haircol'], h.lay['skincol']; lo, hi = hc @ LUM, sk @ LUM; L = gb(vid, 1.) @ LUM; dark = (L < lo + .5 * (hi - lo)).astype('uint8'); hr = cv2.dilate(cv2.morphologyEx(dark, cv2.MORPH_OPEN, el(int(13 * u) | 1)), el(int(9 * u) | 1)) > 0; rb = vid[..., 2] - vid[..., 0]; ok = ~hr & (vid[..., 2] > 60) & ((rb > .42 * (sk[2] - sk[0])) | (dark > 0)); at = np.abs(a); ok &= (at < 130) & (b < chin + 8); e0, e1 = h.earbox()[1:3]; ok &= ~((at > 72) & (b > e0 + .72 * (e1 - e0)) & (cv2.dilate(dark, el(int(11 * u) | 1)) > 0))   # 耳たぶより下に残った髪の線は使わない
    ws = np.where(b < H['marks']['nose_y'], 72, np.interp(b, [H['marks']['nose_y'], chin - 80 * u, chin], [72, 60, 54])); wf = 1 - SM((at - ws) / 9.); ok &= at > ws - 6; w = np.maximum(ok * 1., (wf > .5) * 1.); src = np.where((wf > .5)[..., None], fr, vid); fill = pushpull(src, w > 0, (2, 4, 8, 16, 32, 64, 128)); smooth = gb(cv2.erode(ok.astype('uint8'), el(3)), 1.2)[..., None]; side = vid * smooth + fill * (1 - smooth); o = fr * wf[..., None] + side * (1 - wf[..., None])
    # 髪の下地: 顔の範囲と、肌が見えている所のほかは、暗いhair color
    ye = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); line = h.hairline(); vis = cv2.morphologyEx(ok.astype('uint8'), cv2.MORPH_CLOSE, el(int(25 * u) | 1)) > 0; vis = cv2.morphologyEx(vis.astype('uint8'), cv2.MORPH_OPEN, el(int(15 * u) | 1)) > 0; et = e0 - 6 * u + 30 * u * np.clip(1 - (at - 82) / 16., 0, 1) ** 2; keep = ((at < 82) & (b > line)) | ((b > et) & (at < np.interp(b, [e0, h.earbox()[2], h.earbox()[2] + 60 * u], [124, 128, 181]))) | (b > chin + 2); sd_ = (.75 * (1 - SM((b - et) / (62 * u))) * SM((at - 78) / 6.))[..., None]; o = o * (1 - sd_ * (1 - np.array([.62, .66, .74]))); k = gb(keep.astype('float32'), 2.2)[..., None]; g = np.random.default_rng(1).normal(0, 2, (Th, Tw, 1)); o = o * k + (np.array(hc) * .82 + g) * (1 - k)
    # あごの裏: 首の影の色
    art = cv2.imread(h.W + '/art.png').astype('float32'); xc = int(CX + h.fx); shade = np.median(art[int(chin + 10 * u):int(chin + 30 * u), xc - int(50 * u):xc + int(50 * u)].reshape(-1, 3), 0); t = SM((b - chin + 1) / 5.)[..., None]; o = o * (1 - t) + shade * t; jw = np.array(h.C['jaw'], float) - [CX, 0]; un = (b > np.interp(P[..., 0], jw[:, 0], jw[:, 1]) + 4 * u) & (P[..., 0] > jw[:, 0].min() + 8 * u) & (P[..., 0] < jw[:, 0].max() - 8 * u) & (P[..., 2] < 0); un |= (at > 92) & (b > chin - 66 * u); sh = np.maximum(np.clip((hi - gb(o, 3.) @ LUM - 16) / 14, 0, 1) * (at > 30), un) * SM((b - H['marks']['nose_y'] - 60 * u) / (20 * u)); sh = gb(sh.astype('float32'), 2.)[..., None]; o = o * (1 - sh) + shade * sh; h.shade = shade; return o.clip(0, 255).astype('uint8'), y1

def eyeparts(h):
    """白目（肌の奥の板）、iris、まつ毛"""
    O = []; u = h.u
    def plate(e, box, back, f, st):
        x0, x1, y0, y1 = box; gx, gy = np.meshgrid(np.linspace(x0, x1, int((x1 - x0) / st) + 1), np.linspace(y0, y1, int((y1 - y0) / st) + 1)); H_, W_ = gx.shape; i = (np.arange(H_ - 1)[:, None] * W_ + np.arange(W_ - 1)); T = np.concatenate([np.stack([i, i + W_, i + 1], -1), np.stack([i + 1, i + W_, i + W_ + 1], -1)]).reshape(-1, 3); x, y = gx.ravel() + .5 - .5 - CX, gy.ravel(); T = T[(f(x + CX, y) > 0)[T].any(1)]; k, T = np.unique(T, return_inverse=True); T = T.reshape(-1, 3); x, y = x[k], y[k]; V = np.c_[x, y, h.S(x, y) + back]; n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, 2].sum(); return V, (T if n < 0 else T[:, ::-1]), np.c_[(x + CX - x0 + .5) / (x1 - x0), (y - y0 + .5) / (y1 - y0)]
    for e in 'LR':
        E = h.C['eye'][e]; ring = np.array(E['ring']); bx = h.lay['eyebox' + e]; d = lambda x, y: 14 * u - np.array([cv2.pointPolygonTest(ring.astype('float32')[:, None], (float(a), float(b)), True) * -1 for a, b in zip(x, y)]); V, T, UV = plate(e, bx, 7. * u, d, 6 * u); O.append(dict(name='white' + e, V=V, T=T, UV=UV, tex=h.lay['white' + e]))
        ex, ey, rx, ry = E['iris']; w = 1.06; b2 = (ex - rx * w, ex + rx * w, ey - ry * w, ey + ry * w); gx, gy = np.meshgrid(np.linspace(-1, 1, 9), np.linspace(-1, 1, 9)); x, y = ex + rx * w * gx.ravel() - CX, ey + ry * w * gy.ravel(); cx = ex - CX; zc = h.S(cx, ey); sl = float((h.S(cx + rx * .8, ey) - h.S(cx - rx * .8, ey)) / (1.6 * rx)); sg = 1 if e == 'L' else -1; sl = np.clip(sl, -.45, .45); z = zc + sl * (x - cx); inn = np.array([cv2.pointPolygonTest(ring.astype('float32')[:, None], (float(a + CX), float(b)), False) >= 0 for a, b in zip(x, y)]); off = (h.S(x, y) - z)[inn].max() + 1.2 * u; z = z + off; i = (np.arange(8)[:, None] * 9 + np.arange(8)).ravel(); T = np.concatenate([np.stack([i, i + 1, i + 9], 1), np.stack([i + 1, i + 10, i + 9], 1)]); n = 0
        V = np.c_[x, y, z]; q = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, 2].sum(); T = T if q < 0 else T[:, ::-1]; bw = bx; UV = np.c_[(x + CX - bw[0] + .5) / (bw[1] - bw[0]), (y - bw[2] + .5) / (bw[3] - bw[2])]; O.append(dict(name='iris' + e, V=V, T=T, UV=UV, tex=h.lay['iris' + e], cut=True, bone='eye' + e)); wp = O[-2]['V']; k = np.maximum(0, (z.max() + 4 * u) - wp[:, 2]); wp[:, 2] = np.maximum(wp[:, 2], zc + sl * (wp[:, 0] - cx) + off + 5 * u)
        bx = h.lay['lashbox' + e]; al = cv2.dilate(h.lay['lash' + e][..., 3], np.ones((13, 13), 'uint8')); f = lambda x, y: al[np.clip(((y - bx[2] + .5) * 4).astype(int), 0, al.shape[0] - 1), np.clip(((x - bx[0] + .5) * 4).astype(int), 0, al.shape[1] - 1)] - 8.; V, T, UV = plate(e, bx, -2.2 * u, f, 4.5 * u); O.append(dict(name='lash' + e, V=V, T=T, UV=UV, tex=h.lay['lash' + e], cut=True, two=True, morph={n: lashmove(h, V, e, f) for n, f in FORM.items() if 'e' in f and e in f['e']}))
    return O

def lashmove(h, V, e, f):
    q = f['e'][e]; c, sg, (a, b) = getattr(h, 'E' + e); Q = h.Q; d = np.zeros_like(V); X = np.clip((V[:, 0] - h.fx) * sg, a, b); u = c['yu'](X); k, _ = h.lid(e, V[:, 0], u, *q); t = np.maximum(u - V[:, 1], 0); up = np.interp(X, [a, b], q[0]) if isinstance(q[0], tuple) else q[0]; ex = SM(1 - np.clip((V[:, 0] - h.fx) * sg - b - 6 * Q, 0, None) / (20 * Q)); l = np.maximum(c['yl'](X), u); kl, _ = h.lid(e, V[:, 0], l + 1, *q); g = SM((V[:, 1] - u - .25 * (l - u)) / (.5 * (l - u) + 4)); k = k * (1 - g) + kl * g; d[:, 1] = k + (.1 if q[2] == 'yj' else .45) * np.maximum(up, 0) * t * ex; d[:, 2] = h.S(V[:, 0], V[:, 1] + d[:, 1]) - h.S(V[:, 0], V[:, 1]) - 4.5 * h.u * np.maximum(up, 0) - np.minimum(np.abs(k) * .16, 8. * h.u); return d

def mouthparts(h, sk):
    """口の中・歯・舌・開いた口のふちの線。閉じている時は、くちびるのうしろに細くたたんでおく"""
    B = sk['V'][sk['lip']]; ph = sk['ph'][sk['lip']]; n = len(B); r = np.linspace(-1, 1, n); g = h.lhw / 78.3; FM = {k: f for k, f in FORM.items() if 'm' in f}; O = []; z = np.zeros(n); W_ = 2.9 * g
    def opening(f):
        U, L = [B + h.move(B, ph, np.full(n, q), f) for q in (-1., 1.)]; L[[0, -1]] = U[[0, -1]] = (U[[0, -1]] + L[[0, -1]]) / 2; m = f['m']
        if 'lip' in m: _, a, b, te, to = h.shape(m['lip'], m.get('k', 1.)); te, to = [np.where(b - a > .3, (v - a) / np.maximum(b - a, .3), 0).clip(0, 1) * (L[:, 1] - U[:, 1]) + U[:, 1] for v in (te, to)]; return U, L, te, to
        hh = np.maximum(L[:, 1] - U[:, 1], 0); hm = hh.max(); te = U[:, 1] + np.minimum(.42 * hm, 10.5 * g) * np.sqrt(np.clip(1 - (r / .84) ** 2, 0, 1)) * np.clip(hm / 5, 0, 1); to = L[:, 1] - np.clip(.62 * hm - 4., 0, 99) * np.sqrt(np.clip(1 - (r / .80) ** 2, 0, 1)); return U, L, np.minimum(te, L[:, 1]), np.maximum(to, np.minimum(te + 1.5, L[:, 1]))
    OP = {k: opening(f) for k, f in FM.items()}
    def rim(U, L):
        q = np.maximum(L[:, 1] - U[:, 1], 0); o = []; hm = np.clip(q.max() / 7., 0, 1)
        for P, sg in ((U, 1), (L, -1)): t = np.gradient(P[:, :2], axis=0); t[0] = [0, -sg]; t[-1] = [0, sg]; t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; m = np.c_[-t[:, 1], t[:, 0]] * sg; v = np.abs(m[:, 1]); m = m * (W_ * (1 - v) + np.minimum(W_, .55 * q) * v)[:, None] * hm; m[0] = [min(W_, q.max()) * hm, 0]; m[-1] = [-min(W_, q.max()) * hm, 0]; o.append(P[:, :2] + m)
        return o
    def at(U, L, x, y, off): q = L[:, 1] - U[:, 1]; q = np.where(q > .05, (y - U[:, 1]) / np.maximum(q, .05), 0.); return np.c_[x, y, U[:, 2] * (1 - q) + L[:, 2] * q + off]
    dep = (5 + 29 * np.sqrt(1 - r * r)) * h.qm; rings = [(0, 0., 0.), (0, .45, .10), (0, 1., .25), (1, 1., .80), (1, .45, .95), (1, 0., 1.)]; i = (np.arange(5)[:, None] * n + np.arange(n - 1)).ravel(); yy = np.linspace(0, 1, 64)[:, None, None]; O.append(dict(name='mouth_in', V=np.concatenate([B + np.c_[z, z, dep * q] for _, q, _ in rings]), T=np.concatenate([np.stack([i, i + 1, i + n], 1), np.stack([i + 1, i + n + 1, i + n], 1)]), two=True, UV=np.c_[np.tile((r + 1) / 2, 6), np.repeat([x for *_, x in rings], n)], tex=np.rint((np.array([48, 54, 98.]) * (1 - yy) + np.array([62, 70, 118.]) * yy) * np.ones((1, 8, 1))).astype('uint8'), morph={k: np.concatenate([OP[k][s] - B for s, _, _ in rings]) for k in FM}))
    def band(name, row, off, **kw):
        R = [B + [0, -1.6, off], B + [0, -.4, off]]; m = {}
        for k, (U, L, te, to) in OP.items(): m[k] = np.concatenate([at(U, L, p[:, 0], p[:, 1], off) - b for p, b in zip(row(U, L, te, to), R)]) if (L[:, 1] - U[:, 1]).max() > .8 else np.concatenate([U - B, U - B])
        O.append(dict(name=name, V=np.concatenate(R), T=strip(n), two=True, morph=m, **kw))
    X = lambda P, y: np.c_[P[:, 0], y]; band('teeth', lambda U, L, te, to: (X(U, U[:, 1]), X(U, te)), 5., color=(238, 247, 253)); q = SM((np.linspace(0, 1, 64)[:, None, None] - .16) / .16); band('tongue', lambda U, L, te, to: (X(L, to), X(L, L[:, 1])), 6.5, UV=np.c_[np.tile((r + 1) / 2, 2), np.repeat([0., 1.], n)], tex=np.rint((np.array([94, 106, 212.]) * (1 - q) + np.array([130, 152, 247.]) * q) * np.ones((1, 8, 1))).astype('uint8')); band('lipline0', lambda U, L, te, to: (U[:, :2], rim(U, L)[0]), 1.2, color=(35, 43, 82)); band('lipline1', lambda U, L, te, to: (L[:, :2], rim(U, L)[1]), 1.2, color=(35, 43, 82)); return O

def nosepart(h):
    """鼻の線: 正面の絵の線を、鼻すじの脇の薄い板に移す。線は顔の向いた側の輪郭にあたるので、描かれている側の面にそわせ、横へ回ると消えるように片面にする"""
    x0, x1, y0, y1 = h.lay['nosebox']; u = h.u; im = h.lay['nose']; m = im[..., 3] > 100; n, l, st, _ = cv2.connectedComponentsWithStats(m.astype('uint8')); O = []; big = 1 + np.argsort(-st[1:, 4])[:3]
    for q, c in enumerate(big):   # 線のかたまりごとに1枚。長い線は輪郭の線なので大きくかたむけ、鼻の穴などは面にそわせる
        k = cv2.dilate((l == c).astype('uint8'), np.ones((13, 13), 'uint8')) > 0; ys, xs = np.nonzero(k); a0, a1, b0, b1 = [x0 + xs.min() / 6, x0 + (xs.max() + 1) / 6, y0 + ys.min() / 6, y0 + (ys.max() + 1) / 6]; nx, ny = 7, 24; gx, gy = np.meshgrid(np.linspace(a0, a1, nx), np.linspace(b0, b1, ny)); x, y = gx.ravel() - CX, gy.ravel(); i = (np.arange(ny - 1)[:, None] * nx + np.arange(nx - 1)).ravel(); T = np.concatenate([np.stack([i, i + 1, i + nx], 1), np.stack([i + 1, i + nx + 1, i + nx], 1)])
        tall = (b1 - b0) > 24 * u; xc = (a0 + a1) / 2 - CX; side = -1 if xc < h.fx else 1; row = np.array([(xs[ys == int(np.clip((v - y0) * 6, ys.min(), ys.max()))].mean() if (ys == int(np.clip((v - y0) * 6, ys.min(), ys.max()))).any() else (xc + CX - x0) * 6) / 6 + x0 - CX for v in gy[:, 0]]); row = cv2.GaussianBlur(row[None].astype('float32'), (0, 0), 1.5, borderType=cv2.BORDER_REPLICATE)[0]; t = np.tan(np.radians(58.)) if tall else 0.; r = np.repeat(row, nx); z = h.S(r, y) - 2.2 * u - side * t * (x - r) if tall else h.S(x, y) - 1.4 * u
        V = np.c_[x, y, z]; w = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, 2].sum(); O.append(dict(name=f'nose_line{q}', V=V, T=T if w < 0 else T[:, ::-1], UV=np.c_[(x + CX - x0) / (x1 - x0), (y - y0) / (y1 - y0)], tex=im, cut=True))
    return O

def hairparts(h, d):
    G, C, A = d['G'], d['C'], d['A']; nv, nu = G.shape[:2]; G2 = np.concatenate([G, G[:, :1]], 1); P = G2.reshape(-1, 3); i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu), indexing='ij'); p = (i * (nu + 1) + j).ravel(); T = np.concatenate([np.stack([p, p + 1, p + nu + 1], 1), np.stack([p + 1, p + nu + 2, p + nu + 1], 1)]); n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); T = T if ((P[T].mean(1) - P.mean(0)) * n).sum() > 0 else T[:, ::-1]; UV = np.stack(np.meshgrid(np.arange(nu + 1) / nu, np.linspace(0, 1, nv)), -1).reshape(-1, 2); th = np.tile(np.arange(nu + 1) * 360. / nu - 180, nv); hc = h.lay['haircol']; tex = np.dstack([C, (A * 255).astype('uint8')]); O = [dict(name='hair_out', V=P, T=T, UV=UV, tex=tex, cut=True, th=th)]
    # 裏: 暗いhair color。内がわにもう一枚、少し小さい髪を置いて、すき間から向こうが見えないようにする
    dk = np.clip(gb(C, 2.) * .30 + np.array(hc) * .60, 0, 255).astype('uint8'); O.append(dict(name='hair_back', V=P + 0, T=T[:, ::-1], UV=UV, tex=np.dstack([dk, tex[..., 3]]), cut=True, th=th)); ax = d['O']; y0, y1 = P[:, 1].min(), P[:, 1].max(); q = SM((P[:, 1] - y0) / (.25 * (y1 - y0))); V = P.copy(); V[:, [0, 2]] = ax[[0, 2]] + (P[:, [0, 2]] - ax[[0, 2]]) * (1 - .07 * q)[:, None]; V[:, 1] -= np.interp(P[:, 1], [y0, y1], [-6, 26]) * h.u; W = C.shape[1]; s = int(W * 4 / 360); A2 = np.roll(A, s, 1).copy(); a = np.abs(np.arange(W) / W * 360 - 180); ey = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); A2[:, a < 98] = 0; O.append(dict(name='hair_in', V=V, T=T, UV=UV, tex=np.dstack([(np.roll(C, s, 1) * .62).astype('uint8'), (A2 * 255).astype('uint8')]), two=True, cut=True, th=th)); return O + thick(h, d)

def thick(h, d):
    """髪束の厚み。髪は1枚の面なので、束の端から内へ向かう面がないと、ななめから見た時に顔とのあいだに向こうが透ける。
    lock = 顔の横の束の前の端から、まっすぐ奥へ、顔の面まで（正面からは見えない）。rear = 耳の所のすき間の後ろの端から、横に、首の近くまで（真横からは見えない）"""
    G, C, A = d['G'], d['C'], d['A']; nv, nu = G.shape[:2]; Hh, Ww = A.shape; u = h.u; ey = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); tip = float(d['tip']); O = []; T = (np.arange(Ww) + .5) / Ww * 360 - 180; yr = np.interp(np.arange(Hh) / Hh * (nv - 1), np.arange(nv), G[..., 1].mean(1)); nk = h.neck(); D = d['th']
    def at(t, y): j = (t + 180) / 360 * nu; a = G[:, int(j) % nu] * (1 - j % 1) + G[:, (int(j) + 1) % nu] * (j % 1); return np.array([np.interp(y, a[:, 1], a[:, i]) for i in (0, 2)])
    for sg, nm in ((1, 'L'), (-1, 'R')):
        for kind, lo, hi, y0 in (('lock', 26, 66, ey - 60 * u), ('rear', 60, 112, ey - 90 * u)):
            ys = np.linspace(y0, tip, 46); r = np.clip(np.searchsorted(yr, ys), 0, Hh - 1); t = np.arange(lo, hi, .125); col = lambda q: (np.clip(((sg * q + 180) / 360 * Ww).astype(int), 0, Ww - 1)); B = A[r][:, col(t if kind == 'rear' else np.arange(26, 100, .125))] > .5; t = t if kind == 'rear' else np.arange(26, 100, .125); e = np.full(len(ys), np.nan); bk = np.full(len(ys), 80.)
            for i, b in enumerate(B):
                if kind == 'lock': k = np.flatnonzero(b); e[i] = t[k[0]] if len(k) else np.nan; w = np.flatnonzero(~b[k[0]:]) if len(k) else []; bk[i] = t[k[0] + w[0]] if len(w) else 80.   # 束の後ろの端
                else:
                    k = np.flatnonzero(~b); k = k[k < len(b) - 8]
                    if len(k) > 3 and b[k[-1] + 1:].all(): e[i] = t[k[-1]] + .3
            ok = np.isfinite(e)
            if ok.sum() < 8: continue
            i0, i1 = np.flatnonzero(ok)[[0, -1]]
            if kind == 'rear': ys, r, e, ok = [v[i0:] for v in (ys, r, e, ok)]
            q = np.arange(len(ys)); e = np.interp(q, q[ok], e[ok]); e = np.minimum(e, np.interp(q, [0, len(q)], [e[:6].mean() + 16, e[:6].mean() + 22])) if kind == 'lock' else e; e = cv2.GaussianBlur(cv2.medianBlur(e[None].astype('float32'), 5), (0, 0), 1.2, borderType=cv2.BORDER_REPLICATE)[0]; E = np.array([at(sg * a, y) for a, y in zip(e, ys)]); m = 7; s = np.linspace(0, 1, m)
            if kind == 'lock': x = E[:, 0] + sg * 2.5 * u; f = np.abs(x) < np.interp(ys, h.Y, np.abs(h.R * np.sin(np.radians(h.ph)))[:, np.abs(h.ph) < 90].max(1)) * .96; zi = np.where(f, h.S(x, np.minimum(ys, h.Y[-1])) + 6 * u, -40 * u); zb = np.array([at(sg * a, y)[1] for a, y in zip(cv2.erode(bk[None].astype('float32'), np.ones((1, 5), 'uint8'))[0], ys)]); zi = np.minimum(zi, zb - 4 * u); zi = cv2.GaussianBlur(np.maximum(zi, E[:, 1] + 8)[None].astype('float32'), (0, 0), 2., borderType=cv2.BORDER_REPLICATE)[0]; I = np.c_[x, zi]; E = np.c_[x, E[:, 1] + 1.5]
            else: E = np.c_[E[:, 0], E[:, 1] + 1.5 * u]; I = np.c_[np.full(len(ys), sg * nk['rx'] * 1.0), E[:, 1] + 30 * u]; I = E + (I - E) * (SM((ys - ys[0]) / (110 * u)) * SM((tip - 12 * u - ys) / (120 * u)))[:, None]   # 上と下のはしは幅 0 にする（まっすぐな切れ目や、うつむいた時に首の横へ飛び出す細い線を見せない）
            X = E[:, None] * (1 - s[None, :, None]) + I[:, None] * s[None, :, None]; V = np.stack([X[..., 0], np.repeat(ys[:, None], m, 1), X[..., 1]], -1).reshape(-1, 3); n = len(ys); i = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)).ravel(); F = np.concatenate([np.stack([i, i + 1, i + m], 1), np.stack([i + 1, i + m + 1, i + m], 1)]); w = 128; hh = 700; rr = np.interp(np.linspace(0, n - 1, hh), np.arange(n), r); ee = np.interp(np.linspace(0, n - 1, hh), np.arange(n), e); qx = (sg * (ee[:, None] + .8 + np.linspace(0, 1, w)[None] * 16) + 180) / 360 * Ww; ci = lambda I_: cv2.remap(I_, qx.astype('float32'), np.repeat(rr[:, None], w, 1).astype('float32'), cv2.INTER_LINEAR); al = ci(A.astype('float32')); al[np.interp(rr, np.arange(Hh), yr) < tip - 150 * u] = 1; tx = ci(C).astype('float32') * (.86 if kind == 'lock' else .7) * (1 - .3 * np.linspace(0, 1, w)[None, :, None]); O.append(dict(name='hair_' + kind + nm, V=V, T=F, UV=np.stack(np.meshgrid(s, np.linspace(0, 1, n)), -1).reshape(-1, 2), tex=np.dstack([tx, al * 255]).clip(0, 255).astype('uint8'), two=True, cut=True, th=np.full(len(V), float(np.median(e)) * sg)))
    return O

def neckpart(h):
    """首の上のほう（あごの下から見える所）"""
    n = h.neck(); u = h.u; t = np.radians(np.arange(-180, 181, 10.)); y0, y1 = h.H['marks']['nose_y'], 1438.; y = np.linspace(y0, y1, 24); a, Y = np.meshgrid(t, y); V = np.stack([n['cx'] + n['rx'] * np.sin(a), Y, n['cz'] - n['rz'] * np.cos(a)], -1).reshape(-1, 3); k = len(t); i = (np.arange(len(y) - 1)[:, None] * k + np.arange(k - 1)).ravel()
    # 正面の絵の首をそのまま貼る。見えない横と後ろは、同じ高さの色を広げる
    art = cv2.imread(h.W + '/art.png').astype('float32'); sk = h.lay['skincol']; Tw, Th = 1024, int((y1 - y0) / 1.); T = np.radians((np.arange(Tw) + .5) / Tw * 360 - 180); X = n['cx'] + n['rx'] * np.sin(T); yy = y0 + np.arange(Th); mx = np.broadcast_to((X + CX)[None].astype('float32'), (Th, Tw)).copy(); my = np.broadcast_to(yy[:, None].astype('float32'), (Th, Tw)).copy(); im = cv2.remap(art, mx, my, cv2.INTER_LINEAR); J = np.array(h.C['jaw']) - [CX, 0]; jy = np.interp(X, J[:, 0], J[:, 1]); rb = im[..., 2] - im[..., 0]; low = h.H.get('neck', {}).get('skin_to', h.chin + 70 * u)
    ok = (np.abs(T) < np.radians(74))[None] & (yy[:, None] > jy[None] + 9 * u) & (rb > .4 * (sk[2] - sk[0])) & (im[..., 2] > sk[2] - 45) & (yy[:, None] < low); ok = cv2.erode(ok.astype('uint8'), el(int(7 * u) | 1)) > 0; row = np.array([np.median(im[j][ok[j]], 0) if ok[j].sum() > 30 else [np.nan] * 3 for j in range(Th)]); g = np.isfinite(row[:, 0]); row = np.stack([np.interp(np.arange(Th), np.flatnonzero(g), row[g, c]) for c in range(3)], 1); fill = cv2.GaussianBlur(np.repeat(row[:, None].astype('float32'), Tw, 1), (0, 0), 3.); w = gb(ok.astype('float32'), 4.)[..., None]; w = np.where(ok[..., None], np.clip(w * 2 - 1, 0, 1), 0); tex = im * w + fill * (1 - w); t = (1 - SM((yy - h.chin - 4 * u) / (46 * u)))[:, None, None]; tex = tex * (1 - t) + h.shade * t
    return dict(name='neck_top', V=V, T=np.concatenate([np.stack([i, i + 1, i + k], 1), np.stack([i + 1, i + k + 1, i + k], 1)]), two=True, UV=np.stack(np.meshgrid(np.linspace(0, 1, k), (y - y0) / (y1 - y0)), -1).reshape(-1, 2), tex=tex.clip(0, 255).astype('uint8'), neck=True)

def neckline(h, q, w=3.):
    """首の横の線: 首を少しふくらませて裏返した筒"""
    V, T = q['V'], q['T']; n = h.neck(); N = np.stack([V[:, 0] - n['cx'], 0 * V[:, 0], V[:, 2] - n['cz']], 1); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); return dict(name='line_neck', V=V + N * w * h.u, T=T[:, ::-1] if (f * N[T[:, 0]]).sum() > 0 else T, color=(48, 58, 92), neck=True)

def outline(h, sk, back, w=2.6):
    """あごの外の線: 顔を少しふくらませて裏返した面"""
    V, T, ph, y = sk['V'], sk['T'], sk['ph'], sk['y']; f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); n = np.zeros_like(V); [np.add.at(n, T[:, k], f) for k in range(3)]; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); o = h.H['marks']['nose_y'] - 60 * h.u; w = w * h.u * np.clip((y - o) / (90 * h.u), 0, 1); w = w * (1 - 1.6 * SM((np.abs(ph) - 90) / 14.)) * (1 - 1.6 * SM((y - h.chin) / 14.)); k = (y[T].min(1) > o) & (np.abs(ph[T]).max(1) < 112) & (y[T].max(1) < np.where(np.abs(ph[T]).max(1) < 50, h.chin + 14, h.chin + 1)) & ~((np.abs(ph[T]).max(1) > 93) & (y[T].max(1) > h.chin - 90 * h.u)); return dict(name='line_face', V=V + n * w[:, None], T=T[k][:, ::-1], color=(48, 58, 92), mv=(V, ph, sk['side']))

def build(W):
    h = Head(W); d = np.load(W + '/hair.npz'); back = h.skull(d); ytop = max(float(d['G'][..., 1].min()) + 60 * h.u, h.hairline() - 60 * h.u); sk = h.skin(back, ytop); tex, y1 = paintskin(h, back, ytop); O = [dict(name='face', V=sk['V'], T=sk['T'], UV=np.c_[sk['ph'] / 360 + .5, (sk['y'] - ytop) / (y1 - ytop)], tex=tex)]; mv = lambda V, ph, side: {k: h.move(V, ph, side, f) for k, f in FORM.items()}; O[0]['morph'] = mv(sk['V'], sk['ph'], sk['side']); ln = outline(h, sk, back); ln['morph'] = mv(*ln.pop('mv')); O.append(ln); O += eyeparts(h); O += nosepart(h); O += mouthparts(h, sk); O += hairparts(h, d); q = neckpart(h); O += [q, neckline(h, q)]
    for p in O: p['morph'] = {k: v for k, v in p.get('morph', {}).items() if np.abs(v).max() > .02}
    return h, O
if __name__ == '__main__':
    W = sys.argv[1]; h, O = build(W); o = sys.argv[2] if len(sys.argv) > 2 else W + '/head.pkl'; pickle.dump(dict(parts=O, neck=h.neck(), shade=h.shade, skin=h.lay['skincol'], u=h.u, chin=h.chin), open(o, 'wb')); print('Parts', [(p['name'], len(p['V'])) for p in O])
