"""髪の面と、一周の絵、抜き型を作る。使い方: hair.py 作業フォルダー
先に hull.py を動かしておく。できる物: hair.npz（G 面の点 [行,角度,3]、C 絵、A 抜き型、S 内がわの頭に使う一周の絵、th、v）、hair.jpg（確かめの絵: 上=hair texture、中=抜き型、下=抜いた所の奥に見える絵）
座標は正面の絵の画素。角度 0 = 正面、＋ = 本人の左"""
import sys; from common import *
from hull import frames
import cutout as CT
TW = 4320   # 一周の絵の横幅

def face_radius(H, O, th, y, h=None):
    """顔の面の、髪の中心 O から測った半径（行 y × 角度 th）。顔の範囲の外は 0"""
    s = H['scale']; d = np.load(H['face'] + '/face.npz'); P = d['P'] * s; Y = d['Y'] * s
    if h is not None: Y = h.Y; t = np.radians(h.ph); P = np.stack([h.Xc + h.R * np.sin(t), 0 * h.R + Y[:, None], h.Z0 - h.R * np.cos(t)], -1)   # ほおを広げた後の顔
    o = np.zeros((len(Y), len(th)))
    for i in range(len(Y)):
        x, z = P[i, :, 0] - O[0], P[i, :, 2] - O[2]; a = np.arctan2(x, -z); r = np.hypot(x, z); k = np.argsort(a); o[i] = np.interp(th, a[k], r[k], left=0, right=0)
    R = np.stack([np.interp(y, Y, o[:, j], left=0, right=0) for j in range(len(th))], 1); up = y < Y[0]; R[up] = o[0] * SM(1 - (Y[0] - y[up]) / 160.)[:, None]; return R

def lashzone(h, O, row, K, shape):
    """一周の絵の中で、まつげが写っている所（髪と同じ暗さなので、髪とまちがえない）。paint.py が切り出したまつげの形を、顔の面にのせて、向きと高さに直す。広く外すと、となりの前髪まで横に切れる"""
    q = np.zeros(shape, 'uint8'); w = shape[1]
    for e in 'LR':
        x0, x1, y0, y1 = h.lay['lashbox' + e]; al = h.lay['lash' + e][..., 3]; v, k = np.nonzero(al > 60); x, y = x0 + (k + .5) / 4 - .5 - CX, y0 + (v + .5) / 4 - .5; an = np.degrees(np.arctan2(x - O[0], O[2] - h.S(x, y))); q[np.clip(np.rint(np.interp(y, row, np.arange(len(row)))).astype(int), 0, shape[0] - 1), np.rint((an + 180) * K).astype(int) % w] = 1
    return cv2.dilate(cv2.morphologyEx(q, cv2.MORPH_CLOSE, el(7)), el(int(.6 * K) | 1)) > 0

def lockedge(A, fs, pa, row, ye, u, K):
    """目じりの上で、顔の横の束の内がわのふちを1本につなぐ。上は正面の絵（fs）、下は一周の絵（pa）のふち。2枚を重ねるだけだと、間に穴や、島のような切れ端が残る"""
    A = A.copy(); c = A.shape[1] // 2; h = int(52 * K); far = int(60 * K); r0, r1 = [int(np.abs(row - (ye + v * u)).argmin()) for v in (-78, 14)]
    for s in (-1, 1):
        E = []
        for y in range(r0, r1):
            e = []
            for m in (fs, pa):
                v = m[y, c + s * np.arange(far)] > .5; b = h if m is fs else far - 1
                while b > 0 and not v[b] and b > 44 * K: b -= 1
                if not v[b]: e.append(np.nan); continue
                q = np.flatnonzero(~v[:b]); e.append(q[-1] + 1. if len(q) else 0.)
            E.append(e)
        E = np.array(E, float); t = SM((np.arange(r0, r1) - r0) / max(r1 - r0 - 1., 1)); f, p = E.T; ok = np.isfinite(f) & np.isfinite(p) & (np.abs(f - p) < 11 * K)
        if ok.sum() < .5 * len(ok): continue
        g = np.interp(np.arange(len(ok)), np.flatnonzero(ok), (f * (1 - t) + p * t)[ok]); g = smooth1(g, 3.); x = np.arange(far)
        for i, y in enumerate(range(r0, r1)):
            j = c + s * x; lo = np.nanmin([f[i], p[i], g[i]]) - 1.5 * K; z = (x > lo) & (x < h); A[y, j[z]] = np.clip((x[z] - g[i]) / 2. + .5, 0, 1)
    return A

def tipease(A, row, ye, u, K):
    """目の下で、顔の横の束の内がわのふちに残る小さい段（3度まで）を、下へなだらかにつなぐ。正面の絵の毛先が終わった高さで、ふちが急に引っこむと、髪が欠けて見える。大きい段は、描かれた毛先なのでそのまま"""
    A = A.copy(); c = A.shape[1] // 2; far = int(70 * K); y = np.flatnonzero((row > ye) & (row < ye + 330 * u)); dy = abs(float(np.median(np.diff(row)))) / u; x = np.arange(far)
    for s in (-1, 1):
        j = c + s * x; v = A[y][:, j] > .5; n = max(int(12 * K), 1); run = np.array([np.convolve(r, np.ones(n), 'full')[n - 1:] >= n - .5 for r in v]); ok = run.any(1); e = np.where(ok, run.argmax(1), 0).astype(float); g = e.copy()
        for i in range(1, len(y)):
            if ok[i] and ok[i - 1]: g[i] = min(e[i], g[i - 1] + 3 * K * dy / 170.) if e[i] - g[i - 1] < 3 * K else e[i]
        b = np.flatnonzero(np.diff(np.r_[0, (g < e - .5).astype(int), 0]))
        for p, q in zip(b[::2], b[1::2]):   # 下でもとのふちに追いつかない所はうめない。途中で切れて、四角い切れ端になる
            if q >= len(y) or not ok[q] or e[q] - g[q - 1] > K: g[p:q] = e[p:q]
        for i in np.flatnonzero(ok & (g < e - .5)): z = (x > g[i] - 1.5) & (x <= e[i] + 2); A[y[i], j[z]] = np.maximum(A[y[i], j[z]], np.clip(x[z] - g[i] + .5, 0, 1))
    return A

def straight(F, a, O, th, rows, s, mid):
    """行×角度ごとに、その角度を正面に見るコマで、髪（暗い）かどうか。半径を決める前でも読める"""
    n = F.shape[2]; o = np.zeros((len(rows), len(th)), 'uint8'); v = np.clip(np.rint(rows / s).astype(int), 1, F.shape[1] - 2)
    for j, t in enumerate(th): i = int(np.abs((a - np.degrees(t) + 180) % 360 - 180).argmin()); q = np.radians(a[i]); c = int(round((O[0] * np.cos(q) + O[2] * np.sin(q)) / s + n / 2 - .5)); o[:, j] = (np.stack([F[i][v + k, c - 1:c + 2].mean(1) for k in (-1, 0, 1)]).mean(0) @ LUM) < mid
    return CT.wmorph(CT.wmorph(o, cv2.MORPH_CLOSE, 5), cv2.MORPH_OPEN, 5) > 0

def bridge(own, gap):
    """つやや逆光で白く光る髪は「髪ではない」と読まれ、そこだけ幅の目標がなくなって輪郭がへこむ。上も下も髪なら、間（gap 行まで）も髪とみなす。顔が外形になる所は下に髪がないので入らない"""
    o = np.pad(own.transpose(0, 2, 1).reshape(-1, own.shape[1]).astype('uint8'), ((0, 0), (gap, gap))); o = cv2.morphologyEx(o, cv2.MORPH_CLOSE, np.ones((1, gap | 1), 'uint8'))[:, gap:-gap]; return o.reshape(own.shape[0], 2, -1).transpose(0, 2, 1) > 0

def support(rows, th, d, a, O, s, front=.7):
    """動画の輪郭から、向き th ごと・高さごとの、軸からいちばん外までの長さ（髪が外形の所だけ。ほかは nan）"""
    n = len(th); E, own = d['edge'], bridge(d['own'], int(.09 * d['edge'].shape[1])); ar = np.radians(a); v = rows / s - .5; i0 = np.clip(np.floor(v).astype(int), 0, E.shape[1] - 2); f = (v - i0)[None]; ph = np.r_[ar + np.pi / 2, ar - np.pi / 2]; o0 = (O[0] * np.cos(ar) + O[2] * np.sin(ar))[:, None]; cx = E.shape[1] / 2 - .5; X = E[:, i0] * (1 - f[..., None]) + E[:, i0 + 1] * f[..., None]; S = np.concatenate([(X[..., 1] - cx) * s - o0, -((X[..., 0] - cx) * s - o0)]); W = np.concatenate([own[:, i0, 1], own[:, i0, 0]]) & np.isfinite(S); S = np.where(W, S, 0)   # S: 向き ph の、いちばん外の位置
    k = np.mod(np.degrees(ph) + 180, 360); T = np.degrees(th) + 180; b = lambda q: CT.wblur(q.astype('float32'), 3.); near = np.cos(np.r_[ar, ar]) > 0
    def side(m): ix = np.flatnonzero(m)[np.argsort(k[m])]; q = np.stack([np.interp(T, k[ix], S[ix, y], period=360) for y in range(len(rows))]); w = np.stack([np.interp(T, k[ix], W[ix, y].astype(float), period=360) for y in range(len(rows))]) > .5; return np.where(w, b(q * w) / np.maximum(b(w), 1e-3), np.nan)
    # 動画の絵は、前から見た幅とうしろから見た幅がそろわない。うしろの幅だけに合わせると、よく見える前からの髪が細くなるので、前から見た幅を front の割合で優先する（真正面と真うしろの向きは半々）
    A_, B_ = side(near), side(~near); w = .5 + (front - .5) * np.abs(np.sin(th))[None]; S = np.where(np.isfinite(A_) & np.isfinite(B_), A_ * w + B_ * (1 - w), np.where(np.isfinite(A_), A_, B_))
    return S

def fit_cap(Rc, Rs, Dc, O, th, rows, d, a, s, u, front=.7):
    """目より上の丸みも、下の髪と同じ目標に合わせる。下だけを広げると、つなぎ目（つやの高さ）で輪郭が折れて、頭の上がすぼんで見える。先につなぎ目の太さをそろえ、つなぎ目の少し下までをひと続きにして、高さごとの輪切りで横の幅を動画に合わせる"""
    ph = np.arcsin(-Dc[:, 0, 1]); n = len(th); y0 = rows[0]; top = (O[1] - Rc * np.sin(ph)[:, None]).min(); y = np.arange(top + 6 * u, y0 + 150 * u, 4.); S = support(y, th, d, a, O, s, front); soft = lambda q, x, z: cv2.GaussianBlur(np.concatenate([q[:, -40:], q, q[:, :40]], 1).astype('float32'), (0, 0), sigmaX=x, sigmaY=z, borderType=cv2.BORDER_REPLICATE)[:, 40:-40].astype(float); C = np.cos(th[:, None] - th[None])
    Rc = stretch(Rc, ph, O, y, 1 + (Rs[0] / np.maximum(Rc[-1], 1) - 1)[None] * SM((y - y0 + 110 * u) / (110 * u))[:, None]); h = profile(Rc, Rs, ph, O, rows, y); K = np.ones((len(y), n)); w0 = (SM((y - top - 20 * u) / (80 * u)) * (1 - SM((y - y0 - 60 * u) / (80 * u))))[:, None]
    for _ in range(12): q = (h * (1 + (K - 1) * w0))[:, :, None] * C[None]; w = S / q.max(1); K = np.clip(soft(K * (1 + (np.nan_to_num(w, nan=1.) - 1) * .8), 4., 3.), .92, 1.25)
    K = 1 + (K - 1) * w0; print('dome widened by at most', round(float(K.max()), 3)); return stretch(Rc, ph, O, y, K), Rs * np.stack([np.interp(rows, y, K[:, k]) for k in range(n)], 1)

def profile(Rc, Rs, ph, O, rows, y):
    """丸みと下の髪をひと続きにした、高さ y ごとの半径"""
    Y, H = O[1] - Rc * np.sin(ph)[:, None], Rc * np.cos(ph)[:, None]; return np.stack([np.interp(y, np.r_[Y[::-1, k][::-1], rows], np.r_[H[::-1, k][::-1], Rs[:, k]]) for k in range(Rc.shape[1])], 1)

def stretch(R, ph, O, y, K):
    """丸みの部分を、高さ y ごとの割合 K で横へ広げる（高さは変えない）"""
    Y, H, o = O[1] - R * np.sin(ph)[:, None], R * np.cos(ph)[:, None], R.copy()
    for j in range(R.shape[1]): p, v = H[:, j] * np.interp(Y[:, j], y, K[:, j]), O[1] - Y[:, j]; e = np.arctan2(v, p); o[:, j] = np.interp(ph[::-1], e[::-1], np.hypot(p, v)[::-1])[::-1]
    o[0] = o[0].mean(); return o

def ease(Rc, Rs, Dc, O, rows, u):
    """丸みと下の髪のつなぎ目で、曲がりが1か所に集まると、輪郭に角が見える。半径の2乗を縦にならすと（丸い形はそのまま、角だけが広がる）、曲がりが上下に分かれる"""
    ph = np.arcsin(-Dc[:, 0, 1]); top = (O[1] - Rc * np.sin(ph)[:, None]).min(); y = np.arange(top + 4 * u, rows[0] + 260 * u, 2.); n = Rc.shape[1]; h = profile(Rc, Rs, ph, O, rows, y)
    k = lambda q, z: cv2.GaussianBlur(q.astype('float32'), (1, 0), sigmaX=0.001, sigmaY=z * u / 2., borderType=cv2.BORDER_REPLICATE).astype(float); m = np.sqrt(k(h ** 2, 26.)); w = (SM((y - top - 40 * u) / (60 * u)) * (1 - SM((y - rows[0] - 90 * u) / (90 * u))))[:, None]; K = 1 + (m / np.maximum(h, 1) - 1) * w
    return stretch(Rc, ph, O, y, K), Rs * np.stack([np.interp(rows, y, K[:, j]) for j in range(n)], 1)

def fit_width(r, Rh, th, rows, d, a, O, s, on, it=80, pin=None, front=.7, tuck=18.):
    """奥行きを下げたせいで輪郭が細くなった分を戻す。どの向きから見ても、動画で髪が外形になっている所に届くように、髪のある所だけをふくらませる。束のふち（髪と肌のさかい）は測った位置から動かさないので、束はふちから丸くふくらむ
    on = 髪のある所（行×角度）。pin = 動かしてよい割合（行×角度、0 = 動画で測った位置のまま）"""
    n = len(th); S = support(rows, th, d, a, O, s, front); b = lambda q: CT.wblur(q.astype('float32'), 3.)
    on = on.copy(); g0 = on.copy(); up = int(170 / (rows[1] - rows[0]))
    for q in range(n):
        k = np.flatnonzero(~on[:, q])
        if 60 < abs(np.degrees(th[q])) < 100 and len(k): g0[max(k[0] - up, 0):k[0], q] = False
    deg = np.degrees(th[1] - th[0]); D = np.stack([np.minimum.reduce([np.where(np.roll(~q, z), abs(z) * deg, 1e3) for z in range(-14, 15)]) for q in g0]); g = np.clip(D / 9., 0, 1); g = g * (2 - g)
    dy = rows[1] - rows[0]; soft = lambda q, x, y: cv2.GaussianBlur(np.concatenate([q[:, -30:], q, q[:, :30]], 1).astype('float32'), (0, 0), sigmaX=x / deg, sigmaY=y / dy, borderType=cv2.BORDER_REPLICATE)[:, 30:-30].astype(float); g = soft(g, 1.5, 26.); top = np.maximum(soft(Rh, 1.5, 16.), r); t0_ = top; hr = np.stack([(Rh * np.cos(th - t)[None]).max(1) for t in th], 1); S = np.minimum(S, hr * 1.25); top = top * soft(np.maximum(np.nan_to_num(S / hr, nan=1.), 1), 4., 30.) if front > .5 else top
    # 耳のうしろの髪のふちは、測った所（耳のすぐうしろ）に残し、そこから tuck 度かけて外へ丸くふくらませる。ふちごと外へ出すと、耳とのあいだに暗い空洞が開く
    ad = np.abs(np.degrees(th)); ga = ~on & ((ad > 56) & (ad < 104))[None]; ga = np.stack([np.minimum.reduce([np.where(np.roll(ga, z, 1), abs(z) * (th[1] - th[0]) * 180 / np.pi, 1e3) for z in range(-24, 25)])])[0]; ga = np.where((ad > 70)[None], SM(ga / tuck), 1.); ga = soft(ga, 1., 40.); lo_ = soft(np.minimum(r, t0_) * .5 + t0_ * .5, 3., 70.); top = np.minimum(top, soft(lo_ + (top - lo_) * ga, .8, 14.)) if tuck else top
    pin = np.ones((len(rows), n)) if pin is None else pin; g = g * pin; can = on & (pin > .3)
    c = np.cos(th[:, None] - th[None]); K = np.exp(-(np.degrees(np.arccos(np.clip(c, -1, 1))) / 7.) ** 2); r0 = r.copy(); z = np.arange(0, n, 2)
    for k in range(it):
        Q = np.where(on, r, -1e3)[:, :, None] * c[None][:, :, z]; Q[~on] = -1e3; j = np.where(can[:, :, None], Q, -2e3).argmax(1); dd = np.nan_to_num(np.maximum(S[:, z] - Q.max(1), 0)); add = np.zeros_like(r)
        for q in range(len(z)): np.maximum.at(add, (np.arange(len(r)), j[:, q]), np.minimum(dd[:, q], 60))
        r = np.minimum(r + .6 * g * soft((add[:, :, None] * K[None]).max(1), .1, 20.), top)
        if k % 10 == 9: r = np.minimum(top * soft(r / top, 1.5, 40.), top)   # 高さごとにばらばらに動かすと、束が波打つ。外形に対する割合でならすと、輪郭にこぶやへこみが残らない
    print('silhouette still short by (image pixels): mean', round(float(dd[np.isfinite(S[:, z])].mean()), 1), 'max', round(float(dd.max()), 1)); return r

def sample(F, a, s, P, th, W, border=cv2.BORDER_REPLICATE):
    """点 P（行×列×3、絵の画素）を、それぞれの列の角度 th（度）を正面に見るコマから読む。となりの2コマを混ぜる"""
    n = F.shape[2]; N = len(F); A = np.r_[a - 360, a, a + 360]; o = np.zeros(P.shape[:2] + (3,), 'float32'); q = np.interp(np.mod(th, 360), A, np.arange(3 * N)) - N; i0 = np.floor(q).astype(int); f = q - i0
    for k, w in ((0, 1 - f), (1, f)):
        i = (i0 + k) % N; r = np.radians(a[i]); u = (P[..., 0] * np.cos(r) + P[..., 2] * np.sin(r)) / s + n / 2 - .5; v = P[..., 1] / s
        for g in np.unique(i): m = i == g; o[:, m] += cv2.remap(F[g], u[:, m].astype('float32'), v[:, m].astype('float32'), cv2.INTER_CUBIC, borderMode=border).astype('float32') * w[m][None, :, None]
    return o.clip(0, 255)

def shine(A, Y, ye, skin, dark):
    """髪の中の明るいつやは、色だけで見ると肌とまちがえて穴になる。髪にかこまれ、目より上で閉じている穴は、つやとしてふさぐ。肌の赤みがある穴（髪の束のすき間のひたい）は残す。ただし一周の絵で髪の色なら、つやとする（dark）"""
    w = A.shape[1]; h = np.hstack([A < .5] * 2).astype('uint8'); n, l, st, _ = cv2.connectedComponentsWithStats(h); low = np.full(n, -1e9); np.maximum.at(low, l.ravel(), np.hstack([Y] * 2).ravel()); tone = np.bincount(l.ravel(), np.hstack([skin] * 2).ravel(), n) / st[:, 4]; k = np.isin(l, np.flatnonzero((low < ye - 20) & ((tone < .5) | (np.bincount(l.ravel(), np.hstack([dark] * 2).ravel(), n) / st[:, 4] > .6)) & (st[:, 0] > 0) & (st[:, 0] + st[:, 2] < 2 * w))) & (h > 0); k = k[:, :w] | k[:, w:]; g = cv2.dilate(k.astype('uint8'), el(9)) > 0; A = A.copy(); A[g] = 1; return A, g

def poly(q, row, k, shape):
    m = np.zeros(shape, 'uint8'); q = np.asarray(q, float); cv2.fillPoly(m, [np.round(np.c_[(q[:, 0] + 180) * k, np.interp(q[:, 1], row, np.arange(len(row)))] * 8).astype(int)], 1, cv2.LINE_8, 3); return m > 0

def locks(H, F, a, O, th, rows, Rs, hair, ye, u, dark):
    """顔の横の髪束の奥行きを、正面の絵で合わせる。束の内がわのふちが何度の向きに見えるかは一周の動画から、正面での横の位置は選ばれた絵から分かるので、半径が決まる"""
    s = H['scale']; n = F.shape[2]; T = np.arange(24, 84, 1.5); ys = np.arange(ye + 30 * u, ye + 170 * u, 10 * u); Rs = Rs.copy(); deg = np.degrees(th); ks = {}
    for sg in (-1, 1):
        K = []
        for y in ys:
            v = []
            for t in T: i = int(np.abs((a - sg * t + 180) % 360 - 180).argmin()); q = np.radians(a[i]); c = int(round((O[0] * np.cos(q) + O[2] * np.sin(q)) / s + n / 2)); v.append(float((F[i][int(y / s) - 1:int(y / s) + 2, c - 1:c + 2] @ LUM).mean()) < dark)
            v = np.array(v); j = next((k for k in range(len(v) - 5) if v[k:k + 5].all()), None); x = np.arange(hair.shape[1]); q = np.abs(x[hair[int(y)] & (sg * (x - CX) > 120 * u)] - CX)
            if j is not None and len(q): R0 = np.interp(sg * T[j], deg, Rs[np.abs(rows - y).argmin()]); K.append(((q.min() - sg * O[0]) / np.sin(np.radians(T[j])) / R0, T[j]))
        if len(K) < 6: continue
        k = float(np.clip(np.median([q[0] for q in K]), .74, 1.)); te = float(np.median([q[1] for q in K])); w = SM((sg * deg - te + 14) / 12.) * (1 - SM((sg * deg - te - 4) / 16.)); ks[sg] = (k, w); print('front lock edge at', te)
    for sg, (k, w) in ks.items(): k = float(np.mean([v[0] for v in ks.values()])); print('front lock radius x', round(k, 3)); Rs *= 1 - (1 - k) * w[None] * SM((rows - ye + 230 * u) / (260 * u))[:, None]
    return Rs

def edges(row, mid):
    """明るさの列の中の、髪と肌のさかい（小数の位置）と向き（+1 = 左が肌・右が髪）"""
    d = row - mid; i = np.flatnonzero(d[:-1] * d[1:] < 0); return i + d[i] / (d[i] - d[i + 1]), np.where(d[i] > 0, 1, -1)

def track(R, a, O, t, pol, sg, mid, span=26):
    """髪の中心から t 度に見えるふちを、前後のコマへ追い、横と奥を出す（1点は、向き q のコマで 横*cos(q) + 奥*sin(q) に写る。何コマも読めば2つの未知数が決まる）。R: コマ×横 の明るさ。返す: 半径, 角度, 読めたコマ数, 誤差（画素）"""
    n = R.shape[1]; N = len(a); q = lambda i: np.radians((a[i] + 180) % 360 - 180); i0 = int(np.abs((a - sg * t + 180) % 360 - 180).argmin()); e, p = edges(R[i0], mid); k = np.flatnonzero(p == pol); c = O[0] * np.cos(q(i0)) + O[2] * np.sin(q(i0)) + n / 2 - .5
    if not len(k) or np.abs(e[k] - c).min() > 6: return None
    x0 = e[k[np.abs(e[k] - c).argmin()]]; A = [[np.cos(q(i0)), np.sin(q(i0))]]; U = [x0 - n / 2 + .5]; th = sg * np.radians(t); P = (O[0] + 170 * np.sin(th), O[2] - 170 * np.cos(th)); pr = lambda i: P[0] * np.cos(q(i)) + P[1] * np.sin(q(i)); da = 360. / N
    for d in (1, -1):
        last = x0; v = pr((i0 + d) % N) - pr(i0)
        for s in range(1, int(span / da) + 1):
            i = (i0 + d * s) % N; e, p = edges(R[i], mid); k = np.flatnonzero(p == pol)
            if not len(k): break
            z = e[k[np.abs(e[k] - last - v).argmin()]]
            if abs(z - last - v) > 1.6: break
            v = (z - last + v) / 2; last = z; A.append([np.cos(q(i)), np.sin(q(i))]); U.append(z - n / 2 + .5)
    if len(U) < 14: return None
    A, U = np.array(A), np.array(U); w = np.ones(len(U))
    for _ in range(8): p = np.linalg.lstsq(A * w[:, None], U * w, rcond=None)[0]; r = np.abs(A @ p - U); w = 1 / np.sqrt(np.maximum(r, .4))
    x, z = p[0] - O[0], p[1] - O[2]; return np.hypot(x, z), sg * np.degrees(np.arctan2(x, -z)), len(U), r.mean()

def sides(H, F, a, O, th, rows, Rh, ye, u, mid):
    """耳が見える髪型の、横の髪の半径。束のふち（前の束の前と後ろ、耳のすきまの後ろの髪の前）が、動画の中をどれだけ動くかを追って測り、外形に対する割合をなめらかにつなぐ。外形そのままでは、束がふくらんで顔から浮く。
    測った値は sides.json に残る。動画と並べて合わない時は head.json の "hair": {"table": {"角度（＋は本人の左）": [高さごとの半径]}, "table_y": [高さ]} に書くと、その値に替わる"""
    s = H['scale']; n = F.shape[2]; cfg = H.get('hair', {}); deg = np.degrees(th); m = (-np.arange(len(th))) % len(th); R = np.minimum(Rh, Rh[:, m] * 1.03); W_ = np.concatenate([R[:, -30:], R, R[:, :30]], 1).astype('float32'); W_ = cv2.GaussianBlur(W_, (0, 0), sigmaX=4., sigmaY=26 * u / (rows[1] - rows[0]), borderType=cv2.BORDER_REPLICATE)[:, 30:-30]; R = R + (W_ - R) * SM((rows - ye + 200 * u) / (120 * u))[:, None]   # 毛束の出入りがそのまま残ると、ななめから見た髪がうねる
    T = np.arange(24, 112, 1.); ys = np.arange(ye - 60 * u, ye + 300 * u, 16 * u); note = {}; out = R.copy(); Os = np.asarray(O) / s
    for sg in (1, -1):
        pts = []; run = []
        for y in ys:
            v = int(y / s); Q = gb((F[:, v - 1:v + 2] @ LUM).mean(1), .7) if v + 2 < F.shape[1] else None
            if Q is None: continue
            d = np.zeros(len(T) + 2, int)
            for k, t in enumerate(T): i = int(np.abs((a - sg * t + 180) % 360 - 180).argmin()); q = np.radians(a[i]); c = int(round(Os[0] * np.cos(q) + Os[2] * np.sin(q) + n / 2)); d[k + 1] = Q[i, c - 1:c + 2].mean() < mid
            e = np.flatnonzero(np.diff(d)).reshape(-1, 2); e = [(p, q) for p, q in e if q - p >= 4]
            w = [(T[p], T[min(q, len(T) - 1)]) for p, q in e]; two = len(w) >= 2 and y > ye and 74 < w[-1][0] < 104
            for p, q in e:
                for j, pol in ((p, sg), (q, -sg)):
                    if not two and T[min(j, len(T) - 1)] > 58: continue   # 耳の上は、内がわの生え際が見えているだけ
                    if j <= 1 or j >= len(T) - 1: continue
                    g = track(Q, a, Os, T[j], pol, sg, mid)
                    if g and g[3] < 1.9: pts.append((g[1], y, g[0] * s / np.interp(sg * g[1], deg, R[np.abs(rows - y).argmin()]), pol * sg, g[3]))
            if two: r = [q for q in w if q[1] < w[-1][0]]; run.append((y, r[-1][0] if r[-1][0] < 60 else r[0][0], r[-1][1], w[-1][0]))
        P = np.array([p for p in pts if .72 < p[2] < 1.12 and 34 < p[0] < 104])
        if len(run) < 5 or len(P) < 12: return None
        run = np.array(run); kn = np.median(run[:, 1:], 0); kn[1] = max(kn[1], kn[0] + 8); kn[2] = max(kn[2], kn[1] + 8); K = len(kn); lo, hi = run[0, 0], ys[-1]; et = lambda y: (y - lo) / (hi - lo) * 2 - 1
        def basis(t, y): h = np.stack([np.interp(t, kn, np.eye(K)[k]) for k in range(K)], -1); e = et(np.maximum(y, lo)); return (h[..., None] * np.stack([1 + 0 * e, e, e * e], -1)[..., None, :]).reshape(h.shape[:-1] + (3 * K,))
        B = basis(P[:, 0], P[:, 1]); reg = np.diag(np.tile([.02, .5, 1.5], K)); w = 1 / np.maximum(P[:, 4], .5)
        for _ in range(12): c0 = np.linalg.solve(B.T @ (B * w[:, None]) + reg, B.T @ (P[:, 2] * w) + reg @ np.tile([.92, 0, 0], K)); r = np.abs(B @ c0 - P[:, 2]); w = 1 / np.maximum(P[:, 4], .5) / np.maximum(r / .02, 1.)
        X = sg * deg; tt, yy = np.meshgrid(np.clip(X, kn[0], kn[2]), np.clip(rows, lo, hi)); k = np.clip(basis(tt, yy) @ c0, cfg.get('edge_min', .74), 1.02); k = 1 - (1 - k) * (SM((X - 8) / 22.) * (1 - SM((X - kn[2]) / 14.)))[None] * SM((rows - ye + 170 * u) / (110 * u))[:, None]; out = np.where((X > 0)[None], R * k, out)
        e = 'L' if sg > 0 else 'R'; Y5 = np.linspace(ye, hi, 5); tab = [[round(float(np.interp(y, rows, (R * k)[:, np.abs(X - q).argmin()])), 1) for y in Y5] for q in kn]; note[e] = dict(angles=[round(float(q), 1) for q in kn], heights=[round(float(y)) for y in Y5], radius=tab, points=len(P), error=round(float(np.median(r)) , 4)); print('side hair', e, 'edges at', kn.round(), 'radius', [t[::2] for t in tab], 'points', len(P), 'error', round(float(np.median(r)), 4))
    if cfg.get('table'):
        ks = np.array(sorted(float(k) for k in cfg['table'])); tab = np.array([np.interp(rows, cfg['table_y'], cfg['table'][next(q for q in cfg['table'] if float(q) == k)]) for k in ks]).T
        for lo, hi in ((ks[ks < 0].min(), ks[ks < 0].max()), (ks[ks > 0].min(), ks[ks > 0].max())) if (ks < 0).any() and (ks > 0).any() else ((ks.min(), ks.max()),): w = SM((deg - lo + 8) / 8.) * (1 - SM((deg - hi) / 8.)); t = np.stack([np.interp(deg, ks[(ks >= lo) & (ks <= hi)], r[(ks >= lo) & (ks <= hi)]) for r in tab]); wy = (SM((rows - cfg['table_y'][0] + 60 * u) / (60 * u)))[:, None]; out = out * (1 - w[None] * wy) + t * w[None] * wy
    json.dump(note, open(H['W'] + '/sides.json', 'w'), indent=1); return out

def cl0(m, cl):
    """暗い服と重なる所（ふちの線を服の色から拾わない）"""
    return np.zeros(m.shape, bool) if cl is None else cv2.dilate(cl.astype('uint8'), el(9)) > 0

def dimtop(col, el_, at, hc, sk):
    """つむじのまわりの、逆光で薄く光る所。うつむくと、薄い茶色の切れ端が頭の上にのって見えるので、紙の質感を残したまま、まわりの髪の明るさまで下げる（つやの帯は、もっと下なので変わらない）。色をうめる処理より先に使う。後だと、うめた所がのっぺりする"""
    l = np.maximum(col @ LUM, 1); g = lambda q: gb(q, 5.); ls = g(l); r = g(col[..., 2] - col[..., 0]); hr = hc[2] - hc[0]; md = float(np.median(l[(el_ > 24) & (el_ < 50)][:, at < 70])); k = SM((el_ - 26) / 8.)[:, None] * SM((ls / md - .95) / .2); q = np.minimum(1, md / ls); f = col * (1 + (q - 1) * k)[..., None]; k = (SM((el_ - 26) / 8.)[:, None] * SM((r - hr - 4) / 10.))[..., None]; return f * (1 - k) + (f @ LUM)[..., None] * (hc / (hc @ LUM)) * k

def crown(col, P, el_, at):
    """頭のてっぺん。動画にも絵にも写らず、すぐ下の行には逆光の白いふちと外の線が入っているので、その行を引きのばすと扇の模様になる。白いふちより下の帯の髪を、つむじ（正面の分け目の先）へ向かう向きに細長くのばして敷く。髪がつむじから流れて見える。正面の分け目のすじは、少し上まで残す"""
    n = col.shape[1]; e0 = 43 + 11 * (1 - SM((at - 24) / 16.)); t = SM((el_[:, None] - e0[None]) / 8.)[..., None]; i0 = int(np.flatnonzero(el_ < 42)[0]); i1 = int(np.flatnonzero(el_ < 25)[0]); X, Z = P[..., 0], P[..., 2]; c = n // 2; q = int(np.abs(el_ - 57).argmin()); wx, wz = X[q, c], Z[q, c]; dx, dz = X[i0] - wx, Z[i0] - wz; a = np.unwrap(np.arctan2(dx, -dz)); rr = np.hypot(dx, dz); a = np.maximum.accumulate(a); T_ = np.arange(n)
    px, pz = X[:i0 + 2] - wx, Z[:i0 + 2] - wz; ap = np.mod(np.arctan2(px, -pz) - a[0], 2 * np.pi) + a[0]; x = np.interp(ap, np.r_[a, a[0] + 2 * np.pi], np.r_[T_, n]); d = np.hypot(px, pz); s = np.clip(d / np.interp(x, np.r_[T_, n], np.r_[rr, rr[0]]), 0, 1)
    b = col[i0:i1].astype('float32'); l = gb(b, 1.) @ LUM; lm = np.median(l); b = b * np.minimum(1, lm * 1.18 / np.maximum(l, 1))[..., None]; m = b.mean((0, 1)); b = np.concatenate([b, b[:, :64]], 1); f = cv2.remap(b, x.astype('float32'), ((1 - s) * (i1 - i0 - 2)).astype('float32'), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    k = SM(d / (.34 * np.median(rr)))[..., None]; o = col.copy(); o[:i0 + 2] = col[:i0 + 2] * (1 - t[:i0 + 2]) + (f * (.35 + .65 * k) + m * .65 * (1 - k)) * t[:i0 + 2]; return o

def main(W):
    H = load(W); s = H['scale']; cfg = H.get('hair', {}); C = curves(W); u = C['unit']; F, M, a = frames(H); L = np.load(W + '/layers.npz'); d = np.load(W + '/hull.npz'); art = cv2.imread(W + '/art.png').astype('float32'); hc, sk = L['haircol'], L['skincol']; ncap = int(d['ncap']); O = d['O'] * s; th = d['th']; Rh = d['Rh'] * s; rows = d['rows'] * s; dep = d['depth'] * s; wr = lambda x, f: f(np.concatenate([x[:, -40:], x, x[:, :40]], 1).astype('float32'))[:, 40:-40].astype(float)
    # 奥行きは、細かい読みちがいをならし、外形から離れすぎないようにする
    dep = np.minimum(dep, cfg.get('depth_max', 125 * u)); dep = wr(wr(dep, lambda x: cv2.medianBlur(x, 5)), lambda x: cv2.GaussianBlur(x, (0, 0), sigmaX=5., sigmaY=22.)); Rs = Rh[ncap:] - dep
    # 毛先より下は使わない。首や服で外形が細くなる所は、すぐ上の太さを保つ
    from build import Head; hd_ = Head(W)
    fr = face_radius(H, O, th, rows, hd_); arg = (L['hair'], (C['eye']['L']['iris'][1] + C['eye']['R']['iris'][1]) / 2, u, float((hc @ LUM + sk @ LUM) / 2)); Rv = sides(H, F, a, O, th, rows, Rh[ncap:], (C['eye']['L']['iris'][1] + C['eye']['R']['iris'][1]) / 2, u, float((hc @ LUM + sk @ LUM) / 2)) if os.path.exists(W + '/ear.npz') else None
    Rs = np.maximum(Rv, fr + 9 * u * (fr > 0)) if Rv is not None else np.maximum(locks(H, F, a, O, th, rows, np.maximum(Rs, fr + 13 * u * (fr > 0)), *arg), fr + 9 * u * (fr > 0)); Rs = Rs if Rv is not None else Rh[ncap:] + (Rs - Rh[ncap:]) * SM((rows - arg[1] + 170 * u) / (110 * u))[:, None]; on = straight(F, a, O, th, rows, s, float((hc @ LUM + sk @ LUM) / 2)); Rs = fit_width(Rs, Rh[ncap:], th, rows, d, a, O, s, on, pin=np.maximum(SM((np.abs(np.degrees(th)) - cfg.get('pin', 50)) / 14)[None], SM((arg[1] - 70 * u - rows) / (60 * u))[:, None]) if Rv is not None else None, front=cfg.get('width_front', .7), tuck=cfg.get('tuck', 18.))   # 顔の横の束の内がわのふちは、動画で測った位置のまま。そこまで外へ押し出すと、正面の絵の形と3〜4度ずれて、目じりの上で前髪が横に切れる。それより上の前髪は、ふくらみが引っこまないように動かす
    deg_ = np.degrees(th)
    yk = float(d['tip']) - cfg.get('hem', 100) * u; k = np.clip((rows - yk) / (float(d['tip']) - yk), 0, 1.3); cu = np.broadcast_to(cfg.get('curl', [.2, .4]), 2); cu = cu[0] + (cu[1] - cu[0]) * SM((np.abs(deg_) - 72) / 34.); Rs = np.maximum(Rs, Rs[np.abs(rows - yk).argmin()][None] * (1 - cu[None] * k[:, None] ** 2) * (k > 0)[:, None])   # 毛先の束はとがって細く写るので、そのまま使うと首へ巻きこむ。毛先の近くは上の太さを保つ。curl = 毛先が内へ入る割合 [前, うしろ]
    Rc = np.minimum(Rh[:ncap], Rh[:ncap][:, (-np.arange(len(th))) % len(th)] * 1.03) if Rv is not None else Rh[:ncap]; bl = lambda q: wr(q, lambda x: cv2.GaussianBlur(x, (0, 0), 1.2, borderType=cv2.BORDER_REPLICATE)); Rc, Rs = fit_cap(bl(Rc), bl(Rs), d['Dc'], O, th, rows, d, a, s, u, cfg.get('width_front', .7)); Rc, Rs = ease(Rc, Rs, d['Dc'], O, rows, u); R = np.concatenate([Rc, Rs])   # 丸みと下の髪は別々にぼかす。まとめてぼかすと、つなぎ目がへこむ
    nx = int(round(30 * u / (rows[1] - rows[0]))); R = np.concatenate([R, np.repeat(R[-1:], nx, 0) * np.linspace(1, .97, nx)[:, None]]); rows = np.r_[rows, rows[-1] + (rows[1] - rows[0]) * np.arange(1, nx + 1)]   # 切れた毛先をのばす分
    hd = np.stack([np.sin(th), 0 * th, -np.cos(th)], -1); D = np.concatenate([d['Dc'], np.broadcast_to(hd, (len(rows), len(th), 3))]); Ob = np.broadcast_to(O, D.shape).copy(); Ob[ncap:, :, 1] = rows[:, None]; G = Ob + R[..., None] * D
    # 縦の並び: 面にそった長さで等分
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1))]; nv = 88; q = np.linspace(0, t[-1], nv); Gr = np.stack([np.stack([np.interp(q, t, G[:, j, k]) for j in range(len(th))], 1) for k in range(3)], -1); Gc = Gr[:, ::3]; thc = th[::3]
    # 絵: 横 TW × 縦（同じ細かさ）
    TH = int(round(t[-1] / (2 * np.pi * np.median(Rs[:len(Rs)//2])) * TW)); T = (np.arange(TW) + .5) / TW * 360 - 180; v = (np.arange(TH) + .5) / TH * (nv - 1); mx = (((T + 180) / 360 * len(th)) % len(th)); big = np.concatenate([Gr, Gr[:, :1]], 1).astype('float32'); P = cv2.remap(big, np.broadcast_to(mx.astype('float32')[None], (TH, TW)).copy(), np.broadcast_to(v.astype('float32')[:, None], (TH, TW)).copy(), cv2.INTER_LINEAR).astype(float); at = np.abs(T)[None]
    Q = P.copy(); el_ = np.interp(v, q / t[-1] * (nv - 1), np.interp(q, t, np.r_[np.linspace(90, 0, ncap), np.zeros(len(rows))])); lim = np.flatnonzero(el_ < 58)[0]; Q[:lim] = Q[lim]; Q[..., 1] += np.interp(el_, [20, 58], [0, 10 * u])[:, None]   # 頭のてっぺんは、横から見ると外の線しか写らないので、少し下の色を使う
    pano = sample(F, a, s, Q, T, TW); frontc = cv2.remap(CT.unbrow(art, L, C), (Q[..., 0] + CX).astype('float32'), Q[..., 1].astype('float32'), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).clip(0, 255)
    fm = cv2.remap(gb(L['hair'].astype('float32'), .6), (P[..., 0] + CX).astype('float32'), P[..., 1].astype('float32'), cv2.INTER_LINEAR)
    # 抜き型: 前髪は正面の絵、ほかは一周の絵（cutout.py の決まりで）
    KF = 2; ye = (C['eye']['L']['iris'][1] + C['eye']['R']['iris'][1]) / 2; Y = P[..., 1]; pr = sample(F, a, s, P, T, TW); lo, hi = hc @ LUM, sk @ LUM; mid = lo + (hi - lo) * cfg.get('t', .42); tip = float(d['tip']); K12 = TW / 360.; ear_ = os.path.exists(W + '/ear.npz'); rb = lambda I: I[..., 2] - I[..., 0]; row = Y.mean(1)
    fm = cv2.remap(CT.front(L, C, KF), ((P[..., 0] + CX) * KF + (KF - 1) / 2).astype('float32'), (P[..., 1] * KF + (KF - 1) / 2).astype('float32'), cv2.INTER_LINEAR); e1, e0 = cfg.get('front', [46, 52]); yl = ye + cfg.get('front_low', 46) * u; dn = 6. * SM((Y - ye + 70 * u) / (40 * u)) + 6. * SM((Y - ye + 36 * u) / (20 * u)); wl = np.maximum(SM((at - e1 + dn) / (e0 - e1)), SM((Y - yl) / (12 * u))); wc = np.maximum(wl, SM((at - e1 + 11) / 14.) * SM((ye - 90 * u - Y) / (40 * u))); Pb = gb(np.concatenate([P[:, -48:], P, P[:, :48]], 1).astype('float32'), 6.); nz = np.cross(np.gradient(Pb, axis=0), np.gradient(Pb, axis=1))[:, 48:-48]; nz = np.abs(nz) / np.maximum(np.linalg.norm(nz, axis=-1, keepdims=True), 1e-6); nx, nz = nz[..., 0], nz[..., 2]; rim_ = np.maximum.accumulate((L['hair'] > .5).astype('uint8'), 0); rim_ = cv2.remap(cv2.distanceTransform(np.pad(rim_, 1), cv2.DIST_L2, 5)[1:-1, 1:-1], (Q[..., 0] + CX).astype('float32'), Q[..., 1].astype('float32'), cv2.INTER_LINEAR); wc = np.maximum(wc, np.maximum(SM((.74 - nz) / .1) * SM((nx - cfg.get('side_nx', .3)) / .2), SM((cfg.get('rim_width', 30) * u - rim_) / (14 * u))) * SM((ye - 90 * u - Y) / (40 * u)))   # 横を向いた面（丸みの肩）と、絵の髪のふちの近く（rim）は、動画の絵にかえる。正面の絵を貼ると、ふちの逆光やつやが、のびて白くにじむ。真ん中の上は正面の絵のまま（動画の絵は粗く、つむじの毛すじが、はしの四角い棒に見える）   # 0 = 正面の絵、1 = 一周の絵。wl は形、wc は色（上のほうは広くぼかしてつなぐ）
    red = gb(rb(pr), 1.); dark = (gb(pr, 1.) @ LUM < mid) & ~((red > (hc[2] - hc[0]) + .42 * ((sk[2] - sk[0]) - (hc[2] - hc[0]))) & (pr[..., 2] > .5 * (hc[2] + sk[2]) - 12)); drawn = CT.wblur(dark, .3 * K12) > .5; sd = at < cfg.get('tip_side', 100); dark[Y > tip + 7 * u * sd] = False; dark[(at < cfg.get('gap', 27)) & (Y > ye)] = False; dark[el_ > 30] = True
    for q in cfg.get('cut', []): dark &= ~poly(q, row, K12, dark.shape)      # 手で読んだ抜き型（角度, 高さ）。髪にしない所
    dark, _ = shine(dark.astype('float32'), Y, ye, red > .62 * (sk[2] - sk[0]), gb(pr, 1.) @ LUM < (lo + hi) / 2); dark = dark > .5; dark = CT.below(dark, lashzone(hd_, O, row, K12, dark.shape)); low_ = Y > tip - 26 * u; d0 = dark; dark = np.where(low_, cv2.morphologyEx(dark.astype('uint8'), cv2.MORPH_OPEN, np.ones((int(5 * K12), 1), 'uint8')) > 0, dark)
    for _ in range(int(3.2 * K12)): dark = (cv2.dilate(dark.astype('uint8'), np.ones((3, 3), 'uint8')) > 0) & ((d0 & sd) | dark)   # 縦に細長くない物（えりの影など）を消したあと、つながっている毛先だけを戻す
    ez = (at > 57) & (at < 96) & (Y > ye - 10 * u) & (Y < ye + 270 * u) & ear_; dark = np.where(ez, CT.wmorph(dark, cv2.MORPH_OPEN, int(2.6 * K12) | 1), dark); fz = (at > 60) & (at < 84) & (Y > ye - 14 * u) & (Y < ye + 90 * u) & ear_; dark = np.where(fz, CT.wmorph(dark, cv2.MORPH_OPEN, int(6.5 * K12) | 1), dark); m, thin = CT.strands(dark, int(1.45 * K12) | 1)   # fz: 耳の前に下がる細い毛は、切り抜くと黒いきばに見えるので落とす
    for q in cfg.get('keep', []): m |= poly(q, row, K12, m.shape)            # 髪にする所
    R0 = lambda y: int(np.abs(row - y).argmin()); m = np.where(sd, CT.reach(m, R0(tip + 6 * u), R0(tip - 14 * u), R0(tip + 14 * u), K12), CT.reach(m, R0(tip - 5 * u), R0(tip - 25 * u), R0(tip + 14 * u), K12)); m &= drawn | ~sd | (Y < tip - 150 * u) | (at < e1)   # 毛先は、動画に描かれている所だけ（下へ引きのばした分や、縦にならした分で、丸くふくらませない）
    if cfg.get('drawn_tips', True):
        g_ = gb(pr, .8); dk = g_ @ LUM < mid; ct = CT.clothtop(dk[:R0(tip + 40 * u)], K12); hr = dk & ~((rb(g_) > (hc[2] - hc[0]) + .42 * ((sk[2] - sk[0]) - (hc[2] - hc[0]))) & (g_[..., 2] > .5 * (hc[2] + sk[2]) - 12)) & ~((at < cfg.get('gap', 27)) & (Y > ye))
        cl = np.arange(len(m))[:, None] >= ct[None] - 3; mt = CT.tips(m, hr, R0(tip - 70 * u), ct, R0(tip + 14 * u), K12)
    else: mt = cl = None
    if ear_: ez = (at > 60) & (at < 104) & (Y > ye + 64 * u) & (Y < tip - 70 * u); f = cv2.GaussianBlur(CT.wrap(np.clip(CT.sdf(m), -3 * K12, 3 * K12).astype('float32'), 64), (0, 0), sigmaX=.8 * K12, sigmaY=26 * u * len(row) / (row[-1] - row[0]), borderType=cv2.BORDER_REPLICATE)[:, 64:-64] > 0; m = np.where(ez, f, m)   # 耳のすき間の両がわのふちは、縦に長い1本のなめらかな線にする
    A = np.clip((CT.wblur(m, .3 * K12) - .47) * 2.6 + .5, 0, 1); A = np.maximum(A, np.clip(CT.wblur(thin & m, .13 * K12) * 1.5, 0, 1))
    if mt is not None: q = SM((Y - tip + 70 * u) / (14 * u)); A = np.maximum(A * (1 - q), (Y >= tip - 70 * u) * np.clip(CT.wblur(np.clip(CT.sdf(mt), -5, 5), .22 * K12) * .6 + .6, 0, 1)); m = np.where(q > .5, mt, m)   # 毛先は描かれた形のまま。ぼかすと先が丸くなる
    if ear_: q = SM((at - 58) / 4) * SM((94 - at) / 4) * SM((Y - ye + 16 * u) / (12 * u)) * SM((ye + 270 * u - Y) / (16 * u)); A = A * (1 - q) + np.clip((CT.wblur(m, .8 * K12) - .5) * 6 + .5, 0, 1) * q   # 耳のまわりは、もっとなめらかに
    fs = np.clip((fm - .5) * 1.6 + .5, 0, 1); A0 = A; mix = np.clip((CT.sdf(A > .5) * wl + CT.sdf(fs > .5) * (1 - wl)) / 2. + .5, 0, 1); A = np.where(wl <= 0, fs, np.where(wl >= 1, A, mix)); A[np.broadcast_to(el_[:, None] > 30, A.shape)] = 1
    A = lockedge(A, fs, A0, row, ye, u, K12)
    if cfg.get('tipease', True): A = tipease(A, row, ye, u, K12)   # ほおの横へ下りる、先のとがった毛束がある絵では false
    z = (at > 24) & (at < 66) & (Y > ye + 40 * u) & (Y < tip - 60 * u); a_ = A > .5; g = CT.wmorph(a_, cv2.MORPH_CLOSE, int(cfg.get('hairline_gap', 1.7) * K12) | 1) & ~a_ & z; g &= -CT.sdf(a_) < K12 * 1.2 * (1 - SM((Y - tip + 130 * u) / (60 * u))); A = np.where(g | (z & (cv2.dilate(g.astype('uint8'), el(5)) > 0)), np.maximum(A, np.clip((CT.wblur(a_ | g, .2 * K12) - .47) * 2.6 + .5, 0, 1)), A)   # 顔の横の束に沿う細い1本の毛と束のあいだは、離れて見ると肌が白い筋に光る。毛先の近くまで束とつなげ、先だけを V の形に分ける
    n, l, st, _ = cv2.connectedComponentsWithStats(np.hstack([(A > .4).astype('uint8')] * 2)); ok = np.isin(l, np.flatnonzero(st[:, 4] > .3 * st[1:, 4].max())) & (l > 0); ok = ok[:, :TW] | ok[:, TW:]; A = A * cv2.dilate(ok.astype('uint8'), el(5)); n, l, st, _ = cv2.connectedComponentsWithStats((A < .5).astype('uint8')); A[np.isin(l, np.flatnonzero(st[:, 4] < 5 * K12 * K12)) & (l > 0)] = 1
    A, gloss = shine(A, Y, ye, gb(frontc * (1 - wl[..., None]) + pr * wl[..., None], .8)[..., [0, 2]] @ [-1, 1] > .62 * (sk[2] - sk[0]), (gb(pr, 1.) @ LUM < (lo + hi) / 2) & ((wl > .5) | (Y < ye - 170 * u)))
    # 色: 元の絵の画素を、暗い線もふくめて残す。肌がまじった画素だけ、となりの髪の色でうめる
    # 動画の髪は、正面の絵の髪と色味が少しちがうことがある。明るさは変えず、暗い所の色味だけを正面の絵へ寄せる（うつむくと、分け目のまわりだけ別の色の帽子に見える）
    up = (Y < ye - 90 * u) & (el_[:, None] < 42); pick = lambda I, z: np.median(I[z & (I @ LUM < mid) & (I @ LUM > .6 * lo)], 0); f_, p_ = pick(frontc, up & (at < e1 - 12)), pick(pano, up & (at > e0)); g_ = np.clip(f_ / p_, .85, 1.18); g_ = g_ * (p_ @ LUM) / ((p_ * g_) @ LUM); pano = pano * (1 + (g_ - 1) * (1 - SM((pano @ LUM - mid) / 20.))[..., None]); print('hair tint of the video matched to the picture (B, G, R)', g_.round(3))
    c0 = frontc * (1 - wc[..., None]) + pano * wc[..., None]; c0 = dimtop(c0, el_, at[0], hc, sk); c0 = CT.stray(c0, Y < tip - 60 * u, K12); b_ = A > .5; lc = gb(c0, .7) @ LUM; edge = cv2.distanceTransform(np.hstack([b_[:, -64:], b_, b_[:, :64]]).astype('uint8'), 2, 5)[:, 64:-64]; line = (wl < .5) & (lc < lo + .4 * (hi - lo)); core = b_ & ((edge > .75 * K12) | (lc < lo + np.where(wl < .5, .4, .16) * (hi - lo))) & (dark | gloss | (wl < .5) | (lc < mid)); core &= ~((lc > lo + .3 * (hi - lo)) & (edge < 1.6 * K12) & ~line); core &= ((edge > 1.6 * K12) | line | (rb(gb(c0, .7)) < (hc[2] - hc[0]) + .4 * ((sk[2] - sk[0]) - (hc[2] - hc[0]))) | gloss | (Y < ye - 120 * u)) & ((Y < tip - 6 * u) if mt is None else (~cl | (Y < tip - 70 * u))); core = cv2.morphologyEx(core.astype('uint8'), cv2.MORPH_OPEN, el(5)) > 0; fill = pushpull(c0, core, (2, 4, 8, 16, 32, 64)); rim = gb(cv2.erode(gb(c0, .7).astype('float32'), el(int(.7 * K12) | 1)), 1.); k = np.clip((fill @ LUM - rim @ LUM - 3) / 8, 0, 1) * (edge < 1.1 * K12) * ~cl0(m, cl); fill = fill * (1 - k[..., None]) + rim * k[..., None]; col = np.where(core[..., None], c0, fill); k = (np.clip((rb(col) - (hc[2] - hc[0]) - 10) / 14, 0, 1) * (1 - SM((edge - .8 * K12) / (.8 * K12))) * (1 - gb(gloss.astype('float32'), 1.5)) * (1 - gb((line & core).astype('float32'), .7)))[..., None]; col = col * (1 - k) + np.minimum(col @ LUM, lo * 1.1)[..., None] * (hc / lo) * k; col = col + .3 * (col - gb(col, 2.2))
    # 束のすき間や根元に残った、肌がにじんだ茶色い点。一周の絵から取った所だけ、同じ明るさ以下の髪の色にする（正面の絵の髪は、描かれた色のまま）
    hr_, sr_ = hc[2] - hc[0], sk[2] - sk[0]; k = np.clip((rb(gb(col, .8)) - hr_ - .26 * (sr_ - hr_)) / (.14 * (sr_ - hr_)), 0, 1); k = gb(cv2.dilate(k.astype('float32'), el(5)), 1.) * SM((wl - .5) / .4) * SM((Y - ye + 40 * u) / (40 * u)) * (1 - gb(gloss.astype('float32'), 1.5)); col = col * (1 - k[..., None]) + np.minimum(col @ LUM, lo * .8)[..., None] * (hc / lo) * k[..., None]
    col = crown(col, P, el_, at[0])
    np.savez_compressed(W + '/hair.npz', G=Gc, th=thc, C=col.clip(0, 255).astype('uint8'), A=A.clip(0, 1).astype('float32'), O=O, tip=float(d['tip']), pano=pr.astype('uint8')); f = lambda x: cv2.resize(np.asarray(x).clip(0, 255).astype('uint8'), None, fx=.34, fy=.34, interpolation=cv2.INTER_AREA); g = np.dstack([A * 255] * 3); cv2.imwrite(W + '/hair.jpg', np.vstack([f(col * A[..., None] + 255 * (1 - A[..., None])), f(g), f(pr)]), [1, 90]); print('hair texture', col.shape, 'triangles', Gc.shape, 'radii (front, left, back, right)', R[ncap + len(rows)//3, [180, 270, 0, 90]].round())
if __name__ == '__main__': main(sys.argv[1])
