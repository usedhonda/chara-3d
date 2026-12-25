"""見えている面へ、その向きの絵をそのまま写す（body.json の "project" があるとき、build.py が bake.py の代わりに使う）。
部品の形を絵ごとの向きで描いて奥行きの表を作り、その絵に本当に写っている点だけ色を取る。布の色では選ばないので、ポケットのふち・ボタン・帯の縫い目が残る。
腕にかくれる体の横は、全身の一周動画の斜めのコマで埋める。どの絵にも写らない所だけ、近くの色を広げる。
"project": {"film": 全身の動画, "angles": turn.py が書いた angles.npz}。動画が無ければ正面・横・後ろの3枚だけで写す"""
import os, sys, cv2, numpy as np, numba as nb
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)) + '/../head']
from common import pushpull, gb, el
from shape import ss, normals
import bake as BK
FILM = (30, 45, 60, 75, 105, 120, 135, 150, 210, 225, 240, 255, 270, 285, 300, 315, 330); W0, H0, U0 = 1024, 1536, 512   # 奥行きの表の大きさ（体の画素）と、真ん中の列
MARGIN = dict(torso=3.2, collar=2.4, sleeve=3.4, cuff=3., leg=4.5, skirt=3.5, waistband=3., shoe=2., sole=1.6)   # 絵の輪郭線を写さないよう、ふちから内がわへ空ける幅
SCALE = dict(torso=4., collar=4., sleeve=3., cuff=3.4, leg=2.4, skirt=2.8, waistband=3., shoe=3., sole=2.)
KINDS = tuple(SCALE)

@nb.njit(cache=True)
def raster(U, D, T, ids, Z, I):
    """U: 画面の点, D: 手前ほど小さい奥行き"""
    h, w = Z.shape
    for t in range(len(T)):
        a, b, c = T[t]; x0, y0, x1, y1, x2, y2 = U[a, 0], U[a, 1], U[b, 0], U[b, 1], U[c, 0], U[c, 1]; A = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(A) < 1e-9: continue
        for y in range(max(int(np.ceil(min(y0, y1, y2))), 0), min(int(np.floor(max(y0, y1, y2))) + 1, h)):
            for x in range(max(int(np.ceil(min(x0, x1, x2))), 0), min(int(np.floor(max(x0, x1, x2))) + 1, w)):
                p = ((x1 - x) * (y2 - y) - (x2 - x) * (y1 - y)) / A; q = ((x2 - x) * (y0 - y) - (x0 - x) * (y2 - y)) / A; r = 1 - p - q
                if p < -1e-6 or q < -1e-6 or r < -1e-6: continue
                d = p * D[a] + q * D[b] + r * D[c]
                if d < Z[y, x]: Z[y, x] = d; I[y, x] = ids[t]

def group(g):
    if g.kind in ('skirt', 'waistband'): return 'apron'
    if g.kind in ('shoe', 'sole'): return 'shoe' + str(g.sg)
    return g.kind + (str(g.sg) if g.sg else '')

class Cam:
    """1つの向き。画素の位置 = ((u + ox) * k + kx, (y + oy) * k)。u は画面の横（体の画素、真ん中が0）"""
    def __init__(s, name, deg, im, mask, k, ox, oy=0., flip=False, S=2, kx=0.): s.name, s.deg, s.im, s.mask, s.k, s.ox, s.oy, s.flip, s.S, s.kx = name, deg, im, mask, k, ox, oy, flip, S, kx; t = np.radians(deg); s.c, s.s = np.cos(t), np.sin(t); s.dt = {}; s.gain = None; s.main = name in ('front', 'side', 'back', 'mirror')
    def view(s, P): return P[..., 0] * s.c + P[..., 2] * s.s, P[..., 1], P[..., 2] * s.c - P[..., 0] * s.s
    def pix(s, u, y): return (((-u if s.flip else u) + s.ox) * s.k + s.kx).astype('float32'), ((y + s.oy) * s.k + s.kx).astype('float32')
    def depth(s, parts):
        s.Z, s.I = np.full((H0 * s.S, W0 * s.S), 1e9, 'float32'), np.full((H0 * s.S, W0 * s.S), -1, np.int32)
        for i, (V, T) in enumerate(parts): u, y, d = s.view(V); raster(np.stack([(u + U0) * s.S, y * s.S], 1).astype('float64'), d.astype('float64'), T.astype(np.int64), np.full(len(T), i, np.int32), s.Z, s.I)
        s.Ze = cv2.erode(s.Z, np.ones((3, 3)))
    def lit(s):
        """腕やそで（明るくて幅のある所）。暗い布には写さない。細いふち取りは残す"""
        if 'lit' not in s.dt: m = (s.im.max(2) > 150).astype('uint8') * (s.mask > .5).astype('uint8'); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, el(int(13 * s.k) | 1)); s.dt['lit'] = cv2.dilate(m, el(int(17 * s.k) | 1)).astype('float32')
        return s.dt['lit']
    def dim(s):
        """明るい布に写してはいけない、暗くて幅のある所（前掛け）"""
        if 'dim' not in s.dt: m = (s.im.max(2) < 135).astype('uint8') * (s.mask > .5).astype('uint8'); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, el(int(9 * s.k) | 1)); s.dt['dim'] = cv2.dilate(m, el(int(9 * s.k) | 1)).astype('float32')
        return s.dt['dim']
    def tint(s, c):
        """首のリボンなど、下の布に写してはいけない小物の色"""
        if 'tint' not in s.dt: ab = lambda v: cv2.cvtColor((np.asarray(v, 'float32').reshape(1, -1, 3) if np.ndim(v) == 1 else v.astype('float32')) / 255, cv2.COLOR_BGR2LAB)[..., 1:]; a, b = ab(s.im), ab(np.array(c, 'float32'))[0, 0]; m = ((a * (b / np.linalg.norm(b))).sum(-1) > np.linalg.norm(b) * .55).astype('uint8') * (s.mask > .5).astype('uint8'); s.dt['tint'] = cv2.dilate(m, el(int(7 * s.k) | 1)).astype('float32')
        return s.dt['tint']
    def edge(s):
        if 'edge' not in s.dt: s.dt['edge'] = (cv2.distanceTransform((s.mask > .5).astype('uint8'), cv2.DIST_L2, 5) / s.k).astype('float32')
        return s.dt['edge']
    def rim(s, grp, name):
        if name not in s.dt: s.dt[name] = (cv2.distanceTransform(np.r_[grp == name, False][s.I].astype('uint8'), cv2.DIST_L2, 5) / s.S).astype('float32')
        return s.dt[name]
    def color(s, x, y):
        c = cv2.remap(s.im, x, y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).clip(0, 255); return c if s.gain is None else (c * s.gain[0] + s.gain[1]).clip(0, 255)
    def look(s, grp, g, P, N, tol=4.):
        """色, 見えているか, 向き合う強さ, ふちからの距離, 暗い布に写してよいか"""
        u, y, d = s.view(P); a, b = ((u + U0) * s.S).astype('float32'), (y * s.S).astype('float32'); Z = cv2.remap(s.Ze, a, b, cv2.INTER_NEAREST, borderValue=1e9); r = cv2.remap(s.rim(grp, group(g)), a, b, cv2.INTER_LINEAR); f = -s.view(N * [1, 0, 1])[2]; f = np.abs(f) if getattr(g, 'two', False) and g.kind != 'skirt' else f
        x, y = s.pix(u, y); return s.color(x, y), d <= Z + tol, f, np.minimum(r, cv2.remap(s.edge(), x, y, cv2.INTER_LINEAR)), cv2.remap(s.dim() if g.kind in ('sleeve', 'cuff', 'collar') else s.lit(), x, y, cv2.INTER_NEAREST) == 0

class Stage:
    def __init__(s, gs, q, v, base, occ=()):
        """gs: 体の部品, v: bake.Views, occ: 影になるだけの部品（頭と髪）[(V, T)]"""
        s.q, s.v = q, v; s.grp = np.array([group(g) for g in gs] + ['head'] * len(occ)); parts = []
        for g in gs:
            T = g.T
            if hasattr(g, 'outline'): C = g.V[T].mean(1)[:, :2]; T = T[[cv2.pointPolygonTest(g.outline.astype('float32').reshape(-1, 1, 2), (float(a), float(b)), False) >= 0 for a, b in C]]   # 切り抜く板は、輪郭の中だけを影にする
            parts.append((g.V, T))
        parts += list(occ); kx = lambda k: (k - 1) / 2; s.cams = [Cam('front', 0, v.im['front'], v.mask['front'], v.upf, q['cx'], kx=kx(v.upf)), Cam('side', 90, v.im['side'], v.mask['side'], v.up, q['z0'], kx=kx(v.up)), Cam('back', 180, v.im['back'], v.mask['back'], v.up, q['back_cx'], kx=kx(v.up))]
        p = q['project'] if isinstance(q['project'], dict) else {}; film = os.path.join(base, p['film']) if p.get('film') else None
        if film and os.path.exists(film): s.film(film, os.path.join(base, p['angles']), parts)
        else: s.cams.append(Cam('mirror', 270, v.im['side'], v.mask['side'], v.up, q['z0'], flip=True, kx=kx(v.up)))   # 右の横は、左の横の絵を裏返して使う
        for c in s.cams: hasattr(c, 'Z') or c.depth(parts)
        s.match(gs); r = next((g for g in gs if g.name == 'ribbon'), None); s.rib = None
        if r is not None: m = np.zeros((H0, W0), 'uint8'); cv2.fillPoly(m, [np.rint(r.outline + [U0, 0]).astype(int)], 1); m = cv2.erode(m, el(7)); y, x = np.nonzero(m); c = s.cams[0]; p = c.color(*[t[None] for t in c.pix(x - U0, y)])[0]; s.rib = np.median(p, 0); lab = cv2.cvtColor((s.rib.reshape(1, 1, 3) / 255).astype('float32'), cv2.COLOR_BGR2LAB)[0, 0]; s.rib = s.rib if np.hypot(*lab[1:]) > 22 else None   # 色のうすい小物は、色では分けない
    def film(s, mov, ang, parts):
        """全身の動画のコマを、体の座標に合わせる。大きさは正面のコマ、横の位置は輪郭どうしの重なりから解く"""
        import importlib.util as iu; e = iu.spec_from_file_location('body_prep', os.path.dirname(os.path.abspath(__file__)) + '/prep.py'); m_ = iu.module_from_spec(e); e.loader.exec_module(m_); mask, TOP, GROUND = m_.mask, m_.TOP, m_.GROUND   # head/prep.py と名前が同じなので、場所で選ぶ
        z = np.load(ang); a = np.asarray(z['a'] if 'a' in z else z[z.files[0]], float).ravel(); v = cv2.VideoCapture(mov)
        def frame(i): v.set(1, int(i)); return v.read()[1]
        m0 = mask(frame(0))[0]; y = np.flatnonzero(m0.sum(1) > 2); k = np.ptp(y) / (GROUND - TOP); oy = y[0] / k - TOP; hd = np.flatnonzero(m0[int(y[0] + .02 * np.ptp(y)):int(y[0] + .12 * np.ptp(y))].any(0)); cx = (hd[0] + hd[-1]) / 2 / k; L = []
        for t in FILM:
            i = int(np.abs((a - t + 180) % 360 - 180).argmin()); f = frame(i); d = abs((a[i] - t + 180) % 360 - 180)
            if d > 6: continue
            m = mask(f)[0]; c = Cam(f'film{t}', float(a[i]), f.astype('float32'), cv2.erode(m.astype('uint8'), el(3)).astype('float32'), k, cx, oy, S=1); c.depth(parts); L.append(c); q_ = cv2.warpAffine(m.astype('float32'), np.float32([[1 / k, 0, U0 - cx], [0, 1 / k, -oy]]), (W0, H0)) > .5; b = c.I >= 0; r = slice(300, 1180); c.off = min(range(-30, 31), key=lambda e: (np.roll(q_[r], -e, 1) ^ b[r]).sum())
        M = np.array([[c.c, c.s, 1.] for c in L]); o = np.array([c.off for c in L], float); w = np.ones(len(L))
        for _ in range(12): e = np.linalg.lstsq(M * w[:, None], o * w, rcond=None)[0]; w = 1 / np.sqrt(np.maximum(np.abs(M @ e - o), 1.))
        for c, d in zip(L, M @ e): c.ox += d
        s.cams += L; print(f'Film frames used for hidden areas: {len(L)}, position fit error up to {np.abs(M @ e - o).max():.0f} px')
    def match(s, gs):
        """横・後ろ・動画の色を、正面の絵にそろえる。明るい布と暗い布の代表の色を通る直線で（場所どうしの組で合わせると、少しのずれで大きく狂う）"""
        G = [g for g in gs if g.kind in ('torso', 'skirt', 'leg', 'sleeve')]; c_ = s.q['colors']; D = {}
        for c in s.cams:
            R = [[], []]
            for g in G:
                h, w = [int(x) for x in np.array(g.P.shape[:2]) * 3]; P = BK.upgrid(g.P, h, w, g.wrap); N = BK.upgrid(normals(g).reshape(g.P.shape), h, w, g.wrap); im = c.im; c.im = s.soft(c); C, vis, f, d, l = c.look(s.grp, g, P, N); c.im = im; k = vis & (f > .55) & (d > 6); u = C.max(-1)
                for i, m in ((0, k & (g.kind == 'sleeve') & (u > 170)), (1, k & l & (g.kind != 'sleeve') & (u < 135))): R[i].append(C[m])
            D[c.name] = [np.concatenate(r) if sum(map(len, r)) > 60 else None for r in R]
        def fit(names):
            a, b = [[D[n][i] for n in names if D[n][i] is not None] for i in (0, 1)]; ref = D['front']
            if not a or not b or ref[0] is None or ref[1] is None: return None
            a, b = np.median(np.concatenate(a), 0), np.median(np.concatenate(b), 0); A, B = np.median(ref[0], 0), np.median(ref[1], 0); k = np.clip((A - B) / np.maximum(a - b, 20), .75, 1.3); return k.astype('float32'), (B - b * k).astype('float32')
        for names in (['side'], ['mirror'], ['back'], [c.name for c in s.cams if not c.main]):
            if names and names[0] in D:
                r = fit(names)
                for c in s.cams:
                    if c.name in names: c.gain = r
                print('Color match', names[0] if len(names) == 1 else 'film', 'skipped' if r is None else f'gain {r[0].round(2)} offset {r[1].round(1)}')
    def lift(s, g, one, P, N, M):
        """横に走る線（ポケットのふち）が向きごとの絵で数画素ずれて段になるので、正面に近い向きから順に、高さを合わせる"""
        P, N = P[::3, ::3], N[::3, ::3]; o, W, R = 0., 0., {}
        for c in sorted(s.cams, key=lambda c: abs((c.deg + 180) % 360 - 180)):
            best = (1e9, 0)
            if c.name != 'front':
                for e in range(-14, 15) if len(R) else ():
                    C, k, f = one(c, P + [0, e, 0], N, M); m = (k > .5) & (f > .3) & (W > .3)
                    if m.sum() > 400: v = np.abs(C - o / np.maximum(W, 1e-6)[..., None]).max(-1)[m].mean() + .05 * abs(e); best = min(best, (v, e))
            C, k, f = one(c, P + [0, best[1], 0], N, M); w = k * ss((f - .3) / .3) * f ** 4; o = o + C * w[..., None]; W = W + w; R[c.name] = float(best[1])
        return R
    def soft(s, c): c.dt['soft'] = c.dt['soft'] if 'soft' in c.dt else gb(c.im, 2.5 * c.k); return c.dt['soft']
    def bake(s, g):
        """1つの部品の絵と、写せた所"""
        q = s.q; sc = SCALE[g.kind]; P0 = g.P; du = np.linalg.norm(np.diff(np.concatenate([P0, P0[:, :1]], 1) if g.wrap else P0, axis=1), axis=2).sum(1).max(); dv = np.linalg.norm(np.diff(P0, axis=0), axis=2).sum(0).max(); h, w = [int(np.clip(x * sc, 12, 2000)) for x in (dv, du)]; P = BK.upgrid(P0, h, w, g.wrap); N = BK.upgrid(normals(g).reshape(P0.shape), h, w, g.wrap); N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-6); dark = g.kind in ('skirt', 'leg', 'waistband')
        def one(c, P, N, M):
            P = P + [0, dy.get(c.name, 0.), 0]; C, vis, f, d, l = c.look(s.grp, g, P, N, 4. if c.main else 5.); k = vis * np.clip((d - M - (0 if c.main else 2.)) / 1.5, 0, 1); k = k * l if (dark and c.name != 'front') or g.kind in ('sleeve', 'cuff', 'collar') else k
            if s.rib is not None and g.kind in ('collar', 'torso'): k = k * (cv2.remap(c.tint(s.rib), *c.pix(*c.view(P)[:2]), cv2.INTER_NEAREST) == 0) if g.kind == 'collar' else k * ((cv2.remap(c.tint(s.rib), *c.pix(*c.view(P)[:2]), cv2.INTER_NEAREST) == 0) | (s.cls(g, P) > 0))
            if g.kind == 'collar': k = k * (cv2.erode(C.min(-1).astype('float32'), el(5)) > 118)
            if g.kind in ('shoe', 'sole'): k = k * (C[..., 2] - C[..., 0] < 34)
            return C, k, np.maximum(f, 0)
        def mix(L, p, lo, hi):   # 重ね合わせと、確かさ（0〜1）
            if not L: return np.zeros((h, w, 3)), np.zeros((h, w))
            W = np.stack([k * ss((f - lo) / (hi - lo)) * np.maximum(f, .02) ** p for _, k, f in L]); T = W.sum(0); return (np.stack([c for c, _, _ in L]) * W[..., None]).sum(0) / np.maximum(T, 1e-9)[..., None], np.stack([k * ss((f - lo) / (hi - lo)) for _, k, f in L]).max(0)
        # そでのボタンは横の絵からだけ取る（正面と横の両方から取ると二重になる）
        M = MARGIN[g.kind]; dy = {}; dy = s.lift(g, one, P, N, M) if g.kind == 'skirt' else dy; M_ = np.where(s.cls(g, P) == 0, 7., 5.) if g.kind == 'torso' else M; A = [one(c, P, N, M_) for c in s.cams if c.main]; A[0] = (A[0][0], A[0][1], A[0][2] * (.6 if g.kind in ('sleeve', 'cuff') else 1.12)); B = [one(c, P, N, M) for c in s.cams if not c.main]; ca, ka = mix(A, 7, .24, .46); n_ = [c.name for c in s.cams if not c.main]; own = lambda t: [b for n, b in zip(n_, B) if (n in ('film45', 'film135', 'film225', 'film315')) == t]; cb, kb = mix(B, 12, .5, .72) if g.kind != 'skirt' else mix(own(True), 12, .3, .5)
        if g.kind == 'skirt': cc, kc = mix(own(False), 12, .5, .72); kc = kc * (1 - kb); cb = (cb * kb[..., None] + cc * kc[..., None]) / np.maximum(kb + kc, 1e-9)[..., None]; kb = kb + kc   # 使うコマが多いほど、横に走る線の段が増える
        kb = kb * (1 - ka); T = ka + kb; col = (ca * ka[..., None] + cb * kb[..., None]) / np.maximum(T, 1e-9)[..., None]
        if g.kind in ('leg', 'sleeve', 'cuff', 'shoe', 'sole') and g.wrap:   # 手足の内がわはどの向きからも写らない。外がわの絵を裏返して使う
            fl = np.array([-1., 1, 1]); cx = P[..., 0].mean(1)[:, None, None] * np.array([2., 0, 0]); t = (N[..., 0] * g.sg < 0)[..., None]; Q, R = np.where(t, P * fl + cx, P), np.where(t, N * fl, N); cm, km = mix([one(c, Q, R, M) for c in s.cams if c.name == ('side' if g.sg > 0 else 'mirror') or c.name in (('film105', 'film75') if g.sg > 0 else ('film270', 'film255', 'film285'))], 7, .24, .46); km = km * (1 - np.minimum(T, 1)); col = (col * T[..., None] + cm * km[..., None]) / np.maximum(T + km, 1e-9)[..., None]; T = T + km
        good = T > .02; a = np.clip(T, 0, 1); a = np.minimum(a, gb(good.astype('float32'), 1.))[..., None] * good[..., None]; o = np.zeros((h, w, 3)); pad = (lambda A: np.concatenate([A[:, -(w // 3):], A, A[:, :w // 3]], 1)) if g.wrap else (lambda A: A); cl = s.cls(g, P); base = np.array(q['colors'][dict(torso='shirt', collar='shirt', sleeve='shirt', cuff='shirt', leg='dark', shoe='shoe', sole='shoe').get(g.kind, 'green')], float)
        for i in np.unique(cl):   # 写らなかった所は、同じ布の近くの色を広げる
            m = cl == i; b = np.array(q['colors'][('shirt', 'green', 'green')[i]], float) if g.kind == 'torso' else base; k = good & (cv2.erode(m.astype('uint8'), el(5)) > 0) & (np.abs(gb(col, 1.) - b).max(-1) < 60)
            if k.sum() < 60: F = np.broadcast_to(b, o.shape)
            else: F = pushpull(pad(np.where(k[..., None], col, 0)), pad(cv2.erode(k.astype('uint8'), np.ones((3, 3), 'uint8'))), (3, 8, 20, 48, 110)); F = F[:, (F.shape[1] - w) // 2:][:, :w]
            o[m] = (col * a + F * (1 - a))[m]
        if g.kind == 'torso' and 'bib' in q: o = BK.strap(o, P[..., 0], P[..., 1], N, q, q['colors'], sc, cl + 9 * (gb((cl == 1).astype('float32'), 1.5 * sc) > .02) * (cl == 0))
        if g.kind == 'skirt':   # 開いた布のふち: 裏返した輪郭線が出ないので、絵に線を引く
            d = np.minimum(np.linalg.norm(P - P[-1:], axis=2), np.minimum(np.linalg.norm(P - P[:, :1], axis=2), np.linalg.norm(P - P[:, -1:], axis=2))); e = np.clip(2. - d, 0, 1)[..., None] * .9; o = o * (1 - e) + np.array(q['colors']['line_dark'], float) * e
        return o.clip(0, 255), good, P, N
    def card(s, g, sc=4.):
        """結び目やリボンの板: 正面の絵の画素を、なぞった輪郭で切り抜く。うらの板は同じ色を暗くする。ふちに残る下の布の色は、輪郭線の色でかくす"""
        P = g.P; h, w = [int(x * sc) for x in (np.ptp(P[..., 1]), np.ptp(P[..., 0]))]; X = BK.upgrid(P, h, w, False); c = s.cams[0]; u, y, _ = c.view(X); o = c.color(*c.pix(u, y)); lo, sz = P.reshape(-1, 3).min(0)[:2], np.ptp(P.reshape(-1, 3), 0)[:2]; m = np.zeros((h * 2, w * 2), 'uint8'); cv2.fillPoly(m, [np.rint((g.outline - lo) / sz * [w * 2, h * 2] * 16).astype(int)], 255, cv2.LINE_AA, 4); al = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA); d = cv2.distanceTransform((al > 127).astype('uint8'), cv2.DIST_L2, 5) / sc; k = d > 3; ln = np.percentile(o[k], 6, axis=0) * .8 if k.any() else np.array(s.q['colors']['line_dark'], float); e = np.clip((1.5 - d) / .5, 0, 1)[..., None]; o = o * (1 - e) + ln * e
        if g.kind == 'bow_back': o = o * .62
        return o.clip(0, 255), al.astype('float32')
    def cls(s, g, P):
        """見えない所の色を足す時に、混ぜてはいけない布どうしを分ける番号（0 シャツ, 1 胸当て, 2 帯の下）"""
        x, y, z = np.moveaxis(P, -1, 0); o = np.zeros(x.shape, int); q = s.q
        if g.kind == 'torso' and 'bib' in q: o[(y > q['bib']['top'] - 6) & (z < np.interp(y, *np.array(q['bib']['edge'], float).T))] = 1; o[y > q['waistband']['rows'][0][0] - 1.5] = 2
        return o
