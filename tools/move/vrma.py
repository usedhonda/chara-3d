"""動きを、標準の形式（VRM アニメーション .vrma）へ書き出す: vrma.py キャラ.vrm 動き.clip.json か フォルダー 出力フォルダー
.vrma は、VRM 1.0 を読めるゲームやアプリが、どの VRM にも当てられる形式。入るのは体・指・表情だけで、持っている道具・お湯・カメラは入らない"""
import sys, os, json, glob, struct, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from skel import Skel, PAR, ORDER
PRESET = 'happy angry sad relaxed surprised aa ih ou ee oh blink blinkLeft blinkRight neutral'.split()
def write(sk, c, dst):
    n, B, buf, view, acc = c['frames'], [b for b in ORDER if b in sk.bones], b'', [], []
    def put(a, kind, **k):
        nonlocal buf
        a = np.asarray(a, '<f4'); view.append(dict(buffer=0, byteOffset=len(buf), byteLength=a.nbytes)); buf += a.tobytes(); acc.append(dict(bufferView=len(view) - 1, componentType=5126, count=len(a), type=kind, **k)); return len(acc) - 1
    def up(b):
        p = PAR.get(b)
        while p and p not in B: p = PAR.get(p)
        return p
    N = [dict(name=b, translation=[float(v) for v in (sk.T[b] - sk.T[up(b)] if up(b) else sk.T[b])]) for b in B]
    for i, b in enumerate(B):
        if up(b): N[B.index(up(b))].setdefault('children', []).append(i)
    root = [0]; time = put(np.arange(n) / c['fps'], 'SCALAR', min=[0.], max=[(n - 1) / c['fps']]); S, C = [], []
    def track(node, path, a, kind): S.append(dict(input=time, output=put(a, kind), interpolation='LINEAR')); C.append(dict(sampler=len(S) - 1, target=dict(node=node, path=path)))
    track(0, 'translation', np.array(c['hipsPos'], float) * sk.T['hips'][1] / c['restHips'][1], 'VEC3')
    for b, q in c['bones'].items():
        if b in B: q = np.array(q, float); q = np.vstack([q, np.repeat(q[-1:], n - len(q), 0)])[:n]; track(B.index(b), 'rotation', q / np.linalg.norm(q, axis=1, keepdims=True), 'VEC4')
    ex = dict(preset={}, custom={})
    for f, v in (c.get('face') or {}).items():
        v = np.array(v, float); v = np.r_[v, np.repeat(v[-1:], max(n - len(v), 0))][:n]; N.append(dict(name=f)); root.append(len(N) - 1); track(len(N) - 1, 'translation', np.stack([v, 0 * v, 0 * v], 1), 'VEC3'); ex['preset' if f in PRESET else 'custom'][f] = dict(node=len(N) - 1)
    g = dict(asset=dict(version='2.0', generator='chara-3d'), extensionsUsed=['VRMC_vrm_animation'], extensions=dict(VRMC_vrm_animation=dict(specVersion='1.0', humanoid=dict(humanBones={b: dict(node=i) for i, b in enumerate(B)}), expressions={k: v for k, v in ex.items() if v})), scene=0, scenes=[dict(nodes=root)], nodes=N, animations=[dict(name=c['name'], samplers=S, channels=C)], accessors=acc, bufferViews=view, buffers=[dict(byteLength=len(buf))])
    j = json.dumps(g, ensure_ascii=False, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    open(dst, 'wb').write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(buf)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(buf), b'BIN\0') + buf)
def main(vrm, src, out):
    sk = Skel(vrm); os.makedirs(out, exist_ok=True); F = sorted(glob.glob(src + '/*.clip.json')) if os.path.isdir(src) else [src]
    for f in F: write(sk, json.load(open(f)), f'{out}/{os.path.basename(f).replace(".clip.json", "")}.vrma')
    print('Wrote', len(F), 'files', out)
if __name__ == '__main__': main(*sys.argv[1:4])
