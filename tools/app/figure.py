"""できあがった VRM の体つきを表1つで変える: figure.py もとの.vrm 出力.vrm figure.json  （もとは書きかえない）
figure.json: {"profile": [[高さ m, 幅の倍率, 奥行きの倍率], ...], "arm": 1.0, "bust": {"y": 1.15, "amount": 0.01, "width": 0.05, "x": 0.05}}
profile: 立ち姿の高さごとの倍率（間はなめらかにつなぐ。表の外は端の値）。首から上は自動で 1 に戻す。頭・手・足の大きさは変えず、付いた関節と一緒に動く
arm: 腕の太さの倍率（1 = 変えない）。bust: 胸のふくらみを前へ足す量 amount、中心の高さ y、広さ width、左右の中心 x（すべて m）。profile か bust の片方だけでもよい
骨・当たり・表情・輪郭線の面も同じ式で動かす"""
import json, os, re, sys, numpy as np
from scipy.interpolate import PchipInterpolator
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from soft import Glb, ss, NC, CT

ARM = re.compile(r'Arm|Elbow|ForeTwist|Hand|Thumb|Index|Middle|Ring|Little'); HAND = re.compile(r'Hand|Thumb|Index|Middle|Ring|Little')

def main(src, dst, conf):
    assert os.path.realpath(src) != os.path.realpath(dst), 'The output must not overwrite the input'
    cf = json.load(open(conf, encoding='utf-8')); g = Glb(src); js = g.js; N = js['nodes']; assert len(js['skins']) == 1, 'Exactly one skin is expected'; jn = js['skins'][0]['joints']
    Iv = g.arr(js['skins'][0]['inverseBindMatrices']); I = Iv.reshape(-1, 4, 4).transpose(0, 2, 1).astype(float); D = np.linalg.inv(I); P0 = D[:, :3, 3].copy()   # 立ち姿の関節の位置
    par = {c: i for i, n in enumerate(N) for c in n.get('children', [])}; hb = {k: v['node'] for k, v in js['extensions']['VRMC_vrm']['humanoid']['humanBones'].items()}
    J = lambda b: P0[jn.index(hb[b])]
    def kind(i):
        k = i
        while k is not None:
            if k == hb['head']: return 'head'
            k = par.get(k)
        n = N[i].get('name', ''); side = 'L' if n.startswith('left') else 'R'
        if ARM.search(n) and 'Shoulder' not in n: return ('hand' if HAND.search(n) else 'arm') + side
        if re.search(r'(left|right)(Foot|Toes)', n): return 'foot' + side
        return 'body'
    K = [kind(i) for i in jn]
    tab = np.array(cf.get('profile') or [[0, 1, 1], [2, 1, 1]], float); assert len(tab) >= 2 and (np.diff(tab[:, 0]) > 0).all() and (tab[:, 1:] > 0).all(), 'profile: heights must increase and scales must be positive'
    Sx, Sz = (PchipInterpolator(tab[:, 0], tab[:, k]) for k in (1, 2)); neck = J('neck')[1]
    def scale(y):
        q = ss((neck - y) / .05); c = np.clip(y, tab[0, 0], tab[-1, 0]); return 1 + (Sx(c) - 1) * q, 1 + (Sz(c) - 1) * q
    def line(pts):  # 関節を結んだ線の、高さごとの x と z
        p = np.array(sorted(pts, key=lambda v: v[1])); return lambda y: (np.interp(y, p[:, 1], p[:, 0]), np.interp(y, p[:, 1], p[:, 2]))
    torso = line([J(b) for b in ('hips', 'spine', 'chest', 'upperChest', 'neck') if b in hb]); legs = {s: line([J(s + b) for b in ('UpperLeg', 'LowerLeg', 'Foot')]) for s in ('left', 'right')}; hipY = J('leftUpperLeg')[1]; bust = cf.get('bust')
    if bust and bust['amount'] > .03: print('WARNING: bust amount above 30 mm may break the clothing shape')
    def body(V):
        """胴と脚: 中心の線からの距離に倍率をかける。股より下は、それぞれの脚の線が中心"""
        x, y, z = V[:, 0], V[:, 1], V[:, 2]; _, tz = torso(y); (lx, lz), (rx, rz) = legs['left'](y), legs['right'](y); w = ss((hipY + .02 - y) / .12); side = ss(.5 + x / .06)
        cx = w * (lx * side + rx * (1 - side)); cz = tz * (1 - w) + w * (lz * side + rz * (1 - side)); sx, sz = scale(y)
        out = V.copy(); out[:, 0] = cx + (x - cx) * sx; out[:, 2] = cz + (z - cz) * sz
        if bust:
            x0, wd = bust.get('x', .05), bust.get('width', .05); bump = np.maximum(*[np.exp(-(((x - s * x0) / wd) ** 2)) for s in (1, -1)]) * np.exp(-(((y - bust['y']) / (wd * 1.1)) ** 2))
            out[:, 2] += bust['amount'] * bump * ss((z - cz) / .06)
        return out - V
    am = float(cf.get('arm', 1.))
    def slim(V, s):  # 腕の太さ: 腕の骨の線までの距離に倍率。肩の口では変えず、下へ向けてかける
        pts = [J(s + b) for b in ('UpperArm', 'LowerArm', 'Hand')]; best = np.full(len(V), np.inf); foot = np.zeros_like(V); along = np.zeros(len(V)); done = 0.
        for a, b in zip(pts, pts[1:]):
            d = b - a; L = np.linalg.norm(d); t = np.clip((V - a) @ d / (L * L), 0, 1); f = a + t[:, None] * d; q = np.linalg.norm(V - f, axis=1); m = q < best; best[m] = q[m]; foot[m] = f[m]; along[m] = done + t[m] * L; done += L
        return (V - foot) * (am - 1) * (ss((along - .02) / .08) * (1 - ss((along - done + .05) / .05)))[:, None]
    side = dict(L='left', R='right')
    def move(V, W):
        """V: 立ち姿の点、W: 点ごとの種類の割合 {種類: 値}。移動量を返す"""
        d = np.zeros_like(V); rest = np.ones(len(V))
        for k, f in W.items():
            if k == 'body': continue
            rest -= f
            if k == 'head': continue
            s = side[k[-1]]; root = J(s + ('Foot' if k.startswith('foot') else 'UpperArm'))[None]; q = body(root)[0]
            d += f[:, None] * (q + (slim(V, s) if k.startswith('arm') and am != 1 else 0))
        return d + np.clip(rest, 0, 1)[:, None] * body(V)
    one = lambda i: {K[i]: np.ones(1)}
    # 関節と節
    P1 = P0 + np.concatenate([move(P0[i:i + 1], one(i)) for i in range(len(jn))])
    for i, n in enumerate(jn):
        p = par.get(n); d = P1[i] - P0[i]; R = np.eye(3)
        if p in jn: k = jn.index(p); d = d - (P1[k] - P0[k]); R = D[k][:3, :3]
        t = np.array(N[n].get('translation', [0, 0, 0]), float) + R.T @ d; N[n]['translation'] = [float(v) for v in t]
    D1 = D.copy(); D1[:, :3, 3] = P1; I1 = np.linalg.inv(D1); Iv[:] = I1.transpose(0, 2, 1).reshape(-1, 16)
    # 当たり
    for c in js['extensions'].get('VRMC_springBone', {}).get('colliders', []):
        if c['node'] not in jn: continue
        i = jn.index(c['node'])
        for sh in c['shape'].values():
            ys = []
            for key in ('offset', 'tail'):
                if key not in sh: continue
                p = (D[i] @ np.r_[sh[key], 1.])[:3]; ys.append(p[1]); q = p + move(p[None], one(i))[0]; sh[key] = (I1[i] @ np.r_[q, 1.])[:3].tolist()
            if K[i] == 'body': sx, sz = scale(np.mean(ys)); sh['radius'] = float(sh['radius'] * np.sqrt(sx * sz))
    # 面
    def target(i):  # 表情の動き: (点の番号, 値の置き場)
        a = js['accessors'][i]
        def raw(v, off, t, n): return np.frombuffer(g.B, t, n, js['bufferViews'][v].get('byteOffset', 0) + off)
        if 'sparse' in a:
            s = a['sparse']; k = raw(s['indices']['bufferView'], s['indices'].get('byteOffset', 0), CT[s['indices']['componentType']], s['count'])
            return k.astype(int), raw(s['values']['bufferView'], s['values'].get('byteOffset', 0), '<f4', s['count'] * 3).reshape(-1, 3)
        if 'bufferView' in a: return np.arange(a['count']), g.arr(i)
        return None
    done, D_all, biggest = {}, [], 0.
    for name, at in g.prims():
        pid = at['POSITION']
        if pid not in done:
            A = g.arr(pid); V = A.astype(float); Ji = g.arr(at['JOINTS_0']); w = g.arr(at['WEIGHTS_0']).astype(float); w /= w.sum(1, keepdims=True)
            W = {k: (np.array([x == k for x in K])[Ji] * w).sum(1) for k in set(K)}; d = move(V, W); done[pid] = (V, W, d); A[:] = V + d; a = js['accessors'][pid]; a['min'], a['max'] = A.min(0).tolist(), A.max(0).tolist()
            biggest = max(biggest, float(np.linalg.norm(d, axis=1).max())); D_all.append((V, d))
            if 'NORMAL' in at:
                sx, sz = scale(V[:, 1]); b = W.get('body', 0); n = g.arr(at['NORMAL']); m = n / np.stack((1 + (sx - 1) * b, np.ones(len(V)), 1 + (sz - 1) * b), 1); n[:] = m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
    seen = set()
    for m in js['meshes']:
        for q in m['primitives']:
            pid = q['attributes']['POSITION']
            for t in q.get('targets', []):
                ti = t.get('POSITION')
                if ti is None or ti in seen or pid not in done: continue
                seen.add(ti); r = target(ti)
                if r is None: continue
                k, val = r; V, W, d = done[pid]; hit = (np.abs(val).max(1) > 1e-6) & (np.linalg.norm(d[k], axis=1) > 1e-6)
                if not hit.any(): continue
                j = k[hit]; val[hit] = val[hit] + move(V[j] + val[hit], {n: f[j] for n, f in W.items()}) - d[j]
                a = js['accessors'][ti]; full = np.zeros((a['count'], 3)); full[k] = val; a['min'], a['max'] = full.min(0).tolist(), full.max(0).tolist()
    # 重なった層（肌・服・線）のずれ: もと 3mm 以内の点どうしで、移動量の差
    from scipy.spatial import cKDTree
    V = np.concatenate([v for v, _ in D_all]); d = np.concatenate([x for _, x in D_all]); e = cKDTree(V).query_pairs(.003, output_type='ndarray'); gap = np.linalg.norm(d[e[:, 0]] - d[e[:, 1]], axis=1) * 1000 if len(e) else np.zeros(1)
    print(f'Largest movement {biggest * 1000:.1f} mm. Movement difference between points within 3 mm: 99.9th percentile {np.percentile(gap, 99.9):.2f} mm, maximum {gap.max():.2f} mm, {int((gap > 2).sum())} pairs over 2 mm')
    bad = np.percentile(gap, 99.9) > 2.; g.save(dst); print('FAIL (layers may separate)' if bad else 'PASS'); return int(bad)

if __name__ == '__main__':
    if len(sys.argv) != 4: sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
