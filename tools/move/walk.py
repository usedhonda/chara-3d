"""歩きの元データ（BVH）を、キャラの骨へ移す: walk.py キャラ.vrm 歩き.bvh 台本.json 出力.json
足首と足の向きは元データから、足裏は床から。両足とも、床に着いている間は床の1点に止める。腕は、台本に持ち物があれば物に付いていく。
元データは gait-motion-lab（MIT License）の出力の形: 1周期ぶん、その場の歩き、cm、60コマ/秒"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from skel import *
import act as AC, camera as cam
class BVH:
    def __init__(s, f):
        t = open(f).read().split(); s.N, s.P, s.O, s.C, s.E = [], [], [], [], {}; st = []; i = 0; end = False
        while t[i] != 'MOTION':
            if t[i] in ('ROOT', 'JOINT'): s.N.append(t[i + 1]); s.P.append(st[-1] if st else -1); s.O.append(None); s.C.append([]); cur = len(s.N) - 1; i += 2
            elif t[i] == 'End': end = True; i += 2
            elif t[i] == '{': st.append(-9 if end else cur); i += 1
            elif t[i] == '}': end = False if st.pop() == -9 else end; i += 1
            elif t[i] == 'OFFSET':
                v = np.array(t[i + 1:i + 4], float)
                if end: s.E[st[-2]] = v
                else: s.O[st[-1]] = v
                i += 4
            elif t[i] == 'CHANNELS': n = int(t[i + 1]); s.C[st[-1]] = t[i + 2:i + 2 + n]; i += 2 + n
            else: i += 1
        s.n = int(t[i + 2]); s.fps = 1 / float(t[i + 5]); s.D = np.array(t[i + 6:], float).reshape(s.n, -1); s.ix = {k: i for i, k in enumerate(s.N)}; c = 0; s.G, s.X = [], []; s.R0 = {}
        for j in range(len(s.N)):
            v = s.D[:, c:c + len(s.C[j])]; c += len(s.C[j]); k = [a for a, x in enumerate(s.C[j]) if x.endswith('rotation')]; q = R.from_euler(''.join(s.C[j][a][0] for a in k), v[:, k], degrees=True); p = [a for a, x in enumerate(s.C[j]) if x.endswith('position')]
            if s.P[j] < 0: s.G.append(q); s.X.append(v[:, p] if p else np.tile(s.O[j], (s.n, 1)))
            else: g = s.G[s.P[j]]; s.G.append(g * q); s.X.append(s.X[s.P[j]] + g.apply(s.O[j]))
def close(o, k=3):
    """くり返しの中で、短い切れ目をうめる"""
    n = len(o); t = np.tile(o, 3).copy(); i = np.flatnonzero(t)
    for a, b in zip(i[:-1], i[1:]):
        if 1 < b - a <= k: t[a:b] = True
    return t[n:2 * n]
def cyc(x, sig):
    from scipy.ndimage import gaussian_filter1d
    return gaussian_filter1d(np.asarray(x, float), sig, axis=0, mode='wrap')
def run(vrm, bvh, q):
    sk = Skel(vrm); T = sk.T; b = BVH(bvh); n = b.n; g = lambda k: b.G[b.ix[k]]; x = lambda k: b.X[b.ix[k]] / 100
    sx = np.sign(x('thigh.L')[:, 0].mean() - x('thigh.R')[:, 0].mean()); fz = np.sign(np.mean([g('foot.' + a).apply(b.O[b.ix['toe.' + a]])[:, 2].mean() for a in 'LR'])); flip = R.identity() if sx * fz > 0 and fz > 0 else R.from_euler('y', 180, degrees=True) if sx * fz > 0 else None
    if flip is None: sys.exit('Source motion has inconsistent left and right directions')
    A = lambda p: flip.apply(p); B = lambda q_: flip * q_ * flip.inv(); lb = np.linalg.norm(b.O[b.ix['shin.L']]) / 100 + np.linalg.norm(b.O[b.ix['foot.L']]) / 100; lm = sum(np.linalg.norm(sk.off(u, v)) for u, v in (('leftUpperLeg', 'leftLowerLeg'), ('leftLowerLeg', 'leftFoot'))); k = lm / lb * q.get('stride', 1.); Q = {}; hipc = A((x('thigh.L') + x('thigh.R')) / 2)
    # 足の向き: 元の骨は曲がった向きが基準なので、いちばん長く床に着いている平らなコマを「平ら」とみなす
    foot = {}; feet = {}; speed = {}
    for a, sd in (('L', 'left'), ('R', 'right')):
        tip = b.E.get(b.ix['toe.' + a], b.O[b.ix['toe.' + a]] * .4); f = B(g('foot.' + a)); O = flip.apply(b.O[b.ix['toe.' + a]] / 100); ball = A(x('toe.' + a)); an = A(x('foot.' + a)); d = f.apply(O); pit = np.degrees(np.arctan2(-d[:, 1], np.hypot(d[:, 0], d[:, 2]))); v = np.gradient(np.r_[ball[-3:], ball, ball[:3]], axis=0)[3:-3] * b.fps; low = ball[:, 1] < ball[:, 1].min() + .008; pit0 = np.median(pit[low & (np.abs(np.gradient(pit)) < .35)]) if (low & (np.abs(np.gradient(pit)) < .35)).any() else np.median(pit[low]); E_ = flip.apply(tip / 100); dt_ = B(g('toe.' + a)).apply(E_); pt = np.degrees(np.arctan2(-dt_[:, 1], np.hypot(dt_[:, 0], dt_[:, 2]))); fl = low & (np.abs(pit - pit0) < 4); pt = pt - np.median(pt[fl]) if fl.any() else pt; hl = an[:, 1] - np.median(an[fl, 1] if fl.any() else an[low, 1]) + np.sin(np.radians(np.minimum(pit - pit0, 0))) * .05; tp = (ball + dt_)[:, 1]; touch = low & (ball[:, 1] < ball[:, 1].min() + .004) | (tp < tp.min() + .002) | (hl < .004) & (pit - pit0 < 3); foot[sd] = dict(pt=pt, touch=touch, pit=pit - pit0, ball=ball, an=an, low=low); speed[sd] = -np.median(v[low, 2])
    sp = np.mean(list(speed.values())) * k; dt = 1 / b.fps; adv = sp * dt * n; Z = np.arange(n) * sp * dt; hy = hipc[:, 1] * k; hy = hy - hy.mean(); knee = q.get('soft', .010); top = T['leftUpperLeg'][1] - knee; hips = np.stack([hipc[:, 0] - hipc[:, 0].mean(), T['hips'][1] - knee + hy * .85, Z + 0], 1); hips[:, 0] *= .8 * k
    base = hipc[:, 2].mean(); an0 = {}
    for sd, sg in SG.items():
        F = foot[sd]; toe = q.get('toe_out', 5) * sg; Qf = R.from_euler('YX', np.stack([np.full(n, toe), F['pit']], 1), degrees=True); wid = q.get('width', .045) * sg * sk.scale; ball = np.stack([np.full(n, wid) + (F['ball'][:, 0] - F['ball'][:, 0].mean()) * .5, np.zeros(n), (F['ball'][:, 2] - base) * k + Z], 1); ay = F['ball'][:, 1] - F['ball'][:, 1].min(); a = ball - Qf.apply(sk.off(sd + 'Foot', sd + 'Ball')); a[:, 1] += ay * k; a[:, 2] -= (a[:, 2] - Z).mean() - k * (F['an'][:, 2].mean() - base) + q.get('ahead', .012); pts = {p: Qf.apply(sk.off(sd + 'Foot', sd + p)) for p in ('Heel', 'Ball', 'Tip')}; Qt = R.from_euler('YX', np.stack([np.full(n, toe), F['pt']], 1), degrees=True); pts['Tip'] = pts['Ball'] + Qt.apply(sk.off(sd + 'Ball', sd + 'Tip')); F['Qt'] = Qt; pts = {p: pts[p] for p in ('Heel', 'Ball', 'Tip')}; lowy = np.min([a[:, 1] + v[:, 1] for v in pts.values()], 0); on = close(F['touch']); c3 = np.interp(np.arange(3 * n), np.flatnonzero(np.tile(on, 3)), np.tile(lowy, 3)[np.tile(on, 3)])[n:2 * n]; a[:, 1] -= np.where(on, lowy, np.minimum(c3, lowy)); foot[sd].update(Qf=Qf, a=a, pts=pts); H = {p: a + v for p, v in pts.items()}; c = {p: v[:, 1] < .004 for p, v in H.items()}   # 床に着いている間は、かかと・つま先の付け根・つま先のうち、いちばん低い点を床にのせる
        # くり返しのつなぎ目をまたぐ区間も1つに数える
        s0 = int(np.flatnonzero(~on)[0]) if (~on).any() else 0; o = np.roll(on, -s0); lab = np.cumsum(np.r_[o[0], np.diff(o.astype(int)) > 0].astype(int)) * o; big = max(range(1, lab.max() + 1), key=lambda i: (lab == i).sum()); st = np.flatnonzero(np.roll(lab == big, s0)); st = np.array(sorted(st, key=lambda i: (i - s0) % n)); zz = lambda p: H[p] + np.stack([0 * Z, 0 * Z, np.where(np.arange(n) < s0, adv, 0.)], 1)
        # 着地: かかとの点を固定。平らになったら、つま先の付け根の点を固定。両方の固定が同じ場所になるよう、足の長さで決める
        flat = [i for i in st if c['Heel'][i] and c['Ball'][i]]; mid = flat[len(flat) // 2] if flat else st[len(st) // 2]; Bz = zz('Ball')[mid].copy(); lock = {}; yaw = R.from_euler('y', toe, degrees=True); base_ = {p: Bz + yaw.apply(sk.off(sd + 'Ball', sd + p)) for p in pts}; low3 = lambda i: min(pts, key=lambda p: pts[p][i][1] + (0 if p != 'Tip' else .0005))
        for i in st: p = low3(i); lock[i] = base_[p] - zz(p)[i]; lock[i][1] = 0
        F['low3'] = {int(i): low3(i) for i in st}
        d = np.full((n, 3), np.nan); [d.__setitem__(i, v) for i, v in lock.items()]; r = (np.arange(3 * n) % n); D = np.concatenate([d, d, d]); ok = np.isfinite(D[:, 0]); D = np.stack([np.interp(np.arange(3 * n), np.flatnonzero(ok), D[ok, j]) for j in range(3)], 1)[n:2 * n]; foot[sd]['a'] = a + D; foot[sd]['stance'] = [int(i) for i in st]
    Q['hips'] = None; pel = B(b.G[0]); P0 = pel.mean(); rel = lambda q_: (q_ * q_.mean().inv()); e = lambda q_, m: R.from_rotvec(rel(q_).as_rotvec() * m); Q['hips'] = e(pel, q.get('hip_turn', 1.)); chest = e(B(g('chest')), q.get('chest_turn', .7)); ln = R.from_euler('x', q.get('lean', 2), degrees=True); Q['spine'] = ln * slerp1(Q['hips'], chest, .33); Q['chest'] = ln * slerp1(Q['hips'], chest, .7); Q['upperChest'] = ln * chest; hd = e(B(g('head')), .35); Q['neck'] = slerp1(Q['upperChest'], hd, .6); Q['head'] = hd
    ceil = np.full(n, 9.)
    for sd in SG:
        F = foot[sd]; Q[sd + 'Foot'] = F['Qf']; Q[sd + 'Toes'] = F['Qt']; an = F['a']; o = Q['hips'].apply(sk.off('hips', sd + 'UpperLeg')); j = hips + o; ceil = np.minimum(ceil, an[:, 1] + np.sqrt(np.maximum((lm * .997) ** 2 - ((an - j)[:, [0, 2]] ** 2).sum(1), 0)) - o[:, 1])
    # 腰の高さ: 両脚が届くぎりぎりの高さを、なめらかにたどる。立っている脚がのびた所で高く、足を開いた所で低くなる
    y = np.minimum(ceil, T['hips'][1] - knee); lowf = np.min([np.roll(y, i) for i in range(-5, 6)], 0); y2 = cyc(lowf, 2.6); y2 -= max(float((y2 - y).max()), 0); y2 = y2.min() + (y2 - y2.min()) * q.get('bob', .8); drop = T['hips'][1] - knee - y2.mean(); hips[:, 1] = y2
    for sd in SG: Q[sd + 'UpperLeg'], Q[sd + 'LowerLeg'], ms = sk.leg(sd, Q['hips'], hips, foot[sd]['a'], foot[sd]['Qf']); foot[sd]['miss'] = ms
    # 腕と持ち物
    P = sk.fk({z: Q[z] if z in Q else Q['upperChest'] for z in sk.bones}, hips); S = AC.Act.__new__(AC.Act); S.sk, S.q, S.fps, S.n, S.t = sk, q, b.fps, n, np.arange(n) / b.fps; S.P, S.shape, S.defs = {}, {}, {}; lin = Z; bob = lambda v, m: v.mean() + (cyc(v, 3.) - v.mean()) * m
    for nm, v in q.get('set', {}).items():
        d, sh = AC.PR.export(v['shape'], **v.get('opt', {})); S.shape[nm], S.defs[nm] = sh, d
        if v.get('on'): o = S.P[v['on']]; S.P[nm] = [o[0] + o[1].apply(np.tile(np.array(v['pos'], float), (n, 1))), o[1] * AC.ry(np.full(n, v.get('yaw', 0.)))]
        else: c = P['upperChest']; S.P[nm] = [np.stack([bob(c[:, 0], .5) + v['pos'][0], v['pos'][1] + bob(hips[:, 1], .55) - hips[:, 1].mean(), Z + bob(c[:, 2] - Z, .6) + v['pos'][2]], 1), AC.ry(np.full(n, v.get('yaw', 0.)))]
    S.hand, S.hands = AC.G.Hand(vrm, sk), {}; S.know()
    for sd, sg in SG.items():
        Q[sd + 'Shoulder'] = Q['upperChest']; H = q.get('hands', {}).get(sd); o = None
        if H: o = S.grip(sd, dict(H[0], **{'from': 0, 'to': S.t[-1]}), Q['upperChest'], P); W, Qh, V = o['W'], o['Q'], np.tile(o['V'], (n, 1))   # 持ち方は act.py と同じ計算
        else: A0 = P[sd + 'UpperArm']; sw = np.radians(np.degrees(np.sin(np.arange(n) / n * 2 * np.pi + (0 if sg > 0 else np.pi))) * .30); dn = np.stack([np.full(n, sg * .22), -np.cos(sw), np.sin(sw) + .10], 1); W = A0 + unit(dn) * (sum(np.linalg.norm(sk.off(sd + u, sd + v)) for u, v in (('UpperArm', 'LowerArm'), ('LowerArm', 'Hand'))) * .975); Qh = AC.handrot(sd, unit(dn) + np.array([0, 0, .12]), np.tile([-sg, 0, 0.], (n, 1))); V = np.tile(AC.G.REST, (n, 1))
        Q[sd + 'UpperArm'], Q[sd + 'LowerArm'], inf = sk.arm(sd, Q['upperChest'], P, W, Qh); Q[sd + 'Hand'] = Qh; AC.fingers(sk, Q, sd, V); S.hands[sd] = dict(W=inf['W'], Q=Qh, V=V, held=[dict(o, t=(0, S.t[-1]), name=H[0]['grip'])] if H else [], arm=inf)
    X = dict(travel=[0, 0, round(float(adv), 5)], props={nm: dict(shape=S.defs[nm], pos=np.round(v[0], 5).tolist(), rot=np.round(v[1].as_quat(), 5).tolist(), fill=q['set'][nm].get('fill', .85)) for nm, v in S.P.items()}, face={a: [v] * n for a, v in q.get('face', {}).items()}, look=[[0, 0]] * n, holds={sd: [[e['name'], 0, float(S.t[-1])] for e in S.hands[sd]['held']] for sd in SG}); c = clip(sk, q['name'], q['label'], int(round(b.fps)), Q, hips, loop=True, contacts={sd: foot[sd]['stance'] for sd in SG}, **X)
    # 検査
    P = sk.fk(Q, hips); say, bad = AC.touch(S); print('\n'.join(say)); [print('Warning:', w) for w in AC.smile(q.get('face', {}))]
    for sd, sg in SG.items():
        inf = S.hands[sd]['arm']; an = P[sd + 'Foot']; st = foot[sd]['stance']; un = np.array([0, 0, adv]); s0 = st[0]; pos = {p: an + Q[sd + 'Foot'].apply(sk.off(sd + 'Foot', sd + p)) for p in ('Heel', 'Ball')}; pos['Tip'] = pos['Ball'] + Q[sd + 'Toes'].apply(sk.off(sd + 'Ball', sd + 'Tip')); slip = [0.]
        for p in pos:
            m = [i for i in st if foot[sd]['low3'][i] == p]
            if len(m) > 1: Y = np.array([pos[p][i] + un * (i < s0) for i in m]); slip.append(np.ptp(Y[:, [0, 2]], axis=0).max()); slip.append(np.abs(Y[:, 1]).max())
        lo = min(v[:, 1].min() for v in pos.values()); r = dict(stance_frames=len(st), foot_slide_mm=round(max(slip) * 1000, 2), floor_penetration_mm=round(-min(lo, 0) * 1000, 2), leg_reach_error_mm=round(foot[sd]['miss'].max() * 1000, 2), hand_reach_error_mm=round(inf['miss'].max() * 1000, 2), wrist_bend_deg=round(inf['wrist'].max()), arm_penetration_mm=round(inf['clash'].max() * 1000, 1)); print(sd, r); m = AC.NAME[sd]
        for no, s_ in ((r['stance_frames'] / n <= .5, f'{m} side foot is planted for too few frames ({r["stance_frames"]}/{n}). Reduce stride by 0.05.'), (r['foot_slide_mm'] >= 3, f'{m} side foot slides {r["foot_slide_mm"]} mm. Reduce stride by 0.05.'), (r['floor_penetration_mm'] >= 3, f'{m} side foot sinks {r["floor_penetration_mm"]} mm into the floor. Increase soft by 0.004.'), (r['leg_reach_error_mm'] >= 3, f'{m} side leg falls short by {r["leg_reach_error_mm"]} mm. Reduce stride by 0.05 or increase soft by 0.004.'),
                      (r['hand_reach_error_mm'] >= 3, f'{m} falls {r["hand_reach_error_mm"]} mm short of the prop. Reduce z in its pos by 0.03.'), (r['wrist_bend_deg'] >= 65, f'{m} wrist bends {r["wrist_bend_deg"]} degrees. Adjust y in the prop pos in steps of 0.04.'), (r['arm_penetration_mm'] >= 12, f'{m} side arm penetrates the torso by {r["arm_penetration_mm"]} mm. Increase z in the prop pos by 0.03.')):
            if no: bad.append(s_)
    print(f'Hip drop {(drop + knee) * 1000:.0f} mm, speed {sp:.2f} m/s, distance per loop {adv:.3f} m'); print('PASS' if not bad else 'FAIL. Fix the following %d issues' % len(bad)); [print(f'  {i + 1}.', b_) for i, b_ in enumerate(bad)]; return c, not bad
def slerp1(a, b, w): return a * R.from_rotvec((a.inv() * b).as_rotvec() * w)
if __name__ == '__main__': q = json.load(open(sys.argv[3])); AC.PR.load(q, os.path.dirname(sys.argv[3])); c, ok = run(sys.argv[1], sys.argv[2], q); ok &= cam.put(c, q, os.path.dirname(sys.argv[3])); json.dump(c, open(sys.argv[4], 'w'), ensure_ascii=False, separators=(',', ':')); sys.exit(0 if ok else 1)
