"""髪の面と、一周の絵、抜き型を作る。使い方: hair.py 作業フォルダー
先に hull.py を動かしておく。できる物: hair.npz（G 面の点 [行,角度,3]、C 絵、A 抜き型、S 内がわの頭に使う一周の絵、th、v）、hair.jpg（確かめの絵: 上=hair texture、中=抜き型、下=抜いた所の奥に見える絵）
座標は正面の絵の画素。角度 0 = 正面、＋ = 本人の左"""
import sys; from common import *
from hull import frames
TW = 2880   # 一周の絵の横幅

def face_radius(H, O, th, y):
    """顔の面の、髪の中心 O から測った半径（行 y × 角度 th）。顔の範囲の外は 0"""
    s = H['scale']; d = np.load(H['face'] + '/face.npz'); P = d['P'] * s; Y = d['Y'] * s; o = np.zeros((len(Y), len(th)))
    for i in range(len(Y)):
        x, z = P[i, :, 0] - O[0], P[i, :, 2] - O[2]; a = np.arctan2(x, -z); r = np.hypot(x, z); k = np.argsort(a); o[i] = np.interp(th, a[k], r[k], left=0, right=0)
    R = np.stack([np.interp(y, Y, o[:, j], left=0, right=0) for j in range(len(th))], 1); up = y < Y[0]; R[up] = o[0] * SM(1 - (Y[0] - y[up]) / 160.)[:, None]; return R

def fit_width(r, Rh, th, it=60):
    """奥行きを下げたせいで輪郭が細くなった分を戻す。どの向きから見ても外形の幅に届くように、いちばん張り出している所だけを少しずつふくらませる"""
    c = np.cos(th[:, None] - th[None]); K = np.exp(-(np.degrees(np.arccos(np.clip(c, -1, 1))) / 7.) ** 2); H0 = (Rh[:, :, None] * c[None]).max(1); r = r.copy()
    for _ in range(it):
        Q = r[:, :, None] * c[None]; j = Q.argmax(1); d = np.maximum(H0 - Q.max(1), 0); add = np.zeros_like(r)
        for a in range(0, len(th), 3): np.maximum.at(add, (np.arange(len(r)), j[:, a]), d[:, a])
        up = (add[:, :, None] * K[None]).max(1); r = np.minimum(r + .6 * cv2.GaussianBlur(up.astype('float32'), (1, 61), 14.), Rh)
    return r

def sample(F, a, s, P, th, W, border=cv2.BORDER_REPLICATE):
    """点 P（行×列×3、絵の画素）を、それぞれの列の角度 th（度）を正面に見るコマから読む。となりの2コマを混ぜる"""
    n = F.shape[2]; N = len(F); A = np.r_[a - 360, a, a + 360]; o = np.zeros(P.shape[:2] + (3,), 'float32'); q = np.interp(np.mod(th, 360), A, np.arange(3 * N)) - N; i0 = np.floor(q).astype(int); f = q - i0
    for k, w in ((0, 1 - f), (1, f)):
        i = (i0 + k) % N; r = np.radians(a[i]); u = (P[..., 0] * np.cos(r) + P[..., 2] * np.sin(r)) / s + n / 2 - .5; v = P[..., 1] / s
        for g in np.unique(i): m = i == g; o[:, m] += cv2.remap(F[g], u[:, m].astype('float32'), v[:, m].astype('float32'), cv2.INTER_CUBIC, borderMode=border).astype('float32') * w[m][None, :, None]
    return o.clip(0, 255)

def shine(A, Y, ye, skin):
    """髪の中の明るいつやは、色だけで見ると肌とまちがえて穴になる。髪にかこまれ、目より上で閉じている穴は、つやとしてふさぐ。肌の赤みがある穴（髪の束のすき間のひたい）は残す"""
    w = A.shape[1]; h = np.hstack([A < .5] * 2).astype('uint8'); n, l, st, _ = cv2.connectedComponentsWithStats(h); low = np.full(n, -1e9); np.maximum.at(low, l.ravel(), np.hstack([Y] * 2).ravel()); tone = np.bincount(l.ravel(), np.hstack([skin] * 2).ravel(), n) / st[:, 4]; k = np.isin(l, np.flatnonzero((low < ye - 20) & (tone < .5) & (st[:, 0] > 0) & (st[:, 0] + st[:, 2] < 2 * w))) & (h > 0); k = k[:, :w] | k[:, w:]; g = cv2.dilate(k.astype('uint8'), el(9)) > 0; A = A.copy(); A[g] = 1; return A, g

def points(A):
    """毛先の下の線で平らに切れた束を、流れる向きの先へ細くとがらせる"""
    b = A > .5; last = np.flatnonzero(b.any(1))[-1]; e = np.flatnonzero(np.diff(np.r_[0, b[last - 1].astype(int), 0])).reshape(-1, 2); A = A.copy(); x = np.arange(A.shape[1])
    for l0, r0 in e[(e[:, 1] - e[:, 0]) > 5]:
        w = r0 - l0; l, r = l0, r0; E = []
        for y in range(last, max(last - int(np.clip(2.2 * w, 40, 170)), 1), -1):   # 束を上へたどる。となりの束とくっつく所で止める
            k = np.flatnonzero(np.diff(np.r_[0, b[y, max(l - 6, 0):r + 6].astype(int), 0])).reshape(-1, 2) + max(l - 6, 0)
            if not len(k): continue
            l, r = k[np.argmax(k[:, 1] - k[:, 0])]
            if r - l > 2.2 * w: break
            E.append((y, l, r))
        E = E[::-1]; n = len(E)
        if n < 8: continue
        d = (E[-1][1] + E[-1][2]) - (E[0][1] + E[0][2]); a = .5 + .38 * np.clip(d / (.6 * w), -1, 1)   # 流れる側に先を寄せる
        for i, (y, l, r) in enumerate(E): t = ((i + 1) / n) ** 1.7; c = (r - l) * t; lo, hi = l + c * a, r - c * (1 - a); k = (x >= l - 3) & (x < r + 3); A[y, k] = np.minimum(A[y, k], np.clip(np.minimum(x[k] - lo, hi - x[k]) / 1.6 + .5, 0, 1))
        A[last:, max(l0 - 3, 0):r0 + 3] = 0
    n, lb, st, _ = cv2.connectedComponentsWithStats((A > .5).astype('uint8')); return A * ~np.isin(cv2.dilate(lb.astype('float32'), el(5)), np.flatnonzero(st[:, 4] < .02 * st[1:, 4].max()))   # とがらせた時にちぎれた切れ端を消す

def main(W):
    H = load(W); s = H['scale']; cfg = H.get('hair', {}); C = curves(W); u = C['unit']; F, M, a = frames(H); L = np.load(W + '/layers.npz'); d = np.load(W + '/hull.npz'); art = cv2.imread(W + '/art.png').astype('float32'); hc, sk = L['haircol'], L['skincol']; ncap = int(d['ncap']); O = d['O'] * s; th = d['th']; Rh = d['Rh'] * s; rows = d['rows'] * s; dep = d['depth'] * s; wr = lambda x, f: f(np.concatenate([x[:, -40:], x, x[:, :40]], 1).astype('float32'))[:, 40:-40].astype(float)
    # 奥行きは、細かい読みちがいをならし、外形から離れすぎないようにする
    dep = np.minimum(dep, cfg.get('depth_max', 125 * u)); dep = wr(wr(dep, lambda x: cv2.medianBlur(x, 5)), lambda x: cv2.GaussianBlur(x, (0, 0), sigmaX=5., sigmaY=22.)); Rs = Rh[ncap:] - dep
    # 毛先より下は使わない。首や服で外形が細くなる所は、すぐ上の太さを保つ
    fr = face_radius(H, O, th, rows); Rs = np.maximum(Rs, fr + 13 * u * (fr > 0)); Rs = fit_width(Rs, Rh[ncap:], th); yk = float(d['tip']) - cfg.get('hem', 100) * u; k = np.clip((rows - yk) / (float(d['tip']) - yk), 0, 1.3); Rs = np.maximum(Rs, Rs[np.abs(rows - yk).argmin()][None] * (1 - cfg.get('curl', .2) * k ** 2)[:, None] * (k > 0)[:, None])   # 毛先の束はとがって細く写るので、そのまま使うと首へ巻きこむ。毛先の近くは上の太さを保つ
    R = np.concatenate([Rh[:ncap], Rs]); R = wr(R, lambda x: cv2.GaussianBlur(x, (0, 0), 1.2))
    hd = np.stack([np.sin(th), 0 * th, -np.cos(th)], -1); D = np.concatenate([d['Dc'], np.broadcast_to(hd, (len(rows), len(th), 3))]); Ob = np.broadcast_to(O, D.shape).copy(); Ob[ncap:, :, 1] = rows[:, None]; G = Ob + R[..., None] * D
    # 縦の並び: 面にそった長さで等分
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1))]; nv = 88; q = np.linspace(0, t[-1], nv); Gr = np.stack([np.stack([np.interp(q, t, G[:, j, k]) for j in range(len(th))], 1) for k in range(3)], -1); Gc = Gr[:, ::3]; thc = th[::3]
    # 絵: 横 TW × 縦（同じ細かさ）
    TH = int(round(t[-1] / (2 * np.pi * np.median(Rs[:len(Rs)//2])) * TW)); T = (np.arange(TW) + .5) / TW * 360 - 180; v = (np.arange(TH) + .5) / TH * (nv - 1); mx = (((T + 180) / 360 * len(th)) % len(th)); big = np.concatenate([Gr, Gr[:, :1]], 1).astype('float32'); P = cv2.remap(big, np.broadcast_to(mx.astype('float32')[None], (TH, TW)).copy(), np.broadcast_to(v.astype('float32')[:, None], (TH, TW)).copy(), cv2.INTER_LINEAR).astype(float); at = np.abs(T)[None]
    Q = P.copy(); el_ = np.interp(v, q / t[-1] * (nv - 1), np.interp(q, t, np.r_[np.linspace(90, 0, ncap), np.zeros(len(rows))])); lim = np.flatnonzero(el_ < 58)[0]; Q[:lim] = Q[lim]; Q[..., 1] += np.interp(el_, [20, 58], [0, 10 * u])[:, None]   # 頭のてっぺんは、横から見ると外の線しか写らないので、少し下の色を使う
    pano = sample(F, a, s, Q, T, TW); frontc = cv2.remap(art, (Q[..., 0] + CX).astype('float32'), Q[..., 1].astype('float32'), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).clip(0, 255)
    fm = cv2.remap(gb(L['hair'].astype('float32'), .6), (P[..., 0] + CX).astype('float32'), P[..., 1].astype('float32'), cv2.INTER_LINEAR)
    e1, e0 = cfg.get('front', [32, 50]); wf = 1 - SM((at - e1) / (e0 - e1)); lo = hc @ LUM; hi = sk @ LUM; pl = gb(pano, 1.) @ LUM; pm = np.clip((lo + (hi - lo) * cfg.get('t', .42) - pl) / 14 + .5, 0, 1); pr = sample(F, a, s, P, T, TW); pm2 = np.clip((lo + (hi - lo) * cfg.get('t', .42) - gb(pr, 1.) @ LUM) / 14 + .5, 0, 1); pm2[:lim] = 1; pm = np.where(np.arange(TH)[:, None] < lim, 1., pm2)
    # skin colorより緑や青が強い暗い所（服）は、毛先の下にだけある。毛先より下は捨てる
    ye = (C['eye']['L']['iris'][1] + C['eye']['R']['iris'][1]) / 2; Y = P[..., 1]; pm = pm * (cv2.dilate(cv2.morphologyEx((pm > .5).astype('uint8'), cv2.MORPH_OPEN, el(int(15 * u) | 1)), el(5)) > 0); gap = cfg.get('gap', 27); low = SM((Y - ye - 2) / (26 * u))   # 0 = 正面の絵、1 = 一周の絵
    side = SM((at - e1) / (e0 - e1)); wl = np.maximum(side, low); pl_ = np.where(at > gap, pm, 0); sd = lambda m: (cv2.distanceTransform((m > .5).astype('uint8'), cv2.DIST_L2, 5) - cv2.distanceTransform((m <= .5).astype('uint8'), cv2.DIST_L2, 5)); A = np.clip((sd(fm) * (1 - wl) + sd(pl_) * wl) / 1.6 + .5, 0, 1); A[np.broadcast_to(el_[:, None] > 30, A.shape)] = 1; A[Y > float(d['tip']) - 3] = 0; wf = 1 - wl
    b = (A > .5).astype('uint8'); n, l, st, _ = cv2.connectedComponentsWithStats(np.hstack([b, b])); ok = np.isin(l, np.flatnonzero(st[:, 4] > .5 * st[1:, 4].max())) & (l > 0); ok = ok[:, :TW] | ok[:, TW:]; A = A * cv2.dilate(ok.astype('uint8'), el(5)); 
    n, l, st, _ = cv2.connectedComponentsWithStats((A < .5).astype('uint8')); sm = np.isin(l, np.flatnonzero(st[:, 4] < 260)) & (l > 0); A[sm] = 1; A, gloss = shine(A, Y, ye, gb(frontc * wf[..., None] + pano * (1 - wf[..., None]), .8)[..., [0, 2]] @ [-1, 1] > .62 * (sk[2] - sk[0])); A = points(A)   # 小さな穴はふさぎ、平らに切れた毛先はとがらせる
    col = frontc * wf[..., None] + pano * (1 - wf[..., None]); inn = (A > .9) & (cv2.erode((A > .5).astype('uint8'), el(5)) > 0); fill = pushpull(col, inn, (2, 4, 8, 16, 32, 64)); darker = (col @ LUM < lo + .12 * (hi - lo)) & (A > .5) | gloss; col = np.where((inn | darker)[..., None], col, fill)
    rb = (col[..., 2] - col[..., 0]) - (hc[2] - hc[0]); k = (np.clip((rb - 10) / 14, 0, 1) * (1 - gb(gloss.astype('float32'), 1.5)))[..., None]; col = col * (1 - k) + np.minimum(col @ LUM, lo * 1.1)[..., None] * (hc / lo) * k   # 肌に接した茶色い線は、髪の線の色にする
    top = SM((el_ - 58) / 14.)[:, None, None]; w0 = gb(np.repeat(col[lim:lim + 1], 3, 0), 9.)[1:2]; col = col * (1 - top) + (w0 * .4 + w0.mean(1, keepdims=True) * .6) * top
    np.savez_compressed(W + '/hair.npz', G=Gc, th=thc, C=col.clip(0, 255).astype('uint8'), A=A.clip(0, 1).astype('float32'), O=O, tip=float(d['tip']), pano=pr.astype('uint8')); f = lambda x: cv2.resize(np.asarray(x).clip(0, 255).astype('uint8'), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); g = np.dstack([A * 255] * 3); cv2.imwrite(W + '/hair.jpg', np.vstack([f(col * A[..., None] + 255 * (1 - A[..., None])), f(g), f(pr)]), [1, 90]); print('hair texture', col.shape, 'triangles', Gc.shape, 'radii (front, left, back, right)', R[ncap + len(rows)//3, [180, 270, 0, 90]].round())
if __name__ == '__main__': main(sys.argv[1])
