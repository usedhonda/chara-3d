"""上着（えりシャツの上に着る、前を留めたジャケット）と長ズボンの服。draft.py から呼ばれる。
胴は首から上着のすそまで続く1本の筒。前の開き（ボタンから下の三角）は絵を透かして抜く。上着のえりは、首のまわりに重ねる帯。
目印の読み方は character/05b-jacket.md"""
import os, json, cv2, numpy as np
from scipy.interpolate import PchipInterpolator
CX = 511   # prep.py と同じ体の真ん中
NEED = 'shoe_top shoe_welt shoe_under dir bust head height_m colors collar_top collar_tip jacket_collar_top jacket_collar_side gorge jacket_collar_tip back_collar side elbow_y cuff wrist fingertip button_y jacket_hem_y opening crotch_y knee_y pants_hem_y pants_hem_back_y'.split()
CXY = ('collar_top', 'collar_tip', 'jacket_collar_top', 'jacket_collar_side', 'gorge', 'jacket_collar_tip', 'wrist', 'fingertip')
def seq(M): return [('jacket_collar_top', M['jacket_collar_top'][1]), ('jacket_collar_side', M['jacket_collar_side'][1]), ('jacket_collar_tip', M['jacket_collar_tip'][1]), ('button_y', M['button_y']), ('jacket_hem_y', M['jacket_hem_y']), ('crotch_y', M['crotch_y']), ('knee_y', M['knee_y']), ('pants_hem_y', M['pants_hem_y'])]
def width(M):   # 上着の横のふち（肩の縫い目の上の端からすその角まで）
    p = np.array(sorted([[v[1], v[0] - CX] for v in M['side']]), float); f = PchipInterpolator(*p.T); return p, lambda y: f(np.clip(y, p[0, 0], p[-1, 0]))
def shoe(M, X, GROUND, Z0, ph):   # 平らな革靴: 横の絵の、手前の靴の上の線・底の上の線・地面側の線
    top, welt, un = [np.array(sorted(M[k]), float) - [Z0, 0] for k in ('shoe_top', 'shoe_welt', 'shoe_under')]; un[:, 1] += GROUND - 1 - un[:, 1].max(); welt[:, 1] = np.minimum(welt[:, 1], np.interp(welt[:, 0], *un.T) - 5); s = np.array(X['shoe']['stations'], float); z0, z1 = top[0, 0], welt[-1, 0]; s[:, 0] = np.interp(s[:, 0], [s[0, 0], s[-1, 0]], [z0 + 1, z1 - 2]); s[:, 2] = np.where(s[:, 0] <= top[-1, 0], np.interp(s[:, 0], *top.T), ph + 6); s[-1, 2] = ph + 26; k = s[:, 0] > top[-1, 0]; s[k, 2] = np.interp(s[k, 0], [top[-1, 0], top[-1, 0] + 70], [ph + 6, ph - 12]); s[-1, 1] = max(s[-1, 1], .3 * s[k, 1].max()); X['ankle'] = [[*v[:3], v[3] * .72, v[4] * .8] for v in X['ankle']]; X['shoe'] |= dict(stations=s.round(1).tolist(), welt=welt.round(1).tolist(), under=un.round(1).tolist())
def cufftilt(F, B, C, cuT, d):
    """そで口の傾き。腕の真ん中で、上着のそでが終わる高さとシャツのそで口が終わる高さを、正面と真後ろの絵で読む。戻り: 後ろが低い量, そで口の真ん中の高さ, シャツの真ん中の高さ"""
    o = []
    for I, sg in ((F, 1), (B, -1)):
        r = []
        for e in range(-6, 7, 2):
            y = np.arange(int(cuT[1]) - 30, int(cuT[1]) + 44); x = np.rint(CX + sg * (cuT[0] + e + (y - cuT[1]) * d[0] / d[1])).astype(int); c = I[y, x].astype(float); k = (c.min(1) > C['jacket'].max() + 50) & (c[:, 2] - c[:, 0] < C['shirt'][2] - C['shirt'][0] + 14); k = np.convolve(k, np.ones(3), 'same') >= 2; i = np.flatnonzero(k)
            if len(i) and 4 <= (n := next((j for j in range(i[0], len(k)) if not k[j]), len(k)) - i[0]) <= 26: r.append((y[i[0]] - 1.5, y[i[0]] + n + 1.))
        if len(r) < 4: return None
        o.append(np.median(r, 0))
    (f0, f1), (b0, b1) = o; return (float(np.clip(b0 - f0, -30, 30)), (f0 + b0) / 2, (f1 + b1) / 2)
def draft(M, base, D, out, D_):   # D_ = draft.py（輪かくを読む道具を借りる）
    mask, TOP, GROUND, Z0 = D_.mask, D_.TOP, D_.GROUND, D_.Z0; p = lambda v: np.array(v, float) - [CX, 0]; R1, smooth, ss, T = D_.R1, D_.smooth, D_.ss, D_.T; I0 = cv2.imread(D + '/front.png'); samp = lambda v: np.median(I0[int(v[1]) - 4:int(v[1]) + 5, int(v[0]) - 4:int(v[0]) + 5].reshape(-1, 3), 0); C = {k: samp(v) for k, v in M['colors'].items()}; S = D_.Pic(D, C); say = []; art = cv2.imread(os.path.join(base, M['bust']))
    hem, crotch, knee, ph, bt = M['jacket_hem_y'], M['crotch_y'], M['knee_y'], M['pants_hem_y'], M['button_y']; tip, ctop, jt, js, go, jn = [p(M[k]) for k in ('collar_tip', 'collar_top', 'jacket_collar_top', 'jacket_collar_side', 'gorge', 'jacket_collar_tip')]; side, Sx = width(M); seam = float(side[0, 1])
    bg = mask(I0)[1]; d = np.abs(cv2.GaussianBlur(I0.astype('float32'), (0, 0), 1.) - bg).max(2) < 26   # 腕と胴のすき間は、下で閉じていても地の色なら背景とする
    for y in range(int(side[0, 0]) + 40, int(hem)): x = np.arange(d.shape[1]) - CX; k = d[y] & (np.abs(x) > Sx(y) - 4) & (np.abs(x) < Sx(y) + 60); S.m['front'][y] &= ~cv2.dilate(k.astype('uint8')[None], np.ones((1, 5), 'uint8'))[0].astype(bool)
    h, v = D_.fithead(I0, art, os.path.join(base, M['head'])); dx, dy, v2 = D_.warp(I0, art, h, jn, 0); say.append(f'Head position {h} similarity {v:.2f}, lapel offset x {dx:.0f} y {dy:.0f} ({v2:.2f})'); v >= .7 or say.append('FAIL: head placement differs. Check the head and bust paths.')
    if v2 < .5 or abs(dx) > 14 or abs(dy) > 24: dx = dy = 0.; say.append('Warning: lapel mismatch across the two images. The offset was not corrected.')
    # 肩と腕。腕の太さは、わきのすき間が開いた所の幅で決める
    ys = float(side[0, 0]); yn = ctop[1] + 24
    def arm(y): o = S.limb(y); a = float(Sx(y)) + 1; return (max(a, o[0]) if o is not None else a, o[1] if o is not None else S.half(y))
    gap = next((y for y in range(int(ys) + 60, int(hem) - 20) if S.limb(y) is not None), None)
    if gap is None: return None, ['FAIL: no gap between the sleeve and the jacket. The arms must hang slightly away from the body.']
    cuT, cuB, wr, tp = p(M['cuff'][0]), p(M['cuff'][1]), p(M['wrist']), p(M['fingertip']); ar = .96 * np.median([(arm(y)[1] - arm(y)[0]) / 2 for y in range(gap + 8, gap + 40, 4)]); sh = np.array([arm(ys + .9 * ar)[1] - ar, ys + .9 * ar]); el = np.array([np.mean(arm(M['elbow_y'])), M['elbow_y']]); an = np.arctan2(el[0] - sh[0], el[1] - sh[1]); cs = np.cos(an); ax = sh[0]
    sl = [[ax - .8 * ar, sh[1] - .66 * ar, 5, .45 * ar, 1.1 * ar], [ax - .33 * ar, sh[1] - .4 * ar, 4, .77 * ar, 1.36 * ar], [ax + .03 * ar, sh[1], 3, ar, 1.45 * ar]]
    for y in np.linspace(sh[1] + .75 * ar, cuT[1] - 20, 15): a, b = arm(y); a = min(a, b - 2 * ar) if y < gap else a; t = (y - sh[1]) / (cuT[1] - sh[1]); hw = (b - a) / 2 * cs; sl.append([(a + b) / 2, y, 2 - 2 * t, hw, hw * (1.42 - .3 * min(t * 1.6, 1))])
    SP, SQ, SN = D_.shoulder(S, js[0] - 6, arm(sh[1] + .75 * ar)[1] - 1, js[1] - 14, sh[1] + 1.2 * ar); sl = D_.cap(sl, SQ + SN * 3.5, SN, seam - 16); e_ = ar / 32; sl[0] = [sl[0][0] + 3.4 * e_, sl[0][1] + 5.7 * e_, sl[0][2], sl[0][3] - 4.5 * e_, sl[0][4] - e_]; sl[1] = [sl[1][0] + 1.5 * e_, sl[1][1] - 1.1 * e_, sl[1][2], sl[1][3] - 4.8 * e_, sl[1][4]]; sl[2] = [sl[2][0] - e_, *sl[2][1:3], sl[2][3] - 1.3 * e_, sl[2][4]]; say.append(f'Upper-arm radius {ar:.0f}, underarm gap from y {gap}, shoulder joint {ax:.0f},{sh[1]:.0f}')
    d = (cuB - cuT) / np.linalg.norm(cuB - cuT); L = float(np.linalg.norm(cuB - cuT)); r, rz = sl[-1][3], sl[-1][4]; q_ = lambda t, a: [*(cuT + d * t), 0, r * a, rz * a]; sl += [q_(0, 1.), q_(-7, .8)]; cuff = [q_(-16, .78), q_(-4, .82), q_(1, .86), q_(max(L - 3, 2), .86), q_(L, .83), q_(L - 5, .6)]
    fy = np.linspace(cuB[1] + 3, wr[1], 5); fo = np.array([arm(y) for y in fy]); c2 = (wr - cuB)[1] / np.linalg.norm(wr - cuB); fa = [[*(cuT + d * -10), -1, r * .62, rz * .66]] + [[(a + b) / 2, y, -1 - 6 * t, min((b - a) / 2 * c2, r * .72), min((b - a) / 2 * c2, r * .72) * (1 + .27 * t)] for (a, b), y, t in zip(fo, fy, np.linspace(0, 1, 5))]; fa, palm, fing = D_.handparts(T['hand'], wr, tp, cuB, fa)
    w, wz = fa[-1][3:]; fa = [[*(cuT + d * -10), -1, .94 * w, .94 * wz], [*((cuT + cuB) / 2), -3, .97 * w, .97 * wz], fa[-1]]   # 手首は、そで口の中から手の幅のまま出す。そで口のすぐ下で読んだ幅はシャツの幅なので、使うとこぶになる
    tl = cufftilt(I0, cv2.imread(D + '/back.png'), C, cuT, d); tilt = 0.
    if tl: tilt, m0, m1 = tl; e = d * np.clip(m0 - cuT[1], -6, 6); g_ = d * np.clip(m1 - cuB[1], -6, 6); sl = sl[:-2] + [[v[0] + e[0], v[1] + e[1], *v[2:]] for v in sl[-2:]]; L += float((g_ - e) @ d); cuT = cuT + e; cuff = [q_(-16, .78), q_(-4, .82), q_(1, .86), q_(max(L - 3, 2), .86), q_(L, .83), q_(L - 5, .6)]
    say.append(f'Sleeve opening: the back edge is {tilt:.0f} px lower than the front edge' if tl else 'Warning: could not read the shirt cuff at the sleeve end in the front and back drawings. The sleeve is cut square.')
    # 胴 = 上着。首の付け根からすそまで
    P = np.maximum.accumulate(SP[:, 1]) + np.arange(len(SP)) * 1e-6; on = lambda y: float(np.interp(y, P, SP[:, 0])); y0 = js[1] - 10; yb = np.arange(sh[1] + 10, hem - 1, 6.); zz = np.array([S.z(y) for y in yb]); zf, zb = smooth(zz[:, 0], 1.2), smooth(zz[:, 1], 1.2); rows = []
    for y in np.r_[np.linspace(y0, sh[1] - 4, 10), np.linspace(sh[1] + 4, hem, 30)]:
        s_ = np.clip((y - y0) / (yb[0] - y0), 0, 1); w = js[0] - 6 + (on(js[1]) - js[0] + 6) * s_ if y < js[1] else on(y) - 1; w -= 14 * max((js[1] - y) / (js[1] - y0), 0); w = min(w, float(Sx(y)) - 1 - 10 * (1 - ss((y - ys) / 26))) if y > ys - 12 else w; F = np.interp(y, yb, zf) if y >= yb[0] else -30 * (1 - s_ ** .8) + zf[0] * s_ ** .8; B = np.interp(y, yb, zb) if y >= yb[0] else 51 + (zb[0] - 51) * min(s_ * 1.8, 1) ** .7; rows.append([y, w, F + 2, B - 1])
    # えり: 後ろは後ろの絵の高さ、前は返りえりの切れこみまで
    b0, b1 = M['back_collar']; gx = go[0] - 2; col = [[180, [0, b0 - 2, 48], [0, b1 - 1, 57]], [150, [.41 * jt[0], b0 - 1.5, 45], [.47 * js[0], b1 - 1, 54]], [125, [.73 * jt[0], b0 + 1, 33], [.79 * js[0], b1, 42]], [100, [.88 * jt[0], jt[1], 18], [.91 * js[0], js[1] - .5, 20]], [80, [jt[0] - 1, jt[1] + 6, 2], [js[0] + 1, js[1] + 3, 3]], [60, [jt[0], jt[1] + 17, -15], [js[0] + 5, js[1] + 8.5, -14]], [45, [(jt[0] + gx) / 2 - 1, jt[1] * .4 + go[1] * .6, -27], [(js[0] + jn[0]) / 2 + 1.5, (js[1] + jn[1]) / 2 + 3, -27]], [30, [gx, go[1], -42], [jn[0], jn[1] + .5, -38]]]
    sc_ = [[180, [0, -.14, 38], [0, .25, 46]], [140, [.83, -.13, 31], [.73, .25, 40]], [100, [1.07, -.09, 13], [.91, .25, 16]], [70, [.98, .02, -6], [.93, .42, -14]], [45, [.84, .19, -22], [.96, .72, -38]], [30, [.59, .36, -34], [.93, .98, -52]], [14, [.38, .48, -45], [.31, .56, -49]]]   # シャツのえり。上着の中なので、首に近く寝かせる
    cy = lambda t: ctop[1] + t * (tip[1] - ctop[1]); cx_ = lambda x, t: x * (ctop[0] - 3 + (tip[0] - ctop[0] + 3) * min(t * 1.8, 1)); co = [[a, R1([cx_(u[0], 0), cy(u[1]), u[2]]), R1([cx_(l[0], 1), cy(l[1]), l[2]])] for a, u, l in sc_]
    # ズボン: 上着の中は内がわ、すそから股までは1つの塊、股から下は片脚ずつ
    def legs(y):
        o = []
        for sg in (1, -1):
            r = [(a - CX, b - CX) if sg > 0 else (CX - b, CX - a) for a, b in S.runs('front', y)]; r = [(max(v[0], 0), v[1]) for v in r if v[1] > 25]; r and o.append(min(r, key=lambda v: v[0]))
        return np.mean(o, 0) if o else (np.nan, np.nan)
    yw = float(min(np.arange(gap, hem - 40), key=lambda y: Sx(y))); uy = np.r_[yw, np.linspace(yw + 30, hem - 12, 4)]; my = np.linspace(hem + 6, crotch, 6); ly = np.linspace(crotch + 14, ph - 3, 20); lr = np.array([legs(y) for y in ly]); lr = np.stack([D_.fill(ly, v) for v in lr.T], 1); lr[:, 0] = np.maximum(lr[:, 0], 1.5); mo = smooth([S.mid(y) for y in my], .7); zl = lambda y: np.array(S.z(y)); jf = lambda y, k: np.interp(y, [v[0] for v in rows], [v[k] for v in rows]); f0, b_0 = zl(my[0]); leg = []
    for y in uy: t = (y - yw) / (hem - yw); leg.append([y, 0, min(float(Sx(y)) - 9, mo[0]), max(jf(y, 2) + 10, f0 - 6 * (1 - t)), min(jf(y, 3) - 9, b_0)])
    leg += [[y, 0, o, *zl(y)] for y, o in zip(my, mo)]; lz = np.array([zl(y) for y in ly]); Po = [smooth(v, .7) for v in (lr[:, 0], lr[:, 1], lz[:, 0], lz[:, 1])]; leg += [[y, *v] for y, *v in zip(ly, *Po)]; leg.append([ph, *[v[-1] for v in Po]]); lx = lambda y: np.interp(y, ly, (Po[0] + Po[1]) / 2)
    X = D_.shoeparts(S, M, ph, leg); shoe(M, X, GROUND, Z0, ph); by0, by1 = yw - 10, yw + 10
    J = dict(hips=[0, crotch - .62 * (crotch - by1), 0], spine=[0, by1 - 7, -4], chest=[0, by0 - .2 * (by0 - yn), -6], upperChest=[0, by0 - .525 * (by0 - yn), 0], neck=[0, yn + 22, 10], head=[0, ctop[1] - 11, 8], headTop=[0, TOP, 8], Shoulder=[.27 * ax, sh[1] - 14, 6], UpperArm=[*sh, 5], LowerArm=[*el, 0], Hand=[*wr, -7], HandTip=[*tp, -9], UpperLeg=[.6 * mo[-1], crotch - 62, -4], LowerLeg=[lx(knee), knee, float(np.mean([np.interp(knee, ly, Po[2]), np.interp(knee, ly, Po[3])]))]) | X['joints']
    low = h['y'] + h['K'] * 1440 - 4; ue = min(low, bt - 40); rel = lambda: os.path.dirname(os.path.abspath(out)); c = {k: [int(x) for x in C[k]] for k in C}; op = [R1(v) for v in M['opening']]
    q = {'_': 'Jacket outfit generated by jacket.py. Units are pixels in the full-body front reference. X increases toward the character left from center, Y down and Z away.', 'outfit': 'jacket', 'images': {n: os.path.relpath(f'{D}/{n}.png', rel()) for n in ('front', 'side', 'back')} | {'bust': os.path.relpath(os.path.join(base, M['bust']), rel())}, 'cx': CX, 'back_cx': CX, 'z0': Z0, 'top': TOP, 'ground': GROUND, 'height_m': M.get('height_m', 1.6), 'head': h, 'bust_warp': dict(y=R1([yn - 10, jn[1], dy]), x=[round(float(yn - 10), 1), round(float(jn[1]), 1), round(dx / jn[0], 4)], use_y=R1([ue - 14, ue]), use_x=R1([seam - 14, seam - 4])), 'joints': {k: R1(v) for k, v in J.items()}, 'torso': dict(n=2.5, drop=R1([10, sh[1]]), rows=[R1(v) for v in rows], opening=op), 'collar': dict(rows=co), 'jcollar': dict(rows=[[a, R1(u), R1(l)] for a, u, l in col]), 'waistband': dict(n=2.5, rows=[R1([yy, Sx(yy), jf(yy, 2), jf(yy, 3)]) for yy in (by0, by1)]), 'skirt': dict(rows=[R1([hem, Sx(hem), jf(hem, 2), jf(hem, 3)])], hem=0)}
    q |= dict(leg=dict(tail=M['pants_hem_back_y'] - ph, n=2.25, rows=[R1(v) for v in leg]), sleeve=[R1(v) for v in sl], cuff=[R1(v) for v in cuff], cuff_tilt=round(tilt, 1), shoulder_line=[R1(v) for v in np.c_[SP, np.zeros(len(SP))][::2, :2]], armhole=[R1([Sx(y), y]) for y in np.arange(ys - 3, gap + 9, 6.)], forearm=[R1(v) for v in fa], palm=[R1(v) for v in palm], fingers=fing, ankle=[R1(v) for v in X['ankle']], shoe=X['shoe'], line_w=dict(all=1.6, finger=1., forearm=1.25, collar=.9, jcollar=1.25) | M.get('line_w', {}), colors=dict(palm=[.875, .875, .955], shirt=c['shirt'], green=c['jacket'], dark=c['pants'], shoe=c['shoe'], skin=c['skin'], line=[48, 58, 78], line_dark=[28, 30, 34]), hair=dict(side=1.5, front=4., side_gravity=1.1))
    if X.get('far_foot'): q['far_foot'] = X['far_foot']; say.append('The far foot is visible in the side view. Excluding it from silhouette checks.')
    if 'head_z' in M: h['z'] = float(M['head_z'])
    if ('bust_collar' in M) != ('turn_collar' in M): return None, ['FAIL: bust_collar and turn_collar go together. Read the front lines in the bust image and the depth in the 90 and 180 degree turntable frames.']
    if M.get('jacket_hem_dip'): q['torso']['hem_dip'] = M['jacket_hem_dip']
    if M.get('stand_hand'): q['stand_hand'] = M['stand_hand']
    if M.get('hand_slim'):   # 親指の付け根と手のひらの肉だけを細くする。骨は動かさないので、握りなどの動きはそのまま使える
        k = float(M['hand_slim']); f = lambda v, w, n: [round(float(x) * (1 - k * (1 - m)), n) for x, m in zip(v, w)]; t = q['fingers']['thumb']; t[1] = f(t[1], (.726, .667, .913, .98), 1)
        for v, z in zip(q['palm'], f([v[4] for v in q['palm']], (1, .95, .9, .88, .91, .97, 1), 2)): v[4] = z
    if 'bust_collar' in M: traced(q, M['bust_collar'], h, M['turn_collar'], next((f for f in [os.path.join(os.path.dirname(os.path.join(base, M['head'])), 'frames.npz')] if os.path.exists(f)), None))
    if 'bust_collar' in M:   # 2枚の絵のつなぎ目で、上着の前の開きの左右のふちがそろうように、胸から上の絵の横の位置と幅を合わせる
        y = np.arange(ue - 6, ue, .5); X = np.arange(-70, 70, .1).astype('float32'); y_ = np.repeat(y[:, None], len(X), 1).astype('float32'); x_ = np.repeat(X[None], len(y), 0); dy_ = q['bust_warp']['y'][2]; I1 = cv2.remap(art, ((x_ - h['x']) / h['K'] + 720).astype('float32'), ((y_ - dy_ - h['y']) / h['K']).astype('float32'), cv2.INTER_LINEAR).astype(float); I2 = cv2.remap(I0, (x_ + CX).astype('float32'), y_, cv2.INTER_LINEAR).astype(float); E = []
        for I in (I1, I2): m = np.median(I.min(2), 0) < 150; c = len(X) // 2 + 50; w_ = lambda v: next((i for i in range(len(v) - 60) if v[i:i + 60].all()), None); r, l = w_(m[c:]), w_(m[:c][::-1]); E.append(None if r is None or l is None else (X[c - 1 - l], X[c + r]))
        if None not in E: (a0, a1), (b0_, b1_) = E; sc = (b1_ - b0_) / (a1 - a0); q['bust_warp'] |= {'x': [318., 350., round(float(sc - 1), 4)], 'dx': round(float(b0_ - a0 * sc), 2)}; say.append(f'Shirt opening at the seam of the two drawings: bust {a0:.1f}..{a1:.1f}, body {b0_:.1f}..{b1_:.1f}')
    return q, say
def traced(q, B, h, U, F_=None):
    """えりの前の部分を、胸から上の絵の線からそのまま作る。neck = 首がわのふち、end = 前のはし（首がわから先まで）、outer = 外のふち。
    奥行きと後ろの半分は、一周動画の真横（90度）と真後ろ（180度）のコマで読んだ線 U から決める。目分量の表で決めると、正面だけ合って斜めと横でつぶれる"""
    K, hx, hy = h['K'], h['x'], h['y']; Yb = lambda y: y * K + hy; Zb = lambda x: (x - 720) * K + h.get('z', 0.); S, A = U['side'], U['back']; ln = lambda p: np.array([[Yb(y), Zb(x)] for x, y in p], float); nape = ln(S['nape']); bx = lambda p: -((p[0] - 720) * K - hx)   # 真後ろのコマでは左右が逆
    def depth(line, y_end):   # コマどうしで前のはしの高さが少し違うので、後ろのはしを止めて前のはしを合わせる
        a = ln(line); a[:, 0] = a[0, 0] + (a[:, 0] - a[0, 0]) * (y_end - a[0, 0]) / (a[-1, 0] - a[0, 0]); a[:, 0] = np.maximum.accumulate(a[:, 0] + np.arange(len(a)) * 1e-6); return lambda y: np.interp(y, a[:, 0], a[:, 1])
    F = {k: {e: {j: np.array([[sg * ((x - 720) * K + hx), Yb(y)] for x, y in B[k][e][j]]) for j in ('neck', 'end', 'outer')} for e, sg in (('L', 1), ('R', -1))} for k in ('shirt', 'jacket')}
    for k, n in (('jacket', 'jcollar'), ('shirt', 'collar')):
        o = {}
        for e, sg, c in (('L', 1, 0), ('R', -1, 2)):
            P = dict(F[k][e]); E = P['end']; J = F['jacket'][e]; jn = depth(S['jacket']['neck'], J['end'][0, 1]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(E, axis=0), axis=1))]; d /= d[-1]; yt = Yb(A['top'][1][1]); yl = Yb(A['bottom'][1][1])
            if k == 'jacket':
                nz = jn; oz = depth(S['jacket']['outer'], E[-1, 1]); ze = nz(E[0, 1]) * (1 - d) + oz(E[-1, 1]) * d; side = [sg * bx(A['bottom'][c]), Yb(A['bottom'][c][1])]; P['neck'] = P['neck'][P['neck'][:, 1] > yt + .8]; P['outer'] = np.r_[[side], P['outer'][P['outer'][:, 1] > side[1] + 1]]; z0, z1 = nape[0, 1], nape[1, 1]
            else: nz = depth(S['shirt']['neck'], E[0, 1]); oz = lambda y, f=jn: f(y) + 1.5; b = ln(S['shirt']['end']); ze = np.interp(d, np.linspace(0, 1, len(b)), b[:, 1]); yt -= 7; yl -= 6; z0, z1 = nape[0, 1] - 9, nape[1, 1] - 9; P['neck'] = P['neck'][P['neck'][:, 1] > yt + .8]
            P['neck'], P['outer'] = [np.c_[P[j], f(P[j][:, 1])] for j, f in (('neck', nz), ('outer', oz))]; P['end'] = np.c_[E, ze]; r = []
            for a in (0, 32, 62):   # 後ろの真ん中から横まで、4分の1のだ円。外のふちは少し平らにする（だ円のままだと、後ろ寄りの斜めで角が外へ出る）
                s_, c_ = np.sin(np.radians(a)), np.cos(np.radians(a)); u, v = P['neck'][0], P['outer'][0]; so, co = s_ ** (2 / 1.5), c_ ** (2 / 1.5); r.append([180 - a, [u[0] * s_, yt + (u[1] - yt) * (1 - c_), u[2] + (z0 - u[2]) * c_], [v[0] * so, yl + (v[1] - yl) * (1 - co), v[2] + (z1 - v[2]) * co]])
            o[e] = {j: v.round(2).tolist() for j, v in P.items()} | {'rows': [[a, *[np.round(x, 2).tolist() for x in v]] for a, *v in r]}
        q[n]['front'] = o; q[n]['rows'] = o['L']['rows']
    a = ln(S['front']); q['torso']['rows'] = [[y, w, round(float(f + (np.interp(y, *a.T) - f) * min((y - q['torso']['rows'][0][0]) / 14, 1) * np.clip((a[-1, 0] - y) / 12, 0, 1)), 1) if y < a[-1, 0] else f, b] for y, w, f, b in q['torso']['rows']]
    q['torso']['top_n'] = [1.7, round(float(Yb(A['bottom'][1][1]) + 20), 1), round(float(Yb(A['bottom'][1][1]) + 110), 1)]
    a = ln(S['armhole']); m = int(a[:, 0].argmin()); yy = a[m, 0] + (min(a[0, 0], a[-1, 0]) - a[m, 0]) * np.linspace(0, 1, 16) ** 2; f, b = a[:m + 1][::-1], a[m:]; q['cap'] = [[round(float(v), 1) for v in (y, np.interp(y, *f.T), np.interp(y, *b.T))] for y in yy]   # そでの付け根の、高さごとの前と後ろの奥行き
    if F_ is not None: z = np.load(F_); I = z['F'][int(np.abs((z['a'] - 180 + 180) % 360 - 180).argmin())]; k = I.shape[0] / 1440; c = I[int((A['bottom'][1][1] + 40) * k):int(1420 * k), int(520 * k):int(920 * k)].reshape(-1, 3).astype(float); c = c[(c[:, 0] - c[:, 2] > 14) & (c[:, 0] < 170)]; q['back_cloth'] = np.median(c, 0).round().tolist()
    q['bust_warp'] |= {'y': [318., 350., q['bust_warp']['y'][2]], 'x': [318., 350., q['bust_warp']['x'][2]], 'use_y': [q['bust_warp']['use_y'][1] - 7, q['bust_warp']['use_y'][1]]}   # えりまでは絵のまま。全身の絵へのずれは、その下で合わせる
def inside(q, x, y, grow=0.):
    """上着の前の開き（正面の絵の多角形）の中か。返す: 0〜1"""
    s = 4; o = np.array(q['torso']['opening'], float) - [q['cx'], 0]; lo = o.min(0) - 12; n = np.ceil((o.max(0) + 12 - lo) * s).astype(int); m = np.zeros((n[1], n[0]), 'uint8'); cv2.fillPoly(m, [np.rint((o - lo) * s * 16).astype(int)], 255, cv2.LINE_AA, 4)
    if grow: k = int(abs(grow) * s) * 2 + 1; m = (cv2.dilate if grow > 0 else cv2.erode)(m, np.ones((k, k), 'uint8'))
    return cv2.remap(m, ((x - lo[0]) * s).astype('float32'), ((y - lo[1]) * s).astype('float32'), cv2.INTER_LINEAR, borderValue=0).reshape(np.shape(x)) / 255.
