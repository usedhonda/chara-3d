"""手に持つ物と台。形は決まった型から作る。原点は底のまん中、＋x が注ぎ口、−x が取っ手。長さは m。
できた形は、色つきの網と、少し大きい裏返しの網（外の線）の組。持つ所（grip）と、口や中身の位置（point）も持つ"""
import os, runpy
import numpy as np
L = np.array([.35, .75, .56]); L = L / np.linalg.norm(L)
def tri(n, m, wrap): i, j = np.meshgrid(np.arange(n - 1), np.arange(m if wrap else m - 1), indexing='ij'); p = i * m + j; q = i * m + (j + 1) % m; return np.concatenate([np.stack([p, p + m, q], -1).reshape(-1, 3), np.stack([q, p + m, q + m], -1).reshape(-1, 3)])
def nrm(V, T): f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); n = np.zeros_like(V); [np.add.at(n, T[:, k], f) for k in range(3)]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
def mesh(P, wrap, col, line=.0016, light=.16, alpha=1., **k):
    P = np.asarray(P, float); V = P.reshape(-1, 3); T = tri(*P.shape[:2], wrap); N = nrm(V, T); c = P.mean((0, 1)); return dict(V=V, T=T, N=N, col=col, line=line, light=light, alpha=alpha, **k)
def lathe(prof, col, nu=48, **k):
    """[[半径, 高さ], ...] を回した形。並びは下から上（外側）、続けて内側を上から下"""
    a = np.linspace(0, 2 * np.pi, nu, endpoint=False); p = np.array(prof, float); k.setdefault('solid', ('lathe', p)); return mesh(np.stack([p[:, :1] * np.cos(a), np.repeat(p[:, 1:], nu, 1), p[:, :1] * np.sin(a)], -1), True, col, **k)
def pipe(C, r, col, nu=14, cap=True, **k):
    C = np.array(C, float); m = len(C); t = np.linspace(0, m - 1, max((m - 1) * 8, 2)); 
    from scipy.interpolate import PchipInterpolator, CubicSpline
    f = (CubicSpline if m > 2 else PchipInterpolator)(np.arange(m), C)(t); r = np.interp(t, np.arange(m), np.broadcast_to(r, m)); D = np.gradient(f, axis=0); D /= np.linalg.norm(D, axis=1, keepdims=True); up = np.eye(3)[2 if np.abs(D[:, 2]).max() < .95 else np.abs(D).max(0).argmin()]; n = up - (D @ up)[:, None] * D; n /= np.linalg.norm(n, axis=1, keepdims=True); b = np.cross(D, n); a = np.linspace(0, 2 * np.pi, nu, endpoint=False); P = f[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * n[:, None] + np.sin(a)[None, :, None] * b[:, None])
    if cap: P = np.concatenate([np.repeat(f[:1, None], nu, 1), P, np.repeat(f[-1:, None], nu, 1)])
    k.setdefault('solid', ('pipe', f[::3] if (len(f) - 1) % 3 == 0 else np.r_[f[::3], f[-1:]], r[::3] if (len(f) - 1) % 3 == 0 else np.r_[r[::3], r[-1:]])); return mesh(P[:, ::-1], True, col, **k)
def box(x, y, z, col, **k):
    x0, x1 = x; y0, y1 = y; z0, z1 = z; q = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], [x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], float); c = q.mean(0); V, T = [], []
    for f in [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]:
        n = len(V); p = q[list(f)]; V += list(p); g = [0, 1, 2, 3] if np.cross(p[1] - p[0], p[2] - p[0]) @ (p.mean(0) - c) > 0 else [0, 3, 2, 1]; T += [[n + g[0], n + g[1], n + g[2]], [n + g[0], n + g[2], n + g[3]]]
    V, T = np.array(V), np.array(T); return dict(solid=('box', q.min(0), q.max(0)), V=V, T=T, N=nrm(V, T), NS=np.sign(V - c), col=col, line=k.get('line', .0016), light=k.get('light', .16), alpha=1.)
WHITE, STEEL, COPPER, WOOD, DARKWOOD, GREEN, COFFEE, GLASS, PAPER, BLACK = [245, 241, 234], [196, 200, 204], [205, 138, 98], [222, 184, 136], [150, 104, 70], [72, 98, 82], [66, 34, 20], [206, 224, 228], [214, 188, 150], [58, 56, 58]
LIQUID = [75, 39, 24]   # 器の中の飲み物。面と側面が重なる所でちらつかないように、明暗をつけない1色
def bar(x, y0, y1, r, col, lo, hi): return pipe([[-lo[0], lo[1], 0], [x + .008, y0, 0], [x, (y0 + y1) / 2, 0], [x + .008, y1, 0], [-hi[0], hi[1], 0]], r, col)   # lo・hi = 取っ手の下と上のはしが付く所 [器の外の面の半径, 高さ]。中へ出さない
def kettle(col=STEEL):
    m = [lathe([[.0, 0], [.058, 0], [.063, .004], [.061, .03], [.050, .082], [.043, .092], [.043, .094], [.0, .094]], col), lathe([[.0, .092], [.040, .094], [.038, .100], [.012, .105], [.0, .105]], col), lathe([[0, .103], [.006, .104], [.005, .112], [.011, .117], [.010, .125], [0, .127]], BLACK), pipe([[.056, .020, 0], [.092, .028, 0], [.105, .060, 0], [.112, .095, 0], [.136, .113, 0], [.152, .108, 0]], [.010, .008, .0065, .0055, .005, .0042], col), bar(-.108, .026, .098, .0085, BLACK, [.0617, .022], [.0452, .089])]
    return dict(mesh=m, grip=dict(handle=dict(at=[-.108, .064, 0], pose='bar')), point=dict(spout=[.154, .1065, 0], center=[0, .06, 0]))
def server(col=GLASS):
    m = [lathe([[0, .0015], [.050, .0015], [.054, .006], [.054, .05], [.045, .082], [.041, .095], [.045, .101], [.043, .101], [.039, .095], [.043, .082], [.052, .05], [.052, .006], [0, .004]], col, alpha=.17, line=.0014), lathe([[.0405, .088], [.047, .086], [.047, .096], [.041, .096]], BLACK), bar(-.092, .024, .088, .0075, BLACK, [.0542, .020], [.0472, .091]), pipe([[.036, .094, 0], [.050, .1005, 0], [.056, .102, 0]], [.010, .007, .004], col, alpha=.5)]
    lv = lathe([[0, 0], [.0495, 0], [.051, .003], [.051, .045], [.0425, .076], [.0385, .088], *[[.0385 * k / 8, .088] for k in range(7, -1, -1)]], LIQUID, line=0., light=0., level=.68, base=.006); return dict(lid=(.0420, .101), mesh=m + [lv], grip=dict(handle=dict(at=[-.092, .057, 0], pose='bar')), point=dict(spout=[.057, .101, 0], top=[0, .101, 0], center=[0, .05, 0], bottom=[0, .01, 0]))
def dripper(col=WHITE):
    m = [lathe([[.020, 0], [.052, .0], [.052, .006], [.026, .009], [.030, .018], [.060, .068], [.057, .068], [.050, .058], [.024, .014], [.018, .004]], col), lathe([[.050, .050], [.0592, .072], [.0572, .072], [.044, .046]], PAPER, line=.0008), lathe([[.0525, .058], [.0525, .0605], [0, .0605]], COFFEE, line=0.), bar(-.085, .015, .060, .0062, col, [.0310, .0185], [.0578, .0610])]
    return dict(lid=(.0560, .072), mesh=m, grip=dict(handle=dict(at=[-.085, .038, 0], pose='bar')), point=dict(bed=[0, .061, 0], hole=[0, .002, 0], center=[0, .04, 0]))
def mug(col=WHITE, band=GREEN):
    m = [lathe([[0, 0], [.034, 0], [.038, .004], [.039, .085], [.0365, .085], [.0355, .008], [0, .006]], col), lathe([[.0384, .052], [.0393, .052], [.0394, .064], [.0385, .064]], band, line=0.), bar(-.074, .013, .074, .006, col, [.0380, .0125], [.0389, .0735]), lathe([[0, 0], [.0353, 0], [.0360, .066], [0, .066]], LIQUID, line=0., light=0., level=True, base=.008)]
    return dict(lid=(.0365, .085), mesh=m, grip=dict(handle=dict(at=[-.074, .044, 0], pose='bar'), side=dict(at=[.039, .046, 0], pose='side')), point=dict(top=[0, .085, 0], bed=[0, .02, 0], center=[0, .045, 0]))
def dish(col=DARKWOOD): return dict(mesh=[lathe([[0, 0], [.045, 0], [.062, .010], [.060, .012], [.044, .004], [0, .004]], col)], grip={}, point=dict(top=[0, .004, 0]))
def stand(col=DARKWOOD): return dict(mesh=[lathe([[0, 0], [.046, 0], [.046, .006], [.022, .010], [.020, .028], [.046, .035], [.0555, .0405], [.0545, .0425], [.0525, .040], [0, .040]], col)], grip={}, point=dict(top=[0, .040, 0]))   # 足のある受け皿。使い終わったドリッパーを、指の入るすきまを残して置く
def tray(col=DARKWOOD, r=.165):
    a = np.linspace(0, 2 * np.pi, 49); ring = np.stack([(r - .0045) * np.cos(a), np.full(49, .0165), (r - .0045) * np.sin(a)], 1); return dict(rim=('pipe', ring, np.full(49, .0015)), mesh=[lathe([[0, 0], [r - .012, 0], [r, .010], [r, .018], [r - .004, .018], [r - .006, .008], [0, .006]], col, nu=72)], grip=dict(left=dict(at=[r - .030, 0, 0], pose='tray'), right=dict(at=[-(r - .030), 0, 0], pose='tray')), point=dict(top=[0, .006, 0], center=[0, .01, 0]))
def table(w=1.10, d=.40, h=.84, col=WOOD):
    x, z = w / 2, d / 2; m = [box((-x, x), (h - .032, h), (-z, z), col), box((-x + .05, x - .05), (h - .10, h - .032), (-z + .04, z - .04), [196, 154, 108])] + [box((sx * (x - .07) - .022, sx * (x - .07) + .022), (0, h - .10), (sz * (z - .06) - .022, sz * (z - .06) + .022), [196, 154, 108]) for sx in (-1, 1) for sz in (-1, 1)]; return dict(mesh=m, grip={}, point=dict(top=[0, h, 0]))
SHAPES = dict(kettle=kettle, server=server, dripper=dripper, mug=mug, dish=dish, stand=stand, tray=tray, table=table)
def load(q, base):
    """台本に "shapes": "形.py"（台本から見た場所）があれば、その中の SHAPES を足す。形.py は `from props import *` で始め、下の形と同じ書き方をする"""
    if q.get('shapes'): SHAPES.update(runpy.run_path(os.path.join(base, q['shapes']))['SHAPES'])
def fit(q, sk):
    """台本に "fit": 腰の高さ（m）があれば、その体で作った台本とみなし、背の差の分だけ、台と、台の上の物・手を置く所・カメラの見る先を上下にずらす"""
    if not q.get('fit'): return
    T = [v for v in q['set'].values() if v['shape'] == 'table']; h = max(v.get('opt', {}).get('h', .84) for v in T) if T else .84; r = float(sk.T['hips'][1]) / q['fit']; dy = round(h * (r - 1), 3); up = lambda p: [p[0], round(p[1] + dy, 4), p[2]]
    if abs(dy) < .008: return
    for v in q['set'].values():
        if v['shape'] == 'table': v['opt'] = {**v.get('opt', {}), 'h': round(v.get('opt', {}).get('h', .84) + dy, 4)}; continue
        if v.get('on'): continue
        v['pos'] = up(v['pos'])
        for k in v.get('keys', []): k[1] = up(k[1])
    for H in q.get('hands', {}).values():
        for e in H:
            if 'spot' in e: e['spot'] = up(e['spot'])
    for s in q.get('camera', {}).get('shots', []):
        a = s.get('at')
        if isinstance(a, list): s['at'] = up(a) if isinstance(a[0], (int, float)) else [up(x) if isinstance(x, list) else x for x in a]
    print(f'Adjusted table and props by {dy * 100:+.1f} cm to fit character height (table height {h + dy:.3f} m)')
def export(name, **k):
    """見る道具へ渡す形。色は、光の向きで少し明暗をつけて点ごとに焼く"""
    s = SHAPES[name](**k); out = []
    for m in s['mesh']:
        N = m['N']; b = m['light']; t = np.clip((N @ L) * 1.6 + .15, -1, 1); c = np.array(m['col'], float)[None] * (1 + b * t[:, None] * np.array([1., 1., .96])); r = lambda a, n=5: np.round(np.asarray(a, float), n).ravel().tolist(); o = dict(v=r(m['V']), t=np.asarray(m['T']).ravel().astype(int).tolist(), c=r(c.clip(0, 255) / 255, 4), alpha=m['alpha'])
        if m['line']: n = m.get('NS', N); o['n'] = r(n, 4); o['line'] = m['line']
        if m.get('level'): o['level'] = float(m['level']); o['base'] = m['base']
        out.append(o)
    return dict(parts=out), s
