"""体の絵を、正面・横・後ろの絵から写して貼る。見えない所は、近くの色を広げる"""
import os, sys, cv2, numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)) + '/../head']
from common import pushpull, gb, el
from shape import ss, normals, seam
from jacket import inside
from scipy.interpolate import PchipInterpolator
def tone(a, ref, cloth, u, cx, hem=9999):
    """紺の布の色を、横の絵の布にそろえる。正面の絵だけに逆光の暖かいふちや違う色みがあると、立体に貼った時に茶色い染みと継ぎ目になる。明暗と線は残し、色みは明るさごとの横の絵の値、明るすぎるふちは横の絵の明るさまで"""
    lab = lambda I: cv2.cvtColor((I / 255).astype('float32'), cv2.COLOR_BGR2LAB); L = cv2.cvtColor((np.array(cloth, 'float32') / 255)[None, None], cv2.COLOR_BGR2LAB)[0, 0]
    r = lab(ref); k = np.abs(r - L).max(2) < 18; b = np.clip(r[k][:, 0], 0, 99).astype(int); lo, hi = np.percentile(r[k][:, 0], [2, 98]).astype(int); t = np.arange(lo, hi + 1); ab = np.array([np.median(r[k][np.abs(b - v) < 2][:, 1:], 0) for v in t])
    A = lab(a); bg = np.median(a[4:40, 4:40].reshape(-1, 3), 0); out = np.abs(a - bg).max(2) < 14; navy = np.abs(A - L).max(2) < 20; arm = (np.abs(np.arange(a.shape[1]) / u - cx) > 90)[None]; light = a.min(2) > np.where(arm, 205, 178); m = (navy | out).astype('uint8'); m = np.where(arm, cv2.morphologyEx(m, cv2.MORPH_CLOSE, el(int(16 * u) | 1)), cv2.morphologyEx(m, cv2.MORPH_CLOSE, el(int(9 * u) | 1))) > 0; m &= ~out & ~light & (navy | (A[..., 0] > L[0] - 2)); m[int(hem * u):] &= (A[int(hem * u):, :, 2] < L[2] * .5);   # すそより下は靴。つやを布とまちがえて紺に塗らない
      # ボタンと線の暗い色は残す
    m = cv2.morphologyEx(m.astype('uint8'), cv2.MORPH_OPEN, el(3)); n_ = cv2.dilate(cv2.erode(navy.astype('uint8'), el(int(2 * u) | 1)), el(int(26 * u) | 1)); w = gb((m & n_).astype('float32'), .5 * u)[..., None]
    l = A[..., 0]; l = np.where(l > hi - 6, hi - 6 + 6 * np.tanh((l - hi + 6) / 14), l); c = np.stack([l] + [np.interp(l, t, ab[:, i]) for i in (0, 1)], 2).astype('float32'); return a * (1 - w) + cv2.cvtColor(c, cv2.COLOR_LAB2BGR).clip(0, 1) * 255 * w
class Views:
    def __init__(s, q, base):
        I = q['images']; rd = lambda f: cv2.imread(os.path.join(base, f)).astype('float32'); s.q = q; s.up = 2; big = lambda a: cv2.resize(a, None, fx=s.up, fy=s.up, interpolation=cv2.INTER_LANCZOS4).clip(0, 255); F = rd(I['front']); s.bg = {}; s.im = dict(front=big(F), side=big(rd(I['side'])), back=big(rd(I['back']))); s.K = 1
        if 'bust' in I:   # 胸から上は、選ばれた大きい絵の細かい画素を使う
            H = q['head']; w = q.get('bust_warp', {}); u = 4; h, wd = 420, F.shape[1]; Y, X = np.meshgrid(np.arange(h * u) / u, np.arange(wd * u) / u, indexing='ij'); X = X.astype('float32') - q['cx']; Y = Y.astype('float32'); y0, y1, a = w.get('y', [0, 1, 0]); x0, x1, b = w.get('x', [0, 1, 0]); y2, y3, a2 = w.get('y2', [0, 1, 0]); yb = Y - a * ss((Y - y0) / (y1 - y0)) - a2 * ss((Y - y2) / max(y3 - y2, 1)); wx = ss((Y - x0) / (x1 - x0)); xb = (X - w.get('dx', 0.) * wx) / (1 + b * wx); B = cv2.remap(rd(I['bust']), ((xb - H['x']) / H['K'] + 720).astype('float32'), ((yb - H['y']) / H['K']).astype('float32'), cv2.INTER_AREA if False else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); c, d = w.get('use_y', [370, 384]); e, f = w.get('use_x', [90, 104]); k = ((1 - ss((Y - c) / (d - c))) * (1 - ss((np.abs(X) - e) / (f - e))))[..., None]; big4 = cv2.resize(F, None, fx=u, fy=u, interpolation=cv2.INTER_LANCZOS4).clip(0, 255); big4[:h * u] = big4[:h * u] * (1 - k) + B * k; s.im['front'] = big4; s.upf = u
        else: s.upf = s.up
        if q.get('outfit') == 'jacket': s.im = {n: a if n == 'side' else tone(a, s.im['side'], q['colors']['green'], *((s.upf, q['cx']) if n == 'front' else (s.up, q['back_cx'])), q['leg']['rows'][-1][0] - 4) for n, a in s.im.items()}
        if 'back_cloth' in q:   # 後ろの絵の肩の近くが、一周動画より明るく描かれていることがある。動画の布の色より明るい所だけ、動画の色まで落とす
            a = s.im['back']; r = np.array(q['back_cloth'], 'float32'); g = np.array(q['colors']['green'], 'float32'); k = ((a[..., 0] - a[..., 2] > 14) & (a.max(-1) < 175)).astype('float32'); lo = gb(a * k[..., None], 14 * s.up) / np.maximum(gb(k, 14 * s.up), .02)[..., None]; e = gb(cv2.morphologyEx(k.astype('uint8'), cv2.MORPH_CLOSE, el(9)).astype('float32'), 1.)[..., None]; s.im['back'] = a * (1 - e) + (a * np.minimum(r / np.maximum(lo, 1), 1.)).clip(0, 255) * e
        s.mask = {}
        for n, a in s.im.items(): bg = np.median(a[4:40, 4:40].reshape(-1, 3), 0); r = (s.upf if n == 'front' else s.up) * 2 + 1; m = (np.abs(gb(a, 1) - bg).max(2) > 9).astype('uint8'); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, el(r)); c, lb = cv2.connectedComponents(1 - m, connectivity=4); rim = np.unique(np.r_[lb[0], lb[-1], lb[:, 0], lb[:, -1]]); m = 1 - np.isin(lb, rim[rim > 0]).astype('uint8'); s.mask[n] = cv2.erode(m, el(r)).astype('float32')   # 外側とつながる地の色だけを背景とする（白い服を背景とまちがえない）
    def inside(s, n, X, Y):
        """人物の外の線から、何画素内がわか（正面と後ろの絵）"""
        u = s.upf if n == 'front' else s.up; s.dt = getattr(s, 'dt', {}); s.dt[n] = s.dt[n] if n in s.dt else cv2.distanceTransform((s.mask[n] > .5).astype('uint8'), cv2.DIST_L2, 3) / u; x = X + s.q['cx'] if n == 'front' else s.q['back_cx'] - X; return cv2.remap(s.dt[n], (x * u).astype('float32'), (Y * u).astype('float32'), cv2.INTER_LINEAR)
    def cloth(s, sc):
        """後ろの絵の、中心の縫い目をよけた無地の所の、水彩のむらだけ"""
        q = s.q; u = s.up; y = q['cap'][0][0]; x = q['back_cx']; p = s.im['back'][int((y + 14) * u):int((y + 100) * u), int((x + 14) * u):int((x + 78) * u)].astype('float32'); p = cv2.resize(p, None, fx=sc / u, fy=sc / u, interpolation=cv2.INTER_CUBIC); d = p - gb(p, 14 * sc); return d * (1 - np.minimum(gb((d.mean(-1) < -16).astype('float32'), 2.) * 3, 1))[..., None]
    def get(s, n, X, Y, Z):
        u = s.upf if n == 'front' else s.up; q = s.q; x = X + q['cx'] if n == 'front' else q['back_cx'] - X if n == 'back' else Z + q['z0']; mx, my = (x * u + (u - 1) / 2).astype('float32'), (Y * u + (u - 1) / 2).astype('float32'); return cv2.remap(s.im[n], mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).clip(0, 255), cv2.remap(s.mask[n], mx, my, cv2.INTER_LINEAR)
def upgrid(A, h, w, wrap):
    B = np.concatenate([A, A[:, :1]], 1) if wrap else A; nv, nu = B.shape[:2]; mx, my = np.meshgrid((np.arange(w) + .5) / w * (nu - 1), (np.arange(h) + .5) / h * (nv - 1)); return cv2.remap(B.astype('float32'), mx.astype('float32'), my.astype('float32'), cv2.INTER_LINEAR)
def near(I, refs, tol): return np.min([np.abs(I - np.array(r, 'float32')).max(-1) for r in refs], 0) < tol
def bake(g, v, q, sc, zone=None):
    """1つの部品の絵。sc = 絵の画素1つを、貼る絵の何画素にするか"""
    c = q['colors']; P = g.P; du = np.linalg.norm(np.diff(np.concatenate([P, P[:, :1]], 1) if g.wrap else P, axis=1), axis=2).sum(1).max(); dv = np.linalg.norm(np.diff(P, axis=0), axis=2).sum(0).max(); h, w = [int(np.clip(x * sc, 12, 2000)) for x in (dv, du)]; X = upgrid(P, h, w, g.wrap); N = upgrid(normals(g).reshape(P.shape), h, w, g.wrap); N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-6); x, y, z = np.moveaxis(X, -1, 0); k = g.kind; W = np.zeros((h, w)); C = np.zeros((h, w, 3)); rng = np.random.default_rng(1); T0 = q['torso']['rows'][0][0]; BT = q['bib']['top'] if 'bib' in q else T0 + 72; SH = np.array(q['torso']['rows'], float)[:, :2]; hw = lambda y: np.interp(y, *SH.T)
    jk = q.get('outfit') == 'jacket'; tl = 1.9 if jk and k in ('torso', 'jcollar', 'sleeve', 'leg') else 1.   # 水彩のむらがある布は、色の幅を広く取る
    face = dict(front=-N[..., 2], back=N[..., 2], side=np.abs(N[..., 0])); own = {'torso': ['shirt', 'green'], 'collar': ['shirt'], 'waistband': ['green'], 'skirt': ['green'], 'bow': ['green'], 'bow_back': ['green'], 'leg': ['dark'], 'sleeve': ['shirt'], 'cuff': ['shirt'], 'forearm': ['skin'], 'palm': ['skin'], 'finger': ['skin'], 'ankle': ['dark'], 'shoe': ['shoe'], 'sole': ['shoe']} | ({'torso': ['green', 'shirt'], 'sleeve': ['green'], 'jcollar': ['green']} if jk else {}); own = own[k]; base = np.array(c[own[0]], float)
    use = dict(torso=('front', 'back', 'side'), collar=('front',), jcollar=('front', 'back'), waistband=(), skirt=('front',), bow=('front',), leg=('front', 'back', 'side'), sleeve=('front', 'back', 'side'), cuff=() if jk else ('front', 'back', 'side'), forearm=(), shoe=('side', 'front') + ('back',) * jk, sole=('side', 'front', 'back') if jk else (), ankle=('side', 'front', 'back') if jk else ()).get(k, ()); hem = q['skirt']['rows'][-1][0]; arm = (lambda pad: (lambda S_: np.abs(z - np.interp(y, S_[:, 1], S_[:, 2])) < np.interp(y, S_[:, 1], S_[:, 4]) + pad)(np.array(q['sleeve'][:-1] + q['forearm'][2:] + q['palm'], float))) if jk else None
    for n in use:
        if n == 'side' and k == 'skirt': ok_side = x > 0
        else: ok_side = np.ones((h, w), bool)
        I, m = v.get(n, x, y, z); f = np.clip(face[n], 0, 1); a = m > .9; free = n != 'side' and k in ('torso', 'collar', 'jcollar', 'bow', 'waistband', 'leg', 'skirt') or k in ('shoe', 'sole')
        ok = near(I, [c[o] for o in own], 34 * tl) if not free else a; ok = (cv2.morphologyEx(ok.astype('uint8'), cv2.MORPH_CLOSE, el(int(9 * sc) | 1)) > 0) & a if jk and k in ('sleeve', 'leg') else ok; ok = cv2.erode(ok.astype('uint8'), el(int((4 if k == 'sleeve' else 2.2) * sc) | 1)) > 0 if not free else ok
        if jk and k == 'sleeve': L_ = np.r_[0, np.linalg.norm(np.diff(P.mean(1), axis=0), axis=1).cumsum()]; e_ = int(np.argmax(P.mean(1)[:, 1])); ok &= (np.interp((np.arange(h) + .5) / h * (len(P) - 1), np.arange(len(P)), L_) < L_[e_] - 13)[:, None]   # そで口のふちの線は立体が持っている。絵からも写すと、ずれて布の汚れに見える
        if k in ('sleeve', 'cuff'): ok &= cv2.erode(a.astype('uint8'), el(int(4 * sc) | 1)) > 0
        if jk and k in ('torso', 'jcollar'): ok &= (v.inside(n, x, y) > (4.5 if k == 'jcollar' else 7 + 5 * (y < T0 + 70) * (np.abs(x) > 90))) if n != 'side' else ok
        if jk and k == 'torso':
            if n == 'side': ok &= ~arm(9) & near(I, [c['green']], 34 * tl) & (y > T0 + 40) & (np.maximum(face['front'], face['back']) < .75)   # 腕が重なって描かれた所は写さない
            else: ok &= np.where(y > T0 + 70, (np.abs(x) < hw(y) - 9) & (f > .4), np.abs(x) < hw(y) + 2)
            if n == 'back': ok &= near(I, [c['green']], 34 * tl) | (I.max(-1) < c['green'][0]) & (y > T0 + 60)   # 布より暗い線と、すその切れこみは残す
        if jk and k == 'torso' and n == 'front': ok &= ~((y < T0 + 80) & (np.abs(x) > q['sleeve'][2][0] - 14))   # 肩の縫い目の線は、上を向いた面で引きのばされて染みに見えるので写さない
        if jk and k == 'torso' and n == 'front' and 'front' in q['collar']:   # 上着のえりの外のふちの線は、立体のえりが持っている。布にも写すと、ななめで二重になる
            r = np.zeros((1800, 2400), 'uint8'); [cv2.polylines(r, [np.rint((np.array(q['jcollar']['front'][e]['outer'] + [np.average([q['jcollar']['front'][e]['outer'][-1], q['jcollar']['front'][e]['end'][-1]], 0, [.3, .7]).tolist()])[:, :2] + [300, 0]) * 4).astype(int)], False, 1, 34) for e in 'LR']; ok &= cv2.remap(r, ((x + 300) * 4).astype('float32'), (y * 4).astype('float32'), cv2.INTER_NEAREST) == 0
        if jk and k == 'jcollar': ok &= near(I, [c['green']], 34 * tl)
        if jk and k in ('torso', 'jcollar', 'sleeve', 'leg'): warm = (I[..., 2] * 1.12 > I[..., 0]) & (I.max(-1) > 80) & ~((k == 'torso') & (n == 'front') & (cv2.dilate(near(I, [c['shirt'], c['skin']], 40).astype('uint8'), el(int(14 * sc) | 1)) > 0) & (np.abs(x) < q['sleeve'][2][0] - 40)); ok &= cv2.dilate(warm.astype('uint8'), el(int(3 * sc) | 1)) == 0   # 紺の布に、逆光のふちや肌の照り返しの暖かい色を写さない
        if k == 'torso' and n != 'side' and not jk: r = cv2.erode(near(I, [c['shirt']], 30).astype('uint8'), el(int(3 * sc) | 1)) > 0; ok &= (np.abs(x) < SH[-4:, 1].mean() - 6) | (r & (y < BT) & (np.abs(x) < hw(y) - 3))   # 胴の幅の外は腕の絵。肩だけは、線を外して写す
        if k == 'torso' and n != 'side' and not jk: ok &= (f > .66) | (v.inside(n, x, y) > 4) | (y > BT)   # 肩の上では、絵の外の線を写さない
        if k == 'torso' and n == 'side' and not jk: ok &= (y > BT - 7) & (np.maximum(face['front'], face['back']) < .5)   # 横の絵は、前と後ろから見えにくい所だけ
        if k == 'torso' and n == 'front': ok &= ~((y < T0 + 6) & ~near(I, [c['shirt'], c['skin'], c['green']], 60))
        if k == 'torso' and n == 'back': ok &= y > T0 + 12
        if k == 'leg' and n == 'front': ok &= (y > hem + q['skirt'].get('hem', 0) + 6) | (jk and inside(q, x, y, -3) > .9); ok &= near(I, [c['dark']], 40 * tl) if not jk else ok
        if k == 'leg': ok &= cv2.erode(a.astype('uint8'), el(int(4 * sc) | 1)) > 0
        if k == 'leg' and jk and n != 'side': ok &= (v.inside(n, x, y) > 9) & (f > .4)
        if k == 'leg' and n == 'back': ok &= near(I, [c['dark']], 34 * tl) & (y > q['waistband']['rows'][-1][0] + 16)
        if k == 'leg' and jk and n == 'side': ok &= ~(arm(20) & (y < q['joints']['HandTip'][1] + 24))
        if k in ('ankle', 'sole') and jk: ok = cv2.erode(((near(I, [c['shoe']], 90) if k == 'ankle' else True) & a & (I[..., 0] - I[..., 2] < 16)).astype('uint8'), el(3)) > 0
        if k == 'leg' and n == 'side': ok &= y > q['skirt']['rows'][-1][0] + 24
        if k == 'skirt' and n == 'front' and 'bow' in q: b = np.zeros((900, 900), 'uint8'); cv2.fillPoly(b, [np.rint(np.array(q['bow']['front']) - [q['cx'] - 450, 300]).astype(int)], 1); b = cv2.dilate(b, el(9)); ok &= cv2.remap(b, (x + 450).astype('float32'), (y - 300).astype('float32'), cv2.INTER_NEAREST) == 0
        if k == 'skirt' and n == 'front': b = cv2.morphologyEx(near(I, [c['green']], 34).astype('uint8'), cv2.MORPH_CLOSE, el(int(12 * sc) | 1)); ok &= cv2.erode(b, el(int(5 * sc) | 1)) > 0   # 布の外の地の色と、外の線は写さない
        if k == 'skirt' and n in ('side', 'back'): ok &= near(I, [c['green']], 30)
        if k == 'skirt' and n == 'side': ok &= (z > -60) & (z < 26) & (y > 640)
        if k == 'waistband' and n == 'front': ok &= np.abs(x) > (56 if 'bow' in q else 0)
        if k == 'skirt': ok &= (f > .19) & ((n != 'front') | (v.inside('front', x, y) > 5)) & (cv2.erode(a.astype('uint8'), el(int(7 * sc))) > 0)
        if k == 'collar' and 'front' in q['collar'] and n == 'front': a_ = I[..., 0] - I[..., 2]; navy = (a_ > 16) & (I.max(-1) < 185); skin = (a_ < -32) & (I.max(-1) > 170); ok = a & (f > .12) & (cv2.dilate((navy | skin).astype('uint8'), el(3)) == 0); wt = np.where(ok, f ** 4 + 1e-4, 0); C += I * wt[..., None]; W += wt; continue   # えりの影と線も、絵のまま使う
        if k == 'collar' and jk: ok &= I[..., 2] - I[..., 0] < c['shirt'][2] - c['shirt'][0] + 10
        if k == 'collar': ok &= cv2.erode(near(I, [c['shirt']], 34).astype('uint8'), el(int(1.6 * sc) | 1)) > 0
        if k == 'torso' and n == 'front' and zone is not None: ok &= ~((cv2.remap(zone, ((x + q['cx']) * 4).astype('float32'), (y * 4).astype('float32'), cv2.INTER_NEAREST) > 0) & ~near(I, [c['skin']], 40))
        if k == 'shoe' and jk: ok &= cv2.dilate(((I[..., 0] - I[..., 2] > 16) & (y < q['leg']['rows'][-1][0] + 40)).astype('uint8'), el(int(3 * sc) | 1)) == 0   # ズボンのすそは写さない
        if k == 'shoe' and jk and n == 'front': ok &= (z < -90) | (cv2.dilate((I.max(-1) > 185).astype('uint8'), el(int(3 * sc) | 1)) == 0)
        if k == 'shoe' and n == 'back': ok &= (N[..., 2] > .5) if jk else near(I, [c['shoe']], 90) & (I[..., 0] - I[..., 2] < 16)
        elif k == 'shoe': ok &= (N[..., 2] < .55) & ((n != 'front') | (z < 0)) & ((n != 'side') | (f > .4))
        wt = np.where(ok & ok_side & (f > (.07 if jk and k == 'shoe' and n == 'front' else .18)), f ** 4 + (.02 if k == 'skirt' else 1e-4), 0) * (1 - ss((np.maximum(face['front'], face['back']) - .3) / .2) if k == 'torso' and n == 'side' else 1 - ss((-N[..., 2] - .18) / .25) if jk and k == 'shoe' and n == 'side' else 1); C += I * wt[..., None]; W += wt
    good = W > 1e-4; col = np.where(good[..., None], C / np.maximum(W, 1e-9)[..., None], 0)
    if good.mean() > .02: a = np.minimum(gb(cv2.erode(good.astype('uint8'), np.ones((3, 3), 'uint8')).astype('float32'), 1.), 1)[..., None] * good[..., None]; pad = (lambda A: np.concatenate([A[:, -w // 3:], A, A[:, :w // 3]], 1)) if g.wrap else (lambda A: A); f = pushpull(pad(col).astype('float32'), pad(cv2.erode((good & near(col, [c[o] for o in (own[:1] if k == 'torso' else own)], (40 if k == 'torso' else 60) * (1 if tl == 1 else 1.4))).astype('uint8'), np.ones((5, 5), 'uint8'))), (3, 8, 20, 48, 110)); f = f[:, w // 3:w // 3 + w] if g.wrap else f; o = col * a + f * (1 - a)
    else: o = np.broadcast_to(base, (h, w, 3)).copy()
    if tl > 1 and good.mean() > .02: a = ss(cv2.distanceTransform(good.astype('uint8'), cv2.DIST_L2, 5) / (8 * sc))[..., None]; o = col * a + f * (1 - a)   # 写した範囲の切れ目で、水彩のむらが急に終わると染みに見える。ゆっくり消す
    if jk and k == 'torso' and 'front' in q['collar']: I, m = v.get('front', x, y, z); e = (ss((-N[..., 2] - .12) / .15) * ss((y - T0 - 5) / 5) * (1 - ss((y - T0 - 78) / 12)) * (np.abs(x) < np.abs(np.array(q['jcollar']['front']['L']['end'])[0, 0])) * (gb(((I[..., 0] - I[..., 2] < 14) & (m > .9)).astype('float32'), 1.) > .5))[..., None]; throat = (e, I)   # のど元とシャツの前は、絵の画素のまま
    if tl > 1 and good.mean() > .02: o = grain(o, col, good, base, np.clip(np.maximum(face['front'], face['back']), 0, 1) if k in ('torso', 'leg') else 0 * x + 1, v.cloth(sc) if 'cap' in q and k in ('torso', 'jcollar') else None)
    if jk and k == 'sleeve': u = o.mean(-1).astype('float32'); o = o + (np.maximum(base.mean() - 7 - gb(u, 1.5), 0) * ss((T0 + 84 - y) / 24))[..., None]   # 肩の上: 横と後ろの絵の縫い目が、上を向いた面で広がって黒い穴に見えるので、布の色まで戻す
    if jk and k == 'sleeve': u = o.mean(-1).astype('float32'); u = gb(u, 1.2); o = o + (base * .9 - o) * (np.clip((base.mean() * .84 - u) / 22, 0, 1) * .7 * ss((T0 + 175 - y) / 40) * ss((N[..., 2] + .1) / .4))[..., None]   # わきの後ろ: 立ち姿の濃いひだは、腕を上げると集まって黒いかたまりに見えるので、薄くする
    if jk and k == 'sleeve' and 'armhole' in q:   # そでの付け根の縫い目。絵から写すと、上を向いた面で引きのばされるので、読んだ位置に同じ太さの線を引く。関節より下は、腕を上げるとそでに付いて動き、当て布に見えるので、消していく
        d = seam(q, x, y); gy, gx = np.gradient(cv2.GaussianBlur(d.astype('float32'), (0, 0), 1.)); d = np.abs(d) / np.maximum(np.hypot(gx, gy), .12); ln = (np.clip(.75 * sc - d + .5, 0, 1) * .8 * (1 - ss((y - q['joints']['UpperArm'][1] - 14) / 40)))[..., None]; o = o * (1 - ln) + np.array(c['line_dark'], float) * ln
    if k in ((('cuff',) if 'front' in q['collar'] else ('collar', 'cuff')) if jk else ('torso', 'collar', 'sleeve', 'cuff')): s_ = o.min(2) > base.min() - 6; o[s_] = np.minimum(o[s_], base + 2.5)   # 線のまわりのにじみで、布より白くなった画素をならす
    if k == 'torso' and 'bib' in q: o = strap(bib(o, x, y, z, N, q, c, sc), x, y, N, q, c, sc)
    if k == 'collar': o = edge(o, c['line'], 1.0 * sc)
    if k == 'skirt' and good.mean() > .1: o = pocket(o, good, x, c, sc)
    if k == 'jcollar': o = edge(o, c['line_dark'], 1.0 * sc)
    if k == 'torso' and not jk: yb = np.array(q['waistband']['rows'], float)[:, 0]; t = ss((y - (yb[0] * .4 + yb[-1] * .6)) / 3)[..., None]; o = o * (1 - t) + np.array(c['dark'], float) * t
    if k == 'waistband': d = np.minimum(np.linspace(0, 1, h), 1 - np.linspace(0, 1, h))[:, None, None]; o = o * (.93 + .07 * ss(d / .22))
    o = o + rng.normal(0, 1.1, (h, w, 1)) + (cv2.GaussianBlur(rng.normal(0, 1, (h, w)), (0, 0), 1.2) * 5)[..., None] * (1. if k == 'waistband' or k == 'ankle' and not jk else (1 - gb((good).astype('float32'), 2.))[..., None] if k in ('skirt', 'leg', 'collar') else 0.); al = None
    if k == 'cuff': o = o * 1.
    if jk and k in ('torso', 'sleeve', 'leg') and 'line_w' in q: L_ = np.r_[0, np.linalg.norm(np.diff(P.mean(1), axis=0), axis=1).cumsum()]; a = (np.clip((1.9 - np.abs(L_[int(np.argmax(P.mean(1)[:, 1]))] - np.interp((np.arange(h) + .5) / h * (len(P) - 1), np.arange(len(P)), L_))) * sc + .5, 0, 1) * .85)[:, None, None]; o = o * (1 - a) + np.array(c['line_dark'], float) * a   # すその太い線
    if k in ('palm', 'finger', 'forearm'): o = skinpaint(g, o, X, N, base, y, c)
    if k == 'forearm' and q.get('cuff_tilt'):   # シャツのそで口が、手首に落とす影
        e = np.array(q['cuff'][-2], float); d = np.array(q['cuff'][3][:2], float) - q['cuff'][0][:2]; d /= np.linalg.norm(d); t = (np.abs(x) - e[0]) * d[0] + (y - e[1]) * d[1] - q['cuff_tilt'] / 2 * np.clip((z - e[2]) / e[4], -1, 1); f = np.clip((6.5 - t) * sc * .6 + .5, 0, 1)[..., None]; o = o * (1 - f * (1 - np.array([.80, .875, .985])))
    if k in ('bow', 'bow_back'):
        p = np.array(q['bow']['front'], float) - [q['cx'], 0]; m = np.zeros((h * 2, w * 2), 'uint8'); lo = P.reshape(-1, 3).min(0)[:2]; sz = P.reshape(-1, 3).max(0)[:2] - lo; cv2.fillPoly(m, [np.rint((p - lo) / sz * [w * 2, h * 2] * 16).astype(int)], 255, cv2.LINE_AA, 4); al = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA)
        if k == 'bow_back': o = o * .72
        ed = cv2.erode((al > 127).astype('uint8'), el(5)) == 0; o[ed & (al > 0)] = o[ed & (al > 0)] * .5 + np.array(c['line_dark']) * .5
    if k == 'torso' and jk and 'front' in q['collar']: e, I = throat; o = o * (1 - e) + I * e; e = ((y < T0 + 7) * (z < 8) * (np.abs(x) < 40))[..., None]; o = np.where(e, np.where((np.abs(x) < 32)[..., None], np.array(c['skin'], float), np.array(c['shirt'], float) * [.93, .87, .87]), o); e = ((1 - ss((y - T0 - 8) / 6)) * (1 - ss((np.abs(x) - 33) / 3)) * (z < 0))[..., None]; o = o * (1 - e) + np.array(c['skin'], float) * e   # 首とえりのすき間からのぞく所は、シャツの影の色
    if k == 'torso' and jk:   # のど元: 絵ではえりに隠れて読めない所。読めたいちばん上の行の、肌の開きの幅から首の幅まで、まっすぐ続ける
        sk_ = (o[..., 2] - o[..., 0] > .6 * (c['skin'][2] - c['skin'][0])) & (o[..., 2] > 200) & (np.abs(x) < 40) & (y > T0 + 40) & (y < T0 + 48) & (z < 0); w1 = float(np.percentile(np.abs(x[sk_]), 85)) if sk_.sum() > 60 else 20.; hw_ = np.interp(y, [T0, T0 + 18, T0 + 42], [34, .5 * w1 + 11, w1]); d_ = np.abs(x) - hw_; e = np.maximum(ss((T0 + 40 - y) / 6) * (np.abs(x) < 40) * (z < 2), (y < T0 + 6) * (z < 8))[..., None]; t = np.clip(d_ * sc + .5, 0, 1)[..., None]; f = np.array(c['skin'], float) * (1 - t) + np.array(c['shirt'], float) * t; ln = (np.clip((.45 - np.abs(d_)) * sc + .5, 0, 1) * .5 * (z < 2))[..., None]; f = f * (1 - ln) + np.array(c['line'], float) * ln; o = o * (1 - e) + f * e if 'front' not in q['collar'] else o
        e = (np.arange(h)[::-1][:, None] < 1.5 * sc)[..., None]; o = np.where(e, np.array(c['line_dark'], float), o); al = 255. * (1 - inside(q, x, y) * (N[..., 2] < .2))   # すその線と、前の開き
    return o.clip(0, 255), al
def armband(gs, ims, q):
    """そでの、縫い目より内がわに出ている所は身ごろの布。いちばん近い身ごろの色を写して、縫い目の外に別の色の帯が出ないようにする"""
    from scipy.spatial import cKDTree; t = next(i for i, g in enumerate(gs) if g.kind == 'torso'); pos = lambda i: upgrid(gs[i].P, *ims[i].shape[:2], gs[i].wrap); X = pos(t); k = (np.abs(X[..., 0]) > 80) & (X[..., 1] < 400) & (ims[t][..., 3] > 200); k[:, ::2] = False; tr = cKDTree(X[k]); col = ims[t][k][:, :3]
    for i, g in enumerate(gs):
        if g.kind != 'sleeve': continue
        Y = pos(i); d = -seam(q, Y[..., 0], Y[..., 1]); m = (d > .6) & (Y[..., 1] < q['joints']['UpperArm'][1] + 50)
        if m.any(): w, j = tr.query(Y[m], k=4); e = (ss((d[m] - .6) / .5) * (1 - ss((Y[m][:, 1] - q['joints']['UpperArm'][1] - 10) / 40)))[:, None]; w = 1 / (w + .2); ims[i][..., :3][m] = ims[i][..., :3][m] * (1 - e) + (col[j] * (w / w.sum(1)[:, None])[..., None]).sum(1) * e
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
def strap(o, x, y, N, q, c, sc, clean=None):
    """肩ひも。肩の上は、前の絵にも後ろの絵にもほとんど写らない。前と後ろで読んだひものふちをまっすぐのばし、上を通してつなぐ。clean（0 = シャツの所）を渡すと、肩ひもの外に残った暗い切れ端も、まわりのシャツの色で埋める（project.py 用）"""
    D = np.full(y.shape, 1e3); got = 0; t0, bt = q['torso']['rows'][0][0], q['bib']['top']; up = ss(((np.where(N[..., 2] < 0, .62, .84) if clean is not None else .70) - np.abs(N[..., 2])) / .14) * (y < bt - 16)
    for sg in (1, -1):
        E = []
        for nz, y0, y1 in ((-1, t0 + 12, bt - 8), (1, t0 + 12, bt + 60)):
            m = near(o, [c['green']], 34) & (N[..., 2] * nz > .56) & (y > y0) & (y < y1) & (x * sg > 20); r = np.floor(y[m]).astype(int); a = x[m] * sg; ys = [v for v in np.unique(r) if (r == v).sum() > 20]
            if len(ys) < 8: break
            E.append([np.polyfit(ys, [np.percentile(a[r == v], p) for v in ys], 1) for p in (1, 99)])
        if len(E) < 2: continue
        s = ss((N[..., 2] + .5)); lo, hi = [np.polyval(E[0][i], y) * (1 - s) + np.polyval(E[1][i], y) * s for i in (0, 1)]; d = np.minimum(x * sg - lo, hi - x * sg) + .7; D = np.where(x * sg > 0, -d, D); got += 1; rng = np.random.default_rng(4); fuzz = (cv2.GaussianBlur(rng.normal(0, 1, y.shape), (0, 0), 1.6) * 7)[..., None]; k = near(o, [c['green']], 26) & (y < bt - 8); g = np.median(o[k], 0) + fuzz
        inn = np.clip(d * sc + .5, 0, 1)[..., None]; ln = np.clip((.75 - np.abs(d)) * sc + .5, 0, 1)[..., None] * .85; w = np.array(c['shirt'], float) + fuzz * .3; keep = near(o, [c['green']], 40)[..., None] | (o.max(-1, keepdims=True) < np.array(c['shirt']).min() - 40); j = np.where(keep if clean is None else keep | (o.max(-1, keepdims=True) < np.array(c['shirt']).max() - 30), w, o); m = g * inn + j * (1 - inn); m = m * (1 - ln) + np.array(c['line_dark'], float) * ln; use = (up * (x * sg > 0) * (d > -6))[..., None]; o = o * (1 - use) + m * use
    if clean is not None and got == 2:
        s = clean == 0; b = cv2.dilate((s & (D > 2.) & (o.max(-1) < 178)).astype('uint8'), el(int(3 * sc) | 1)) > 0; b &= s & (D > 1.2); k = s & (D > 5) & ~b; f = pushpull(np.where(k[..., None], o, 0).astype('float32'), k.astype('uint8'), (3, 8, 20, 48, 110)); a = gb(b.astype('float32'), .8)[..., None] * (s & (D > 1.))[..., None]; o = o * (1 - a) + f * a
    return o
def grain(o, col, good, base, f, tex=None):
    """水彩の布: 写せなかった所に、いちばん近い写せた所の紙のむらを折り返して足す。横を向いた面では、絵のふちの暖かい光を布の色に戻す"""
    h, w = good.shape; gd = cv2.erode(good.astype('uint8'), np.ones((9, 9), 'uint8')) > 0; g4 = gd.astype('float32'); hi = np.where(gd[..., None], (col - gb(col * g4[..., None], 5.) / np.maximum(gb(g4, 5.), .05)[..., None]).clip(-16, 16), 0); hi *= 1 - np.minimum(gb(cv2.dilate((gb(hi.mean(-1).astype('float32'), 1.5) < -5).astype('uint8'), el(13)).astype('float32'), 4.) * 1.5, 1)[..., None]; i = np.arange(w); d = np.zeros_like(o)
    for r in range(h):
        e = np.flatnonzero(gd[r])
        if len(e) < 12: continue
        j = np.searchsorted(e, i).clip(1, len(e) - 1); n = np.where(i - e[j - 1] < e[j] - i, e[j - 1], e[j]); d[r] = hi[r, np.abs(2 * n - i).clip(0, 2 * w - 2) % w]
    for s in (61, -83, 149, -211):   # 線をよけて空いた所と、折り返しても届かない所は、となりの布のむらでうめる
        e = np.abs(d).max(-1) < .3; d = np.where(e[..., None], np.roll(d, s, 1), d)
    if tex is not None: H, W_ = tex.shape[:2]; m = lambda n, N: np.abs((np.arange(n) + N) % (2 * N) - N).clip(0, N - 1); d = tex[m(h, H)][:, m(w, W_)] / .85   # 後ろの絵の無地の所から取った水彩のむらを、折り返して敷く
    o = o + d * ((1 - gb(g4, 1.5)) * (.15 + .85 * ss((f - .25) / .4)))[..., None]; t = float(base[0] - base[2]) - 12; e = np.clip((t - (o[..., 0] - o[..., 2])) / 2, 0, 60) * (1 - ss((f - .55) / .3)); o = o + np.stack([e, 0 * e, -e], -1); u = np.maximum(gb(o.mean(-1).astype('float32'), 4.) - base.mean() - 6, 0) * (1 - ss((f - .5) / .3)); return o - u[..., None]
def skinpaint(g, o, X, N, base, y, c):
    """手: skin colorに、手のひら側のうすい赤み、つめ、指のまた"""
    h, w = o.shape[:2]; L = lambda *v: np.array(v, float); s_ = .5 * ss((np.abs(N[..., 1]) * .4 + np.clip(-N[..., 0] * g.sg, 0, 1) * .8 - .3) / .5)[..., None]; warm = base * L(.90, .93, .985); p = base * (1 - s_) + warm * s_ + np.random.default_rng(2).normal(0, 1.1, (h, w, 1))
    if 'palm' in c: t = ss((-N[..., 0] * g.sg - .3) / .16) * (ss((upgrid(np.repeat(np.linspace(0, 1, len(g.P))[:, None], g.P.shape[1], 1)[..., None], h, w, True).reshape(h, w) / g.fa - .98) / .4) if g.kind == 'forearm' else 1.); p = p * (1 - .85 * t[..., None] * (1 - L(*c['palm'])))   # 手のひら側の影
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
