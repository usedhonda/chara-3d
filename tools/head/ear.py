"""耳が見える髪型のための部品。耳は、耳だけが見えている向きのコマから切り出して、外へ開いた板に貼る（顔の面をふくらませても耳には見えない）。
使い方: ear.py 作業フォルダー（先に hair.py）。できる物: ear.npz、ear.jpg（切り抜きの確かめ）。耳が髪にかくれているキャラでは何も作らない
記入（head.json の "ear_part"。空なら自動）: cut = [角度（＋は本人の左）]、tip = 耳の外のふちの [横, 奥]、root = 付け根の [横, 奥]（コマの画素。ruler.py の板で2つの向きのふちの横位置を読み、横*cos + 奥*sin の式から出す）、lean = [[高さ, 内へのずれ], …]、notch = 切り出したコマで、耳たぶの下の線があごの線に変わる点の [横, 高さ]"""
import sys; from common import *
from hull import frames

def region(f, x0, x1, y0, y1, sk, hc):
    """コマの中の、髪に囲まれた肌のかたまり（耳）"""
    n = f.shape[1]; c = f[y0:y1, n // 2 + x0:n // 2 + x1].astype('float32'); rb = c[..., 2] - c[..., 0]; m = (rb > .40 * (sk[2] - sk[0])) & (c[..., 2] > .5 * (sk[2] + hc[2])); return cv2.morphologyEx(m.astype('uint8'), cv2.MORPH_CLOSE, el(3))   # 大きくすると、耳たぶの下の線をまたいで首とつながる

def find(H, F, a, O, ye, u, sk, hc, low=1e9):
    """耳だけが、ほおとも首ともつながらずに見えている向きのうち、いちばん大きく写っている物を選ぶ（横に近いほど少し有利）。返す: (側, 角度, コマ, マスク, 左上)"""
    s = H['scale']; n = F.shape[2]; best = None; y0, y1 = int((ye - 110 * u) / s), int((ye + 330 * u) / s)
    for sg in (1, -1):
        for t in range(24, 76, 2):
            i = int(np.abs((a - sg * t + 180) % 360 - 180).argmin()); q = np.radians(t); x0, x1 = int((60 * np.cos(q) - 60 * np.sin(q)) * u), int((190 * np.cos(q) + 45 * np.sin(q)) * u); f = F[i] if sg > 0 else F[i][:, ::-1]; m = region(f, x0, x1, y0, y1, sk, hc); k, l, st, ce = cv2.connectedComponentsWithStats(m)
            for c in range(1, k):
                x, y, w, h, A = st[c]
                if A < 700 * u * u * (n / 720) ** 2 or y + h > m.shape[0] - 4 or y < 3 or h > 120 * u or h < 45 * u or w > h * 1.05: continue
                if (y + y0) * s > low: continue   # 耳は目の高さのあたりから始まる。鼻の高さより下から始まる物は、首
                if x + x0 < np.cos(q) * 85 * u - 50 * u * np.sin(q): continue   # ほお
                v = A * (1 + min(t, 56) / 90.) * (1 - .02 * max(t - 58, 0))   # 正面すぎると後ろの髪に、横すぎると外のふちが、かくれる
                if best is None or v > best[0]: best = (v, sg, t, i, l == c, (x0, y0))
    return best

def main(W):
    H = load(W); s = H['scale']; F, M, a = frames(H); L = np.load(W + '/layers.npz'); C = curves(W); u = C['unit']; sk, hc = L['skincol'], L['haircol']; O = np.load(W + '/hull.npz')['O']; ye = (C['eye']['L']['iris'][1] + C['eye']['R']['iris'][1]) / 2; cfg = H.get('ear_part', {}); out = W + '/ear.npz'
    if os.path.exists(out): os.remove(out)
    b = find(H, F, a, O, ye, u, sk, hc, (ye + H['marks']['nose_y']) / 2)
    if b is None or cfg.get('none'): print('ear: no ear found, no ear part. Correct when hair covers the ears. If the character shows an ear, open hull.jpg: the ear is missing from the 3D head'); return
    _, sg, t, i, m, (x0, y0) = b; n = F.shape[2]; f = lambda j: F[j] if sg > 0 else F[j][:, ::-1]; ang = lambda j: abs((a[j] + 180) % 360 - 180)
    # 耳たぶの付け根: 耳たぶの下に、ほおの肌が細く続いて写る。そこを切り落とし、付け根（あごの線の始まり）の横位置と高さを覚える
    m = m.copy(); rows = np.flatnonzero(m.any(1)); run = []; notch = np.array([np.nan, np.nan]); wmax = m.sum(1).max()
    for r in rows: c = np.flatnonzero(m[r]); g = np.split(c, np.flatnonzero(np.diff(c) > 1) + 1); run.append((g[0][0], g[0][-1], len(g[0])))
    run = np.array(run); w_ = run[:, 2]; lo_ = np.flatnonzero(w_ > .55 * wmax)[-1]; t_ = next((k for k in range(lo_ + 1, len(rows)) if w_[k] < .42 * wmax), None)
    if t_ is not None and len(rows) - t_ > 6: e_ = run[t_:min(t_ + 12, len(rows)), 1]; yy_ = rows[t_:t_ + len(e_)]; c_ = np.polyfit(yy_, e_, 1); nx = float(np.polyval(c_, rows[lo_] + 1)); notch = np.array([nx + x0 + 1, rows[lo_] + y0 + 1.]); m[rows[lo_] + 1:, :int(np.ceil(nx)) + 2] = False; k, l_, st, _ = cv2.connectedComponentsWithStats(m.astype('uint8')); m = l_ == 1 + np.argmax(st[1:, 4]); print('ear lobe joins the cheek at (across, height)', notch.round(1).tolist())
    if not np.isfinite(notch[0]): rows = np.flatnonzero(m.any(1)); notch = np.array([np.flatnonzero(m[rows[-9:-3]].any(0))[0] + x0, rows[-1] + y0 + 1.]); print('ear lobe root is behind hair, using the front bottom corner', notch.tolist())   # 付け根が束に隠れている: 耳の前下の角から線を始める
    # 外のふち: 正面寄りから切り出しの向きまで、耳のいちばん外の横位置を追い、2つの未知数（横・奥）を最小二乗で出す
    ys, xs = np.nonzero(m); yc = int(np.percentile(ys, 45)); X = []; U = []
    for g in range(14, int(t) + 1, 3):
        j = int(np.abs((a - sg * g + 180) % 360 - 180).argmin()); q = np.radians(ang(j)); r = region(f(j), int(60 * u), int(215 * u), y0, y0 + m.shape[0], sk, hc)[max(yc - 4, 0):yc + 5]; e = [np.flatnonzero(v)[-1] for v in r if v.any()]
        if len(e) > 5: X.append([np.cos(q), np.sin(q)]); U.append(np.median(e) + int(60 * u) + 1)
    X, U = np.array(X), np.array(U, float); w = np.ones(len(U))
    for _ in range(8): p = np.linalg.lstsq(X * w[:, None], U * w, rcond=None)[0]; r = np.abs(X @ p - U); w = 1 / np.maximum(r, 1.)
    tip = np.array(cfg.get('tip', p), float); q = np.radians(ang(i)); D = np.array([.476, .879]); wide = (xs.max() - xs.min() + 1); leng = wide / (D @ [np.cos(q), np.sin(q)]); root = np.array(cfg.get('root', tip - D * leng), float); print('ear: side', 'L' if sg > 0 else 'R', 'angle', round(float(np.degrees(q)), 1), 'tip', tip.round(1), 'root', root.round(1), 'rim error', r.round(1).max(), 'width', wide)
    # 傾き: 高さごとに外のふちを追い、板を「切り出した向きから見た形が変わらない方向」へずらす（耳たぶは、上よりほおに近い）
    ro = range(int(ys.min()) + y0, int(ys.max()) + y0 + 1); GG = [int(np.abs((a - sg * g + 180) % 360 - 180).argmin()) for g in range(4, int(t) + 16, 3)]; RR = [region(f(j), int(60 * u), int(215 * u), ro[0], ro[-1] + 1, sk, hc) for j in GG]; qs = np.radians([ang(j) for j in GG]); rx = np.full(len(ro), np.nan)
    for k in range(2, len(ro) - 2):
        U = np.array([np.median([np.flatnonzero(v)[-1] for v in r[k - 2:k + 3] if v.any()] or [np.nan]) for r in RR]) + int(60 * u) + 1; ok = np.isfinite(U)
        if ok.sum() < 8: continue
        Q = np.c_[np.cos(qs), np.sin(qs)][ok]; U = U[ok]; w = np.ones(len(U))
        for _ in range(20): p = np.linalg.lstsq(Q * w[:, None], U * w, rcond=None)[0]; r = np.abs(Q @ p - U); w = 1 / np.sqrt(np.maximum(r, .4))
        if np.median(r) < 1.2 and 90 * u < p[0] < 200 * u: rx[k] = p[0]
    col = np.array([np.flatnonzero(v)[-1] if v.any() else np.nan for v in m[ys.min():ys.max() + 1]]) + x0 + 1; D_ = tip - root; cs = np.array([np.cos(q), np.sin(q)]); dx = rx - (root[0] + D_[0] * (col - root @ cs) / (D_ @ cs)); g = np.flatnonzero(np.isfinite(dx)); lean = [[0., 0.]]
    if len(g) > 12: z = cv2.medianBlur(np.interp(np.arange(len(dx)), g, dx[g]).astype('float32')[None], 5)[0]; z = smooth1(np.clip(z, -45 * u, 10 * u), 5); lean = [[float(ro[k]), float(z[k])] for k in np.linspace(g[0], g[-1], 9).round().astype(int)]
    lean = cfg.get('lean', lean); print('ear lean (height, inward shift)', [[round(p), round(v, 1)] for p, v in lean])
    # 切り抜き: 髪の線は使わず、耳の外の線だけを少し含める
    cutf = np.mean([v.any() and np.flatnonzero(v)[0] < xs.min() + .22 * (xs.max() - xs.min()) for v in m[ys.min():ys.max() + 1]]) > .3; K = 6; bx = (xs.min() + x0 - (14 if cutf else 3), xs.max() + x0 + 4, ys.min() + y0 - 3, ys.max() + y0 + 7); A = np.float32([[K, 0, -(bx[0] + n // 2) * K + (K - 1) / 2], [0, K, -bx[2] * K + (K - 1) / 2]]); im = cv2.warpAffine(f(i), A, ((bx[1] - bx[0]) * K, (bx[3] - bx[2]) * K), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    mk = cv2.warpAffine(m.astype('float32'), np.float32([[K, 0, -(bx[0] - x0) * K + (K - 1) / 2], [0, K, -(bx[2] - y0) * K + (K - 1) / 2]]), (im.shape[1], im.shape[0]), flags=cv2.INTER_LINEAR); mk = (gb(mk, K * .8) > .5).astype('uint8'); c_, _ = cv2.findContours(mk, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); mk = cv2.drawContours(np.zeros_like(mk), c_, -1, 1, -1); big = cv2.dilate(mk, el(int(3.2 * K) | 1)); big[:, :int(3 * K)] = 0; al = gb(big.astype('float32') * 255, K * .35).clip(0, 255)
    # 前の束に切られた側: 束の線がふちに残ると、耳の前に縦の線が見える。肌の色に置きかえて、束の下まで広げる
    Wd = im.shape[1]; one = [np.flatnonzero(v) for v in mk]; flat = [len(v) > 0 and v[0] < .22 * Wd + 11 * K and v[-1] - v[0] + 1 == len(v) for v in one]; flat = cv2.morphologyEx(np.array(flat, 'uint8')[None], cv2.MORPH_CLOSE, np.ones((1, 20 * K + 1), 'uint8'), borderValue=0)[0] > 0; g = np.flatnonzero(flat)   # 途中の行に束のすき間の肌が写っていても、ひと続きに埋める
    if len(g) > .3 * len(mk):
        r0 = g[0]; al[:r0, :int(.2 * Wd) + 11 * K] = 0; im = im.astype('float32'); xs_ = np.array([float(one[r][0]) if len(one[r]) and one[r][-1] - one[r][0] + 1 == len(one[r]) else np.nan for r in g]); xs_ = smooth1(np.interp(np.arange(len(g)), np.flatnonzero(np.isfinite(xs_)), xs_[np.isfinite(xs_)]), 2 * K); src = np.stack([im[r, int(x) + 3 * K:int(x) + 5 * K].mean(0) for r, x in zip(g, xs_)]); src = np.where((src @ LUM > .8 * (sk @ LUM))[:, None], src, np.median(src, 0)); src = cv2.GaussianBlur(src[:, None].astype('float32'), (0, 0), sigmaX=.1, sigmaY=2. * K, borderType=cv2.BORDER_REPLICATE)[:, 0]
        for r, x, c_ in zip(g, xs_, src): t_ = np.clip((np.arange(Wd) - x - 1.8 * K) / (1.5 * K), 0, 1)[:, None]; f_ = np.clip(np.arange(Wd) / max(x + 1.8 * K, 1), 0, 1)[:, None]; im[r] = (sk * (1 - f_) + c_ * f_) * (1 - t_) + im[r] * t_; al[r, :int(x) + 3 * K] = 255
        # 耳の前に残った短い線（髪の先など）は、となりの肌でうめる
        lum = gb(im, 1.) @ LUM; n_, l_, st, _ = cv2.connectedComponentsWithStats(((lum < .86 * (sk @ LUM)) & (al > 127)).astype('uint8')); bad = np.isin(l_, [k for k in range(1, n_) if st[k, 4] < 22 * K * K and st[k, 0] + st[k, 2] < .45 * Wd]); im = np.where((cv2.dilate(bad.astype('uint8'), el(int(3 * K) | 1)) > 0)[..., None], pushpull(im.astype('float32'), (cv2.dilate(bad.astype('uint8'), el(int(3 * K) | 1)) == 0) & (al > 127)), im)
        # 耳たぶより前の下の角: 四角いままだと、正面から見て平らに切れた耳たぶに見える。耳たぶの線の始まりへ向かって丸く落とす
        rb = g[-1]; k = np.flatnonzero((lum[rb + 1:rb + 5 * K] < .72 * (sk @ LUM)).any(0)); k = k[k > xs_[-1] + 5 * K]; xn = float(k[0]) if len(k) else xs_[-1] + 10 * K; al[rb + 1:, :int(xn)] = 0; X_, Y_ = np.meshgrid(np.arange(Wd), np.arange(len(al))); lim = rb - .42 * len(g) * np.clip((xn - X_) / xn, 0, 1) ** 1.4; al = np.where(X_ < xn, al * np.clip(lim - Y_ + .5, 0, 1), al)
        im = im.clip(0, 255).astype('uint8')
    np.savez_compressed(out, im=np.dstack([im, al.astype('uint8')]), box=np.array(bx, float), a=q, root=root, tip=tip, side=sg, s=s, notch=cfg.get('notch', notch), lean=np.array(lean, float)); cv2.imwrite(W + '/ear.jpg', np.hstack([im, np.where(al[..., None] > 127, im, (255, 0, 255)).astype('uint8')]))

def parts(h, shift=0.):
    """板2枚（右は左の鏡写し）と、ほおから板の付け根までの肌の面。座標は正面の絵の画素"""
    f = h.W + '/ear.npz'
    if not os.path.exists(f): return []
    d = np.load(f); s = float(d['s']); im, (x0, x1, y0, y1), a, R, P = d['im'], d['box'], float(d['a']), d['root'], d['tip']; D = P - R; nu, nv = 15, 23; U, Y = np.meshgrid(np.linspace(x0, x1, nu), np.linspace(y0, y1, nv)); c = np.array([np.cos(a), np.sin(a)]); q = (U - R @ c) / (D @ c); n = np.array([D[1], -D[0]]) / np.hypot(*D); qc = np.clip(q, 0, 1); ym = y0 + .5 * (y1 - y0); b = (3.2 * qc ** 2 - 2.6 * np.sin(np.pi * qc) * np.exp(-((Y - ym) / 30.) ** 2)) * h.u; X = R[0] + D[0] * q + n[0] * b; Z = R[1] + D[1] * q + n[1] * b; dx = np.interp(Y, *d['lean'].T); X = X + dx; Z = Z - dx / np.tan(a); uv = np.c_[((U - x0) / (x1 - x0)).ravel(), ((Y - y0) / (y1 - y0)).ravel()]; i = (np.arange(nv - 1)[:, None] * nu + np.arange(nu - 1)).ravel(); T = np.concatenate([np.stack([i, i + 1, i + nu], 1), np.stack([i + 1, i + nu + 1, i + nu], 1)])
    return [dict(name='ear' + e, V=np.c_[sg * (X.ravel() - shift), Y.ravel(), Z.ravel()] * s, T=T if sg > 0 else T[:, ::-1], UV=uv, tex=im, two=True, cut=True, morph={}) for e, sg in (('L', 1), ('R', -1))]
if __name__ == '__main__': main(sys.argv[1])
