"""できあがった VRM に揺れる骨を足す: soft.py もとの.vrm 出力.vrm soft.json  （もとは書きかえない）
soft.json: {"springs": [...], "colliders": [...]}。位置はすべて立ち姿のメートル（+x がキャラの左、+y 上、+z 前）
spring: name, parent（人型の骨の名前か節の名前）, root（付け根）, tip（先）, area {center, size[rx,ry,rz]}（この楕円の中の点が付いていく。位置だけで決めるので、肌・服・線・ひもは同じ重みになる）
  任意: hz 3.6（硬さ: 1秒のゆれ回数）, damping .22（0=止まらない〜1=ゆれ返さない）, follow .8（付いていく割合の最大）, feather .6（ふちのぼかし）, gravity 0, hit_radius 0,
  segments 1（首飾り・帽子の先など長い物は 2〜3）, ramp false（true: 付け根では動かず、先ほど動く）, mirror false（true: left/right の左右一組を作る。x は左側の値を書く）, colliders [当たりの名前]
collider: name, bone, center, radius, tail（あればカプセル）"""
import json, os, struct, sys, numpy as np
CT = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}; NC = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)
ss = lambda t: (lambda q: q * q * (3 - 2 * q))(np.clip(t, 0, 1))
FPS = 30.   # 硬さと止まりやすさを、ゆれる骨の値に直す時の基準

class Glb:
    def __init__(s, p): b = open(p, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; s.js = json.loads(b[20:20 + n]); s.B = bytearray(b[28 + n:])
    def arr(s, i):  # 中身をそのまま指す（書きかえると元が変わる）
        a = s.js['accessors'][i]; v = s.js['bufferViews'][a['bufferView']]; assert 'byteStride' not in v and 'sparse' not in a, 'Interleaved or sparse vertex data is not supported'; c = NC[a['type']]
        return np.frombuffer(s.B, CT[a['componentType']], a['count'] * c, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, c)
    def add(s, a, typ):  # float の表を後ろに足す
        while len(s.B) % 4: s.B.append(0)
        s.js['bufferViews'].append(dict(buffer=0, byteOffset=len(s.B), byteLength=a.nbytes)); s.B = s.B + a.astype('<f4').tobytes()
        s.js['accessors'].append(dict(bufferView=len(s.js['bufferViews']) - 1, componentType=5126, count=len(a), type=typ)); return len(s.js['accessors']) - 1
    def node(s, name):
        hb = s.js['extensions']['VRMC_vrm']['humanoid']['humanBones']
        if name in hb: return hb[name]['node']
        k = [i for i, n in enumerate(s.js['nodes']) if n.get('name') == name]; assert k, f'No bone or node named {name}'; return k[0]
    def prims(s):  # 骨に付いた面: (網の名前, 属性)
        for n in s.js['nodes']:
            if 'mesh' in n and 'skin' in n:
                for q in s.js['meshes'][n['mesh']]['primitives']: yield n.get('name', ''), q['attributes']
    def save(s, p):
        while len(s.B) % 4: s.B.append(0)
        s.js['buffers'][0]['byteLength'] = len(s.B); j = json.dumps(s.js, separators=(',', ':'), ensure_ascii=False).encode(); j += b' ' * (-len(j) % 4)
        with open(p, 'wb') as f: f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(s.B)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(s.B), 0x004E4942) + bytes(s.B))

def expand(S):
    """mirror の指定を左右の2本にする"""
    for c in S:
        if not c.get('mirror'): yield {**c, 'side': 0}; continue
        for side, nm in ((1, 'left'), (-1, 'right')):
            f = lambda p: [p[0] * side, p[1], p[2]]
            yield {**c, 'name': nm + c['name'][:1].upper() + c['name'][1:], 'side': side, 'root': f(c['root']), 'tip': f(c['tip']), 'area': dict(center=f(c['area']['center']), size=c['area']['size'])}

def main(src, dst, conf):
    assert os.path.realpath(src) != os.path.realpath(dst), 'The output must not overwrite the input'
    cf = json.load(open(conf, encoding='utf-8')); g = Glb(src); js = g.js; N = js['nodes']; assert len(js['skins']) == 1, 'Exactly one skin is expected'; sk = js['skins'][0]; jn = sk['joints']
    I = list(g.arr(sk['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float))
    ibm = lambda i: I[jn.index(i)]   # 立ち姿の位置 → その骨の座標
    loc = lambda i, p: (ibm(i) @ np.r_[p, 1.])[:3]
    sb = js['extensions'].setdefault('VRMC_springBone', dict(specVersion='1.0')); js['extensionsUsed'] = sorted(set(js.get('extensionsUsed', [])) | {'VRMC_springBone'})
    groups = {x.get('name'): i for i, x in enumerate(sb.get('colliderGroups', []))}   # もとからある当たりも名前で使える
    for c in cf.get('colliders', []):
        b = g.node(c['bone']); o = loc(b, c['center']); r = float(c['radius'])
        shape = dict(capsule=dict(offset=o.tolist(), radius=r, tail=loc(b, c['tail']).tolist())) if 'tail' in c else dict(sphere=dict(offset=o.tolist(), radius=r))
        sb.setdefault('colliders', []).append(dict(node=b, shape=shape)); sb.setdefault('colliderGroups', []).append(dict(name=c['name'], colliders=[len(sb['colliders']) - 1])); groups[c['name']] = len(sb['colliderGroups']) - 1
    made = []
    for c in expand(cf['springs']):
        assert not any(n.get('name', '').startswith(c['name'] + '_') for n in N), f"A spring named {c['name']} already exists"
        par = g.node(c['parent']); M = ibm(par).copy(); r, t = np.array(c['root'], float), np.array(c['tip'], float); n = int(c.get('segments', 1)); L = float(np.linalg.norm(t - r)) / n; assert L > 1e-4, c['name'] + ': root and tip are the same point'
        pts = [loc(par, r + (t - r) * k / n) for k in range(n + 1)]; ids = []; up, prev = par, np.zeros(3)   # 節の回転は0なので、新しい骨の向きは親と同じ
        for k, q in enumerate(pts):
            i = len(N); N.append(dict(name=f"{c['name']}_{k}", translation=[float(v) for v in q - prev])); N[up].setdefault('children', []).append(i); ids.append(i); up, prev = i, q
            if k < n: T = np.eye(4); T[:3, 3] = -q; jn.append(i); I.append(T @ M)
        hz, z = c.get('hz', 3.6), c.get('damping', .22); w = 2 * np.pi * hz
        j = dict(hitRadius=c.get('hit_radius', 0.), stiffness=round(w * w * L / FPS, 4), gravityPower=c.get('gravity', 0.), gravityDir=[0, -1, 0], dragForce=round(1 - float(np.exp(-2 * z * w / FPS)), 4))
        sp = dict(name=c['name'], joints=[dict(node=i, **j) for i in ids])
        if c.get('colliders'): sp['colliderGroups'] = [groups[x] for x in c['colliders']]
        sb.setdefault('springs', []).append(sp); made.append((c, [jn.index(i) for i in ids[:-1]], r, t))
    assert len(jn) <= 256, f'Too many bones: {len(jn)} (limit 256)'
    sk['inverseBindMatrices'] = g.add(np.array(I).transpose(0, 2, 1).reshape(-1, 16).astype('<f4'), 'MAT4')
    head = {jn.index(g.node(b)) for b in ('head', 'leftUpperArm', 'rightUpperArm', 'leftLowerArm', 'rightLowerArm', 'leftHand', 'rightHand')}; parents = {jn.index(g.node(c['parent'])) for c, *_ in made}
    moved = {c['name']: 0 for c, *_ in made}; limb = dict(moved); seen = set(); nb = len(jn); first = min(b for _, B, *_ in made for b in B)
    for name, a in g.prims():
        key = (a['JOINTS_0'], a['WEIGHTS_0'])
        if key in seen: continue
        seen.add(key); V = g.arr(a['POSITION']).astype(float); J = g.arr(a['JOINTS_0']); W = g.arr(a['WEIGHTS_0']); assert W.dtype.kind == 'u', 'Unsigned integer weights are expected'
        full = np.iinfo(W.dtype).max; old = np.zeros((len(V), nb)); np.add.at(old, (np.repeat(np.arange(len(V)), 4), J.ravel()), (W / W.sum(1, keepdims=True)).ravel())
        new = np.zeros((len(V), nb))
        for c, B, r, t in made:
            ar = c['area']; d = np.linalg.norm((V - ar['center']) / ar['size'], axis=1); f = c.get('follow', .8) * ss((1 - d) / c.get('feather', .6))
            if c['side']: f *= ss(.5 + c['side'] * V[:, 0] / .05)
            u = np.clip((V - r) @ (t - r) / ((t - r) @ (t - r)), 0, 1)
            if c.get('ramp'): f = f * ss(u)
            f[f < .004] = 0; k = np.flatnonzero(f); moved[c['name']] += len(k); limb[c['name']] += int(((old[k][:, [h for h in head if h not in parents]].sum(1)) > .5).sum())
            x = np.clip(u * len(B) - .5, 0, len(B) - 1); i0 = x.astype(int); i1 = np.minimum(i0 + 1, len(B) - 1); q = x - i0
            np.add.at(new, (k, np.array(B)[i0[k]]), f[k] * (1 - q[k])); np.add.at(new, (k, np.array(B)[i1[k]]), f[k] * q[k])
        s = new.sum(1); k = np.flatnonzero(s > 0)
        if not len(k): continue
        new = new[k] / np.maximum(s[k], 1)[:, None]; s = np.minimum(s[k], 1)
        # 揺れる骨の枠を先に取り、残りの枠に元の重みを入れる（重なった層で、揺れる分がずれないように）
        no = np.argsort(-new, 1, kind='stable')[:, :3]; nv = np.take_along_axis(new, no, 1); nv *= (s / nv.sum(1))[:, None]; oo = np.argsort(-old[k], 1, kind='stable')[:, :4]; ov = np.take_along_axis(old[k], oo, 1)
        ov[np.arange(4)[None] >= (4 - (nv > 0).sum(1))[:, None]] = 0; ov *= ((1 - s) / np.maximum(ov.sum(1), 1e-9))[:, None]
        ai = np.hstack((oo, no)); av = np.hstack((ov, nv)); o = np.argsort(-av, 1, kind='stable')[:, :4]; idx = np.take_along_axis(ai, o, 1); v = np.take_along_axis(av, o, 1); v /= v.sum(1, keepdims=True)
        w = np.floor(v * full).astype('int64'); w[:, 0] += full - w.sum(1); J[k] = np.where(w > 0, idx, 0); W[k] = w
    bad = 0
    for c, B, r, t in made:
        m = moved[c['name']]; bad += m == 0; print(f"{c['name']}: {m} vertices follow, {len(B)} segment(s), length {np.linalg.norm(t - r) * 1000:.0f} mm")
        if limb[c['name']]: print(f"WARNING: {c['name']} also moves {limb[c['name']]} vertices that belong to the head or arms. Make its area smaller")
        if m == 0: print(f"WARNING: {c['name']} moves nothing. Check its area (positions are in the standing pose)")
    g.save(dst); print('FAIL' if bad else 'PASS'); return int(bad > 0)

if __name__ == '__main__':
    if len(sys.argv) != 4: sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
