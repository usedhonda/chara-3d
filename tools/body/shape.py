"""記入表（body.json）から体の形を作る。どの部品も「行×列」の格子 G。座標は全身の絵の画素（X 本人の左＋、y 下＋、z 奥＋）"""
import numpy as np, cv2
from scipy.interpolate import PchipInterpolator, CubicSpline
ss = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
def sup(t, n): c, s = np.cos(t), np.sin(t); return np.sign(s) * np.abs(s) ** (2 / n), np.sign(c) * np.abs(c) ** (2 / n)
def tri(nv, nu, wrap): i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu if wrap else nu - 1), indexing='ij'); p = i * nu + j; q = i * nu + (j + 1) % nu; return np.concatenate([np.stack([p, p + nu, q], -1).reshape(-1, 3), np.stack([q, p + nu, q + nu], -1).reshape(-1, 3)])
class G:
    def __init__(s, name, P, wrap=True, **k): s.name, s.P, s.wrap = name, np.asarray(P, float), wrap; s.kind = name; s.sg = 0; s.two = False; s.__dict__.update(k)
    @property
    def V(s): return s.P.reshape(-1, 3)
    @property
    def T(s): t = tri(*s.P.shape[:2], s.wrap); return t[:, ::-1] if getattr(s, 'flip', False) else t
    def out(s, c=None):   # 表の向きを外にそろえる
        n = normals(s); c = np.repeat(s.P.mean(1), s.P.shape[1], 0) if c is None else c; s.flip = bool(((s.V - c) * n).sum() < 0); return s
def normals(g): V, T = g.V, g.T; f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); n = np.zeros_like(V); [np.add.at(n, T[:, k], f) for k in range(3)]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
def dense(rows, step):
    """行の表を、なめらかにつないで細かくする。1列目が高さ"""
    r = np.array(rows, float); n = max(int(np.ceil((r[-1, 0] - r[0, 0]) / step)), 2); y = np.unique(np.r_[np.linspace(r[0, 0], r[-1, 0], n + 1)]); return np.c_[y, np.stack([PchipInterpolator(r[:, 0], r[:, k])(y) for k in range(1, r.shape[1])], 1)]
def ring(y, hw, zf, zb, n, th, grow=0., zs=None): a, b = sup(th, n); zs = (zf + zb) / 2 if zs is None else zs; return np.stack([(hw + grow) * a, np.full(len(th), y), np.where(b > 0, zs + (zf - grow - zs) * b, zs + (zb + grow - zs) * -b)], 1)
TH = lambda nu: np.linspace(0, 2 * np.pi, nu, endpoint=False) - np.pi   # 列0 = 真後ろ。継ぎ目が後ろに来る
def torso(q):
    fine = 'top_n' in q; r = dense(q['rows'], 3 if fine else 5); th = TH(160 if fine else 80); nt, y1, y2 = q.get('top_n', [q['n'], 0, 1]); P = [ring(*v, nt + (q['n'] - nt) * float(ss((v[0] - y1) / (y2 - y1))), th) for v in r]   # 肩の高さでは断面を丸くする。角ばったままだと、ななめで前後の角が張り出す
    if q.get('front_p'):   # 胸の上のほうは箱にせず、真ん中が高く肩へ向けて下がる面にする [丸さ, ここまで, ここで元へ]
        p0, u0, u1 = q['front_p']
        for p, v in zip(P, r): k = 1 - ss((v[0] - u0) / (u1 - u0)); zs = (v[2] + v[3]) / 2; a = np.clip(np.abs(p[:, 0]) / v[1], 0, 1); m = p[:, 2] < zs; e = p0 + (q['n'] - p0) * (1 - k); p[m, 2] = zs + (v[2] - zs) * ((1 - a ** e) ** (1 / e))[m]
    if q.get('drop'):   # 首の付け根は、横（肩）が高く、前（のど）が低い
        for p, v in zip(P, r): zc = (v[2] + v[3]) / 2; p[:, 1] += q['drop'][0] * (1 - ss((v[0] - r[0, 0]) / (q['drop'][1] - r[0, 0]))) * np.clip((zc - p[:, 2]) / max(zc - v[2], 1), 0, 1) ** 1.5
    if q.get('hem_dip'):   # 上着のすそは、前と後ろの真ん中が低い弧
        for p, v in zip(P, r): p[:, 1] += q['hem_dip'] * ss((v[0] - r[-1, 0] + 60) / 60) * (1 - np.clip(p[:, 0] / v[1], -1, 1) ** 2)
    P = [P[0] * [.2, 1, .2] + [0, -2, 0], P[0] * [.6, 1, .6] + [0, -1.5, 0]] + P; return G('torso', P).out()
def band(q): th = TH(80); r = np.array(q['rows'], float); return G('waistband', [ring(*v, q['n'], th) for v in r]).out()
def collar_traced(q):
    """えり: 後ろは角度の表、前は絵からなぞった線（左右別々）。列は本人の左の前のはし → 後ろ → 右の前のはし"""
    def even(p, n): p = np.array(p, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; t = np.linspace(0, d[-1], n); return np.stack([np.interp(t, d, p[:, k]) for k in range(3)], 1)
    side = []; m = 7; s = np.linspace(0, 1, m)
    for e, sg in (('L', 1), ('R', -1)):
        F = q['front'][e]; B = [np.array([v[k] for v in F.get('rows', q['rows'])], float) for k in (1, 2)]; n = 9; A = [np.r_[B[0], even(F['neck'] + F['end'][:1], n)], np.r_[B[1], even(F['outer'] + F['end'][-1:], n)]]; d = np.r_[0, np.cumsum(.5 * sum(np.linalg.norm(np.diff(a, axis=0), axis=1) for a in A))]; t = np.linspace(0, d[-1], 56); f, g = [PchipInterpolator(d, a)(t) for a in A]; P = f[None] * (1 - s)[:, None, None] + g[None] * s[:, None, None]; c = P - [0, 0, 6]; bl = 1 - ss((t - .55 * d[-1]) / (.4 * d[-1])); P = P + c * [1, 0, 1] / np.maximum(np.hypot(c[..., 0], c[..., 2]), 1)[..., None] * (q.get('bulge', 1.2) * np.sin(np.pi * s))[:, None, None] * bl[None, :, None]
        E = np.array(F['end'], float); r = np.r_[0, np.cumsum(np.linalg.norm(np.diff(E, axis=0), axis=1))]; r /= r[-1]; off = np.stack([np.interp(s, r, E[:, k]) for k in range(3)], 1) - P[:, -1]; P = P + off[:, None] * (ss((t - .72 * d[-1]) / (.28 * d[-1])) ** 1.5)[None, :, None]; side.append(P * [sg, 1, 1])
    P = np.concatenate([side[0][:, ::-1], side[1][:, 1:]], 1); return G('collar', P[:, ::-1], False, two=True, traced=True)
def collar(q):
    if 'front' in q: return collar_traced(q)
    r = np.array(q['rows'], object); a = np.array([v[0] for v in q['rows']], float)[::-1]; top = np.array([v[1] for v in q['rows']], float)[::-1]; bot = np.array([v[2] for v in q['rows']], float)[::-1]; a = np.r_[a, 360 - a[::-1][1:]]; m = lambda p: np.concatenate([p, (p * [-1, 1, 1])[::-1][1:]]); t = np.unique(np.r_[np.linspace(a[0], a[-1], 91), a]); f, g = PchipInterpolator(a, m(top))(t), PchipInterpolator(a, m(bot))(t); s = np.linspace(0, 1, 7)[:, None, None]; P = f * (1 - s) + g * s; c = P - [0, 0, 6]; P = P + c * [1, 0, 1] / np.maximum(np.hypot(c[..., 0], c[..., 2]), 1)[..., None] * q.get('bulge', 1.2) * np.sin(np.pi * s); return G('collar', P[:, ::-1], False, two=True, ang=t[::-1])
def skirt(q):
    """後ろが開いたエプロン。行: 高さ, 外の幅, 前, 後ろのふちの横の位置"""
    nu = 73; P = []; r = dense(q['rows'], 9); n = q['n']; Z = q['zback']; y1 = r[-1, 0]
    for y, hw, zf, xe in r:
        xe = max(xe, 1.); ze = np.interp(y, *zip(*Z)) if isinstance(Z, list) else Z
        zc = zf * .30 + ze * .1; k = max(1 - min(xe / hw, .995) ** n, 1e-3) ** (1 / n); b = (ze - zc) / k; e = np.pi - np.arcsin(min((xe / hw) ** (n / 2), .999)); t = np.linspace(-e, e, nu); a, c = sup(t, n); x = hw * a; z = np.where(c > 0, zc + (zf - zc) * c, zc - b * c); yy = np.full(nu, y) + q.get('hem', 0) * ss((y - (y1 - 120)) / 120) * (1 - (np.abs(x) / hw) ** 2) * np.where(c > 0, 1., q.get('hem_back', 1.)); P.append(np.stack([x, yy, z], 1))
    g = G('skirt', P, False, two=True, th=np.linspace(-1, 1, nu)); g.out(np.tile([0, 0, -20.], (g.V.shape[0], 1)) * 1 + g.V * [0, 1, 0]); return g
def leg(q, sg):
    """片脚ずつの、腰から裾まで閉じた筒。股より上の内側は、真ん中の壁（外からは見えない）。行: 高さ, 内, 外, 前, 後ろ"""
    r = dense(q['rows'], 9); th = TH(56); n = q['n']; a, b = sup(th, n); P = []; I = []; y0 = r[0, 0]; cr = next(v[0] for v in q['rows'] if v[1] > 0)
    for y, i, o, f, z in r: cz, hz = (f + z) / 2, (z - f) / 2; D = np.stack([np.where(a > 0, o * a, 0), cz - hz * np.where(a >= 0, b, np.cos(th))], 1); cx, hw = (i + o) / 2, (o - i) / 2; E = np.stack([cx + hw * a, cz - hz * b], 1); t = ss((y - cr + 12) / 120); d = D * (1 - t) + E * t; P.append(np.stack([sg * d[:, 0], np.full(len(th), y), d[:, 1]], 1)); I.append((cz, hz, o))
    if q.get('tail'):   # すそは、後ろが下がる
        for p in P: z = p[:, 2]; p[:, 1] += q['tail'] * ss((p[0, 1] - r[-1, 0] + 70) / 70) * (z - z.min()) / max(np.ptp(z), 1)
    P.append((P[-1] - P[-1].mean(0)) * [.8, 1, .8] + P[-1].mean(0) + [0, -7, 0]); I.append(I[-1]); I = np.repeat(np.array(I)[:, None], len(th), 1); return G('leg', P, sg=sg, info=I.reshape(-1, 3), crotch=cr).out()
def limb(name, C, sg, nu=40, n=2.15, step=6., axis=None):
    """中心線にそった筒。行: 中心 X,y,z, 横の半径, 前後の半径。切り口は中心線に直角"""
    c = np.array(C, float); d = np.r_[0, np.cumsum(np.maximum(np.linalg.norm(np.diff(c[:, :3], axis=0), axis=1), .6))]; t = np.arange(0, d[-1], step); t = np.unique(np.r_[t[np.abs(t[:, None] - d[None]).min(1) > step * .3], d]); f = PchipInterpolator(d, c)(t); D = np.gradient(PchipInterpolator(d, c[:, :3])(np.linspace(0, d[-1], 200)), axis=0); e = np.diff(c[:, :3], axis=0); bk = np.flatnonzero((e[1:] * e[:-1]).sum(1) < 0); D[int(d[bk[0] + 1] / d[-1] * 199) - 3 if len(bk) and axis is None else 200:] = D[int(d[bk[0] + 1] / d[-1] * 199) - 3 if len(bk) else -1];   # 中へ折り返す口では、折り返す前の向きを保つ
    u = np.stack([np.interp(t, np.linspace(0, d[-1], 200), cv2.GaussianBlur(D[:, k][None].astype('float32'), (0, 0), 9, borderType=cv2.BORDER_REPLICATE)[0]) for k in range(3)], 1) if axis is None else np.tile(np.asarray(axis, float), (len(t), 1)); u /= np.linalg.norm(u, axis=1, keepdims=True); th = TH(nu); a, b = sup(th, n); P = []
    for q, v in zip(f, u): nx = np.cross(v, [0, 0, 1.]); nx = nx / np.linalg.norm(nx); nx = nx if nx[0] > 0 else -nx; nz = np.cross(nx, v); nz = nz if nz[2] < 0 else -nz; P.append(q[:3] + q[3] * a[:, None] * nx + q[4] * b[:, None] * nz)
    P = np.array(P) * [sg, 1, 1]; return G(name, P, sg=sg).out()
def finger(name, p, r, sg, nu=14, nv=20):
    p, r = np.array(p, float), np.array(r, float); k = np.arange(len(p)); s = np.r_[-.25, -.12, np.linspace(0, len(p) - 1, nv)]; s0 = np.maximum(s, 0); f = [CubicSpline(k, p[:, i]) for i in range(3)]; C = np.stack([q(s0) + q(0, 1) * np.minimum(s, 0) for q in f], 1); R = PchipInterpolator(k, r)(s0) * (1 + np.minimum(s, 0) * .5); D = np.gradient(C, axis=0); D /= np.linalg.norm(D, axis=1, keepdims=True); cap = np.radians([25, 48, 68, 84]); C = np.r_[C, C[-1] + D[-1] * (R[-1] * np.sin(cap))[:, None]]; R = np.r_[R, R[-1] * np.cos(cap)]; D = np.r_[D, np.repeat(D[-1:], 4, 0)]; S = np.r_[s, s[-1] + np.arange(1, 5) * .05]; th = TH(nu); P = []
    for c, q, d in zip(C, R, D): n = np.array([1., 0, 0]) - d[0] * d; n /= np.linalg.norm(n); b = np.cross(d, n); P.append(c + q * (np.cos(th)[:, None] * n * .92 + np.sin(th)[:, None] * b))
    return G(name, np.array(P) * [sg, 1, 1], kind='finger', sg=sg, S=S, joints=p * [sg, 1, 1]).out()
def shoe(q, sg):
    st = np.array(q['stations'], float); z = np.unique(np.r_[np.linspace(st[0, 0], st[-1, 0], 44), st[:, 0]]); hw, top = PchipInterpolator(st[:, 0], st[:, 1])(z), PchipInterpolator(st[:, 0], st[:, 2])(z); xc = np.interp(z, [st[0, 0], st[-1, 0]], q['turn'][::-1]); y0, y1 = q['sole']; A = 'welt' in q; wl, un = [(lambda z, v=v: np.interp(z, *np.array(v, float).T)) if A else (lambda z, y=y: 0 * z + y) for v, y in ((q.get('welt'), y0), (q.get('under'), y1))]; t = np.linspace(-1, 1, 25); a = np.sign(t) * (1 - (1 - np.abs(t)) ** 1.7); P = []
    for v, h, o, c in zip(z, hw, top, xc): e = 2.5 + 2.5 * float(ss((v + 40) / 70)) * A; b0 = float(wl(v)); y = b0 + 3 - (b0 + 3 - o) * (1 - np.abs(a) ** e) ** (1 / e); P.append(np.stack([c + h * a, y, np.full(25, v)], 1))
    if A: m = lambda p: np.array([p[:, 0].mean(), p[:, 1].max(), p[0, 2]]); P = [(P[0] - m(P[0])) * .04 + m(P[0]) - [0, 0, .8]] + P + [(P[-1] - m(P[-1])) * .04 + m(P[-1]) + [0, 0, .8]]   # つま先とかかとの端を閉じる
    P = np.array(P) * [sg, 1, 1]; up = G('shoe', P, False, sg=sg); up.out(np.stack([np.repeat(sg * np.r_[[xc[0]] * A, xc, [xc[-1]] * A], 25), np.full(25 * len(P), y0 + 3.), up.V[:, 2]], 1))
    ph = TH(64); zz, hh = (st[0, 0] + st[-1, 0]) / 2, (st[-1, 0] - st[0, 0]) / 2; Z = zz + (hh + 2.5) * np.cos(ph) * -1; W = np.interp(np.clip(Z, z[0], z[-1]), z, np.maximum(hw, 0)); W = np.maximum(W + 3.2, 0) * np.sign(np.sin(ph)); W = cv2.GaussianBlur(np.r_[W, W, W][None].astype('float32'), (0, 0), 1.2)[0][64:128]; X = np.interp(Z, z, xc) + W; a0, a1 = wl(Z), un(Z); R = [np.stack([np.interp(Z, z, xc) + W * k, y, zz + (Z - zz) * (1 - (1 - k) * (0 if A else .3))], 1) for y, k in ((a0 - 1, .86), (a0, 1.), ((a0 + a1) / 2, 1.01), (a1 - 1.5, 1.), (a1, .97), (a1, .5), (a1, 0. if A else .02))]; return [up, G('sole', np.array(R) * [sg, 1, 1], sg=sg).out(np.tile([0, (y0 + y1) / 2, 0], (64 * 7, 1)) + np.tile(np.stack([sg * np.interp(Z, z, xc), 0 * Z, Z * .9 + zz * .1], 1), (7, 1)))]
def surf_front(g):   # 部品の前の面の z を (X, y) から引く
    from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
    n = normals(g); k = n[:, 2] < -.05; V = g.V[k]; a, b = LinearNDInterpolator(V[:, :2], V[:, 2]), NearestNDInterpolator(V[:, :2], V[:, 2])
    def f(x, y): v = a(x, y); w = b(x, y); return np.where(np.isfinite(v), v, w)
    return f
def bow(q, cx, sk):
    """正面の結び目。輪郭の中だけを切り抜いた前後2枚の板。off: 高さごとの、布からの浮き"""
    p = np.array(q['front'], float) - [cx, 0]; x0, y0 = p.min(0) - 3; x1, y1 = p.max(0) + 3; X, Y = np.meshgrid(np.linspace(x0, x1, 40), np.linspace(y0, y1, 54)); z = surf_front(sk)(X, Y); z = cv2.GaussianBlur(z.astype('float32'), (0, 0), 1.5); o = np.interp(Y, *np.array(q['off'], float).T); m = np.zeros((108, 80), 'uint8'); cv2.fillPoly(m, [np.rint((p - [x0, y0]) / [x1 - x0, y1 - y0] * [80, 108]).astype(int)], 1); d = cv2.distanceTransform(cv2.copyMakeBorder(m, 1, 1, 1, 1, cv2.BORDER_CONSTANT), cv2.DIST_L2, 5)[1:-1, 1:-1]; d = cv2.resize(d, (40, 54), interpolation=cv2.INTER_AREA); puff = 7 * ss(d / 9.) * (o / 24 + .25); A, B = np.stack([X, Y, z - o - puff], -1), np.stack([X, Y, z - o + puff * .8 + .6], -1); f = G('bow', A, False, two=True); b = G('bow_back', B, False, two=True); return [f, b], (x0, x1, y0, y1)
def card(name, b, cx, under, nx=46, ny=56, puff=5.):
    """首のリボンなど、服の上に乗る小物。輪郭で切り抜く、ふくらみのある前後2枚の板。under = 下にある部品"""
    from project import raster; k = 2; Zb, I = np.full((1536 * k, 1024 * k), 1e9, 'float32'), np.full((1536 * k, 1024 * k), -1, np.int32)
    for g in under: raster(np.stack([(g.V[:, 0] + 512) * k, g.V[:, 1] * k], 1).astype(float), g.V[:, 2].astype(float), g.T.astype(np.int64), np.zeros(len(g.T), np.int32), Zb, I)
    p = np.array(b['front'], float) - [cx, 0]; x0, y0 = p.min(0) - 2; x1, y1 = p.max(0) + 2; X, Y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny)); Zb[Zb > 1e8] = np.median(Zb[int(y0) * k:int(y1) * k, 1000:1048]); z = cv2.remap(Zb, ((X + 512) * k).astype('float32'), (Y * k).astype('float32'), cv2.INTER_LINEAR); z = cv2.GaussianBlur(cv2.erode(z, np.ones((3, 3))), (0, 0), 2.2); o = np.interp(Y, *np.array(b['off'], float).T)
    m = np.zeros((ny * 4, nx * 4), 'uint8'); cv2.fillPoly(m, [np.rint((p - [x0, y0]) / [x1 - x0, y1 - y0] * [nx * 4, ny * 4]).astype(int)], 1); d = cv2.distanceTransform(m, cv2.DIST_L2, 5) * (x1 - x0) / nx / 4; f = puff * ss(cv2.resize(d, (nx, ny), interpolation=cv2.INTER_AREA) / 6.); A = G(name, np.stack([X, Y, z - o - f], -1), False, two=True, kind='bow', outline=p); B = G(name + '_back', np.stack([X, Y, z - o + f * .5 + .6], -1), False, two=True, kind='bow_back', outline=p); A.out(np.stack([X, Y, z + 60], -1).reshape(-1, 3)); return [A, B]
def relief(c, t, gap, tr=None):
    """えりを、下の布の面の外へ押し出す"""
    from scipy.spatial import cKDTree; tr = cKDTree(t.V); nt = normals(t)
    for _ in range(4): P = c.V.copy(); i = tr.query(P)[1]; d = np.minimum(((P - t.V[i]) * nt[i]).sum(1) - gap, 0); D = cv2.GaussianBlur((nt[i] * -d[:, None]).reshape(c.P.shape).astype('float32'), (0, 0), .8); c.P = (P + D.reshape(-1, 3)).reshape(c.P.shape)
    return c
def lay(c, t, gap, wide=5.):
    """上着のえりを、下の布の面の外へなめらかに持ち上げる。点ごとに押すと、最近点が飛ぶ所でふちが波うつ。押す量はえりに沿った最大を取ってからならし、向きもならす"""
    from scipy.spatial import cKDTree; tr = cKDTree(t.V); nt = normals(t); B = lambda a, s: cv2.GaussianBlur(a.astype('float32'), (0, 0), sigmaX=s, sigmaY=1., borderType=cv2.BORDER_REPLICATE)
    G_ = gap * np.linspace(1, .6, len(c.P))[:, None]   # 外のふちは布に寝かせる
    for _ in range(4):
        P = c.V.copy(); w, i = tr.query(P, k=6); w = 1 / (w + 1.); w /= w.sum(1)[:, None]; n = (nt[i] * w[..., None]).sum(1); q = (t.V[i] * w[..., None]).sum(1); d = np.maximum(G_ - ((P - q) * n).sum(1).reshape(c.P.shape[:2]), 0); n = B(n.reshape(c.P.shape), wide); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9); d = B(cv2.dilate(d.astype('float32'), np.ones((1, 5), 'uint8')), wide * .6); c.P = c.P + n * d[..., None]
    return c
def hold(f, c, t, gap):
    """f で布の外へ押し出したあとも、正面から見た位置が絵の線からずれないように、先に逆へずらしておく（絵からなぞったえりの前の部分だけ）"""
    if not getattr(c, 'traced', False): return f(c, t, gap)
    P0 = c.P.copy(); n = P0.shape[1]; w = ss((np.abs(np.arange(n) - (n - 1) / 2) / ((n - 1) / 2) - .3) / .32)[None, :, None] * [1, 1, 0]; D = np.zeros_like(P0)
    for _ in range(5): c.P = P0 + D; f(c, t, gap); D = D + w * (P0 - c.P) * .8
    s = np.stack([cv2.GaussianBlur(c.P[..., 2].astype('float32'), (0, 0), sigmaX=2.5, sigmaY=.6, borderType=cv2.BORDER_REPLICATE)], -1); c.P[..., 2:] += w[..., 2:] * 0 + w[..., :1] * (s - c.P[..., 2:])   # 押し出しの細かい波をならす
    c.P = c.P + w * (P0 - c.P); from scipy.spatial import cKDTree; tr = cKDTree(t.V); nt = normals(t); k = w[..., :1].repeat(len(P0), 0)[..., 0]
    for _ in range(6):   # 布にもぐった所は、手前へだけ出す（正面から見た位置は変えない）
        q, i = tr.query(c.V, k=6); q = 1 / (q + 1.); q /= q.sum(1)[:, None]; n = (nt[i] * q[..., None]).sum(1); d = np.maximum(gap * .8 - ((c.V - (t.V[i] * q[..., None]).sum(1)) * n).sum(1), 0) / np.maximum(-n[:, 2], .4); d = d.reshape(P0.shape[:2]); d = cv2.GaussianBlur(cv2.dilate(d.astype('float32'), np.ones((3, 3), 'uint8')), (0, 0), 1.2); c.P = c.P - np.stack([0 * d, 0 * d, d * k * .7], -1)
    return c
def rest(c, t, gap, side=True):
    """えりの外のふちの前の部分が、布から離れて浮いていたら、布のすぐ前まで寝かせる（正面から見た位置は変えない）"""
    if not getattr(c, 'traced', False): return c
    h, n = c.P.shape[:2]; f = surf_front(t); z = f(np.abs(c.P[..., 0]), c.P[..., 1]); w = ss((np.abs(np.arange(n) - (n - 1) / 2) / ((n - 1) / 2) - .5) / .25)[None] * ss(np.linspace(0, 1, h) / .7)[:, None] * (1 if side else 1 - ss((c.P[..., 2] + 32) / 14)); d = np.maximum(z - gap - c.P[..., 2], 0) * w; c.P[..., 2] += cv2.GaussianBlur(d.astype('float32'), (0, 0), 1.)
    if not side: return c
    from scipy.spatial import cKDTree; F = cv2.resize(np.concatenate([t.P, t.P[:, :1]], 1).astype('float32'), None, fx=3, fy=3, interpolation=cv2.INTER_LINEAR); fine = G('fine', F, False); tr = cKDTree(fine.V); nt = normals(fine); nt = nt * (1 if ((fine.V - [0, 0, 10]) * nt * [1, 0, 1]).sum() > 0 else -1); u = np.abs(np.arange(n) - (n - 1) / 2) / ((n - 1) / 2); w = (1 - ss((u - .55) / .2))[None] * ss((np.linspace(0, 1, h) - .3) / .6)[:, None]   # 横と後ろは、肩の面へ向けて寝かせる
    for _ in range(2): i = tr.query(c.V)[1]; m = nt[i].reshape(h, n, 3); d = np.maximum(((c.V - fine.V[i]) * nt[i]).sum(1).reshape(h, n) - gap - 2.6, 0) * w; D = cv2.GaussianBlur((m * d[..., None]).astype('float32'), (0, 0), sigmaX=5., sigmaY=.6, borderType=cv2.BORDER_REPLICATE); c.P = c.P - D * .7
    return c
def sink(t, cs, far=8., up=3.):
    """絵と動画からなぞったえりは動かさず、下の布の面をえりに合わせる。えりを押し出すと、ななめと横で線が絵から離れる。cs = (えり, すき間, 弱めはじめる奥行き, やめる奥行き)。正面の絵をそのまま貼る前の部分では弱める"""
    from scipy.spatial import cKDTree; S = []
    for c, gap, z0, z1 in cs: F = cv2.resize(c.P.astype('float32'), None, fx=3, fy=3, interpolation=cv2.INTER_LINEAR); f = G('f', F, False); n = normals(f); n = n * (1 if ((f.V - [0, 0, 6]) * n * [1, 0, 1]).sum() > 0 else -1); S.append((f.V, n, cKDTree(f.V), gap + 1.5 * np.repeat(1 - np.linspace(0, 1, F.shape[0]) ** 2, F.shape[1]), z0, z1))
    P0 = t.P.copy(); A = np.zeros_like(P0); m = P0.shape[1]
    def smooth(D, k): return cv2.GaussianBlur(np.concatenate([D] * 3, 1).astype('float32'), (0, 0), k, borderType=cv2.BORDER_REPLICATE)[:, m:2 * m]
    for k in range(14):   # 面がしわにならないように、動かした量の合計を毎回ならす
        for V, n, tr, gap, z0, z1 in S: P = t.V; w, i = tr.query(P, k=8); w = 1 / (w + 1.); w /= w.sum(1)[:, None]; nn = (n[i] * w[..., None]).sum(1); nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-6); r = P - (V[i] * w[..., None]).sum(1); g = (gap[i] * w).sum(1); h = (r * nn).sum(1); e = np.sqrt(np.maximum((r ** 2).sum(1) - h ** 2, 0)); d = np.where(h > -12, np.maximum(h + g, -up), 0) * (1 - ss(e / far)) * (1 - ss((z0 - P[:, 2]) / (z0 - z1))); A = A - smooth((nn * d[:, None]).reshape(P0.shape), 1.5) * .7; t.P = P0 + A
        A = smooth(A, 1.); t.P = P0 + A
    t.hide = np.zeros(len(t.V))   # えりの下にかくれた所。外の線を出すと、えりを突き抜けてささくれになる
    for V, n, tr, gap, z0, z1 in S: P = t.V; i = tr.query(P)[1]; r = P - V[i]; h = (r * n[i]).sum(1); e = np.sqrt(np.maximum((r ** 2).sum(1) - h ** 2, 0)); t.hide = np.maximum(t.hide, (1 - ss((e - 1) / 4)) * (np.abs(h) < 14))
    P = t.V; y0 = P[:, 1].min(); t.hide = np.maximum(t.hide, (P[:, 2] < 0) * (1 - ss((np.abs(P[:, 0]) - 40) / 8)) * (1 - ss((P[:, 1] - y0 - 26) / 8)))   # のど元も、外の線はえりが受け持つ
    return t
def build(q):
    if q.get('outfit') == 'jacket': t = torso(q['torso']); t = trim(t, q['shoulder_line']) if 'shoulder_line' in q else t; t.two = True; tr_ = 'front' in q['jcollar']; tr_ and sink(t, [(collar(q['jcollar']).out(), 2.6, -24., -40.), (collar(q['collar']).out(), 1.8, -10., -24.)]); c = hold(relief, collar(q['collar']).out(), t, 1.6); j = collar(q['jcollar']).out(); raw = j.P.copy(); j = hold(lay, j, t, 2.6); j.P = j.P + (raw - j.P) * (1 - ss((-24 - raw[..., 2:]) / 16)) * tr_; rest(c, t, 2.5, not tr_); rest(j, t, 2.2, not tr_); j.name = j.kind = 'jcollar'; return [t, c, j] + limbs(q)
    o = [torso(q['torso']), collar(q['collar']), band(q['waistband'])]; from scipy.spatial import cKDTree; t, c = o[0], o[1]; nt = normals(t); tr = cKDTree(t.V)
    for _ in range(4): P = c.V.copy(); i = tr.query(P)[1]; d = np.minimum(((P - t.V[i]) * nt[i]).sum(1) - q['collar'].get('gap', 2.4), 0); D = cv2.GaussianBlur((nt[i] * -d[:, None]).reshape(c.P.shape).astype('float32'), (0, 0), .8); c.P = (P + D.reshape(-1, 3)).reshape(c.P.shape)   # えりを胴の面の外へ押し出す
    o = [t, c, o[2]]; sk = skirt(q['skirt']); o.append(sk); bw, _ = bow(q['bow'], q['cx'], sk) if 'bow' in q else ([], 0); o += bw; o += card('ribbon', q['ribbon'], q['cx'], [t, c]) if 'ribbon' in q else []
    return o + limbs(q)
def trim(g, L, w=1.25, fall=0.):
    """正面の絵の肩の線より外へ出た面を、線の内がわまで戻す（w = あとから足す外の線の太さ）。奥行きは変えない。fall = 前後へ離れるほど低くする量（ななめから見て、そでの山が肩の線より上へ出ないように）"""
    c = np.array(L, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; t = np.arange(0, d[-1], .5); Q = np.stack([np.interp(t, d, c[:, k]) for k in (0, 1)], 1); D = np.stack([cv2.GaussianBlur(np.gradient(Q[:, k])[None], (0, 0), 3, borderType=cv2.BORDER_REPLICATE)[0] for k in (0, 1)], 1); D /= np.linalg.norm(D, axis=1, keepdims=True); N = np.stack([D[:, 1], -D[:, 0]], 1)
    from scipy.spatial import cKDTree; tr = cKDTree(Q); s = np.where(g.P[..., 0] < 0, -1., 1.)
    for _ in range(3): p = np.stack([np.abs(g.P[..., 0]), g.P[..., 1]], -1); i = tr.query(p)[1]; e = np.maximum(((p - Q[i]) * N[i]).sum(-1) + w + fall * np.minimum(((g.P[..., 2] - 5) / 40.) ** 2, 1.5), 0) * ss((len(Q) - 1 - i) / 70.) * ss(i / 12.); p = p - N[i] * np.minimum(e, 14)[..., None]; g.P = np.stack([p[..., 0] * s, p[..., 1], g.P[..., 2]], -1)
    return g
def cap(g, C, A):
    """そでの山の前後の幅を、真横のコマで読んだ縫い目の弧に合わせる。角ばった山のままだと、ななめで奥の肩が張り出す。A = 縫い目の横の位置。弧は縫い目の上で測る"""
    C = np.array(C, float); A = np.array(A, float); P0 = g.P.copy(); y, z = P0[..., 1], P0[..., 2]; yb = np.arange(C[0, 0] - 6, C[-1, 0] + 60, 3.); lo, hi = [np.array([f(z[np.abs(y - v) < 4]) if (np.abs(y - v) < 4).any() else np.nan for v in yb]) for f in (np.min, np.max)]; k = np.isfinite(lo); lo, hi = [np.interp(y, yb[k], v[k]) for v in (lo, hi)]; m = (C[:, 1] + C[:, 2]) / 2; h = np.maximum((C[:, 2] - C[:, 1]) / 2, 8.); w = h.copy(); e = 1 - ss((y - C[-1, 0]) / 55); t = (z - lo) / np.maximum(hi - lo, 1)
    for _ in range(6):
        g.P = P0.copy(); g.P[..., 2] = z + (np.interp(y, C[:, 0], m) + np.interp(y, C[:, 0], w) * (2 * t - 1) - z) * e; F = cv2.resize(np.concatenate([g.P, g.P[:, :1]], 1).astype('float32'), None, fx=8, fy=8, interpolation=cv2.INTER_LINEAR); on = np.abs(np.abs(F[..., 0]) - np.interp(F[..., 1], A[:, 1], A[:, 0])) < 1.2
        for i, v in enumerate(C[:, 0]):
            s = F[..., 2][on & (np.abs(F[..., 1] - v) < 2)]
            if len(s) > 3: w[i] = np.clip(w[i] * np.clip(h[i] / max(np.abs(s - m[i]).max(), 1), .7, 1.4), h[i], 46)
        w = cv2.GaussianBlur(w[None], (0, 0), 1., borderType=cv2.BORDER_REPLICATE)[0]
    return g
def seam(q, x, y):
    """そでの付け根の縫い目までの距離（そで側が＋）。横の位置は正面の絵、上の端は真横のコマの弧の頂上。2つの線の角は丸くつなぐ"""
    A = np.array(q['armhole'], float); d = np.abs(x) - np.interp(y, A[:, 1], A[:, 0])
    if 'cap' not in q: return d
    t = y - q['cap'][0][0]; r = 5.; h = np.clip(.5 + .5 * (t - d) / r, 0, 1); return t * (1 - h) + d * h - r * h * (1 - h)
def tilt(gs, q):
    """そで口の切り口を、横から見て前が高く後ろが低くなるように傾ける。flat = 傾ける前の形（骨の重みはこちらで決める）"""
    r = q['sleeve'][-2]; y1 = r[1]
    for g in gs: g.flat = g.P.copy(); z = np.clip((g.P[..., 2] - r[2]) / r[4], -1.05, 1.05); g.P[..., 1] += q['cuff_tilt'] / 2 * z * (ss((g.P[..., 1] - y1 + 90) / 80) if g.kind == 'sleeve' else 1.)
def limbs(q):
    o = []
    for sg in (1, -1):
        o.append(leg(q['leg'], sg)); o.append(limb('sleeve', q['sleeve'], sg)); 'cap' in q and cap(o[-1], q['cap'], q['armhole']); 'shoulder_line' in q and trim(o[-1], q['shoulder_line'], fall=q.get('shoulder_fall', 5.)); c = np.array(q['cuff'], float); ax = c[3, :3] - c[0, :3]; o.append(limb('cuff', q['cuff'], sg, axis=ax, step=8)); q.get('cuff_tilt') and tilt(o[-2:], q); f = np.array(q['forearm'], float); p = np.array([v for v in q['palm'] if v[1] > f[-1, 1] + 8], float); a = np.r_[f, p, p[-1:] * [1, 1, 1, .3, .6] + [0, 3, 0, 0, 0]]; L = np.linalg.norm(np.diff(a[:, :3], axis=0), axis=1).cumsum(); m = limb('forearm', a, sg, n=2.3, step=4.); m.fa = L[len(f) - 2] / L[-1]; o.append(m);   # ひじから指の付け根まで1本。手首に継ぎ目を作らない。fa = 手首の位置
        o += [finger(k, p, r, sg) for k, (p, r) in q['fingers'].items()]; o.append(limb('ankle', q['ankle'], sg)); o += shoe(q['shoe'], sg)
    return o
