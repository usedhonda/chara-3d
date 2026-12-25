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
    r = dense(q['rows'], 5); th = TH(80); P = [ring(*v, q['n'], th) for v in r]
    if q.get('drop'):   # 首の付け根は、横（肩）が高く、前（のど）が低い
        for p, v in zip(P, r): zc = (v[2] + v[3]) / 2; p[:, 1] += q['drop'][0] * (1 - ss((v[0] - r[0, 0]) / (q['drop'][1] - r[0, 0]))) * np.clip((zc - p[:, 2]) / max(zc - v[2], 1), 0, 1) ** 1.5
    P = [P[0] * [.2, 1, .2] + [0, -2, 0], P[0] * [.6, 1, .6] + [0, -1.5, 0]] + P; return G('torso', P).out()
def band(q): th = TH(80); r = np.array(q['rows'], float); return G('waistband', [ring(*v, q['n'], th) for v in r]).out()
def collar(q):
    r = np.array(q['rows'], object); a = np.array([v[0] for v in q['rows']], float)[::-1]; top = np.array([v[1] for v in q['rows']], float)[::-1]; bot = np.array([v[2] for v in q['rows']], float)[::-1]; a = np.r_[a, 360 - a[::-1][1:]]; m = lambda p: np.concatenate([p, (p * [-1, 1, 1])[::-1][1:]]); t = np.unique(np.r_[np.linspace(a[0], a[-1], 91), a]); f, g = PchipInterpolator(a, m(top))(t), PchipInterpolator(a, m(bot))(t); s = np.linspace(0, 1, 7)[:, None, None]; P = f * (1 - s) + g * s; c = P - [0, 0, 6]; P = P + c * [1, 0, 1] / np.maximum(np.hypot(c[..., 0], c[..., 2]), 1)[..., None] * q.get('bulge', 1.2) * np.sin(np.pi * s); return G('collar', P[:, ::-1], False, two=True, ang=t[::-1])
def skirt(q):
    """後ろが開いたエプロン。行: 高さ, 外の幅, 前, 後ろのふちの横の位置"""
    nu = 73; P = []; r = dense(q['rows'], 9); n = q['n']; Z = q['zback']; y1 = r[-1, 0]
    for y, hw, zf, xe in r:
        ze = np.interp(y, *zip(*Z)) if isinstance(Z, list) else Z
        zc = zf * .30 + ze * .1; k = max(1 - min(xe / hw, .995) ** n, 1e-3) ** (1 / n); b = (ze - zc) / k; e = np.pi - np.arcsin(min((xe / hw) ** (n / 2), .999)); t = np.linspace(-e, e, nu); a, c = sup(t, n); x = hw * a; z = np.where(c > 0, zc + (zf - zc) * c, zc - b * c); yy = np.full(nu, y) + q.get('hem', 0) * ss((y - (y1 - 120)) / 120) * (1 - (np.abs(x) / hw) ** 2); P.append(np.stack([x, yy, z], 1))
    g = G('skirt', P, False, two=True, th=np.linspace(-1, 1, nu)); g.out(np.tile([0, 0, -20.], (g.V.shape[0], 1)) * 1 + g.V * [0, 1, 0]); return g
def leg(q, sg):
    """片脚ずつの、腰から裾まで閉じた筒。股より上の内側は、真ん中の壁（外からは見えない）。行: 高さ, 内, 外, 前, 後ろ"""
    r = dense(q['rows'], 9); th = TH(56); n = q['n']; a, b = sup(th, n); P = []; I = []; y0 = r[0, 0]; cr = next(v[0] for v in q['rows'] if v[1] > 0)
    for y, i, o, f, z in r: cz, hz = (f + z) / 2, (z - f) / 2; D = np.stack([np.where(a > 0, o * a, 0), cz - hz * np.where(a >= 0, b, np.cos(th))], 1); cx, hw = (i + o) / 2, (o - i) / 2; E = np.stack([cx + hw * a, cz - hz * b], 1); t = ss((y - cr + 12) / 120); d = D * (1 - t) + E * t; P.append(np.stack([sg * d[:, 0], np.full(len(th), y), d[:, 1]], 1)); I.append((cz, hz, o))
    P.append((P[-1] - P[-1].mean(0)) * [.8, 1, .8] + P[-1].mean(0) + [0, -7, 0]); I.append(I[-1]); I = np.repeat(np.array(I)[:, None], len(th), 1); return G('leg', P, sg=sg, info=I.reshape(-1, 3), crotch=cr).out()
def limb(name, C, sg, nu=40, n=2.15, step=6., axis=None):
    """中心線にそった筒。行: 中心 X,y,z, 横の半径, 前後の半径。切り口は中心線に直角"""
    c = np.array(C, float); d = np.r_[0, np.cumsum(np.maximum(np.linalg.norm(np.diff(c[:, :3], axis=0), axis=1), .6))]; t = np.arange(0, d[-1], step); t = np.unique(np.r_[t[np.abs(t[:, None] - d[None]).min(1) > step * .3], d]); f = PchipInterpolator(d, c)(t); D = np.gradient(PchipInterpolator(d, c[:, :3])(np.linspace(0, d[-1], 200)), axis=0); u = np.stack([np.interp(t, np.linspace(0, d[-1], 200), cv2.GaussianBlur(D[:, k][None].astype('float32'), (0, 0), 9, borderType=cv2.BORDER_REPLICATE)[0]) for k in range(3)], 1) if axis is None else np.tile(np.asarray(axis, float), (len(t), 1)); u /= np.linalg.norm(u, axis=1, keepdims=True); th = TH(nu); a, b = sup(th, n); P = []
    for q, v in zip(f, u): nx = np.cross(v, [0, 0, 1.]); nx = nx / np.linalg.norm(nx); nx = nx if nx[0] > 0 else -nx; nz = np.cross(nx, v); nz = nz if nz[2] < 0 else -nz; P.append(q[:3] + q[3] * a[:, None] * nx + q[4] * b[:, None] * nz)
    P = np.array(P) * [sg, 1, 1]; return G(name, P, sg=sg).out()
def finger(name, p, r, sg, nu=14, nv=20):
    p, r = np.array(p, float), np.array(r, float); k = np.arange(len(p)); s = np.r_[-.25, -.12, np.linspace(0, len(p) - 1, nv)]; s0 = np.maximum(s, 0); f = [CubicSpline(k, p[:, i]) for i in range(3)]; C = np.stack([q(s0) + q(0, 1) * np.minimum(s, 0) for q in f], 1); R = PchipInterpolator(k, r)(s0) * (1 + np.minimum(s, 0) * .5); D = np.gradient(C, axis=0); D /= np.linalg.norm(D, axis=1, keepdims=True); cap = np.radians([25, 48, 68, 84]); C = np.r_[C, C[-1] + D[-1] * (R[-1] * np.sin(cap))[:, None]]; R = np.r_[R, R[-1] * np.cos(cap)]; D = np.r_[D, np.repeat(D[-1:], 4, 0)]; S = np.r_[s, s[-1] + np.arange(1, 5) * .05]; th = TH(nu); P = []
    for c, q, d in zip(C, R, D): n = np.array([1., 0, 0]) - d[0] * d; n /= np.linalg.norm(n); b = np.cross(d, n); P.append(c + q * (np.cos(th)[:, None] * n * .92 + np.sin(th)[:, None] * b))
    return G(name, np.array(P) * [sg, 1, 1], kind='finger', sg=sg, S=S, joints=p * [sg, 1, 1]).out()
def shoe(q, sg):
    st = np.array(q['stations'], float); z = np.unique(np.r_[np.linspace(st[0, 0], st[-1, 0], 44), st[:, 0]]); hw, top = PchipInterpolator(st[:, 0], st[:, 1])(z), PchipInterpolator(st[:, 0], st[:, 2])(z); xc = np.interp(z, [st[0, 0], st[-1, 0]], q['turn'][::-1]); y0, y1 = q['sole']; t = np.linspace(-1, 1, 25); a = np.sign(t) * (1 - (1 - np.abs(t)) ** 1.7); P = []
    for v, h, o, c in zip(z, hw, top, xc): e = 2.5; y = y0 + 3 - (y0 + 3 - o) * (1 - np.abs(a) ** e) ** (1 / e); P.append(np.stack([c + h * a, y, np.full(25, v)], 1))
    P = np.array(P) * [sg, 1, 1]; up = G('shoe', P, False, sg=sg); up.out(np.stack([np.repeat(sg * xc, 25), np.full(25 * len(z), y0 + 3.), up.V[:, 2]], 1))
    ph = TH(64); zz, hh = (st[0, 0] + st[-1, 0]) / 2, (st[-1, 0] - st[0, 0]) / 2; Z = zz + (hh + 2.5) * np.cos(ph) * -1; W = np.interp(np.clip(Z, z[0], z[-1]), z, np.maximum(hw, 0)); W = np.maximum(W + 3.2, 0) * np.sign(np.sin(ph)); W = cv2.GaussianBlur(np.r_[W, W, W][None].astype('float32'), (0, 0), 1.2)[0][64:128]; X = np.interp(Z, z, xc) + W; R = [np.stack([np.interp(Z, z, xc) + W * k, np.full(64, y), zz + (Z - zz) * (1 - (1 - k) * .3)], 1) for y, k in ((y0 - 1, .86), (y0, 1.), ((y0 + y1) / 2, 1.01), (y1 - 1.5, 1.), (y1, .97), (y1, .5), (y1, .02))]; return [up, G('sole', np.array(R) * [sg, 1, 1], sg=sg).out(np.tile([0, (y0 + y1) / 2, 0], (64 * 7, 1)) + np.tile(np.stack([sg * np.interp(Z, z, xc), 0 * Z, Z * .9 + zz * .1], 1), (7, 1)))]
def surf_front(g):   # 部品の前の面の z を (X, y) から引く
    from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
    n = normals(g); k = n[:, 2] < -.05; V = g.V[k]; a, b = LinearNDInterpolator(V[:, :2], V[:, 2]), NearestNDInterpolator(V[:, :2], V[:, 2])
    def f(x, y): v = a(x, y); w = b(x, y); return np.where(np.isfinite(v), v, w)
    return f
def bow(q, cx, sk):
    """正面の結び目。輪郭の中だけを切り抜いた前後2枚の板。off: 高さごとの、布からの浮き"""
    p = np.array(q['front'], float) - [cx, 0]; x0, y0 = p.min(0) - 3; x1, y1 = p.max(0) + 3; X, Y = np.meshgrid(np.linspace(x0, x1, 40), np.linspace(y0, y1, 54)); z = surf_front(sk)(X, Y); z = cv2.GaussianBlur(z.astype('float32'), (0, 0), 1.5); o = np.interp(Y, *np.array(q['off'], float).T); m = np.zeros((108, 80), 'uint8'); cv2.fillPoly(m, [np.rint((p - [x0, y0]) / [x1 - x0, y1 - y0] * [80, 108]).astype(int)], 1); d = cv2.distanceTransform(cv2.copyMakeBorder(m, 1, 1, 1, 1, cv2.BORDER_CONSTANT), cv2.DIST_L2, 5)[1:-1, 1:-1]; d = cv2.resize(d, (40, 54), interpolation=cv2.INTER_AREA); puff = 7 * ss(d / 9.) * (o / 24 + .25); A, B = np.stack([X, Y, z - o - puff], -1), np.stack([X, Y, z - o + puff * .8 + .6], -1); f = G('bow', A, False, two=True); b = G('bow_back', B, False, two=True); return [f, b], (x0, x1, y0, y1)
def build(q):
    o = [torso(q['torso']), collar(q['collar']), band(q['waistband'])]; from scipy.spatial import cKDTree; t, c = o[0], o[1]; nt = normals(t); tr = cKDTree(t.V)
    for _ in range(4): P = c.V.copy(); i = tr.query(P)[1]; d = np.minimum(((P - t.V[i]) * nt[i]).sum(1) - q['collar'].get('gap', 2.4), 0); D = cv2.GaussianBlur((nt[i] * -d[:, None]).reshape(c.P.shape).astype('float32'), (0, 0), .8); c.P = (P + D.reshape(-1, 3)).reshape(c.P.shape)   # えりを胴の面の外へ押し出す
    o = [t, c, o[2]]; sk = skirt(q['skirt']); o.append(sk); bw, _ = bow(q['bow'], q['cx'], sk) if 'bow' in q else ([], 0); o += bw
    for sg in (1, -1):
        o.append(leg(q['leg'], sg)); o.append(limb('sleeve', q['sleeve'], sg)); c = np.array(q['cuff'], float); ax = c[3, :3] - c[0, :3]; o.append(limb('cuff', q['cuff'], sg, axis=ax, step=8)); f = np.array(q['forearm'], float); p = np.array([v for v in q['palm'] if v[1] > f[-1, 1] + 8], float); a = np.r_[f, p, p[-1:] * [1, 1, 1, .3, .6] + [0, 3, 0, 0, 0]]; L = np.linalg.norm(np.diff(a[:, :3], axis=0), axis=1).cumsum(); m = limb('forearm', a, sg, n=2.3, step=4.); m.fa = L[len(f) - 2] / L[-1]; o.append(m);   # ひじから指の付け根まで1本。手首に継ぎ目を作らない。fa = 手首の位置
        o += [finger(k, p, r, sg) for k, (p, r) in q['fingers'].items()]; o.append(limb('ankle', q['ankle'], sg)); o += shoe(q['shoe'], sg)
    return o
