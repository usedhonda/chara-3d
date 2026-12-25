"""物の形に合わせて、手の形を決める。指は「太さのある節」、物は「中の詰まった形」として、触れていて、めりこまない曲げをさがす。
手の座標: 手首が原点、x 指先の向き、y 手の甲の向き、z 親指の向き（m。左右とも同じ。右手は x を裏返して使う）。角度は度"""
import json, struct, numpy as np
from scipy.spatial.transform import Rotation as R
FING = ('Index', 'Middle', 'Ring', 'Little'); SEG = ('Proximal', 'Intermediate', 'Distal'); TSEG = ('Metacarpal', 'Proximal', 'Distal'); CT = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
# 手の形 = 21個の角度。指ごとに [親指の側への開き, 付け根, 中, 先]、親指は [手のひらの前へ, 人さし指へ寄せる, ねじり, 付け根の曲げ, 先の曲げ]
def shape(index, middle, ring, little, thumb): return np.array([*index, *middle, *ring, *little, *thumb], float)
REST = shape((2, 12, 22, 12), (0, 16, 24, 13), (-1, 20, 26, 14), (-3, 24, 28, 14), (34, 10, 24, 6, 10))   # 力を抜いた手
OPEN = shape((4, 2, 14, 8), (0, 4, 16, 9), (-3, 6, 18, 10), (-7, 8, 20, 10), (34, 6, 26, 5, 8))         # 持つ前、離す時の開いた手
WIDE = shape((4, 2, 14, 8), (0, 4, 16, 9), (-3, 6, 18, 10), (-7, 8, 20, 10), (6, -26, 8, 0, 2))           # 器の横や盆に近づく時の、親指を横へ大きく開いた手
THUMB = np.array([(34, -2, 22, 4, 6), (24, -10, 18, 2, 5), (16, -17, 14, 0, 4), (6, -26, 8, 0, 2), (75, -30, 45, 0, 0), (62, -40, 40, 0, 4), (85, -18, 60, 0, 0)], float)   # 親指の、ほかの開き方（横へ、手のひらの前へ大きく）
T0, TA = np.array([np.sqrt(.5), 0, np.sqrt(.5)]), np.array([np.sqrt(.5), 0, -np.sqrt(.5)])   # 親指の元の向きと、曲げる軸
rv = lambda axis, a: R.from_rotvec(np.radians(np.asarray(a, float))[..., None] * np.asarray(axis, float))
def thumb_base(p, q, ro): return rv([0, 1, 0], q) * rv(TA, p) * rv(T0, ro)
def rotations(sd, V):
    """V: (コマ, 21) の角度。返す: 指の骨ごとの、親に対する回転"""
    g = 1 if sd == 'left' else -1; m = lambda r: R.from_rotvec(r.as_rotvec() * [1, g, g]); o = {}
    for i, f in enumerate(FING): a = V[:, i * 4:i * 4 + 4]; o[sd + f + SEG[0]] = m(rv([0, -1, 0], a[:, 0]) * rv([0, 0, -1], a[:, 1])); o[sd + f + SEG[1]] = m(rv([0, 0, -1], a[:, 2])); o[sd + f + SEG[2]] = m(rv([0, 0, -1], a[:, 3]))
    a = V[:, 16:]; o[sd + 'Thumb' + TSEG[0]] = m(thumb_base(a[:, 0], a[:, 1], a[:, 2])); o[sd + 'Thumb' + TSEG[1]] = m(rv(TA, a[:, 3])); o[sd + 'Thumb' + TSEG[2]] = m(rv(TA, a[:, 4])); return o
class Hand:
    """皮ふの点から、指の節の場所と太さ、手のひらの面を読む"""
    def __init__(s, path, sk):
        b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; g = json.loads(b[20:20 + n]); B = b[28 + n:]; H = g['extensions']['VRMC_vrm']['humanoid']['humanBones']; N = g['nodes']; up = {c: i for i, a in enumerate(N) for c in a.get('children', [])}
        def acc(i): a = g['accessors'][i]; v = g['bufferViews'][a['bufferView']]; k = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)[a['type']]; d = np.dtype(CT[a['componentType']]); return np.ndarray((a['count'], k), d, B, v.get('byteOffset', 0) + a.get('byteOffset', 0), (v.get('byteStride') or d.itemsize * k, d.itemsize)).astype(float)
        def world(i): a = N[i]; M = np.eye(4); M[:3, :3] = R.from_quat(a.get('rotation', [0, 0, 0, 1])).as_matrix() * np.array(a.get('scale', [1, 1, 1]), float); M[:3, 3] = a.get('translation', [0, 0, 0]); return world(up[i]) @ M if i in up else M
        name = {v['node']: k for k, v in H.items()}; V, W = [], []
        for nd in N:   # 重みのある網を、T-poseに直した点の集まりにする。外の線（裏返しの殻）は太さが違うので使わない
            if 'mesh' not in nd or 'skin' not in nd: continue
            k = g['skins'][nd['skin']]; I = acc(k['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1); M = np.array([world(j) for j in k['joints']]) @ I; nm = np.array([name.get(j, '') for j in k['joints']])
            for p in g['meshes'][nd['mesh']]['primitives']:
                A = p['attributes']; m = g['materials'][p.get('material', 0)]
                if 'JOINTS_0' not in A or 'line' in (nd.get('name', '') + m.get('name', '')).lower(): continue
                j = acc(A['JOINTS_0']).astype(int); w = acc(A['WEIGHTS_0']); w /= np.maximum(w.sum(1, keepdims=True), 1e-9); t = nm[j[np.arange(len(j)), w.argmax(1)]]; h = np.array([a.startswith('left') and ('Hand' in a or any(f in a for f in FING + ('Thumb',))) for a in t])
                if h.any(): q = np.c_[acc(A['POSITION'])[h], np.ones(h.sum())]; V.append(np.einsum('nk,nkij,nj->ni', w[h], M[j[h]], q)[:, :3]); W.append(t[h])
        V, W = np.concatenate(V), np.concatenate(W); C = V - sk.T['leftHand']; s.J, s.r = {}, {}
        for f in FING + ('Thumb',):
            seg = ['left' + f + l for l in (TSEG if f == 'Thumb' else SEG)]; J = np.array([sk.T[l] - sk.T['leftHand'] for l in seg]); d = J[2] - J[1]; d /= np.linalg.norm(d); across = lambda q: np.linalg.norm(q - np.outer(q @ d, d), axis=1); mid = [np.median(across(C[W == l] - J[i])) for i, l in enumerate(seg)]
            P = C[W == seg[2]] - J[2]; x = P @ d; end = x.max(); r3 = np.median(across(P[(x > end - .0065) & (x < end - .0025)])); s.J[f] = np.vstack([J, J[2] + d * (end - r3)]); s.r[f] = np.array([mid[0] * 1.03, (mid[0] + mid[1]) / 2, (mid[1] + mid[2]) / 2, r3])
        q = C[(W == 'leftHand') & (C[:, 0] > 0)]; s.end = q[:, 0].max(); s.palm = q; X = np.linspace(.004, s.end - .004, 14); b = [q[np.abs(q[:, 0] - x) < .006] for x in X]; s.slab = np.array([[x, (a[:, 1].max() + a[:, 1].min()) / 2, (a[:, 2].max() + a[:, 2].min()) / 2, np.ptp(a[:, 1]) / 2, np.ptp(a[:, 2]) / 2] for x, a in zip(X, b)])
    U = ((0, .35), (0, .7), (0, 1.), (1, .35), (1, .7), (1, 1.), (2, .4), (2, .72), (2, 1.))   # 節の上で計る所
    def finger(s, f, A):
        """A: (組, 4) の角度。返す: 計る所の中心 (組, 9, 3) と太さ (9,)"""
        J, r = s.J[f], s.r[f]; L = np.linalg.norm(np.diff(J, axis=0), axis=1); t = np.radians(np.cumsum(A[:, 1:], 1)); h = np.radians(A[:, 0]); D = np.stack([np.cos(t) * np.cos(h)[:, None], -np.sin(t), np.cos(t) * np.sin(h)[:, None]], -1); P = np.concatenate([np.zeros((len(A), 1, 3)), np.cumsum(D * L[None, :, None], 1)], 1) + J[0]
        return np.stack([P[:, i] * (1 - u) + P[:, i + 1] * u for i, u in s.U], 1), np.array([r[i] * (1 - u) + r[i + 1] * u for i, u in s.U])
    def thumb(s, A):
        """返す: 中心 (組, 9, 3)、太さ、腹の向き (組, 3)（先の節）"""
        J, r = s.J['Thumb'], s.r['Thumb']; L = np.linalg.norm(np.diff(J, axis=0), axis=1); a = thumb_base(A[:, 0], A[:, 1], A[:, 2]); b = a * rv(TA, A[:, 3]); c = b * rv(TA, A[:, 4]); P = np.stack([np.tile(J[0], (len(A), 1)), J[0] + a.apply(T0) * L[0], J[0] + a.apply(T0) * L[0] + b.apply(T0) * L[1], J[0] + a.apply(T0) * L[0] + b.apply(T0) * L[1] + c.apply(T0) * L[2]], 1)
        return np.stack([P[:, i] * (1 - u) + P[:, i + 1] * u for i, u in s.U], 1), np.array([r[i] * (1 - u) + r[i + 1] * u for i, u in s.U]), c.apply([0, -1., 0])
    def inpalm(s, P):
        """点が手のひらの面からどれだけ離れているか（中は−）"""
        x = P[..., 0]; b = s.slab; cy, cz, hy, hz = [np.interp(x, b[:, 0], b[:, i]) for i in (1, 2, 3, 4)]; k = (np.abs((P[..., 1] - cy) / hy) ** 2.3 + np.abs((P[..., 2] - cz) / hz) ** 2.3) ** (1 / 2.3); return np.where((x > b[0, 0]) & (x < s.end), (k - 1) * hy, .05)
class Solid:
    """物の中の詰まった形。d(点) = 表面までの距離（中は−）"""
    def __init__(s, sh):
        s.L = []
        for m in sh['mesh']:
            if m.get('level') or 'solid' not in m: continue
            k = m['solid']
            if k[0] == 'lathe': p = k[1][:k[1][:, 1].argmax() + 1]; p = p if p[0, 0] < 1e-6 else np.vstack([[0, p[0, 1]], p]); s.L.append(('lathe', np.vstack([p, [0, p[-1, 1]]])))   # 外がわの形だけを使い、器の中も詰まっているとみなす
            else: s.L.append(k)
        s.rim = len(s.L) if sh.get('rim') else None; s.L += [sh['rim']] if sh.get('rim') else []   # 盆や皿の、親指をかけるふち
    def d(s, P, part=None): L = s.L if part is None else [s.L[part]]; return np.min([getattr(s, k[0])(P, *k[1:]) for k in L], 0) if L else np.full(len(P), 9.)
    def part(s, at): return int(np.argmin([getattr(s, k[0])(at[None], *k[1:])[0] for k in s.L]))   # at のある部品（取っ手なら、取っ手だけ）
    def lathe(s, P, p):
        q = np.stack([np.hypot(P[:, 0], P[:, 2]), P[:, 1]], 1); a, e = p[:-1], np.diff(p, axis=0); w = q[:, None] - a; t = np.clip((w * e).sum(-1) / np.maximum((e * e).sum(-1), 1e-12), 0, 1); d = np.linalg.norm(w - e * t[..., None], axis=-1).min(1); y = q[:, 1:]; lo, hi = np.minimum(a[:, 1], p[1:, 1]), np.maximum(a[:, 1], p[1:, 1]); x = np.where((y >= lo) & (y <= hi) & (hi - lo > 1e-9), a[:, 0] + e[:, 0] * (y - a[:, 1]) / np.where(np.abs(e[:, 1]) > 1e-9, e[:, 1], 1), -1).max(1); return np.where(q[:, 0] < x, -d, d)
    def pipe(s, P, f, r): a, e = f[:-1], np.diff(f, axis=0); w = P[:, None] - a; t = np.clip((w * e).sum(-1) / np.maximum((e * e).sum(-1), 1e-12), 0, 1); return (np.linalg.norm(w - e * t[..., None], axis=-1) - (r[:-1] * (1 - t) + r[1:] * t)).min(1)
    def box(s, P, lo, hi): q = np.abs(P - (lo + hi) / 2) - (hi - lo) / 2; return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)
soft = lambda g: g * g / (g * g + 9) + g / 40   # すきま（mm）の損。3mm で半分
hurt = lambda d, a=.4: np.maximum(-d * 1000 - a, 0) ** 2 * 1.5   # めりこみの損。皮ふのへこみ 0.4mm までは数えない
class Fit:
    """ある向きに置いた手と、まわりの物。D(点) は、手の座標の点から物の表面までの距離"""
    def __init__(s, hand, sd, Q, items, part=None, grids=None):
        """items: [(Solid, 位置, 向き)]。1つ目が持つ物。part: 親指を置く部品。grids: (全部, 持つ物だけ) の升目。あれば速い"""
        s.h, s.g, s.Q, s.items, s.part, s.grids, s.W = hand, 1 if sd == 'left' else -1, Q, items, part, grids, np.zeros(3)
    def D(s, P, only=False, part=False):
        X = s.W + s.Q.apply(P.reshape(-1, 3) * [s.g, 1, 1])
        if part and s.part is not None: d = s.items[0][0].d(s.items[0][2].inv().apply(X - s.items[0][1]), s.part)
        elif s.grids: d = s.grids[only].d(X)
        else: d = np.min([o.d(r.inv().apply(X - p)) for o, p, r in (s.items[:1] if only else s.items)], 0)
        return d.reshape(P.shape[:-1])
    def put(s, at, a, c):
        """持つ所 at が、手首から a、手のひらの真ん中から c の所に来るように、手のひらが触れるまで近づける"""
        q = s.h.palm; q = q[q[:, 1] < np.interp(q[:, 0], s.h.slab[:, 0], s.h.slab[:, 1])][::3 if s.grids else 2]; S = [s.h.finger(f, np.array([[0, 12., 0, 0]])) for f in FING]; X, r = np.concatenate([x[0][0, :2] for x in S]), np.concatenate([x[1][:2] for x in S]); base = at - s.Q.apply([a * s.g, 0, c])
        def gap(b): s.W = base + s.Q.apply([0, b, 0]); return min(s.D(q, True).min() + .0010, (s.D(X, True) - r).min() + .0004)
        lo, hi = -.02, .07
        for _ in range(9 if s.grids else 14): m = (lo + hi) / 2; lo, hi = (lo, m) if gap(m) >= 0 else (m, hi)
        gap(hi); return hi
    def rest_on(s, at, K):
        """台の上の点 at の真上に手を置き、似せる形の指か手のひらが触れるまで下ろす"""
        q = s.h.palm[::3]; S = [s.h.finger(f, K['like'][None, i * 4:i * 4 + 4]) for i, f in enumerate(FING)]; X, r = np.concatenate([a[0][0] for a in S]), np.concatenate([a[1] for a in S]); base = (at - s.Q.apply([K['a'][0] * s.g, 0, 0])) * [1, 0, 1]
        def gap(y): s.W = base + [0, y, 0]; return min(s.D(q, True).min() + .0008, (s.D(X, True) - r).min() + .0006)
        y = at[1] + .1; y -= gap(y); return gap(y)
    def finger(s, f, touch, like, w_like=.15, coarse=False, limit=(-12, 92)):
        """1本の指。touch: 節ごとの「触れてほしさ」。like: 似せる角度"""
        h = s.h; g1, g2, g3 = np.meshgrid(np.arange(-10, 91, 10.), np.arange(0, 111, 10.), np.arange(0, 81, 10.), indexing='ij'); A = np.stack([g1, g2, g3], -1).reshape(-1, 3); A = A[np.abs(A[:, 2] - .62 * A[:, 1]) < 34]
        def cost(A):
            X, r = h.finger(f, np.c_[np.full(len(A), like[0]), A]); d = s.D(X) - r; pen = hurt(d).sum(1) + hurt(h.inpalm(X[:, 4:]) - r[4:], 1.).sum(1); gap = np.maximum(np.stack([d[:, :3].min(1), d[:, 3:6].min(1), d[:, 6:].min(1)], 1), 0) * 1000
            return pen + (soft(gap) * touch).sum(1) + ((A[:, 2] - .62 * A[:, 1]) / 24) ** 2 * .2 + (((A - like[1:]) / 28) ** 2).sum(1) * w_like + (np.maximum(A[:, 0] - 30 - A[:, 1], 0) / 22) ** 2 + np.maximum(limit[0] - A[:, 0], 0) ** 2 + np.maximum(A[:, 0] - limit[1], 0) ** 2
        c = cost(A); B = A[np.argsort(c)[:3]]
        for st in (5., 2.5, 1.2)[:1 if coarse else 3]: o = np.stack(np.meshgrid(*[[-st, 0, st]] * 3, indexing='ij'), -1).reshape(-1, 3); A = (B[:, None] + o).reshape(-1, 3); A[:, 1:] = np.clip(A[:, 1:], [0, 0], [112, 85]); c = cost(A); B = A[np.argsort(c)[:3]]
        return np.r_[like[0], B[0]], c.min()
    def fingers(s, touch, like, w_like=.15, coarse=False):
        """中指から決め、となりの指は、決まった指に似せる"""
        V = np.array(like, float); tot = 0
        for f, nb in (('Middle', None), ('Index', 'Middle'), ('Ring', 'Middle'), ('Little', 'Ring')):
            i = FING.index(f) * 4; l = V[i:i + 4].copy()
            if nb: j = FING.index(nb) * 4; l[1:] = V[j + 1:j + 4]
            V[i:i + 4], c = s.finger(f, touch, l, w_like, coarse); tot += c
        return V, tot
    def thumb(s, V, touch=3., like=(35, 5, 25, 12, 22), seed=0, only_obj=False):
        """親指。腹が、物か、ほかの指に当たる所をさがす"""
        h = s.h; F = [h.finger(f, V[None, i * 4:i * 4 + 4]) for i, f in enumerate(FING)]; Fx, Fr = np.concatenate([a[0][0] for a in F]), np.concatenate([a[1] for a in F]); like = np.array(like, float)
        def cost(A):
            X, r, n = h.thumb(A); d = s.D(X) - r; df = (np.linalg.norm(X[:, :, None] - Fx, axis=-1) - Fr).min(2) - r; pen = hurt(d[:, 1:]).sum(1) + hurt(df[:, 3:], .6).sum(1) + hurt(h.inpalm(X[:, 5:]) - r[5:], 1.).sum(1); hd = lambda P: s.D(P, part=True); dh = hd(X[:, 7:9]) - r[7:9]; face = 1 + np.clip((hd(X[:, 8] + n * .004) - hd(X[:, 8])) / .004, -1, 1); on = soft(np.maximum(dh.min(1), 0) * 1000) + .25 * face; of = soft(np.maximum(df[:, 7:].min(1), 0) * 1000) + .45 + 9 * only_obj
            return pen + touch * np.minimum(on, of) + (((A - like) / [30, 24, 30, 26, 30]) ** 2).sum(1) * .22 + ((A[:, 2] - .7 * A[:, 0]) / 40) ** 2 * .2 + (np.maximum(A - [80, 45, 95, 60, 80], 0) ** 2).sum(1) + (np.maximum([-5, -28, -10, -8, -12] - A, 0) ** 2).sum(1)
        A = np.stack(np.meshgrid([0, 15, 30, 45, 60, 75.], [-20, -5, 10, 25, 40.], [0, 30, 60, 85.], [0, 15, 30, 45.], [0, 20, 40, 60.], indexing='ij'), -1).reshape(-1, 5); c = cost(A); B = A[np.argsort(c)[:12]]; rg = np.random.default_rng(seed)
        for sg in (7., 4., 2., 1.): A = np.concatenate([B, (B[:, None] + rg.normal(0, sg, (len(B), 40, 5))).reshape(-1, 5)]); c = cost(A); B = A[np.argsort(c)[:12]]
        return B[0], c.min()
    def way(s, V, a, n=15):
        """開いた手 a から、持つ形 V まで閉じていく途中の角度 (n, 21)。指ごとに、物に当たらない閉じ方を選ぶ（いっしょに、指先から、付け根から、かぎ形にしてから）。親指は、開き方も選ぶ。当たる深さの合計（mm）も返す"""
        h = s.h; x = np.linspace(0, 1, n)[:, None]; o = np.zeros((n, 21)); bad = 0.; arc = lambda A, C, B: (1 - x) ** 2 * A + 2 * x * (1 - x) * C + x ** 2 * B
        for i in range(5):
            k = slice(16, 21) if i == 4 else slice(i * 4, i * 4 + 4); B = V[k]; r = 3 if i == 4 else 2; best = None
            for u, A in enumerate([a[k], *THUMB] if i == 4 else [a[k]]):
                C = [(A + B) / 2, np.r_[A[:r], B[r:]], np.r_[B[:r], A[r:]]] + ([A + [10, -30, 0, 0, 0], np.r_[B[0] + 25, A[1] - 25, B[2], A[3:]]] if i == 4 else [np.r_[A[0], A[1] - 6, max(B[2], q) + p, max(B[3], 55) + p / 2] for q, p in ((80, 20), (95, 45), (105, 80))])
                for j, c in enumerate(C):
                    P = arc(A, c, B); P[:, r:] = np.clip(P[:, r:], -10, 125); X, rr = (h.thumb(P) if i == 4 else h.finger(FING[i], P))[:2]; f = np.maximum(-(s.D(X) - rr) * 1000 - 1.2, 0).max() + j * .05 + u * .3
                    if best is None or f < best[0]: best = (f, P)
            o[:, k] = best[1]; bad += best[0]
        return o, bad
    def report(s, V):
        """節ごとの、物の表面までの距離（mm）。親指は、ほかの指までの距離も"""
        o = {}; F = {f: s.h.finger(f, V[None, i * 4:i * 4 + 4]) for i, f in enumerate(FING)}
        for f, (X, r) in F.items(): d = (s.D(X)[0] - r) * 1000; o[f] = [d[:3].min(), d[3:6].min(), d[6:].min()]
        X, r, _ = s.h.thumb(V[None, 16:]); d = (s.D(X)[0] - r) * 1000; Fx, Fr = np.concatenate([a[0][0] for a in F.values()]), np.concatenate([a[1] for a in F.values()]); df = ((np.linalg.norm(X[0][:, None] - Fx, axis=-1) - Fr).min(1) - r) * 1000; o['Thumb'] = [d[3:6].min(), d[6:].min(), df[6:].min()]; o['palm'] = [s.D(s.h.palm).min() * 1000]; return o
class Balls:
    """もう片方の手の指（玉の集まり）"""
    def __init__(s, c, r): s.c, s.r = c, r
    def d(s, P): return (np.linalg.norm(P[:, None] - s.c, axis=2) - s.r).min(1)
class Lid:
    """器の口の上（指を出さない所）"""
    def __init__(s, r, y): s.r, s.y = r, y
    def d(s, P): q = np.stack([np.hypot(P[:, 0], P[:, 2]) - s.r, s.y - P[:, 1]], 1); return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)
class Grid:
    """持つ所のまわりの、表面までの距離を 5mm の升目にExportedたもの。さがす時はこれを使い、決める時は元の形で計り直す"""
    def __init__(s, f, at, half=.115, h=.005): s.lo, s.h = at - half, h; x = np.arange(0, 2 * half + h / 2, h); m = len(x); P = np.stack(np.meshgrid(x, x, x, indexing='ij'), -1).reshape(-1, 3) + s.lo; s.v = np.concatenate([f(p) for p in np.array_split(P, 16)]).reshape(m, m, m)
    def d(s, P): from scipy.ndimage import map_coordinates; return map_coordinates(s.v, ((P - s.lo) / s.h).T, order=1, mode='nearest')
class Plane:
    """台の上の面。高さ 0 より下が中"""
    def d(s, P): return P[:, 1]
KIND = dict(   # 持ち方の種類: 節ごとの触れてほしさ、似せる角度、手首から持つ所まで、開いた手、近づく向き [指先, 手のひら]、触れていてほしい指の数
 bar=dict(touch=(.6, 1.2, 1.5), like=shape(*[(0, 45, 72, 45)] * 4, (35, 5, 25, 12, 22)), a=(.064, .070, .076, .082), c=(-.003, -.011, .005, .012), thumb=3., open=OPEN, back=(.015, .050), need=4),
 side=dict(touch=(1., 1., 1.2), like=shape((2, 22, 30, 18), (0, 24, 30, 18), (-2, 26, 30, 18), (-4, 28, 30, 18), (45, 0, 45, 10, 20)), a=(.058, .064, .070, .076), c=(-.003,), thumb=3., open=WIDE, back=(.0, .055), need=4),
 tray=dict(touch=(.7, .7, 1.), like=shape((4, 3, 6, 4), (0, 3, 6, 4), (-3, 4, 7, 4), (-7, 5, 8, 5), (50, 0, 45, 14, 24)), a=(.075, .068, .082), c=(-.003,), thumb=3., open=WIDE, back=(.0, .045), need=4),
 table=dict(touch=(0., .2, 1.6), like=shape((4, 10, 20, 10), (0, 12, 22, 11), (-3, 14, 24, 12), (-7, 16, 26, 12), (24, -6, 24, 4, 8)), a=(.090,), c=(0.,), thumb=2., open=shape((5, 0, 12, 6), (0, 2, 14, 7), (-4, 4, 16, 8), (-8, 6, 18, 8), (28, -12, 26, 0, 4)), back=(.0, .045), need=4))
def comfort(sd, Qh, inf):
    """腕の楽さ（コマごとの損）。手首の前後の曲げ、横の曲げ、前腕のひねり、胴への当たり、届かなさ"""
    g = 1 if sd == 'left' else -1; v = Qh.inv().apply(inf['F']) * [g, 1, 1]; bend = np.degrees(np.arctan2(v[:, 1], v[:, 0])); dev = np.degrees(np.arctan2(v[:, 2], np.hypot(v[:, 0], v[:, 1]))); return (bend / 38) ** 2 + np.where(dev > 0, dev / 24, dev / 14) ** 2 + (inf['roll'] / 85) ** 2 + (inf['clash'] / .008) ** 2 + (inf['miss'] / .002) ** 2
if __name__ == '__main__':
    import sys; from skel import Skel
    h = Hand(sys.argv[1], Skel(sys.argv[1]))
    for f in FING + ('Thumb',): print(f, 'joints', np.round(h.J[f] * 1000, 1).tolist(), 'radius', np.round(h.r[f] * 1000, 1).tolist())
    print('Palm (distance from wrist, center height, center offset, half thickness, half width)'); print(np.round(h.slab * 1000, 1))
