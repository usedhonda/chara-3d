"""正面の絵を、動く顔の部品に分ける。使い方: paint.py 作業フォルダー
できる物: skin.png（髪・まつ毛・鼻の線を消し、かくれた肌とまゆを足した素顔）、layers.npz（白目・iris・まつ毛・鼻の線の絵と範囲、正面の髪の抜き型）、paint.jpg（確かめの絵）"""
import sys; from common import *

def hairfront(A, C, M, cfg):
    """正面の絵の髪（0/1）。hair colorは、おでこの上の髪から取る"""
    f = gb(A, .8); L = f @ LUM; rb = f[..., 2] - f[..., 0]; h, w = L.shape; u = C['unit']; fx = C['fx']; ey = (C['eye']['L']['iris'][1] + C['eye']['R']['iris'][1]) / 2
    s = f[int(ey - 330 * u):int(ey - 250 * u), int(fx - 150 * u):int(fx + 150 * u)].reshape(-1, 3)
    if 'hair_at' in cfg: x0, y0, x1, y1 = map(int, cfg['hair_at']); s = f[y0:y1, x0:x1].reshape(-1, 3)   # 額の広い髪型や短い髪では、上の決まった場所が肌に当たる
    ls = s @ LUM; hc = np.median(s[ls < np.percentile(ls, 70)], 0); sk = np.median(f[int(ey + 95 * u):int(ey + 105 * u), int(fx - 120 * u):int(fx + 120 * u)].reshape(-1, 3), 0)
    # hair colorとskin colorの、どちらに近いか（明るさと赤みで）
    v = np.stack([L, rb * 1.4], -1); a = np.array([hc @ LUM, (hc[2] - hc[0]) * 1.4]); b = np.array([sk @ LUM, (sk[2] - sk[0]) * 1.4]); t = ((v - a) @ (b - a)) / ((b - a) @ (b - a)); m = t < cfg.get('hair_t', .55)
    not_ = np.zeros((h, w), 'uint8')
    for e in 'LR':
        E = C['eye'][e]; d = sdist(E['ring'], 0, 0, w, h); g, top = map(np.array, E['lashtop']); z = np.zeros((h, w), bool); yy = np.arange(h)[:, None]; x = np.arange(w); z = (d < 34 * u) & (yy > np.interp(x, g, top)[None] - 3) & (x[None] > g[0] - 3) & (x[None] < g[-1] + 3) | (d < 26 * u) & (yy > E['corner'][1]); not_ |= z.astype('uint8')
    m &= not_ == 0; br = C['brow'][C['brow']['seen']]; bp = polymask(np.array(br), h, w) > .1; bp = cv2.dilate(bp.astype('uint8'), el(5)) > 0; g0, g1 = C['brow']['good']; bx = np.array(br)[:, 0]; s_ = 1 if C['brow']['seen'] == 'L' else -1; lim = (bx.min() if s_ > 0 else bx.max()) + s_ * np.ptp(bx) * g1; xx = np.arange(w)[None]; m &= ~(bp & ((xx - lim) * s_ < 0))
    J = np.array(C['jaw']); poly = np.r_[J, [[J[-1, 0], 0], [J[0, 0], 0]]]; center = polymask(np.r_[J, [[J[-1, 0], C['lip']['y'][0] - 60 * u], [J[0, 0], C['lip']['y'][0] - 60 * u]]], h, w) > .5; m &= ~cv2.dilate(center.astype('uint8'), el(int(13 * u))).astype(bool)
    # まゆの上: 縦に長くつながる所だけを、髪の束とみなす（横長に残ったまゆを除く）
    br2 = sum(polymask(np.array(C['brow'][e]), h, w) for e in 'LR') > .02; br2 = cv2.dilate(br2.astype('uint8'), el(int(9 * u) | 1)) > 0; n = int(58 * u) | 1; op = np.zeros((h, w), 'uint8')
    for an in range(-55, 56, 5): k = np.zeros((n, n), 'uint8'); c, s_ = np.sin(np.radians(an)) * n / 2, np.cos(np.radians(an)) * n / 2; cv2.line(k, (int(n / 2 - c), int(n / 2 - s_)), (int(n / 2 + c), int(n / 2 + s_)), 1, 2); op |= cv2.morphologyEx(m.astype('uint8'), cv2.MORPH_OPEN, k)
    m &= ~br2 | (op > 0)
    if cfg.get('face_lines'):   # しわ・ほうれい線・鼻の線は、髪と同じ色でも細い。顔の中の細い暗い所は髪にしない
        inside = polymask(np.r_[J, [[J[-1, 0], ey - 70 * u], [J[0, 0], ey - 70 * u]]], h, w) > .5; m &= ~inside | (cv2.morphologyEx(m.astype('uint8'), cv2.MORPH_OPEN, el(int(cfg.get('line_w', 20) * u) | 1)) > 0)
    for P in cfg.get('not_hair', []): m &= polymask(P, h, w) < .5
    n, l, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(m.astype('uint8'), cv2.MORPH_CLOSE, el(3))); keep = st[:, 4] > 2500 * u * u; keep[0] = False; o = keep[l] & m
    # 髪の中の明るいつや: 背景でも、顔につながる肌でもなく、目より上だけにある明るい所は、髪に入れる
    bg = np.median(np.r_[A[:20, :20].reshape(-1, 3), A[:20, -20:].reshape(-1, 3)], 0); q = np.abs(f - bg).max(-1) < 16; n, l = cv2.connectedComponents(q.astype('uint8')); out = np.isin(l, np.unique(np.r_[l[0], l[:int(ey), 0], l[:int(ey), -1]])) & q
    n, l, st, _ = cv2.connectedComponentsWithStats((~o & ~cv2.dilate(out.astype('uint8'), el(5)).astype(bool)).astype('uint8'), connectivity=4); g = st[:, 1] + st[:, 3] < ey - 40 * u; g[0] = False
    for i in np.flatnonzero(g): g[i] = np.median(rb[l == i]) < .62 * (sk[2] - sk[0])   # 髪の束のすき間に見える、ひたいの肌は残す
    o |= g[l]
    for P in cfg.get('hair', []): o |= polymask(P, h, w) > .5
    return o, hc, sk

def main(W):
    H = load(W); cfg = H.get('paint', {}); C = curves(W); M = H['marks']; A = cv2.imread(W + '/art.png').astype('float32'); h, w = A.shape[:2]; u = C['unit']; L = A @ LUM; yy, xx = np.mgrid[:h, :w].astype('float32'); hair, hc, sk = hairfront(A, C, M, cfg); print('hair color', hc.round(), 'skin color', sk.round())
    J = np.array(C['jaw']); fx = C['fx']; top = J[:, 1].min(); face = polymask(np.r_[J, [[J[-1, 0] + 60 * u, top - 160 * u], [J[-1, 0] + 60 * u, 200 * u], [J[0, 0] - 60 * u, 200 * u], [J[0, 0] - 60 * u, top - 160 * u]]], h, w) > .5
    jd = np.full((h, w), 99., 'float32'); jl = np.zeros((h, w), 'uint8'); cv2.polylines(jl, [np.rint(J).astype(int)], False, 1, 1); jd = cv2.distanceTransform(1 - jl, cv2.DIST_L2, 5)
    skinlike = (A[..., 2] > sk[2] - 60) & (A[..., 2] - A[..., 0] > .45 * (sk[2] - sk[0])); nearhair = cv2.dilate(hair.astype('uint8'), el(int(11 * u) | 1)) > 0
    # 顔のつながり: 鼻のまわりから広がる肌
    reg = face & ~hair & (jd > 10 * u); n, l, _, _ = cv2.connectedComponentsWithStats((reg & skinlike).astype('uint8')); fc = l == l[int(M['nose_y'] + 30 * u), int(fx + 40 * u)]; fc = cv2.morphologyEx(fc.astype('uint8'), cv2.MORPH_CLOSE, el(int(25 * u) | 1)) > 0; ok = reg & ~nearhair & fc
    # 髪のそばに描かれた細い影の線は、髪を消すと浮いて見えるので使わない（目のまわりと口は残す）
    bh = cv2.morphologyEx(gb(L, 1), cv2.MORPH_BLACKHAT, el(int(15 * u) | 1)) > 5; near = cv2.dilate(hair.astype('uint8'), el(int(70 * u) | 1)) > 0; nearw = cv2.dilate(hair.astype('uint8'), el(int(220 * u) | 1)) > 0; eyez = np.zeros((h, w), bool)
    for e in 'LR': ring = np.array(C['eye'][e]['ring']); d = sdist(ring, 0, 0, w, h); cxm = ring[:, 0].mean(); hw = np.ptp(ring[:, 0]) / 2; eyez |= (d < 34 * u) & (np.abs(xx - cxm) < hw * 1.02)
    side = np.abs(xx - (M['mouthL'][0] + M['mouthR'][0]) / 2) > abs(M['mouthL'][0] - M['mouthR'][0]) / 2 + 45 * u; ln = bh & ~eyez & (near & (yy < M['nose_y'] + 20 * u) | nearw & side & (yy > M['nose_y'] + 20 * u)); lines = bool(cfg.get('face_lines')); ln &= not lines; ok &= ~(cv2.dilate(ln.astype('uint8'), el(int(7 * u) | 1)) > 0)
    clean = ok & skinlike; lay = {}
    # まつ毛・白目・iris
    for e in 'LR':
        E = C['eye'][e]; ring = np.array(E['ring']); s = 1 if e == 'L' else -1; nx, ny, ox, oy = E['corner']; wd = abs(ox - nx); x0, x1 = int(min(nx, ox) - .34 * wd), int(max(nx, ox) + .34 * wd); y0, y1 = int(ring[:, 1].min() - .36 * wd), int(ring[:, 1].max() + .16 * wd); I = A[y0:y1, x0:x1]; d = sdist(ring, x0, y0, x1 - x0, y1 - y0); gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1)); q = (gx - nx) * s / wd; P = ring[np.argsort(ring[:, 0])]; cen = np.interp(gx, [ring[:, 0].min(), ring[:, 0].max()], [ring[ring[:, 0].argmin(), 1], ring[ring[:, 0].argmax(), 1]])
        g, tp = map(np.array, E['lashtop']); al = np.clip((sk[2] - 40 - I[..., 2]) / 80, 0, 1); zone = (d > -1.2) & (gy > np.interp(gx, g, tp) - 5) & (gx > g[0] - 4) & (gx < g[-1] + 4) & (gy < cen + (.10 + .34 * SM((q - .74) / .12)) * wd); al = al * zone; n, l, st, _ = cv2.connectedComponentsWithStats((al > .25).astype('uint8')); k = l == 1 + np.argmax(st[1:, 4]); al *= cv2.dilate(k.astype('uint8'), np.ones((5, 5), 'uint8')) > 0
        ref = cv2.medianBlur(I.clip(0, 255).astype('uint8'), int(31 * u) | 1).astype('float32'); lw = np.clip((np.minimum(ref[..., 2], sk[2]) - I[..., 2] - 26) / 50, 0, 1) * (d > -1.6) * (d < 17 * u) * (gy > cen + .10 * wd) * (gx > ring[:, 0].min() + 6 * u) * (gx < ring[:, 0].max() - 2 * u) * (I[..., 2] - I[..., 0] > 20); n, l, st, _ = cv2.connectedComponentsWithStats((lw > .3).astype('uint8')); lw *= np.isin(l, [i for i in range(1, n) if st[i, 4] > 9 * u * u]); al = np.maximum(al, lw)   # 下まぶたの線と短いまつ毛も、描かれたまま残す
        core = (al > .9) | (lw > .5); col = pushpull(I, core, (1.5, 3, 6, 12, 24)); K = 4; big = lambda a: cv2.resize(a.astype('float32'), None, fx=K, fy=K, interpolation=cv2.INTER_CUBIC); lay['lash' + e] = np.dstack([big(np.where(core[..., None], I, col)), big(al) * 255]).clip(0, 255).astype('uint8'); lay['lashbox' + e] = np.array([x0, x1, y0, y1])
        er = cv2.dilate((al > .04).astype('uint8'), el(5)) > 0; inn = d < 2.; clean[y0:y1, x0:x1] &= ~(er | inn)
        ex, ey, rx, ry = E['iris']; X0, X1, Y0, Y1 = int(ring[:, 0].min() - 30 * u), int(ring[:, 0].max() + 30 * u), int(ring[:, 1].min() - 34 * u), int(ring[:, 1].max() + 30 * u); Wd, Hd = (X1 - X0) * K, (Y1 - Y0) * K; B = cv2.warpAffine(A, np.float32([[1/K, 0, X0+.5/K-.5], [0, 1/K, Y0+.5/K-.5]]), (Wd, Hd), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP); gx, gy = np.meshgrid(X0 - .5 + (np.arange(Wd) + .5) / K, Y0 - .5 + (np.arange(Hd) + .5) / K); d = sdist(ring, X0, Y0, Wd, Hd, K); lum = B @ LUM; r = np.hypot((gx - ex) / rx, (gy - ey) / ry); edge = (1 - r) * rx
        k = (d < -2) & (edge < -6 * u) & (lum > 150); Wt = pushpull(B, k, (4, 8, 16, 32, 64, 120)); t = SM((-edge - 5 * u) / (3 * u)) * (d < -1.2) * (lum > 150); lay['white' + e] = (B * t[..., None] + Wt * (1 - t[..., None])).clip(0, 255).astype('uint8')
        seen = (d < -1.6) & (edge > .8); rim = np.median(B[(d < -2) & (edge > 1) & (edge < 3)], 0); hi = np.median(B[(d < -2.5) & (edge > 6) & (gy < ey - .2 * ry) & (lum < 100)], 0); base = np.where((edge < 5)[..., None], rim, hi * .8 + rim * .2).astype('float32'); base = gb(base, 5); t = (gb(seen.astype('float32'), 3) * seen)[..., None]; Ir = B * t + base * (1 - t); lay['iris' + e] = np.dstack([Ir, gb(np.clip(edge / .8 + .5, 0, 1), 1) * 255]).clip(0, 255).astype('uint8'); lay['eyebox' + e] = np.array([X0, X1, Y0, Y1])
    # まゆ: 肌から外し、読めた側の画素＋かくれた所を描き足して、反対がわへ鏡写し
    bm = {e: polymask(np.array(C['brow'][e]), h, w) for e in 'LR'}; bz = cv2.dilate(((bm['L'] + bm['R']) > .02).astype('uint8'), el(int(9 * u) | 1)) > 0
    # 鼻の線: 別の薄い板にするため、肌から抜く
    nx = (M['mouthL'][0] + M['mouthR'][0]) / 2; ny = M['nose_y']; Bx = [int(nx - 46 * u), int(nx + 46 * u), int(ny - 62 * u), int(ny + 46 * u)]; s = np.s_[Bx[2]:Bx[3], Bx[0]:Bx[1]]; I = A[s]; ref = pushpull(gb(I, 5), (I[..., 2] > sk[2] - 22)); al = np.clip((ref[..., 2] - I[..., 2] - 14) / 60, 0, 1); n, l, st, _ = cv2.connectedComponentsWithStats((al > .15).astype('uint8')); al *= np.isin(l, [i for i in range(1, n) if st[i, 4] > 12]); lay['nose'] = np.dstack([cv2.resize(I, None, fx=6, fy=6, interpolation=cv2.INTER_CUBIC), cv2.resize(al.astype('float32'), None, fx=6, fy=6, interpolation=cv2.INTER_CUBIC) * 255]).clip(0, 255).astype('uint8'); lay['nosebox'] = np.array(Bx); nm = np.zeros((h, w), bool); nm[s] = cv2.dilate((al > .03).astype('uint8'), el(5)) > 0
    good = clean & ~bz & ~nm; plain = good & (A[..., 2] > sk[2] - 26); nh = (cv2.dilate(hair.astype('uint8'), el(int(38 * u) | 1)) > 0) & (yy < min(M['irisL'][1], M['irisR'][1]) - 60 * u); pl = plain & ~nh; low = pushpull(A, pl if pl.sum() > 400 * u * u else plain);   # 前髪のすぐ横に描かれた影は使わない（かくれた額を埋める時に、赤いにじみが広がる）
    g = A - gb(A, 3); y0, x0 = int(M['nose_y'] + 12 * u), int(fx + 50 * u); t = g[y0:y0 + 64, x0:x0 + 64].clip(-5, 5); tile = np.tile(np.vstack([np.hstack([t, t[:, ::-1]]), np.hstack([t[::-1], t[::-1, ::-1]])]), (h // 128 + 1, w // 128 + 1, 1))[:h, :w]; base = low + tile * .8
    keep = ok & ~bz & ~nm
    for e in 'LR': x0, x1, y0, y1 = lay['lashbox' + e]; k = lay['lash' + e][::4, ::4, 3][:y1 - y0, :x1 - x0]; er = cv2.dilate((k > 8).astype('uint8'), el(5)) > 0; d = sdist(np.array(C['eye'][e]['ring']), x0, y0, x1 - x0, y1 - y0); keep[y0:y1, x0:x1] &= ~(er | (d < 2.))
    a = np.minimum(1, gb(cv2.erode(keep.astype('uint8'), el(3)).astype('float32'), 1.1))[..., None] * keep[..., None]; T = A * a + base * (1 - a)
    q = H.get('nose_shade', 1.)   # 鼻の横に塗られた影やつや。絵のままだと、斜めから見た時に色のかたまりに見える。1=絵のまま、0=消す
    if q < 1:
        d = np.hypot((xx - nx) / (46 * u), (yy - (ny - 8 * u)) / (54 * u)); r = pushpull(gb(T, 2), good & (d > 1)); k = (1 - SM((d - .8) / .4))[..., None]; T = T * (1 - k) + (r + tile * .8 + gb(T - r, 2.5 * u) * q) * k
    # 髪のふちに残った小さな点や短い線をならす（目・口・まゆ・鼻のまわりは触らない）
    med = np.dstack([cv2.medianBlur(T[..., i].clip(0, 255).astype('uint8'), int(41 * u) | 1) for i in range(3)]).astype('float32'); sp = np.abs(gb(T - med, .8)).max(-1) > 7; lipz = polymask(np.array([[M['mouthL'][0] - 30 * u, M['mouthL'][1] - 40 * u], [M['mouthR'][0] + 30 * u, M['mouthR'][1] - 40 * u], [M['mouthR'][0] + 30 * u, M['chin_y']], [M['mouthL'][0] - 30 * u, M['chin_y']]]), h, w) > .5; spz = (cv2.dilate(hair.astype('uint8'), el(int(61 * u) | 1)) > 0) & ~eyez & ~lipz & ((yy < M['nose_y'] + 20 * u) | side); spz &= not lines; sp = gb(cv2.dilate((sp & spz).astype('uint8'), el(int(9 * u) | 1)).astype('float32'), 2.)[..., None].clip(0, 1); T = T * (1 - sp) + (med + tile * .8) * sp
    e = C['brow']['seen']; o = 'R' if e == 'L' else 'L'; m = bm[e]; vis = (m > .6) & ~hair & (cv2.dilate(hair.astype('uint8'), el(5)) == 0) & (L < 150); col = np.median(A[vis], 0); bc = pushpull(A, vis & (cv2.erode((m > .9).astype('uint8'), el(3)) > 0)); bc = np.where(vis[..., None], A, bc + tile * 1.5); ma = gb(m, .8)[..., None]; print('brow color', col.round())
    P = np.array(C['brow'][e]); Q = np.array(C['brow'][o]); dy = float((Q - (P * [-1, 1] + [2 * fx, 0]))[:, 1].mean()); F = np.float32([[-1, 0, 2 * fx], [0, 1, dy]]); layer = np.dstack([bc, ma]); fl = cv2.warpAffine(layer, F, (w, h), flags=cv2.INTER_LINEAR)
    if C['brow'].get('both'):   # 反対がわも、描かれた画素のまま
        m2 = bm[o]; vis2 = (m2 > .6) & ~hair & (L < 150); b2 = pushpull(A, vis2); fl = np.dstack([np.where(vis2[..., None], A, b2), gb(m2, .8)[..., None]])
    for q in (layer, fl): T = T * (1 - q[..., 3:]) + q[..., :3] * q[..., 3:]
    for q in 'LR':   # 目のすぐ上の肌は、目を閉じると大きく引きのばされる。紙のざらつきが縦の縞に見えないように、先にならす
        x0, x1, y0, y1 = lay['lashbox' + q]; d = sdist(np.array(C['eye'][q]['ring']), x0, y0, x1 - x0, y1 - y0); I = T[y0:y1, x0:x1].astype('float32'); c = (cv2.morphologyEx(gb(I, .7) @ LUM, cv2.MORPH_BLACKHAT, el(int(15 * u) | 1)) > 5) & (d > 3 * u); n, l, st, _ = cv2.connectedComponentsWithStats(c.astype('uint8')); c = cv2.dilate(np.isin(l, [i for i in range(1, n) if st[i, 2] > 40 * u]).astype('uint8'), el(5))   # c = 二重の線（長い線だけ残す。まつげの消し残りは消える）
        k = (1 - SM((d - 26 * u) / (10 * u))) * (1 - gb(c.astype('float32'), 1.))
        if lines: r = np.array(C['eye'][q]['ring']); k = k * (np.arange(y0, y1)[:, None] < r[:, 1].mean())   # 目の下のふくらみやしわは残す。引きのばされるのは上だけ
        k = k[..., None]; T[y0:y1, x0:x1] = I * (1 - k) + cv2.GaussianBlur(pushpull(I, c == 0).astype('float32'), (0, 0), sigmaX=16 * u, sigmaY=5 * u) * k
    if cfg.get('keep_art'):   # 線や影の多い顔: 描かれた肌をそのまま使う。目の中とまつ毛、髪の下だけを、まわりの肌で埋める
        jm = polymask(np.r_[J, [[J[-1, 0], 0], [J[0, 0], 0]]], h, w) > .5; bad = cv2.dilate(hair.astype('uint8'), el(int(9 * u) | 1)) > 0; bad |= ~jm
        for q in 'LR':
            x0, x1, y0, y1 = lay['lashbox' + q]; k = lay['lash' + q][::4, ::4, 3][:y1 - y0, :x1 - x0]; d = sdist(np.array(C['eye'][q]['ring']), x0, y0, x1 - x0, y1 - y0); bad[y0:y1, x0:x1] |= (cv2.dilate((k > 40).astype('uint8'), el(5)) > 0) & (d < 9) | (d < 3)
        fill = pushpull(A, ~bad, (1.5, 3, 6, 12, 24, 48, 96)); k = gb((~bad).astype('float32'), 1.2)[..., None] * (~bad)[..., None]; T = A * k + (fill + gb(tile, .8) * .25) * (1 - k); lay['nose'][..., 3] = 0
    cv2.imwrite(W + '/skin.png', T.clip(0, 255).astype('uint8')); np.savez_compressed(W + '/layers.npz', hair=hair, haircol=hc, skincol=sk, **lay)
    v = A.copy(); v[hair] = v[hair] * .4 + np.array([255, 80, 0.]) * .6; x0, x1, y0, y1 = int(fx - 330 * u), int(fx + 330 * u), int(M['irisL'][1] - 330 * u), int(M['chin_y'] + 40 * u); prev = T.copy()
    for e in 'LR':
        for nme, bx in (('white', 'eyebox'), ('iris', 'eyebox'), ('lash', 'lashbox')):
            a0, a1, b0, b1 = lay[bx + e]; I = cv2.resize(lay[nme + e], (a1 - a0, b1 - b0), interpolation=cv2.INTER_AREA).astype('float32'); al = np.clip(.5 - sdist(np.array(C['eye'][e]['ring']), a0, b0, a1 - a0, b1 - b0), 0, 1) if nme != 'lash' else np.ones(I.shape[:2]); al = al * (I[..., 3] / 255 if I.shape[2] > 3 else 1); prev[b0:b1, a0:a1] = prev[b0:b1, a0:a1] * (1 - al[..., None]) + I[..., :3] * al[..., None]
    cv2.imwrite(W + '/paint.jpg', cv2.resize(np.hstack([q[y0:y1, x0:x1] for q in (v, T, prev)]).clip(0, 255).astype('uint8'), None, fx=.9, fy=.9, interpolation=cv2.INTER_AREA), [1, 92])
if __name__ == '__main__': main(sys.argv[1])
