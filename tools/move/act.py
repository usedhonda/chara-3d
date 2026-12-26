"""台本（JSON）から、道具を持って動く演技を作る: act.py キャラ.vrm 台本.json 出力.json
物の動きを先に決め、手はその持つ所に付いていく。だから持っている間、手と物は離れない。台本の書き方は motions/README.md"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, props as PR, camera as cam, grip as G
from skel import *
ry = lambda a: R.from_rotvec(np.radians(np.asarray(a, float))[:, None] * [0, 1., 0]); rz = lambda a: R.from_rotvec(np.radians(np.asarray(a, float))[:, None] * [0, 0, 1.])
NAME = dict(left='Left hand', right='Right hand', Thumb='thumb', Index='index finger', Middle='middle finger', Ring='ring finger', Little='little finger', palm='palm')
TOUCH = dict(table='Set spot at least 4 cm inside the table edge and 13 cm from the center of any other prop.', bar='Leave at least 26 mm between the handle and container, and 15 mm between the handle base and the table. Move nearby props 5 cm away.', side='Set the grip height (second component of at) to half the container height. Move nearby props 5 cm away.', tray='Keep other props clear of the tray rim.')
def handrot(sd, f, p):
    """指先の向き f と手のひらの向き p から、手の向き"""
    g = SG[sd]; f = unit(f); p = unit(p - (p * f).sum(-1, keepdims=True) * f); t = np.cross(p, f) if g > 0 else np.cross(f, p); B = np.stack([f, p, t], -1); A = np.stack([[g, 0, 0], [0, -1, 0], [0, 0, 1]], -1).astype(float); return R.from_matrix(B @ A.T)
class Act:
    def __init__(s, sk, q):
        s.sk, s.q = sk, q; s.fps = q.get('fps', 60); s.n = int(round(q['seconds'] * s.fps)) + 1; s.t = np.arange(s.n) / s.fps; s.P = {}; s.shape = {}; s.defs = {}; s.base = {}; s.hand = G.Hand(sk.path, sk); s.hands = {}
        for k, v in q['set'].items():
            d, sh = PR.export(v['shape'], **v.get('opt', {})); s.shape[k], s.defs[k] = sh, d; K = [[0, v['pos'], v.get('yaw', 0), 0]] + v.get('keys', []); pos, yaw, tilt = keys(s.t, K, 1), keys(s.t, K, 2)[:, 0], keys(s.t, K, 3)[:, 0]
            for m in v.get('lift', []): t0, t1, h = m; u = np.clip((s.t - t0) / (t1 - t0), 0, 1); pos[:, 1] += h * np.sin(np.pi * ss(u)) ** 1.
            for t0, t1, rad, hz in v.get('circle', []): e = ss((s.t - t0) / .7) * (1 - ss((s.t - t1 + .7) / .7)); a = 2 * np.pi * hz * (s.t - t0); pos[:, 0] += e * rad * np.cos(a); pos[:, 2] += e * rad * np.sin(a)
            rot = ry(yaw) * rz(-tilt)
            if v.get('pitch'): rot = R.from_rotvec(np.radians(keys(s.t, v['pitch'], 1)) * [1., 0, 0]) * rot   # 前後のかたむき（−で上が後ろへ）。受話器のように、斜めに持つ物
            s.P[k] = [pos, rot]; s.base[k] = pos
        for k, v in q['set'].items():   # 傾けるときの中心を、底ではなく注ぎ口や重心へ
            if v.get('pivot'): c = np.array(s.shape[k]['point'][v['pivot']]); pos, rot = s.P[k]; y = ry(keys(s.t, [[0, v['pos'], v.get('yaw', 0), 0]] + v.get('keys', []), 2)[:, 0]); s.P[k][0] = pos + y.apply(c) - rot.apply(c)
            if v.get('on'): o = s.P[v['on']]; pos, rot = s.P[k]; s.P[k] = [o[0] + o[1].apply(pos), o[1] * rot]
        s.know()
    def know(s): s.solid = {k: G.Solid(v) for k, v in s.shape.items()}; s.size = {k: np.linalg.norm(np.concatenate([m['V'] for m in v['mesh']]), axis=1).max() for k, v in s.shape.items()}
    def points(s, sd, J, W, Q, V, n=None):
        """手の上の計る点（指 45 と手のひら）の、コマ J での世界の場所 Z、太さ r、指の番号"""
        h = s.hand; v = V[J]; q = h.palm[::7]; S = [h.finger(f, v[:, i * 4:i * 4 + 4]) for i, f in enumerate(G.FING)] + [h.thumb(v[:, 16:])[:2]]; X = np.concatenate([a[0] for a in S] + [np.tile(q, (len(J), 1, 1))], 1)[:, :n]; r = np.r_[np.concatenate([a[1] for a in S]), np.zeros(len(q))][:n]; return W[J][:, None] + np.stack([Q[J].apply(x * [SG[sd], 1, 1]) for x in X.transpose(1, 0, 2)], 1), r, S
    def gaps(s, J, Z, r):
        """点 Z から、それぞれの物の表面までの距離 {物: (コマ, 点)}"""
        d = {}
        for k, (p, rot) in s.P.items():
            m = np.flatnonzero(np.linalg.norm(Z[:, 40] - p[J], axis=1) < s.size[k] + .2)
            if len(m): iv = rot[J[m]].inv(); Y = np.stack([iv.apply(z) for z in (Z[m] - p[J[m]][:, None]).transpose(1, 0, 2)], 1); d[k] = np.full(Z.shape[:2], 9.); d[k][m] = s.solid[k].d(Y.reshape(-1, 3)).reshape(Y.shape[:2]) - r
        return d
    def at(s, ref):
        if isinstance(ref, (list, tuple)): return np.tile(np.array(ref, float), (s.n, 1))
        a, b = ref.split('.'); pos, rot = s.P[a]; return pos + rot.apply(s.shape[a]['point'][b])
    def grip(s, sd, e, Qc, P):
        """手の1区間ぶん: 手首の位置と向き、21個の指の角度。turn（まわりこみ）と tilt（指先の上げ下げ）を書いていなければ、手首がいちばん楽で、指がよく触れる向きを選ぶ"""
        g, n, h = SG[sd], s.n, s.hand; t0, t1 = e.get('from', 0), e.get('to', s.t[-1]); J = np.unique(np.clip(np.linspace(t0, t1, 9) * s.fps, 0, n - 1).astype(int)); m = len(J); Qj = Qc[J]; Pj = {k: P[k][J] for k in ('chest', sd + 'Shoulder')}; U = np.array([0, 1., 0]); one = lambda f, p: handrot(sd, np.array([f], float), np.array([p], float))[0]
        def tired(W, Q):   # 候補ごとの、腕の疲れ
            k = len(W) // m; r = lambda o: R.concatenate([o] * k); return G.comfort(sd, Q, s.sk.arm(sd, r(Qj), {a: np.tile(v, (k, 1)) for a, v in Pj.items()}, W, Q, still=True)[2]).reshape(k, m)
        def solid(o, i, p, r, out=()):   # 近くにある、ほかの物
            return [(s.solid[b], r.inv().apply(q[0][i] - p), r.inv() * q[1][i]) for b, q in s.P.items() if b not in out and s.solid[b].d(q[1][i].inv().apply((o - q[0][i])[None]))[0] < .16]
        def other(i, p, r):   # もう片方の手の指
            k = s.hands.get('right' if sd == 'left' else 'left')
            if k is None: return []
            Z, z, _ = s.points('right' if sd == 'left' else 'left', np.array([i]), k['W'], k['Q'], k['V'], 45); return [(G.Balls(r.inv().apply(Z[0] - p), z[:45]), np.zeros(3), I)]
        pose = e.get('pose', 'table')
        if 'grip' in e:
            a, b = e['grip'].split('.'); pos, rot = s.P[a]; Gp = s.shape[a]['grip'][b]; kind = Gp['pose']; at = np.array(Gp['at'], float); r0 = rot[J[0]]; ang = dict(bar=(range(-45, 61, 15), range(-30, 31, 10)), side=(range(-45, 76, 15), range(-30, 31, 10)), tray=(range(-30, 46, 15), (0,)))[kind]
            def way(turn, tilt):   # 物の座標での、指先の向き、手のひらの向き、持つ所
                c, d = np.cos(np.radians(turn)), np.sin(np.radians(turn)); u = np.cos(np.radians(tilt)), np.sin(np.radians(tilt)); o = at
                if kind == 'bar': f, p = np.array([d, 0, -g * c]), np.array([c, 0, g * d])
                elif kind == 'side': p = -r0.inv().apply([g * c, 0, d]); f = r0.inv().apply([-g * d, 0, c]); o = -p * [1, 0, 1] * np.hypot(at[0], at[2]) + U * at[1]
                else: x = np.radians(33 + turn); return np.array([-g * np.sin(x), 0, np.cos(x)]), U, at
                return f * u[0] + U * u[1], p, o
            world = lambda W, Q: (pos + rot.apply(np.tile(W, (n, 1))), rot * Q); near = [(s.solid[a], np.zeros(3), I)] + ([(G.Lid(*s.shape[a]['lid']), np.zeros(3), I)] if s.shape[a].get('lid') else []) + [x for i in sorted({*J[:3], *J[-3:]}) for x in solid(pos[i] + rot[i].apply(at), i, pos[i], rot[i], (a,)) + other(i, pos[i], rot[i])]
            c0 = at * [0, 1, 0] if kind == 'side' else at; grids = [G.Grid(lambda X: np.min([o.d(r.inv().apply(X - p)) for o, p, r in near], 0), c0)]; grids.append(grids[0] if len(near) == 1 else G.Grid(s.solid[a].d, c0)); part = s.solid[a].part(at) if kind == 'bar' else s.solid[a].rim
        elif pose in ('table', 'tips', 'flat'):
            kind, grids, part = 'table', None, None; sp = np.array(e['spot'], float); ang = ((-10, 5, 20, 35), (0, -8, -16, -24, -32, -40))
            def way(turn, tilt): x, u = np.radians([turn, tilt]); f = np.array([-g * np.sin(x) * np.cos(u), np.sin(u), np.cos(x) * np.cos(u)]); return f, -U + f * f[1], sp
            world = lambda W, Q: (np.tile(W, (n, 1)), R.concatenate([Q] * n)); near = [(G.Plane(), U * sp[1], I)] + [x for i in {J[0], J[-1]} for x in solid(sp, i, np.zeros(3), I, [k for k in s.P if s.q['set'][k]['shape'] == 'table'])]
        else:   # in midairで力を抜いた手
            Q = one(e.get('f', [-g * .25, 0, .97]), e.get('p', [0, -1, 0])); at = np.array(e['spot'], float); return dict(kind='rest', W=np.tile(at - Q.apply([g * .07, -.02, 0]), (n, 1)), Q=R.concatenate([Q] * n), V=G.REST, open=G.REST, way=np.tile(G.REST, (15, 1)), back=np.zeros(3))
        K = G.KIND[kind]; C = [(x, y) for x in ([e['turn']] if 'turn' in e else ang[0]) for y in ([e['tilt']] if 'tilt' in e else ang[1])]; w = [way(*c) for c in C]; q = [one(f, p) for f, p, _ in w]
        rough = [world(o - Q.apply([g * K['a'][0], 0, 0]) + Q.apply([0, .02, 0]), Q) for (_, _, o), Q in zip(w, q)]; T = tired(np.concatenate([a_[J] for a_, _ in rough]), R.concatenate([b_[J] for _, b_ in rough])); T = np.minimum(T.mean(1) + .5 * T.max(1), 60) + np.array([(x / 70) ** 2 + (y / 40) ** 2 for x, y in C]) * .5
        put = lambda F, i, a_, c_: F.rest_on(w[i][2], K) if kind == 'table' else F.put(w[i][2], a_, c_); wl = K.get('w_like', .15); L = []
        def full(F): V, c = F.fingers(K['touch'], K['like'], wl); V[16:], x = F.thumb(V, K['thumb'], K['like'][16:], only_obj=kind != 'bar'); y, z = F.way(V, K['open']); return V, y, c + x + z * .8
        def rank(I_):   # 楽な向きから順に、指のかかり方をくらべる。残った候補は、親指と、閉じる途中の当たりまで見て並べる
            L = []
            for i in I_:
                for a_ in K['a']:
                    for c_ in K['c']: F = G.Fit(h, sd, q[i], near, part, grids); put(F, i, a_, c_); L.append((F.fingers(K['touch'], K['like'], wl, coarse=True)[1] + T[i], i, a_, c_, F))
            L = sorted(L, key=lambda x: x[0]); L = [next(x for x in L if x[1] == i) for i in dict.fromkeys(x[1] for x in L)] + L[1:3]; return [x[1:4] for x in sorted(L, key=lambda x: full(x[4])[2] + T[x[1]])]
        def made(i, a_, c_): F = G.Fit(h, sd, q[i], near, part); put(F, i, a_, c_); V, way_, _ = full(F); W, Q = world(F.W, F.Q); return dict(way=way_, need=Gp.get('need', K['need']) if 'grip' in e else K['need'], kind=kind, top=e['spot'][1] if 'spot' in e else 0., W=W, Q=Q, V=V, open=K['open'], back=np.array([-K['back'][0], K['back'][1], 0.]), turn=C[i], tired=T[i])
        O = np.argsort(T); L = rank(O[:5]); o = made(*L[0])
        def others():   # ほかの持ち方を、よい順に
            for x in L[1:]: yield made(*x)
            if len(O) > 5: yield from (made(*x) for x in rank(O[5:12]))
        return dict(o, others=others)
    def travel(s, sd, M, a, b, ta, tb, A, cap, Qc, P):
        """手を a から b へ、ta〜tb 秒で動かす。指を開いてから離れ、手が着いてから指を閉じる。物や台に当たらず、腕（肩 A から長さ cap）の届く道のうち、回り道のいちばん小さいものを選ぶ"""
        t = s.t; g = SG[sd]; hold = np.clip((tb - ta) * .16, .03, .13); u = np.clip((t - ta) / (tb - ta - hold), 0, 1); w = ss(u)[:, None]; hill = lambda x: (np.sin(np.pi * np.clip(x, 0, 1)) ** 2)[:, None]; line = a['W'] * (1 - w) + b['W'] * w; Q = slerp(a['Q'], b['Q'], ss((u - .06) / .8)); along = lambda e, x: np.stack([np.interp(ss(x), np.linspace(0, 1, 15), c) for c in e['way'].T], 1); J = np.unique(np.clip(np.r_[np.linspace(ta - .08, tb - .4, 11), np.linspace(tb - .36, tb, 10)] * s.fps, 0, s.n - 1).astype(int)); best = None
        if tb - ta < .25: print(f"  {NAME[sd]}: {ta:.2f}〜{tb:.2f}s: cannot reach the next position. Delay from or move the preceding to earlier.")
        best_c = [9.]
        fine = np.unique(np.clip(np.arange((ta - .08) * s.fps, tb * s.fps + 1, 2), 0, s.n - 1).astype(int))
        def go(k, J=J):   # k = 離れる量, 近づく量, 上へ, 体の側へ, 横へ, 上下を先に（下から来る時は先に上げ、下へ行く時は後で下げる）
            y = ss(np.clip(u * k[5], 0, 1)) if b['W'][int(tb * s.fps) - 1, 1] > a['W'][int(ta * s.fps), 1] else ss(np.clip(1 - (1 - u) * k[5], 0, 1)); l = line.copy(); l[:, 1] = a['W'][:, 1] * (1 - y) + b['W'][:, 1] * y
            W = l + a['Q'].apply(a['back'] * [g, 1, 1]) * k[0] * hill(u / .7) + b['Q'].apply(b['back'] * [g, 1, 1]) * k[1] * hill((u - .3) / .7) + np.array([k[4], k[2], -k[3]]) * hill(u); far = np.flatnonzero((t < tb) & (np.linalg.norm(W - b['W'], axis=1) > .009)); tc = np.clip(t[far[-1]] if len(far) else tb - .3, tb - .42, tb - .17)
            V = along(a, 1 - (t - ta + .14) / .30); V = V + (along(b, (t - tc) / (tb - tc)) - V) * ss((t - ta - .10) / max((tb - ta) * .5, .1))[:, None]; V[:, 16:] += (G.REST[16:] - V[:, 16:]) * .85 * hill((u - .15) / .75); Z, r, _ = s.points(sd, J, W, Q, V); arm = np.stack([W[J] + Q[J].apply([-g * x, 0, 0]) for x in (.06, .11, .16)], 1); d = s.gaps(J, np.concatenate([Z, arm], 1), np.r_[r, [.024 * s.sk.scale] * 3]); c = sum(np.maximum(-x - .003, 0).sum() for x in d.values()) + np.maximum(np.linalg.norm(W[J] - A[J], axis=1) - cap, 0).sum() * 3; o = s.hands.get('right' if sd == 'left' else 'left')
            if o: Y, ry_, _ = s.points('right' if sd == 'left' else 'left', J, o['W'], o['Q'], o['V'], 45); c += np.maximum(r[:45, None] + ry_ - np.linalg.norm(Z[:, :45, None] - Y[:, None], axis=3) - .002, 0).sum()
            if c < 1e-4 or c < best_c[0]: inf = s.sk.arm(sd, Qc[J], {n_: P[n_][J] for n_ in ('chest', sd + 'Shoulder')}, W[J], Q[J], still=True)[2]; c += np.maximum(inf['clash'] - .007, 0).sum() * 2 + np.maximum(inf['wrist'] - 60, 0).sum() * 2e-4   # 腕が胴に当たらないか、手首が曲がりすぎないか
            best_c[0] = min(best_c[0], max(c, 1e-6)); return c, W, V, k
        for K in ([(x, y, h, z, 0., 1.) for x in (1., 1.8) for y in (1., 1.8) for h in (.02, .07, .13, .19) for z in (0., .07)], [(x, y, h, z, 0., v) for v in (1.6, 2.4) for x in (1., 1.8) for y in (1., 1.8) for h in (.02, .07, .13) for z in (0., .07)], None):
            if K is None:   # 決まった候補でだめなら、いちばん良かった道のまわりをもう少しさがす
                k = best[3]; K = [(k[0] * p, k[1] * q, k[2] + h, k[3] + z, x, k[5]) for p in (1., 1.5) for q in (1., 1.5) for h in (0., .06) for z in (0., .05) for x in (-.09, 0., .09)]
            for k in sorted(K, key=lambda k: k[0] * .05 + k[1] * .05 + k[2] + k[3] * 1.2 + abs(k[4]) + k[5] * .01):
                r = go(k)
                if r[0] < 1e-9: r = go(k, fine)   # よさそうな道は、細かいコマで確かめる
                if best is None or r[0] < best[0]: best = r
                if best[0] == 0: break
            if best[0] == 0: break
        m = t >= ta - .12; M['W'] = np.where(m[:, None], best[1], M['W']); M['V'] = np.where(m[:, None], best[2], M['V']); x = M['Q'].as_quat(); y = Q.as_quat(); M['Q'] = R.from_quat(np.where(m[:, None], y, x)); return best[0]
    def run(s):
        sk, t, n, q = s.sk, s.t, s.n, s.q; T = sk.T; Z = np.zeros(n); lean = keys(t, q.get('lean', [[0, 0]]))[:, 0]; turn = keys(t, q.get('turn', [[0, 0]]))[:, 0]; sway = .006 * np.sin(2 * np.pi * t / 5.3) + keys(t, q.get('shift', [[0, 0]]))[:, 0]; br = np.sin(2 * np.pi * t / 3.6); hips = T['hips'] + np.stack([sway, -.006 - .0015 * br - .012 * np.radians(lean) * 2, -.05 * np.sin(np.radians(lean))], 1); E = lambda x, y, z: R.from_euler('YXZ', np.stack([y + Z, x + Z, z + Z], 1), degrees=True); Q = {'hips': E(lean * .35, turn * .2, sway * -60)}; Q['spine'] = Q['hips'] * E(lean * .25, turn * .25, sway * 60); Q['chest'] = Q['spine'] * E(lean * .25 + .5 * br, turn * .3, Z); Q['upperChest'] = Q['chest'] * E(lean * .15 + .3 * br, turn * .25, Z)
        P = sk.fk({b: Q[b] for b in ('hips', 'spine', 'chest', 'upperChest')} | {b: Q['upperChest'] for b in sk.bones if b not in Q}, hips)
        # 頭と目: 見る先へ、首と頭で7割、残りを目で
        L = q.get('look', [[0, 'viewer']]); V = {'viewer': np.tile(np.array(q.get('viewer', [0, 1.4, 4.]), float), (n, 1)), 'front': np.tile([0, 1.3, 4.], (n, 1))}; hp = P['head'] + [0, .07 * sk.scale, 0]; yp = []
        for ref in L: d = (V[ref[1]] if isinstance(ref[1], str) and ref[1] in V else s.at(ref[1])) - hp; yp.append(np.stack([np.degrees(np.arctan2(d[:, 0], d[:, 2])), np.degrees(np.arctan2(-d[:, 1], np.hypot(d[:, 0], d[:, 2])))], 1))
        gz = yp[0].copy()
        for i in range(1, len(L)): w = ss((t - L[i][0]) / L[i][2] if len(L[i]) > 2 else (t - L[i][0]) / .55)[:, None]; gz = gz * (1 - w) + yp[i] * w
        e = lowpass(gz, .02 * s.fps); hd = lowpass(np.c_[np.clip(gz[:, 0], -45, 45), np.clip(gz[:, 1], -20, 34)], .09 * s.fps) * .68; nod = keys(t, q.get('nod', [[0, 0]]))[:, 0]; roll = keys(t, q.get('tilt', [[0, 0]]))[:, 0]; Q['neck'] = E(lean * .5 + hd[:, 1] * .4 + nod * .3, turn * .6 + hd[:, 0] * .45, roll * .4); Q['head'] = E(hd[:, 1] + nod, hd[:, 0], roll); eye = np.clip(np.c_[e[:, 0] - hd[:, 0], e[:, 1] - hd[:, 1]], [-22, -14], [22, 14])
        # 手: 休む姿勢と持つ区間を、順につなぐ
        for sd, g in SG.items():
            Qc = Q['upperChest']; Q[sd + 'Shoulder'] = Qc; A = P[sd + 'UpperArm']; dn = np.tile([g * .30, -.94, .16], (n, 1)); l = [np.linalg.norm(sk.off(sd + a, sd + b)) for a, b in (('UpperArm', 'LowerArm'), ('LowerArm', 'Hand'))]; H = q.get('hands', {}).get(sd, [])
            rest = dict(W=A + unit(dn) * (sum(l) * .985), Q=handrot(sd, np.tile([g * .16, -.97, .22], (n, 1)), np.tile([-g * .95, -.1, -.1], (n, 1))), V=G.REST, open=G.REST, way=np.tile(G.REST, (15, 1)), back=np.zeros(3)); now, free = rest, 0.; M = dict(W=rest['W'].copy(), Q=rest['Q'], V=np.tile(G.REST, (n, 1))); held = []
            for i, e in enumerate(H):
                t0, t1 = e['from'], e['to']; lv = min(e.get('leave', .7), max(t[-1] - t1 - .12, .1)); nx = H[i + 1] if i + 1 < len(H) else None; cap = sum(l) * .996; ta = max(t0 - e.get('reach', .9), free); o = s.grip(sd, e, Qc, P)
                if t0 <= .05:   # 始めから持っている
                    M['W'], M['Q'], M['V'] = o['W'].copy(), o['Q'], np.broadcast_to(o['V'], (n, np.shape(o['V'])[-1])).copy(); held.append(dict(o, t=(t0, t1), name=e.get('grip') or ('resting on the table' if o['kind'] == 'table' else 'in midair'))); now, free = o, t1 + .12
                    if nx is None and t1 < t[-1] - .3 or nx is not None and nx['from'] - nx.get('reach', .9) > t1 + lv + .1: s.travel(sd, M, o, rest, free, free + lv, A, sum(l) * .996, Qc, P); now, free = rest, free + lv
                    continue
                if 'grip' in e:   # 指を入れる時と抜く時に、どこにも当たらない持ち方を選ぶ
                    j = np.arange(int(t0 * s.fps), min(int(t1 * s.fps), n - 1) + 1, 6)
                    def cost(o): w_ = sk.arm(sd, Qc[j], {b_: P[b_][j] for b_ in ('chest', sd + 'Shoulder')}, o['W'][j], o['Q'][j], still=True)[2]; c = max(w_['wrist'].max() - 60, 0) * .01 + max(w_['miss'].max() - .002, 0) * 20 + max(w_['clash'].max() - .010, 0) * 20 + s.travel(sd, dict(M), now, o, ta, t0, A, cap, Qc, P); return c + (s.travel(sd, dict(M), o, rest, t1 + .12, t1 + .12 + lv, A, cap, Qc, P) if t1 < t[-1] - .3 and c < 9 else 0)
                    b = (cost(o), o)
                    if b[0] > 1e-4:
                        for p in o['others']():
                            c = cost(p); b = min(b, (c, p), key=lambda v: v[0])
                            if c <= 1e-4: break
                    o = b[1]
                s.travel(sd, M, now, o, ta, t0, A, cap, Qc, P); held.append(dict(o, t=(t0, t1), name=e.get('grip') or ('resting on the table' if o['kind'] == 'table' else 'in midair'))); now, free = o, t1 + .12
                if nx is None and t1 < t[-1] - .3 or nx is not None and nx['from'] - nx.get('reach', .9) > t1 + lv + .1: s.travel(sd, M, o, rest, free, free + lv, A, sum(l) * .996, Qc, P); now, free = rest, free + lv
            Qu, Qf, inf = sk.arm(sd, Qc, P, M['W'], M['Q']); Q[sd + 'UpperArm'], Q[sd + 'LowerArm'], Q[sd + 'Hand'] = Qu, Qf, M['Q']; s.hands[sd] = dict(W=inf['W'], Q=M['Q'], V=M['V'], held=held, arm=inf); fingers(sk, Q, sd, M['V'])
        for sd in SG: an = np.tile(T[sd + 'Foot'], (n, 1)); Q[sd + 'Foot'] = Q[sd + 'Toes'] = ry(np.zeros(n) + SG[sd] * 6); Q[sd + 'UpperLeg'], Q[sd + 'LowerLeg'], _ = sk.leg(sd, Q['hips'], hips, an, Q[sd + 'Foot'])
        s.Q, s.hips = Q, hips; X = {}
        for a in q.get('streams', []): p0, p1 = s.at(a['from']), s.at(a['to']); on = sum(ss((t - x0) / .12) * (1 - ss((t - x1) / .14)) for x0, x1 in a['t']); X.setdefault('streams', []).append(dict(color=a.get('color', [150, 196, 214]), r=a.get('r', .0032), v=a.get('v', .04), on=np.round(on, 3).tolist(), a=np.round(p0, 4).tolist(), b=np.round(p1, 4).tolist(), dir=np.round(s.P[a['from'].split('.')[0]][1].apply([1., 0, 0]), 3).tolist()))
        F = q.get('face', []); names = sorted({k for a in F for k in a[1]}); X['face'] = {k: np.round(keys(t, [[a[0], a[1].get(k, 0)] for a in F])[:, 0], 3).tolist() for k in names}
        for b in q.get('blink', []): v = np.array(X['face'].get('blink', [0.] * n)); d = t - b; X['face']['blink'] = np.round(np.maximum(v, np.clip(np.minimum(d / .07, (.24 - d) / .12), 0, 1)), 3).tolist()
        X['look'] = np.round(eye, 2).tolist(); X['props'] = {k: dict(shape=s.defs[k], pos=np.round(v[0], 5).tolist(), rot=np.round(v[1].as_quat(), 5).tolist(), **({'level': np.round(keys(t, q['levels'][k])[:, 0], 4).tolist()} if k in q.get('levels', {}) else {}), **({'room': True} if q['set'][k].get('room') else {})) for k, v in s.P.items()}
        X['holds'] = {sd: [[e['name'] if e['kind'] != 'table' else 'table', *e['t']] for e in s.hands[sd]['held'] if e['kind'] != 'rest'] for sd in SG}   # 持ち方の大写し（film.py … hands）に使う
        for k, v in X['props'].items():
            if np.ptp(np.array(v['pos']), 0).max() < 1e-6 and np.ptp(np.array(v['rot']), 0).max() < 1e-6: v['pos'], v['rot'] = v['pos'][:1], v['rot'][:1]
        return clip(sk, q['name'], q['label'], s.fps, Q, hips, contacts=dict(left=[[0, n - 1]], right=[[0, n - 1]]), **X)
def slerp(a, b, w): d = (a.inv() * b).as_rotvec(); return a * R.from_rotvec(d * w[:, None])
def fingers(sk, Q, sd, V):
    """指の角度を、骨の世界での向きにして Q へ入れる"""
    F = G.rotations(sd, V)
    for f, L in [(f, G.SEG) for f in G.FING] + [('Thumb', G.TSEG)]:
        r = Q[sd + 'Hand']
        for l in L:
            if sd + f + l in sk.T: r = r * F[sd + f + l]; Q[sd + f + l] = r
def smile(face):
    """目を開けた笑顔 happy が 0.5 を超える所（目の形が変わって、別人に見える）。face はキーの並び（act）か、ずっと同じ表情（walk）"""
    if isinstance(face, dict): return [f'face: happy {face["happy"]:g} changes the eyes (limit 0.5). Replace with "face": {json.dumps({**face, "happy": .5})}. For a closed-eye smile use "joy".'] if face.get('happy', 0) > .5 else []
    return [f'face at {a[0]:g}s: happy {a[1]["happy"]:g} changes the eyes (limit 0.5). Replace the row with {json.dumps([a[0], {**a[1], "happy": .5}, *a[2:]])}. For a closed-eye smile use "joy".' for a in face if a[1].get('happy', 0) > .5]
def row(k): return '[' + ', '.join(f'{v:g}' if not isinstance(v, (list, tuple, np.ndarray)) else '[' + ', '.join(f'{x:g}' for x in np.round(v, 3)) + ']' for v in k) + ']'
def rows(s, k, t0, t1):
    """物 k の keys のうち、t0〜t1 秒の形を決めている行の番号。同じ場所・同じ向きで続く行は、いっしょに変える"""
    K = s.q['set'][k].get('keys', []); T = [a[0] for a in K]; i = [j for j, a in enumerate(T) if t0 - .05 <= a <= t1 + .05]
    if not i and T: i = [int(np.argmin([min(abs(a - t0), abs(a - t1)) for a in T]))]
    return [j for j in range(len(K)) if any(all(K[v][1:3] == K[u][1:3] for v in range(min(j, u), max(j, u) + 1)) for u in i)]
def advise(s, sd, at):
    """手首が曲がる、届かない、胴に当たる時に、持っている物の置き方（向き yaw と場所）を変えて試し、いちばん小さい変更を、書きかえる行のまま返す"""
    e = next((e for e in s.hands[sd]['held'] if e['t'][0] - .05 <= at <= e['t'][1] + .05 and '.' in e['name']), None)
    if e is None: return 'Increase reach by 0.3 in the adjacent hands entries. If this repeats, reduce z by 0.03 in pos and keys for the next prop.'
    k = e['name'].split('.')[0]; bad = s.hands[sd]['arm']; w = (bad['wrist'] > 46) | (bad['miss'] > .001) | (bad['clash'] > .008); c = int(np.clip(at * s.fps, 0, s.n - 1)); i = j = c
    while i > max(e['t'][0] * s.fps, c - 90) and w[i - 1]: i -= 1
    while j < min(e['t'][1] * s.fps, c + 90, s.n - 2) and w[j + 1]: j += 1
    J = np.unique(np.linspace(i, j, 7).astype(int)); Qc = s.Q['upperChest'][J]; P = s.sk.fk(s.Q, s.hips); Pj = {b: P[b][J] for b in ('chest', sd + 'Shoulder')}; piv = s.q['set'][k].get('pivot'); off = np.array(s.shape[k]['point'][piv]) if piv else np.zeros(3); L = []; o = s.q['set'][k].get('on'); m = o or k
    y0 = ry(keys(s.t, [[0, s.q['set'][k]['pos'], s.q['set'][k].get('yaw', 0), 0]] + s.q['set'][k].get('keys', []), 2)[:, 0])[J]
    for a in (0, 15, -15, 30, -30, 45, -45):
        Y = ry([a] * len(J)); tip = s.base[k][J] + y0.apply(off); b0 = tip - (Y * y0).apply(off)   # 注ぎ口の場所を変えずに、向きだけを変える
        for x, h, z in [(0, 0, 0)] + [tuple(np.eye(3)[u] * v) for u in range(3) for v in (-.03, .03, -.06, .06)]:
            d = np.array([x, h, z]); W = b0 + Y.apply(e['W'][J] - s.base[k][J]) + d; inf = s.sk.arm(sd, Qc, Pj, W, Y * e['Q'][J], still=True)[2]; f = max(inf['wrist'].max() - 52, 0) / 10 + max(inf['miss'].max() - .001, 0) * 500 + max(inf['clash'].max() - .006, 0) * 200; L.append((f + (abs(a) / 30 + np.abs(d).sum() / .04) * .35, inf['wrist'].max(), a, b0 - s.base[k][J] + d, inf))
    f, wr, a, d, inf = min(L, key=lambda v: v[0]); r = rows(s, m, J[0] / s.fps, J[-1] / s.fps)
    if a == 0 and np.abs(d).max() < 1e-6 or inf['miss'].max() > .003: return f'{m}: move it toward the {NAME[sd]} side and place it 25–32 cm in front of the body. Rotating it in place will not fix this.'
    d = d.mean(0); K = s.q['set'][m].get('keys', []); new = [row([K[i][0], np.array(K[i][1], float) + d, K[i][2] + a, *K[i][3:]]) for i in r]; return (f'{m}: replace the keys rows at {", ".join(f"{K[i][0]:g}s" for i in r)} (estimated wrist bend {wr:.0f}°): ' + ', '.join(new)) if new else f'{m}: set pos to {row(np.array(s.q["set"][m]["pos"], float) + d)} and yaw to {s.q["set"][m].get("yaw", 0) + a:g} (estimated wrist bend {wr:.0f}°).'
def apart(s, k, l, i, j):
    """重なる2つの物を 2.5cm 離すための、書きかえる行。その時に動いている方（なければ後の物）を動かす"""
    go = lambda x: np.ptp(s.P[x][0][max(i - 20, 0):j + 21], 0).max(); a, b = (l, k) if go(l) >= go(k) else (k, l); d = (s.P[a][0][i:j + 1] - s.P[b][0][i:j + 1]).mean(0) * [1, 0, 1]; d = d / np.linalg.norm(d) * .025 if np.linalg.norm(d) > .01 else np.array([.025, 0, 0]); K = s.q['set'][a].get('keys', []); r = rows(s, a, i / s.fps, j / s.fps)
    return f'{a}: update positions in the rows at {", ".join(f"{K[x][0]:g}s" for x in r)}: ' + ', '.join(row(np.array(K[x][1], float) + d) for x in r) + ('. Offset the initial pos by the same amount.' if K[r[0]][1] == s.q['set'][a]['pos'] else '') if r else f'{a}: set pos to {row(np.array(s.q["set"][a]["pos"], float) + d)}.'
def touch(s, step=2):
    """指と手のひらが、持つ物に触れているか、どこかに入りこんでいないかを計る。返す: (画面に出す行, FAILの理由)"""
    J = np.arange(0, s.n, step); t = s.t[J]; say, bad = [], []; D = G.FING + ('Thumb',); part = lambda i: NAME[D[i // 9]] if i < 45 else NAME['palm']; top = lambda k: s.q['set'].get(k, {}).get('shape') == 'table'
    for sd in SG:
        o = s.hands[sd]; Z, r, _ = s.points(sd, J, o['W'], o['Q'], o['V']); o['Z'], o['r'] = Z, r; d = s.gaps(J, Z, r)
        for e in o['held']:
            m = (t >= e['t'][0]) & (t <= e['t'][1])
            if e['kind'] == 'rest' or not m.any(): continue
            k = e['name'].split('.')[0]; w = f"{NAME[sd]} {e['name']} {e['t'][0]}–{e['t'][1]}s"; tb = [d[b][m] for b in d if top(b)]; y = d[k][m] if k in d else np.min(tb, 0) if tb else Z[m][..., 1] - r - e['top']; on = np.array([(y[:, i * 9:i * 9 + 9].min(1) < .0018).all() for i in range(5)]); need = e['need']; deep = -y.min() * 1000; i = np.unravel_index(y.argmin(), y.shape)[1]
            say.append(f"  {w}: {on.sum()} fingers in contact ({', '.join(NAME[f] for f, v in zip(D, on) if v) or 'none'}), max penetration {max(deep, 0):.1f} mm, hand turn {e['turn'][0]:.0f}°, tilt {e['turn'][1]:.0f}°.")
            if on.sum() < need: bad.append(f"{w}: only {on.sum()} fingers in contact (need at least {need}). {TOUCH[e['kind']]}")
            if k in s.P and s.shape[k].get('lid'):   # 器の口の上に、指が出ていないか
                p, rot = s.P[k][0][J[m]], s.P[k][1][J[m]].inv(); u = np.min([G.Lid(*s.shape[k]['lid']).d(rot.apply(Z[m][:, c] - p)) for c in range(45)], 1); c = int(u.argmin())
                if u.min() < -.004: bad.append(f"{w}: {part(c)} extends {-u.min() * 1000:.0f} mm above the rim of {k}. Remove any turn or tilt overrides. Otherwise, lower the grip point at by 1 cm.")
            if deep > 2.6: bad.append(f"{w}: {part(i)} penetrates by {deep:.1f} mm.")
        for k, y in d.items():   # 持っていない間の、ぶつかり
            free = np.ones(len(J), bool)
            for e in o['held']: free &= ~((t >= e['t'][0]) & (t <= e['t'][1]) & (e['name'].split('.')[0] == k or e['kind'] == 'table' and top(k)))
            y = np.where(free[:, None], y, 9.)
            if y.min() < -.0045: i = np.unravel_index(y.argmin(), y.shape)[1]; u = np.flatnonzero(y.min(1) < -.0045); e = min(o['held'], key=lambda e: min(abs(e['t'][0] - t[u[0]]), abs(e['t'][1] - t[u[-1]])), default=None); x = e and (f"The hand is holding {e['name']} then. Move {k} 3 cm away." if e['t'][0] - .01 <= t[u[0]] <= e['t'][1] + .01 else f"{e['name']}: increase reach and leave by 0.3. If this repeats, move the x coordinate of {k} in pos (and in keys if animated) by {'-' if sd == 'left' else '+'}0.04 m."); bad.append(f"{NAME[sd]} {part(i)} penetrates {k} by {-y.min() * 1000:.0f} mm ({t[u[0]]:.1f}–{t[u[-1]]:.1f}s). {x or ''}")
    for k, (p, rot) in s.P.items():   # だれも持っていないのに動く物
        if s.q['set'].get(k, {}).get('on'): continue
        go = np.r_[False, (np.linalg.norm(np.diff(p[J], axis=0), axis=1) > .0004) | ((rot[J[:-1]].inv() * rot[J[1:]]).magnitude() > .002)]
        for sd in SG:
            for e in s.hands[sd]['held']: go &= ~((t >= e['t'][0] - .01) & (t <= e['t'][1] + .01) & (e['name'].split('.')[0] == k))
        if go.any(): u = np.flatnonzero(go); bad.append(f'{k} moves without being held ({t[u[0]]:.1f}–{t[u[-1]]:.1f}s). Extend the hands interval 0.05 seconds before and after the movement.')
    a, b = [s.hands[k]['Z'][::2, :45] for k in ('left', 'right')]; rr = s.hands['left']['r'][:45, None] + s.hands['right']['r'][:45]; near = np.array([(np.linalg.norm(x[:, None] - y[None], axis=2) - rr).min() for x, y in zip(a, b)])
    if near.min() < -.003: bad.append(f'Fingers from opposite hands overlap by {-near.min() * 1000:.0f} mm ({t[::2][near.argmin()]:.1f}s).')
    return say, bad
def pours(s):
    """注いだ水が、重力でまっすぐ落ちて、器の口の中に入るか。view/src/stage.js と同じ計算"""
    bad = []
    for a in s.q.get('streams', []):
        k = a['to'].split('.')[0]; p, e, b = s.at(a['from']), s.P[a['from'].split('.')[0]][1].apply([1., 0, 0]), s.at(a['to']); lid = s.shape.get(k, {}).get('lid'); v = a.get('v', .04); worst = (0, None)
        for y0, r in [(b[:, 1], .8 * lid[0] if lid else .04)] + ([(s.P[k][0][:, 1] + lid[1], lid[0] - a.get('r', .0032) - .002)] if lid else []):
            vy = -np.minimum(e[:, 1], 0) * v; h = p[:, 1] - y0; d = np.where(h > 0, (np.sqrt(vy ** 2 + 2 * 9.8 * np.maximum(h, 0)) - vy) / 9.8, 0); q = p + e * v * d[:, None]; on = np.any([(s.t > x + .1) & (s.t < z - .1) for x, z in a['t']], 0) & (h > 0); o = (q - (s.P[k][0] if k in s.P else b))[:, [0, 2]]; f = np.where(on, np.linalg.norm(o, axis=1) - r, -1)
            if f.max() > worst[0]: i = int(f.argmax()); worst = (f.max(), i, o[on].mean(0))
        if worst[1] is not None:
            f, i, o = worst; m = a['from'].split('.')[0]; K = s.q['set'][m].get('keys', []); t0, t1 = next((x, z) for x, z in a['t'] if x <= s.t[i] <= z); R_ = rows(s, m, t0, t1); d = np.array([-o[0], 0, -o[1]]); bad.append(f"Water from {a['from']} misses the opening of {k} by {f * 1000:.0f} mm ({s.t[i]:.1f}s). Update the positions in {m} keys at {', '.join(f'{K[x][0]:g}s' for x in R_)}: " + ', '.join(row(np.array(K[x][1], float) + d) for x in R_))
    return bad
def check(s):
    """手と物の触れ方、手首の曲がり、腕の届かない長さ、足のすべりを、全コマで測る"""
    sk = s.sk; P = sk.fk(s.Q, s.hips); z = sk.scale; out = {}; say, hit = touch(s); hit += pours(s); print('\n'.join(say))
    for sd in SG:
        inf = s.hands[sd]['arm']; W = P[sd + 'Hand']; v = np.linalg.norm(np.diff(W, axis=0), axis=1) * s.fps; ac = np.linalg.norm(np.diff(W, 2, axis=0), axis=1) * s.fps ** 2; ev = np.linalg.norm(np.diff(P[sd + 'LowerArm'], axis=0), axis=1) * s.fps; a = P[sd + 'Foot']; out[sd] = dict(miss_mm=round(inf['miss'].max() * 1000, 2), hand_speed=round(v.max(), 2), hand_acc=round(ac.max(), 1), acc_at=round(float(s.t[ac.argmax()]), 1), elbow_speed=round(ev.max(), 2), wrist=round(inf['wrist'].max(), 0), wrist_at=round(float(s.t[inf['wrist'].argmax()]), 1), clash_mm=round(inf['clash'].max() * 1000, 1), clash_at=round(float(s.t[inf['clash'].argmax()]), 2), foot_slip_mm=round(float(np.linalg.norm(a - a[0], axis=1).max() * 1000), 2))
        at = lambda x: f'{s.t[x.argmax()]:.1f}s'; o = out[sd]; n_ = NAME[sd]
        if o['miss_mm'] >= 3: hit.append(f"{n_} is {o['miss_mm']:.0f} mm short of its target ({at(inf['miss'])}). {advise(s, sd, s.t[inf['miss'].argmax()])}")
        if o['wrist'] >= 65: hit.append(f"{n_} bends {o['wrist']:.0f}° at the wrist ({at(inf['wrist'])}). {advise(s, sd, s.t[inf['wrist'].argmax()])}")
        if inf['back'].max() >= 45: hit.append(f"{n_} elbow goes {inf['back'].max():.0f}° behind the shoulder ({at(inf['back'])}), which a real shoulder cannot do. Slant the prop with pitch, or move it 5 cm forward, so the forearm comes from below.")
        if o['clash_mm'] >= 12: hit.append(f"{n_} arm penetrates the torso by {o['clash_mm']:.0f} mm ({at(inf['clash'])}). {advise(s, sd, s.t[inf['clash'].argmax()])}")
        if o['hand_acc'] >= 40: hit.append(f"{n_} moves abruptly ({o['acc_at']:.1f}s). Increase the adjacent hands reach or leave by 0.3. Space prop keys at least 0.5 seconds apart.")
        if o['foot_slip_mm'] >= 3: hit.append(f"{n_} side foot slides {o['foot_slip_mm']:.0f} mm. Reduce shift and lean.")
    # 前腕が道具や台に入りこんでいないか、道具どうしが重なっていないか（6コマおき）
    J = np.arange(0, s.n, 6); V = {k: np.unique(np.concatenate([np.array(p['v'], float).reshape(-1, 3) for p in s.defs[k]['parts'] if not p.get('level')]).round(3), axis=0) for k in s.P}
    W3 = lambda k: s.P[k][0][J][:, None] + np.stack([s.P[k][1][J].apply(np.tile(v, (len(J), 1))) for v in V[k]], 1)
    for k in s.P:
        X = W3(k); top = X[..., 1].max(1); table = s.q['set'][k]['shape'] == 'table'
        for sd in SG:
            use = np.zeros(len(J), bool)
            for e in s.hands[sd]['held']: use |= (s.t[J] > e['t'][0] - .3) & (s.t[J] < e['t'][1] + .3) & (e['name'].split('.')[0] == k)
            E, W = P[sd + 'LowerArm'][J], P[sd + 'Hand'][J]; d = np.zeros(len(J))
            if table: lo, hi = X.min(1), X.max(1); d = np.max([np.where(((q > lo) & (q < hi))[:, [0, 2]].all(1) & (q[:, 1] < hi[:, 1]) & (q[:, 1] > hi[:, 1] - .12), np.minimum(hi[:, 1] - q[:, 1], np.minimum(q[:, 2] - lo[:, 2], hi[:, 2] - q[:, 2])), 0) for q in [E + (W - E) * u for u in (.4, .6, .8, 1.)]], 0)
            else: A, D = E, W - E; u = np.clip(((X - A[:, None]) * D[:, None]).sum(2) / (D * D).sum(1)[:, None], 0, 1); d = np.maximum(.028 * z - np.linalg.norm(X - A[:, None] - D[:, None] * u[..., None], axis=2), 0).max(1)
            d[use] = 0
            if d.max() > .008: hit.append(f'{NAME[sd]} forearm penetrates {k} by {d.max() * 1000:.0f} mm ({s.t[J][d.argmax()]:.1f}s).')
    N = [k for k in s.P if s.q['set'][k]['shape'] != 'table']
    # 手と持ち物が、頭・髪・頭の飾りに入っていないか。わざと当てる物は、台本の touch に ["物", "head"]
    Hq, Hp = s.Q['head'], P['head']; near = lambda k: [k, 'head'] in s.q.get('touch', []) or ['head', k] in s.q.get('touch', [])
    def deep(X, r, J_): m = X.shape[1]; return s.sk.inhead(X.reshape(-1, 3), r, Hq[np.repeat(J_, m)], np.repeat(Hp[J_], m, 0)).reshape(X.shape[:2])
    for sd in SG:
        o = s.hands[sd]; J_ = np.arange(0, s.n, 2); Z, r = o['Z'], o['r']; d = deep(Z, np.tile(r, len(J_)), J_).max(1)
        for e in o['held']:
            if e['kind'] != 'rest' and near(e['name'].split('.')[0]): d[(s.t[J_] > e['t'][0] - .3) & (s.t[J_] < e['t'][1] + .3)] = 0
        if d.max() > .008: u = s.t[J_][d > .008]; hit.append(f'{NAME[sd]} enters the head or hair by {d.max() * 1000:.0f} mm ({u[0]:.1f}–{u[-1]:.1f}s). Move the spot, grip prop, or keys away from the head (forward by 0.08 or down by 0.08).')
    for k in N:
        if near(k): continue
        X = W3(k); d = deep(X, .0, J).max(1)
        if d.max() > .008: u = s.t[J][d > .008]; hit.append(f'{k} enters the head or hair by {d.max() * 1000:.0f} mm ({u[0]:.1f}–{u[-1]:.1f}s). Move its pos or keys away from the head, or add ["{k}", "head"] to touch if it is meant to rest there.')
    for a, k in enumerate(N):
        for l in N[a + 1:]:
            if s.q['set'][k].get('on') == l or s.q['set'][l].get('on') == k or [k, l] in s.q.get('touch', []) or [l, k] in s.q.get('touch', []): continue
            A, B = W3(k), W3(l); lo, hi = np.maximum(A.min(1), B.min(1)), np.minimum(A.max(1), B.max(1)); m = np.flatnonzero((hi - lo > .004).all(1))   # まず箱どうしで重なるコマだけ
            from scipy.spatial import cKDTree
            c = lambda X, Y: ((np.abs(X[:, None, 1] - Y[None, :, 1]) < .012) & (np.hypot(*(X[:, None, [0, 2]] - np.median(Y[:, [0, 2]], 0)).transpose(2, 0, 1)) < .82 * np.hypot(*(Y[None][:, :, [0, 2]] - np.median(Y[:, [0, 2]], 0)).transpose(2, 0, 1)))).any()
            bad_ = [j for j in m if cKDTree(A[j]).query(B[j])[0].min() < .006 and c(A[j], B[j]) and c(B[j], A[j])]
            if bad_: hit.append(f'{k} overlaps {l} ({s.t[J][bad_[0]]:.1f}–{s.t[J][bad_[-1]]:.1f}s). {apart(s, k, l, J[bad_[0]], J[bad_[-1]])}')
    v, at_, b = spin(clip(sk, '', '', s.fps, s.Q, s.hips))
    if v > 25: hit.append(f'{b} turns {v:.0f} degrees in one frame ({at_:.2f}s; limit 25). Increase the adjacent hands reach or leave by 0.3, or separate the keys in look, nod, turn, or tilt by at least 0.3 seconds.')
    print(f'Largest one-frame joint turn: {v:.1f} degrees ({b}, {at_:.2f}s)'); [print('Warning:', w) for w in smile(s.q.get('face', []))]; print('Metrics:', json.dumps(out, ensure_ascii=False)); print('PASS' if not hit else 'FAIL. Fix the following %d issues' % len(hit)); [print(f'  {i + 1}.', h) for i, h in enumerate(hit)]; return not hit
if __name__ == '__main__':
    sk = Skel(sys.argv[1]); q = json.load(open(sys.argv[2])); PR.load(q, os.path.dirname(sys.argv[2])); PR.fit(q, sk); a = Act(sk, q); c = a.run(); fine = cam.put(c, q, os.path.dirname(sys.argv[2])); json.dump(c, open(sys.argv[3], 'w'), ensure_ascii=False, separators=(',', ':')); ok = check(a) and fine; print(sys.argv[3], os.path.getsize(sys.argv[3]) // 1000, 'KB', c['frames'], 'frames'); sys.exit(0 if ok else 1)
