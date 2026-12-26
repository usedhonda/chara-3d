"""体の記入表 body.json を、目印と3枚の絵の輪郭から自動で作る。使い方: draft.py marks.json 出力.json
先に prep.py で3枚（front/side/back.png）をそろえておく。marks.json の書き方は character/05-body.md。絵の座標は 1024×1536 の画素、本人の左 = 正面の絵の右がわ。
記入表の数字: X は体の真ん中から本人の左が＋、y は下が＋、z は奥が＋"""
import sys, os, json, cv2, numpy as np; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
from prep import mask, runs, TOP, GROUND, CX, Z0
from shape import ss
T = json.load(open(HERE + '/data/body.json')); R1 = lambda v: [round(float(x), 1) for x in v]
class Pic:
    # 輪郭は、絵の線の太さの分（2画素）だけ内がわを面とする
    def __init__(s, D, col): s.I = {n: cv2.imread(f'{D}/{n}.png') for n in ('front', 'side', 'back')}; s.m = {n: cv2.erode(mask(i)[0].astype('uint8'), np.ones((3, 3), 'uint8'), iterations=2) > 0 for n, i in s.I.items()}; s.col = col; s.lab = {n: s.label(i) for n, i in s.I.items()}
    def label(s, I): B = cv2.GaussianBlur(I.astype('float32'), (0, 0), 1.); s.names = list(s.col); D = np.stack([np.abs(B - np.array(s.col[k], 'float32')).max(-1) for k in s.names]); L = D.argmin(0); L[D.min(0) > 45] = -1; return L
    def split(s, M, hem):
        """エプロンとズボンが同じ色の時は、色でなく形で分ける: すその線より上はエプロン。後ろは、なぞった開き（apron_open）の内がわだけズボン"""
        a, p = s.names.index('apron'), s.names.index('pants'); Y, X = np.mgrid[:1536, :1024]
        for n in s.lab:
            L = s.lab[n]; d = s.m[n] & (s.I[n].max(2) < 150) & (Y > M['collar_tip'][1] + 40) & (Y < M['pants_hem_y']); up = Y <= hem(X - CX) if n == 'front' else Y <= hem(0) - (0 if n == 'side' else 4)
            if n == 'back': O = np.array(sorted(M['apron_open'], key=lambda v: v[1]), float); up &= ~((Y > O[0, 1]) & (np.abs(X - CX) < np.interp(Y, O[:, 1], np.abs(O[:, 0] - CX))))
            L[d & up] = a; L[d & ~up] = p
    def wide(s, y): return float(np.nanmedian([s.mid(y + d) for d in range(-20, 21, 4)]))   # 白いふち取りの高さだけ内がわで切れるのを、前後の高さで補う
    def runs(s, n, y): return [r for r in runs(s.m[n][int(round(y))]) if r[1] - r[0] > 3]
    def mid(s, y, n='front'):   # 体の真ん中をまたぐ、ひと続きの所の左右の幅の平均
        r = [r for r in s.runs(n, y) if r[0] <= CX <= r[1]]
        if not r: return np.nan
        o = []; k = np.isin(s.lab[n][int(round(y))], [i for i, c in enumerate(s.names) if c in ('shirt', 'skin')])   # そで口や腕が布にくっついて描かれた高さでは、そこで切る
        for sg, e in ((1, r[0][1]), (-1, r[0][0])): x = np.arange(CX + sg * 40, e, sg); c = k[x] & np.roll(k[x], -1) & np.roll(k[x], -2) if len(x) > 4 else np.zeros(1, bool); o.append(abs((x[np.argmax(c)] if c.any() else e) - CX))
        return float(np.mean(o))
    def limb(s, y, inner=8):   # いちばん外の、体から離れた腕や脚 (内, 外)。左右の平均
        r = [r for r in s.runs('front', y) if not r[0] <= CX <= r[1]]; o = []
        if r and r[-1][0] > CX: o.append((r[-1][0] - CX, r[-1][1] - CX))
        if r and r[0][1] < CX: o.append((CX - r[0][1], CX - r[0][0]))
        return np.mean(o, 0) if o else None
    def z(s, y): r = np.flatnonzero(s.m['side'][int(round(y))]); return (r[0] - Z0, r[-1] - Z0) if len(r) else (np.nan, np.nan)
    def half(s, y): r = np.flatnonzero(s.m['front'][int(round(y))]); return (r[-1] - r[0]) / 2
def shoulder(S, x0, x1, ya, yb):
    """肩の線: 正面の輪郭を上から見て最初にぶつかる高さ（左右の平均）。返す: 0.5画素おきの点と、外向きの向き"""
    P = []
    for x in range(int(x0), int(x1)):
        o = [np.flatnonzero(S.m['front'][int(ya):int(yb), int(CX + sg * x)]) for sg in (1, -1)]
        if all(len(v) for v in o): P.append([x, int(ya) + np.mean([v[0] for v in o])])
    P = np.array(P, float); P[:, 1] = smooth(np.maximum.accumulate(P[:, 1]), 1.5); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; t = np.arange(0, d[-1], .5); Q = np.stack([np.interp(t, d, P[:, k]) for k in (0, 1)], 1); D = np.stack([smooth(v, 8) for v in np.gradient(Q, axis=0).T], 1); D /= np.linalg.norm(D, axis=1, keepdims=True); return P, Q, np.stack([D[:, 1], -D[:, 0]], 1)
def cap(sl, Q, N, seam):
    """そでの肩の丸みを、絵の肩の線に合わせる。縫い目より内がわでは、胴の面の下にもぐらせる"""
    sl = [list(v) for v in sl]
    for _ in range(12):
        C = np.array([v[:2] for v in sl], float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; U = np.gradient(C, d, axis=0); U /= np.linalg.norm(U, axis=1, keepdims=True)
        for i in range(min(6, len(sl))):
            n = np.array([U[i, 1], -U[i, 0]]); t = C[i] + sl[i][3] * n; j = int(np.linalg.norm(Q - t, axis=1).argmin())
            if j >= len(Q) - 2: continue
            e = float((t - Q[j]) @ N[j]) + 2.6 * (1 - ss((t[0] - seam + 24) / 10)); sl[i][0] -= n[0] * e * .4; sl[i][1] -= n[1] * e * .4; sl[i][3] = max(sl[i][3] - e * .4, 9.)
    return sl
def smooth(v, k=2.): return cv2.GaussianBlur(np.asarray(v, 'float32')[None], (0, 0), k, borderType=cv2.BORDER_REPLICATE)[0].astype(float)
def fill(y, v): y, v = np.asarray(y, float), np.asarray(v, float); k = np.isfinite(v); return np.interp(y, y[k], v[k])
def fithead(front, art, hm):
    """胸から上の絵の顔が、全身の絵のどこに、どの大きさで入っているか"""
    H = json.load(open(hm)); m = H.get('marks', H); P = np.array([m[k] for k in ('eyeOutL', 'eyeOutR', 'mouthL', 'mouthR')], float); x0, x1 = int(P[:, 0].min()) - 20, int(P[:, 0].max()) + 20; y0, y1 = int(P[:, 1].min()) - 40, int(max(P[:, 1].max() + 40, m['chin_y'] + 10)); F = cv2.cvtColor(front[:420], cv2.COLOR_BGR2GRAY); F4 = cv2.resize(F, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC); A = cv2.cvtColor(art, cv2.COLOR_BGR2GRAY)[y0:y1, x0:x1]; best = (-1,)
    for K in np.r_[np.arange(.14, .42, .01)]:
        t = cv2.resize(A, None, fx=K * 2, fy=K * 2, interpolation=cv2.INTER_AREA); r = cv2.matchTemplate(cv2.resize(F4, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), t, cv2.TM_CCOEFF_NORMED) if t.shape[0] < 800 and t.shape[1] < 2000 else np.zeros((1, 1)); best = max(best, (float(r.max()), K))
    for K in np.arange(best[1] - .012, best[1] + .0121, .001):
        t = cv2.resize(A, None, fx=K * 4, fy=K * 4, interpolation=cv2.INTER_AREA); r = cv2.matchTemplate(F4, t, cv2.TM_CCOEFF_NORMED); _, v, _, (i, j) = cv2.minMaxLoc(r); best = max(best, (v, K, i / 4, j / 4), key=lambda q: (len(q) > 2, q[0]))
    v, K, i, j = best; return dict(K=round(float(K), 4), x=round(i - K * (x0 - 720) - CX, 2), y=round(j - K * y0, 2)), v
def warp(front, art, h, tip, neck):
    """胸の所で、2枚の絵のえりがずれる分（下へ, 横へ）"""
    K = h['K']; B = cv2.warpAffine(art, np.float32([[1 / K, 0, 720 - (CX + h['x']) / K], [0, 1 / K, -h['y'] / K]]), (1024, 420), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE); g = lambda I: cv2.GaussianBlur(cv2.cvtColor(I, cv2.COLOR_BGR2GRAY), (0, 0), 1.2); a, b = g(front[:420]), g(B); o = []
    for sg in (1, -1): x, y = int(CX + sg * tip[0]), int(tip[1]); w, r = 26, 24; t = a[y - w:y + 16, x - w:x + w]; q = cv2.matchTemplate(b[y - w - r:y + 16 + r, x - w - r:x + w + r], t, cv2.TM_CCOEFF_NORMED); _, v, _, (i, j) = cv2.minMaxLoc(q); o.append((sg * (r - i), r - j, v))
    o = np.array(o); return float(o[:, 0].mean()), float(o[:, 1].mean()), float(o[:, 2].min())
def bibshift(front, art, h, C, tip, bib, cx):
    """胸当ての上の線が、2枚の絵で上下にずれる分。えりから胸当てまでの長さは、2枚の絵で同じとは限らない"""
    K = h['K']; B = cv2.warpAffine(art, np.float32([[1 / K, 0, 720 - (CX + h['x']) / K], [0, 1 / K, -h['y'] / K]]), (1024, 440), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE); y0 = int(tip[1]) - 26; o = []
    for X in range(int(10 - cx), int(cx - 9), 3):
        r = []
        for I in (front[:440], B): c = I[y0:int(bib) + 30, CX + X].astype(float); g = np.abs(c - C['apron']).max(1) < 34; w = np.abs(c - C['shirt']).max(1) < 34; r.append(next((i for i in range(8, len(g) - 8) if g[i:i + 8].all() and w[max(i - 16, 0):i].sum() >= 4), None))   # シャツから胸当ての色に変わる高さ。肩ひもの列は外れる
        if None not in r: o.append(r[0] - r[1])
    return (float(np.median(o)), len(o)) if len(o) >= 8 else (None, len(o))
def handparts(H, wr, tp, cuB, fa):
    """手: 決まった手の形を、手首から中指の先までの長さに合わせる"""
    hl = np.linalg.norm(tp - wr); u = (tp - wr) / hl; n = np.array([u[1], -u[0]]); q = lambda x, y, z: [*(wr + hl * (n * x + u * y)), -7 + hl * z]; w = fa[-1][3]; fa[-1][0] = wr[0]; fa[-2][0] = (fa[-2][0] + np.interp(fa[-2][1], [cuB[1], wr[1]], [cuB[0], wr[0]])) / 2; fa[-1][3:] = [H['palm'][1][3] * hl * 1.0, H['palm'][1][4] * hl]; fa[-2][3] = min(fa[-2][3], fa[-1][3] * 1.2); fa[-2][4] = min(fa[-2][4], fa[-1][4] * 1.1); palm = [[*q(*v[:3]), v[3] * hl, v[4] * hl] for v in H['palm']]; fing = {k: [[R1(q(*v)) for v in P], R1(np.array(r) * hl)] for k, (P, r) in H['fingers'].items()}
    return fa, palm, fing
def shoeparts(S, M, ph, leg):
    """靴と足首。横の絵で長さ、正面の絵で幅を読む"""
    li, lo, lf, lb = leg[-1][1:]; ac = (li + lo) / 2; hr = (lo - li) / 2
    sy = range(int(ph) + 12, GROUND - 2, 3); sw = np.array([S.limb(y) for y in sy]); lowm = S.m['side'][int(ph) + 25:GROUND - 1]; cz = np.flatnonzero(lowm.any(0)) - Z0; z0, z1 = cz[0], cz[-1]; wmax = max(b - a for a, b in sw) / 2; xt = float(np.mean(sw[-6:].mean(1))); solT = GROUND - 21; st = []; far = []
    for a, wd, hg in T['shoe']['stations']:
        z = z0 + 3 + (z1 - z0 - 5) * a; c = np.flatnonzero(S.m['side'][:GROUND, int(np.clip(z + Z0, 0, 1023))]); yt = solT + 3 - hg * (solT + 3 - ph + 0)
        cs = c[c > ph - 40]; far += [float(cs[0])] if len(cs) and .02 < a < .2 and cs[0] < yt - 20 else []
        if z < lf - 6 and len(c) and c[-1] - c[0] < GROUND - ph: yt = max(float(c[0]) + 1, yt - 20)   # 奥の足が上に見えていても、手前の靴の高さにする
        st.append([z, wd * (wmax - 3), min(yt, solT + 1)])
    fr = Z0 + lf + 36
    if far:   # すその前は、奥の靴につられて広がるので、すねの高さの値でそろえる
        lf = float(np.interp(ph - 70, [v[0] for v in leg], [v[3] for v in leg]))
        for w_ in leg: w_[3] = max(w_[3], lf) if w_[0] > ph - 70 else w_[3]
    za, zr = ((lf + 6 + lb) / 2, 1.3) if far else (0, 1)   # 奥の足が写っていると、足首の真ん中がずれて測られる
    X = dict(ankle=[[ac, ph - 16, za, hr * .86, hr * 1.03 * zr], [ac, ph + 4, za, hr * .84, hr * zr], [ac, ph + 28, za, hr * .81, hr * .97 * zr], [ac, ph + 44, za - 2, hr * .78, hr * .97]], shoe=dict(turn=R1([ac, xt]), sole=[solT, GROUND - 1], stations=[R1(v) for v in st]), joints=dict(Foot=[ac, ph + 22, 4], Toes=[xt - 1, solT + 1, z0 + .33 * (z1 - z0)], ToeTip=[xt + 1, GROUND - 8, z0 + 2], Heel=[ac, GROUND, z1 - 3]))
    if far: X['far_foot'] = R1([Z0 + z0 - 8, min(min(far) - 45, ph - 50), fr, solT + 2])
    return X
def main(f, out):
    M = json.load(open(f)); base = os.path.dirname(os.path.abspath(f)); D = os.path.join(base, M.get('dir', '.'))
    if M.get('outfit') == 'jacket':
        import jacket; q, say = jacket.draft(M, base, D, out, sys.modules[__name__]); [print(v) for v in say]
        if q is None: return False
        if M.get('fore_twist'): q['fore_twist'] = M['fore_twist']
        dump(q, out); print('Wrote', out); bad = 'NaN' in json.dumps(q); bad and print('FAIL: some values cannot be read from the image'); return not bad and not any(v.startswith('FAIL') for v in say)
    M = json.load(open(f)); base = os.path.dirname(os.path.abspath(f)); D = os.path.join(base, M.get('dir', '.')); p = lambda v: np.array(v, float) - [CX, 0]; I0 = cv2.imread(D + '/front.png'); samp = lambda v: np.median(I0[int(v[1]) - 4:int(v[1]) + 5, int(v[0]) - 4:int(v[0]) + 5].reshape(-1, 3), 0); C = {k: samp(v) for k, v in M['colors'].items()}; S = Pic(D, C); say = []; mid_y = M.get('apron_hem_mid_y', M['apron_hem_y']); hc_ = S.mid(M['apron_hem_y'] - 14) or 1.; hemline = lambda x: M['apron_hem_y'] + (mid_y - M['apron_hem_y']) * (1 - np.clip(np.abs(x) / hc_, 0, 1) ** 2)
    if 'apron_open' in M: S.split(M, hemline)
    elif np.abs(C['apron'] - C['pants']).max() < 30: say.append('FAIL: the apron and trousers have nearly the same color. Add apron_open and apron_hem_mid_y to marks.json.')
    bib, hem, crotch, knee, ph = M['bib_corner'][1], M['apron_hem_y'], M['crotch_y'], M['knee_y'], M['pants_hem_y']; tip, ctop = p(M['collar_tip']) + [4, 7], p(M['collar_top']) + [-3, 0];   # 目印は絵の線の上。えりの形は、線がはみ出さないように少し大きくする
    by0, by1 = M['belt']; side = np.array(sorted([p(v) for v in M['side']], key=lambda v: v[1])); Sx = lambda y: np.interp(y, side[:, 1], side[:, 0])
    # 頭
    h, v = fithead(I0, cv2.imread(os.path.join(base, M['bust'])), os.path.join(base, M['head'])); dx, dy, v2 = warp(I0, cv2.imread(os.path.join(base, M['bust'])), h, tip, 0); say.append(f'Head position {h} similarity {v:.2f}, collar offset x {dx:.0f} y {dy:.0f} ({v2:.2f})'); v >= .7 or say.append('FAIL: head placement differs. Check the head and bust paths.')
    if v2 < .5 or abs(dx) > 14 or abs(dy) > 24: dx = dy = 0.; say.append('Warning: collar mismatch across the two images. The collar offset was not corrected.')
    dbib, nb = bibshift(I0, cv2.imread(os.path.join(base, M['bust'])), h, C, tip, bib, abs(p(M['bib_corner'])[0])); more = dbib - dy if dbib is not None and abs(dbib) <= 30 else 0.; say.append(f'Apron bib seam offset down {dbib:.0f} ({nb} columns)' if dbib is not None else f'Warning: the apron bib seam could not be detected in both images ({nb} columns), so only the collar offset was used')
    # 肩と腕
    ax = float(side[0, 0]); col = np.flatnonzero(S.m['front'][:, int(CX + ax)]); col2 = np.flatnonzero(S.m['front'][:, int(CX - ax)]); yn = ctop[1] + 24; ys = np.mean([c[c > ctop[1] + 8][0] for c in (col, col2)]); cuT, cuB = p(M['cuff'][0]), p(M['cuff'][1]); wr, tp = p(M['wrist']), p(M['fingertip'])
    A = np.array(sorted(M['arm_side']), float) if 'arm_side' in M else None   # 横の絵で読んだ腕のふち: 高さ, 前, 後ろ（そで → 手首の順に）
    if A is None: say.append('Warning: no arm_side in marks.json. The depth of the arms is a guess.')
    az = (lambda y: float(np.interp(y, A[:, 0], (A[:, 1] + A[:, 2]) / 2 - Z0) + min(A[-1, 0] - y, 0) * .07)) if A is not None else (lambda y: 0.); ah = (lambda y: float(np.interp(y, A[:, 0], (A[:, 2] - A[:, 1]) / 2 - 1.5))) if A is not None else None
    def arm(y): o = S.limb(y); a = Sx(y) + 1; return (max(a, o[0]) if o is not None else a, o[1] if o is not None else S.half(y))
    ar = 1.1 * np.mean([(arm(y)[1] - arm(y)[0]) / 2 for y in np.linspace(ys + 60, ys + 110, 6)]); sh = np.array([ax, ys + .9 * ar]); ey_ = M['elbow_y']; el = np.array([np.interp(ey_, [cuT[1], cuB[1]], [cuT[0], cuB[0]]) if cuT[1] - 20 < ey_ < cuB[1] + 10 else np.mean(arm(ey_)), ey_]); an = np.arctan2(el[0] - sh[0], el[1] - sh[1]); cs = np.cos(an); sl = [[ax - .8 * ar, sh[1] - .66 * ar, 5, .45 * ar, 1.1 * ar], [ax - .33 * ar, sh[1] - .4 * ar, 4, .77 * ar, 1.36 * ar], [ax + .03 * ar, sh[1], 3, ar, 1.45 * ar]]
    for y in np.linspace(sh[1] + .75 * ar, cuT[1] - 18, 7): a, b = arm(y); a = min(a, b - 2 * ar); t = (y - sh[1]) / max(cuT[1] - sh[1], 1); hw = (b - a) / 2 * cs; sl.append([(a + b) / 2, y, 2 - 2 * t, hw, hw * (1.42 - .36 * t)])
    ytop = ctop[1] + 8; SP, SQ, SN = shoulder(S, ctop[0] + 14, arm(sh[1] + .75 * ar)[1] - 1, ytop, sh[1] + 1.2 * ar); xo = arm(sh[1] + .75 * ar)[1]; seam = ax + .55 * (xo - 6 - ax); sl = cap(sl, SQ, SN, seam); say.append(f'Shoulder line: collar edge {SP[0, 0]:.0f},{SP[0, 1]:.0f} → outer arm {SP[-1, 0]:.0f},{SP[-1, 1]:.0f}, seam {seam:.0f}')
    cr = np.median([arm(y)[1] - np.interp(y, [cuT[1], cuB[1]], [cuT[0], cuB[0]]) for y in np.linspace(cuT[1] + 14, cuB[1] - 8, 5)]) * cs; d = (cuB - cuT) / np.linalg.norm(cuB - cuT); L = np.linalg.norm(cuB - cuT); puff = max(v[3] for v in sl) > 1.12 * cr   # カフスより太いそで = 口でしぼんだ、ふくらみそで
    if puff:   # しぼむ所はカフスの向きにそって作る。カフスをそでより太くしない
        sl = [v for v in sl if v[1] < cuT[1] - 38]; w_, z_ = sl[-1][3], sl[-1][4]
        for s_, g_ in ((-24, .87), (-13, .77), (-5, .53), (0, .27)): p_ = cuT + d * s_; sl.append([*p_, 0, cr * .8 + (w_ - cr * .8) * g_, cr * .84 + (z_ - cr * .84) * g_])
        say.append('Gathered sleeve: narrows into the cuff.')
    else: cr = max(cr, 1.07 * sl[-1][3])
    e = cuT + d * min(20, .4 * L); sl.append([*(cuT + d * 1), 0, .87 * cr, .9 * cr]); sl.append([*e, 0, cr * .79, cr * .82]); cuff = [[*(cuT + d * a), 0, r1 * cr, r2 * cr] if a else [*cuT, 0, .86 * cr, .87 * cr] for a, r1, r2 in ((0, .87, .87), (1, .98, .96), (.25 * L, 1, .97), (L - 4, 1, .97), (L, .95, .93), (L - 5, .68, .68))]
    fy = np.linspace(cuB[1] + 14, wr[1], 6); fo = [arm(y) for y in fy]; d2 = (wr - cuB) / np.linalg.norm(wr - cuB); c2 = d2[1]; f0 = fo[0]; r0 = (f0[1] - f0[0]) / 2 * c2; fa = [[*(cuT + d * min(20, .4 * L)), -1, r0 * 1.03, r0 * 1.03]] + [[(a + b) / 2, y, -1 - 6 * t, (b - a) / 2 * c2, (b - a) / 2 * c2 * (1 + .27 * t)] for (a, b), y, t in zip(fo, fy, np.linspace(0, 1, 6))]
    fa, palm, fing = handparts(T['hand'], wr, tp, cuB, fa)
    if A is not None:   # 前後の位置と厚みを、横の絵の値に置きかえる。肩先は丸くすぼめる
        t0_ = [.27, .54, .74, .88]; sl = [[v[0], v[1], az(v[1]), v[3], ah(min(v[1], cuT[1] - 40)) * (t0_[i] if i < 4 else 1) if v[1] < cuT[1] - 30 else v[4] * ah(cuT[1] - 40) / max(z_, 1) if puff else v[4]] for i, v in enumerate(sl)]; hc = ah((cuT[1] + cuB[1]) / 2)
        if puff: k_ = [v for v in sl if v[1] >= cuT[1] - 30]; z0_ = ah(cuT[1] - 40); sl = [v for v in sl if v[1] < cuT[1] - 30] + [[*v[:4], hc * .84 + (z0_ - hc * .84) * g_] for v, g_ in zip(k_, (.87, .77, .53, .27, 0, 0))]
        cuff = [[v[0], v[1], az(v[1]), v[3], v[3] * hc / cr] for v in cuff]; fa = [[v[0], v[1], az(v[1]), v[3], max(v[3], ah(v[1])) if v[1] < wr[1] - 60 else v[4]] for v in fa]; e_ = lambda v: [v[0], v[1], v[2] + 7 + az(v[1]), *v[3:]]; palm = [e_(v) for v in palm]; fing = {k: [[R1(e_(v)) for v in P], r] for k, (P, r) in fing.items()}
    # 胴。前と後ろは横の絵の輪郭
    y0t = float(np.clip(np.interp(ctop[0] + 21, *SP.T), ctop[1] + 10, yn)); ye = sh[1] + .75 * ar; yw = sh[1] - .45 * ar; wide = lambda y: seam + (Sx(ye) - 1 - seam) * ss((y - yw) / (.85 * ar));   # 縫い目から下は、そでの中で胴の幅へ戻す
    on = lambda y: float(np.interp(y, np.maximum.accumulate(SP[:, 1]) + np.arange(len(SP)) * 1e-6, SP[:, 0]))
    ty = np.r_[np.linspace(y0t, sh[1] - 6, 9), np.linspace(sh[1] + 2, by0 - 6, 10)]; bow = np.array(M['bow'], float) if M.get('bow') else None; yb = np.linspace(sh[1] + 34, by0 - 6, 30); zz = np.array([S.z(y) for y in yb]); zf, zb = smooth(zz[:, 0]), smooth(zz[:, 1]); rows = []
    for y in ty:
        hw = min(on(y) - 1 - 2.5 * ss((on(y) - seam + 18) / 14), wide(y)) if y < sh[1] else max(wide(y), Sx(y)) if y < ye else Sx(y); t = ss((y - ty[0]) / (yb[0] - ty[0])) if y < yb[0] else 1.; s_ = (y - ty[0]) / (yb[0] - ty[0]); g = min(s_, 1) ** .8; F = -26 * (1 - g) + zf[0] * g if y < yb[0] else np.interp(y, yb, zf); B = 34 + (zb[0] - 34) * min(s_ * 2.2, 1) ** .7 if y < yb[0] else np.interp(y, yb, zb); rows.append([y, (min(hw, max(ax - 1.5 * (y > sh[1]), rows[-1][1] if rows else 0) if y > sh[1] - 26 else min(hw, ax - 8)) if A is not None and y < ye else hw) - (0 if y < ye else 1), F + 2, B - 1])
    rows[0][1] = min(rows[0][1], ctop[0] + 4); rows = [v for v in rows if v[0] < by0 - 22]; sx_ = Sx(by0); rows += [[by0 - 14, sx_ + 4.5, zf[-1] - 1.5, zb[-1] + 2], [by0 - 4, sx_ + 2, zf[-1], zb[-1] - 1], [by0 + 4, sx_ - 5, zf[-1] + 4, zb[-1] - 5], [by1 + 1, sx_ - 7, zf[-1] + 6, zb[-1] - 5]]; bw = [S.mid(y) for y in np.linspace(by0 + 3, by1 - 3, 5)]; bw = float(np.clip(np.nanmedian(bw), Sx(by0) + 3, Sx(by0) + 6)) if np.isfinite(bw).any() else Sx(by0) + 1; zw = zf[-1] - 3, zb[-1] + 3; wb = [[y, bw + a, zw[0] - a, zw[1] + a] for y, a in ((by0, -1.5), (by0 + 3, -.3), ((by0 + by1) / 2, 0), (by1 - 4, 0), (by1, -1.5))]
    # エプロンのすそまで
    lab = {k: i for i, k in enumerate(S.names)}; G = S.lab['back'] == lab['apron']; ey = np.linspace(by1 + 16, hem - 12, 14); xe = []; hwk = []
    for y in ey:
        o = []; m = S.m['back'][int(y)]; r = [r for r in runs(m) if r[0] <= CX <= r[1]]
        for sg in (1, -1):
            if not r: continue
            x = r[0][1] if sg > 0 else r[0][0]; k = x - sg * 5; 
            while abs(k - CX) > 20 and G[int(y) - 1:int(y) + 2, k].any(): k -= sg
            o.append(abs(k - CX))
        xe.append(np.mean(o) if o else np.nan); hwk.append(S.wide(y))
    hwk = smooth(fill(ey, hwk), 1.); xe = np.interp(ey, *np.array(sorted([[v[1], abs(v[0] - CX)] for v in M['apron_open']]), float).T) if 'apron_open' in M else xe; xe = smooth(np.minimum(fill(ey, xe), hwk - 8), 1.2); zs = np.array([S.z(y)[0] for y in ey], float); zs[(ey < bow[:, 1].max() + 8) if bow is not None else np.zeros(len(ey), bool)] = np.nan; zs[0] = zw[0] - 2 if not np.isfinite(zs[0]) else zs[0]; zs = fill(ey, zs); Gs = S.lab['side'] == lab['apron']; zk = np.median([max(runs(Gs[int(y)]), key=lambda r: r[1] - r[0])[1] - Z0 for y in np.linspace(max(tp[1] + 15, hem - 120), hem - 25, 8) if Gs[int(y)].any()])
    # 前掛けが後ろまで回っていて、横から見た背中がわの輪郭も前掛けの時: ふちの奥行きを高さごとに読み、脚は布の内がわへ入れる
    wrap = np.median([S.z(y)[1] - zk for y in np.linspace(max(tp[1] + 15, hem - 120), hem - 25, 8)]) < 5; cy = max(M['cuff'][1][1] + 10, by1 + 12)
    def rear(y): return float(np.interp(y, [by1, cy], [zw[1], S.z(cy)[1]]) if y < cy else S.z(min(y, hem - 6))[1])
    if wrap: yy = np.r_[by0, by1, np.arange(cy, hem, 24.), hem + 40]; zk = [R1([a, b]) for a, b in zip(yy, smooth(np.array([rear(y) - 2 for y in yy]), .8))]; say.append('Apron wraps around the back.')
    Gf = S.m['front'] & (S.lab['front'] == lab['apron']); bot = lambda x: np.flatnonzero(Gf[:int(hem) + 45, int(CX + x)])[-1]; hw1 = hwk[-1]; yc = np.mean([bot(x) for x in (-6, 0, 6)]); yo = np.mean([bot(x) for x in (-.92 * hw1, .92 * hw1)]); hd = float(np.clip((yc - yo) / .85, 0, 40)); sk = [[by0 + .4 * (by1 - by0), bw - 4, zw[0] + 6, xe[0] - 6], [by1 - 2, bw, zw[0] + 1, xe[0] - 3]] + [[y, a, b, c] for y, a, b, c in zip(ey, hwk, zs, xe)] + [[yc - hd, hwk[-1], zs[-1], xe[-1]]]
    # 脚: すそから下は輪郭、上はエプロンの内がわ
    low = max(bot(x) for x in np.linspace(-.9 * hw1, .9 * hw1, 15)); ly = np.linspace(max(hem + 14, low + 8), ph - 3, 12); lr = np.array([S.limb(y) for y in ly]); lz = np.array([S.z(y) for y in ly]); Po = [smooth(v, .7) for v in (lr[:, 0], lr[:, 1], lz[:, 0], lz[:, 1])]; uy = np.r_[by0 + .4 * (by1 - by0), by1 + 2, np.linspace(by1 + 30, crotch, 4), np.linspace(crotch + 24, hem - 20, 3)]; zu = np.array([S.z(y)[1] for y in uy]); zu[:2] = zw[1] - 3; zu = np.array([rear(y) - 16 for y in uy]) if wrap else zu; leg = []; wi, wo, wf = bw - 8, Po[1][0], zw[0] + 24
    for y, z in zip(uy, zu): t = np.clip((y - by1) / (ly[0] - by1), 0, 1); i = 0. if y <= crotch + 1 else Po[0][0] * ((y - crotch) / (ly[0] - crotch)) ** 1.25; o = wi + (wo - wi) * (1 - (1 - t) ** 1.9); fz = wf + (Po[2][0] - wf) * t; fz = max(fz, np.interp(y, [v[0] for v in sk], [v[2] for v in sk]) + 24); leg.append([y, i, o, fz, z - 1])
    leg += [[y, *v] for y, *v in zip(ly, *Po)]; leg.append([ph, *[v[-1] for v in Po]]); lx = lambda y: np.interp(y, ly, (Po[0] + Po[1]) / 2)
    # 靴
    X = shoeparts(S, M, ph, leg); far = X.get('far_foot')
    J = dict(hips=[0, crotch - .62 * (crotch - by1), 0], spine=[0, by1 - 7, -4], chest=[0, by0 - .2 * (by0 - yn), -6], upperChest=[0, by0 - .525 * (by0 - yn), 0], neck=[0, yn + 22, 10], head=[0, ctop[1] - 11, 8], headTop=[0, TOP, 8], Shoulder=[.27 * ax, sh[1] - 14, 12 if A is not None else 6], UpperArm=[*sh, az(sh[1]) - 2 if A is not None else 5], LowerArm=[*el, az(el[1]) - 1 if A is not None else 0], Hand=[*wr, az(wr[1]) if A is not None else -7], HandTip=[*tp, az(tp[1]) - 2 if A is not None else -9], UpperLeg=[.62 * ax, crotch - 62, -4], LowerLeg=[lx(knee), knee, float(np.mean([np.interp(knee, ly, Po[2]), np.interp(knee, ly, Po[3])]))]) | X['joints']
    cy = lambda t: ctop[1] + t * (tip[1] - ctop[1]); cx_ = lambda x, t: x * (ctop[0] + (tip[0] - ctop[0]) * min(t * 1.8, 1)); co = [[a, R1([cx_(u_[0], 0), cy(u_[1]), u_[2]]), R1([cx_(l_[0], 1), cy(l_[1]), l_[2]])] for a, u_, l_ in T['collar']['rows']]
    # 胸当ての横のふち: 横の絵で、前からひと続きのエプロンの色が終わる奥行き
    be = []
    for y in np.linspace(bib + 6, by0 - 4, 8):
        r = [r for r in runs(cv2.morphologyEx(Gs[int(y) - 1:int(y) + 2].any(0).astype('uint8')[None], cv2.MORPH_CLOSE, np.ones((1, 9), 'uint8'))[0]) if r[1] - r[0] > 5]; be.append([y, r[0][1] - Z0 if r else np.nan])
    be = np.array(be); k0 = int(np.nanargmin(be[:5, 1])); k1 = next((i for i in range(k0 + 1, len(be)) if not be[i, 1] >= be[i - 1, 1] - .5), len(be))   # いちばん前へ寄る所から下で、また前へ戻るのは、手前の腕やそで口の線
    if k1 < len(be): sl_ = np.clip((be[k1 - 1, 1] - be[max(k1 - 3, k0), 1]) / max(be[k1 - 1, 0] - be[max(k1 - 3, k0), 0], 1), .15, .5); be[k1:, 1] = np.minimum(be[k1 - 1, 1] + sl_ * (be[k1:, 0] - be[k1 - 1, 0]), -4)
    be = np.array([[v[1], v[0] - Z0] for v in sorted(M['bib_side'], key=lambda v: v[1])], float) if 'bib_side' in M else be
    be[:, 1] = be[:, 1] if 'bib_side' in M else smooth(fill(*be.T), .8); be = np.r_[[[bib - 5, be[0, 1] - 2]], be]; bc = abs(p(M['bib_corner'])[0]) + 11; c = {k: [int(x) for x in C[k]] for k in C}
    q = {'_': 'Body parameters generated by draft.py. Units are pixels in the full-body front reference. X increases toward the character left from center, Y down and Z away.', 'images': {n: os.path.relpath(f'{D}/{n}.png', os.path.dirname(os.path.abspath(out))) for n in ('front', 'side', 'back')} | {'bust': os.path.relpath(os.path.join(base, M['bust']), os.path.dirname(os.path.abspath(out)))}, 'cx': CX, 'back_cx': CX, 'z0': Z0, 'top': TOP, 'ground': GROUND, 'height_m': M.get('height_m', 1.6), 'head': h, 'bust_warp': dict(y=R1([yn - 10, tip[1] + 24, dy]), y2=R1([tip[1], bib - 4, more]), x=[round(float(yn - 10), 1), round(float(tip[1] + 24), 1), round(dx / tip[0], 4)], use_y=R1([bib - 3.5, bib + .5]), use_x=R1([bc - 12, bc])), 'joints': {k: R1(v) for k, v in J.items()}, 'torso': dict(n=2.5, front_p=R1([1.4, sh[1] - 10, sh[1] + 55]), drop=R1([max(yn - y0t, 0), sh[1]]), rows=[R1(v) for v in rows]), 'collar': dict(rows=co), 'waistband': dict(n=2.5, rows=[R1(v) for v in wb]), 'skirt': dict(n=2.35, hem_back=.35, zback=zk if wrap else round(float(zk), 1), hem=round(hd, 1), rows=[R1(v) for v in sk])}
    mv = os.path.join(base, M.get('film', '../in/body.mp4')); ag = os.path.join(base, M.get('film_angles', '../body-turn/angles.npz')); q['project'] = dict(film=os.path.relpath(mv, os.path.dirname(os.path.abspath(out))), angles=os.path.relpath(ag, os.path.dirname(os.path.abspath(out)))) if os.path.exists(mv) and os.path.exists(ag) else True; q['project'] is True and say.append('Warning: no full-body turntable or angles.npz. Areas hidden by the arms will be filled with a plain color.')
    q['line_w'] = {'all': 1.6, 'collar': 1.2, 'finger': .9, 'forearm': 1.25, 'palm': 1.25} | M.get('line_w', {})
    if M.get('ribbon'): yy_ = np.arange(200, 440, .1); bw_ = q['bust_warp']; sr_ = yy_ - sum(b * ss((yy_ - a0) / max(a1 - a0, 1)) for a0, a1, b in (bw_['y'], bw_['y2'])); rb = np.array(M['ribbon'], float); rb = np.stack([(rb[:, 0] - 720) * h['K'] + h['x'] + CX, np.interp(rb[:, 1] * h['K'] + h['y'], sr_, yy_)], 1); r0, r1 = rb[:, 1].min(), rb[:, 1].max(); q['ribbon'] = dict(front=np.round(rb, 1).tolist(), off=[[round(float(r0 + t * (r1 - r0)), 1), o] for t, o in ((0, 3), (.15, 7), (.53, 7), (1, 4))])
    if bow is not None: b0, b1 = bow[:, 1].min(), bow[:, 1].max(); q['bow'] = dict(front=bow.tolist(), off=[[round(b0 + t * (b1 - b0), 1), o] for t, o in T['bow_off']])
    q |= dict(leg=dict(n=2.25, back_bend=20, rows=[R1(v) for v in leg]), sleeve=[R1(v) for v in sl], cuff=[R1(v) for v in cuff], forearm=[R1(v) for v in fa], palm=[R1(v) for v in palm], fingers=fing, ankle=[R1(v) for v in X['ankle']], shoe=X['shoe'], colors=dict(shirt=c['shirt'], green=c['apron'], dark=c['pants'], shoe=c['shoe'], skin=c['skin'], line=[48, 58, 78], line_dark=[28, 30, 34]), bib=dict(top=round(float(bib), 1), use_x=round(bc - 16, 1), strap_x=round(bc - 14, 1), edge=[R1(v) for v in be]), hair=dict(side=1.5, front=4., side_gravity=1.1))
    if far: q['far_foot'] = far; say.append('The far foot is visible in the side view. Excluding it from silhouette checks.')
    if M.get('fore_twist'): q['fore_twist'] = M['fore_twist']
    dump(q, out); bad = [f'{k}  contains values that cannot be read from the image' for k in ('torso', 'skirt', 'leg', 'shoe', 'sleeve', 'forearm') if 'NaN' in json.dumps(q[k])]; [print(v) for v in say + ['FAIL: ' + b for b in bad]]; print('Wrote', out); return not bad and v >= .7
def dump(q, f): s = json.dumps(q, ensure_ascii=False); s = '{\n' + ',\n'.join(f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}' for k, v in q.items()) + '\n}\n'; open(f, 'w').write(s)
if __name__ == '__main__': sys.exit(0 if main(*sys.argv[1:3]) else 1)
