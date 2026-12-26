"""骨組み。絵の姿勢（腕を少し下げた立ち姿）で作った形を、VRM のT-poseを基準にした骨で動かす。
形の座標 = 絵の画素（X 本人の左＋、y 下＋、z 奥＋）。骨の座標 = VRM 1.0 の m（x 本人の左＋、y 上＋、z 前＋）。T-poseで、すべての骨の回転は 0"""
import numpy as np
from scipy.spatial.transform import Rotation as Rot
I4 = np.array([0, 0, 0, 1.]); SIDES = (('left', 1), ('right', -1)); LIMB = ('Shoulder', 'UpperArm', 'LowerArm', 'Hand', 'UpperLeg', 'LowerLeg', 'Foot', 'Toes')
BONES = ['hips', 'spine', 'chest', 'upperChest', 'neck', 'head'] + [s + b for s, _ in SIDES for b in LIMB]
PARENT = dict(hips=None, spine='hips', chest='spine', upperChest='chest', neck='upperChest', head='neck')
for s, _ in SIDES: PARENT.update({s + 'Shoulder': 'upperChest', s + 'UpperArm': s + 'Shoulder', s + 'LowerArm': s + 'UpperArm', s + 'Hand': s + 'LowerArm', s + 'UpperLeg': 'hips', s + 'LowerLeg': s + 'UpperLeg', s + 'Foot': s + 'LowerLeg', s + 'Toes': s + 'Foot'})
FN = dict(thumb=('ThumbMetacarpal', 'ThumbProximal', 'ThumbDistal'), **{k: tuple(k.capitalize() + a for a in ('Proximal', 'Intermediate', 'Distal')) for k in ('index', 'middle', 'ring', 'little')})
def arc(a, b): a = np.asarray(a, float) / np.linalg.norm(a); b = np.asarray(b, float) / np.linalg.norm(b); q = np.r_[np.cross(a, b), 1 + a @ b]; return q / np.linalg.norm(q)
def mul(p, q): return (Rot.from_quat(p) * Rot.from_quat(q)).as_quat()
def inv(q): return np.r_[-np.asarray(q)[:3], q[3]]
def rot(q, v): return Rot.from_quat(q).apply(v)
def slerp0(q, w): q = np.asarray(q, float); q = q if q[3] >= 0 else -q; return Rot.from_rotvec(Rot.from_quat(q).as_rotvec() * w).as_quat()
AX = dict(PositiveX=[1, 0, 0], NegativeX=[-1, 0, 0], PositiveY=[0, 1, 0], NegativeY=[0, -1, 0], PositiveZ=[0, 0, 1], NegativeZ=[0, 0, -1], X=[1, 0, 0], Y=[0, 1, 0], Z=[0, 0, 1])
class Rig:
    def __init__(s, spec):
        s.S = spec['height_m'] / (spec['ground'] - spec['top']); s.G = spec['ground']; s.nodes = []; s.ix = {}; J = spec['joints']
        SK = {b: s.m(J[b]) for b in ('hips', 'spine', 'chest', 'upperChest', 'neck', 'head', 'headTop')}
        for sd, sg in SIDES:
            for b in LIMB + ('HandTip', 'ToeTip', 'Heel'): SK[sd + b] = s.m(np.array(J[b], float) * [sg, 1, 1])
        s.SK = SK; T = {b: v.copy() for b, v in SK.items()}
        for sd, sg in SIDES:
            p = T[sd + 'UpperArm']
            for a, b in (('UpperArm', 'LowerArm'), ('LowerArm', 'Hand'), ('Hand', 'HandTip')): p = p + [sg * np.linalg.norm(SK[sd + b] - SK[sd + a]), 0, 0]; T[sd + b] = p
            p = T[sd + 'UpperLeg']
            for a, b in (('UpperLeg', 'LowerLeg'), ('LowerLeg', 'Foot')): p = p + [0, -np.linalg.norm(SK[sd + b] - SK[sd + a]), 0]; T[sd + b] = p
            for b in ('Toes', 'ToeTip', 'Heel'): T[sd + b] = SK[sd + b] + T[sd + 'Foot'] - SK[sd + 'Foot']
        d = T['leftHeel'][1]; s.TS = T = {b: v - [0, d, 0] for b, v in T.items()}
        for b in BONES: s.add(b, PARENT[b], T[b])
        front, armtop = 62 * s.S, 13 * s.S
        for sd, sg in SIDES:   # 補助の骨: 動きの骨から自動で決まり、関節のしわやつぶれを防ぐ
            ax = 'PositiveX' if sg > 0 else 'NegativeX'; U, L, F, A, E, H = [sd + b for b in ('UpperLeg', 'LowerLeg', 'Foot', 'UpperArm', 'LowerArm', 'Hand')]
            s.add(sd + 'ThighSwing', 'hips', T[U], dict(type='aim', source=L, aimAxis='NegativeY', weight=1.)); s.add(sd + 'HipHalf', 'hips', T[U], dict(type='rotation', source=sd + 'ThighSwing', weight=.5)); s.add(sd + 'ThighFront', 'hips', T[U] + [0, 0, front], dict(type='rotation', source=sd + 'ThighSwing', weight=1.)); s.add(sd + 'KneeHalf', U, T[L], dict(type='rotation', source=L, weight=.5)); s.add(sd + 'AnkleHalf', L, T[F], dict(type='rotation', source=F, weight=.5))
            s.add(sd + 'ArmSwing', sd + 'Shoulder', T[A], dict(type='aim', source=E, aimAxis=ax, weight=1.)); s.add(sd + 'ArmHalf', sd + 'Shoulder', T[A], dict(type='rotation', source=sd + 'ArmSwing', weight=.5)); s.add(sd + 'ElbowHalf', A, T[E], dict(type='rotation', source=E, weight=.5)); s.add(sd + 'ForeTwist', E, T[E] * .45 + T[H] * .55, dict(type='roll', source=H, rollAxis='X', weight=float(spec.get('fore_twist', .5)))); s.add(sd + 'ArmTop', sd + 'Shoulder', T[A] + [0, armtop, 0], dict(type='rotation', source=sd + 'ArmSwing', weight=1.))
        q = {b: I4 for b in BONES}
        for sd, sg in SIDES:
            u, l = SK[sd + 'LowerArm'] - SK[sd + 'UpperArm'], SK[sd + 'Hand'] - SK[sd + 'LowerArm']; X = np.array([sg, 0, 0.]); Q = arc(X, u); q[sd + 'UpperArm'] = Q; q[sd + 'LowerArm'] = mul(inv(Q), arc(X, l)); h = s.m(np.array(spec['fingers']['middle'][0][0], float) * [sg, 1, 1]) - SK[sd + 'Hand']; h[2] = l[2] * np.linalg.norm(h[:2]) / np.linalg.norm(l[:2]); q[sd + 'Hand'] = mul(arc(X, rot(inv(arc(X, l)), h)), Rot.from_rotvec([np.radians(spec.get('pronate', 0.)), 0, 0]).as_quat()); Q = arc([0, -1, 0], SK[sd + 'LowerLeg'] - SK[sd + 'UpperLeg']); q[sd + 'UpperLeg'] = Q; R2 = arc([0, -1, 0], SK[sd + 'Foot'] - SK[sd + 'LowerLeg']); q[sd + 'LowerLeg'] = mul(inv(Q), R2); q[sd + 'Foot'] = inv(R2)
        s.draw = q; s.hips0 = SK['hips'].copy(); s.frozen = False; s.fingers(spec['fingers'])
    def m(s, P): P = np.asarray(P, float); return np.stack([P[..., 0] * s.S, (s.G - P[..., 1]) * s.S, -P[..., 2] * s.S], -1)
    def px(s, P): P = np.asarray(P, float); return np.stack([P[..., 0] / s.S, s.G - P[..., 1] / s.S, -P[..., 2] / s.S], -1)
    def add(s, name, parent, pos, con=None): s.ix[name] = len(s.nodes); s.nodes.append(dict(name=name, parent=parent, pos=np.asarray(pos, float), con=con)); return s
    def at(s, bone, P):
        """絵の姿勢での位置（画素）を、T-poseでの位置にする（bone について動く点として）"""
        i = s.ix[bone]; return s.nodes[i]['pos'] + s.D[0][i].T @ (s.m(P) - s.D[1][i])
    def fingers(s, F):
        """指の骨。T-poseではまっすぐ外へ（親指は45度前へ）"""
        s.freeze(); D, d = [np.array(a) for a in s.D]
        for sd, sg in SIDES:
            h = s.ix[sd + 'Hand']
            for k, (p, _) in F.items():
                q = s.m(np.array(p, float) * [sg, 1, 1]); par, pos, G = sd + 'Hand', s.TS[sd + 'Hand'] + D[h].T @ (q[0] - d[h]), Rot.from_matrix(D[h]); T = np.array([sg * np.cos(np.pi / 4), 0, np.sin(np.pi / 4)]) if k == 'thumb' else np.array([sg, 0, 0.])
                for i, b in enumerate(FN[k]): v = q[i + 1] - q[i]; s.add(sd + b, par, pos); loc = arc(T, G.inv().apply(v)); s.draw[sd + b] = loc; G = G * Rot.from_quat(loc); par = sd + b; pos = pos + T * np.linalg.norm(v)
        s.freeze()
    def freeze(s): s.D = s.fk(s.draw, s.hips0); s.frozen = True; return s
    def fk(s, q, hips=None):
        """q: {骨: 親に対する四元数}。返す: 回転 (n,3,3)、位置 (n,3)。補助の骨は three-vrm と同じ式"""
        n = len(s.nodes); R = [None] * n; P = [None] * n; loc = [np.asarray(q.get(a['name'], I4), float) for a in s.nodes]
        def world(i):
            if R[i] is not None: return
            a = s.nodes[i]; p = s.ix[a['parent']] if a['parent'] else None
            if p is not None: world(p)
            c = a['con']; rp = R[p] if p is not None else I4; pp = (P[p] + rot(rp, a['pos'] - s.nodes[p]['pos'])) if p is not None else (a['pos'] if hips is None else np.asarray(hips, float))
            if c:
                j = s.ix[c['source']]; world(j)
                if c['type'] == 'rotation': loc[i] = slerp0(loc[j], c['weight'])
                elif c['type'] == 'aim': f = rot(rp, np.array(AX[c['aimAxis']], float)); t = P[j] - pp; loc[i] = slerp0(mul(inv(rp), mul(arc(f, t), rp)), c['weight'])
                elif c['type'] == 'roll': v = np.array(AX[c['rollAxis']], float); d = loc[j]; loc[i] = slerp0(mul(inv(arc(v, rot(d, v))), d), c['weight'])
            R[i] = mul(rp, loc[i]); P[i] = pp
        for i in range(n): world(i)
        return Rot.from_quat(np.array(R)).as_matrix(), np.array(P)
    def mats(s, q, hips=None): R, P = s.fk(q, hips); D, d = s.D; A = np.einsum('nij,nkj->nik', R, D); return np.concatenate([A, (P - np.einsum('nij,nj->ni', A, d))[..., None]], 2)
    def skin(s, V, J, W, M): V = np.asarray(V, float); A = np.einsum('vk,vkij->vij', W, M[J]); return np.einsum('vij,vj->vi', A[..., :3], V) + A[..., 3]
def pose(**k):
    """角度（度）で姿勢を書く: pose(leftUpperArm=('z',-60)) や ([('z',-60),('x',20)])"""
    q = {}
    for b, v in k.items(): r = Rot.identity(); v = [v] if isinstance(v, tuple) else v; [r := r * Rot.from_euler(a, d, degrees=True) for a, d in v]; q[b] = r.as_quat()
    return q
