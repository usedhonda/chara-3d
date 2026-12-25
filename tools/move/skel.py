"""VRM の骨組みを読み、手足の先の位置から関節の角度を求める。
座標は VRM と同じ m（x 本人の左＋、y 上＋、z 前＋）。回転はすべて「T-pose = 0」を基準にした世界での向き"""
import json, struct, numpy as np
from scipy.spatial.transform import Rotation as R
SG = dict(left=1, right=-1); I = R.identity()
PAR = dict(spine='hips', chest='spine', upperChest='chest', neck='upperChest', head='neck')
for s in SG:
    PAR.update({s + 'Shoulder': 'upperChest', s + 'UpperArm': s + 'Shoulder', s + 'LowerArm': s + 'UpperArm', s + 'Hand': s + 'LowerArm', s + 'UpperLeg': 'hips', s + 'LowerLeg': s + 'UpperLeg', s + 'Foot': s + 'LowerLeg', s + 'Toes': s + 'Foot'})
    for f, L in dict(Thumb=('Metacarpal', 'Proximal', 'Distal'), **{k: ('Proximal', 'Intermediate', 'Distal') for k in ('Index', 'Middle', 'Ring', 'Little')}).items():
        p = s + 'Hand'
        for l in L: PAR[s + f + l] = p; p = s + f + l
ORDER = ['hips'] + list(PAR)
def unit(v): v = np.asarray(v, float); return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def ss(x): x = np.clip(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10)
class Skel:
    def __init__(s, path):
        s.path = path; b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; g = json.loads(b[20:20 + n]); N = g['nodes']; up = {c: i for i, a in enumerate(N) for c in a.get('children', [])}
        def w(i): a = N[i]; t = np.array(a.get('translation', [0, 0, 0]), float); q = R.from_quat(a.get('rotation', [0, 0, 0, 1])); return (t, q) if i not in up else ((lambda P, Q: (P + Q.apply(t), Q * q))(*w(up[i])))
        H = g['extensions']['VRMC_vrm']['humanoid']['humanBones']; s.T = {k: w(v['node'])[0] for k, v in H.items()}; T = s.T; s.bones = [b for b in ORDER if b in T]; s.scale = T['hips'][1] / .93
        for sd in SG: h = T[sd + 'Foot']; b = T.get(sd + 'Toes', h + [0, 0, .09]); T[sd + 'Heel'] = np.array([h[0], 0, h[2] - .035 * s.scale]); T[sd + 'Ball'] = np.array([b[0], 0, b[2]]); T[sd + 'Tip'] = np.array([b[0], 0, b[2] + .05 * s.scale])
        s.torso = s.trunk(g, open(path, 'rb').read()); s.skull = s.cranium(g, open(path, 'rb').read())
    def trunk(s, g, b):
        """胴の太さ: 胴の骨で動く点を高さごとに切り、[高さ, 横の中心, 奥の中心, 半分の幅, 半分の厚み] にする。腕が胴に入っていないかを見るのに使う"""
        n = struct.unpack('<I', b[12:16])[0]; B = b[20 + n + 8:]; CT = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
        def acc(i): a = g['accessors'][i]; v = g['bufferViews'][a['bufferView']]; k = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4)[a['type']]; d = np.dtype(CT[a['componentType']]); o = v.get('byteOffset', 0) + a.get('byteOffset', 0); st = v.get('byteStride') or d.itemsize * k; return np.stack([np.frombuffer(B, d, a['count'], o + j * d.itemsize) if st == d.itemsize * k and k == 1 else np.ndarray(a['count'], d, B, o + j * d.itemsize, (st,)) for j in range(k)], 1)
        H = g['extensions']['VRMC_vrm']['humanoid']['humanBones']; core = {H[k]['node'] for k in ('hips', 'spine', 'chest', 'upperChest') if k in H}; V = []
        for nd in g['nodes']:
            if 'mesh' not in nd or 'skin' not in nd: continue
            J = np.array(g['skins'][nd['skin']]['joints'])
            for q in g['meshes'][nd['mesh']]['primitives']:
                A = q['attributes']
                if 'JOINTS_0' not in A: continue
                w = acc(A['WEIGHTS_0']).astype(float); w /= np.maximum(w.sum(1, keepdims=True), 1e-9); V.append(acc(A['POSITION']).astype(float)[(np.isin(J[acc(A['JOINTS_0'])], list(core)) * w).sum(1) > .9])
        V = np.concatenate(V); y0, y1 = s.T['hips'][1] - .02 * s.scale, s.T['leftUpperArm'][1] - .06 * s.scale; o = []
        for y in np.linspace(y0, y1, 12):
            P = V[np.abs(V[:, 1] - y) < .02 * s.scale]
            if len(P) > 20: (x0, z0), (x1, z1) = np.percentile(P[:, [0, 2]], 2, 0), np.percentile(P[:, [0, 2]], 98, 0); o.append([y, (x0 + x1) / 2, (z0 + z1) / 2, (x1 - x0) / 2, (z1 - z0) / 2])
        return np.array(o)
    def cranium(s, g, b):
        """頭の太さ: 頭の骨と、その下の骨（髪のゆれ、頭の飾り）で動く点を高さごとに切る。並びは胴と同じ。外の線の殻は使わない"""
        n = struct.unpack('<I', b[12:16])[0]; B = b[20 + n + 8:]; CT = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}; N = g['nodes']
        def acc(i): a = g['accessors'][i]; v = g['bufferViews'][a['bufferView']]; k = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4)[a['type']]; d = np.dtype(CT[a['componentType']]); return np.ndarray((a['count'], k), d, B, v.get('byteOffset', 0) + a.get('byteOffset', 0), (v.get('byteStride') or d.itemsize * k, d.itemsize))
        def under(i): return {i}.union(*[under(c) for c in N[i].get('children', [])])
        head = list(under(g['extensions']['VRMC_vrm']['humanoid']['humanBones']['head']['node'])); V = []
        for nd in N:
            if 'mesh' not in nd or 'skin' not in nd: continue
            J = np.array(g['skins'][nd['skin']]['joints'])
            for q in g['meshes'][nd['mesh']]['primitives']:
                A = q['attributes']
                if 'JOINTS_0' not in A or 'line' in (nd.get('name', '') + g['materials'][q.get('material', 0)].get('name', '')).lower(): continue
                w = acc(A['WEIGHTS_0']).astype(float); w /= np.maximum(w.sum(1, keepdims=True), 1e-9); V.append(acc(A['POSITION']).astype(float)[(np.isin(J[acc(A['JOINTS_0'])], head) * w).sum(1) > .9])
        V = np.concatenate(V); Y = np.linspace(V[:, 1].min(), V[:, 1].max(), 16); h = (Y[1] - Y[0]) / 2; o = []
        for y in Y:
            P = V[np.abs(V[:, 1] - y) < h]
            if len(P) > 20: (x0, z0), (x1, z1) = np.percentile(P[:, [0, 2]], 1, 0), np.percentile(P[:, [0, 2]], 99, 0); o.append([y, (x0 + x1) / 2, (z0 + z1) / 2, (x1 - x0) / 2, (z1 - z0) / 2])
        return np.array(o)
    def inhead(s, X, r, Qh, Ph):
        """点 X が、頭（髪と飾りを含む）へどれだけ入っているか（m）"""
        return s.inside(X, r, Qh, Ph, s.skull, 'head')
    def inside(s, X, r, Qc, Pc, b=None, bone='chest'):
        """点 X（コマ×3、太さ r）が、胴へどれだけ入っているか（m。0 = 入っていない）"""
        p = Qc.inv().apply(X - Pc) + s.T[bone]; b = s.torso if b is None else b; y = np.clip(p[:, 1], b[0, 0], b[-1, 0]); cx, cz, a, c = [np.interp(y, b[:, 0], b[:, i]) for i in (1, 2, 3, 4)]; dx, dz = p[:, 0] - cx, p[:, 2] - cz; k = (np.abs(dx / (a + r)) ** 2.5 + np.abs(dz / (c + r)) ** 2.5) ** .4; L = np.hypot(dx, dz); return np.where((k < 1) & (p[:, 1] > b[0, 0] - .03) & (p[:, 1] < b[-1, 0] + .02), np.minimum(L / np.maximum(k, 1e-3) - L, .2), 0.)
    def clash(s, A, E, W, Qc, Pc):
        """上腕の先半分・肘・前腕が、胴へ入っている深さの最大（コマごと）"""
        z = s.scale; return np.max([s.inside(A + (E - A) * u, .034 * z, Qc, Pc) for u in (.7, .85)] + [s.inside(E + (W - E) * u, (.036 - .010 * u) * z, Qc, Pc) for u in (0, .2, .4, .6, .8, 1.)], 0)
    def off(s, a, b): return s.T[b] - s.T[a]
    def fk(s, Q, hips):
        """Q: {骨: 世界での向き R（コマごと）}。返す: 各骨の位置"""
        P = {'hips': hips}
        for b in s.bones[1:]:
            p = PAR[b]
            while p not in s.T: p = PAR[p]
            P[b] = P[p] + Q[p].apply(s.off(p, b))
        return P
    def local(s, Q):
        o = {}
        for b in s.bones:
            if b not in Q: continue
            if b == 'hips': o[b] = Q[b]; continue
            p = PAR[b]
            while p not in s.T: p = PAR[p]
            o[b] = Q[p].inv() * Q[b]
        return o
    def two(s, A, C, l1, l2, pole):
        """2本の骨。A 付け根、C 先の目標、pole 肘（膝）を向けたい方向。返す: 肘の位置、届いた先、届かなかった長さ"""
        d = C - A; L = np.linalg.norm(d, axis=1); M = (l1 + l2) * .9985; D = np.minimum(L, M); u = unit(d); x = (l1 ** 2 - l2 ** 2 + D ** 2) / (2 * D); h = np.sqrt(np.maximum(l1 ** 2 - x ** 2, 0)); v = unit(pole - (pole * u).sum(1, keepdims=True) * u); return A + u * x[:, None] + v * h[:, None], A + u * D[:, None], np.maximum(L - D, 0)
    def frame(s, a0, b0, a, b):
        """a0→a（ぴったり）、b0→b（近く）に向ける回転"""
        a0, a = unit(a0), unit(a); f = lambda p, q: np.stack([p, unit(q - (q * p).sum(-1, keepdims=True) * p), np.cross(p, unit(q - (q * p).sum(-1, keepdims=True) * p))], -1); return R.from_matrix(f(a, np.broadcast_to(b, a.shape)) @ np.broadcast_to(f(a0[None], np.asarray(b0, float)[None])[0].T, (len(a), 3, 3)))
    def back(s, Qb, A, E):
        """上腕が、胸から見て真後ろへ何度行っているか。人の肩は、腕を上げたままひじを背中の後ろへは回せない"""
        return np.degrees(np.arcsin(np.clip(-Qb.inv().apply(unit(E - A))[:, 2], -1, 1)))
    def arm(s, sd, Qc, Ps, W, Qh, still=False, prefer=(.62, -1., -.40)):
        """手首の位置 W と手の向き Qh から、上腕と前腕の向きを決める。肘は、手首の曲がりが小さく、下と外へ下がる所を選ぶ。still = コマの並びが時間の順ではない時（向きの候補をくらべる時）"""
        g = SG[sd]; T = s.T; Qsh = Qc; A = Ps[sd + 'Shoulder'] + Qsh.apply(s.off(sd + 'Shoulder', sd + 'UpperArm')); l1, l2 = [np.linalg.norm(s.off(sd + a, sd + b)) for a, b in (('UpperArm', 'LowerArm'), ('LowerArm', 'Hand'))]; f = np.array([g, 0, 0.]); base = np.tile(np.array(prefer) * [g, 1, 1], (len(W), 1)); u = unit(W - A); e1 = unit(base - (base * u).sum(1, keepdims=True) * u); e2 = np.cross(u, e1); an = np.radians(np.arange(-90, 126, 5)) * (1 if g > 0 else -1); Qb = Qc; Pb = Ps['chest']; cost = []
        for a in an: E, _, _ = s.two(A, W, l1, l2, e1 * np.cos(a) + e2 * np.sin(a)); fw = unit(W - E); wr = np.degrees(np.arccos(np.clip((fw * Qh.apply(f)).sum(1), -1, 1))); cost.append((np.maximum(wr - 12, 0) / 30) ** 2 + (np.degrees(a) / 60) ** 2 * .8 + (s.clash(A, E, W, Qb, Pb) / .012) ** 2 + (np.maximum(s.back(Qb, A, E) - 30, 0) / 8) ** 2)
        cost = np.array(cost); w = np.exp(-(cost - cost.min(0)) / .08); a = (w * an[:, None]).sum(0) / w.sum(0); a = a if still else lowpass(a, 9.); E, C, miss = s.two(A, W, l1, l2, e1 * np.cos(a)[:, None] + e2 * np.sin(a)[:, None]); ua, fa = unit(E - A), unit(C - E); hinge = np.cross(ua, fa); k = np.linalg.norm(hinge, axis=1, keepdims=True); hinge = np.where(k > 1e-3, hinge / np.maximum(k, 1e-9), np.array([0, -g, 0.]))
        Qu = s.frame(f, [0, -g, 0], ua, hinge); Qf = s.frame(f, [0, -g, 0], fa, hinge); roll = (Qf.inv() * Qh).as_quat(); r = 2 * np.arctan2(roll[:, 0], roll[:, 3]); r = (r + np.pi) % (2 * np.pi) - np.pi; Qf2 = Qf * R.from_rotvec(np.outer(r * .3, [1, 0, 0])); wr = np.degrees(np.arccos(np.clip((fa * Qh.apply(f)).sum(1), -1, 1))); return Qu, Qf2, dict(E=E, W=C, F=fa, miss=miss, wrist=wr, roll=np.degrees(r), clash=s.clash(A, E, C, Qb, Pb), swing=np.degrees(a), back=s.back(Qb, A, E))
    def leg(s, sd, Qp, hips, An, Qft):
        """足首の位置 An と足の向き Qft から、ももとすねの向き。膝は、つま先と同じ方へ"""
        A = hips + Qp.apply(s.off('hips', sd + 'UpperLeg')); l1, l2 = [np.linalg.norm(s.off(sd + a, sd + b)) for a, b in (('UpperLeg', 'LowerLeg'), ('LowerLeg', 'Foot'))]; fw = unit(Qft.apply([0, 0, 1.]) * [1, 0, 1] + Qp.apply([0, 0, 1.]) * [.5, 0, .5]); K, C, miss = s.two(A, An, l1, l2, fw); x = lambda d: np.cross(np.tile([0, 1., 0], (len(d), 1)) * 0 + unit(-d), fw); t, h = unit(K - A), unit(C - K); return s.frame([0, -1, 0], [0, 0, 1], t, fw), s.frame([0, -1, 0], [0, 0, 1], h, fw), miss
def lowpass(x, sig):
    from scipy.ndimage import gaussian_filter1d
    return gaussian_filter1d(np.asarray(x, float), sig, axis=0, mode='nearest')
def keys(t, K, k=1):
    """[[時刻, 値...], ...] を、止まって→動いて→止まる形でつなぐ"""
    T = np.array([a[0] for a in K], float); V = np.array([np.atleast_1d(a[k]) for a in K], float); i = np.clip(np.searchsorted(T, t, 'right') - 1, 0, len(T) - 2) if len(T) > 1 else np.zeros(len(t), int)
    if len(T) == 1: return np.repeat(V, len(t), 0)
    u = ss((t - T[i]) / np.maximum(T[i + 1] - T[i], 1e-6))[:, None]; return V[i] * (1 - u) + V[i + 1] * u
def spin(c):
    """手足・首・頭の関節が、1コマで（親に対して）回る角度の最大。返す: (度, 秒, 関節)。腰と指は数えない"""
    best = (0., 0., 'none')
    for b, v in c['bones'].items():
        if b in ('hips', 'spine', 'chest', 'upperChest') or any(f in b for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Little')) or len(v) < 2: continue
        v = np.array(v[:c['frames']]); v = np.vstack([v, v[:1]]) if c['loop'] else v; q = R.from_quat(v); d = np.degrees((q[:-1].inv() * q[1:]).magnitude()); i = int(d.argmax())
        if d[i] > best[0]: best = (float(d[i]), (i + 1) / c['fps'], b)
    return best
def clip(s, name, label, fps, Q, hips, loop=False, **k):
    q = {b: np.round(r.as_quat(), 5) for b, r in s.local(Q).items()}
    for b, v in q.items(): d = np.sign(np.r_[1, (v[1:] * v[:-1]).sum(1)]); q[b] = v * np.cumprod(np.where(d == 0, 1, d))[:, None]
    n = len(hips); P = s.fk(Q, hips); two = lambda a: (P['left' + a] + P['right' + a]) / 2; feet = two('Foot'); feet[:, 1] = .16; k['spots'] = {a: np.round(v[::6], 3).tolist() for a, v in dict(head=P['head'] + [0, .07, 0], chest=P.get('upperChest', P['chest']), hips=P['hips'], hands=two('Hand'), feet=feet).items()}   # カメラの見る先（6コマおき）
    return dict(format='chara-3d-motion/1', name=name, label=label, fps=fps, frames=n, loop=loop, restHips=np.round(s.T['hips'], 5).tolist(), hipsPos=np.round(hips, 5).tolist(), bones={b: v.tolist() for b, v in q.items()}, **k)
