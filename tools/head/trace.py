"""正面の絵から、目・まつ毛・iris・まゆ・口・あごの線を読む。使い方: trace.py 作業フォルダー
要る物: art.png、head.json（marks に browL か browR = まゆの真ん中の線の5点、内がわ→外がわ、art.png の画素）
できる物: curves.json と、線を絵に重ねた trace.jpg（緑=目のふち、桃=まつ毛の上、青=iris、橙=まゆ、赤=口、水色=あごとほお）"""
import sys; from common import *

def eye(A, M, e, other=None):
    s = 1 if e == 'L' else -1; (ix, iy), (nx, ny), (ox, oy) = M['iris' + e], M['eyeIn' + e], M['eyeOut' + e]; wd = abs(ox - nx); f = gb(A, .7); L = f @ LUM; rb = f[..., 2] - f[..., 0]
    skin = np.median(A[int(iy + .75 * wd) - 6:int(iy + .75 * wd) + 6, int(ix) - 6:int(ix) + 6].reshape(-1, 3), 0); srb = skin[2] - skin[0]
    # 目の中 = 肌より赤みがずっと少ない所（白目とiris）
    white = (rb < srb * .62) & (L > 150); yy, xx = np.mgrid[:A.shape[0], :A.shape[1]]; q = (xx - nx) * s
    box = (q > -.12 * wd) & (q < 1.06 * wd) & (yy > iy - .42 * wd) & (yy < iy + .42 * wd)
    # iris: 真ん中の高さで左右のはし、真下のはし
    dark = (L < 150) & box; row = np.stack([dark[int(iy) + k] for k in ((0, 2, 4, 6, 8) if M.get('beard') else range(4, 22, 3))]).mean(0) > .5
    x0 = x1 = int(ix)
    while row[x0 - 1]: x0 -= 1
    while row[x1 + 1]: x1 += 1
    rx = (x1 - x0 + 1) / 2; cx = (x0 + x1) / 2; col = np.stack([L[:, int(cx) + k] for k in (-8, 0, 8)]).mean(0); y1 = int(iy); lev = max(165., float(skin @ LUM) - 24)   # irisの下が明るい茶色の絵もあるので、肌の明るさから決める
    while y1 < iy + 1.6 * rx and col[y1 + 1] < lev: y1 += 1
    ry = max(rx * 1.03, min(rx * 1.35, rx * 1.1)); cy = y1 + .5 - ry
    iris = np.hypot((xx - cx) / rx, (yy - cy) / ry) < 1
    m = (white | (iris & (yy > cy - .2 * ry))) & box; m = cv2.morphologyEx(m.astype('uint8'), cv2.MORPH_CLOSE, el(5)); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, el(3)); n, l, st, _ = cv2.connectedComponentsWithStats(m); m = l == l[int(cy), int(cx)]
    # 白目の上がわには、まつ毛の影が落ちて肌に近い色になる絵がある。白目からつながる、肌ほど赤くない所まで広げ、上は暗い線（まつ毛）に当たるまで上がる
    gu = wd / 125.; dk = L < 135; sh = (rb < srb * .84) & (L > 150) & box & (q > q[m].min()) & (yy < cy + .3 * ry); gr = m.copy()   # 目がしらより内がわへは広げない
    for _ in range(int(14 * gu)): gr |= (cv2.dilate(gr.astype('uint8'), np.ones((3, 3), 'uint8')) > 0) & sh
    m = cv2.morphologyEx((gr | m).astype('uint8'), cv2.MORPH_OPEN, el(3)) > 0; n, l, st, _ = cv2.connectedComponentsWithStats(m.astype('uint8')); m = l == l[int(cy), int(cx)]
    xs = np.flatnonzero(m.any(0)); up = np.array([np.flatnonzero(m[:, x])[0] for x in xs], float); lo = np.array([np.flatnonzero(m[:, x])[-1] + 1 for x in xs], float)
    # 上のふち: 白目の見える列だけを使い、irisの上は前後からなめらかにつなぐ
    for i, x in enumerate(xs):
        if abs(x - cx) > rx * 1.05:
            y = int(up[i]); c = 0
            while c < 12 * gu and not dk[y - 1, x]: y -= 1; c += 1
            if dk[y - 1, x]: up[i] = y
    ok = np.abs(xs - cx) > rx * 1.02; u = (xs - xs[0]) / np.ptp(xs); co = np.polyfit(u[ok], up[ok], 4, w=np.ones(ok.sum())); fit = np.polyval(co, u); up2 = np.where(ok, up, fit); w = np.clip((np.abs(xs - cx) - rx) / 8, 0, 1); up2 = up * w + fit * (1 - w); up2 = smooth1(up2, 2.5); lo2 = smooth1(np.where(np.abs(np.gradient(lo)) > 6, np.nan_to_num(lo), lo), 3.)
    mid = (up2 + lo2) / 2; up2 = np.minimum(up2, lo2 - .6); P = np.r_[np.c_[xs - .5, up2], np.c_[xs - .5, lo2][::-1]]
    P = np.r_[P[:1], P]; ring = resample(P, 5.)
    if other:   # 反対の目を鏡写しにした形。髪がかかって、目のふちが小さく読めているときだけ使う
        io = np.array(other['iris']); rr = np.array(other['ring'])[:, 0]; ob = (rr.min(), rr.max()); mb = (ring[:, 0].min(), ring[:, 0].max()); mir = lambda P: np.c_[mb[0] + (ob[1] - np.array(P, float)[:, 0]) * (mb[1] - mb[0]) / (ob[1] - ob[0]), (np.array(P, float)[:, 1] - io[1]) * ry / io[3] + cy]; swap = False; Q = mir(other['ring'])[::-1]; area = lambda P: abs(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - P[:, 1] * np.roll(P[:, 0], -1))) / 2
        if area(ring) < .93 * area(Q): swap = True; ring = Q; xs = np.arange(int(np.ceil(ring[:, 0].min() + .5)), int(ring[:, 0].max() + .5)); e2 = polymask(ring, A.shape[0], A.shape[1]) > .5; xs = xs[e2[:, xs].any(0)]; up2 = np.array([np.flatnonzero(e2[:, x])[0] for x in xs], float); lo2 = np.array([np.flatnonzero(e2[:, x])[-1] for x in xs], float); mid = (up2 + lo2) / 2; print(e, ' eyelid contour copied from the opposite eye')
    # まつ毛: 目の外の、つながった暗い所。上のはしを列ごとに読む
    a = np.clip((skin[2] - 45 - f[..., 2]) / 75, 0, 1); d = sdist(ring, 0, 0, A.shape[1], A.shape[0]); zone = (d > -1) & (d < .30 * wd) & (q > -.22 * wd) & (q < 1.32 * wd) & (yy < np.interp(xx, *(np.sort(xs), mid if s else mid)) + .16 * wd)
    k = (a > .35) & zone; n, l, st, _ = cv2.connectedComponentsWithStats(k.astype('uint8')); near = (d < 5) & (yy < iy); best = np.argmax(np.bincount(l[near & k], minlength=n)); lash = l == best; g = np.arange(np.flatnonzero(lash.any(0))[0], np.flatnonzero(lash.any(0))[-1] + 1); top = np.array([np.flatnonzero(lash[:, x])[0] if lash[:, x].any() else np.nan for x in g], float); v = np.isfinite(top); top = np.interp(g, g[v], top[v]); on = (g > xs[0]) & (g < xs[-1]); th = np.interp(g, xs, up2) - top; lim = 1.5 * np.percentile(th[on], 40); bad = on & (th > lim); top = np.where(bad, np.interp(g, g[~bad], top[~bad]), top)   # 髪の束がまつ毛に触れる所で跳ね上がらない
    if other and swap: t = mir(np.array(other['lashtop']).T); k = np.argsort(t[:, 0]); lim = np.interp(g, t[k, 0], t[k, 1]) - .06 * wd; top = np.where(top < lim, lim + .05 * wd, top)
    return dict(ring=ring.round(2).tolist(), iris=[cx, cy, rx, ry], lashtop=[g.tolist(), top.tolist()], corner=[float(nx), float(ny), float(ox), float(oy)], white=float(np.median(L[white & m])))

def resample(P, s):
    P = np.r_[P, P[:1]]; t = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; q = np.linspace(0, t[-1], int(t[-1] / s) + 1)[:-1]; return np.stack([np.interp(q, t, P[:, i]) for i in (0, 1)], 1)

def lip(A, M):
    (xa, ya), (xb, yb) = sorted([M['mouthR'], M['mouthL']]); L = gb(A, 1.) @ LUM; xs = np.arange(int(xa) - 6, int(xb) + 7); base = np.interp(xs, [xa, xb], [ya, yb]); sag = 40 * (xb - xa) / 156
    y0 = int(min(ya, yb) - .35 * sag); y1 = int(max(ya, yb) + 1.0 * sag); W_ = L[y0:y1, xs[0]:xs[-1] + 1].copy(); W_ = W_ - cv2.GaussianBlur(W_, (0, 0), 12)   # 口の線 = まわりより暗い細い線を、左から右へつなぐ
    c = W_.copy(); b = np.zeros(c.shape, int); n = c.shape[0]; i = np.arange(n)
    for x in range(1, c.shape[1]):
        o = [np.r_[np.full(max(-d, 0), 1e6), c[max(d, 0):n + min(d, 0), x - 1], np.full(max(d, 0), 1e6)] + 1.2 * abs(d) for d in (-1, 0, 1)]; k = np.argmin(o, 0); c[:, x] += np.min(o, 0); b[:, x] = k - 1
    p = [int(c[:, -1].argmin())]
    for x in range(c.shape[1] - 1, 0, -1): p.append(int(np.clip(p[-1] + b[p[-1], x], 0, n - 1)))
    y = smooth1(np.array(p[::-1], float) + y0, 3.); k = (xs >= xa) & (xs <= xb); return dict(x=xs[k].tolist(), y=y[k].tolist(), mid=(xa + xb) / 2, half=(xb - xa) / 2)

def jaw(A, M):
    """ひげのある顔用。口から外へ向かう光線の束の上で、「すぐ内がわが明るく、線の所が暗い」強さがいちばん大きい、なめらかな1本をつなぐ（動的計画法）。あごの先は chin_y の近くに限る。
    元の jaw_plain は最初に当たる暗い所を選ぶので、ひげや唇の下の毛に当たって止まる"""
    if not M.get('beard'): return jaw_plain(A, M)
    L = gb(A, 1.6) @ LUM; O = np.array([(M['mouthL'][0] + M['mouthR'][0]) / 2, (M['mouthL'][1] + M['mouthR'][1]) / 2]); hw = abs(M['mouthL'][0] - M['mouthR'][0]) / 2; T = np.radians(np.arange(-82, 82.1, 1.)); r = np.arange(60., 4.2 * hw, .5); d = np.stack([np.sin(T), np.cos(T)], 1)
    at = lambda q: cv2.remap(L.astype('float32'), (O[0] + d[:, :1] * q).astype('float32'), (O[1] + d[:, 1:] * q).astype('float32'), cv2.INTER_LINEAR)
    v = at(r[None]); inn = np.mean([at(r[None] - k) for k in (8, 11, 14, 17, 20)], 0); e = np.clip(inn - v, 0, 110) * np.clip((inn - 105) / 40, 0, 1) * np.clip((150 - v) / 50, 0, 1); cost = 1 - e / 110
    y = O[1] + d[:, 1:] * r[None]; k = np.abs(np.degrees(T)) < 8; cost[k] += (np.abs(y[k] - M['chin_y']) > 14) * 5
    c = cost.copy(); b = np.zeros(c.shape, int); n = c.shape[1]
    for i in range(1, len(T)):
        q = np.stack([np.r_[np.full(max(-g, 0), 1e6), c[i - 1][max(g, 0):n + min(g, 0)], np.full(max(g, 0), 1e6)] + .012 * abs(g) for g in range(-14, 15)]); a = q.argmin(0); c[i] += q.min(0); b[i] = a - 14
    j = [int(c[-1].argmin())]
    for i in range(len(T) - 1, 0, -1): j.append(int(np.clip(j[-1] + b[i, j[-1]], 0, n - 1)))
    R = smooth1(cv2.medianBlur(r[np.array(j[::-1])].astype('float32')[None], 5)[0], 1.5); print('beard jaw: weakest line strength', round(float(np.percentile([e[i, x] for i, x in enumerate(j[::-1])], 5)), 1)); return (O + d * R[:, None]).round(2).tolist()

def jaw_plain(A, M):
    """あごの線（顔と首・髪のさかい）の真ん中。左右のほおの下から、あごの先まで"""
    f = gb(A, .8); L = f @ LUM; cy = M['chin_y']; mx = (M['mouthL'][0] + M['mouthR'][0]) / 2; my = (M['mouthL'][1] + M['mouthR'][1]) / 2; o = []; O = np.array([mx, my]); hw = abs(M['mouthL'][0] - M['mouthR'][0]) / 2; T = np.radians(np.arange(-82, 82.1, 1.))
    for t in T:
        d = np.array([np.sin(t), np.cos(t)]); r = np.arange(max(.55 * hw, 1.35 * hw * abs(np.sin(t))), 4.2 * hw, .5); p = O + d * r[:, None]; v = cv2.remap(L.astype('float32'), p[None, :, 0].astype('float32'), p[None, :, 1].astype('float32'), cv2.INTER_LINEAR)[0]; dk = np.flatnonzero(v < 118)
        if not len(dk): o.append([]); continue
        c = []; g_ = np.split(dk, np.flatnonzero(np.diff(dk) > 1) + 1)   # 光線の上の、暗い所のかたまり全部（髪の細い束も入る）
        for q in g_[:5]: w = min(len(q) - 1, 40) / 2.; c.append(r[q[0]] + min(w, 8.) / 2)
        o.append(c)
    # あごの先から左右の外へ、なめらかに続くものを選ぶ（ほおにかかる髪の束へ乗り移らない）
    R = np.full(len(T), np.nan); m = len(T) // 2; first = [c[0] if len(c) else np.nan for c in o]; R[m - 6:m + 7] = np.nanmedian(first[m - 6:m + 7]) if np.nanstd(first[m - 6:m + 7]) > 12 else first[m - 6:m + 7]
    for sg in (1, -1):
        for i in range(7, m + 1):
            k = m + sg * i; h_ = [m + sg * j for j in range(max(i - 14, 0), i)]; v = R[h_]; ok = np.isfinite(v); jj = np.arange(len(v))[ok]; pr = np.polyval(np.polyfit(jj, v[ok], 1), len(v)); c = np.array(o[k]); R[k] = c[np.abs(c - pr).argmin()] if len(c) and np.abs(c - pr).min() < .10 * pr else np.nan
    k = np.isfinite(R); R = np.interp(T, T[k], R[k]); R = smooth1(cv2.medianBlur(R.astype('float32')[None], 5)[0], 1.5); P = O + np.stack([np.sin(T), np.cos(T)], 1) * R[:, None]; return P.round(2).tolist()

def cheek(A, M, J, u):
    """ほおの線: あごの線の両はしから、目の高さまで、1行ずつ上へなぞる。返す: {側: [[x, y], …]}（下から上）。
    髪が線に重なる所では、その下で見えていた幅より内へは入れない（ほおは、あごから目の高さまで、せまくならない）"""
    L = gb(A, .8) @ LUM; J = np.array(J); fx = (M['irisL'][0] + M['irisR'][0]) / 2; ye = (M['irisL'][1] + M['irisR'][1]) / 2; hi = float(np.median(L[int(ye + 90 * u):int(ye + 130 * u), int(fx - 150 * u):int(fx + 150 * u)])); o = {}
    for e, sg in (('L', 1), ('R', -1)):
        q = J[(J[:, 0] - fx) * sg > 60 * u]; q = q[np.argsort(-q[:, 1])]; y0 = float(q[-1, 1]); ys = np.arange(int(y0) - 2, int(ye + 8 * u), -1); H = [(v[1], (v[0] - fx) * sg) for v in q[-14:]]; got = np.full(len(ys), np.nan)
        for i, y in enumerate(ys):
            h = np.array(H[-26:]); c = np.polyfit(h[:, 0], h[:, 1], 1); pr = float(np.polyval(c, y)); pr = min(pr, H[-1][1] + 1.2); x = np.arange(int(max(pr - 13 * u, 120 * u)), int(pr + 13 * u)); v = L[y, np.clip((fx + sg * x).round().astype(int), 0, L.shape[1] - 1)]; n_ = L[y, np.clip((fx + sg * (x[:, None] - np.arange(int(5 * u), int(10 * u))[None])).round().astype(int), 0, L.shape[1] - 1)].mean(1); k = np.flatnonzero((v[1:-1] <= v[:-2]) & (v[1:-1] < v[2:]) & (v[1:-1] < hi - 26) & (n_[1:-1] > hi - 42)) + 1   # 線 = 肌より暗い谷で、すぐ内がわは肌
            if len(k): j = k[np.argmin(np.abs(x[k] - pr) + .12 * v[k])]; got[i] = x[j]; H.append((y, .5 * x[j] + .5 * pr))
            else: H.append((y, max(pr, H[-1][1])))
            if i > 40 and np.isfinite(got[i - 40:i + 1]).sum() < 6: break
        w = np.array([v[1] for v in H[-(i + 1):]]); g = np.isfinite(got[:i + 1]); w = np.where(g, got[:i + 1], w) if g.any() else w; last = np.flatnonzero(g)[-1] if g.any() else 0; w = cv2.medianBlur(np.maximum.accumulate(cv2.medianBlur(w[None].astype('float32'), 5)[0])[None], 5)[0]; sl = max((w[last] - w[max(last - 30, 0)]) / max(min(last, 30), 1), 0); r_ = np.arange(1, len(ys) - last); w = np.r_[w[:last + 1], w[last] + sl * 22 * u * (1 - np.exp(-r_ / (22 * u)))]; w = smooth1(w, 6.); o[e] = np.c_[fx + sg * w, ys][::3].round(2).tolist(); print('cheek', e, 'followed up to y =', int(ys[last]), 'of', int(ys[-1]))
    return o

def byhand(J, c, G, M, u):
    """顔のふちを手で読んだ点（head.json の "face_line"）に置きかえる。{"L": [[x, y], …], "R": …}、あごの先の近くから目の高さまで。肌の側ではなく、線の真ん中"""
    from scipy.interpolate import PchipInterpolator as PC; J = np.array(J); O = np.array([(M['mouthL'][0] + M['mouthR'][0]) / 2, (M['mouthL'][1] + M['mouthR'][1]) / 2]); th = np.arctan2(J[:, 0] - O[0], J[:, 1] - O[1]); r = np.hypot(*(J - O).T); ye = (M['irisL'][1] + M['irisR'][1]) / 2; out = {}
    for e, sg in (('L', 1), ('R', -1)):
        if e not in G: out[e] = c[e]; continue
        P = np.array(G[e], float); P = P[np.argsort(-P[:, 1])]
        if len(P) < 5: raise SystemExit('face_line needs at least five points per side, from the chin to eye height')
        s_ = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; v = np.linspace(0, s_[-1], 400); D = np.stack([PC(s_, P[:, i])(v) for i in (0, 1)], 1); a = np.arctan2(D[:, 0] - O[0], D[:, 1] - O[1]) * sg; k = np.argsort(a); m = (th * sg >= a.min()) & (th * sg > 0); r[m] = np.interp(th[m] * sg, a[k], np.hypot(*(D - O).T)[k])
    J = O + np.stack([np.sin(th), np.cos(th)], 1) * smooth1(r, 1.)[:, None]
    for e, sg in (('L', 1), ('R', -1)):
        if e not in G: continue
        P = np.array(G[e], float); P = P[np.argsort(P[:, 1])]; y0 = J[-1 if sg > 0 else 0]; ys = np.arange(int(y0[1]) - 2, int(ye + 8 * u), -1); x = PC(P[:, 1], P[:, 0])(np.clip(ys, P[0, 1], P[-1, 1])); out[e] = np.c_[x, ys][::3].round(2).tolist()
    print('face edge taken from face_line:', ' '.join(sorted(G))); return J.round(2).tolist(), out

def brow(A, M):
    """両方のまゆに5点ずつあるときは、鏡写しにせず、左右をべつべつに読む"""
    if len(M.get('browL', [])) >= 5 and len(M.get('browR', [])) >= 5:
        l, r = brow1(A, {k: v for k, v in M.items() if k != 'browR'}), brow1(A, {k: v for k, v in M.items() if k != 'browL'}); return dict(L=l['L'], R=r['R'], seen='L', good=l['good'], both=True)
    return brow1(A, M)

def brow1(A, M):
    side = 'L' if 'browL' in M else 'R'; P = np.array(M['brow' + side], float); t = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; u = np.linspace(0, t[-1], 60); from scipy.interpolate import PchipInterpolator as PC; c = np.stack([PC(t, P[:, i])(u) for i in (0, 1)], 1); d = np.gradient(c, axis=0); d /= np.hypot(*d.T)[:, None]; n = np.c_[-d[:, 1], d[:, 0]]; n *= np.sign(n[:, 1:]); L = gb(A, .7) @ LUM; r = np.arange(-24, 24.1, .5); q = c[:, None] + n[:, None] * r[None, :, None]; v = cv2.remap(L.astype('float32'), q[..., 0].astype('float32'), q[..., 1].astype('float32'), cv2.INTER_LINEAR); lev = 150.
    a, b = [], []
    for row in v:
        z = len(r) // 2; z = z + int(np.argmin(row[z - 8:z + 9])) - 8; i = j = z
        while i > 0 and row[i - 1] < lev: i -= 1
        while j < len(r) - 1 and row[j + 1] < lev: j += 1
        a.append(r[i]); b.append(r[j])
    if os.environ.get('DBG'): print(np.round(a[::5],1),np.round(b[::5],1))
    a, b = np.array(a), np.array(b); w = b - a; good = (w < 24) & (w > 2); ref = np.median(w[good]) if good.any() else 14; good &= w < 1.7 * ref; ex = np.linspace(0, 1, 60); prof = lambda v, d: np.interp(ex, ex[good], v[good]) if good.any() else d
    a, b = prof(a, -7 + 0 * ex), prof(b, 7 + 0 * ex); taper = np.minimum(1, np.minimum(ex / .10 + .25, (1 - ex) / .35 + .08)); m = (a + b) / 2; h = np.maximum(smooth1((b - a) / 2, 2), 3.) ; h = np.minimum(h, ref * .62) * taper; m = smooth1(m, 3); c = c + n * m[:, None]; S = np.r_[c - n * h[:, None], (c + n * h[:, None])[::-1]]; fx = (M['irisL'][0] + M['irisR'][0]) / 2; F = S * [-1, 1] + [2 * fx, 0]
    o = M.get('browR' if side == 'L' else 'browL')
    if o: q = np.array(o, float); fc = c * [-1, 1] + [2 * fx, 0]; k = np.argsort(fc[:, 0]); F = F + [0, float(np.mean(q[:, 1] - np.interp(q[:, 0], fc[k, 0], fc[k, 1])))]   # 反対がわは、読めた点の高さへずらす
    L_, R_ = (S, F) if side == 'L' else (F, S); return dict(L=L_.round(2).tolist(), R=R_.round(2).tolist(), seen=side, good=[float(ex[good].min()), float(ex[good].max())])

def main(W):
    h = load(W); A = cv2.imread(W + '/art.png'); M = h['marks']; E1 = {e: eye(A, M, e) for e in 'LR'}; J_ = jaw(A, M); un = abs(M['irisL'][0] - M['irisR'][0]) / 289.; c = dict(eye={e: eye(A, M, e, E1['R' if e == 'L' else 'L']) for e in 'LR'}, lip=lip(A, M), jaw=J_, cheek=cheek(A, M, J_, un), brow=brow(A, M), fx=(M['irisL'][0] + M['irisR'][0]) / 2, unit=un)
    if h.get('face_line'): c['jaw'], c['cheek'] = byhand(c['jaw'], c['cheek'], h['face_line'], M, un)
    json.dump(c, open(W + '/curves.json', 'w')); K = 3; I = cv2.resize(A, None, fx=K, fy=K, interpolation=cv2.INTER_CUBIC); ln = lambda P, col, cl=False, t=2: cv2.polylines(I, [np.rint((np.asarray(P, float) + .5) * K * 8).astype(int)], cl, col, t, cv2.LINE_AA, 3)
    for e in 'LR': q = c['eye'][e]; ln(q['ring'], (0, 170, 0), True); ln(np.array(q['lashtop']).T, (200, 60, 255)); x, y, rx, ry = q['iris']; t = np.linspace(0, 2 * np.pi, 90); ln(np.c_[x + rx * np.cos(t), y + ry * np.sin(t)], (255, 90, 0), True); ln(c['brow'][e], (0, 140, 255), True)
    ln(np.c_[c['lip']['x'], c['lip']['y']], (0, 0, 255)); ln(c['jaw'], (220, 200, 0)); [ln(c['cheek'][e], (220, 200, 0)) for e in 'LR']; u = c['unit']; x0, x1 = int(M['eyeOutR'][0] - 70 * u), int(M['eyeOutL'][0] + 70 * u); y0, y1 = int(M['irisL'][1] - 150 * u), int(M['chin_y'] + 40 * u); J = I[y0 * K:y1 * K, x0 * K:x1 * K]; cv2.imwrite(W + '/trace.jpg', cv2.resize(J, None, fx=1.5 / K * 1.3, fy=1.5 / K * 1.3, interpolation=cv2.INTER_AREA), [1, 92])
    print('iris', {e: [round(v, 1) for v in c['eye'][e]['iris']] for e in 'LR'}, 'detected brow span', c['brow']['seen'], c['brow']['good'])
if __name__ == '__main__': main(sys.argv[1])
