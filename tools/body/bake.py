"""体の絵を、正面・横・後ろの絵から写して貼る。見えない所は、近くの色を広げる"""
import os, sys, cv2, numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)) + '/../head']
from common import pushpull, gb, el
from shape import ss, normals
from scipy.interpolate import PchipInterpolator
class Views:
    def __init__(s, q, base):
        I = q['images']; rd = lambda f: cv2.imread(os.path.join(base, f)).astype('float32'); s.q = q; s.up = 2; big = lambda a: cv2.resize(a, None, fx=s.up, fy=s.up, interpolation=cv2.INTER_LANCZOS4).clip(0, 255); F = rd(I['front']); s.bg = {}; s.im = dict(front=big(F), side=big(rd(I['side'])), back=big(rd(I['back']))); s.K = 1
        if 'bust' in I:   # 胸から上は、選ばれた大きい絵の細かい画素を使う
            H = q['head']; w = q.get('bust_warp', {}); u = 4; h, wd = 420, F.shape[1]; Y, X = np.meshgrid(np.arange(h * u) / u, np.arange(wd * u) / u, indexing='ij'); X = X.astype('float32') - q['cx']; Y = Y.astype('float32'); y0, y1, a = w.get('y', [0, 1, 0]); x0, x1, b = w.get('x', [0, 1, 0]); y2, y3, a2 = w.get('y2', [0, 1, 0]); yb = Y - a * ss((Y - y0) / (y1 - y0)) - a2 * ss((Y - y2) / max(y3 - y2, 1)); xb = X / (1 + b * ss((Y - x0) / (x1 - x0))); B = cv2.remap(rd(I['bust']), ((xb - H['x']) / H['K'] + 720).astype('float32'), ((yb - H['y']) / H['K']).astype('float32'), cv2.INTER_AREA if False else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); c, d = w.get('use_y', [370, 384]); e, f = w.get('use_x', [90, 104]); k = ((1 - ss((Y - c) / (d - c))) * (1 - ss((np.abs(X) - e) / (f - e))))[..., None]; big4 = cv2.resize(F, None, fx=u, fy=u, interpolation=cv2.INTER_LANCZOS4).clip(0, 255); big4[:h * u] = big4[:h * u] * (1 - k) + B * k; s.im['front'] = big4; s.upf = u
        else: s.upf = s.up
        s.mask = {}
        for n, a in s.im.items(): bg = np.median(a[4:40, 4:40].reshape(-1, 3), 0); r = (s.upf if n == 'front' else s.up) * 2 + 1; m = (np.abs(gb(a, 1) - bg).max(2) > 9).astype('uint8'); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, el(r)); c, lb = cv2.connectedComponents(1 - m, connectivity=4); rim = np.unique(np.r_[lb[0], lb[-1], lb[:, 0], lb[:, -1]]); m = 1 - np.isin(lb, rim[rim > 0]).astype('uint8'); s.mask[n] = cv2.erode(m, el(r)).astype('float32')   # 外側とつながる地の色だけを背景とする（白い服を背景とまちがえない）
    def inside(s, n, X, Y):
        """人物の外の線から、何画素内がわか（正面と後ろの絵）"""
        u = s.upf if n == 'front' else s.up; s.dt = getattr(s, 'dt', {}); s.dt[n] = s.dt[n] if n in s.dt else cv2.distanceTransform((s.mask[n] > .5).astype('uint8'), cv2.DIST_L2, 3) / u; x = X + s.q['cx'] if n == 'front' else s.q['back_cx'] - X; return cv2.remap(s.dt[n], (x * u).astype('float32'), (Y * u).astype('float32'), cv2.INTER_LINEAR)
    def get(s, n, X, Y, Z):
        u = s.upf if n == 'front' else s.up; q = s.q; x = X + q['cx'] if n == 'front' else q['back_cx'] - X if n == 'back' else Z + q['z0']; mx, my = (x * u + (u - 1) / 2).astype('float32'), (Y * u + (u - 1) / 2).astype('float32'); return cv2.remap(s.im[n], mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).clip(0, 255), cv2.remap(s.mask[n], mx, my, cv2.INTER_LINEAR)
def upgrid(A, h, w, wrap):
    B = np.concatenate([A, A[:, :1]], 1) if wrap else A; nv, nu = B.shape[:2]; mx, my = np.meshgrid((np.arange(w) + .5) / w * (nu - 1), (np.arange(h) + .5) / h * (nv - 1)); return cv2.remap(B.astype('float32'), mx.astype('float32'), my.astype('float32'), cv2.INTER_LINEAR)
def near(I, refs, tol): return np.min([np.abs(I - np.array(r, 'float32')).max(-1) for r in refs], 0) < tol
def bake(g, v, q, sc, zone=None):
    """1つの部品の絵。sc = 絵の画素1つを、貼る絵の何画素にするか"""
    c = q['colors']; P = g.P; du = np.linalg.norm(np.diff(np.concatenate([P, P[:, :1]], 1) if g.wrap else P, axis=1), axis=2).sum(1).max(); dv = np.linalg.norm(np.diff(P, axis=0), axis=2).sum(0).max(); h, w = [int(np.clip(x * sc, 12, 2000)) for x in (dv, du)]; X = upgrid(P, h, w, g.wrap); N = upgrid(normals(g).reshape(P.shape), h, w, g.wrap); N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-6); x, y, z = np.moveaxis(X, -1, 0); k = g.kind; W = np.zeros((h, w)); C = np.zeros((h, w, 3)); rng = np.random.default_rng(1); T0 = q['torso']['rows'][0][0]; BT = q['bib']['top'] if 'bib' in q else T0 + 72; SH = np.array(q['torso']['rows'], float)[:, :2]; hw = lambda y: np.interp(y, *SH.T)
    face = dict(front=-N[..., 2], back=N[..., 2], side=np.abs(N[..., 0])); own = {'torso': ['shirt', 'green'], 'collar': ['shirt'], 'waistband': ['green'], 'skirt': ['green'], 'bow': ['green'], 'bow_back': ['green'], 'leg': ['dark'], 'sleeve': ['shirt'], 'cuff': ['shirt'], 'forearm': ['skin'], 'palm': ['skin'], 'finger': ['skin'], 'ankle': ['dark'], 'shoe': ['shoe'], 'sole': ['shoe']}[k]; base = np.array(c[own[0]], float)
    use = dict(torso=('front', 'back', 'side'), collar=('front',), waistband=(), skirt=('front',), bow=('front',), leg=('front', 'back', 'side'), sleeve=('front', 'back', 'side'), cuff=('front', 'back', 'side'), forearm=(), shoe=('side', 'front'), sole=(), ankle=()).get(k, ())
    for n in use:
        if n == 'side' and k == 'skirt': ok_side = x > 0
        else: ok_side = np.ones((h, w), bool)
        I, m = v.get(n, x, y, z); f = np.clip(face[n], 0, 1); a = m > .9; free = n != 'side' and k in ('torso', 'collar', 'bow', 'waistband', 'leg', 'skirt') or k in ('shoe', 'sole')
        ok = near(I, [c[o] for o in own], 34) if not free else a; ok = cv2.erode(ok.astype('uint8'), el(int((4 if k == 'sleeve' else 2.2) * sc) | 1)) > 0 if not free else ok
        if k in ('sleeve', 'cuff'): ok &= cv2.erode(a.astype('uint8'), el(int(4 * sc) | 1)) > 0
        if k == 'torso' and n != 'side': r = cv2.erode(near(I, [c['shirt']], 30).astype('uint8'), el(int(3 * sc) | 1)) > 0; ok &= (np.abs(x) < SH[-4:, 1].mean() - 6) | (r & (y < BT) & (np.abs(x) < hw(y) - 3))   # 胴の幅の外は腕の絵。肩だけは、線を外して写す
        if k == 'torso' and n != 'side': ok &= (f > .66) | (v.inside(n, x, y) > 4) | (y > BT)   # 肩の上では、絵の外の線を写さない
        if k == 'torso' and n == 'side': ok &= (y > BT - 7) & (np.maximum(face['front'], face['back']) < .5)   # 横の絵は、前と後ろから見えにくい所だけ
        if k == 'torso' and n == 'front': ok &= ~((y < T0 + 6) & ~near(I, [c['shirt'], c['skin'], c['green']], 60))
        if k == 'torso' and n == 'back': ok &= y > T0 + 12
        if k == 'leg' and n == 'front': ok &= y > q['skirt']['rows'][-1][0] + q['skirt'].get('hem', 0) + 6; ok &= near(I, [c['dark']], 40)
        if k == 'leg': ok &= cv2.erode(a.astype('uint8'), el(int(4 * sc) | 1)) > 0
        if k == 'leg' and n == 'back': ok &= near(I, [c['dark']], 34) & (y > q['waistband']['rows'][-1][0] + 16)
        if k == 'leg' and n == 'side': ok &= y > q['skirt']['rows'][-1][0] + 24
        if k == 'skirt' and n == 'front' and 'bow' in q: b = np.zeros((900, 900), 'uint8'); cv2.fillPoly(b, [np.rint(np.array(q['bow']['front']) - [q['cx'] - 450, 300]).astype(int)], 1); b = cv2.dilate(b, el(9)); ok &= cv2.remap(b, (x + 450).astype('float32'), (y - 300).astype('float32'), cv2.INTER_NEAREST) == 0
        if k == 'skirt' and n == 'front': b = cv2.morphologyEx(near(I, [c['green']], 34).astype('uint8'), cv2.MORPH_CLOSE, el(int(12 * sc) | 1)); ok &= cv2.erode(b, el(int(5 * sc) | 1)) > 0   # 布の外の地の色と、外の線は写さない
        if k == 'skirt' and n in ('side', 'back'): ok &= near(I, [c['green']], 30)
        if k == 'skirt' and n == 'side': ok &= (z > -60) & (z < 26) & (y > 640)
        if k == 'waistband' and n == 'front': ok &= np.abs(x) > (56 if 'bow' in q else 0)
        if k == 'skirt': ok &= (f > .19) & ((n != 'front') | (v.inside('front', x, y) > 5)) & (cv2.erode(a.astype('uint8'), el(int(7 * sc))) > 0)
        if k == 'collar': ok &= cv2.erode(near(I, [c['shirt']], 34).astype('uint8'), el(int(1.6 * sc) | 1)) > 0
        if k == 'torso' and n == 'front' and zone is not None: ok &= ~((cv2.remap(zone, ((x + q['cx']) * 4).astype('float32'), (y * 4).astype('float32'), cv2.INTER_NEAREST) > 0) & ~near(I, [c['skin']], 40))
        if k == 'shoe': ok &= (N[..., 2] < .55) & ((n != 'front') | (z < 0)) & ((n != 'side') | (f > .4))
        wt = np.where(ok & ok_side & (f > .18), f ** 4 + (.02 if k == 'skirt' else 1e-4), 0) * (1 - ss((np.maximum(face['front'], face['back']) - .3) / .2) if k == 'torso' and n == 'side' else 1); C += I * wt[..., None]; W += wt
    good = W > 1e-4; col = np.where(good[..., None], C / np.maximum(W, 1e-9)[..., None], 0)
    if good.mean() > .02: a = np.minimum(gb(cv2.erode(good.astype('uint8'), np.ones((3, 3), 'uint8')).astype('float32'), 1.), 1)[..., None] * good[..., None]; pad = (lambda A: np.concatenate([A[:, -w // 3:], A, A[:, :w // 3]], 1)) if g.wrap else (lambda A: A); f = pushpull(pad(col).astype('float32'), pad(cv2.erode((good & near(col, [c[o] for o in (own[:1] if k == 'torso' else own)], 40 if k == 'torso' else 60)).astype('uint8'), np.ones((5, 5), 'uint8'))), (3, 8, 20, 48, 110)); f = f[:, w // 3:w // 3 + w] if g.wrap else f; o = col * a + f * (1 - a)
    else: o = np.broadcast_to(base, (h, w, 3)).copy()
    if k in ('torso', 'collar', 'sleeve', 'cuff'): s_ = o.min(2) > base.min() - 6; o[s_] = np.minimum(o[s_], base + 2.5)   # 線のまわりのにじみで、布より白くなった画素をならす
    if k == 'torso' and 'bib' in q: o = strap(bib(o, x, y, z, N, q, c, sc), x, y, N, q, c, sc)
    if k == 'collar': o = edge(o, c['line'], 1.0 * sc)
    if k == 'skirt' and good.mean() > .1: o = pocket(o, good, x, c, sc)
    if k == 'torso': yb = np.array(q['waistband']['rows'], float)[:, 0]; t = ss((y - (yb[0] * .4 + yb[-1] * .6)) / 3)[..., None]; o = o * (1 - t) + np.array(c['dark'], float) * t
    if k == 'waistband': d = np.minimum(np.linspace(0, 1, h), 1 - np.linspace(0, 1, h))[:, None, None]; o = o * (.93 + .07 * ss(d / .22))
    o = o + rng.normal(0, 1.1, (h, w, 1)) + (cv2.GaussianBlur(rng.normal(0, 1, (h, w)), (0, 0), 1.2) * 5)[..., None] * (1. if k in ('waistband', 'ankle') else (1 - gb((good).astype('float32'), 2.))[..., None] if k in ('skirt', 'leg', 'collar') else 0.); al = None
    if k == 'cuff': o = o * 1.
    if k in ('palm', 'finger', 'forearm'): o = skinpaint(g, o, X, N, base, y, c)
    if k in ('bow', 'bow_back'):
        p = np.array(q['bow']['front'], float) - [q['cx'], 0]; m = np.zeros((h * 2, w * 2), 'uint8'); lo = P.reshape(-1, 3).min(0)[:2]; sz = P.reshape(-1, 3).max(0)[:2] - lo; cv2.fillPoly(m, [np.rint((p - lo) / sz * [w * 2, h * 2] * 16).astype(int)], 255, cv2.LINE_AA, 4); al = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA)
        if k == 'bow_back': o = o * .72
        ed = cv2.erode((al > 127).astype('uint8'), el(5)) == 0; o[ed & (al > 0)] = o[ed & (al > 0)] * .5 + np.array(c['line_dark']) * .5
    return o.clip(0, 255), al
def pocket(o, good, x, c, sc):
    """ポケットの横の線が、体の横へ回りこむ所で切れていたら、縦の線でとじる"""
    h, w = good.shape; L = o.mean(-1).astype('float32'); dark = (cv2.blur(L, (1, int(16 * sc) | 1)) - L) > 8; o = o.copy()
    for sg in (1, -1):
        g = good & (x * sg > 0); r = np.flatnonzero(g.any(1))
        if len(r) < 60: continue
        e = np.array([(np.flatnonzero(g[i])[-1] if x[i, -1] * sg > 0 else np.flatnonzero(g[i])[0]) for i in r]); e = cv2.GaussianBlur(cv2.medianBlur(e[None].astype('float32'), 5), (0, 0), 6 * sc, borderType=cv2.BORDER_REPLICATE)[0]; s = -1 if x[0, -1] * sg > 0 else 1
        at = lambda p, q: np.array([dark[max(i - 2, 0):i + 3, np.clip(np.round(a + s * np.linspace(p, q, 12) * sc).astype(int), 0, w - 1)].any(0).mean() > .7 for i, a in zip(r, e)]); hit = at(3, 9) & at(9, 40) & (r > 50 * sc);   # 端まで続く、長い線だけ。腰の近くのしわは外す
        k = np.flatnonzero(np.diff(np.r_[0, hit.astype(int), 0])).reshape(-1, 2); k = [(a + b) // 2 for a, b in k if b - a < 7 * sc]
        if len(k) < 2 or not 35 * sc < k[-1] - k[0] < 260 * sc: continue
        a, b = k[0], k[-1]; i = np.clip(np.round(e[k[0]:k[-1]] + s * 6 * sc).astype(int), 0, w - 1); q = np.stack([e[a:b + 1] + s * 2.5 * sc, r[a:b + 1]], 1); m = np.zeros((h, w), 'uint8'); cv2.polylines(m, [np.round(q * 16).astype(int)], False, 255, max(int(1.6 * sc), 1), cv2.LINE_AA, 4); lc = np.median(o[dark & g], 0); al = m[..., None] / 255. * .9; o = o * (1 - al) + lc * al
    return o
def edge(o, col, w):
    """絵のふちに、線を引く"""
    h, wd = o.shape[:2]; d = np.minimum(np.minimum(np.arange(h), np.arange(h)[::-1])[:, None], np.minimum(np.arange(wd), np.arange(wd)[::-1])[None]); a = np.clip(w - d + .5, 0, 1)[..., None] * .85; return o * (1 - a) + np.array(col, float) * a
def bib(o, x, y, z, N, q, c, sc):
    """胸当ての横のふち。正面の絵では腕に隠れて切れ目が荒れるので、記入表の「高さごとの奥行き」で区切り直す"""
    b = q['bib']; E = np.array(b['edge'], float); e = PchipInterpolator(*E.T)(np.clip(y, E[0, 0], E[-1, 0])); r = np.maximum(np.hypot(np.gradient(z, axis=1), np.gradient(z, axis=0)), 1e-3); d = np.where(N[..., 2] < .3, (e - z) / r, -99); t = (y - b['top']) * sc; d = np.minimum(d, t); inn = np.clip(d + .5, 0, 1)[..., None]; rng = np.random.default_rng(3); fuzz = (cv2.GaussianBlur(rng.normal(0, 1, y.shape), (0, 0), 1.6) * 7)[..., None]; pick = lambda r: (np.median(o[near(o, [r], 26)], 0) if near(o, [r], 26).sum() > 200 else np.array(r, float)); g, w = pick(c['green']) + fuzz, pick(c['shirt']) + fuzz * .3; band = (y > b['top'] - 9) & (N[..., 2] < .5); keep = near(o, [c['green']], 26); keep = cv2.erode(keep.astype('uint8'), el(9)).astype('float32'); keep = np.minimum(gb(keep, 2.) * 1.2, 1)[..., None] * (np.abs(x) < b.get('use_x', 88))[..., None]
    if keep.max() > .5: g = pushpull(o.astype('float32'), ((keep[..., 0] > .95) & (N[..., 2] < 0)).astype('uint8'), (3, 8, 20, 48, 110)) + fuzz   # 写した布のふちの色を、そのまま横へ続ける
    i = o * keep + g * (1 - keep); nw = near(o, [c['shirt']], 26); nw = cv2.erode(nw.astype('uint8'), el(9)).astype('float32'); nw = (np.minimum(gb(nw, 2.) * 1.2, 1) * ss((N[..., 2] - .2) / .3))[..., None];   # 胸当ての横の白い所は、どの絵でも腕のかげ。写さずに布の色だけにする
    j = o * nw + w * (1 - nw); m = i * inn + j * (1 - inn); ln = np.clip(1.1 * sc - np.abs(d) + .5, 0, 1)[..., None] * .8; m = m * (1 - ln) + np.array(c['line_dark'], float) * ln
    lim = np.full(y.shape, float(b.get('strap_x', 97))); gr = near(o, [c['green']], 30) & (N[..., 2] < .3) & (y > b['top'] - 28) & (y < b['top'] - 7) & (np.abs(x) < lim + 6)
    for sg in (1, -1):   # 肩ひもの外のふちを、角より上の行で読み、角までまっすぐのばす
        m_ = gr & (x * sg > 0); r_ = np.floor(y[m_]).astype(int); ys = [v for v in np.unique(r_) if (r_ == v).sum() > 20]
        if len(ys) > 8: k_ = np.polyfit(ys, [np.percentile(np.abs(x[m_])[r_ == v], 99.5) for v in ys], 1); lim = np.where(x * sg > 0, np.minimum(lim, np.polyval(k_, y) + 2.2), lim)
    use = np.where(y < b['top'] + 6, ss((np.abs(x) - lim) / 1.5), np.where(np.abs(x) < b.get('use_x', 88), 0., ss((np.abs(x) - b.get('use_x', 88)) / 3))); use = np.where((y > b['top'] + 6) & (np.abs(x) >= 60) & (z < 0), 1., use)[..., None] * band[..., None]; return o * (1 - use) + m * use
def strap(o, x, y, N, q, c, sc):
    """肩ひも。肩の上は、前の絵にも後ろの絵にもほとんど写らない。前と後ろで読んだひものふちをまっすぐのばし、上を通してつなぐ"""
    t0, bt = q['torso']['rows'][0][0], q['bib']['top']; up = ss((.70 - np.abs(N[..., 2])) / .14) * (y < bt - 16)
    for sg in (1, -1):
        E = []
        for nz, y0, y1 in ((-1, t0 + 12, bt - 8), (1, t0 + 12, bt + 60)):
            m = near(o, [c['green']], 34) & (N[..., 2] * nz > .56) & (y > y0) & (y < y1) & (x * sg > 20); r = np.floor(y[m]).astype(int); a = x[m] * sg; ys = [v for v in np.unique(r) if (r == v).sum() > 20]
            if len(ys) < 8: break
            E.append([np.polyfit(ys, [np.percentile(a[r == v], p) for v in ys], 1) for p in (1, 99)])
        if len(E) < 2: continue
        s = ss((N[..., 2] + .5)); lo, hi = [np.polyval(E[0][i], y) * (1 - s) + np.polyval(E[1][i], y) * s for i in (0, 1)]; d = np.minimum(x * sg - lo, hi - x * sg) + .7; rng = np.random.default_rng(4); fuzz = (cv2.GaussianBlur(rng.normal(0, 1, y.shape), (0, 0), 1.6) * 7)[..., None]; k = near(o, [c['green']], 26) & (y < bt - 8); g = np.median(o[k], 0) + fuzz
        inn = np.clip(d * sc + .5, 0, 1)[..., None]; ln = np.clip((.75 - np.abs(d)) * sc + .5, 0, 1)[..., None] * .85; w = np.array(c['shirt'], float) + fuzz * .3; keep = near(o, [c['green']], 40)[..., None] | (o.max(-1, keepdims=True) < np.array(c['shirt']).min() - 40); j = np.where(keep, w, o); m = g * inn + j * (1 - inn); m = m * (1 - ln) + np.array(c['line_dark'], float) * ln; use = (up * (x * sg > 0) * (d > -6))[..., None]; o = o * (1 - use) + m * use
    return o
def skinpaint(g, o, X, N, base, y, c):
    """手: skin colorに、手のひら側のうすい赤み、つめ、指のまた"""
    h, w = o.shape[:2]; L = lambda *v: np.array(v, float); s_ = .5 * ss((np.abs(N[..., 1]) * .4 + np.clip(-N[..., 0] * g.sg, 0, 1) * .8 - .3) / .5)[..., None]; warm = base * L(.90, .93, .985); p = base * (1 - s_) + warm * s_ + np.random.default_rng(2).normal(0, 1.1, (h, w, 1))
    if g.kind == 'forearm': u = np.linspace(0, 1, h)[:, None, None] / g.fa; top = 1 - ss((u - .10) / .10); k = .35 * (1 - ss((u - .85) / .2)); return (o * k + p * (1 - k)) * (1 - top * .12)
    if g.kind == 'finger':
        S = upgrid(np.repeat(g.S[:, None], g.P.shape[1], 1)[..., None], h, w, True).reshape(h, w); r = ss((S - 1.7) / 1.3)[..., None] * .5; p = p * (1 - r) + base * L(.86, .895, .985) * r; j = g.joints; ln = np.linalg.norm(j[3] - j[2]); an = np.radians(np.arange(w) / w * 360 - 180); rad = np.linalg.norm(g.P[-9] - g.P[-9].mean(0), axis=1).mean(); v = (S - 3) * ln; v = np.where(S > 3, (S - 3) * 20, v); fr = N[..., 0] * g.sg; xx = np.where(fr > -.2, X[..., 2] - (g.P.mean(1)[-9][2]), 99); hw, hh = rad * .62, ln * .27; q = np.hypot(np.maximum(np.abs(xx) - hw * .45, 0) / (hw * .55), np.maximum(np.abs(v + ln * .16) - hh * .45, 0) / (hh * .55)); d = (q - 1) * hw * .55; m = np.clip(.5 - d / .5, 0, 1)[..., None] * .6; p = p * (1 - m) + L(226, 232, 252) * m; m = (np.clip((.5 - np.abs(d)) / .8 + .5, 0, 1) * .5)[..., None]; p = p * (1 - m) + L(110, 135, 200) * m
    return p
def pack(ims, W=2048):
    """絵を1枚に詰める。返す: 絵, 置いた場所 (x, y, w, h)"""
    pad = 3; o = np.argsort([-i.shape[0] for i in ims]); x = y = rowh = 0; R = [None] * len(ims)
    for k in o:
        h, w = ims[k].shape[:2]
        if x + w + 2 * pad > W: x = 0; y += rowh; rowh = 0
        R[k] = (x + pad, y + pad, w, h); x += w + 2 * pad; rowh = max(rowh, h + 2 * pad)
    A = np.zeros((y + rowh, W, ims[0].shape[2]), 'uint8')
    for (x, y, w, h), i in zip(R, ims): A[y - pad:y + h + pad, x - pad:x + w + pad] = cv2.copyMakeBorder(i.clip(0, 255).astype('uint8'), pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    return A, R
def uv(g, r, shape):
    """格子の点の UV。輪の部品は継ぎ目の列を足す。返す: 元の点の番号, UV, 三角形"""
    from shape import tri
    nv, nu = g.P.shape[:2]; m = nu + (1 if g.wrap else 0); i, j = np.meshgrid(np.arange(nv), np.arange(m), indexing='ij'); src = (i * nu + j % nu).ravel(); x, y, w, h = r; U = np.c_[(x + j.ravel() / (m - 1) * w) / shape[1], (y + i.ravel() / (nv - 1) * h) / shape[0]]; T = tri(nv, m, False); return src, U, T[:, ::-1] if getattr(g, 'flip', False) else T
