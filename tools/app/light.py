"""アプリ用の軽い版を作る: light.py もとの.vrm 出力.vrm [面の上限 150000] [絵の一辺の上限 1024]
顔・目・口・表情で動く所には触らない。体・服・髪・線の面だけを減らし、大きな絵は切り分ける。最後に、アプリの条件を数えて ○× で出す
比べる: light.py compare もとの絵.jpg 軽い絵.jpg"""
import sys, os, json, struct, copy, subprocess, tempfile, cv2, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); KEEP = 1000; TILES = 6
CT = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}; NC = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4, MAT4=16)
NEED = 'happy blink blinkLeft blinkRight aa ih ou ee oh'.split()

def load(fn):
    b = open(fn, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; return json.loads(b[20:20 + n]), b[28 + n:]
def reader(g, B):
    raw = lambda v: B[g['bufferViews'][v].get('byteOffset', 0):][:g['bufferViews'][v]['byteLength']]
    def acc(i):
        a = g['accessors'][i]; c = NC[a['type']]; n = a['count']
        if 'bufferView' in a: x = np.frombuffer(raw(a['bufferView'])[a.get('byteOffset', 0):], CT[a['componentType']], n * c).reshape(n, c).copy()
        else: x = np.zeros((n, c), CT[a['componentType']])
        if 'sparse' in a:
            s = a['sparse']; k = np.frombuffer(raw(s['indices']['bufferView'])[s['indices'].get('byteOffset', 0):], CT[s['indices']['componentType']], s['count'])
            x[k] = np.frombuffer(raw(s['values']['bufferView'])[s['values'].get('byteOffset', 0):], x.dtype, s['count'] * c).reshape(-1, c)
        return x
    return raw, acc
def count(g, B):
    raw, _ = reader(g, B); t = sum(g['accessors'][p['indices']]['count'] // 3 for m in g['meshes'] for p in m['primitives']); s = [cv2.imdecode(np.frombuffer(raw(i['bufferView']), 'u1'), -1).shape for i in g['images']]
    v = g['extensions']['VRMC_vrm']; hb = v['humanoid']['humanBones']; ex = v.get('expressions', {}).get('preset', {})
    return dict(tris=t, tex=max(max(x[:2]) for x in s), prims=sum(len(m['primitives']) for m in g['meshes']), eyes=all(k in hb for k in ('leftEye', 'rightEye')), look=v.get('lookAt', {}).get('type'), miss=[k for k in NEED if k not in ex], bones=len(g['skins'][0]['joints']))

def simplify(P, want):
    with tempfile.TemporaryDirectory() as d:
        for i, p in enumerate(P):
            p['T'].astype('<u4').tofile(f'{d}/{i}.tri'); p['a']['POSITION'].astype('<f4').tofile(f'{d}/{i}.pos'); n = len(p['a']['POSITION'])
            np.hstack((p['a']['NORMAL'], p['a'].get('TEXCOORD_0', np.zeros((n, 2))))).astype('<f4').tofile(f'{d}/{i}.att')
        json.dump(dict(parts=[dict(id=i) for i in range(len(P))], weights=[.004] * 3 + [.3] * 2, want=want), open(d + '/in.json', 'w'))
        r = subprocess.run(['node', os.path.join(H, '../view/simplify.mjs'), d], capture_output=True, text=True); assert r.returncode == 0, r.stderr
        for i, p in enumerate(P): p['T'] = np.fromfile(f'{d}/{i}.out', '<u4').reshape(-1, 3)
        return json.loads(r.stdout)

def tiles(lo, hi, M):
    """三角形ごとの枠（画素）を、M 四方の窓に分ける。1つの三角形は、必ず1つの窓に丸ごと入る"""
    if (hi - lo).max() > M: return None
    who = np.full(len(lo), -1); W = []
    while (who < 0).any():
        r = who < 0; y = lo[r, 1].min(); q = r & (hi[:, 1] <= y + M); x = lo[q, 0].min(); q &= hi[:, 0] <= x + M; who[q] = len(W); W.append((lo[q].min(0), hi[q].max(0)))
        if len(W) > TILES: return None
    return who, W

def main(src, dst, maxt=150000, maxp=1024):
    g, B = load(src); raw, acc = reader(g, B); P = []
    for mi, m in enumerate(g['meshes']):
        for p in m['primitives']:
            P.append(dict(mi=mi, mat=p['material'], T=acc(p['indices']).reshape(-1, 3).astype('int64'), a={k: acc(i) for k, i in p['attributes'].items()}, m=[{k: acc(i) for k, i in t.items()} for t in p.get('targets', [])]))
    face = lambda p: bool(p['m']) or len(p['T']) < KEEP; cut = [p for p in P if not face(p)]; keep = sum(len(p['T']) for p in P if face(p))
    if keep + sum(len(p['T']) for p in cut) > maxt: r = simplify(cut, maxt - keep); print(f"Simplified mesh: maximum shape error {r['error_mm']} mm")
    ibm = [acc(s['inverseBindMatrices']) for s in g['skins']]
    # 絵
    img = [cv2.imdecode(np.frombuffer(raw(i['bufferView']), 'u1'), -1) for i in g['images']]; new = []; tex = []; mats = g['materials']
    def fit(im):
        s = maxp / max(im.shape[:2]); return im if s >= 1 else cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    texof = lambda p: mats[p['mat']]['pbrMetallicRoughness'].get('baseColorTexture', mats[p['mat']].get('emissiveTexture', {})).get('index')
    def swap(o, t):
        if isinstance(o, dict): return {k: ({**v, 'index': t} if k.endswith('Texture') and k not in GLOW and isinstance(v, dict) else swap(v, t)) for k, v in o.items()}
        return [swap(x, t) for x in o] if isinstance(o, list) else o
    Q = []; nm = []; GLOW = ('matcapTexture', 'rimMultiplyTexture'); win, own = {}, {}
    def glow(mt, t):
        # 髪のふちの光の絵は、髪の絵とは別に持つ。強弱の絵は、髪の絵と同じ切り分け方で小さくする
        x = mt.get('extensions', {}).get('VRMC_materials_mtoon', {})
        for k in GLOW:
            if k not in x: continue
            i = g['textures'][x[k]['index']]['source']; w_ = win.get(t) if k == GLOW[1] else None; key = (i, t if w_ else -1)
            if key not in own:
                im = img[i]
                if w_: wh, a, b = w_; f = lambda v: np.rint(v * .5).astype(int); z = cv2.resize(im, tuple(int(v) for v in f(wh)), interpolation=cv2.INTER_AREA); a, b = f(a), np.maximum(f(b), f(a) + 1); im = z[a[1]:b[1], a[0]:b[0]]
                own[key] = len(new); new.append(im if w_ else fit(im))
            x[k] = {**x[k], 'index': own[key]}
    def add(p, T, t, uv=None, k=0):
        mt = copy.deepcopy(mats[p['mat']]); mt = swap(mt, t) if t is not None else mt; glow(mt, t)
        if k: mt['name'] += f'_{k + 1}'
        nm.append(mt); u, T = np.unique(T, return_inverse=True); a = {n: x[u] for n, x in p['a'].items()}
        if uv is not None: a['TEXCOORD_0'] = uv[u].astype('<f4')
        Q.append(dict(mi=p['mi'], mat=len(nm) - 1, T=T.reshape(-1, 3), a=a, m=[{n: x[u] for n, x in d.items()} for d in p['m']]))
    for t in sorted({texof(p) for p in P} - {None}):
        im = img[g['textures'][t]['source']]; h, w = im.shape[:2]; U = [p for p in P if texof(p) == t]
        if max(h, w) <= maxp:
            new.append(im); t0 = len(new) - 1; [add(p, p['T'], t0) for p in U]; continue
        for s in (1, .85, .7, .6, .5, .42, .35, .3, .25, 0):
            if s == 0: break
            wh = np.array([round(w * s), round(h * s)]); B_ = [p['a']['TEXCOORD_0'][p['T']] * wh for p in U]
            lo = np.concatenate([np.floor(x.min(1)) for x in B_]).clip(0, wh) - 3; hi = np.concatenate([np.ceil(x.max(1)) for x in B_]).clip(0, wh) + 3
            r = tiles(lo.clip(0), np.minimum(hi, wh), maxp)
            if r: break
        if s == 0: new.append(fit(im)); t0 = len(new) - 1; [add(p, p['T'], t0) for p in U]; continue
        who, W = r; sm = cv2.resize(im, tuple(int(v) for v in wh), interpolation=cv2.INTER_AREA) if s < 1 else im; base = len(new); o = 0
        for a, b in W: a, b = a.astype(int), b.astype(int); win[len(new)] = (wh, a, b); new.append(sm[a[1]:b[1], a[0]:b[0]])
        print(f'Texture {w}×{h} resized by {s}× and split into {len(W)} tiles')
        for p in U:
            q = who[o:o + len(p['T'])]; o += len(p['T'])
            for n, k in enumerate(np.unique(q)): a, b = W[k]; add(p, p['T'][q == k], base + int(k), (p['a']['TEXCOORD_0'] * wh - a) / (b - a), n)
    [add(p, p['T'], None) for p in P if texof(p) is None]
    vm = g['extensions']['VRMC_vrm']['meta']; th = vm.get('thumbnailImage'); smp = g['textures'][0].get('sampler', 0) if g.get('textures') else 0
    g['textures'] = [dict(source=i, sampler=smp) for i in range(len(new))]
    if th is not None: new.append(fit(img[th])); vm['thumbnailImage'] = len(new) - 1
    # Exported
    blob = bytearray(); g.update(materials=nm, bufferViews=[], accessors=[], images=[])
    def view(b, tg=None):
        while len(blob) % 4: blob.append(0)
        g['bufferViews'].append(dict(buffer=0, byteOffset=len(blob), byteLength=len(b), **({'target': tg} if tg else {}))); blob.extend(b); return len(g['bufferViews']) - 1
    CO = {'u1': 5121, 'u2': 5123, 'u4': 5125, 'f4': 5126}; TY = {1: 'SCALAR', 2: 'VEC2', 3: 'VEC3', 4: 'VEC4', 16: 'MAT4'}
    def put(x, tg=None, mm=False, **k):
        a = dict(bufferView=view(x.tobytes(), tg), componentType=CO[x.dtype.str[1:]], count=len(x), type=TY[x.shape[1]], **k)
        if mm: a.update(min=x.min(0).tolist(), max=x.max(0).tolist())
        g['accessors'].append(a); return len(g['accessors']) - 1
    def sparse(x):
        k = np.flatnonzero(np.abs(x).max(1) > 1e-6); a = dict(componentType=5126, count=len(x), type='VEC3', min=np.minimum(x.min(0), 0).tolist(), max=np.maximum(x.max(0), 0).tolist())
        if len(k): a['sparse'] = dict(count=len(k), indices=dict(bufferView=view(k.astype('<u4').tobytes()), componentType=5125), values=dict(bufferView=view(x[k].tobytes())))
        g['accessors'].append(a); return len(g['accessors']) - 1
    for im in new:
        jpg = im.ndim == 3 and im.shape[2] == 3 and im.size > 200000; ok, b = cv2.imencode('.jpg', im, [1, 94, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]) if jpg else cv2.imencode('.png', im); assert ok
        g['images'].append(dict(bufferView=view(b.tobytes()), mimeType='image/jpeg' if jpg else 'image/png'))
    for s, x in zip(g['skins'], ibm): s['inverseBindMatrices'] = put(x)
    for m in g['meshes']: m['primitives'] = []
    for p in sorted(Q, key=lambda p: p['mat']):
        at = {k: put(x, 34962, k == 'POSITION', **(dict(normalized=True) if k == 'WEIGHTS_0' and x.dtype.kind == 'u' else {})) for k, x in p['a'].items()}; ty = '<u2' if len(p['a']['POSITION']) < 65535 else '<u4'
        q = dict(attributes=at, indices=put(p['T'].astype(ty).reshape(-1, 1), 34963), material=p['mat'])
        if p['m']: q['targets'] = [{k: sparse(x) for k, x in d.items()} for d in p['m']]
        g['meshes'][p['mi']]['primitives'].append(q)
    while len(blob) % 4: blob.append(0)
    g['buffers'] = [dict(byteLength=len(blob))]; j = json.dumps(g, ensure_ascii=False, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    with open(dst, 'wb') as f: f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(blob)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(blob), 0x004E4942) + blob)
    a, b = count(*load(src)), count(*load(dst)); mb = lambda f: os.path.getsize(f) / 1e6; bad = 0
    print(f"Triangles {a['tris']:,} → {b['tris']:,}, file {mb(src):.1f} MB → {mb(dst):.1f} MB, draw primitives {a['prims']} → {b['prims']}, bones {b['bones']}")
    for n, ok, v in ((f'at most {maxt:,} triangles', b['tris'] <= maxt, f"{b['tris']:,}"), (f'texture side at most {maxp} px', b['tex'] <= maxp, b['tex']), ('eye bones support gaze tracking', b['eyes'] and b['look'] == 'bone', b['look']), ('required expressions are present', not b['miss'], 'Missing: ' + '、'.join(b['miss']) if b['miss'] else 'present')):
        bad += not ok; print('○' if ok else '×', n, f'（{v}）')
    print('FAIL' if bad else 'PASS'); return bad

def compare(a, b):
    """同じ撮り方の2枚の絵。ふちの1画素のずれは数えない"""
    A, B = cv2.imread(a), cv2.imread(b); assert A is not None and B is not None and A.shape == B.shape, 'Image dimensions differ'; k = np.ones((3, 3), 'u1')
    d = np.maximum(np.maximum(A.astype(int) - cv2.dilate(B, k), cv2.erode(B, k).astype(int) - A), 0).max(2); m = float(np.abs(A.astype(int) - B).mean()); p = float((d > 24).mean() * 100); y, x = np.unravel_index(cv2.blur((d > 24).astype('f4'), (15, 15)).argmax(), d.shape)
    ok = m < 1.5 and p < .15; print(f'{os.path.basename(b)}: mean color difference {m:.2f}/255, noticeable difference in {p:.3f}% of pixels (worst region x{x} y{y})', 'PASS' if ok else 'FAIL'); return not ok

if __name__ == '__main__':
    v = sys.argv[1:]
    if len(v) < 2: sys.exit(__doc__)
    sys.exit(compare(*v[1:3]) if v[0] == 'compare' else main(v[0], v[1], *map(int, v[2:4])))
