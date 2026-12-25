"""髪の抜き型と色。一周の絵（向きごとの真正面のすじをつないだ絵）と、正面の絵の前髪から作る。hair.py から呼ばれる
決まり: ①ふちはなめらかに（ぎざぎざは切り絵に見える）②細い毛先は、太い束から下へのびる物だけ残す（耳・あごの線は、横向きか、束から下へのびないので落ちる）③前髪とまゆが重なる所は、上と下の束の形を、束の傾きにそってつなぐ ④毛先が首や服で切れる束は、とがった先までのばす ⑤束のふちの暗い線は、元の絵の画素を残す"""
from common import *
from scipy import ndimage

def wrap(A, p): return np.concatenate([A[:, -p:], A, A[:, :p]], 1)
def wblur(A, s, p=64): return gb(wrap(A.astype('float32'), p), s)[:, p:-p]
def wmorph(m, op, n, p=64): return cv2.morphologyEx(wrap(m.astype('uint8'), p).copy(), op, el(n))[:, p:-p] > 0
def sdf(m): m = m.astype('uint8'); return cv2.distanceTransform(m, 2, 5) - cv2.distanceTransform(1 - m, 2, 5)

def across(m, z, K, lim=1.4, bend=.8):
    """帯 z（まゆ）の中を、束の傾きにそって上下の髪の形からつなぐ。傾きは、上と下がいちばんよく合う値を選ぶ（lim = 傾きの上限、bend = 帯の左右での傾きの違いの上限。束は扇のように開くので、1つの傾きでは切れこみが残る）"""
    n, l, st, _ = cv2.connectedComponentsWithStats(z.astype('uint8')); S = np.clip(sdf(m & ~z), -14 * K, 14 * K); o = m.copy(); h, w = m.shape
    for c in range(1, n):
        if st[c, 4] < 60 * K * K: continue
        ys, xs = np.nonzero(l == c); b = l == c; t = (xs - xs.mean()) / max(xs.max() - xs.min(), 1) * 2
        def go(k, s0, s1):
            r = []; sl = s0 + s1 * t[k]
            for d in (-1, 1):
                x = xs[k].astype(float); y = ys[k].copy(); q = np.zeros(len(y)); on = np.ones(len(y), bool)
                for _ in range(int(60 * K)):
                    i = np.flatnonzero(on)
                    if not len(i): break
                    y[i] = np.clip(y[i] + d, 0, h - 1); x[i] = np.clip(x[i] + d * sl[i], 0, w - 1); q[i] += 1; on[i] = b[y[i], np.rint(x[i]).astype(int)]
                r += [S[y, np.rint(x).astype(int)], q]
            return r
        k = np.arange(0, len(xs), 7); best = min((float((np.sign(a) != np.sign(q)).mean() + .004 * abs(s0) + .01 * abs(s1)), s0, s1) for s0 in np.arange(-lim, lim + .01, .1) for s1 in (np.linspace(-bend, bend, 9) if bend else [0.]) for a, _, q, _ in [go(k, s0, s1)]); a, na, q, nq = go(np.arange(len(xs)), *best[1:]); o[ys, xs] = (a * nq + q * na) / np.maximum(na + nq, 1) > 0; print('  hair behind brow or lash: slope', round(float(best[1]), 1), 'fan', round(float(best[2]), 1), 'mismatch', round(best[0], 3))
    return o

def below(m, z):
    """帯 z（まつげ）の中は、すぐ下にも髪が続いている列だけを髪にする（顔の横の束は下まで続き、まつげは続かない）"""
    n = m.copy(); h = len(m)
    for x in np.flatnonzero(z.any(0)):
        i = np.flatnonzero(z[:, x]); n[i[0]:i[-1] + 1, x] &= m[i[-1] + 2:min(i[-1] + 22, h), max(x - 18, 0):x + 19].mean(0).max() > .7
    return n

def browzone(C, h, w, K=1, grow=9, tail=46):
    """正面の絵（K 倍）の中で、まゆが描かれている所。まゆの外はしは前髪にかくれ、読んだ形より先まで線が続くことが多いので、尾の向きに少し先までのばす"""
    u = C['unit']; z = sum(polymask(np.array(C['brow'][e]), h, w) for e in 'LR') > .02; z = cv2.dilate(cv2.resize(z.astype('uint8'), (w * K, h * K), interpolation=cv2.INTER_NEAREST), el(int(grow * u * K) | 1)) > 0; z = z.astype('uint8')
    for e, sg in (('L', 1), ('R', -1)):
        P = np.array(C['brow'][e], float); o = P[(P[:, 0] * sg).argmax()]; q = P[np.abs((o[0] - P[:, 0]) * sg - 36 * u) < 10 * u]; g = float(np.clip((o[1] - (q[:, 1].min() + q[:, 1].max()) / 2) / (36 * u), .12, .55)) if len(q) else .3; p = lambda d: tuple(int(round(v * K)) for v in (o[0] + sg * d * u, o[1] + (g * d - 4) * u)); cv2.line(z, p(-12), p(tail), 1, int(24 * u * K))
    return z > 0

def unbrow(A, L, C):
    """前髪に透けて描かれたまゆを、髪の絵から消す。まゆは肌にも描いてある。髪は肌より手前にあるので、両方に残すと、ななめから見た時や、まゆが動く表情で、まゆが2本に見える。束の流れる向きを読み、すぐ上と下の髪の色を、その向きにそってつなぐ"""
    h, w = A.shape[:2]; u = C['unit']; hair = L['hair'] > .5; z = browzone(C, h, w, 1, 13, 36) & (cv2.dilate(hair.astype('uint8'), el(5)) > 0); ok = hair & ~z; G = gb(A, 1.2) @ LUM; gx, gy = cv2.Sobel(G, cv2.CV_32F, 1, 0), cv2.Sobel(G, cv2.CV_32F, 0, 1); far = cv2.dilate(z.astype('uint8'), el(int(90 * u) | 1)) > 0; k = ok & far & (cv2.erode((~z).astype('uint8'), el(5)) > 0)
    J = pushpull(np.dstack([gx * gx, gx * gy, gy * gy]), k, (6, 12, 24, 48)); t = .5 * np.arctan2(2 * J[..., 1], J[..., 0] - J[..., 2]) + np.pi / 2; d = np.stack([np.cos(t), np.sin(t)], -1); d *= np.sign(d[..., 1:] + 1e-9)   # 束の流れる向き（下向き）
    y0, x0 = np.nonzero(z); S = []
    if not len(x0): print('brow does not touch the hair, nothing to take out'); return A   # 額の出る短い髪
    for sg in (-1, 1):
        x, y = x0.astype(float), y0.astype(float); n = np.zeros(len(x)); on = np.ones(len(x), bool); hit = np.zeros(len(x), bool)
        for _ in range(int(110 * u)):
            i = np.flatnonzero(on)
            if not len(i): break
            r, c = np.clip(np.rint(y[i]).astype(int), 0, h - 1), np.clip(np.rint(x[i]).astype(int), 0, w - 1); out = ~z[r, c]; hit[i[out]] = hair[r[out], c[out]]; on[i[out]] = False; i, r, c = i[~out], r[~out], c[~out]; v = d[r, c]; x[i] += sg * v[:, 0]; y[i] += sg * v[:, 1]; n[i] += 1
        c = cv2.remap(A.astype('float32'), np.pad(x + sg * 1.5 * d[y0, x0, 0], (0, -len(x) % 512)).reshape(-1, 512).astype('float32'), np.pad(y + sg * 1.5 * d[y0, x0, 1], (0, -len(x) % 512)).reshape(-1, 512).astype('float32'), cv2.INTER_LINEAR).reshape(-1, 3)[:len(x)]; S.append((c, n + 1, hit & ~on))
    (a, na, ka), (b, nb, kb) = S; wa, wb = ka / na, kb / nb; f = pushpull(A, ok, (2, 4, 8, 16, 32))[y0, x0]; c = np.where((wa + wb > 0)[:, None], (a * wa[:, None] + b * wb[:, None]) / np.maximum(wa + wb, 1e-6)[:, None], f); m = int(40 * u); fine = np.roll((A - gb(A, 1.6)) * ok[..., None], m, 0).clip(-9, 9); o = A.astype('float32').copy(); o[y0, x0] = c + fine[y0, x0] * .8; q = gb(z.astype('float32'), 1.2)[..., None]; q = np.maximum(q, z[..., None] * q); print('brow taken out of the hair picture:', len(x0), 'pixels, followed along the strands', round(float((wa + wb > 0).mean()), 2)); return A * (1 - q) + o * q

def front(L, C, K=2):
    """前髪の抜き型（正面の絵の K 倍、0〜1、なめらか）"""
    m = L['hair'].astype('float32'); h, w = m.shape; b = gb(cv2.resize(m, (w * K, h * K), interpolation=cv2.INTER_LINEAR), .9 * K) > .5
    return gb(across(b, browzone(C, h, w, K), K).astype('float32'), .8 * K)   # まゆの所を残すと、すき間を横切る黒い棒になる。まつげは paint.py がもう髪から外してある。ここで太く外すと、まつげと前髪がふれている絵で、前髪が横に切れる

def strands(dark, k, zone=None):
    """暗い所から髪だけを残す: 太い束と、そこから下へのびる細い毛先。耳・あごの線を落とす"""
    thick = wmorph(dark, cv2.MORPH_OPEN, k); thin = dark & ~wmorph(thick, cv2.MORPH_DILATE, 3); near = wmorph(thick, cv2.MORPH_DILATE, 7); n, l, st, ce = cv2.connectedComponentsWithStats(thin.astype('uint8')); keep = np.zeros(n, bool)
    for c in range(1, n):
        x, y, w, h, A = st[c]
        if A < 40 or h < 1.6 * k: continue
        s = np.s_[y:y + h, x:x + w]; m = l[s] == c; t = m & near[s]
        if not t.any(): continue
        yy, xx = np.nonzero(m); cv = np.cov(xx, yy); e, v = np.linalg.eigh(cv); d = v[:, 1]; steep = abs(d[1]) > abs(d[0]) * 1.1; down = np.nonzero(t)[0].mean() < .45 * h; free = ~near[s][int(.8 * h):][m[int(.8 * h):]].any() if h > 5 else False
        keep[c] = steep and down and free and (zone is None or not zone[s][m].mean() > .3)
    return thick | keep[l], keep[l]

def reach(m, r0, r1, end, K):
    """r0 で切れる束を、流れのまま end までの間でとがらせる"""
    H, W = m.shape; p = W // 2; M = wrap(m.astype('uint8'), p).copy(); M0 = M.copy(); M[r0:] = 0; e = np.flatnonzero(np.diff(np.r_[0, M0[r0], 0]))
    for a, b in zip(e[::2], e[1::2]):
        w = b - a
        if b < p - 60 or a > p + W + 60 or w < 4: continue
        q = np.arange(max(0, a - 90), min(M.shape[1], b + 90)); run = M0[r1, q]
        if not run.any(): continue
        c = (a + b) // 2; i = int(np.argmin(np.where(run > 0, np.abs(q - c), 9999))); lo = hi = i
        while lo > 0 and run[lo - 1]: lo -= 1
        while hi < len(q) - 1 and run[hi + 1]: hi += 1
        if w < .5 * (hi - lo + 1): M[r0:, max(0, a - 60):b + 60] |= M0[r0:, max(0, a - 60):b + 60]; continue   # もう細くなっている束は、自分の先が見えている
        sl = np.clip((a - q[lo]) / (r0 - r1), -1.3, 1.3) if a - q[lo] < 80 else .3; sr = np.clip((b - q[hi]) / (r0 - r1), -1.3, 1.3) if q[hi] - b < 80 else -.3; ln = min(end - r0, w * .7 + 1.2 * K); t = np.linspace(0, 1, 30); cc = (a + b) / 2 + (sl + sr) / 2 * ln * t * (1 - .25 * t); hw = w / 2 * (1 - t ** 2.2); P = np.r_[np.c_[cc - hw, r0 - 1 + ln * t], np.c_[cc + hw, r0 - 1 + ln * t][::-1]]; cv2.fillPoly(M, [np.round(P * 8).astype(int)], 1, cv2.LINE_8, 3)
    return M[:, p:-p] > 0

def clothtop(dark, K):
    """髪と同じくらい暗い服の、上のふちの行（列ごと。なければ絵の下のはし）。束と束のすき間の列では、下からたどると肌やえりに当たるので、そこが服のふち。束の下の列は髪までつながって上へ行きすぎるので、まわりのすき間の値を使う"""
    H, W = dark.shape; y = H - np.argmax(~dark[::-1], 0); y[dark.all(0)] = 0; none = y > H - 4; p = W // 4
    if none.mean() > .8: return np.full(W, H)
    q = np.r_[y[-p:], y, y[:p]].astype(float); f = ndimage.maximum_filter1d(q, int(8 * K) | 1); f = ndimage.median_filter(f, int(24 * K) | 1); f = ndimage.gaussian_filter1d(f, 3. * K); return np.where(f[p:-p] > H - 4, H, f[p:-p] - .3 * K)

def tips(m, hair, r0, top, r1, K):
    """毛先: r0 の行から下へ、束を1本ずつ、左右のふちを追ってたどる。束は下へ行くほど細くなるだけなので、ふちが急に外へ広がる所は、えりや首の線がくっついた物として切る。暗い服（ふち top）に重なった先は、それまでの向きで細くして閉じる"""
    H, W = m.shape; p = 200; pad = lambda q: np.concatenate([q[:, -p:], q, q[:, :p]], 1); h = pad(hair[:min(r1, H)] | ((np.arange(min(r1, H)) < r0)[:, None] & m[:min(r1, H)])); tp = np.r_[top[-p:], top, top[:p]]; o = np.zeros((len(h) + 1, h.shape[1]), 'uint8'); bk = 12
    def runs(q): e = np.flatnonzero(np.diff(np.r_[0, q.astype('int8'), 0])); return list(zip(e[::2].astype(float), e[1::2].astype(float)))
    def slope(x, k, prev): d = [x - q[k] for q in prev if abs(x - q[k]) < 2.6 * bk]; return min(d, key=abs) / bk if d else 0.
    pv = runs(h[r0 - bk]); S = [dict(a=a, b=b, sa=slope(a, 0, pv), sb=slope(b, 1, pv), t=None) for a, b in runs(h[r0])]
    for y in range(r0, len(h)):
        N = []
        for s in S:
            c = int(np.clip((s['a'] + s['b']) / 2, 0, h.shape[1] - 1))
            if s['t'] is None and y >= tp[c]: s['t'] = y; s['w'] = s['b'] - s['a']; s['v'] = np.clip((s['sa'] + s['sb']) / 2, -1.5, 1.5); s['c'] = (s['a'] + s['b']) / 2; s['L'] = min(max(.55 * s['w'], 1.) + .6 * K, max(r1 - y, 1) + .5 * K)
            if s['t'] is not None:
                t = (y - s['t']) / s['L']; hw = s['w'] / 2 * (1 - t ** 1.7) if t < 1 else 0; cc = s['c'] + s['v'] * (y - s['t'])
                if hw > .4: o[y, int(round(max(cc - hw, 0))):int(round(cc + hw))] = 1; N.append(s)
                continue
            x0 = int(max(s['a'] - 4, 0)); q = h[y, x0:int(s['b'] + 5)]
            for i, (a, b) in enumerate(R := runs(q)):
                a += x0; b += x0; na = max(a, s['a'] + s['sa'] - .35) if i == 0 else a; nb = min(b, s['b'] + s['sb'] + .35) if i == len(R) - 1 else b
                if nb - na < 1.5: continue
                o[y, int(round(na)):int(round(nb))] = 1; f = lambda old, d, k: .75 * old + .25 * np.clip(d, -3.5, 3.5) if k else 0.
                N.append(dict(a=na, b=nb, sa=s['sa'] if na > a else f(s['sa'], na - s['a'], i == 0), sb=s['sb'] if nb < b else f(s['sb'], nb - s['b'], i == len(R) - 1), t=None))
        S = N
    n = m.copy(); n[r0:] = False; n[r0:len(h)] = o[r0:len(h), p:-p] > 0; return n

def stray(C, zone, K):
    """1本だけ浮いた明るい毛（細くて長い）を、まわりの髪の色で消す"""
    L = gb(C, .7) @ LUM; q = (L - cv2.medianBlur(L.clip(0, 255).astype('uint8'), int(2.6 * K) | 1).astype('float32') > 12) & zone; n, l, st, _ = cv2.connectedComponentsWithStats(q.astype('uint8')); k = (st[:, 3] > 7 * K) & (st[:, 4] / np.maximum(st[:, 3], 1) < 1.5 * K); k[0] = False; f = cv2.dilate(k[l].astype('uint8'), el(int(.7 * K) | 1)) > 0
    return np.where(f[..., None], pushpull(C, ~f, (2, 4, 8, 16)), C)
