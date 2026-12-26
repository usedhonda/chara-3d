"""頭を部品に組み立てる。使い方: build.py 作業フォルダー [出力.pkl]
先に prep → trace → paint → hull → hair を動かしておく。部品: 顔（目の穴と口の切れ目のある網。頭の横と後ろまで一続き）、白目、iris、まつ毛、鼻の線、口の中、髪の表と裏、外の線。
表情は頂点のずれ。長さは「両目の間隔が289画素の顔」を1とした倍率 u と、目・口の実際の幅で割った数で決めるので、別の顔にもそのまま使える。
座標は正面の絵の画素（X = x-720 右が＋、Y 下が＋、Z 奥が＋）"""
import sys, pickle; from common import *
import ear
from hull import frames; from draw import View, vnormal
from mouth import MOUTH
import express
from scipy.spatial import Delaunay, cKDTree
from scipy.interpolate import LinearNDInterpolator
WU = pc([0, 2, 6, 10, 15], [1, .95, .60, .25, 0]); WW = pc([0, 3, 12, 26], [1, 1, .55, 0]); WL = pc([0, 2.6, 6, 12, 24], [1, 1, .7, .35, 0]); WJ = pc([0, 3, 10, 24, 48, 70], [1, 1, .75, .4, .12, 0])
A_ = pc([0, 14, 34, 60], [1, 1, .35, 0]); B_ = pc([0, 14, 34, 60, 95, 140], [0, .05, .42, .40, .34, .2]); U_ = pc([0, 8, 20, 32], [1, .9, .3, 0])
CLOSE = (1., 1., 'yb', 0., WJ); SMILE = (1., 1., 'yj', 0., WJ); both = lambda q: dict(L=q, R=q)
# 表情の型。e = まぶた（上のふち・下のふちが閉じた線へ動く割合、どの線へ、見開き）、b = まゆ（内がわ・外がわの上下、＋が下）、m = 口
FORM = dict(
    blink=dict(e=both(CLOSE)), closeLeft=dict(e=dict(L=CLOSE)), closeRight=dict(e=dict(R=CLOSE)),
    blinkLeft=dict(e=dict(L=SMILE), b1=dict(L=(5, 7), R=(-8, -5)), m=dict(lip='w5m', k=.8)), blinkRight=dict(e=dict(R=SMILE), b1=dict(R=(5, 7), L=(-8, -5)), m=dict(lip='w5', k=.8)),
    aa=dict(m=dict(lip='aa')), ih=dict(m=dict(lip='ih')), ou=dict(m=dict(lip='ou', out=5.)), ee=dict(m=dict(lip='ee')), oh=dict(m=dict(lip='oh', out=3.)),
    happy=dict(e=both((.08, 1.0, 'yc')), b=(-6, -4), m=dict(lip='smile')), laugh=dict(e=both((.12, 1.35, 'yc')), b=(-8, -6), m=dict(lip='laugh')), joy=dict(e=both(SMILE), b=(-7, -3), m=dict(lip='joy')),
    relaxed=dict(e=both((.34, .34, 'yc')), b=(-6, 4), m=dict(smile=4.5, sx=1.5)), angry=dict(e=both(((.42, .03), .20, 'yc')), b=(13, -7, -5), m=dict(cy=12., sw=.86)), sad=dict(e=both(((.02, .44), .0, 'yc')), b=(-13, 8, -3), m=dict(cy=12., sw=.82)),
    surprised=dict(e=both((0., 0., 'yc', 5.)), b=(-13, -12), m=dict(sw=.52, drop=26, lift=6., cy=10.)),
    Fcl_BRW_Joy=dict(b=(-9, -6)), Fcl_BRW_Surprised=dict(b=(-17, -15)), Fcl_MTH_Up=dict(m=dict(smile=8., sx=2.)))
GAME = dict(gyu=dict(e=both(SMILE)), worry=dict(b=(-13, 8, -3), m=dict(cy=16., sw=.78)), mad=dict(e=both(((.42, .03), .20, 'yc')), b=(13, -7, -5)), kiai=dict(e=both(((.42, .03), .20, 'yc')), b=(13, -7, -5), m=dict(sw=.86, drop=30, lift=5., cy=6., sx=1.)))   # 動くゲームで重ねる形。head.json の forms に名前を書くと加わる: gyu = 目だけ笑う、worry = 目を動かさない困り顔、mad = 口を動かさない怒り顔、kiai = 気合いの声
LOOK = dict(lookLeft=(1, 0), lookRight=(-1, 0), lookUp=(0, -1), lookDown=(0, 1))

def strip_grid(nv, nu):
    i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu - 1), indexing='ij'); p = (i * nu + j).ravel(); return np.concatenate([np.stack([p, p + nu, p + 1], 1), np.stack([p + 1, p + nu, p + nu + 1], 1)])

class Head:
    jcurve = jr = far = None
    def __init__(s, W):
        s.H = H = load(W); s.C = C = curves(W); s.W = W; s.u = C['unit']; s.Q = 1.42 * s.u; s.fx = C['fx'] - CX; L = C['lip']; s.lmx, s.lhw = L['mid'] - CX, L['half']; s.lx = np.array(L['x']) - CX; s.ly = np.array(L['y'], float); s.lip = lambda x: np.interp(x, s.lx, s.ly); s.qm = s.lhw / 54.5; s.lay = np.load(W + '/layers.npz'); s.ear = np.load(W + '/ear.npz') if os.path.exists(W + '/ear.npz') else None
        k = H['scale']; d = np.load(H['face'] + '/face.npz'); P = d['P'] * k; s.Y = Y = d['Y'] * k; s.ph = d['ph'].astype(float); M = H['marks']; s.chin = float(M['chin_y']); m = len(s.ph) // 2; z = P[..., 2]; s.Xc = float(P[:, m, 0].mean()); c = np.cos(np.radians(s.ph)); j = np.argmin(np.abs(s.ph - 60)); r = (P[:, j, 0] - s.Xc) / np.sin(np.radians(s.ph[j])); s.Z0 = float(np.median(z[:, j] + r * c[j])); s.R = np.hypot(P[..., 0] - s.Xc, z - s.Z0)
        # おでこは、まゆの高さの面より前へ出さない（髪の厚みにつられた分を戻す）
        yb = min(np.array(C['brow'][e])[:, 1].min() for e in 'LR') + 8 * s.u; r0 = np.array([np.interp(yb, Y, s.R[:, q]) for q in range(s.R.shape[1])]); lim = r0[None] + 6 * s.u * SM((yb - Y) / (80 * s.u))[:, None]; s.R = np.where((Y < yb)[:, None], np.minimum(s.R, lim), s.R); s.roundnose(); s.fitjaw(); s.widen(); s.fitfront(); s.farfit(); s.setS()
        for e in 'LR': setattr(s, 'E' + e, s.lids(e))
        s.dent()
    def farfit(s):
        """far.py が動画から解いた半径のずれを足す（ななめから見た奥の輪郭 = ほおの面の外形を、コマに合わせる）"""
        f = s.W + '/far.npz'; s.far = None
        if not os.path.exists(f): return
        d = np.load(f); D = d['D'].astype('float32'); g0, g1, y0, y1 = d['ph'][0], d['ph'][1] - d['ph'][0], d['y'][0], d['y'][1] - d['y'][0]
        def far(ph, y): ph, y = np.broadcast_arrays(np.asarray(ph, float), np.asarray(y, float)); q = lambda v: np.pad(v.ravel(), (0, -v.size % 2048)).reshape(-1, 2048).astype('float32'); v = cv2.remap(D, q((np.clip(ph, d['ph'][0], d['ph'][-1]) - g0) / g1), q((np.clip(y, y0, d['y'][-1]) - y0) / y1), cv2.INTER_LINEAR).ravel()[:ph.size].reshape(ph.shape).astype(float); return v * (1 - SM((np.abs(ph) - 87) / 8.))
        s.far = far; s.R = s.R + far(s.ph[None], np.asarray(s.Y)[:, None])
    def tipfit(s, V, ph, y, nc):
        """あご先のまわりの網の点を、far.py が全コマの奥のふちから解いた分だけ前後に動かす。前後だけなので、正面の輪郭は変わらない"""
        d = np.load(s.W + '/far.npz')
        if 'dz' not in d: return
        r, i = cKDTree(np.c_[d['vph'] * 4.2, d['vy']]).query(np.c_[ph * 4.2, y], k=3); w = 1 / (r + 1e-3) ** 2; V[:, 2] += (d['dz'][i] * w).sum(1) / w.sum(1); C = s.jcurve; g = lambda P: np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1))]; a, b = g(V[-nc:]), g(C); C[:, 2] = np.interp(b / b[-1], a / a[-1], V[-nc:, 2])
    def roundnose(s):
        """鼻の先の丸み。動画から読んだ面は先が角ばりやすいので、先のまわりだけを小さくならす（記入: nose_round。0 = しない）"""
        k = s.H.get('nose_round', 1.); u = s.u
        if k <= 0: return
        m = np.abs(s.ph) < 30; y0 = float(s.H['marks'].get('nose_tip_y', s.H['marks']['nose_y'])); w = np.abs(s.Y - y0) < 70 * u; i = np.flatnonzero(w)[np.argmax((s.R * np.cos(np.radians(s.ph)))[w][:, m].max(1))]; dy, dp = np.median(np.diff(s.Y)), np.median(np.diff(s.ph)); B = cv2.GaussianBlur(s.R.astype('float32'), (0, 0), sigmaX=3.2 * k / dp, sigmaY=9. * u * k / dy, borderType=cv2.BORDER_REPLICATE).astype(float); q = np.exp(-(((s.Y[:, None] - s.Y[i]) / (26 * u)) ** 2 + (s.ph[None] / 13.) ** 2) ** 1.5); s.R = s.R * (1 - q) + B * q
    def fitjaw(s):
        """あごの先の丸みを、絵のあごの線に合わせる。下の行ほど幅が合わなくなるので、行ごとに横幅を絵へそろえる"""
        J = np.array(s.C['jaw']) - [CX, 0]; b = J[:, 1].argmax(); s.chin = min(s.chin, float(J[b, 1]) + 1.5); t = np.radians(s.ph); top = J[:, 1].min() + 4; Lx, Rx = J[J[:, 0] > J[b, 0]], J[J[:, 0] <= J[b, 0]]; f = lambda Q, y: float(np.interp(y, np.sort(Q[:, 1]), Q[np.argsort(Q[:, 1]), 0])); cx = J[b, 0]
        y0 = min(np.mean([s.C['eye'][e]['iris'][1] for e in 'LR']) + 62 * s.u, top - 60 * s.u)
        kt = None
        for i, y in sorted(enumerate(s.Y), key=lambda v: (v[1] < top, abs(v[1] - top))):   # あごの線が見えている所から始め、その倍率を上のほおへ弱めながら続ける
            w0 = SM((y - y0) / (90 * s.u))   # 耳の側がほおより広いと、あごの線が内がわに二重に出る。70度の所の幅までにおさえる
            if w0 > 0: c_ = 1.035 * np.interp(70., s.ph, s.R[i]) * np.sin(np.radians(70)), 1.035 * np.interp(-70., s.ph, s.R[i]) * np.sin(np.radians(70)); q_ = np.abs(s.R[i] * np.sin(t)); m_ = np.where(t > 0, *c_); f_ = np.where((np.abs(s.ph) > 70) & (q_ > m_), m_ / np.maximum(q_, 1), 1.); s.R[i] *= 1 - (1 - f_) * w0
            if y < y0: continue
            x, z = s.Xc + s.R[i] * np.sin(t), s.Z0 - s.R[i] * np.cos(t); e = np.clip(y, top, s.chin - .5); mid = s.Xc + (cx - s.Xc) * SM((max(y, top) - top) / (s.chin - top)); kl, kr = (f(Lx, e) - mid) / max(x.max() - mid, 1), (mid - f(Rx, e)) / max(mid - x.min(), 1); kt = kt or (kl, kr); kl, kr = (kl, kr) if y >= top else kt; w = SM((y - y0) / (top - y0)) if y < top else 1.; k = 1 + (np.clip(np.where(x > mid, kl, kr), .12, 1.035) - 1) * w; x2 = mid + (x - mid) * k; kz = np.minimum(k, 1) ** .3; z2 = s.Z0 + (z - s.Z0) * np.where(np.abs(s.ph) < 90, kz, 1); a = np.degrees(np.unwrap(np.arctan2(x2 - s.Xc, s.Z0 - z2))); r = np.hypot(x2 - s.Xc, z2 - s.Z0); o = np.argsort(a); s.R[i] = np.interp(s.ph, a[o], r[o])
    def widen(s):
        """ほおの横幅を、正面の絵で見えている肌の幅まで広げる（耳が見える髪型だけ）。動画から読んだ面は髪に隠れた所がやせやすく、せまいと、まつげの先が顔の外に浮き、ほおと耳のあいだが空く。
        合わない時は head.json の "cheek": [[高さ, 顔の中心からの横幅], …]"""
        if s.ear is None: return
        u = s.u; art = cv2.imread(s.W + '/art.png').astype('float32'); L = gb(art, 1.) @ LUM; lo, hi = s.lay['haircol'] @ LUM, s.lay['skincol'] @ LUM; J = np.array(s.C['jaw']) - [CX, 0]; top = J[:, 1].min(); jw = .5 * (J[J[:, 0] > 0][J[J[:, 0] > 0][:, 1].argmin(), 0] - J[J[:, 0] < 0][J[J[:, 0] < 0][:, 1].argmin(), 0]); ye = np.mean([s.C['eye'][e]['iris'][1] for e in 'LR']); ys = np.arange(ye + 50 * u, top - 4 * u, 4.); W_ = []
        for y in ys:
            r = L[int(y)] < lo + .62 * (hi - lo); c = int(CX + s.fx); g = [np.flatnonzero(r[c + int(150 * u):]), np.flatnonzero(r[:c - int(150 * u)][::-1])]; W_.append(max([v[0] + 150 * u for v in g if len(v)] or [np.nan]))
        W_ = np.array(W_, float); ok = np.isfinite(W_) & (W_ < 330 * u)
        if ok.sum() < 8: return
        w = np.interp(ys, ys[ok], W_[ok]); w = np.maximum.accumulate(cv2.medianBlur(w[None].astype('float32'), 5)[0][::-1])[::-1]; w = smooth1(w, 4); Tb = np.array(s.H.get('cheek', np.r_[np.c_[ys, w][::max(1, len(ys) // 8)], [[top, jw]]]), float); Tb = Tb[np.argsort(Tb[:, 0])]; print('cheek half width (height, width)', Tb.round().astype(int).tolist()); t = np.radians(s.ph); a = np.abs(s.ph)
        for i, y in enumerate(s.Y):
            q = np.interp(y, *Tb.T) + 1.5 * u; k = SM((y - ye + 60 * u) / (60 * u)) * (1 - SM((y - top + 10 * u) / (30 * u))); x, z = s.R[i] * np.sin(t), s.R[i] * np.cos(t); m = (a > 66) & (a < 90); f = np.where(t > 0, q / x[m & (t > 0)].max(), q / -x[m & (t < 0)].min()); v = np.radians(np.arange(20, 72, 4.)); x0 = np.abs(x); hs = {g: np.array([(x0 * np.cos(q_) + z * np.sin(q_))[(np.sign(t) == g) & (a < 90)].max() for q_ in v]) for g in (1, -1)}; x = x * (1 + (np.clip(f, 1, 1.3) - 1) * SM((a - 56) / 20.) * k); lim = np.where(t > 0, ((hs[1][:, None] - np.abs(x)[None] * np.cos(v)[:, None]) / np.sin(v)[:, None]).min(0), ((hs[-1][:, None] - np.abs(x)[None] * np.cos(v)[:, None]) / np.sin(v)[:, None]).min(0)); z = np.where((a > 40) & (a < 90), np.minimum(z, np.maximum(lim, 20 * u)), z);   # 広げた角が、ななめから見た輪郭より外へ出ないように奥へ下げる
            b = np.degrees(np.arctan2(x, z)); r = np.hypot(x, z); o = np.argsort(b); s.R[i] = np.interp(s.ph, b[o], r[o])   # 奥行きは変えず、横へだけ広げる（半径ごと広げると、前髪より前へ出る）
        B_ = cv2.GaussianBlur(s.R.astype('float32'), (0, 0), sigmaX=1e-3, sigmaY=11 * u / np.median(np.diff(s.Y)), borderType=cv2.BORDER_REPLICATE).astype(float); s.R = s.R + (B_ - s.R) * SM((a - 58) / 14.)[None] * (SM((s.Y - ye + 40 * u) / (40 * u)) * (1 - SM((s.Y - top + 20 * u) / (30 * u))))[:, None]   # 行ごとの読みのばらつきをならす
    def front(s, y, sg):
        """正面の絵でなぞった、ほおからあごまでの線（真ん中）の、顔の中心からの横幅"""
        if not hasattr(s, 'fr_'):
            s.fr_ = {}; J = np.array(s.C['jaw']) - [CX, 0]
            for e, g in (('L', 1), ('R', -1)): q = np.array(s.C['cheek'][e]) - [CX, 0]; j = J[(J[:, 0] - s.fx) * g > 0]; j = j[np.argsort(j[:, 1])]; q = q[q[:, 1] < j[0, 1] - 1]; q = q[np.argsort(q[:, 1])]; j = j.copy(); j[:, 0] -= (j[0, 0] - q[-1, 0] - (q[-1, 0] - q[-6, 0]) / (q[-1, 1] - q[-6, 1]) * (j[0, 1] - q[-1, 1])) * (1 - SM((j[:, 1] - j[0, 1]) / (50 * s.u))); q = np.r_[q, j]; yy = np.arange(q[0, 1], q[-1, 1], 1.); w = np.interp(yy, q[:, 1], (q[:, 0] - s.fx) * g); s.fr_[g] = yy, w + (smooth1(w, 5.) - w) * (1 - SM((yy - s.chin + 90 * s.u) / (40 * s.u)))   # 2本のつなぎ目の段をならす
        return np.interp(y, *s.fr_[sg])
    def fitfront(s):
        """正面から見た左右のふちを、行ごとに、絵でなぞった線へぴったり合わせる。横へだけ動かし、ななめから見た外形より外へ出る分は奥へ下げる"""
        if 'cheek' not in s.C: return
        u = s.u; ye = np.mean([s.C['eye'][e]['iris'][1] for e in 'LR']); t = np.radians(s.ph); a = np.abs(s.ph); v = np.radians(np.arange(20, 72, 4.)); f0 = a < 90; yr = max(np.array(s.C['eye'][e]['ring'])[:, 1].max() for e in 'LR') + 6 * u   # 目の高さでは広げない（目じりのまつ毛が埋もれる）
        for i, y in enumerate(s.Y):
            k = SM((y - ye + 50 * u) / (60 * u))
            if k <= 0 or y > s.chin - 14 * u: continue
            x, z = s.Xc + s.R[i] * np.sin(t) - s.fx, s.R[i] * np.cos(t); x1 = x.copy(); z1 = z.copy()
            for g in (1, -1):
                m = np.sign(t) == g; q = float(s.front(y, g)) - 1.3 * u; f = 1 + (np.clip(q / (x[m & f0] * g).max(), .75, 1.3) - 1) * k; x1[m] = x[m] * (1 + (f - 1) * SM((a[m] - 34) / 34.)); k2 = SM((a[m] - 60) / 14.) * SM((y - yr) / (50 * u)) * f0[m]; x1[m] = x1[m] * (1 - k2) + g * q * k2; hs = np.array([(np.abs(x) * np.cos(b) + z * np.sin(b))[m & f0].max() for b in v]); lim = ((hs[:, None] - np.abs(x1[m])[None] * np.cos(v)[:, None]) / np.sin(v)[:, None]).min(0); z1[m] = np.where((a[m] > 40) & (a[m] < 90), z[m] + (np.minimum(z[m], np.maximum(lim, 14 * u)) - z[m]) * (1 - SM((y - s.chin + 120 * u) / (90 * u))), z[m])
                j = np.flatnonzero(m & f0 & (a > 30)); j = j[np.argsort(a[j])]; x1[j] = g * np.maximum.accumulate(x1[j] * g); z1[j] = np.minimum.accumulate(z1[j])   # 面が折り返すと、裏返した線の面が、ほおの上に短い線になって出る
            b = np.degrees(np.arctan2(x1 + s.fx - s.Xc, z1)); r = np.hypot(x1 + s.fx - s.Xc, z1); o = np.argsort(b, kind='stable'); s.R[i] = np.interp(s.ph, b[o], r[o])
        B = cv2.GaussianBlur(s.R.astype('float32'), (0, 0), sigmaX=1e-3, sigmaY=9 * u / np.median(np.diff(s.Y)), borderType=cv2.BORDER_REPLICATE).astype(float); s.R = s.R + (B - s.R) * SM((a - 44) / 14.)[None] * (SM((s.Y - ye + 40 * u) / (40 * u)) * (1 - SM((s.Y - s.chin + 90 * u) / (40 * u))))[:, None]
        for g in (1, -1):   # 仕上げ: 正面から見た横の位置が、奥へ行くほど内へ戻らないようにする
            j = np.flatnonzero((s.ph * g > 38) & (a < 89)); j = j[np.argsort(a[j])]; w = s.Y > yr
            for p, q in zip(j[:-1], j[1:]): r = (s.R[:, p] * np.sin(np.radians(a[p])) + .2) / np.sin(np.radians(a[q])); s.R[:, q] = np.where(w, np.maximum(s.R[:, q], r), s.R[:, q])
    def setS(s):
        t = np.radians(s.ph); X = s.Xc + s.R * np.sin(t); Z = s.Z0 - s.R * np.cos(t); s.x = np.arange(-340, 341.); s.y = np.arange(s.Y[0], s.Y[-1] + 1.); f = np.abs(s.ph) <= 88; M = np.stack([np.interp(s.x, X[i][f], Z[i][f]) for i in range(len(s.Y))]); M = np.stack([np.interp(s.y, s.Y, M[:, q]) for q in range(M.shape[1])], 1); s.S_ = cv2.GaussianBlur(M.astype('float32'), (0, 0), 1.2)
    def S(s, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        if not x.size: return np.zeros(x.shape)
        q = lambda v: np.pad(v.ravel(), (0, -v.size % 2048)).reshape(-1, 2048).astype('float32'); return cv2.remap(s.S_, q(x + 340), q(y - s.y[0]), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).ravel()[:x.size].reshape(x.shape).astype(float)
    def under(s, X, Y):
        """正面から見て、髪のすぐ裏の奥行き（髪がない所は、制限なし）"""
        f = s.W + '/hair.npz'
        if not os.path.exists(f): return np.full(X.shape, -1e4)
        d = np.load(f); G, A = d['G'], d['A']; nv, nu = G.shape[:2]; i, j = np.meshgrid(np.arange(nv), np.arange(nu), indexing='ij'); al = cv2.dilate((A > .5).astype('uint8'), np.ones((9, 9), 'uint8')); on = al[(i * (A.shape[0] - 1) / (nv - 1)).astype(int), (j * A.shape[1] / nu).astype(int) % A.shape[1]] > 0; k = (G[..., 2] < d['O'][2] - 40 * s.u) & (np.abs(G[..., 0]) < 300)
        M = np.full(X.shape, -1e4); T = strip_grid(nv, nu); T = T[k.ravel()[T].all(1) & on.ravel()[T].any(1)]; V = G.reshape(-1, 3)
        for t in V[T]:   # 三角形ごとに、奥行きを平面で入れる。重なる所は奥のほう
            x0, x1 = np.searchsorted(s.x, [t[:, 0].min(), t[:, 0].max() + 1]); y0, y1 = np.searchsorted(s.y, [t[:, 1].min(), t[:, 1].max() + 1])
            if x1 > x0 and y1 > y0: M[y0:y1, x0:x1] = np.maximum(M[y0:y1, x0:x1], t[:, 2].max())
        return np.where(M > -9e3, M + 7 * s.u, M)
    def glabella(s, P):
        """まゆとまゆの間の点。前髪でかくれて動画から読めないので、左右のまゆ頭の奥行きを、まっすぐつなぐ。何もしないと、まゆだけが前へ出て、間に溝が残る"""
        top = min(s.ring[e][:, 1].min() for e in 'LR') - 12 * s.u; R = []
        for sg in (1, -1): q = P[(P[:, 1] < top) & ((P[:, 0] - s.fx) * sg > 0)]; R += [q[np.argsort(np.abs(q[:, 0] - s.fx))[:3]].mean(0)] if len(q) > 5 else []
        return np.zeros((0, 3)) if len(R) < 2 else R[0] + (R[1] - R[0]) * np.linspace(.12, .88, 9)[:, None]

    def dent(s):
        """目頭を、瞳の内がわのはしと同じ奥行きまで引っこめ、目じりは奥へ回りこませる。真横から見た時に、瞳より前に白目が残るのを防ぐ。正面の見た目は変わらない"""
        u = s.u; X, Y = np.meshgrid(s.x, s.y); S0 = s.S_.copy(); D = np.zeros(X.shape); f = s.fx
        for e in 'LR':
            sg = 1 if e == 'L' else -1; c, _, (a, c2) = getattr(s, 'E' + e); ring = s.ring[e]; y0, y1 = ring[:, 1].min(), ring[:, 1].max(); q = (X - f) * sg; b = a + 30 * u; lim = s.S(np.full(X.shape, f + sg * b), Y); d = np.where(q < b, lim - S0, 0); corner = s.S(f + sg * a, s.y); d = np.where(q < a, (s.S(f + sg * np.full(len(s.y), b), s.y) - corner)[:, None] * SM((q - (a - 62 * u)) / (62. * u)), d); D = np.maximum(D, np.clip(d, 0, None) * SM((Y - y0 + 14 * u) / (40. * u)) * (1 - SM((Y - y1 - 8 * u) / (46. * u))) * (q > 0))
            D = D + 18 * u * SM((q - (c2 - 60 * u)) / (52. * u)) * (1 - SM((q - (c2 - 4 * u)) / (30. * u))) * SM((Y - y0 + 34 * u) / (50. * u)) * (1 - SM((Y - y1 + 8 * u) / (36. * u)))
        D = cv2.GaussianBlur(D.astype('float32'), (0, 0), 4. * u); s.S_ = S0 + D
        if s.H.get('depth'):   # 動画で読んだ目と眉の奥行き [x, y, z]。左右の読みをならして、目のまわりの面をそこへ寄せる。決め打ちで目じりを奥へ回すと、横を向くほど黒目が耳の側へ流れ、奥の目が隠れる
            P = np.array(s.H['depth'], float); P = np.r_[P, s.glabella(P)]; r = P[:, 2] - s.S(P[:, 0], P[:, 1]); Q = np.r_[np.c_[P[:, 0] - f, P[:, 1]], np.c_[f - P[:, 0], P[:, 1]]]; r = np.r_[r, r]; w = np.exp(-((X[..., None] - f - Q[:, 0]) ** 2 + (Y[..., None] - Q[:, 1]) ** 2) / (2 * (17. * u) ** 2)); n = w.sum(-1); D1 = (w @ r) / np.maximum(n, 1e-6) * SM(n / 1.2); D = D + np.maximum(D1, np.minimum(s.under(X, Y) - S0 - D, 0)); D = cv2.GaussianBlur(D.astype('float32'), (0, 0), 4. * u); s.S_ = S0 + D   # 前髪がかかる所は、髪の裏より前へは出さない
        if s.H.get('depth'):   # 目じりの下: 目に合わせて動かした分を、ほおへ長くなだらかに消す。目のすぐ下で終えると、斜めの外形で、ほおが段になって張り出す
            for e in 'LR':
                sg = 1 if e == 'L' else -1; c2 = getattr(s, 'E' + e)[2][1]; y1 = s.ring[e][:, 1].max() - 14 * u; i = int(np.clip(np.searchsorted(s.y, y1), 0, len(s.y) - 1)); k = SM(((X - f) * sg - c2 + 62 * u) / (40. * u)) * (Y > y1); D = D * (1 - k) + D[i][None] * (1 - SM((Y - y1) / (150. * u))) * k
            D = cv2.GaussianBlur(D.astype('float32'), (0, 0), 3. * u); s.S_ = S0 + D
        y, ph = np.meshgrid(s.Y, s.ph, indexing='ij'); t = np.radians(ph); r = s.R.copy(); o = lambda A, x: cv2.remap(A.astype('float32'), (x + 340).astype('float32'), (y - s.y[0]).astype('float32'), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(float); x0, z0 = s.Xc + r * np.sin(t), s.Z0 - r * np.cos(t); e0 = z0 - o(S0, x0); lo, hi = r - 60 * u, r + (15. if not s.H.get('depth') else 60. * u)
        for _ in range(26): n = (lo + hi) / 2; k = s.Z0 - n * np.cos(t) - o(s.S_, s.Xc + n * np.sin(t)) - e0 > 0; lo = np.where(k, n, lo); hi = np.where(k, hi, n)
        s.R = np.where((np.abs(ph) < 88) & (np.abs(o(D, x0)) + np.abs(o(D, s.Xc + n * np.sin(t))) > .02), n, r)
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
        box.append((s.lmx - s.lhw - 42 * u, s.lmx + s.lhw + 42 * u, s.lip(s.lmx) - 50 * u, s.lip(s.lmx) + 54 * u)); nx = s.fx; box.append((nx - 60 * u, nx + 60 * u, box[0][2], box[2][2])); xm = np.abs(s.R * np.sin(np.radians(s.ph)))[:, np.abs(s.ph) <= 90].max(1); yr = max(s.ring[e][:, 1].max() for e in 'LR'); ok = lambda x, y: np.abs(x - s.Xc) < (.90 - .15 * SM((y - yr - 4 * u) / (22 * u))) * np.interp(y, s.Y, xm); inbox = lambda x, y: ok(x, y) & np.any([(x > a) & (x < b) & (y > c) & (y < d) for a, b, c, d in box], 0); st = 5.6 * u; fr = []
        for i, (a, b, c, d) in enumerate(box):
            A, B = np.meshgrid(np.arange(a, b + .1, st), np.arange(c, d + .1, st)); A = A + (np.arange(len(A))[:, None] % 2) * st / 2; p = np.c_[A.ravel(), B.ravel()]
            for a2, b2, c2, d2 in box[:i]: p = p[~((p[:, 0] > a2 - 3) & (p[:, 0] < b2 + 3) & (p[:, 1] > c2 - 3) & (p[:, 1] < d2 + 3))]
            fr.append(p)
        fr = np.concatenate(fr); fr = fr[ok(fr[:, 0], fr[:, 1])]; ring = {e: resample(s.ring[e], 5. * u) for e in 'LR'}; lx = np.linspace(s.lmx - s.lhw, s.lmx + s.lhw, 33); con = np.concatenate([ring['L'], ring['R'], np.c_[lx, s.lip(lx)]]); fr = fr[cKDTree(con).query(fr)[0] > 4.4 * u]; pf = np.concatenate([con, fr]); phf = s.phi(pf[:, 0], pf[:, 1])
        g = np.r_[np.arange(-180, -62, 6.), np.arange(-60, 60.1, 3.), np.arange(66, 180.1, 6.)]; cap = 5; yy = np.r_[np.linspace(ytop, s.Y[0] - 8, 14), np.arange(s.Y[0], chin - 46, 10.), np.arange(chin - 40, chin - 3, 5.), chin, chin + 12 * np.arange(1, cap + 1)]; a, b = np.meshgrid(g, yy); a, b = a.ravel(), b.ravel(); x = s.pos(a, b, s.rad(np.clip(a, -100, 100), np.clip(b, s.Y[0], chin)))[:, 0]; k = ~((np.abs(a) < 88) & inbox(x, b)); a, b = a[k], b[k]; k = cKDTree(np.c_[phf * K, pf[:, 1]]).query(np.c_[a * K, b])[0] > 4.5; ph, y = np.r_[phf, a[k]], np.r_[pf[:, 1], b[k]]; nc = 0
        if s.jcurve is not None:
            C = s.jcurve; cp = np.degrees(np.arctan2(C[:, 0] - s.Xc, s.Z0 - C[:, 2])); m = np.r_[0, np.cumsum(np.hypot(np.diff(cp) * K, np.diff(C[:, 1])))]; g = np.linspace(0, m[-1], int(m[-1] / (4.5 * u)) + 1); C = np.stack([np.interp(g, m, C[:, i]) for i in range(3)], 1); cp = np.interp(g, m, cp); far = np.r_[np.ones(len(pf), bool), cKDTree(np.c_[cp * K, C[:, 1]]).query(np.c_[ph[len(pf):] * K, y[len(pf):]])[0] > 5.5 * u]; ph, y = np.r_[ph[far], cp], np.r_[y[far], C[:, 1]]; nc = len(C)
        if nc and s.far is not None:   # 絵のあごの線より下へ出て、上へ押し戻される点は、となりの三角と折り重なるので使わない
            Cj = s.jcurve; q = np.degrees(np.arctan2(Cj[:, 0] - s.Xc, s.Z0 - Cj[:, 2])); o = np.argsort(q); V = s.surface(ph, y, back, chin, cap); J = np.array(s.C['jaw']) - [CX, 0]; oj = np.argsort(J[:, 0]); up = np.interp(ph, q[o], Cj[o, 1]) - y; bad = (np.abs(ph) < 84) & (y < chin - .5) & (up > 0) & ((V[:, 1] < y - .3) | (np.abs(V[:, 0] - Cj[int(Cj[:, 1].argmax()), 0]) > np.interp(y, np.sort(Cj[:, 1]), np.abs(Cj[:, 0] - Cj[int(Cj[:, 1].argmax()), 0])[np.argsort(Cj[:, 1])]) + 3 * u) & (up < 30 * u)); bad[:len(pf)] = False; bad[-nc:] = False; ph, y = ph[~bad], y[~bad]; print('folded points removed', int(bad.sum()))
        V = s.surface(ph, y, back, chin, cap); V[:len(pf), 0] = pf[:, 0]; V[:len(pf), 2] = s.S(pf[:, 0], pf[:, 1])
        if nc: V[-nc:] = C
        if nc and s.far is not None: s.jrow = np.arange(len(V) - nc, len(V)); s.jpar = ph[-nc:].copy(), y[-nc:].copy(); s.tipfit(V, ph, y, nc)
        if nc and s.far is not None:   # あごの線より下（裏）の面は、線より内に収める。外へふくらむと、ななめで線を隠して欠けさせる
            o = np.argsort(s.jpar[0]); C = V[-nc:]; dn = y - np.interp(ph, s.jpar[0][o], s.jpar[1][o]); rj = np.interp(ph, s.jpar[0][o], np.hypot(C[:, 0] - s.Xc, C[:, 2] - s.Z0)[o]); r = np.hypot(V[:, 0] - s.Xc, V[:, 2] - s.Z0); g = np.where((dn > .5) & (np.abs(ph) < 100), np.minimum(1, np.maximum(rj - .8 * dn, 1) / np.maximum(r, 1e-6)), 1); g = 1 - (1 - g) * (1 - SM((np.abs(ph) - 80) / 20.)); g[:len(pf)] = 1; g[-nc:] = 1; V[:, 0] = s.Xc + (V[:, 0] - s.Xc) * g; V[:, 2] = s.Z0 + (V[:, 2] - s.Z0) * g
        T = Delaunay(np.c_[ph * K, y]).simplices; c = V[T][:, :, :2].mean(1); fz = (np.abs(ph[T]) < 88).all(1); hole = np.zeros(len(T), bool)
        for e in 'LR': hole |= fz & inside(ring[e], c[:, 0], c[:, 1])
        T, c = T[~hole], c[~hole]; p = np.stack([ph[T] * K, y[T]], -1); e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]; cr = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]; k = np.abs(cr) > 1e-3; T, c, cr = T[k], c[k], cr[k]; T = np.where((cr > 0)[:, None], T[:, ::-1], T); nr = len(ring['L']) + len(ring['R']); L = np.arange(nr + 1, nr + 32); low = np.isin(T, L).any(1) & (c[:, 1] > s.lip(c[:, 0])); mp = np.arange(len(V)); mp[L] = len(V) + np.arange(31); T[low] = mp[T[low]]; side = np.zeros(len(V) + 31); side[L] = -1; side[len(V):] = 1; V = np.r_[V, V[L]]; ph = np.r_[ph, ph[L]]; y = np.r_[y, y[L]]
        if nc and s.far is not None:   # あごの線のすぐ上の面を軽くならす（でこぼこがあると、外の線が手前の面の上に毛羽になって出る）
            o = np.argsort(s.jpar[0]); up = np.interp(ph, s.jpar[0][o], s.jpar[1][o]) - y; k = (up > .5) & (np.abs(ph) < 100) & (y < chin); k[:len(pf)] = False; f_ = (.6 * (1 - SM((up - 22 * u) / (16 * u))) * k)[:, None]; e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); e = np.r_[e, e[:, ::-1]]; cn = np.maximum(np.bincount(e[:, 0], minlength=len(V)), 1)
            for _ in range(6): V = V + f_ * (np.stack([np.bincount(e[:, 0], V[e[:, 1], i], len(V)) for i in range(3)], 1) / cn[:, None] - V)
        n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); q = (np.abs(ph[T]).max(1) < 40) & (y[T].mean(1) < chin - 60); T = T if n[q][:, 2].sum() < 0 else T[:, ::-1]; return dict(V=V, T=T, ph=ph, y=y, side=side, lip=np.r_[nr, L, nr + 32])
    def surface(s, ph, y, back, chin, cap=5):
        ph, y = np.asarray(ph, float), np.asarray(y, float); yc = np.minimum(y, chin); yf = np.maximum(yc, s.Y[0]); k0 = SM((yc - np.mean([s.C['eye'][e]['iris'][1] for e in 'LR']) + 50 * s.u) / (60 * s.u)) if s.edge and 'cheek' in s.C else 0.; w = SM((np.abs(ph) - 74 - 12 * k0) / 26.); Rf = s.rad(np.clip(ph, s.ph[0], s.ph[-1]), yf); Rb = back(ph, yc); up = y < s.Y[0]; Rf = np.where(up, Rf * np.clip(back(ph, yc) / np.maximum(back(ph, np.full(len(y), s.Y[0])), 1), 0, 1), Rf); R = Rf * (1 - w) + Rb * w; R = s.inner(s.flat(R, ph, yc), ph, yc) if s.edge else R; R = R + s.earbump(ph, y); V = s.pos(ph, yc, R); f = np.clip((y - chin) / (12 * cap), 0, 1); q = 1 - .45 * f; k = 1. if s.H.get('jaw_rise', 125.) > 0 else q; V[:, 0] = s.Xc + (V[:, 0] - s.Xc) * k; V[:, 2] = s.Z0 + 30 * s.u + (V[:, 2] - s.Z0 - 30 * s.u) * k; V[:, 1] = yc; J = np.array(s.C['jaw']) - [CX, 0]; o = np.argsort(J[:, 0]); m = (np.abs(ph) < 80) & (V[:, 0] > J[:, 0].min()) & (V[:, 0] < J[:, 0].max()); V[m, 1] = np.minimum(V[m, 1], np.interp(V[m, 0], J[o, 0], J[o, 1]) + 1.); return s.jawline(V, ph, yc, f)   # あごの先のすみが、絵の線より下へ角ばって出ないようにする
    def corner(s):
        c = s.table(); J = s.H.get('jaw_line', s.C.get('jawline')); return s.traced(c, J) if J else lambda y, ph=1.: c(y)
    def table(s):
        """あごの角の線: 耳たぶから先までの高さ（0〜1）→ 向きの角度。ほおの横は、この角度まで平らに奥へ続き、そこから下と奥は影になる。
        合わない時は head.json の "jaw_corner": [[高さ（絵の画素）, 角度], …] に、ななめ45〜80度のコマで読んだ値を書く（ruler.py。横 = X*cos + Z*sin を2つの向きで解く）"""
        lobe, c = s.earbox()[2], s.chin; T = s.H.get('jaw_corner')
        if isinstance(T, list): q = np.array(sorted(T), float); return pc(q[:, 0], q[:, 1])
        if s.ear is not None and 'notch' in s.ear and np.isfinite(s.ear['notch']).all():   # 耳たぶの付け根が見えている: 線はそこから始まる。奥行きは、正面での横幅と、切り出したコマでの横位置から出す
            k = float(s.ear['s']); U, yn = s.ear['notch'] * k; q = float(s.ear['a']); x = float(s.front(yn, int(s.ear['side']))); z = (U - x * np.cos(q)) / np.sin(q); an = float(np.degrees(np.arctan2(x, s.Z0 - z))); t = np.array([-.37, -.05, 0, .23, .48, .65, .745, .83, .865, .90, .935, .955, .967, .98, 1.1]); v = np.array([112, 109, 104, 104, 105.5, 105, 98, 82, 72, 57, 36, 22, 11, 4, 1.]); v = v + (np.clip(an, 90, 126) - 102) * (1 - SM((t - .3) / .45)); print('jaw line starts at height', round(yn), 'angle', round(an, 1)); return pc(yn + t * (c - yn), v)
        t = np.array([-.37, 0, .23, .48, .65, .745, .83, .865, .90, .935, .955, .967, .98, 1.1]); return pc(lobe + t * (c - lobe), np.array([112, 104, 104, 105.5, 105, 98, 82, 72, 57, 36, 22, 11, 4, 1.]))
    def traced(s, top, J):
        """jaw.py が動画からなぞったあごの線 {"L": [[横, 高さ, 奥], …], "R": …}（絵の画素）を、左の耳たぶの下→あごの先→右の耳たぶの下の1本の曲線にする。左右は別々のまま（絵のあごは左右で少し違う）
        返す: 高さと側（ph の符号）→ 向きの角度"""
        from scipy.interpolate import splprep, splev
        if isinstance(J, list): J = dict(L=J, R=[[-x, y, z] for x, y, z in J])   # 左右同じ1本の線でも書ける
        s.jang = lambda y, ph=1.: top(y); n = s.ear is not None and 'notch' in s.ear and np.isfinite(s.ear['notch']).all(); y0 = float(s.ear['notch'][1] * s.ear['s']) if n else min(s.earbox()[2], min(np.array(J[e])[:, 1].min() for e in 'LR') - 30 * s.u); a = float(top(y0)); ja = np.array(s.C['jaw'], float); cx = ja[ja[:, 1].argmax(), 0] - CX; E = s.surface([a, -a, float(s.phi(cx, s.chin - 1))], [y0, y0, s.chin - 1], s.back, s.chin); E[2] = J.get('tip', [cx, s.chin - 1, E[2, 2]])   # 上のはし = 耳たぶの付け根
        q = {e: np.array(J[e], float) for e in 'LR'}; q = {e: v[np.argsort(-v[:, 1])] for e, v in q.items()}; P = np.r_[E[:1], q['L'][::-1], E[2:], q['R'], E[1:2]]; w = np.r_[12., np.ones(len(q['L'])), 12., np.ones(len(q['R'])), 12.]; t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        k, _ = splprep(P.T, w=w, u=t, s=len(P) * float(s.H.get('jaw_smooth', 9.))); C = s.jcurve = np.array(splev(np.linspace(0, t[-1], 800), k)).T; m = int(C[:, 1].argmax()); fr, fa, lo = {}, {}, []
        for g, i in ((1, slice(0, m)), (-1, slice(m, None))): y = C[i, 1]; C[i, 0] += (g * s.front(y, g) + s.fx - C[i, 0]) * (1 - SM((y - s.chin + 34 * s.u) / (24 * s.u)))   # 横は、どの高さでも正面の絵の線の上（内へ入ると、正面で線が二重になる）
        if s.far is not None: ph = np.degrees(np.arctan2(C[:, 0] - s.Xc, s.Z0 - C[:, 2])); C[:, 2] -= s.far(ph, C[:, 1]) / np.maximum(np.cos(np.radians(ph)), .4) * (1 - SM((np.abs(ph) - 45) / 25.)); C[:, 2] = smooth1(C[:, 2], 28 * s.u / max(float(np.linalg.norm(np.diff(C, axis=0), axis=1).mean()), .1))   # 先に近い所では、この線が奥の輪郭にもなる
        for g, c in ((1, C[:m + 1]), (-1, C[m:])): c = c[np.argsort(c[:, 1])]; y = c[:, 1] + np.arange(len(c)) * 1e-6; x = np.maximum((c[:, 0] - s.Xc) * g, 0); fr[g] = pc(y, np.hypot(x, c[:, 2] - s.Z0)); fa[g] = pc(y, np.degrees(np.arctan2(x, s.Z0 - c[:, 2]))); lo.append(y[0])
        s.jlo = max(lo); side = lambda f: lambda y, ph=1.: np.where(np.asarray(ph) >= 0, f[1](y), f[-1](y)); s.jr = side(fr); return side(fa)
    def flat(s, R, ph, y):
        """正面の輪郭の横幅のまま、あごの角まで奥へ続ける"""
        u = s.u; lobe = s.earbox()[2]; a = np.abs(ph); yy = np.clip(y, s.Y[0], min(s.chin, s.Y[-1])); X = np.max([s.rad(np.where(ph < 0, -v, v), yy) * np.sin(np.radians(v)) for v in (75., 80., 85.)], 0); low = SM((y - lobe + 115 * u) / (60 * u)); k0 = low
        if 'cheek' in s.C: ye = np.mean([s.C['eye'][e]['iris'][1] for e in 'LR']); X = np.where(ph > 0, s.front(yy, 1) + (s.fx - s.Xc), s.front(yy, -1) - (s.fx - s.Xc)) - 1.3 * u; k0 = SM((y - ye + 50 * u) / (60 * u))   # 目の高さから下は、絵でなぞった線の幅のまま
        X = X * (1 - .02 * SM((a - 82) / 16.)); aj = np.maximum(s.jang(y, ph), 76.); q = X / np.sin(np.radians(np.clip(a, 60, aj))); w = SM((a - aj) / 18.); b = np.minimum(q * .92, np.interp(a, [105, 124, 140, 150, 180], np.array([125, 115, 98, 84, 60]) * u)); q = q * (1 - w) + (b * low + R * (1 - low)) * w; k = k0 * SM((a - (78 if s.far is None else 85)) / 8.); Q = R * (1 - k) + q * k
        if s.jr is None: return Q
        ac = s.jang(y, ph); r0 = s.base(ac * (np.sign(ph) + (ph == 0)), y); e = SM((y - s.jlo) / (30 * u)); return Q + (s.jr(y, ph) - r0) * e * np.where(a < ac, SM((a - ac + 34) / 34.), 1 - SM((a - ac) / 60.))   # なぞった線を面が通るように、半径を寄せる
    def base(s, ph, y):
        jr, s.jr = s.jr, None; yf = np.maximum(y, s.Y[0]); w = SM((np.abs(ph) - 74 - 12 * ('cheek' in s.C)) / 26.); R = s.flat(s.rad(np.clip(ph, s.ph[0], s.ph[-1]), yf) * (1 - w) + s.back(ph, y) * w, ph, y); s.jr = jr; return R
    def inner(s, R, ph, y):
        """ほおの線よりうしろの面は、正面から見て、ほおの線の内がわに収める（外へ出ると、線の外に肌がはみ出して二重の輪郭になる。耳のふくらみは、このあとで足す）"""
        if 'cheek' not in s.C: return R
        u = s.u; a = np.abs(ph); ye = np.mean([s.C['eye'][e]['iris'][1] for e in 'LR']); k = SM((y - ye + 50 * u) / (60 * u)) * SM((a - 82) / 8.); q = np.where(ph > 0, s.front(y, 1) + (s.fx - s.Xc), s.front(y, -1) - (s.fx - s.Xc)) - 4.5 * u; m = np.maximum(q, 20 * u) / np.maximum(np.sin(np.radians(np.clip(a, 60, 179))), .05); return np.where(k > 0, R + (np.minimum(R, m) - R) * k, R)
    def jawline(s, V, ph, y, f):
        """あごの線を、あごの先から耳へ向かって後ろへ流す。動かすのは奥行きだけなので、正面から見た輪郭は絵のまま。線より後ろは、あごの裏の面として首へつなぐ
        （記入: jaw_rise = 真横で見て、耳の下であごの線が先より上がる量。u の倍数。0 = しない）"""
        u = s.u; h = s.H.get('jaw_rise', 125.) * u
        if s.edge:   # あごの角の表がある時は持ち上げない。先より下の段だけ、あごの裏として首へつなぐ
            n = s.neck(); t = np.radians(ph); N = np.c_[n['cx'] + .8 * n['rx'] * np.sin(t), np.full(len(y), s.chin - 58 * u), n['cz'] - .8 * n['rz'] * np.cos(t)]; V = V.copy(); V[:, 1] -= 3 * u * SM((np.abs(ph) - s.jang(y, ph)) / 8.) * (y > s.earbox()[2]); return V * (1 - f[:, None]) + N * f[:, None]
        if h <= 0: return V
        n = s.neck(); a = np.abs(ph); t = np.radians(ph); zf = s.Z0 - s.rad(np.zeros(len(y)), np.maximum(y, s.Y[0])); k = SM((y - s.chin + h * 1.25) / (h * 1.25)); lim = 1.25 - .93 * k; D = np.maximum(s.Z0 - zf, 1.); r = np.clip((V[:, 2] - zf) / D, 0, None)
        z = np.where(k > 0, zf + D * r / (1 + (r / lim) ** 5) ** .2, V[:, 2]); g = SM((a - 91) / 17.); V[:, 2] = z * (1 - g) + V[:, 2] * g; V[:, 1] -= g * np.maximum(y - s.chin + 62 * u, 0)
        # あごの裏: 先のふちから首の中まで
        q = f; N = np.c_[n['cx'] + .8 * n['rx'] * np.sin(t), np.full(len(y), s.chin - 58 * u), n['cz'] - .8 * n['rz'] * np.cos(t)]; return V * (1 - q[:, None]) + N * q[:, None]
    def earbox(s):
        if s.ear is not None: X, Z = s.ear['root'] * float(s.ear['s']); b = s.ear['box'] * float(s.ear['s']); return np.degrees(np.arctan2(X, -(Z - s.Z0))) + 8, b[2] + 6 * s.u, b[3] - 12 * s.u
        E = s.H.get('ear', {}); u = s.u; ey = np.mean([s.C['eye'][e]['iris'][1] for e in 'LR']); return E.get('ph', 108.), E.get('y0', ey + 4 * u), E.get('y1', s.H['marks']['nose_y'] + 52 * u)
    def earbump(s, ph, y):
        a = np.abs(ph); c, y0, y1 = s.earbox()
        if s.ear is None: v = np.clip(1 - ((y - (y0 + y1) / 2) / ((y1 - y0) / 2)) ** 2, 0, 1); return 26 * s.u * SM((a - c + 17) / 15.) * (1 - SM((a - c - 3) / 6.)) * np.sqrt(v)
        # 耳の部品があるとき: ほおの面を、耳の板の付け根までなめらかに運ぶ
        k = float(s.ear['s']); dx = np.interp(y, *(s.ear['lean'] * k).T); X, Z = s.ear['root'][0] * k + dx, s.ear['root'][1] * k - dx / np.tan(float(s.ear['a'])); f, r = np.degrees(np.arctan2(X, -(Z - s.Z0))), np.hypot(X, Z - s.Z0) - 2 * s.u; g = np.sign(ph) * f; w = SM((f - 74) / 26.); y_ = np.clip(y, s.Y[0], min(s.chin, s.Y[-1])); base = s.inner(s.flat(s.rad(np.clip(g, s.ph[0], s.ph[-1]), y_) * (1 - w) + s.back(g, y_) * w, g, y_), g, y_); v = SM((y - y0 + 64 * s.u) / (40 * s.u)) * (1 - SM((y - y1 + 44 * s.u) / (40 * s.u))); return np.maximum(r - base, 0) * v * SM((a - np.minimum(94, f - 8)) / np.maximum(f - np.minimum(94, f - 8), 6.)) * (1 - SM((a - f - 1) / 9.))

def resample(P, s): P = np.r_[P, P[:1]]; t = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; q = np.linspace(0, t[-1], int(t[-1] / s) + 1)[:-1]; return np.stack([np.interp(q, t, P[:, i]) for i in (0, 1)], 1)
def strip(m): i = np.arange(m - 1); return np.concatenate([np.stack([i, i + 1, i + m], 1), np.stack([i + 1, i + m + 1, i + m], 1)])

def paintskin(h, back, ytop, Tw=2560):
    """顔から頭の後ろまで一続きの絵。正面は選ばれた絵、横は動画のコマ、髪でかくれた所は暗いhair color（顔の範囲だけはskin color）"""
    H, u = h.H, h.u; chin = min(h.chin, h.Y[-1]); y1 = chin + 60; Th = int(round((y1 - ytop) * Tw / 2560)); T = (np.arange(Tw) + .5) / Tw * 360 - 180; yv = ytop + (np.arange(Th) + .5) / Th * (y1 - ytop); a, b = np.meshgrid(T, yv); step = 4; A, B = a[::step, ::step], b[::step, ::step]; P = h.surface(A.ravel(), B.ravel(), back, chin).reshape(*A.shape, 3).astype('float32'); P = cv2.resize(P, (Tw, Th), interpolation=cv2.INTER_LINEAR)
    # 口や鼻の細かい高さの差は S から直す
    skin = cv2.imread(h.W + '/skin.png').astype('float32'); fr = cv2.remap(skin, P[..., 0] + CX, P[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).clip(0, 255); F, M, ang = frames(H); from hair import sample
    j = np.abs(yv - H['marks']['nose_y']) < 60 * u; az = np.degrees(np.unwrap(np.arctan2(P[j][..., 0].mean(0), -P[j][..., 2].mean(0)))); # 見る向き = 頭の中心から見た方角
    Q = P.copy().astype(float); vid = np.concatenate([sample(F, ang, H['scale'], Q[:, i:i + 320], az[i:i + 320], Tw) for i in range(0, Tw, 320)], 1); hc, sk = h.lay['haircol'], h.lay['skincol']; lo, hi = hc @ LUM, sk @ LUM; L = gb(vid, 1.) @ LUM; dark = (L < lo + .5 * (hi - lo)).astype('uint8'); hr = cv2.dilate(cv2.morphologyEx(dark, cv2.MORPH_OPEN, el(int(13 * u) | 1)), el(int(9 * u) | 1)) > 0; rb = vid[..., 2] - vid[..., 0]; ok = ~hr & (vid[..., 2] > 60) & ((rb > .42 * (sk[2] - sk[0])) | (dark > 0)); at = np.abs(a); ok &= (at < 130) & (b < chin + 8); e0, e1 = h.earbox()[1:3]; ok &= ~((at > h.earbox()[0] - 9) & (b > e0 - 14 * u) & (b < e1 + 12 * u)) if h.ear is not None else True; ok &= ~((at > 72) & (b > e0 + .72 * (e1 - e0)) & (cv2.dilate(dark, el(int(11 * u) | 1)) > 0))   # 耳たぶより下に残った髪の線は使わない
    ws = np.where(b < H['marks']['nose_y'], 72, np.interp(b, [H['marks']['nose_y'], chin - 80 * u, chin], [72, 60, 54])); wf = 1 - SM((at - ws) / 9.); ok &= at > ws - 6; w = np.maximum(ok * 1., (wf > .5) * 1.); src = np.where((wf > .5)[..., None], fr, vid); fill = pushpull(src, w > 0, (2, 4, 8, 16, 32, 64, 128)); lf = gb(fr, 1.) @ LUM; cl = (at < 60) & ~(cv2.dilate((lf < hi - .3 * (hi - lo)).astype('uint8'), el(int(11 * u) | 1)) > 0); calm = pushpull(fr, cl, (8, 16, 32, 64, 128)) if h.ear is not None or h.edge else fill; t_ = SM((b - H['marks']['nose_y'] + 60 * u) / (120 * u)); q = SM((at - 66 + 12 * t_) / (8. + 8. * t_))[..., None] * SM((H['marks']['chin_y'] + 1 - b) / 3.)[..., None] if h.ear is not None or h.edge else 0.; smooth = gb(cv2.erode(ok.astype('uint8'), el(3)), 1.2)[..., None]; side = vid * smooth + fill * (1 - smooth); o = fr * wf[..., None] + side * (1 - wf[..., None]); o = o * (1 - q) + (calm + np.random.default_rng(2).normal(0, 1.5, o.shape[:2])[..., None]) * q   # 耳が見える髪型では、ほおの横に動画の髪や影を残さない
    # 髪の下地: 顔の範囲と、肌が見えている所のほかは、暗いhair color
    ye = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); line = h.hairline(); vis = cv2.morphologyEx(ok.astype('uint8'), cv2.MORPH_CLOSE, el(int(25 * u) | 1)) > 0; vis = cv2.morphologyEx(vis.astype('uint8'), cv2.MORPH_OPEN, el(int(15 * u) | 1)) > 0; et = e0 - (50 if h.ear is not None and h.edge else 6) * u + (12 if h.ear is not None and h.edge else 30) * u * np.clip(1 - (at - 82) / 16., 0, 1) ** 2; keep = ((at < np.where((b > ye - 70 * u) & (h.ear is not None), 97, 82)) & (b > line)) | ((b > et) & (at < np.interp(b, [e0, h.earbox()[2], h.earbox()[2] + 60 * u], [124, 128, 181]))) | (b > chin + 2); sd_ = ((0. if h.ear is not None else .75) * (1 - SM((b - et) / (62 * u))) * SM((at - 78) / 6.))[..., None]; o = o * (1 - sd_ * (1 - np.array([.62, .66, .74]))); k = gb(keep.astype('float32'), 2.2)[..., None]; g = np.random.default_rng(1).normal(0, 2, (Th, Tw, 1)); o = o * k + (np.array(hc) * .82 + g) * (1 - k)
    # あごの裏: 首の影の色
    art = cv2.imread(h.W + '/art.png').astype('float32'); xc = int(CX + h.fx); shade = np.median(art[int(chin + 10 * u):int(chin + 30 * u), xc - int(50 * u):xc + int(50 * u)].reshape(-1, 3), 0); t = SM((b - chin + 1) / 5.)[..., None]; o = o * (1 - t) + shade * t; jw = np.array(h.C['jaw'], float) - [CX, 0]; un = (b > np.interp(P[..., 0], jw[:, 0], jw[:, 1]) + 4 * u) & (P[..., 0] > jw[:, 0].min() + 8 * u) & (P[..., 0] < jw[:, 0].max() - 8 * u) & (P[..., 2] < 0); un = ((at > h.jang(b, a) + 1) & (b > e1 - 4 * u)) | (b > chin + 1) if h.edge else un | ((at > 92) & (b > chin - 66 * u)); lp = (np.abs(P[..., 0] - h.lmx) < h.lhw + 26 * u) & (np.abs(b - (H['marks']['mouthL'][1] + H['marks']['mouthR'][1]) / 2) < 46 * u); sh = np.maximum(np.clip((hi - gb(o, 3.) @ LUM - 16) / 14, 0, 1) * (at > 30) * ~lp, un)   # 口の角の線は、影とまちがえて塗らない
    sh = sh * SM((b - H['marks']['nose_y'] - 60 * u) / (20 * u)); sh = gb(sh.astype('float32'), 2.)[..., None]; o = o * (1 - sh) + shade * sh; h.shade = shade
    if h.ear is None: q = (SM((at - 80) / 6.) * SM((b - ye + 10 * u) / (30 * u)) * (1 - SM((at - 118) / 10.)) * .8)[..., None]; o = o * (1 - q) + shade * q   # 耳がいつも髪でかくれる髪型: 正面でほおの線の外にのぞく所は、耳のかげの色（白いままだと、線の外に顔がもう1つあるように見える）
    if H.get('skin_match'): o = skinmatch(h, o, P, a, b, chin, float(H['skin_match']))
    for x_, y_, r_ in H.get('cheek_light', []): q = np.hypot(P[..., 0] + CX - x_, P[..., 1] - y_) / (r_ * u); q = (1 - SM((q - .75) / .25)) * (P[..., 2] < 0); a_ = cv2.remap(art, P[..., 0] + CX, P[..., 1], cv2.INTER_CUBIC); g_ = np.clip((gb(a_ - o, 1.)[..., 0] - 3) / 8, 0, 1) * q; o = o * (1 - g_[..., None]) + a_ * g_[..., None]   # ほおの小さな光: 絵の画素をそのまま戻す
    k = float(H.get('hair_shade', 0))
    if k: m, c = castshade(h); h.castcol = c; m = cv2.remap(m, P[..., 0] + CX, P[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) * (1 - SM((at - 104) / 10.)) * SM((chin - b) / 4.); m = np.maximum(m * k, float(H.get('cheek_shade', 0)) * SM((at - float(H.get('cheek_at', 86))) / 2.5) * SM((b - H['marks']['nose_y'] + 120 * u) / (100 * u)) * (1 - SM((at - 104) / 10.)) * SM((chin - b) / 4.))[..., None]; hl = np.array(hc, float) @ LUM; sl = np.array(sk, float) @ LUM; m = m * SM(((o @ LUM) - hl - .45 * (sl - hl)) / (.2 * (sl - hl)))[..., None]; o = o * (1 - m + m * c)   # 髪の下地には影をかけない。かけると、髪がなびいた時に茶色い地肌に見える
    return o.clip(0, 255).astype('uint8'), y1

def skinmatch(h, o, P, a, b, chin, k):
    """ほおから下の肌の色（赤み）を、動画の何枚かの向きに合わせる（head.json の skin_match = 強さ 0〜1）。素顔の絵は、髪のきわを消した時に赤みの外がわも失い、横の面は平らな1色で埋まるので、赤みが小さく、横で急に切れて見える。大まかな色の比だけを使うので、髪や線は写らない"""
    from hair import sample
    F, M, ang = frames(h.H); H, u = h.H, h.u; Th, Tw = a.shape; Q = P.astype(float); num, den = np.zeros((Th, Tw, 3), 'float32'), np.zeros((Th, Tw), 'float32'); sk, hc = h.lay['skincol'], h.lay['haircol']; at = np.abs(a); ye = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); lit = lambda v: (v[..., 2] > .84 * sk[2]) & (v[..., 2] - v[..., 0] > .5 * (sk[2] - sk[0]))
    eye = np.zeros((Th, Tw), bool)
    for e in 'LR': eye |= (cv2.remap(sdist(np.array(h.C['eye'][e]['ring']), 0, 0, 1440, 1440).astype('float32'), P[..., 0] + CX, P[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) < 16 * u) & (P[..., 2] < 0)
    mx = np.abs(P[..., 0] - h.lmx) < h.lhw + 16 * u; mouth = mx & (np.abs(b - np.mean([H['marks']['mouthL'][1], H['marks']['mouthR'][1]])) < 34 * u); nose = (np.abs(P[..., 0] - h.fx) < 40 * u) & (b < H['marks']['nose_y'] + 30 * u)
    for g in (0, 15, 30, 45):
        v = np.concatenate([sample(F, ang, H['scale'], Q[:, i:i + 320], np.sign(a[0, i:i + 320]) * g, Tw) for i in range(0, Tw, 320)], 1); ok = cv2.erode(lit(gb(v, 1.)).astype('uint8'), el(int(17 * u) | 1)) > 0; w = ok * np.clip(np.cos(np.radians(at - g)) - .3, 0, 1) ** 2 * ~(eye | mouth | nose); num += v * w[..., None]; den += w.astype('float32')
    good = (den > .02) & (b > ye + 20 * u) & (b < chin - 26 * u) & (at < 96); w = good.astype('float32'); n = lambda x: cv2.GaussianBlur(x, (0, 0), 13. * u); tgt = np.where(good[..., None], num / np.maximum(den, 1e-3)[..., None], 0); base = np.where(good[..., None], o, 0).astype('float32'); r = n(tgt.astype('float32')) / np.maximum(n(base), 1e-3); r = np.where((n(w) > .12)[..., None], r, 0); r = pushpull(r, n(w) > .12, (4, 8, 16, 32, 64)); z = SM((b - ye - 26 * u) / (34 * u)) * SM((chin - 14 * u - b) / (30 * u)) * (1 - SM((at - 92) / 12.)) * ~(mouth); z = gb(z.astype('float32'), 8 * u) * (1 - gb(eye.astype('float32'), 3.)); print('skin match ratio (5, 50, 95%)', np.percentile(r[good], [5, 50, 95], axis=0).round(3).tolist()); return o * (1 + (np.clip(r, .8, 1.1) - 1) * (z * k)[..., None])

def castshade(h):
    """髪が肌に落とす影（head.json の hair_shade。1 = 絵のまま）。素顔の絵を作る時に、髪のきわの影はいったん全部消えるので、正面の絵から影の形と色を読んで戻す。髪にかくれた肌も同じ影の色にする。戻り値は、影の濃さの絵（0〜1）と、肌にかける色"""
    A = gb(cv2.imread(h.W + '/art.png').astype('float32'), .8); S = gb(cv2.imread(h.W + '/skin.png').astype('float32'), 3); hair = h.lay['hair'] > 0; hh, w = hair.shape; u = h.u; r = A / np.maximum(S, 1); d = cv2.distanceTransform((~hair).astype('uint8'), cv2.DIST_L2, 5) / u; J = np.array(h.C['jaw']); yy = np.mgrid[:hh, :w][0]
    ok = polymask(np.r_[J, [[J[-1, 0], 0], [J[0, 0], 0]]], hh, w) > .5
    for e in 'LR': ok &= (sdist(np.array(h.C['eye'][e]['ring']), 0, 0, w, hh) > 20 * u) & (cv2.dilate((polymask(np.array(h.C['brow'][e]), hh, w) > .02).astype('uint8'), el(int(9 * u) | 1)) == 0)
    q = ok & (d > 4) & (d < 14) & (yy < h.H['marks']['nose_y']); t = q & (r[..., 1] < .92) & (r[..., 2] > .85); c = np.median(r[t], 0) if t.sum() > 200 * u * u else np.array([.77, .84, .97]); m = np.clip((1 - r[..., 1]) / max(1 - c[1], .04), 0, 1) * ok * (1 - SM((d - 14) / 8.)); m = np.where(d < 4.5, 1., m); m = cv2.medianBlur((m * 255).astype('uint8'), int(5 * u) | 1) / 255.; ny = h.H['marks']['nose_y']; m = np.where(hair, 1., m) * (1 - SM((yy - ny + 70 * u) / (90 * u))); print('hair shade color', c.round(3), 'pixels', int(t.sum())); return gb(m.astype('float32'), 1.), c.astype('float32')

def cleaneye(h, e):
    """まつ毛の絵のふちをならし、先に残った小さな穴をうめる。白目の絵からは、まつ毛のにじみ（目頭の茶色いしみ）を外す。どちらも絵 1 画素 = 4 目盛り"""
    u = h.u; t = h.lay['lash' + e].copy(); a = (t[..., 3] > 127).astype('uint8'); n, l, st, _ = cv2.connectedComponentsWithStats(1 - a, connectivity=4); hole = np.isin(l, [i for i in range(1, n) if st[i, 4] < (9 * u * 4) ** 2 / 3 and st[i, 0] > 0 and st[i, 1] > 0]) & (a == 0); a = a | hole; t[..., :3] = np.where(cv2.dilate(hole.astype('uint8'), el(5))[..., None] > 0, pushpull(t[..., :3], (a > 0) & (cv2.dilate(hole.astype('uint8'), el(5)) == 0), (2, 4, 8)), t[..., :3]); t[..., 3] = (np.clip((gb(a.astype('float32'), 2.4) - .5) * 1.6 + .5, 0, 1) * 255); w = h.lay['white' + e]; x0, _, y0, _ = h.lay['eyebox' + e]; X0, _, Y0, _ = h.lay['lashbox' + e]; g = lambda k: cv2.warpAffine(cv2.dilate(a, el(int(k * u * 4) | 1)), np.float32([[1, 0, (X0 - x0) * 4], [0, 1, (Y0 - y0) * 4]]), (w.shape[1], w.shape[0]), flags=cv2.INTER_NEAREST) > 0; ex, _, rx, _ = h.C['eye'][e]['iris']; m = np.where(((ex - x0) * 4 - np.arange(w.shape[1])) * (1 if e == 'L' else -1) > 1.35 * rx * 4, g(26), g(3.5))
    return t.astype('uint8'), np.where(m[..., None], pushpull(w, ~m, (4, 8, 16, 32)), w).clip(0, 255).astype('uint8')

def eyeparts(h):
    """白目（肌の奥の板）、iris、まつ毛"""
    O = []; u = h.u
    def plate(e, box, back, f, st):
        x0, x1, y0, y1 = box; gx, gy = np.meshgrid(np.linspace(x0, x1, int((x1 - x0) / st) + 1), np.linspace(y0, y1, int((y1 - y0) / st) + 1)); H_, W_ = gx.shape; i = (np.arange(H_ - 1)[:, None] * W_ + np.arange(W_ - 1)); T = np.concatenate([np.stack([i, i + W_, i + 1], -1), np.stack([i + 1, i + W_, i + W_ + 1], -1)]).reshape(-1, 3); x, y = gx.ravel() + .5 - .5 - CX, gy.ravel(); T = T[(f(x + CX, y) > 0)[T].any(1)]; k, T = np.unique(T, return_inverse=True); T = T.reshape(-1, 3); x, y = x[k], y[k]; V = np.c_[x, y, h.S(x, y) + back]; n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, 2].sum(); return V, (T if n < 0 else T[:, ::-1]), np.c_[(x + CX - x0 + .5) / (x1 - x0), (y - y0 + .5) / (y1 - y0)]
    for e in 'LR':
        lash, white = cleaneye(h, e); E = h.C['eye'][e]; ring = np.array(E['ring']); bx = h.lay['eyebox' + e]; d = lambda x, y: 14 * u - np.array([cv2.pointPolygonTest(ring.astype('float32')[:, None], (float(a), float(b)), True) * -1 for a, b in zip(x, y)]); V, T, UV = plate(e, bx, 7. * u, d, 6 * u); O.append(dict(name='white' + e, V=V, T=T, UV=UV, tex=white))
        ex, ey, rx, ry = E['iris']; w = 1.06; b2 = (ex - rx * w, ex + rx * w, ey - ry * w, ey + ry * w); gx, gy = np.meshgrid(np.linspace(-1, 1, 9), np.linspace(-1, 1, 9)); x, y = ex + rx * w * gx.ravel() - CX, ey + ry * w * gy.ravel(); cx = ex - CX; zc = h.S(cx, ey); sl = float((h.S(cx + rx * .8, ey) - h.S(cx - rx * .8, ey)) / (1.6 * rx)); sg = 1 if e == 'L' else -1; sl = np.clip(sl, -.45, .45); z = zc + sl * (x - cx); inn = np.array([cv2.pointPolygonTest(ring.astype('float32')[:, None], (float(a + CX), float(b)), False) >= 0 for a, b in zip(x, y)]); off = (h.S(x, y) - z)[inn].max() + 1.2 * u; bend = bool(h.H.get('depth')); z = z + off; i = (np.arange(8)[:, None] * 9 + np.arange(8)).ravel(); T = np.concatenate([np.stack([i, i + 1, i + 9], 1), np.stack([i + 1, i + 10, i + 9], 1)]); n = 0
        if bend:   # 瞳と白目を、まぶたの面にそう同じなめらかな曲面にのせ、すぐ奥に置く。平らな板をまぶたの奥まで下げると、横を向くほど瞳が耳の側へずれる。別々の面にすると、視線を動かした時に白目が瞳を突き抜ける
            gx_, gy_ = np.meshgrid(np.linspace(*(np.r_[ring[:, 0].min(), ring[:, 0].max()] - CX), 25), np.linspace(ring[:, 1].min(), ring[:, 1].max(), 13)); gx_, gy_ = gx_.ravel(), gy_.ravel(); io = np.array([cv2.pointPolygonTest(ring.astype('float32')[:, None], (float(a_ + CX), float(b_)), False) >= 0 for a_, b_ in zip(gx_, gy_)]); gx_, gy_ = gx_[io], gy_[io]
            M_ = lambda a_, b_: np.stack([np.ones_like(a_), (a_ - cx) / rx, (b_ - ey) / ry, ((a_ - cx) / rx) ** 2, ((b_ - ey) / ry) ** 2], -1); c_ = np.linalg.lstsq(M_(gx_, gy_), h.S(gx_, gy_), rcond=None)[0]; c_[3:] = np.clip(c_[3:], 0, 4 * u); c_[2] *= float(h.H.get('eye_tilt', 1.)); nr_ = np.abs(gx_ - cx) < 1.4 * rx; c_[0] += (h.S(gx_, gy_) - M_(gx_, gy_) @ c_)[nr_].max();   # 下げる量は、黒目が動く範囲だけで決める。目じりまで入れると黒目が余分に奥へ行く
            base = lambda a_, b_: M_(a_, b_) @ c_; z = base(x, y) + 1.2 * u
            def deep(a_, b_): s_ = h.S(a_, b_) + 2 * u; k_ = SM(((cx - a_) * sg / rx - 1.35) / .35); return s_ + np.maximum(base(a_, b_) + 5 * u - s_, 0) * (1 - k_)   # 白目の奥行き。目頭は肌のすぐ裏まで浅くする（深いままだと、ななめから壁が白いふちに見える）
        V = np.c_[x, y, z]; q = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, 2].sum(); T = T if q < 0 else T[:, ::-1]; bw = bx; UV = np.c_[(x + CX - bw[0] + .5) / (bw[1] - bw[0]), (y - bw[2] + .5) / (bw[3] - bw[2])]; O.append(dict(name='iris' + e, V=V, T=T, UV=UV, tex=h.lay['iris' + e], cut=True, bone='eye' + e)); wp = O[-2]['V']; wp[:, 2] = deep(wp[:, 0], wp[:, 1]) if bend else np.maximum(wp[:, 2], zc + sl * (wp[:, 0] - cx) + off + 5 * u)
        if bend:   # まぶたのふちの裏から白目までを、白い壁でふさぐ。ないと、横から見た時に目頭と目じりへ奥の暗い所がのぞく
            w_ = O[-2]; t_ = np.linspace(0, len(ring), 73)[:-1]; r_ = np.stack([np.interp(t_, np.arange(len(ring) + 1), np.r_[ring[:, k_], ring[:1, k_]]) for k_ in (0, 1)], 1); m_ = r_.mean(0); v_ = (r_ - m_) / np.linalg.norm(r_ - m_, axis=1)[:, None]; o_ = r_ + v_ * .6 * u - [CX, 0]; i_ = m_ + (r_ - m_) * .62; z0_ = h.S(*o_.T) + .25 * u; z1_ = np.maximum(z0_, deep(*o_.T) + .5 * u); n_ = len(w_['V']); j_ = np.arange(72); k_ = (j_ + 1) % 72
            uv_ = np.c_[(i_[:, 0] - bw[0] + .5) / (bw[1] - bw[0]), (i_[:, 1] - bw[2] + .5) / (bw[3] - bw[2])]; T_ = np.r_[np.c_[j_, k_, j_ + 72], np.c_[k_, k_ + 72, j_ + 72]] + n_; w_.update(V=np.r_[w_['V'], np.c_[o_, z0_], np.c_[o_, z1_]], T=np.r_[w_['T'], T_, T_[:, ::-1]], UV=np.r_[w_['UV'], uv_, uv_])
        bx = h.lay['lashbox' + e]; al = cv2.dilate(h.lay['lash' + e][..., 3], np.ones((13, 13), 'uint8')); f = lambda x, y: al[np.clip(((y - bx[2] + .5) * 4).astype(int), 0, al.shape[0] - 1), np.clip(((x - bx[0] + .5) * 4).astype(int), 0, al.shape[1] - 1)] - 8.; V, T, UV = plate(e, bx, -4. * u, f, 4.5 * u); _, sg, (qa, qb) = getattr(h, 'E' + e); V[:, 2] += 2.8 * u * SM(((V[:, 0] - h.fx) * sg - qb + 34 * h.Q) / (22 * h.Q)); O.append(dict(name='lash' + e, V=V, T=T, UV=UV, tex=lash, cut=True, two=True, morph={n: lashmove(h, V, e, f) for n, f in FORM.items() if 'e' in f and e in f['e']}))
    return O

def lashmove(h, V, e, f):
    q = f['e'][e]; c, sg, (a, b) = getattr(h, 'E' + e); Q = h.Q; d = np.zeros_like(V); X = np.clip((V[:, 0] - h.fx) * sg, a, b); u = c['yu'](X); k, _ = h.lid(e, V[:, 0], u, *q)
    if q[2] == 'yj': w = np.hanning(13)[1:-1]; k = np.tensordot(w / w.sum(), np.array([h.lid(e, x, c['yu'](np.clip((x - h.fx) * sg, a, b)), *q)[0] for x in V[:, 0] + 5 * Q * np.arange(-5, 6)[:, None]]), 1)   # 目じりで動く量が急に変わると、まつ毛にこぶができる
    k0 = k; t = np.maximum(u - V[:, 1], 0); up = np.interp(X, [a, b], q[0]) if isinstance(q[0], tuple) else q[0]; ex = SM(1 - np.clip((V[:, 0] - h.fx) * sg - b - 6 * Q, 0, None) / (20 * Q)); l = np.maximum(c['yl'](X), u); kl, _ = h.lid(e, V[:, 0], l + 1, *q); g = SM((V[:, 1] - u - .25 * (l - u)) / (.5 * (l - u) + 4)); k = k * (1 - g) + kl * g; d[:, 1] = k + (.1 if q[2] == 'yj' else .45) * np.maximum(up, 0) * t * ex; shut = float(np.max(q[0])) > .8 and q[2] != 'yc' or float(np.max(q[0])) > .95; p = (V[:, 0] - h.fx) * sg; r = shut * SM((p - b + 26 * Q) / (12 * Q)) * SM((V[:, 1] - u - 1.5 * Q) / (4 * Q)); d[:, 1] = d[:, 1] * (1 - r) + (u + k0 + .12 * (V[:, 1] - u) - V[:, 1]) * r; d[:, 2] = h.S(V[:, 0], V[:, 1] + d[:, 1]) - h.S(V[:, 0], V[:, 1]) - 4.5 * h.u * np.maximum(up, 0) - np.minimum(np.abs(k) * .16, 8. * h.u); d[:, 2] += 16 * h.u * SM((V[:, 1] - l + 18 * h.u) / (5 * h.u)) * SM((V[:, 0] * sg - h.fx * sg - a) / (8 * h.u)) * SM((b - 22 * h.u - (V[:, 0] - h.fx) * sg) / (6 * h.u)) * shut - 5 * h.u * shut * SM((l - 18 * h.u - V[:, 1]) / (4 * h.u)); return d   # 目を閉じる時、目じりの下へのびる先は線へたたみ、下まぶたの線と短いまつ毛は肌の奥へしまう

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
    """鼻の線: 正面の絵の線を、鼻すじの脇にのせる。線は顔の向いた側の輪郭にあたるので、描かれている側へかたむけ、反対へ回ると消えるように片面にする。1枚の板でかたむけると、横顔で鼻の外へ黒いかたまりが飛び出すので、幅 dw の細い板に分けたすだれにする"""
    x0, x1, y0, y1 = h.lay['nosebox']; u = h.u; im = h.lay['nose'].copy(); im[..., 3] = np.clip(im[..., 3].astype(float) * 2.2, 0, 255).astype('uint8'); m = im[..., 3] > 100; n, l, st, _ = cv2.connectedComponentsWithStats(m.astype('uint8')); O = []; im = np.dstack([pushpull(im[..., :3], h.lay['nose'][..., 3] > 170, (3, 6, 12, 24)), im[..., 3]]).clip(0, 255).astype('uint8') if h.H.get('nose_keep') and (h.lay['nose'][..., 3] > 170).sum() > 40 else im; big = 1 + np.argsort(-st[1:, 4])[:3]   # 2.2: 線のうすい先が、切り抜きで消えないように
    for q, c in enumerate(big):   # 線のかたまりごと。長い線は輪郭の線なのでかたむけ、鼻の穴などは面にそわせる
        k = l == c; ys, xs = np.nonzero(k); b0, b1 = ys.min() / 6 - 1, (ys.max() + 1) / 6 + 1; ny = 24; yy = np.linspace(b0, b1, ny); tall = b1 - b0 > 12 * u; Y = np.unique(ys); mid = np.array([xs[ys == v].mean() for v in Y]) / 6; row = cv2.GaussianBlur(np.interp(yy, Y / 6, mid)[None].astype('float32'), (0, 0), 1.5, borderType=cv2.BORDER_REPLICATE)[0]; e = xs / 6 - np.interp(ys / 6, yy, row); side = -1 if x0 + mid.mean() - CX < h.fx else 1; t = np.tan(np.radians(90. - float(h.H.get('nose_keep', 15.)))) if tall else 0.; dw = .4 * u if tall else (np.ptp(e) + 4) / 6; g = np.arange(np.floor((e.min() - 2) / dw), np.ceil((e.max() + 2) / dw)); V, T = [], []; z0 = np.min([h.S(row + (a + .5) * dw + x0 - CX, yy + y0) for a in g], 0)
        for a in g:
            cx = (row + (a + .5) * dw + x0 - CX); z = .5 * z0 + .5 * h.S(cx, yy + y0) - (1.2 if h.H.get('nose_keep') else 1.9) * u;   # 斜面にそわせると回したとき線が細り、横一列を平らにすると横向きで二重になる: その中間
            T.append(strip(ny) + 2 * ny * len(V)); V.append(np.concatenate([np.c_[cx + w * dw, yy + y0, z - side * t * w * dw if tall else h.S(cx + w * dw, yy + y0) - 1.4 * u] for w in ((-1., 1.) if tall else (-.5, .5))]))   # たおす板は間隔の2倍の幅で重ねる: 消えぎわに点々にならない
        V, T = np.concatenate(V), np.concatenate(T); w = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, 2].sum(); O.append(dict(name=f'nose_line{q}', V=V, T=T if w < 0 else T[:, ::-1], UV=np.c_[(V[:, 0] + CX - x0) / (x1 - x0), (V[:, 1] - y0) / (y1 - y0)], tex=np.where((cv2.dilate(k.astype('uint8'), np.ones((13, 13), 'uint8')) > 0)[..., None], im, 0).astype('uint8'), cut=True))
    return O

def nosecard(h):
    """鼻の横の赤み（head.json の nose_card。肌の方は nose_shade 0 で消しておく）。動画では、線と反対へ回るとすぐ消える。肌に塗ると横顔まで色のかたまりが残るので、線の側へかたむけた細い板のすだれにのせ、裏返ると消えるようにする"""
    u = h.u; art, sk = [cv2.imread(h.W + '/' + f).astype('float32') for f in ('art.png', 'skin.png')]; M = h.H['marks']; x0, x1, y0, y1 = [int(v) for v in h.lay['nosebox']]; x0, x1, y0, y1 = int(x0 - 34 * u), int(x1 + 34 * u), int(y0 - 40 * u), int(y1 + 24 * u); A, S = art[y0:y1, x0:x1], sk[y0:y1, x0:x1]; D = gb(S - A, 1.5) @ LUM; al = np.zeros(A.shape[:2], bool); bx = [int(v) for v in h.lay['nosebox']]; l = cv2.resize((h.lay['nose'][..., 3] > 20).astype('uint8'), (bx[1] - bx[0], bx[3] - bx[2]), interpolation=cv2.INTER_AREA) > 0; al[bx[2] - y0:bx[3] - y0, bx[0] - x0:bx[1] - x0] = l; al = cv2.dilate(al.astype('uint8'), el(5)) > 0
    m = (D > 5) | al; m = cv2.morphologyEx(m.astype('uint8'), cv2.MORPH_OPEN, el(3)); n, L, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2: return []
    hit = np.bincount(L[al], minlength=n); hit[0] = 0; k = L == int(hit.argmax()); g = k & ~al
    if g.sum() < 60 * u * u: return []
    C = .25 * S + .75 * gb(pushpull(A, cv2.erode(g.astype('uint8'), el(3)) > 0, (1.5, 3, 6, 12)), 1.); xs = np.nonzero(k)[1]; ln = np.nonzero(al)[1].mean(); t_ = -1 if np.nonzero(g)[1].mean() < ln else 1; k = k & ((np.arange(k.shape[1])[None] - ln) * t_ > -1); a = np.clip((gb(k.astype('float32'), 1.) * 255), 0, 255); tex = cv2.resize(np.dstack([C, a]).clip(0, 255).astype('uint8'), None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC); ny = 40; ys = np.nonzero(k)[0]; yy = np.linspace(ys.min() - 2, ys.max() + 3, ny) + y0; dw = .3 * u; q = np.arange(xs.min() - 2, xs.max() + 3, dw) + x0 - CX; tn = np.tan(np.radians(float(h.H['nose_card']))); V, T = [], []
    for c in q: z = h.S(np.full(ny, c), yy) - (.45 if h.H.get('nose_keep') else .75) * u; T.append(strip(ny) + 2 * ny * len(V)); V.append(np.concatenate([np.c_[np.full(ny, c + w * dw), yy, z - t_ * tn * w * dw] for w in (-.75, .75)]))
    V, T = np.concatenate(V), np.concatenate(T); w = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, 2].sum(); return [dict(name='nose_shade', V=V, T=T if w < 0 else T[:, ::-1], UV=np.c_[(V[:, 0] + CX - x0) / (x1 - x0), (V[:, 1] - y0) / (y1 - y0)], tex=tex, cut=True)]

def lit(h, O):
    if h.H.get('hair', {}).get('rim', True): m, q = rimlight(h, next(p for p in O if p['name'] == 'hair_out')); [p.update(matcap=m, rimtex=q) for p in O if p['name'] == 'hair_out']
    return O

def hairparts(h, d):
    G, C, A = d['G'], d['C'], d['A']; nv, nu = G.shape[:2]; G2 = np.concatenate([G, G[:, :1]], 1); P = G2.reshape(-1, 3); i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu), indexing='ij'); p = (i * (nu + 1) + j).ravel(); T = np.concatenate([np.stack([p, p + 1, p + nu + 1], 1), np.stack([p + 1, p + nu + 2, p + nu + 1], 1)]); n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); T = T if ((P[T].mean(1) - P.mean(0)) * n).sum() > 0 else T[:, ::-1]; UV = np.stack(np.meshgrid(np.arange(nu + 1) / nu, np.linspace(0, 1, nv)), -1).reshape(-1, 2); th = np.tile(np.arange(nu + 1) * 360. / nu - 180, nv); hc = h.lay['haircol']; tex = np.dstack([C, (A * 255).astype('uint8')]); O = [dict(name='hair_out', V=P, T=T, UV=UV, tex=tex, cut=True, th=th, **(dict(N=roundnormal(G)) if isinstance(rq := h.H.get('hair', {}).get('rim', True), dict) and rq.get('read') else {}))]
    # 裏: 暗いhair color。内がわにもう一枚、少し小さい髪を置いて、すき間から向こうが見えないようにする
    flat = cv2.GaussianBlur(np.minimum(C.astype('float32'), np.array(hc, 'float32') * 1.15), (0, 0), sigmaX=7., sigmaY=40.)   # 髪の内がわは、つやや細い線を消して静かな色にする
    if h.edge: b = A > .9; w_ = np.maximum(b.sum(0), 1)[:, None]; col = (np.minimum(C, np.array(hc) * 1.15) * b[..., None]).sum(0) / w_; q = 200; col = np.concatenate([col[-q:], col, col[:q]])[None]; col = (gb(col, 9.) + 1.5 * (gb(col, 2.5) - gb(col, 9.)))[0, q:-q]; flat = np.repeat(col[None], len(C), 0).astype('float32') * np.linspace(1.04, .92, len(C))[:, None, None]   # 縦のすじだけを残す。絵をそのまま使うと、耳やあごの線が裏に透けて見える
    tips = innertips(h, d) if h.edge else None; yt = np.interp(np.arange(len(A)) / len(A) * (nv - 1), np.arange(nv), G[..., 1].mean(1)); soft_ = lambda b: np.clip((gb(np.concatenate([b[:, -60:], b, b[:, :60]], 1).astype('float32'), 2.)[:, 60:-60] - .5) * 3 + .5, 0, 1) * 255
    dk = np.clip(flat * .80 if h.edge else flat * .30 + np.array(hc) * .60, 0, 255); dk = behind(h, d, P, dk) if h.H.get('hair', {}).get('behind', True) else dk; q = 1 - SM((np.abs(np.arange(C.shape[1]) / C.shape[1] * 360 - 180) - 40) / 12.)[None, :, None]; dk = (dk * (1 - q) + pushpull(C, A > .5, (2, 4, 8, 16, 32)) * .9 * q).astype('uint8') if h.edge else dk.astype('uint8'); O.append(dict(name='hair_back', V=P + 0, T=T[:, ::-1], UV=UV, tex=np.dstack([dk, tex[..., 3] if tips is None else soft_(rooted(np.where(tips[1][None] | (yt < float(d['tip']) - 90 * h.u)[:, None], tex[..., 3] > 127, tips[0]), yt, float(d['tip']) - 90 * h.u))]).astype('uint8'), cut=True, th=th)); ax = d['O']; y0, y1 = P[:, 1].min(), P[:, 1].max(); q = SM((P[:, 1] - y0) / (.25 * (y1 - y0))); V = P.copy(); V[:, [0, 2]] = ax[[0, 2]] + (P[:, [0, 2]] - ax[[0, 2]]) * (1 - .07 * q)[:, None]; V[:, 1] -= np.interp(P[:, 1], [y0, y1], [-6, 26]) * h.u; W = C.shape[1]; s = int(W * 4 / 360); A2 = np.roll(A, s, 1).copy(); a = np.abs(np.arange(W) / W * 360 - 180); ey = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); A2[:, a < 98] = 0; A2 = soft_(rooted(tips[0], yt, float(d['tip']) - 90 * h.u)) / 255 * tips[2] if h.edge else A2; O.append(dict(name='hair_in', V=V, T=T, UV=UV, tex=np.dstack([(np.roll(flat if h.edge else flat * .8 + gb(C, 1.) * .2, s, 1) * (.86 if h.edge else .74)).astype('uint8'), (A2 * 255).astype('uint8')]), cut=True, th=th)); O.append(lining(h, d, O[1], tips)); return O + thick(h, d, O[1]['tex']) + hairedge(h, d, O[0])

def hairedge(h, d, p):
    """髪の輪郭の細い線（髪を少しふくらませて裏返した面）と、外へふくらむ細い遊び毛。head.json の hair.line = 線の太さ・色、hair.wisps = [[角度, 上の高さ, 下の高さ, ふくらみ, 太さ], …]"""
    c = h.H.get('hair', {}); O = []; V, T, th = p['V'], p['T'], p['th']; N = vnormal(V, T); N = N * np.sign(((V - V.mean(0)) * N).sum(1).mean()); u = h.u; nu = d['G'].shape[1]; q = N.reshape(-1, nu + 1, 3); m = q[:, 0] + q[:, -1]; q[:, 0] = q[:, -1] = m / np.maximum(np.linalg.norm(m, axis=1), 1e-9)[:, None]; N = q.reshape(-1, 3)
    if c.get('line'):
        l = c['line']; a = cv2.resize(p['tex'][..., 3], None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); yt = np.interp(np.arange(a.shape[0]) / a.shape[0] * (len(d['G']) - 1), np.arange(len(d['G'])), d['G'][..., 1].mean(1)); a = np.where((yt < float(d['tip']) - 95 * u)[:, None], a, 0).astype('uint8')   # 毛先まで張ると、束のすき間から線の色のかけらが見える
        lc = np.full(a.shape + (3,), l.get('color', [50, 62, 90]), 'float32')
        if l.get('soft'): A_ = np.abs((np.arange(a.shape[1]) + .5) / a.shape[1] * 360 - 180); ye = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); q = (SM((A_ - 26) / 8.) * (1 - SM((A_ - 112) / 12.)))[None] * SM((yt - ye + 190 * u) / (60 * u))[:, None]; lc = lc * (1 - q[..., None]) + np.array(h.lay['haircol'], 'float32') * float(l['soft']) * q[..., None]   # 顔の横では、髪がなびくとこの面が裏返って見える。線の茶色のままだと、茶色い地肌に見えるので、髪の影の色にする
        O.append(dict(name='line_hair', V=V + N * l.get('w', 2.) * u * ((1 - SM((V[:, 1:2] - float(d['tip']) + 200 * u) / (100 * u))) if c.get('tidy') else 1.), T=T[:, ::-1], UV=p['UV'], tex=np.dstack([lc.clip(0, 255).astype('uint8'), a]), cut=True, th=th))
    G = d['G']; ax = d['O']; W_ = []
    for t, y0, y1, b, w in c.get('wisps', []):
        n = 34; s = np.linspace(0, 1, n); y = y0 + (y1 - y0) * s; t_ = t + 3. * np.sign(t) * np.sin(s * np.pi) * (np.abs(t) < 170); j = (t_ + 180) / 360 * nu; j0 = np.floor(j).astype(int); f = (j - j0)[:, None]; at = lambda y_, i, f_: np.array([[np.interp(v, G[:, k % nu, 1], G[:, k % nu, e]) for e in (0, 2)] for v, k in zip(y_, i)]); X = at(y, j0, 0) * (1 - f) + at(y, j0 + 1, 0) * f; o = X - ax[[0, 2]]; o /= np.linalg.norm(o, axis=1)[:, None]; e = SM(s / .72) * (1 - SM((s - .78) / .22)); X = X + o * (b * e - 3 * (1 - e))[:, None] * u; C = np.c_[X[:, 0], y, X[:, 1]]; tg = np.gradient(C, axis=0); tg /= np.linalg.norm(tg, axis=1)[:, None]; A_ = np.cross(tg, np.c_[o[:, 0], 0 * y, o[:, 1]]); A_ /= np.linalg.norm(A_, axis=1)[:, None]; B_ = np.cross(tg, A_); r = w * u * np.clip(np.minimum(s / .15, (1 - s) / .3), .08, 1) ** .7; k = 5; g = np.arange(k) * 2 * np.pi / k; R_ = (C[:, None] + r[:, None, None] * (A_[:, None] * np.cos(g)[None, :, None] + B_[:, None] * np.sin(g)[None, :, None])).reshape(-1, 3); a = (np.arange(n - 1)[:, None] * k + np.arange(k)).ravel(); c_ = (np.arange(n - 1)[:, None] * k + (np.arange(k) + 1) % k).ravel(); W_.append((R_, np.concatenate([np.stack([a, c_, a + k], 1), np.stack([c_, c_ + k, a + k], 1)]), np.repeat((t_ + 180) % 360 - 180, k)))
    if W_: z = np.cumsum([0] + [len(v[0]) for v in W_]); O.append(dict(name='wisp', V=np.concatenate([v[0] for v in W_]), T=np.concatenate([v[1] + i for v, i in zip(W_, z)]), two=True, color=tuple(float(v) for v in c.get('wisp_color', np.asarray(h.lay['haircol'], float) * .65)), th=np.concatenate([v[2] for v in W_])))
    return O

def pick(I, u, v):
    """絵 I の (u, v) の点の色。点の数に上限がないよう、折りたたんで読む"""
    m = len(u); q = -(-m // 4096); f = lambda x: np.pad(x, (0, q * 4096 - m)).reshape(q, 4096).astype('float32'); r = cv2.remap(I.astype('float32'), f(u), f(v), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); return r.reshape(q * 4096, *r.shape[2:])[:m]

RIM = dict(even=True, strand=3, gain=[[.4, .15], [.67, .3], [.78, .5], [.85, .8], [.9, 1.2], [.96, 1.9]], top=.8, fill=.3)   # ふちの光の効かせ方。head.json の hair.rim に、変えたい物だけを書く。弱めないと、髪の横全体が茶色くかすみ、毛すじが消え、後ろ姿に四角い継ぎ目が出る
def rimread(F, M, a, V, T, uv0, t4, N, k, n):
    """動画の髪のふちの明るさを、面の横向き具合 r と上下 ny ごとの中央値で読む。ふちのいちばん明るい色は背景に近いが、マスクの内なので捨てない（捨てると、ふちの光が弱く、頭がのっぺり見える）"""
    lin = lambda v: np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4); S = len(F[0]); rb = np.array([0, .3, .5, .6, .68, .75, .81, .86, .9, .93, .955, .975, 1.01]); nb = 20; yb = np.linspace(-1, 1, nb + 1); Z = []
    for t in range(0, 360, 20):
        i = int(np.abs((a - t + 180) % 360 - 180).argmin()); r = np.radians(a[i]); R = View(V, T, float(a[i]), -CX, 0, k, S, S); uv = R.get(uv0); m = cv2.remap(t4, (uv[..., 0] * t4.shape[1] - .5).astype('float32'), (uv[..., 1] * t4.shape[0] - .5).astype('float32'), cv2.INTER_LINEAR).astype('float32'); q = R.get(N); on = R.on & (m[..., 3] > 200) & (M[i] > 0); x = q[..., 0] * np.cos(r) + q[..., 2] * np.sin(r); y = q[..., 1]; Z.append(np.c_[np.hypot(x, y)[on], y[on], (lin(F[i][on] / 255.) - lin(m[on][:, :3] / 255.))])
    Z = np.concatenate(Z); jr = np.digitize(Z[:, 0], rb) - 1; jy = np.clip(np.digitize(Z[:, 1], yb) - 1, 0, nb - 1); L = np.full((nb, len(rb) - 1, 3), np.nan)
    for j in range(nb):
        for l in range(len(rb) - 1):
            s = (jy == j) & (jr == l)
            if s.sum() > 60: L[j, l] = np.median(Z[s, 2:], 0)
    L[:, -1] = L[:, -2]; L -= np.nanmedian(L[:, :2], (0, 1))   # 最後の列は輪郭の線が写っているので、となりの光の値を使う
    for l in range(L.shape[1]):
        for c in range(3): v = L[:, l, c]; g = np.isfinite(v); L[:, l, c] = np.interp(np.arange(nb), np.flatnonzero(g), v[g]) if g.sum() > 1 else 0
    L = np.maximum.accumulate(np.maximum(cv2.GaussianBlur(L, (1, 5), 1., borderType=cv2.BORDER_REPLICATE), 0), 1); rc = (rb[1:] + rb[:-1]) / 2; g = (np.arange(n) + .5) / n * 2 - 1; r = np.hypot(g[None], g[:, None]).clip(0, .985); return np.dstack([cv2.remap(L[..., c].astype('float32'), np.interp(r, rc, np.arange(len(rc))).astype('float32'), np.repeat(((g[:, None] + 1) / 2 * nb - .5).clip(0, nb - 1), n, 1).astype('float32'), cv2.INTER_LINEAR) for c in range(3)])

def roundnormal(G):
    """髪の面の向きを、束のでこぼこをならした頭の丸みから求める。束の重なり目も横を向くので、そのままの向きで光をのせると、髪のまん中に光の線が出る"""
    nv, nu = G.shape[:2]; k = nu / 360; g = np.concatenate([G[:, -nu // 4:], G, G[:, :nu // 4]], 1).astype('float32'); dy = abs(float(np.median(np.diff(G[..., 1].mean(1))))); top = 2 * g[:1] - g[1:40][::-1]; g = np.concatenate([top, g], 0); g = cv2.GaussianBlur(g, (0, 0), sigmaX=11 * k, sigmaY=34. / dy, borderType=cv2.BORDER_REPLICATE)[len(top):]; N = np.cross(np.gradient(g, axis=0), np.gradient(g, axis=1)); N = N[:, nu // 4:nu // 4 + nu]; N = np.concatenate([N, N[:, :1]], 1); N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9); r_ = np.linalg.norm(G - G.mean(1, keepdims=True), axis=-1).mean(1); q = int(np.argmax(r_ > .12 * r_.max())); m_ = N[q].mean(0); m_ /= max(np.linalg.norm(m_), 1e-9); w_ = SM(r_[:q + 1] / r_[q])[:, None, None]; N[:q + 1] = m_ + (N[q][None] - m_) * w_; N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9); c = G.reshape(-1, 3).mean(0); P = np.concatenate([G, G[:, :1]], 1); return (N * np.sign(((P - c) * N).sum(-1).mean())).reshape(-1, 3)

def rimlow(low, z):
    """髪の下半分のふちへ足す細い光（head.json の hair.rim.low = [強さ, 始まりの半径]）。z は -1〜1 の升目。半径 .985 で最大になるので、始まりはそれより内側に限る"""
    try: s, r = (float(v) for v in low)
    except (TypeError, ValueError): raise SystemExit(f'hair.rim.low must be [strength, start radius], got {low!r}')
    if not (np.isfinite(s) and 0 <= s <= 1): raise SystemExit(f'hair.rim.low: strength must be from 0 to 1, got {s}')
    if not (np.isfinite(r) and 0 <= r < .985): raise SystemExit(f'hair.rim.low: start radius must be at least 0 and below .985, got {r}')
    return s * SM((np.hypot(z[None], z[:, None]) - r) / (.985 - r)) * SM((z + .6) / .3)[:, None]

def rimlight(h, p, n=64):
    """髪のふちの光: 髪の絵は動画の真ん中の色だけなので、丸みの外側が明るくなる分が入らない。動画の色−髪の絵の色を、見る向きに対する面の向き（nx, ny）ごとに平均し、足す光の絵（matcap）にする"""
    F, M, a = frames(h.H); M = [cv2.erode((x > 0).astype('uint8'), el(13)) for x in M]; V, T, t4 = p['V'], p['T'], p['tex']; N = p['N'] if 'N' in p else vnormal(V, T); N = N * np.sign(((V - V.mean(0)) * N).sum(1).mean()); S = len(F[0]); k = S / 1440.; B = 32; I, D = [], []
    for t in range(0, 360, 20):
        i = int(np.abs((a - t + 180) % 360 - 180).argmin()); r = np.radians(a[i]); R = View(V, T, float(a[i]), -CX, 0, k, S, S); uv = R.get(p['UV']); m = cv2.remap(t4, (uv[..., 0] * t4.shape[1] - .5).astype('float32'), (uv[..., 1] * t4.shape[0] - .5).astype('float32'), cv2.INTER_LINEAR).astype('float32'); q = R.get(N); f = F[i].astype('float32'); on = R.on & (m[..., 3] > 200) & (M[i] > 0) & (gb(f.mean(2), 2) < 150); on = cv2.erode(on.astype('uint8'), el(3)) > 0; x = q[..., 0] * np.cos(r) + q[..., 2] * np.sin(r); y = q[..., 1]; I.append(((y[on] + 1) / 2 * B).clip(0, B - 1).astype(int) * B + ((np.abs(x[on]) + 1) / 2 * B).clip(0, B - 1).astype(int)); D.append((gb(f, 2) - gb(m[..., :3], 2))[on])
    I, D = np.concatenate(I), np.concatenate(D); c = np.bincount(I, minlength=B * B).reshape(B, B).astype('float32'); m = np.stack([np.bincount(I, D[:, j], B * B) for j in range(3)], 1).reshape(B, B, 3).astype('float32'); c, m = c + c[:, ::-1], m + m[:, ::-1]; ok = c > 80; m = np.where(ok[..., None], m / np.maximum(c, 1)[..., None], 0); g = (np.arange(B) + .5) / B * 2 - 1; r = np.hypot(g[None], g[:, None]); m -= np.median(m[ok & (r < .6)], 0); w = ok.astype('float32') * np.minimum(c, 2000)
    m = cv2.GaussianBlur(m * w[..., None], (0, 0), 1.) / np.maximum(cv2.GaussianBlur(w, (0, 0), 1.), 1e-6)[..., None]; m = pushpull(m, ok & (r < .93), (1.5, 3, 6)); m = cv2.resize(m, (n, n), interpolation=cv2.INTER_CUBIC) * SM((cv2.resize(r.astype('float32'), (n, n)) - .45) / .25)[..., None]; lin = lambda v: np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4); hc = np.array(h.lay['haircol'], float); L = np.clip(lin(np.clip(hc + np.maximum(m, 0), 0, 255) / 255) - lin(hc / 255), 0, 1); yy = (np.arange(n) + .5) / n * 2 - 1; L *= (1 - .55 * SM((-yy - .78) / .17))[:, None, None]; rc = h.H.get('hair', {}).get('rim', True); rc = {**RIM, **(rc if isinstance(rc, dict) else {})}; rr = cv2.resize(r.astype('float32'), (n, n))
    if rc.get('top'): L *= (1 - (1 - rc['top']) * SM((-yy - .15) / .45))[:, None, None]   # 上を向いた面の倍率
    if rc.get('up'): z_ = SM((-yy - .08) / .24)[:, None, None]; gl = lambda q: np.interp(rr, *np.array(q, float).T)[..., None]; L *= gl(rc['gain']) * (1 - z_) + gl(rc['up']) * z_   # 上半分だけ別の倍率（つやの帯の両端と、頭の丸みのふちが明るい絵のとき）
    elif rc.get('gain'): L *= np.interp(rr, *np.array(rc['gain'], float).T)[..., None]   # 半径（面の横向き具合）ごとの倍率 [[半径, 倍率], …]。描き直した髪で光が広がりすぎる時に、ふちへ絞る
    if rc.get('read'): n = 128; L = rimread(F, frames(h.H)[1], a, V, T, p['UV'], t4, N, k, n).mean(2) * float(rc['read']); tn = np.array(rc.get('tint', [.55, .75, 1.])); mx = max(float(np.percentile(L, 99)), 1e-3); q = np.clip(L / mx, 0, 1); z_ = (np.arange(n) + .5) / n * 2 - 1; q = np.maximum(q, rimlow(rc['low'], z_)) if rc.get('low') is not None else q; full = lambda q: np.minimum(q * mx, .8)[..., None] * (tn + (np.array(rc.get('core', tn)) - tn) * SM((q - .45) / .4)[..., None]); wide = full(q); e0, e1 = rc.get('edge', [0., 1.]); q = q * SM((q - e0) / (e1 - e0)) if rc.get('edge') else q; L = full(q)   # 動画のふちの明るさをそのまま使う（数は倍率）
    # 毛すじごとの強弱: 髪の絵の各点が、左右のふち（面が 50〜60 度横を向いた所）に来た4コマを見て、上の平均の何倍光ったかを最小二乗で読む
    w1 = int((p['UV'][:, 1] < 1e-9).sum()); h1 = len(V) // w1; w, hh = 1440, int(1440 * t4.shape[0] / t4.shape[1]); X, Y = np.meshgrid((np.arange(w) + .5) / w * (w1 - 1), (np.arange(hh) + .5) / hh * (h1 - 1)); G = lambda A: cv2.remap(A.reshape(h1, w1, 3).astype('float32'), X.astype('float32'), Y.astype('float32'), cv2.INTER_LINEAR); P, Q = G(V), G(N); Q /= np.maximum(np.linalg.norm(Q, axis=2, keepdims=True), 1e-6); tx = lin(cv2.resize(t4[..., :3], (w, hh), interpolation=cv2.INTER_AREA) / 255.); az = np.degrees(np.arctan2(Q[..., 0], -Q[..., 2])); E_, W_ = np.zeros((hh, w)), np.zeros((hh, w))
    for sg in (-60, -50, 50, 60):
        t = az + sg; ix = np.abs((a[None] - np.arange(-180, 540, 4)[:, None] + 180) % 360 - 180).argmin(1); q_ = np.rint((t + 180) / 4).astype(int).clip(0, len(ix) - 1)
        for c in np.unique(q_):
            k_ = q_ == c; i = ix[c]; r_ = np.radians(a[i]); x = Q[k_][:, 0] * np.cos(r_) + Q[k_][:, 2] * np.sin(r_); y = Q[k_][:, 1]; u = ((P[k_][:, 0] * np.cos(r_) + P[k_][:, 2] * np.sin(r_) + CX) * k); v = P[k_][:, 1] * k; f = pick(F[i], u, v); mk = pick(M[i], u, v) > .99; e = pick(wide if rc.get('read') else L, (x + 1) / 2 * n - .5, (y + 1) / 2 * n - .5).mean(1); ok_ = mk & (f.mean(1) < (175 if not rc.get('read') else 256)) & (x * x + y * y < .87); E_[k_] += (lin(f / 255).mean(1) - tx[k_].mean(1)) * e * ok_; W_[k_] += e * e * ok_
    has = W_ > .02 ** 2; R_ = np.where(has, (E_ / np.maximum(W_, 1e-9)).clip(0, 2.5), 0); ww = has.astype('float32'); low = pushpull(np.dstack([R_] * 3), ww, (3, 6, 12, 24))[..., 0]; R_ = np.where(has, R_, low); R_ = cv2.GaussianBlur(np.concatenate([R_[:, -40:], R_, R_[:, :40]], 1), (0, 0), sigmaX=1., sigmaY=6.)[:, 40:-40];   # コマごとの細かいずれで出るぎざぎざを、毛の流れ（縦）の向きにならす
    if rc.get('even'): R_ = R_ / max(float(R_[has].mean()), 1e-3)   # 描き直した髪は動画と地の明るさがちがうので、平均を1にそろえ、強弱だけを使う
    if rc.get('fill'):   # 動画で読めなかった所（つむじのまわり）は推しはかりなので弱める。境目がまるく見えないよう、行ごとの読めた割合で、上へ向けてなだらかに
        c_ = cv2.GaussianBlur(np.repeat(ww.mean(1).astype('float32')[:, None], 9, 1), (0, 0), .06 * hh, borderType=cv2.BORDER_REPLICATE)[:, :1]; R_ = R_ * (rc['fill'] + (1 - rc['fill']) * SM(c_ / .5))
    if rc.get('strand'): g_ = gb(cv2.resize(t4[..., :3], (w, hh), interpolation=cv2.INTER_AREA).astype('float32').mean(2), 1.); R_ = R_ * np.clip((g_ + 3) / (gb(g_, 9.) + 3), .3, 1.6) ** rc['strand']   # 髪の絵の暗い線の上では光を弱め、毛すじを残す
    if rc.get('streak'):   # つやの帯の筆あとを、帯の上の光へのばす: [帯の中心の高さ, 帯の半分の幅, のばす高さ, 強さ]
        c0, hw_, up_, am = rc['streak']; yr = np.interp(np.arange(hh) / hh * (h1 - 1), np.arange(h1), V.reshape(h1, w1, 3)[..., 1].mean(1)); g_ = cv2.resize(t4[..., :3], (w, hh), interpolation=cv2.INTER_AREA).astype('float32').mean(2); b_ = g_[np.abs(yr - c0) < hw_]; b_ = np.percentile(b_, 75, 0); b_ = np.clip((b_ - np.percentile(b_, 10)) / max(float(np.percentile(b_, 92) - np.percentile(b_, 10)), 1), 0, 1); z_ = np.where(yr < c0, np.clip((yr - c0 + up_ + hw_) / (.5 * up_), 0, 1), np.clip((c0 + hw_ - yr) / (.6 * hw_), 0, 1))[:, None]; R_ = R_ * (1 + am * z_ * (1.7 * b_[None] - 1))
    print('rim streaks: mean', round(float(R_[has].mean()), 2), 'spread', round(float(R_[has].std()), 2), 'covered', round(float(has.mean()), 2)); R_ = np.clip(R_, rc['span'][0], rc['span'][1]) if rc.get('span') else R_; R_ = R_; top = 2.5 if not rc.get('read') else 1.25; enc = lambda v: (np.where(v <= .0031308, v * 12.92, 1.055 * np.maximum(v, 1e-9) ** (1 / 2.4) - .055) * 255).round().astype('uint8'); g3 = np.clip(R_ / top, 0, 1); wm = rc.get('warm', 0.); return enc(np.clip(L * top, 0, 1)), np.dstack([enc(g3 ** (1 + wm * e)) for e in (1., .35, -.35)])   # warm: 光の弱い所ほど赤茶に。同じ色のまま弱めると灰色のもやに見える

def innertips(h, d):
    """内がわの層（hair_back, hair_lining, hair_in）の毛先。あごと横の髪のすき間からのぞく。動画のうしろ姿の毛先（まっすぐ切れた所や細い糸）を使うと、四角い切れ端や糸くずに見えるので、先のとがった束がならぶ型だけで作る（外から見た形は変えない）。顔の横（およそ62度まで）は描かれた束のまま。境目は束のすき間に置き、束を縦に切らない。描かれた形と型を掛け合わせない（ずれた所が切れ端になる）。
    返す物: 髪がある所（すき間をうめた1枚を型で切った物）、境目より前、98度より後ろの束"""
    G, A = d['G'], d['A'] > .5; Hh, W = A.shape; u = h.u; y = np.interp(np.arange(Hh) / Hh * (len(G) - 1), np.arange(len(G)), G[..., 1].mean(1)); tip = float(d['tip']); T = np.arange(W) / W * 360 - 180; at = np.abs(T); low = A[(y > tip - 60 * u) & (y < tip - 6 * u)].mean(0); n_ = int(W * 26 / 360) | 1; w = lambda x: np.concatenate([x[:, -n_:], x, x[:, :n_]], 1)
    full = cv2.morphologyEx(w(A.astype('uint8')), cv2.MORPH_CLOSE, np.ones((1, n_), 'uint8'))[:, n_:-n_] > 0; up = full[np.abs(y - tip + 130 * u).argmin()]; lim = np.zeros(W); front = np.zeros(W, bool); rear = np.zeros(W, bool)
    for sg in (-1, 1):
        o = (T * sg >= 0); c = np.where(o & (at > 50) & (at < 78), low + np.abs(at - 62) * .012, 9.); b = at[int(c.argmin())]; x = np.maximum(at - b, 0); q = (x + 2.4 * np.sin(np.radians(x * 7)) + (1.6 + .5 * sg) * np.sin(np.radians(x * 17))) / 12.; q = np.maximum.accumulate(q[np.argsort(at)])[np.argsort(np.argsort(at))]; n = np.floor(q); p = q - n; e = np.where(p < .66, 1 - p / .66, (p - .66) / .34); l = tip + (9 * np.sin(n * 2.4 + sg) - 4 - 66 * e ** .8) * u; lim[o] = l[o]; front |= o & (at < b); rear |= o & (n > n[o & (at < 98)].max())
    return (full | ((y > tip - 130 * u)[:, None] & up[None])) & (y[:, None] < lim[None]), front, rear

def rooted(B, y, top):
    """上（高さ top）までつながっていない切れ端を落とす"""
    W = B.shape[1]; n, l, st, _ = cv2.connectedComponentsWithStats(np.hstack([B, B]).astype('uint8'), connectivity=4); k = np.unique(l[np.abs(y - top).argmin()]); ok = np.isin(l, k[k > 0]); return B & (ok[:, :W] | ok[:, W:])

def behind(h, d, P, dk):
    """うしろの髪の内がわの色。正面では、首と顔の横の束のあいだに見える。1色だと黒い空洞に見えるので、正面の絵のその場所の髪（すじと明るさ）を、正面から投影する。顔や首の線は入れない"""
    Hh, W = dk.shape[:2]; u = h.u; art = cv2.imread(h.W + '/art.png').astype('float32'); m = cv2.erode((h.lay['hair'] > .5).astype('uint8'), el(int(9 * u) | 1)) > 0; m[max(int(float(d['tip']) - 46 * u), 0):] = False; hc, sk = h.lay['haircol'], h.lay['skincol']; ga = gb(art, 2.); m &= (ga @ LUM < (hc * .72 + sk * .28) @ LUM) & (ga[..., 2] - ga[..., 0] < (hc[2] - hc[0]) + .14 * ((sk[2] - sk[0]) - (hc[2] - hc[0])))   # 毛先の高さより下は、上着が写っている
    f = pushpull(art, m, (2, 4, 8, 16)); near = SM((gb(m.astype('float32'), 7 * u) - .12) / .3); yy, xx = np.nonzero(m); ey = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); z = (yy > ey + 170 * u) & (np.abs(xx - CX - h.fx) < 230 * u); mc = np.median(art[yy[z], xx[z]], 0) if z.sum() > 200 else dk.reshape(-1, 3).mean(0) / .9; f = np.dstack([f, near]); nu = P.shape[0] // len(d['G']); G = P.reshape(len(d['G']), nu, 3).astype('float32'); mx, my = np.meshgrid((np.arange(W) + .5) / W * (nu - 1), (np.arange(Hh) + .5) / Hh * (len(G) - 1)); p = cv2.remap(G, mx.astype('float32'), my.astype('float32'), cv2.INTER_LINEAR); c = cv2.remap(f, p[..., 0] + CX, p[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    at = np.abs(np.arange(W) / W * 360 - 180); w = SM((at - 74) / 18.)[None, :, None] * SM((p[..., 1:2] - ey) / (60 * u)); k = c[..., 3:]; c = c[..., :3] * k + dk * (mc / np.maximum(dk.reshape(-1, 3).mean(0), 1)) * (1 - k); c = c * np.minimum(1, mc @ LUM * 1.12 / np.maximum(gb(c, 1.) @ LUM, 1))[..., None]; return np.clip(dk * (1 - w) + c * .9 * w, 0, 255)   # 絵のつやまで写すと、あごの奥の髪が灰色のもやに見えるので、髪の中くらいの明るさで止める   # 首と顔のうしろは絵がないので、同じ明るさのすじでうめる

def lining(h, d, back, tips=None):
    """内がわからだけ見える裏地。束と束のすき間（耳の横、毛先の切れこみ）を、髪の裏の色でふさぐ。下のはしは、とがった毛先の形にする。ななめから見た時、ほおの向こうに背景が抜けない。外からは見えないので、耳は隠れない"""
    G, A = d['G'], d['A'] > .5; Hh, W = A.shape; nv = len(G); u = h.u; y = np.interp(np.arange(Hh) / Hh * (nv - 1), np.arange(nv), G[..., 1].mean(1)); tip = float(d['tip']); ey = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); lim = np.interp(y, [ey - 120 * u, ey - 60 * u], [6, 42]) / 360 * W; k = np.arange(W) / W * 360; f = (k + 2.2 * np.sin(np.radians(k * 7)) + 1.4 * np.sin(np.radians(k * 17))) / 8.; f = f - np.floor(f); end = tip - 10 * u - 62 * u * np.abs(f / .62 - 1).clip(0, 1) ** 1.5 * (f < .62) - 62 * u * ((f - .62) / .38).clip(0, 1) ** 1.5; B = A.copy()
    for i in range(Hh):
        e = np.flatnonzero(np.diff(np.r_[A[i], A[i, :1]].astype(int)))
        if not len(e): continue
        for a, b in zip(e, np.r_[e[1:], e[0] + W]):
            if not A[i, (a + 1) % W] and b - a <= lim[i]: q = np.arange(a, b + 1) % W; B[i, q] |= (y[i] < tip - (78 - 44 * np.abs(np.linspace(-1, 1, len(q)))) * u) if h.edge else (y[i] < end[q])   # せまい切れこみは、描かれた毛先のまま開けておく
    if h.H.get('hair', {}).get('bangs', True): B = bangs(A, B, y, u)
    if h.edge: B = rooted(np.where(tips[1][None], B, tips[0] | (B & (y < tip - 130 * u)[:, None])), y, tip - 90 * u)   # 境目よりうしろは、すき間のない1枚を型で切った物
    bt = back['tex'][..., :3]; bk = (1 - SM((np.abs(np.arange(W) / W * 360 - 180) - 46) / 12.))[None, :, None]; bt = (bt * (1 - bk) + calm(bt) * bk).astype('uint8') if h.H.get('hair', {}).get('tidy') else bt; B = gb(np.concatenate([B[:, -60:], B, B[:, :60]], 1).astype('float32'), 3.)[:, 60:-60]; V = back['V'].copy(); O = d['O']; V[:, [0, 2]] = O[[0, 2]] + (V[:, [0, 2]] - O[[0, 2]]) * (.996 - .021 * SM((np.abs(back['th']) - 50) / 14.))[:, None]; return dict(name='hair_lining', V=V, T=back['T'], UV=back['UV'], tex=np.dstack([bt, (np.clip((B - .5) * 3 + .5, 0, 1) * 255).astype('uint8')]), cut=True, th=back['th'])

def seebrow(h, d):
    """前髪に透けて見えるまゆ（head.json の hair.see_brow）を、正面の絵の画素で髪の絵へ戻す。強さ 0〜1"""
    c = h.H.get('hair', {}); u = h.u; d = {k: d[k] for k in d.files} if hasattr(d, 'files') else dict(d); G = d['G'].astype(float).copy(); A = d['A']; nv, nu = G.shape[:2]; by = min(float(np.array(h.C['brow'][e])[:, 1].min()) for e in 'LR'); th = np.abs(np.arange(nu) * 360. / nu - 180)
    if c.get('see_brow'):
        art, sk = [cv2.imread(h.W + '/' + f).astype('float32') for f in ('art.png', 'skin.png')]; Hh, W = A.shape; m = np.zeros(sk.shape[:2], 'float32')
        for e in 'LR':
            b = np.array(h.C['brow'][e]); x0, x1, y0, y1 = int(b[:, 0].min() - 24 * u), int(b[:, 0].max() + 24 * u), int(b[:, 1].min() - 24 * u), int(b[:, 1].max() + 24 * u); I = sk[y0:y1, x0:x1] @ LUM; m[y0:y1, x0:x1] = I < np.percentile(I, 80) - 45
        m = gb(m, 1.2); mx, my = np.meshgrid((np.arange(W) + .5) / W * nu, (np.arange(Hh) + .5) / Hh * (nv - 1)); g = np.concatenate([G, G[:, :1]], 1).astype('float32'); p = cv2.remap(g, mx.astype('float32'), my.astype('float32'), cv2.INTER_LINEAR); at = np.abs(mx / nu * 360 - 180); k = cv2.remap(np.dstack([art, m]), p[..., 0] + CX, p[..., 1], cv2.INTER_LINEAR); a = (k[..., 3] * (at < 52) * float(c['see_brow']))[..., None]; d['C'] = (d['C'] * (1 - a) + k[..., :3] * a).clip(0, 255).astype('uint8')
    return d

def tidy(h, d):
    """横と後ろの髪の束のふちを引き直す（head.json の hair.tidy = 先を細くする長さ。絵の画素）。動画のコマごとに読んだふちには段が残り、束の先は平らに切れて、ひづめや細切れに見える。束ごとに左右のふちをたどり、短い切れ端と細い糸は落とし、残りのふちを、1つの先へ集まるなめらかな曲線に当てはめる。場所と向きは動画のまま"""
    d = {k: d[k] for k in d.files} if hasattr(d, 'files') else dict(d); G, u = d['G'], h.u; A0 = d['A'].astype('float32'); Hh, W = A0.shape; nv = len(G); y = np.interp(np.arange(Hh) / Hh * (nv - 1), np.arange(nv), G[..., 1].mean(1)); ry = Hh / (y[-1] - y[0]); ey = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); tip = float(d['tip']); q = W // 8; ln = float(h.H['hair']['tidy']) * u * ry; deg = W / 360; wp = lambda x: np.concatenate([x[:, -q:], x, x[:, :q]], 1); A = wp(A0); r1 = int(np.searchsorted(y, ey + 30 * u)); r2 = int(np.searchsorted(y, tip - 240 * u))
    fr = (1 - SM((np.abs(np.arange(A.shape[1]) - q - W / 2) / deg - 50) / 6.))[None] * (1 - SM((np.arange(Hh) - r1 + 40 * u * ry) / (30 * u * ry)))[:, None]; M = (A > .5).astype('uint8'); ga = cv2.connectedComponentsWithStats(((1 - M) * (np.arange(Hh)[:, None] < r1)).astype('uint8'), connectivity=4)
    for i in range(1, ga[0]):
        x_, y_, w_, h_, a_ = ga[2][i]
        if a_ < 9 * u * W / 1500 * h_ and a_ < 20000 and np.abs(x_ + w_ / 2 - q - W / 2) < 56 * deg: M[y_:y_ + h_, x_:x_ + w_][ga[1][y_:y_ + h_, x_:x_ + w_] == i] = 1   # 平均の幅が細いすき間
    A = A * (1 - fr) + np.clip((cv2.GaussianBlur(M.astype('float32'), (0, 0), sigmaX=2.6, sigmaY=5.) - .5) * 3 + .5, 0, 1) * fr   # 前髪は、ふちのざらつきと、糸のように細いすき間だけをならす
    S = cv2.GaussianBlur((A > .5).astype('float32'), (0, 0), sigmaX=1.2, sigmaY=6 * u * ry); k = SM((np.arange(Hh) - r1) / (30 * u * ry))[:, None]; S = A * (1 - k) + S * k; m = (S > .5).astype('uint8'); inv = cv2.connectedComponentsWithStats(1 - m, connectivity=4)
    for i in range(1, inv[0]):
        if inv[2][i][4] < 2500 and inv[2][i][1] > r1 and inv[2][i][1] + inv[2][i][3] < Hh: m[inv[1] == i] = 1   # 小さな穴
    run = lambda r: (lambda e: list(zip(e[::2], e[1::2])))(np.flatnonzero(np.diff(np.r_[0, m[r], 0].astype(int))))
    def trace():
        """束のつながり。1つ = [始まりの行, 左, 右, 親, 左はしの子か, 右はしの子か, 子の数]"""
        live = [[r2, [a], [b], None, 0, 0, 0] for a, b in run(r2)]; out = list(live)
        for r in range(r2 + 1, Hh):
            R = run(r); nx = []; used = set()
            for g in live:
                a, b = g[1][-1], g[2][-1]; c = [i for i, (p, z) in enumerate(R) if p < b and z > a and i not in used]
                if len(c) == 1: g[1].append(R[c[0]][0]); g[2].append(R[c[0]][1]); nx.append(g); used.add(c[0])
                elif c: k_ = [[r, [R[i][0]], [R[i][1]], g, i == c[0], i == c[-1], 0] for i in c]; g[6] = len(c); nx += k_; out += k_; used |= set(c)
            live = nx
        return out
    cut = 0
    for _ in range(8):
        z = [g for g in trace() if g[3] and not g[6] and (np.median(np.subtract(g[2], g[1])) < 1.3 * deg or len(g[1]) < (42 if max(np.subtract(g[2], g[1])) < 7 * deg else 14) * u * ry)]
        z = [g for g in z if not any(o is not g and o[3] is g[3] and np.sum(np.subtract(o[2], o[1])) < np.sum(np.subtract(g[2], g[1])) for o in z)]   # 1つの束の先が割れた時は、小さい方だけを落とす
        if not z: break
        for g in z:
            for i in range(len(g[1])): m[g[0] + i, g[1][i]:g[2][i]] = 0
        cut += len(z)
    T = trace(); N = S.copy(); N[r2:] = 0; X = np.arange(N.shape[1]) + .5; cnt = 0; dx = W / (2 * np.pi * np.median(np.hypot(*(G[nv * 3 // 4][:, [0, 2]] - d['O'][[0, 2]]).T)))   # 1画素の幅が何列か
    for g in T: g[1], g[2] = np.array(g[1], float), np.array(g[2], float)
    sm = lambda v: v if len(v) < 40 else cv2.GaussianBlur(np.r_[2 * v[0] - v[38:0:-1], v, 2 * v[-1] - v[-2:-40:-1]][None].astype('float32'), (0, 0), 6 * u * ry)[0, 38:38 + len(v)]
    for e, sg in ((1, 1), (2, -1)):   # 左右のふちを、親から子へ続く1本の線にしてからならす。切れ端を落とした跡の段は、手前からのなだらかな線にする
        for g in T:
            if g[3] and g[3 + e]: continue
            ch = [g]
            while (c := next((c for c in T if c[3] is ch[-1] and c[3 + e]), None)): ch.append(c)
            v = np.concatenate([c[e] for c in ch]); J = np.diff(v)
            for a in np.flatnonzero(J * sg > .5 * deg)[::-1] + 1: n = max(min(int((abs(J[a - 1]) / dx * 1.8 + 40 * u) * ry), a), 1); i = np.arange(len(v)); v += J[a - 1] * SM((i - (a - n)) / n) * (i < a)
            v = sm(v); n = 0
            for c in ch: c[e][:] = v[n:n + len(c[e])]; n += len(c[e])
    for r0, L, R, p, _a, _b, kids in T:
        n = len(L); w = R - L
        if not kids and n >= 12 and L[0] >= 1 and R[0] <= N.shape[1] - 1:
            M = int(min(.85 * n, ln)); i0 = n - M; w0 = np.median(w[max(i0 - 4, 0):i0 + 5]); t = np.clip((np.arange(n) - i0) / max(M - 1, 1), 0, 1); wn = np.minimum(w, w0 * (1 - t) ** .6); c0, c1 = (L[i0] + R[i0]) / 2, np.median(((L + R) / 2)[-max(n // 16, 5):]); a = .5 + np.clip((c1 - c0) / max(w0, 1) * 1.3, -.5, .5); L2, R2 = L + (w - wn) * a, R - (w - wn) * (1 - a); xt = (L2[-1] + R2[-1]) / 2; s = 1 - np.arange(n) / (n - 1.); Q = np.stack([s ** .75, s, s ** 2], 1); fit = lambda v: xt + Q @ np.linalg.solve(Q.T @ Q + 1e-3 * np.eye(3), Q.T @ (v - xt)); F0, F1 = fit(L2), fit(R2); b = SM(np.arange(n) / min(40 * u * ry, .5 * n)); mid = (F0 + F1) / 2; F0, F1 = np.minimum(F0, mid), np.maximum(F1, mid); L, R = L + (F0 - L) * b, R + (F1 - R) * b; cnt += 1
        for i in range(n): x0, x1 = int(max(L[i] - 3, 0)), int(min(R[i] + 4, N.shape[1])); N[r0 + i, x0:x1] = np.maximum(N[r0 + i, x0:x1], np.clip(np.minimum(X[x0:x1] - L[i], R[i] - X[x0:x1]) + .5, 0, 1))
    z = slice(r2 - 40, Hh); v = cv2.GaussianBlur(N[z], (0, 0), sigmaX=1.5, sigmaY=2.5 * u * ry); N[z] = np.clip((v - .5) * 2.2 + .5, 0, 1)
    C = wp(d['C']).astype('float32'); D0 = cv2.distanceTransform((A > .5).astype('uint8'), 2, 5); lt = C @ LUM > (np.array(h.lay['haircol']) * .75 + np.array(h.lay['skincol']) * .25) @ LUM; ok = (A > .6) & ((D0 > 5) | (np.arange(Hh)[:, None] < r1)) & ~(cv2.dilate(lt.astype('uint8'), np.ones((5, 5), 'uint8')) & (cv2.distanceTransform((A > .5).astype('uint8'), 2, 5) < 12) & (fr > .3)).astype(bool); kc = np.maximum(k, fr)[..., None]; C = C * (1 - kc) + np.where(ok[..., None], C, pushpull(C.astype('uint8'), ok, (2, 4, 8, 16, 32))) * kc; D1 = cv2.distanceTransform((N > .5).astype('uint8'), 2, 5); W_ = (N > .5).astype('float32'); wb = cv2.GaussianBlur(W_, (0, 0), sigmaX=1.2, sigmaY=5 * u * ry); B = cv2.GaussianBlur(C * W_[..., None], (0, 0), sigmaX=1.2, sigmaY=5 * u * ry) / np.maximum(wb, 1e-3)[..., None]; b = (np.exp(-(D1 / 9.) ** 2) * k * (wb > .05))[..., None]; C = C * (1 - b) + B * b; C *= (1 - .45 * np.exp(-(D1 / 5.) ** 2) * k * (wb > .05))[..., None]   # ふちの色は、段々の暗い線を外して内がわの色を広げ、細い暗い線を引き直す
    un = lambda x: x[:, q:q + W]; d['A'] = un(N).astype(d['A'].dtype); d['C'] = un(C).clip(0, 255).astype('uint8'); print('tidy: locks', cnt, 'scraps dropped', cut); return d

def calm(tex, W0=None):
    """髪の内がわの色を、絵のすじや毛先の線が残らない静かな色にする（内がわの部品どうしの色の境目が見えないように、同じ物を使う）"""
    n = 200; t = tex[..., :3].astype('float32'); return cv2.resize(gb(cv2.resize(np.concatenate([t[:, -n:], t, t[:, :n]], 1), None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA), 12.), (t.shape[1] + 2 * n, t.shape[0]), interpolation=cv2.INTER_LINEAR)[:, n:-n]

def drape(h, d, keep):
    """毛先のたれ方（head.json の hair.drape = 毛先の内巻きを残す割合。0〜1）。毛先の近くでは束が先細りになるので、動画の輪郭から読んだ半径が小さくなりすぎ、毛先が内へ折れて見える（先細りは抜き型にもあるので、二重に数えている）。半径の減りを弱める。もう1つ、顔の横の束と耳のうしろの髪のあいだは髪のないすき間で、面が深くへこむ。へこみに毛先が落ちると、束がねじれて丸いこぶに見えるので、両側の束をまっすぐ結んだ面までへこみを戻す"""
    d = {k: d[k] for k in d.files} if hasattr(d, 'files') else dict(d); u = h.u; G = d['G'].astype(float).copy(); O = d['O']; nv, nu = G.shape[:2]; tip = float(d['tip']); ey = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); y = G[..., 1].mean(1); X = G[..., [0, 2]] - O[[0, 2]]; T = np.arange(nu) * 360. / nu - 180
    k = .55 * SM((y - ey + 70 * u) / (70 * u)) + .45 * SM((y - ey - 50 * u) / (90 * u)); on = np.flatnonzero(k > 0); sm = lambda v: cv2.GaussianBlur(v[:, None].astype('float32'), (1, 0), sigmaX=.01, sigmaY=5., borderType=cv2.BORDER_REPLICATE)[:, 0]
    for sg in (-1, 1):   # 結ぶ位置は高さで変えず、前後の行でならす（行ごとに動くと、横の束のうしろのふちが波打つ）
        f = np.flatnonzero((T * sg > 48) & (T * sg < 70)); a = f[np.hypot(*np.moveaxis(X[on][:, f], -1, 0)).mean(0).argmax()]; b = int(np.abs(T - sg * 93).argmin()); j = np.arange(min(a, b), max(a, b) + 1); t = np.abs(T[j] - T[a]) / abs(T[b] - T[a]); Pa, Pb = [np.stack([sm(X[on][:, q, e]) for e in (0, 1)], -1) for q in (a, b)]; c = Pa[:, None] * (1 - t)[None, :, None] + Pb[:, None] * t[None, :, None]; r = np.hypot(X[np.ix_(on, j)][..., 0], X[np.ix_(on, j)][..., 1]); R = np.maximum(np.hypot(c[..., 0], c[..., 1]), 1e-6); e_ = np.minimum(t, 1 - t) * (len(j) - 1); q_ = np.clip(e_ / 1.5, 0, 1); g = 1 + (R / np.maximum(r, 1e-6) - 1) * q_[None]; g = np.where(np.minimum(t, 1 - t) > .12, g, np.maximum(g, 1)); X[np.ix_(on, j)] *= (1 + (g - 1) * k[on][:, None])[..., None]
    r = np.hypot(X[..., 0], X[..., 1]); w = 1 - (1 - keep) * SM((y - (tip - 150 * u)) / (70 * u)); r2 = r.copy(); sh = np.diff(r, axis=0)
    for i in range(1, nv): r2[i] = r2[i - 1] + np.where(sh[i - 1] < 0, sh[i - 1] * w[i], sh[i - 1])
    X *= (r2 / np.maximum(r, 1e-6))[..., None]; G[..., [0, 2]] = X + O[[0, 2]]; d['G'] = G.astype(d['G'].dtype); return d

def earopen(h, d, sink):
    """耳のまわりを開ける（head.json の hair.ear_open = 横の束のうしろのふちを、顔へ寄せる量。絵の画素）。髪は軸のまわりに丸くふくらんでいるので、横の束のうしろのふちが浮き、正面から30度までの向きで耳をふさぐ。
    うしろの髪の前ぶちは、高さごとの半径の波をならす（波は、ななめで、くねった髪に見える）"""
    d = {k: d[k] for k in d.files} if hasattr(d, 'files') else dict(d); u = h.u; G = d['G'].astype(float).copy(); nv, nu = G.shape[:2]; ey = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); tip = float(d['tip']); A = d['A'] > .5; yr = G[..., 1].mean(1); R = np.hypot(G[..., 0], G[..., 2]); th = np.degrees(np.arctan2(G[..., 0], -G[..., 2])); dy = float(np.median(np.diff(yr)))
    for sg in (1, -1):
        r = np.clip((np.interp(np.linspace(ey + 60 * u, ey + 170 * u, 9), yr, np.arange(nv)) / (nv - 1) * (A.shape[0] - 1)).astype(int), 0, A.shape[0] - 1); t = np.arange(50, 100, .25); m = A[r][:, np.clip(((sg * t + 180) / 360 * A.shape[1]).astype(int), 0, A.shape[1] - 1)].mean(0) > .5; g = np.flatnonzero(~m)
        if len(g) < 8: print('ear_open', 'L' if sg > 0 else 'R', 'no opening found'); continue
        g = g[np.r_[0, np.flatnonzero(np.diff(g) > 8) + 1][-1]:]; a0, a1 = t[g[0]], t[g[-1]]; q = th * sg; v = SM((yr - ey + 40 * u) / (70 * u))[:, None]; w = SM((q - a0 + 13) / 12.) * (1 - SM((q - a1 + 5) / 5.)); S = cv2.GaussianBlur(R.astype('float32'), (0, 0), sigmaX=.01, sigmaY=70 * u / dy, borderType=cv2.BORDER_REPLICATE); k = SM((q - a1 + 6) / 5.) * (1 - SM((q - a1 - 14) / 16.)) * v * (1 - SM((yr - tip + 150 * u) / (90 * u)))[:, None]
        N = R - float(sink) * u * w * v; N = N * (1 - k) + S * k; f = N / np.maximum(R, 1); G[..., 0] *= f; G[..., 2] *= f; R = N; print('ear_open', 'L' if sg > 0 else 'R', 'opening', a0, a1, 'edge moved by at most', round(float(np.abs((S - R) * k).max()), 1))
    d['G'] = G.astype(d['G'].dtype); return d
def lockfront(h, d, push):
    """顔の横の束の毛先を手前へ寄せる（head.json の hair.lock_front。絵の画素）。前後にだけ動かすので、正面は変わらない。真横で、束が下へ行くほど奥へ逃げて細くなる時に使う"""
    d = {k: d[k] for k in d.files} if hasattr(d, 'files') else dict(d); G = d['G'].astype(float).copy(); ey = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); th = np.abs(np.degrees(np.arctan2(G[..., 0], -G[..., 2])))
    G[..., 2] -= float(push) * h.u * SM((G[..., 1] - ey - 40 * h.u) / (300 * h.u)) * SM((th - 20) / 14.) * (1 - SM((th - 46) / 22.)); d['G'] = G.astype(d['G'].dtype); return d
def tuft(h, d, top, tip):
    """耳の前へ下りる、とがった束（head.json の hair.ear_tuft = [付け根の高さ, 先の高さ]。目の高さから下向きに、絵の画素）。顔の横の束と耳のうしろの髪のあいだは、動画のコマごとに読むと上のはしが水平に切れて、ぎざぎざになる。横の束のふちをまっすぐ上へのばし、うしろの髪から先のとがった束が下りる形に引き直す"""
    d = {k: d[k] for k in d.files} if hasattr(d, 'files') else dict(d); G, u = d['G'], h.u; A, C = d['A'].astype('float32').copy(), d['C'].astype('float32'); Hh, W = A.shape; nv = len(G); y = np.interp(np.arange(Hh) / Hh * (nv - 1), np.arange(nv), G[..., 1].mean(1)); ey = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); T = (np.arange(W) + .5) / W * 360 - 180; y0, y1 = ey + top * u, ey + tip * u; new = np.zeros((Hh, W), 'float32')
    for sg in (-1, 1):
        j = np.flatnonzero((T * sg > 52) & (T * sg < 98)); j = j if sg > 0 else j[::-1]; a = T[j] * sg; R = [];
        for r in np.flatnonzero((y > ey + 110 * u) & (y < ey + 210 * u))[::6]:
            q = np.flatnonzero(A[r, j] < .5); g = np.split(q, np.flatnonzero(np.diff(q) > 3) + 1) if len(q) else []; g = max(g, key=len) if g else []
            if len(g) > 24: R.append((y[r], a[g[0]], a[g[-1]]))
        if len(R) < 8: continue
        R = np.array(R); fa, fb = np.polyfit(R[:, 0], R[:, 1], 1), np.polyfit(R[:, 0], R[:, 2], 1); z = (y > y0 - 60 * u) & (y < ey + 130 * u); r = np.flatnonzero(z); a0, a1 = np.median(R[:, 1]) + (y[r] - R[:, 0].mean()) * np.clip(fa[0], -.02, .02), np.median(R[:, 2]) + (y[r] - R[:, 0].mean()) * np.clip(fb[0], -.02, .02); a1 = a1 - 5. * (1 - SM((y[r] - ey - 60 * u) / (70 * u))); t = (a[None] - a0[:, None]) / (a1 - a0)[:, None]; p = .3
        lim = np.where(t < p, y0 + (y1 - y0) * np.clip(t / p, 0, 1) ** 1.5, y1 - (y1 - y0) * .82 * np.clip((t - p) / (1 - p) * 1.2, 0, 1) ** .7); dy = abs(np.median(np.diff(y))); da = 360. / W; hx = np.minimum(np.clip((a[None] - a0[:, None]) / da + .5, 0, 1), np.clip((a1[:, None] - a[None]) / da + .5, 0, 1)); hole = hx * np.clip((y[r][:, None] - lim) / dy * .5 + .5, 0, 1); k = SM((ey + 130 * u - y[r]) / (24 * u))[:, None]; m = (t > -.35) & (t < 1.35); ix = np.ix_(r, j); old = A[ix]; v = np.where(m, old * (1 - k) + (1 - hole) * k, old); A[ix] = v; new[ix] = np.maximum(new[ix], (m * k * 1.).astype('float32'))
    v = cv2.GaussianBlur(A, (0, 0), 1.5); A = A * (1 - (new > 0)) + np.clip((v - .5) * 2.2 + .5, 0, 1) * (new > 0); O_ = d['A'] > .6; ok = O_ & (cv2.distanceTransform(O_.astype('uint8'), 2, 5) > 7); f = pushpull(C.astype('uint8'), ok | (new == 0) & O_, (2, 4, 8, 16, 32)).astype('float32'); w = np.where(ok, 0, new)[..., None]; C = C * (1 - w) + f * w; D = cv2.distanceTransform((A > .5).astype('uint8'), 2, 5); C *= (1 - .45 * np.exp(-(D / 5.) ** 2) * new)[..., None]; d['A'], d['C'] = A.astype(d['A'].dtype), C.clip(0, 255).astype('uint8'); return d

def earshade(h, tex):
    """耳の前がわ（横髪のすぐうしろ）に、髪が落とす影を入れる（head.json の ear_shade = 濃さ）。影がないと、正面で耳たぶだけが白く浮いて、顔がもう一回り大きく見える"""
    c = getattr(h, 'castcol', np.array([.78, .84, .97])); t = tex.astype('float32'); a = t[..., 3] > 127; x = np.arange(t.shape[1]) / t.shape[1]; m = (float(h.H['ear_shade']) * (1 - SM((x - .42) / .22)))[None, :, None]; t[..., :3] *= 1 - m + m * c; return t.clip(0, 255).astype('uint8')

def trimrim(tex):
    """耳の輪郭線の、前のはし。耳の前へ下りる束（hair.ear_tuft）の手前に、短い黒い線だけが残るので消す"""
    t = tex.copy(); a, b = int(.262 * t.shape[0]), int(.47 * t.shape[1]); t[:a, :b, 3] = 0; return t

def tuck(h, d):
    """前髪の毛先を額へ寄せる（head.json の hair.tuck。絵の画素）。前後にだけ動かすので正面は変わらない。大きくすると前髪の横顔がくびれるので、束の厚み（hair.fringe）と一緒に小さく使う"""
    d = {k: d[k] for k in d.files} if hasattr(d, 'files') else dict(d); u = h.u; G = d['G'].astype(float).copy(); nu = G.shape[1]; by = min(float(np.array(h.C['brow'][e])[:, 1].min()) for e in 'LR'); th = np.abs(np.arange(nu) * 360. / nu - 180); x, y = G[..., 0], G[..., 1]; t = np.clip((y - by + 170 * u) / (230 * u), 0, 1); t = t * t * (3 - 2 * t) * (1 - SM((th - 22) / 30.))[None] * (1 - SM((y - by - 110 * u) / (80 * u))); z = h.S(x, y) - 12 * u; G[..., 2] = np.maximum(np.minimum(G[..., 2] + t * float(h.H['hair']['tuck']) * u, z), G[..., 2]); d['G'] = G.astype(d['G'].dtype); return d

def temple(h, d):
    """こめかみから頬の横髪の内がわのふちを、正面の絵の形と色に合わせる。head.json の hair.temple = {"L": [[x, y], ...], "R": [...]}（絵の画素。前髪の下のふちから、横髪の内がわのふちを下へなぞった線。細い毛先も往復してなぞる）。動画から読んだふちは少し細く、前髪とのつなぎ目に肌の角や茶色いにじみが出る"""
    d = {k: d[k] for k in d.files} if hasattr(d, 'files') else dict(d); G, C, A = d['G'], d['C'].astype('float32'), d['A'].astype('float32').copy(); u = h.u; Hh, W = A.shape; nv, nu = G.shape[:2]; k = W / 360.; art = cv2.imread(h.W + '/art.png').astype('float32'); hh, w = art.shape[:2]
    g = np.concatenate([G, G[:, :1]], 1).astype('float32'); q = np.meshgrid((np.arange(W, dtype='float32') + .5) / W * nu, (np.arange(Hh, dtype='float32') + .5) / Hh * (nv - 1)); P = cv2.remap(g, q[0], q[1], cv2.INTER_LINEAR); th = np.abs((np.arange(W) + .5) / k - 180)
    for e, L in h.H['hair']['temple'].items():
        L = np.array(L, float); s = 1 if e == 'L' else -1; y0, y1 = L[0, 1], L[-1, 1]; far = L[:, 0].max() + 90 * u if s > 0 else L[:, 0].min() - 90 * u; m = gb(polymask(np.r_[L, [[far, y1], [far, y0]]], hh, w).astype('float32'), .7)
        c0, c1 = (W // 2, int(W * .75)) if s > 0 else (W // 4, W // 2); x, y, t = P[:, c0:c1, 0], P[:, c0:c1, 1], th[c0:c1]; M = cv2.remap(m, x + CX, y, cv2.INTER_LINEAR); c = cv2.remap(art, x + CX, y, cv2.INTER_CUBIC); now = A[:, c0:c1]; lk = np.median([t[(M[r] > .5)].min() for r in range(Hh) if (M[r] > .5).any()])   # lk = ふちの角度
        w1 = np.clip((y1 - y) / (76 * u), 0, 1); w1 = w1 * w1 * (3 - 2 * w1); on = (y > y0) & (y < y1) & (t < lk + 14); f = SM((lk + 9 - t) / 5.)[None]   # f = 束の外がわでは、動画の色と形のまま
        q0 = M.copy(); lo = y > y1 - 78 * u
        if lo.any():   # 下の端では、絵のふちから今のふちへ、なめらかに移す
            for r in np.flatnonzero(lo.any(1) & on.any(1)): z = np.argsort(t); a_, b_ = [t[z][np.argmax(v[r][z] * (t[z] > lk - 12) > .5)] for v in (M, now)]; v = w1[r].mean(); q0[r] = np.clip((t - (a_ * v + b_ * (1 - v))) * k + .5, 0, 1)
        new = np.where(on, np.maximum(q0 * (t > lk - 16), now * (1 - f)), now); zn = cv2.remap(cv2.dilate(m, el(int(17 * u) | 1)), x + CX, y, cv2.INTER_LINEAR) > .5; rp = np.clip((y - y0) / (24 * u), 0, 1); z = np.argsort(t); i5 = int(np.searchsorted(t[z], lk + 5)); oe = np.full(Hh, 0.)
        for r in np.flatnonzero(on.any(1)): v = now[r][z] > .5; j = np.flatnonzero(v[i5 - int(4 * k):i5 + int(8 * k)]); j = i5 - int(4 * k) + (j[np.abs(j - 4 * k).argmin()] if len(j) else 0); oe[r] = t[z][j - int(np.argmin(v[j::-1]))] if len(v[:j]) and not v[:j].all() else 0.   # oe = 今の束の内がわのふち。それより外は、今の形のまま（髪のない所に板を作らない）
        nr = np.clip((oe[:, None] + 3 - t) * 2, 0, 1); new = np.where(on & (t > lk - 16) & (zn | (y > y1 - 76 * u)), (q0 * nr + now * (1 - nr)) * rp + now * (1 - rp), now); a = (on * f * w1 * np.clip(M * 2 - .5, 0, 1) * np.clip((y - y0) / (30 * u), 0, 1))[..., None]
        print('temple', e, 'edge', round(float(lk), 1), 'added', int(((new > .5) & (now <= .5)).sum()), 'removed', int(((new <= .5) & (now > .5)).sum())); C[:, c0:c1] = C[:, c0:c1] * (1 - a) + c * a; A[:, c0:c1] = new
    d['A'] = A; d['C'] = C.clip(0, 255).astype(d['C'].dtype); return d

def fringe(h, d, tex=None):
    """前髪の束の厚み（head.json の hair.fringe = 奥行き。絵の画素）。前髪は1枚の面なので、横から見ると束のあいだに背景が細く抜ける。せまいすき間のふちから、まっすぐ奥へ向かう面を立てる。毛先と外のふちでは、奥の辺を束の内がわへ寄せ、くさび形にする（まっすぐ奥へのばすと、切りそろえた前髪に見える）。正面からは面のふちしか向かないので見えない"""
    G, C, A = d['G'], d['C'], d['A']; nv, nu = G.shape[:2]; Hh, W = A.shape; u = h.u; dp = float(h.H['hair']['fringe']) * u; g = np.concatenate([G, G[:, :1]], 1).astype('float32'); by = min(np.asarray(h.C['eye'][e]['iris'])[1] for e in 'LR') - 330 * u; c0, c1 = [int((t + 180) / 360 * W) for t in (-58, 58)]; m = np.zeros((Hh, W), 'uint8'); m[:, c0:c1] = A[:, c0:c1] > .5; col = gb(np.minimum(C, np.array(h.lay['haircol']) * 1.15).astype('float32'), 5.) * .8; V, F, UV, tx, n0 = [], [], [], [], 0
    px = W / float(np.linalg.norm(np.diff(g[nv // 2, :, [0, 2]], axis=1), axis=0).sum()); dn = gb((A > .5).astype('float32'), 11 * u * px); gx, gy = np.gradient(dn, axis=1), np.gradient(dn, axis=0); at_ = lambda I, q: cv2.remap(I.astype('float32'), q[None, :, 0].astype('float32'), q[None, :, 1].astype('float32'), cv2.INTER_LINEAR)[0]; pos = lambda q: cv2.remap(g, ((q[:, 0] + .5) / W * nu).astype('float32')[None], ((q[:, 1] + .5) / Hh * (nv - 1)).astype('float32')[None], cv2.INTER_LINEAR)[0]
    for q in cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)[0]:
        q = q[:, 0].astype('float32')
        if len(q) < 40: continue
        q = np.c_[cv2.GaussianBlur(np.r_[q[-9:], q, q[:9]], (1, 0), sigmaX=.01, sigmaY=1.5)[9:-9]][::3] if len(q) > 60 else q; p = cv2.remap(g, ((q[:, 0] + .5) / W * nu).astype('float32')[None], ((q[:, 1] + .5) / Hh * (nv - 1)).astype('float32')[None], cv2.INTER_LINEAR)[0]; e = np.roll(np.arange(len(q)), -1); ok = (q[:, 0] > c0 + 4) & (q[:, 0] < c1 - 5) & (p[:, 1] > by) & (p[:, 1] < (by + 330 * u + 70 * u if h.H['hair'].get('tidy') else 1e9)) & (np.linalg.norm(p[e] - p, axis=1) < 14 * u); ok &= ok[e]
        z = h.S(p[:, 0], p[:, 1]) - 3 * u; k_ = SM((at_(dn, q) - .52) / .2); t_ = SM((at_(dn, q) - .12) / .2); v_ = np.stack([at_(gx, q), at_(gy, q)], 1); v_ /= np.maximum(np.linalg.norm(v_, axis=1, keepdims=True), 1e-6); li = (1 - k_) * .9 * dp * px; fit = np.zeros(len(q))
        for r_ in (.2, .4, .6, .8, 1.): fit = np.where((at_(A, q + v_ * (li * r_ + 1.5 * px)[:, None]) > .6) & (fit >= r_ - .21), r_, fit)   # 奥の辺は束の内がわに収める。細い毛先ではみ出すと、正面から毛先が角ばって見える
        lp = lambda v, w: np.minimum(gb(np.r_[v[-12:], v, v[:12]].astype('float32')[None], w)[0, 12:-12], v); fit = np.minimum.reduce([np.roll(fit, r_) for r_ in range(-3, 4)]); fit = lp(fit, 6. if tex is not None else 2.5) * (1. if tex is None else 0.); q_ = q + v_ * (li * fit)[:, None]; t_ = t_ * fit; k_ = gb(np.r_[k_[-12:], k_, k_[:12]].astype('float32')[None], 2.)[0, 12:-12]; b = pos(q_); dz = np.maximum(k_, .5 * t_) if tex is None else (lambda v: cv2.GaussianBlur(np.r_[v[-40:], v, v[:40]].astype('float32')[None], (0, 0), 9.)[0, 40:-40] if len(v) > 40 else v)(k_ * SM((at_(dn, q) - .3) / .3)); b[:, 2] = np.maximum(np.minimum(b[:, 2] + dp * dz, z), b[:, 2] + 1.); a = p.copy() if tex is None else pos(q + v_ * 2.4 * u * px); a[:, 2] += 1.; n = len(p); i = np.flatnonzero(ok); V += [a, b]; F.append(np.concatenate([np.stack([i, e[i], i + n], 1), np.stack([e[i], e[i] + n, i + n], 1)]) + n0); t = np.c_[(q[:, 0] + .5) / W, (q[:, 1] + .5) / Hh]; UV += [t, t]; n0 += 2 * n
    if not F: return []
    V = np.concatenate(V).astype(float); k = max(1, W // 1024); im = cv2.resize(calm(tex) if tex is not None else pushpull(col.astype('uint8'), A > .5, (2, 4, 8, 16, 32)), (W // k, Hh // k), interpolation=cv2.INTER_AREA); j, inv = np.unique(np.concatenate(F), return_inverse=True); UV = np.concatenate(UV); print('fringe thickness: quads', len(inv) // 6); return [dict(name='hair_fringe', V=V[j], T=inv.reshape(-1, 3), UV=UV[j], tex=np.dstack([im.astype('uint8'), np.full(im.shape[:2], 255, 'uint8')]), two=True, cut=True, th=UV[j][:, 0] * 360 - 180)]

def bangs(A, B, y, u, side=50., wide=24.):
    """前髪の裏地。正面は、まゆの上で束のすき間（wide 度まで）だけをうめ、下のはしは、となりあう毛先のあいだで V の形に上げる。広いひたいまでうめると、まゆの高さで横一文字に切れた黒い段になり、うめないと、横から見た前髪が糸のようにばらける。裏地なので、正面から見えるひたいは隠れない"""
    Hh, W = A.shape; k = W / 360; T = np.arange(W) / k - 180; z = np.abs(T) < side; B = B.copy(); B[:, z] = A[:, z]; n = int(wide * k) | 1; c0, c1 = np.flatnonzero(z)[[0, -1]]; p = n; S = np.s_[:, c0 - p:c1 + 1 + p]; M = A[S].astype('uint8'); C = (cv2.morphologyEx(M, cv2.MORPH_CLOSE, np.ones((1, n), 'uint8')) > 0) & (M == 0); m, l, st, _ = cv2.connectedComponentsWithStats(C.astype('uint8'), connectivity=4); o = np.zeros(C.shape, bool); dy = abs(float(np.median(np.diff(y))))
    for i in range(1, m):
        x, r, w, hh, q = st[i]
        if q < 30: continue
        g = l[r:r + hh, x:x + w] == i; b = hh - 1 - np.argmax(g[::-1], 0); e = np.flatnonzero(g[max(int(b.max()) - 3, 0):].any(0)); t = np.clip((np.arange(w) - e[0]) / max(e[-1] - e[0], 1), 0, 1); up = min(22 * u / dy, .4 * hh) * (1 - np.abs(2 * t - 1) ** 1.6); up = np.where((np.arange(w) >= e[0]) & (np.arange(w) <= e[-1]), up, 0); lim = b.max() - up; o[r:r + hh, x:x + w] |= g & (np.arange(hh)[:, None] < lim[None])
    B[S] |= o & z[c0 - p:c1 + 1 + p][None]; return B

def lockfill(h, ys, xe, sg, ey):
    """顔の横の束の内がわの丸み（行ごとの幅）。髪は薄い面なので、正面では束が絵より細く見え、耳が出すぎる。正面の絵の、束と肌のさかいまでの差を測る。目の高さから耳たぶまで"""
    u = h.u; hair = h.lay['hair'] > .5; hh = cv2.morphologyEx(hair.astype('uint8'), cv2.MORPH_OPEN, np.ones((1, int(26 * u) | 1), 'uint8')) > 0; lobe = h.earbox()[2]; d = np.full(len(ys), np.nan)
    for i, y in enumerate(ys):
        if not ey + 10 * u < y < lobe or int(y) >= len(hh): continue
        c = int(CX + xe[i]); k = np.arange(-int(34 * u), int(60 * u)) ; v = hh[int(y), np.clip(c + sg * k, 0, hh.shape[1] - 1)]; j = np.flatnonzero(v)
        if len(j): d[i] = -k[j[0]]
    ok = np.isfinite(d)
    if ok.sum() < 6: return np.zeros(len(ys))
    d = np.interp(np.arange(len(ys)), np.flatnonzero(ok), np.clip(d[ok], 0, 30 * u)); d = cv2.medianBlur(d[None].astype('float32'), 5)[0]; d = np.minimum(d, np.median(d[ok]) * 1.5); d = cv2.GaussianBlur(d[None], (0, 0), 3., borderType=cv2.BORDER_REPLICATE)[0]; d = d * SM((ys - ey + 100 * u) / (40 * u)) * (1 - SM((ys - lobe - 10 * u) / (90 * u))); print('side lock', 'L' if sg > 0 else 'R', 'inner roundness (height, width)', [(round(float(y)), round(float(v))) for y, v in zip(ys[::8], d[::8])]); return d.astype(float)

def ear_side(h, C, A, rr, ee, sg, w):
    """耳のうしろの壁の絵: となりの髪（耳のうしろのふちから後ろ）の絵を、ふちで折り返して続ける。1色で塗ると、正面とななめで、耳のうしろに平らな四角が見える"""
    Hh, Ww = A.shape; ok = cv2.distanceTransform((A > .6).astype('uint8'), 2, 5) > 6; F = pushpull(C, ok, (2, 4, 8, 16, 32)).astype('float32'); qx = (sg * (ee[:, None] + 1.5 + np.linspace(0, 1, w)[None] * 24) + 180) / 360 * Ww; t = cv2.remap(F, qx.astype('float32'), np.repeat(rr[:, None], w, 1).astype('float32'), cv2.INTER_LINEAR); return t * (.94 - .22 * SM(np.linspace(0, 1, w) / .8))[None, :, None]

def thick(h, d, back=None):
    """髪束の厚み。髪は1枚の面なので、束の端から内へ向かう面がないと、ななめから見た時に顔とのあいだに向こうが透ける。
    lock = 顔の横の束の前の端から、まっすぐ奥へ、顔の面まで（正面からは見えない）。rear = 耳の所のすき間の後ろの端から、横に、首の近くまで（真横からは見えない）"""
    G, C, A = d['G'], d['C'], d['A']; nv, nu = G.shape[:2]; Hh, Ww = A.shape; u = h.u; ey = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); tip = float(d['tip']); O = []; T = (np.arange(Ww) + .5) / Ww * 360 - 180; yr = np.interp(np.arange(Hh) / Hh * (nv - 1), np.arange(nv), G[..., 1].mean(1)); nk = h.neck(); D = d['th']; ears = {q['name'][3:]: q['V'] for q in ear.parts(h)} if h.H.get('hair', {}).get('ear_clear') else {}
    def at(t, y): j = (t + 180) / 360 * nu; a = G[:, int(j) % nu] * (1 - j % 1) + G[:, (int(j) + 1) % nu] * (j % 1); return np.array([np.interp(y, a[:, 1], a[:, i]) for i in (0, 2)])
    for sg, nm in ((1, 'L'), (-1, 'R')):
        for kind, lo, hi, y0 in (('lock', 26, 66, ey - (84 if h.edge else 60) * u), ('rear', 60, 112, ey - 90 * u))[:1 if h.edge and not h.H.get('hair', {}).get('rear_wall') else 2]:   # 裏地がある時、耳のうしろの壁はいらない
            ys = np.linspace(y0, tip, 46); r = np.clip(np.searchsorted(yr, ys), 0, Hh - 1); t = np.arange(lo, hi, .125); col = lambda q: (np.clip(((sg * q + 180) / 360 * Ww).astype(int), 0, Ww - 1)); B = A[r][:, col(t if kind == 'rear' else np.arange(26, 100, .125))] > .5; t = t if kind == 'rear' else np.arange(26, 100, .125); e = np.full(len(ys), np.nan); bk = np.full(len(ys), 80.)
            for i, b in enumerate(B):
                if kind == 'lock': k = np.flatnonzero(b); g_ = np.split(k, np.flatnonzero(np.diff(k) > 1) + 1) if len(k) else []; k = next((v for v in g_ if len(v) * .125 > 5.), k); e[i] = t[k[0]] if len(k) else np.nan; w = np.flatnonzero(~b[k[0]:]) if len(k) else []; bk[i] = t[k[0] + w[0]] if len(w) else 80.   # 束の後ろの端
                else:
                    k = np.flatnonzero(~b); k = k[k < len(b) - 8]
                    if len(k) > 3 and b[k[-1] + 1:].all(): e[i] = t[k[-1]] + .3
            ok = np.isfinite(e)
            if ok.sum() < 8: continue
            i0, i1 = np.flatnonzero(ok)[[0, -1]]
            if kind == 'lock' and h.edge: q = np.arange(len(ys)); v = np.interp(q, q[ok], e[ok]); z = (ys > ey + 40 * u) & (ys < ey + 170 * u); v = np.maximum(v, np.median(v[z]) - 2 if z.any() else 0); w = int(40 * u / (ys[1] - ys[0])) * 2 + 1; v[ys < ey + 120 * u] = cv2.dilate(v[None].astype('float32'), np.ones((1, w), 'uint8'))[0][ys < ey + 120 * u]; e = v; ok[:] = True   # 壁は、前へ出た短い毛先でなく、うしろの太い束のふちから立てる（毛先のふちから立てると、ななめの黒い線になる）
            if kind == 'rear' and not h.H.get('hair', {}).get('ear_tuft'): ys, r, e, ok = [v[i0:] for v in (ys, r, e, ok)]   # 耳の上を開けた頭では、壁を髪の内がわで上まで続ける（深くうつむくと、壁の上のはしの先に向こうが見える）
            q = np.arange(len(ys)); e = np.interp(q, q[ok], e[ok]); e = np.minimum(e, np.interp(q, [0, len(q)], [e[:6].mean() + 16, e[:6].mean() + 22])) if kind == 'lock' else e; e = cv2.GaussianBlur(cv2.medianBlur(e[None].astype('float32'), 5), (0, 0), 1.2, borderType=cv2.BORDER_REPLICATE)[0]
            if kind == 'rear' and h.H.get('hair', {}).get('ear_tuft'): z = (ys > ey + 40 * u) & (ys < ey + 130 * u); e = np.where(ys < ey + 60 * u, np.maximum(e, np.median(e[z])), e) + 5 * (1 - SM((ys - ey - 40 * u) / (80 * u)))   # 耳の上では、束の先でなく、耳のうしろのふちの角度のまま上へ続ける
            if kind == 'lock' and h.edge:   # 毛先の近くで、ふちがとなりの束へ跳ぶと、壁が束のあいだを横切る細い線になる。後ろへは動かさない
                for i in np.flatnonzero(ys > tip - 90 * u): e[i] = min(e[i], e[i - 1])
            E = np.array([at(sg * a, y) for a, y in zip(e, ys)]); m = 7; s = np.linspace(0, 1, m)
            if kind == 'lock': dg = lockfill(h, ys, E[:, 0], sg, ey) if h.edge else np.zeros(len(ys)); x = E[:, 0] + sg * 2.5 * u - sg * dg; f = np.abs(x) < np.interp(ys, h.Y, np.abs(h.R * np.sin(np.radians(h.ph)))[:, np.abs(h.ph) < 90].max(1)) * .96; zi = np.where(f, h.S(x, np.minimum(ys, h.Y[-1])) + 6 * u, -40 * u); zb = np.array([at(sg * a, y)[1] for a, y in zip(cv2.erode(bk[None].astype('float32'), np.ones((1, 5), 'uint8'))[0], ys)]); zi = np.minimum(zi, zb - 4 * u - (1.05 * np.abs(np.array([at(sg * a, y)[0] for a, y in zip(cv2.erode(bk[None].astype('float32'), np.ones((1, 5), 'uint8'))[0], ys)]) - x) if h.H.get('hair', {}).get('tidy') else 0)); zi = cv2.GaussianBlur(np.maximum(zi, E[:, 1] + 8)[None].astype('float32'), (0, 0), 5. if h.H.get('hair', {}).get('tidy') else 2., borderType=cv2.BORDER_REPLICATE)[0]; I = np.c_[x, zi]; E = np.c_[x + sg * dg, E[:, 1] + 1.5]
            else: E = np.c_[E[:, 0], E[:, 1] + 1.5 * u]; I = np.c_[np.full(len(ys), sg * nk['rx'] * 1.0), E[:, 1] + 30 * u]; I = E + (I - E) * (float(h.H['hair'].get('rear_wall', .35)) if h.edge else 1.) * (SM((ys - ys[0]) / ((60 if h.edge else 110) * u)) * ((.8 + .2 * SM((ys - ey - 40 * u) / (80 * u))) if h.H.get('hair', {}).get('ear_tuft') else 1.) * SM((tip - (70 if h.H.get('hair', {}).get('tidy') else 12) * u - ys) / (120 * u)))[:, None]   # 上と下のはしは幅 0 にする（まっすぐな切れ目や、うつむいた時に首の横へ飛び出す細い線を見せない）
            X = E[:, None] * (1 - s[None, :, None]) + I[:, None] * s[None, :, None]; 
            if kind == 'lock' and h.edge: k = SM(s / .45)[None]; X[..., 0] = E[:, :1] + (I[:, :1] - E[:, :1]) * k; X[..., 1] = np.maximum(X[..., 1], E[:, 1:] + 1.4 * dg[:, None] * np.minimum(s / .45, 1)[None]); X[..., 1] = np.minimum(X[..., 1], np.maximum(I[:, 1:], E[:, 1:] + 1)) if h.H.get('hair', {}).get('tidy') else X[..., 1]   # 束の内がわの丸み: 内へ寄るより多く奥へ下げるので、ななめからは束に隠れる
            if kind == 'rear' and h.H.get('hair', {}).get('ear_clear') and ears.get(nm) is not None:   # 壁をまっすぐ首へ渡すと、耳たぶの手前を横切って耳をふさぐ。髪の内がわにそって耳のうしろまで下げてから、首へ向ける
                ev = ears[nm]; y0_, y1_ = ev[:, 1].min(), ev[:, 1].max(); zb = np.array([ev[np.abs(ev[:, 1] - np.clip(y, y0_, y1_)) < 14 * u, 2].max() for y in ys]); zb = cv2.GaussianBlur(cv2.dilate(zb[None].astype('float32'), np.ones((1, 7), 'uint8')), (0, 0), 3., borderType=cv2.BORDER_REPLICATE)[0]
                b_ = (SM((ys - y0_ + 60 * u) / (50 * u)) * (1 - SM((ys - y1_ - 10 * u) / (200 * u))))[:, None]; m = 15; s = np.linspace(0, 1, m); Kp = np.c_[E[:, 0] - sg * 6 * u, np.maximum(E[:, 1], zb + float(h.H['hair']['ear_clear']) * u)]; Ip = np.c_[I[:, 0], np.maximum(I[:, 1], Kp[:, 1] + 12 * u)]; f_ = np.minimum(s / .4, 1)[None, :, None]; g_ = np.maximum((s - .4) / .6, 0)[None, :, None]
                Y1 = E[:, None] * (1 - f_) + Kp[:, None] * f_; Y1 = Y1 + (Ip - Kp)[:, None] * g_; Y0 = E[:, None] * (1 - s[None, :, None]) + I[:, None] * s[None, :, None]; X = Y0 * (1 - b_[:, None]) + Y1 * b_[:, None]
            V = np.stack([X[..., 0], np.repeat(ys[:, None], m, 1), X[..., 1]], -1).reshape(-1, 3); n = len(ys); i = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)).ravel(); F = np.concatenate([np.stack([i, i + 1, i + m], 1), np.stack([i + 1, i + m + 1, i + m], 1)]); F = F if kind == 'lock' or not h.H.get('hair', {}).get('tidy') else F[ys[F.min(1) // m] < tip - 75 * u]; w = 128; hh = 700; rr = np.interp(np.linspace(0, n - 1, hh), np.arange(n), r); ee = np.interp(np.linspace(0, n - 1, hh), np.arange(n), e); qx = (sg * (ee[:, None] + .8 + np.linspace(0, 1, w)[None] * 16) + 180) / 360 * Ww; ci = lambda I_: cv2.remap(I_, qx.astype('float32'), np.repeat(rr[:, None], w, 1).astype('float32'), cv2.INTER_LINEAR); al = ci(A.astype('float32')); al[np.interp(rr, np.arange(Hh), yr) < tip - 150 * u] = 1;
            if kind == 'lock' and h.H.get('hair', {}).get('tidy'): cv = np.where((al > .5).all(1), w, np.argmax(al < .5, 1)).astype('float32'); cv = cv2.erode(cv[None], np.ones((1, 9), 'uint8')); cv = cv2.GaussianBlur(cv, (0, 0), 34., borderType=cv2.BORDER_REPLICATE)[0]; al = np.clip(cv[:, None] - np.arange(w)[None] + .5, 0, 1).astype('float32')   # 壁の内がわのふちを、行ごとの切れ目でなく、なめらかな1本の線にする
            tx = ci(C).astype('float32') * (.86 if kind == 'lock' else 1.05 if h.edge else .7) * (1 - .3 * np.linspace(0, 1, w)[None, :, None]); tx = np.broadcast_to(cv2.GaussianBlur(tx, (0, 0), sigmaX=9., sigmaY=60.).mean(1, keepdims=True), tx.shape) * (1 + .22 * gb(np.random.default_rng(7).normal(size=(1, w)).astype('float32'), 2.)[..., None] * 3.) if h.edge and kind == 'rear' else tx; tx = calm(back, W0=Ww)[np.clip(rr.astype(int), 0, Hh - 1)][:, None][:, 0][:, [int((sg * 104 + 180) / 360 * Ww)]] * (1 + .05 * gb(np.random.default_rng(7).normal(size=(1, w)).astype('float32'), 3.)[..., None] * 3.) if kind == 'rear' and h.H.get('hair', {}).get('tidy') else tx; tx = ear_side(h, C, A, rr, ee, sg, w) * (1 - (.1 * SM((np.linspace(0, 1, w) - .2) / .3)[None, :, None] if h.H.get('hair', {}).get('ear_clear') else 0)) if kind == 'rear' and h.H.get('hair', {}).get('ear_tuft') else tx; O.append(dict(name='hair_' + kind + nm, V=V, T=F, UV=np.stack(np.meshgrid(s, np.linspace(0, 1, n)), -1).reshape(-1, 2), tex=np.dstack([tx, al * 255]).clip(0, 255).astype('uint8'), two=True, cut=True, th=np.full(len(V), float(np.median(e)) * sg)))
    return O

def napetrim(O, n0, tip, u, a0=100.):
    """hair.nape_trim: 後ろ寄りの髪の裏の毛先だけを、形はそのままで上へ短くする。うつむくと、そこだけが首のわきにとげになって出る。n0 = 長さ（正面の絵の画素）、a0 = 範囲の始まりの角度"""
    for p in O:
        if p['name'] not in ('hair_lining', 'hair_back'): continue
        V, uv, th = [np.asarray(p[k], float) for k in ('V', 'UV', 'th')]; tex = p['tex'].copy(); H, W = tex.shape[:2]; ok = V[:, 1] > tip - 200 * u; k = abs(np.polyfit(V[ok][:, 1], uv[ok][:, 1] * H, 1)[0]); q = uv[:, 0] * W; o = np.argsort(q); t = np.abs(np.interp(np.arange(W), q[o], th[o])); n = (np.clip((t - a0) / 18, 0, 1) * n0 * k).round().astype(int)
        A = tex[..., 3]; B = np.take_along_axis(A, np.minimum(np.arange(H)[:, None] + n[None], H - 1), 0); y = np.interp(np.arange(H), np.sort(uv[ok][:, 1] * H), np.sort(V[ok][:, 1])); tex[..., 3] = np.where(y[:, None] > tip - 130 * u, np.minimum(A, B), A); p['tex'] = tex; print('nape trim', p['name'], 'up to', round(float(n.max() / k)), 'px')

def neckend(h, im, X, yy, rb, sk):
    """正面の絵で、首の真ん中の肌が見えなくなる高さ（えりや首かざりの上）。あごから決まった長さで切ると、あごの下の影が途中で水平に切れる"""
    u = h.u; n = h.neck(); c = np.abs(X - n['cx']) < .55 * n['rx']; c[:len(c) // 4] = c[-(len(c) // 4):] = False; y = yy > h.chin + 12 * u; on = ((rb > .72 * (sk[2] - sk[0]) / sk[2] * im[..., 2]) & (im[..., 2] > sk[2] - 45))[:, c].mean(1) > .8; bad = np.flatnonzero(y & (cv2.erode(cv2.dilate(on[:, None].astype('uint8'), np.ones((int(6 * u) | 1, 1), 'uint8')), np.ones((int(6 * u) | 1, 1), 'uint8'))[:, 0] == 0)); e = float(yy[bad[0]]) - 8 * u if len(bad) else float(yy[-1]); print('neck skin visible down to', round(e), '(chin', round(h.chin), ')'); return max(e, h.chin + 20 * u)

def neckfront(h, y):
    """首の前の線（head.json の neck.front = [[高さ, 前後の位置], …]。真横のコマで読む。絵の画素、手前がマイナス）。まっすぐな筒だと、あごの裏との角が直角になる"""
    f = h.H.get('neck', {}).get('front')
    if not f: return 0 * y
    f = np.array(f, float); g = np.arange(f[0, 0] - 60, f[-1, 0] + 60); v = cv2.GaussianBlur(np.interp(g, f[:, 0], f[:, 1])[None].astype('float32'), (0, 0), 9, borderType=cv2.BORDER_REPLICATE)[0]; n = h.neck(); return np.interp(y, g, v) - (n['cz'] - n['rz'])

def neckpart(h):
    """首の上のほう（あごの下から見える所）"""
    n = h.neck(); u = h.u; t = np.radians(np.arange(-180, 181, 10.)); y0, y1 = h.H['marks']['nose_y'], 1438.; y = np.linspace(y0, y1, 24); a, Y = np.meshgrid(t, y); y = np.linspace(y0, y1, 72) if h.H.get('neck', {}).get('front') else y; a, Y = np.meshgrid(t, y); V = np.stack([n['cx'] + n['rx'] * np.sin(a), Y, n['cz'] - n['rz'] * np.cos(a) + neckfront(h, Y) * np.maximum(np.cos(a), 0)], -1).reshape(-1, 3); k = len(t); i = (np.arange(len(y) - 1)[:, None] * k + np.arange(k - 1)).ravel()
    # 正面の絵の首をそのまま貼る。見えない横と後ろは、同じ高さの色を広げる
    art = cv2.imread(h.W + '/art.png').astype('float32'); sk = h.lay['skincol']; Tw, Th = 1024, int((y1 - y0) / 1.); T = np.radians((np.arange(Tw) + .5) / Tw * 360 - 180); X = n['cx'] + n['rx'] * np.sin(T); yy = y0 + np.arange(Th); mx = np.broadcast_to((X + CX)[None].astype('float32'), (Th, Tw)).copy(); my = np.broadcast_to(yy[:, None].astype('float32'), (Th, Tw)).copy(); im = cv2.remap(art, mx, my, cv2.INTER_LINEAR); J = np.array(h.C['jaw']) - [CX, 0]; jy = np.interp(X, J[:, 0], J[:, 1]); rb = im[..., 2] - im[..., 0]; low = h.H.get('neck', {}).get('skin_to') or neckend(h, im, X, yy, rb, sk)
    ok = (np.abs(T) < np.radians(74))[None] & (yy[:, None] > jy[None] + 9 * u) & (rb > (.72 * (sk[2] - sk[0]) / sk[2] * im[..., 2] if h.edge else .4 * (sk[2] - sk[0]))) & (im[..., 2] > sk[2] - 45) & (yy[:, None] < low); ok = cv2.erode(ok.astype('uint8'), el(int(7 * u) | 1)) > 0; row = np.array([np.median(im[j][ok[j]], 0) if ok[j].sum() > 30 else [np.nan] * 3 for j in range(Th)]); g = np.isfinite(row[:, 0]); q = np.flatnonzero(g)
    if not len(q): print('no neck skin visible in the picture, using the face skin color'); row[:] = sk; g[:] = True; q = np.arange(Th)   # あごのすぐ下がえりやひげのキャラ
    row[q[-1]:] = np.median(row[q[int(len(q) * .7):]], 0); g = np.isfinite(row[:, 0]); row = np.stack([np.interp(np.arange(Th), np.flatnonzero(g), row[g, c]) for c in range(3)], 1); fill = cv2.GaussianBlur(np.repeat(row[:, None].astype('float32'), Tw, 1), (0, 0), sigmaX=3., sigmaY=12. * u if h.edge else 3.);   # 横や後ろへ広げる色は、縦になめらかに。1行ごとの色のちがいが、横のしまになる
    w = gb(ok.astype('float32'), 4.)[..., None]; w = np.where(ok[..., None], np.clip(w * 2 - 1, 0, 1), 0); tex = im * w + fill * (1 - w); ye = h.chin + np.interp(np.abs(np.degrees(T)), [0, 32, 56, 87, 110, 180], [34, 8, -36, -76, -98, -108]) * u; t = np.clip((ye[None] - yy[:, None]) / (5 * u) + .5, 0, 1)[..., None] if h.edge else (1 - SM((yy - h.chin - 4 * u) / (46 * u)))[:, None, None]; tex = tex * (1 - t) + h.shade * t
    return dict(name='neck_top', V=V, T=np.concatenate([np.stack([i, i + 1, i + k], 1), np.stack([i + 1, i + k + 1, i + k], 1)]), two=True, UV=np.stack(np.meshgrid(np.linspace(0, 1, k), (y - y0) / (y1 - y0)), -1).reshape(-1, 2), tex=tex.clip(0, 255).astype('uint8'), neck=True)

def neckline(h, q, w=3.):
    """首の横の線: 首を少しふくらませて裏返した筒"""
    V, T = q['V'], q['T']; n = h.neck(); N = np.stack([V[:, 0] - n['cx'], 0 * V[:, 0], V[:, 2] - n['cz']], 1); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); return dict(name='line_neck', V=V + N * w * h.u, T=T[:, ::-1] if (f * N[T[:, 0]]).sum() > 0 else T, color=tuple(h.H.get('outline_color', (48, 58, 92))), neck=True)

def outline(h, sk, back, w=2.6):
    """あごの外の線: 顔を少しふくらませて裏返した面。前のほう（fr）は、うつむいた時にあごの線のすぐ裏が外形になるので、そこでも太さを保つ"""
    V, T, ph, y = sk['V'], sk['T'], sk['ph'], sk['y']
    if h.far is not None: qc, yq = h.jpar; o_ = np.argsort(qc); T = T[(y[T] <= np.interp(ph[T], qc[o_], yq[o_]) + .6 * h.u).all(1) | (np.abs(ph[T]).min(1) > qc.max() - 4)]   # あごの線より下（裏）の面は使わない。混ざると、先のまわりで線が毛羽になる
    f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); c_ = V[T].mean(1); fold = f[:, 0] * (c_[:, 0] - h.Xc) + f[:, 2] * (c_[:, 2] - h.Z0) < 0; n = np.zeros_like(V); [np.add.at(n, T[:, k], f) for k in range(3)]; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); o = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']) + 6 * h.u if h.edge else h.H['marks']['nose_y'] - 60 * h.u; w = w * h.u * np.clip((y - o) / (40 * h.u), 0, 1); w = w * (1 + (.5 * SM((y - h.chin + 120 * h.u) / (90 * h.u)) * (1 - SM((np.abs(ph) - 50) / 20.)) if h.jcurve is not None else 0)); fr = (1 - SM((np.abs(ph) - 76) / 12.)) * (SM((np.abs(ph) - 24) / 8.) * (1 - SM((y - h.chin + 18 * h.u) / (8 * h.u))) if h.far is None else SM((np.abs(ph) - 2) / 6.)); far = h.far is not None; w = w * (1 - 1.6 * SM((np.abs(ph) - (98 if far else 90)) / 14.)) * ((.75 + .25 * SM((np.interp(ph, qc[o_], yq[o_]) - y) / (16 * h.u)) * 1.) if far else 1.) * (1 - 1.6 * SM((y - h.chin) / 14.)); jc = h.jcurve is not None; w = w * (1 - SM((np.abs(ph) - h.jang(y, ph) + (9 if far else 20 + 10 * SM((y - h.chin + 90 * h.u) / (40 * h.u)) if jc else 12)) / 12.) * (y > (h.jlo if jc else h.earbox()[2])) * (1 - fr * jc)) if h.edge else w; k = (y[T].min(1) > o) & ~(fold & (np.abs(ph[T]).max(1) > 40)) & (np.abs(ph[T]).max(1) < 112) & (y[T].max(1) < np.where(np.abs(ph[T]).max(1) < 50, h.chin + 14, h.chin + 1)) & ((y[T].min(1) < h.chin - 16 * h.u) | (h.jcurve is not None)) & ~((np.abs(ph[T]).max(1) > (101 if far else 93)) & (y[T].max(1) > h.chin - 90 * h.u))
    near = np.max([[cv2.pointPolygonTest(h.ring[e].astype('float32')[:, None], (float(x), float(v)), True) for x, v in V[:, :2]] for e in 'LR'], 0) > -7 * h.u; k = k & ~near[T].any(1)   # 目の穴のふちには線を出さない（斜めで目じりに茶色いかたまりが出る）
    if h.jcurve is not None: q = (w[T] < .3 * h.u) & (y[T] > h.earbox()[2]); k = k & ~np.where(np.abs(ph[T]).max(1) > 58, q.any(1), q.all(1))   # あごの線の近くで肌と重なる三角は、毛羽になる
    nt = h.H.get('nose_top')
    if nt: z = 1 - (np.abs(ph) < 34) * (1 - SM((y - nt + 6 * h.u) / (26 * h.u))); w = w * z; k = k & ~(z[T] < .3).any(1)   # 斜めで鼻の横の線が始まる高さ（nose_top）より上は出さない。横顔の線は noseridge が受け持つ
    q = np.abs(np.degrees(np.arctan2(n[:, 0], -n[:, 2]))) < 20; k = k & ~(q[T].any(1) & (np.abs(ph[T]).min(1) > 7) & (np.abs(ph[T]).max(1) < 62) & (y[T].max(1) < h.H['marks']['nose_y'] + 10 * h.u))   # 目の下のほおの、正面を向いた面は使わない。真横より後ろ（95〜110度）から見ると、目の下に黒い線が浮く
    return dict(name='line_face', V=V + n * w[:, None], T=T[k][:, ::-1], color=tuple(h.H.get('outline_color', (48, 58, 92))), mv=(V, ph, sk['side']))

def nosegrid(h, y, wide=24.):
    """鼻すじのまわりの細かい網: 高さ y ごとの点 P と、面の向き n、横への向き az（度。0 = 正面、＋ = 本人の左）"""
    p = np.arange(-wide, wide + .01, .4); A, B = np.meshgrid(p, y); P = h.surface(A.ravel(), B.ravel(), h.back, h.chin).reshape(*A.shape, 3); G = gb(P.astype('float32'), 1.5); n = np.cross(np.gradient(G, axis=0), np.gradient(G, axis=1)); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9); n *= np.where(n[..., 2:] > 0, -1, 1); return p, A, P, n, np.degrees(np.arctan2(n[..., 0], -n[..., 2]))

def forward(h, y, p, P, az, a0, w, sides=(-1, 1), lift=0, long=99.):
    """前へのびる帯: 鼻すじの左右で、面が a0 だけ横を向いた所から、面にそってまっすぐ前へのばす。見る角度が 90 - a0 をこえると、外形の外へ少しずつ出て線になり、それより正面では裏側なので見えない
    lift = 面がそこまで横を向かない時に、面から起こしてよい角度（鼻の横の線を、面が外形になるより早く出す）。long = 帯の長さの上限（起こした帯が長いと、横を向いた時に太くなる）"""
    u = h.u; c = len(p); mid = c // 2; R = []
    for sg in sides:
        q = np.arange(mid, c) if sg > 0 else np.arange(mid, -1, -1); z = az[:, q] * sg; z = np.where((P[:, q, 0] - h.fx) * sg < 26 * u, z, -99); a1 = smooth1(np.minimum(a0, z.max(1) - 2 + lift), 2.); ab = np.minimum(a1, z.max(1) - 2); ok = (z.max(1) > ab + .5) & (ab > 5) & (z[:, 0] < ab); S, pp, L = np.zeros((len(y), 3)), np.zeros(len(y)), np.zeros(len(y))   # 目の高さは鼻すじが平らで、a0 まで横を向かない。向けるだけの所で線にする
        if ok.sum() < 8: continue
        a_ = np.radians(a1); d = np.stack([-sg * np.cos(a_), 0 * a_, -np.sin(a_)], -1); o = np.stack([sg * np.sin(a_), 0 * a_, -np.cos(a_)], -1)
        for r in np.flatnonzero(ok):
            j = np.flatnonzero(z[r] >= ab[r])[0]; t = (ab[r] - z[r, j - 1]) / max(z[r, j] - z[r, j - 1], 1e-6); S[r] = P[r, q[j - 1]] * (1 - t) + P[r, q[j]] * t; pp[r] = p[q[j - 1]] * (1 - t) + p[q[j]] * t
            C = P[r][:, [0, 2]]; g = np.arange(1, 40) * .75 * u; E = S[r][[0, 2]] + g[:, None] * d[r][[0, 2]]; D = np.hypot(E[:, None, 0] - C[None, :, 0], E[:, None, 1] - C[None, :, 1]).min(1) >= w * u; L[r] = g[np.flatnonzero(D)[0]] if D.any() else g[-1]
        k = np.flatnonzero(ok); k = np.arange(k[0], k[-1] + 1); fill = lambda v: np.interp(k, np.flatnonzero(ok), v[ok]); S = np.stack([smooth1(fill(S[:, i_]), 1.5) for i_ in range(3)], -1); L = np.minimum(smooth1(fill(L), 3.), long * u) * np.minimum(1, np.minimum(np.arange(len(k)), np.arange(len(k))[::-1]) / 5.); S = S - .4 * u * o[k]; W_ = np.concatenate([S, S + L[:, None] * d[k]]); T_ = strip(len(k)); f = np.cross(W_[T_[:, 1]] - W_[T_[:, 0]], W_[T_[:, 2]] - W_[T_[:, 0]]).sum(0); R.append((W_, T_ if f @ o[k].mean(0) < 0 else T_[:, ::-1], np.concatenate([S, S]), np.r_[pp[k], pp[k]]))
    return R

def noseridge(h, w=3.2):
    """おでこから鼻先までの線。横顔ではここが外形になる。顔の網は粗く、面の向きで線を出し分けると切れたり点線になったりするので、鼻すじだけ細かい網を張る
    1. 裏返しの面: 顔を w ふくらませ、正面を向いた所だけ残した物。真横に近い向き（75度から先）で線になる。もっと広く残すと、55〜75度で切り口だけが細い線になって浮き、肌との間に白いすき間ができる
    2. 前へのびる帯（forward）: 線が出はじめる角度を、高さごとに決められる。1 だけだと、55〜75度で鼻すじの線が切れる。目から上は 50度ごろ、鼻の横は 14度ごろから出す（動画の鼻の線が、横を向くほど上へのびるのと同じ）。半分の向きにももう1枚置く。真横では1枚目が鼻すじのかげに入り、線と肌の間に白いすき間ができる"""
    w = w * h.H.get('nose_line', 1.); u = h.u; nt = h.H.get('nose_top'); eye = np.mean([h.C['eye'][e]['iris'][1] for e in 'LR']); top = nt or eye + 40 * u; fore = bool(h.H.get('depth')); y = np.arange(eye - (44 if fore else 170) * u, top + 24 * u, 4 * u); p, A, P, n, az = nosegrid(h, y); a0 = 40 + 5 * SM((y - nt + 34 * u) / (34 * u)) if nt else np.full(len(y), 48.)
    m = gb(((np.abs(az) < 16) & (az * np.sign(p) > -3)).astype('float32'), 1.) > .5; m &= np.abs(P[..., 0] - h.fx) < 26 * u; V = (P + n * ((min(w, 2.2) if h.H.get('nose_keep') else w) * u * m)[..., None]).reshape(-1, 3); c = len(p); i = (np.arange(len(y) - 1)[:, None] * c + np.arange(c - 1)).ravel(); T = np.concatenate([np.stack([i, i + 1, i + c], 1), np.stack([i + 1, i + c + 1, i + c], 1)]); T = T[m.ravel()[T].all(1)]; f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, 2].sum(); T = T if f > 0 else T[:, ::-1]   # 裏返し: 奥を向いた側だけが見える
    R = [(V, T, P.reshape(-1, 3), A.ravel())] + forward(h, y, p, P, az, a0, w) + forward(h, y, p, P, az, a0 / 2, w)
    if fore:   # ひたい: まゆの高さは平らで、70〜80度では鼻すじの幅の外が外形になる。広く張り、はしへ向けて太さを0にする（切り口が残ると、ひたいの真ん中に線が浮く）
        yf = np.arange(eye - 170 * u, eye - 28 * u, 4 * u); p_, A_, P_, n_, _ = nosegrid(h, yf, 44.); of = w * u * SM((eye - 30 * u - yf) / (16 * u))[:, None] * (1 - SM((np.abs(P_[..., 0] - h.fx) - 96 * u) / (40 * u))); V_ = (P_ + n_ * of[..., None]).reshape(-1, 3); c_ = len(p_); i_ = (np.arange(len(yf) - 1)[:, None] * c_ + np.arange(c_ - 1)).ravel(); T_ = np.concatenate([np.stack([i_, i_ + 1, i_ + c_], 1), np.stack([i_ + 1, i_ + c_ + 1, i_ + c_], 1)]); T_ = T_[(of.ravel()[T_] > .1 * u).all(1)]; f_ = np.cross(V_[T_[:, 1]] - V_[T_[:, 0]], V_[T_[:, 2]] - V_[T_[:, 0]])[:, 2].sum(); R.append((V_, T_ if f_ > 0 else T_[:, ::-1], P_.reshape(-1, 3), A_.ravel()))
    x0, x1, y0, y1 = h.lay['nosebox']; al = h.lay['nose'][..., 3] > 100; yb = y0 + np.flatnonzero(al.any(1)).max() / 6 if al.any() else h.H['marks']['nose_y'] + 14 * u; yl = np.arange(top - 4 * u, yb + 2 * u, 2 * u); g = nosegrid(h, yl); ku = SM((yl - top) / ((16 if nt else 60) * u)); xs = np.flatnonzero(al.any(0)); sd = -1 if len(xs) and x0 + np.average(np.arange(al.shape[1]), weights=al.sum(0)) / 6 - CX < h.fx else 1; R += forward(h, yl, g[0], g[2], g[4], 47 + 29 * ku, w, (sd,)) + (forward(h, yl, g[0], g[2], g[4], 47 + 35 * ku, w, (sd,), 26., 6.5 * h.H['nose_line'] ** 2) + forward(h, yl, g[0], g[2], g[4], 47 + 29 * ku, w * h.H['nose_line'] ** 1.8, (sd,), 0, 6.0) if h.H.get('nose_line', 1.) > 1 else []) + forward(h, yl, g[0], g[2], g[4], 47 + 35 * ku, w, (-sd,), 26., 6.5 * h.H.get('nose_line', 1.) ** 2)   # 鼻の横: 下のはしは、正面の絵の鼻の線の下のはし。絵の線と反対の側は、絵の線（nosepart）が消えるのと入れかわりに出るよう、面から起こす
    o = np.cumsum([0] + [len(r[0]) for r in R]); A0 = np.concatenate([r[3] for r in R]); return dict(name='line_nose', V=np.concatenate([r[0] for r in R]), T=np.concatenate([r[1] + b for r, b in zip(R, o)]), color=tuple(h.H.get('outline_color', (48, 58, 92))), mv=(np.concatenate([r[2] for r in R]), A0, np.zeros(len(A0))))

def underjaw(h, sk, morph):
    """あごの裏の受け面。あごの線から首まで、影の色の面を1枚、肌のすぐ内がわに張る。あごの裏の肌に抜けや裏返りがあると、横から見た時に首の前へ髪の内がわの黒い四角がのぞく"""
    if h.jcurve is None: return []
    u = h.u; n = h.neck(); C = h.jcurve; g = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; m = 72; C = np.stack([np.interp(np.linspace(0, g[-1], m), g, C[:, i]) for i in range(3)], 1); ph = np.degrees(np.arctan2(C[:, 0] - h.Xc, h.Z0 - C[:, 2])); a = np.arctan2(C[:, 0] - n['cx'], n['cz'] - C[:, 2]); N = np.c_[n['cx'] + .96 * n['rx'] * np.sin(a), C[:, 1] - 5 * u, n['cz'] - .96 * n['rz'] * np.cos(a)]; d = N - C; l = np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]; C = C + d / l * np.minimum(4 * u, l) - [0, 2.5 * u, 0]; s = np.linspace(0, 1, 7); V = (C[:, None] * (1 - s[None, :, None]) + N[:, None] * s[None, :, None]).reshape(-1, 3); k = len(s); i = (np.arange(m - 1)[:, None] * k + np.arange(k - 1)).ravel(); q, j = cKDTree(np.c_[sk['ph'] * 1.6, sk['y']]).query(np.c_[ph * 1.6, h.jcurve[np.abs(g[None] - np.linspace(0, g[-1], m)[:, None]).argmin(1), 1]])
    return [dict(name='under_jaw', V=V, T=np.concatenate([np.stack([i, i + k, i + 1], 1), np.stack([i + 1, i + k, i + k + 1], 1)]), two=True, color=tuple(float(v) for v in h.shade), morph={e: (v[j][:, None] * (1 - s[None, :, None])).reshape(-1, 3) for e, v in morph.items()})]

def jawtube(h, sk, morph):
    """あごの線: 耳たぶの下から、あごの角にそって先を通り、反対の耳たぶまでの1本の細い管。どの向きからも同じ太さで切れない。表情では、すぐそばの肌の点の動きを借りる"""
    u = h.u; lobe = h.earbox()[2]; y = np.arange(lobe - (7 if h.ear is not None else -2) * u, h.chin - 2 * u, 2.5 * u); P = np.c_[h.jang(y), y]; t = np.r_[0, np.cumsum(np.hypot(np.diff(P[:, 0]) * 2.2, np.diff(P[:, 1])))]; q = np.linspace(0, t[-1], int(t[-1] / (3.5 * u))); P = np.c_[np.interp(q, t, P[:, 0]), np.interp(q, t, P[:, 1])]; P = np.r_[P, (P * [-1, 1])[::-1]]; V = h.surface(P[:, 0], P[:, 1], h.back, h.chin); V = cv2.GaussianBlur(V.astype('float32'), (1, 9), 1.6, borderType=cv2.BORDER_REPLICATE).astype(float)
    if h.jcurve is not None: C = h.jcurve; g = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; e = np.linspace(0, g[-1] , int(g[-1] / (3.5 * u))); V = np.stack([np.interp(e, g, C[:, i]) for i in range(3)], 1); P = np.c_[np.degrees(np.arctan2(V[:, 0] - h.Xc, h.Z0 - V[:, 2])), V[:, 1]]
    J = np.array(h.C['jaw'], float) - [CX, 0]; o = np.argsort(J[:, 0]); jy = np.interp(V[:, 0], J[o, 0], J[o, 1]); m = (h.jcurve is None) * SM((101 - np.abs(P[:, 0])) / 12.); m2 = SM((62 - np.abs(P[:, 0])) / 20.); V[:, 1] += (jy + 1. * u * m2 - V[:, 1]) * m; V[:, 2] -= 1.5 * u * m2 * (h.jcurve is None)   # 先の近くは、正面から見て絵の線に重ねる
    t = np.gradient(V, axis=0); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]; n = np.c_[t[:, 1], -t[:, 0], 0 * t[:, 0]]; n *= np.sign((n * np.c_[V[:, 0], np.full(len(V), 60.), 0 * V[:, 0]]).sum(1))[:, None]; n /= np.maximum(np.linalg.norm(n, axis=1), .35)[:, None]; n -= t * (n * t).sum(1)[:, None]; n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; b = np.cross(t, n); r = np.interp((P[:, 1] - lobe) / (h.chin - lobe), [0, .1, .23, .5, .7, 1], np.maximum([.9, 1.5, 1.7, 2.3, 2.7, 2.5], .52 * float(h.H.get('outline_w', 0)))) * u; k = 8; q = np.radians(np.arange(k) * 360 / k); V = V + n * (r * (.9 - .7 * (1 - SM((np.abs(P[:, 0]) - 22) / 26.))))[:, None] * (h.jcurve is not None); W = (V[:, None] + r[:, None, None] * (n[:, None] * np.cos(q)[None, :, None] + b[:, None] * np.sin(q)[None, :, None])).reshape(-1, 3); a = (np.arange(len(V) - 1)[:, None] * k + np.arange(k)).ravel(); c = (np.arange(len(V) - 1)[:, None] * k + (np.arange(k) + 1) % k).ravel(); T = np.concatenate([np.stack([a, c, a + k], 1), np.stack([c, c + k, a + k], 1)])
    d, i = cKDTree(np.c_[sk['ph'] * 1.6, sk['y']]).query(P * [1.6, 1.], k=4); w = 1 / (d + .6) ** 2; w /= w.sum(1)[:, None]; return dict(name='line_jaw', V=W, T=T, two=True, color=tuple(h.H.get('outline_color', (48, 58, 92))), morph={e: np.repeat(cv2.GaussianBlur((v[i] * w[..., None]).sum(1).astype('float32'), (1, 7), 1.2, borderType=cv2.BORDER_REPLICATE).astype(float), k, 0) for e, v in morph.items()})

def underlash(h, p):
    """まつ毛の裏打ち: 上まぶたの、目のふちの近くだけ、同じまつ毛をもう1枚、肌のすぐ上に敷く。まつ毛は肌から浮いているので、ななめから見ると、下にかくれた肌のふちが白い筋になってのぞく。毛先まで敷くと、毛が二重に見える"""
    r = h.ring[p['name'][-1]].astype('float32')[:, None]; V, T = p['V'], p['T']; d = np.array([cv2.pointPolygonTest(r, (float(x), float(y)), True) for x, y in V[:, :2]]); T2 = T[(d[T] > -9 * h.u).all(1) & (V[T][..., 1].max(1) < r[..., 1].mean())] + len(V); p.update(V=np.r_[V, V + [0, 0, 2.7 * h.u]], T=np.r_[T, T2], UV=np.r_[p['UV'], p['UV']], morph={k: np.r_[v, v] for k, v in p['morph'].items()})

def build(W):
    h = Head(W); FORM.update({k: GAME[k] for k in h.H.get('forms', [])}); express.apply(h, FORM, MOUTH, WJ); d = np.load(W + '/hair.npz'); d = tidy(h, d) if h.H.get('hair', {}).get('tidy') else d; d = tuft(h, d, *h.H['hair']['ear_tuft']) if h.H.get('hair', {}).get('ear_tuft') else d; d = drape(h, d, float(h.H['hair']['drape'])) if h.H.get('hair', {}).get('drape') is not None else d; d = earopen(h, d, h.H['hair']['ear_open']) if h.H.get('hair', {}).get('ear_open') else d; d = lockfront(h, d, h.H['hair']['lock_front']) if h.H.get('hair', {}).get('lock_front') else d; d = tuck(h, d) if h.H.get('hair', {}).get('tuck') else d; d = temple(h, d) if h.H.get('hair', {}).get('temple') else d; d = seebrow(h, d) if h.H.get('hair', {}).get('see_brow') else d; back = h.back = h.skull(d); h.edge = h.H.get('jaw_corner', True) is not False; h.jang = h.corner() if h.edge else None; ytop = max(float(d['G'][..., 1].min()) + 60 * h.u, h.hairline() - 60 * h.u); sk = h.skin(back, ytop); tex, y1 = paintskin(h, back, ytop); O = [dict(name='face', V=sk['V'], T=sk['T'], UV=np.c_[sk['ph'] / 360 + .5, (sk['y'] - ytop) / (y1 - ytop)], tex=tex)]; mv = lambda V, ph, side: {k: h.move(V, ph, side, f) for k, f in FORM.items()}; O[0]['morph'] = mv(sk['V'], sk['ph'], sk['side']); O += [jawtube(h, sk, O[0]['morph'])] + underjaw(h, sk, O[0]['morph']) if h.edge else []; ln = outline(h, sk, back, float(h.H.get('outline_w', 2.6))); ln['morph'] = mv(*ln.pop('mv')); O.append(ln); ln = noseridge(h) if h.edge else None; O += [dict(ln, morph=mv(*ln.pop('mv')))] if ln else []; O += eyeparts(h); O += (nosecard(h) if h.H.get('nose_card') else []) + nosepart(h); O += mouthparts(h, sk); O += hairparts(h, d); O += fringe(h, d, next(p for p in O if p['name'] == 'hair_back')['tex'] if h.H['hair'].get('tidy') else None) if h.H.get('hair', {}).get('fringe') else []; O = lit(h, O); er = ear.parts(h); er = [dict(p, tex=earshade(h, p['tex'])) for p in er] if h.H.get('ear_shade') else er; O += [dict(p, tex=trimrim(p['tex'])) for p in er] if h.H.get('hair', {}).get('ear_tuft') else er; q = neckpart(h); O += [q, neckline(h, q)]
    k = (np.abs(sk['ph']) < 85) & (np.abs(sk['y'] - h.C['eye']['L']['iris'][1]) < 150 * h.u); f = LinearNDInterpolator(sk['V'][k][:, :2], sk['V'][k][:, 2])
    for p in O:   # まつ毛の先が、ふくらんだほおの面にもぐらないよう、実際の面より手前へ出す
        if p['name'][:4] == 'lash': z = f(p['V'][:, :2]); p['V'][:, 2] = np.where(np.isfinite(z), np.minimum(p['V'][:, 2], z - 3.5 * h.u), p['V'][:, 2]); underlash(h, p)
    for p in O: p['morph'] = {k: v for k, v in p.get('morph', {}).items() if np.abs(v).max() > .02}
    return h, O
if __name__ == '__main__':
    W = sys.argv[1]; h, O = build(W); nt = h.H.get('hair', {}).get('nape_trim'); nt and napetrim(O, float(nt), float(np.load(W + '/hair.npz')['tip']), h.u); o = sys.argv[2] if len(sys.argv) > 2 else W + '/head.pkl'; pickle.dump(dict(parts=O, neck=h.neck(), shade=h.shade, skin=h.lay['skincol'], u=h.u, chin=h.chin), open(o, 'wb')); print('Parts', [(p['name'], len(p['V'])) for p in O])
