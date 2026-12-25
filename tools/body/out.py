# VRM 1.0 のExported。使い方は build.py を見る
# 形の頂点は立ち姿（rig.draw）のまま書き、節の最初の姿勢は T-pose（回転0）。inverseBindMatrices は rig.D の逆行列なので、立ち姿にすると元の形と一致する
import os, json, struct, cv2, numpy as np

_F = 'Metacarpal Proximal Distal'.split()
HUMAN = ['hips', 'spine', 'chest', 'upperChest', 'neck', 'head', 'leftEye', 'rightEye', 'jaw']
for _s in ('left', 'right'):
    HUMAN += [_s + b for b in ('UpperLeg', 'LowerLeg', 'Foot', 'Toes', 'Shoulder', 'UpperArm', 'LowerArm', 'Hand')]
    HUMAN += [_s + 'Thumb' + k for k in _F] + [_s + f + k for f in ('Index', 'Middle', 'Ring', 'Little') for k in ('Proximal', 'Intermediate', 'Distal')]
PRESETS = 'happy angry sad relaxed surprised aa ih ou ee oh blink blinkLeft blinkRight lookUp lookDown lookLeft lookRight neutral'.split()
META = dict(name='Character', authors=['unknown'], licenseUrl='https://vrm.dev/licenses/1.0/', avatarPermission='onlyAuthor', commercialUsage='personalNonProfit', allowRedistribution=False, modification='prohibited')

def _linear(bgr):
    c = np.array(bgr[:3][::-1], float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4).round(6).tolist()

def _normals(V, T):
    f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); n = np.zeros_like(V)
    for k in range(3): np.add.at(n, T[:, k], f)
    l = np.linalg.norm(n, axis=1, keepdims=True); n = np.where(l > 1e-12, n / np.maximum(l, 1e-12), [0, 0, 1.]); return n

def _weights(J, W):
    """同じ骨の重複をまとめ、uint16 で合計ちょうど 65535 にする。重み 0 の骨番号は 0"""
    J = np.array(J, 'int64'); W = np.array(W, float)
    for a in range(4):
        for b in range(a + 1, 4):
            d = J[:, a] == J[:, b]; W[d, a] += W[d, b]; W[d, b] = 0
    assert (W >= 0).all() and (W.sum(1) > 0).all(), 'Some vertices have negative weights or weights that sum to zero'
    w = np.rint(W / W.sum(1, keepdims=True) * 65535).astype('int64'); w[np.arange(len(w)), w.argmax(1)] += 65535 - w.sum(1); J[w == 0] = 0
    return J.astype('uint8'), w.astype('uint16')

def _look(rig, ix):
    """視線。目の骨があれば骨で動かす（横30度を見ると目の骨は14度、縦20度で8度）"""
    if 'leftEye' not in ix: return dict(type='expression')
    p = lambda b: np.asarray(rig.nodes[ix[b]]['pos'], float); o = (p('leftEye') + p('rightEye')) / 2 - p('head'); h, v = dict(inputMaxValue=30., outputScale=14.), dict(inputMaxValue=20., outputScale=8.)
    return dict(type='bone', offsetFromHeadBone=o.round(5).tolist(), rangeMapHorizontalInner=h, rangeMapHorizontalOuter=h, rangeMapVerticalDown=v, rangeMapVerticalUp=v)

def save(path, rig, parts, springs=(), colliders=(), expressions=None, look=None, meta=None, thumb=None):
    nn = len(rig.nodes); ix = rig.ix; S, m = rig.S, rig.m
    assert rig.frozen and len(rig.D[1]) == nn, 'Call rig.freeze() after adding all bones'
    assert nn <= 256, f'Found {nn} bones (limit 256)'
    assert [a['name'] for a in rig.nodes if not a['parent']] == ['hips'], 'Only hips may be a root node'
    names = [p['name'] for p in parts]; assert len(set(names)) == len(names) and not set(names) & set(ix), 'Part name conflicts with another part or bone'
    js = dict(asset=dict(version='2.0', generator='chara-3d'), scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], skins=[], materials=[],
              textures=[], images=[], samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)], accessors=[], bufferViews=[], buffers=[{}])
    blob = bytearray(); used = {'VRMC_vrm'}

    def view(b, target=None):
        while len(blob) % 4: blob.append(0)
        js['bufferViews'].append(dict(buffer=0, byteOffset=len(blob), byteLength=len(b), **({'target': target} if target else {}))); blob.extend(b)
        return len(js['bufferViews']) - 1
    def acc(a, comp, typ, target=None, mm=False, **k):
        x = dict(bufferView=view(a.tobytes(), target), componentType=comp, count=len(a), type=typ, **k)
        if mm: x.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        js['accessors'].append(x); return len(js['accessors']) - 1
    def sparse(D):  # 動く頂点だけ
        D = D.astype('float32'); D[np.abs(D).max(1) <= 1e-6] = 0; k = np.flatnonzero(np.abs(D).max(1))
        a = dict(componentType=5126, count=len(D), type='VEC3', min=D.min(0).tolist(), max=D.max(0).tolist())
        if len(k): a['sparse'] = dict(count=len(k), indices=dict(bufferView=view(k.astype('uint32').tobytes()), componentType=5125), values=dict(bufferView=view(D[k].tobytes())))
        js['accessors'].append(a); return len(js['accessors']) - 1
    def image(im):
        jpg = im.ndim == 3 and im.shape[2] == 3 and im.size > 200000   # 透けない大きな絵は JPEG（重さが数分の1）
        ok, b = cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 94, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]) if jpg else cv2.imencode('.png', im, [cv2.IMWRITE_PNG_COMPRESSION, 4]); assert ok
        js['images'].append(dict(bufferView=view(b.tobytes()), mimeType='image/jpeg' if jpg else 'image/png')); return len(js['images']) - 1
    seen = {}
    def texture(im):
        if id(im) not in seen: js['textures'].append(dict(source=image(im), sampler=0)); seen[id(im)] = len(js['textures']) - 1
        return seen[id(im)]

    # 節: T-poseの位置だけ（回転なし）
    for a in rig.nodes:
        t = a['pos'] - rig.nodes[ix[a['parent']]]['pos'] if a['parent'] else a['pos']
        js['nodes'].append(dict(name=a['name'], translation=np.asarray(t, float).tolist()))
    for i, a in enumerate(rig.nodes):
        if a['parent']: js['nodes'][ix[a['parent']]].setdefault('children', []).append(i)
        else: js['scenes'][0]['nodes'].append(i)
        c = a['con']
        if c:
            k = c['type']; b = dict(source=ix[c['source']], weight=float(c['weight']))
            if k == 'aim': b['aimAxis'] = c['aimAxis']
            if k == 'roll': b['rollAxis'] = c['rollAxis']
            js['nodes'][i]['extensions'] = {'VRMC_node_constraint': dict(specVersion='1.0', constraint={k: b})}; used.add('VRMC_node_constraint')
    D, d = rig.D; ibm = np.tile(np.eye(4), (nn, 1, 1)); ibm[:, :3, :3] = D.transpose(0, 2, 1); ibm[:, :3, 3] = -np.einsum('nji,nj->ni', D, d)
    js['skins'].append(dict(joints=list(range(nn)), skeleton=ix['hips'], inverseBindMatrices=acc(ibm.transpose(0, 2, 1).astype('float32').reshape(-1, 16), 5126, 'MAT4')))

    # 部品
    levels = sorted({p.get('order') or 0 for p in parts if p.get('blend')})
    ordered = any(p.get('blend') and p.get('order') is not None for p in parts)
    assert not ordered or len(levels) <= 10, 'Transparent parts support at most 10 order levels'
    meshnode, morphs = {}, {}
    for p in parts:
        V = m(p['V']).astype('float32'); T = np.asarray(p['T'], 'int64')
        J, W = _weights(p['J'], p['W']); assert len(V) == len(J) == len(W) and J.max() < nn and T.max() < len(V), p['name'] + ': vertex, bone, and triangle counts are inconsistent'
        at = dict(POSITION=acc(V, 5126, 'VEC3', 34962, True), NORMAL=acc((np.asarray(p['N'], float) * [1, -1, -1] if p.get('N') is not None else _normals(V.astype(float), T)).astype('float32'), 5126, 'VEC3', 34962),
                  JOINTS_0=acc(J, 5121, 'VEC4', 34962), WEIGHTS_0=acc(W, 5123, 'VEC4', 34962, normalized=True))
        tex = None
        if p.get('tex') is not None: at['TEXCOORD_0'] = acc(np.asarray(p['UV'], 'float32'), 5126, 'VEC2', 34962); tex = texture(p['tex'])
        base = [1., 1., 1., 1.] if tex is not None else [*_linear(p['color']), 1.]
        mat = dict(name=p['name'], doubleSided=bool(p.get('two')), pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=1, baseColorFactor=base))
        if tex is not None: mat['pbrMetallicRoughness']['baseColorTexture'] = dict(index=tex)
        if p.get('blend'): mat['alphaMode'] = 'BLEND'
        elif p.get('cut'): mat.update(alphaMode='MASK', alphaCutoff=.5)
        glow = {}
        if p.get('matcap') is not None:   # 髪のふちの光: 見る向きで決まる光の絵（matcap）に、毛すじごとの強弱（rimtex）をかけて足す
            glow = dict(matcapFactor=[1., 1., 1.], matcapTexture=dict(index=texture(p['matcap'])), parametricRimColorFactor=[0., 0., 0.], rimLightingMixFactor=0.)
            if p.get('rimtex') is not None: glow['rimMultiplyTexture'] = dict(index=texture(p['rimtex']))
        if glow and not p.get('stage'):
            mat['pbrMetallicRoughness']['baseColorFactor'] = [0., 0., 0., 1.]; mat['emissiveFactor'] = [1., 1., 1.]; mat['emissiveTexture'] = dict(index=tex)
            mat['extensions'] = {'VRMC_materials_mtoon': dict(specVersion='1.0', shadeColorFactor=[0, 0, 0], **glow)}; used.add('VRMC_materials_mtoon')
        elif p.get('rim') and not p.get('stage'):  # ふちの光。光に左右されないよう、色は emissive に置く
            mat['pbrMetallicRoughness']['baseColorFactor'] = [0., 0., 0., 1.]; mat['emissiveFactor'] = [1., 1., 1.]; mat['emissiveTexture'] = dict(index=tex)
            mat['extensions'] = {'VRMC_materials_mtoon': dict(specVersion='1.0', shadeColorFactor=[0, 0, 0], matcapFactor=[0, 0, 0], parametricRimColorFactor=[float(v) for v in _linear(p['rim'][0])],
                                                               parametricRimFresnelPowerFactor=p['rim'][1], parametricRimLiftFactor=0., rimLightingMixFactor=0.)}; used.add('VRMC_materials_mtoon')
        elif p.get('stage'):  # stage=(光らない分, 光を受ける分): 明るい面と影の面を同じ色にするので、向きによる陰は出ない
            ea,eb=p['stage']; col=np.array(base[:3]); lit=(col*np.array(eb)).round(5).tolist(); mat['pbrMetallicRoughness']['baseColorFactor']=[*lit,1.]; mat['emissiveFactor']=(col*np.array(ea)).round(5).tolist(); mt=dict(specVersion='1.0',shadeColorFactor=lit,matcapFactor=[0,0,0],shadingToonyFactor=0.,giEqualizationFactor=1.)
            if tex is not None: mat['emissiveTexture']=dict(index=tex); mt['shadeMultiplyTexture']=dict(index=tex)
            if p.get('rim'): mt.update(parametricRimColorFactor=[float(v) for v in _linear(p['rim'][0])],parametricRimFresnelPowerFactor=p['rim'][1],parametricRimLiftFactor=0.,rimLightingMixFactor=0.)
            mt.update(glow); mat['extensions']={'VRMC_materials_mtoon':mt}; used.add('VRMC_materials_mtoon')
        elif p.get('blend') and ordered:  # MToon で描く順を指定。光に左右されないよう、色は emissive に置く
            mat['pbrMetallicRoughness']['baseColorFactor'] = [0., 0., 0., 1.]; mat['emissiveFactor'] = base[:3]
            if tex is not None: mat['emissiveTexture'] = dict(index=tex)
            mat['extensions'] = {'VRMC_materials_mtoon': dict(specVersion='1.0', transparentWithZWrite=False, renderQueueOffsetNumber=levels.index(p.get('order') or 0) - len(levels) + 1,
                                                               shadeColorFactor=[0, 0, 0], matcapFactor=[0, 0, 0])}; used.add('VRMC_materials_mtoon')
        else: mat['extensions'] = {'KHR_materials_unlit': {}}; used.add('KHR_materials_unlit')
        prim = dict(attributes=at, indices=acc(T.reshape(-1).astype('uint32'), 5125, 'SCALAR', 34963), material=len(js['materials'])); js['materials'].append(mat)
        me = dict(name=p['name'], primitives=[prim]); mo = p.get('morph') or {}
        if mo:
            prim['targets'] = [dict(POSITION=sparse(np.asarray(v, float) * [S, -S, -S])) for v in mo.values()]
            me['weights'] = [0.] * len(mo); me['extras'] = dict(targetNames=list(mo))
        js['meshes'].append(me); meshnode[p['name']] = len(js['nodes']); morphs[p['name']] = list(mo)
        js['nodes'].append(dict(name=p['name'], mesh=len(js['meshes']) - 1, skin=0)); js['scenes'][0]['nodes'].append(len(js['nodes']) - 1)

    # VRMC_vrm
    vm = {**META, **(meta or {})}
    if thumb is not None: vm['thumbnailImage'] = image(thumb)
    ex = {}
    for name, e in (expressions or {}).items():
        preset = bool(e.get('preset'))
        assert preset == (name in PRESETS), f'Expression {name}: name does not match the specified preset'
        x = dict(isBinary=bool(e.get('binary', False)), overrideBlink=e.get('blink', 'none'), overrideLookAt=e.get('look', 'none'), overrideMouth=e.get('mouth', 'none'))
        binds = [dict(node=meshnode[pn], index=morphs[pn].index(mn), weight=float(w)) for (pn, mn), w in e.get('morphs', {}).items()]
        if binds: x['morphTargetBinds'] = binds
        ex.setdefault('preset' if preset else 'custom', {})[name] = x
    js['extensions'] = {'VRMC_vrm': dict(specVersion='1.0', meta=vm, humanoid=dict(humanBones={b: dict(node=ix[b]) for b in HUMAN if b in ix}),
                                         expressions=ex, lookAt=look or _look(rig, ix))}

    # ゆれ
    if springs or colliders:
        groups, cols = {}, []
        for c in colliders:
            node = ix[c['node']]; o = rig.nodes[node]['pos']; off = (np.asarray(c['a'], float) - o).tolist()
            shape = {'sphere': dict(offset=off, radius=float(c['r']))} if c.get('b') is None else {'capsule': dict(offset=off, radius=float(c['r']), tail=(np.asarray(c['b'], float) - o).tolist())}
            groups.setdefault(c['group'], []).append(len(cols)); cols.append(dict(node=node, shape=shape))
        gnames = list(groups); sp = []
        for s in springs:
            js_names = s['joints']; assert len(js_names) >= 2, s['name'] + ': at least two joints are required'
            for a, b in zip(js_names, js_names[1:]):
                q = rig.nodes[ix[b]]['parent']
                while q and q != a: q = rig.nodes[ix[q]]['parent']
                assert q == a, f"{s['name']}: {b} is not a descendant of {a}"
            r = s['radius']; r = [r] * len(js_names) if np.isscalar(r) else list(r)
            if len(r) == len(js_names) - 1: r.append(r[-1])
            assert len(r) == len(js_names), s['name'] + ': radius count does not match'
            x = dict(name=s['name'], joints=[dict(node=ix[n], hitRadius=float(h), stiffness=float(s['stiffness']), gravityPower=float(s['gravity']), gravityDir=[0, -1, 0],
                                                  dragForce=float(s['drag'])) for n, h in zip(js_names, r)])
            if s.get('groups'): x['colliderGroups'] = [gnames.index(g) for g in s['groups']]
            sp.append(x)
        sb = dict(specVersion='1.0')
        if cols: sb.update(colliders=cols, colliderGroups=[dict(name=g, colliders=groups[g]) for g in gnames])
        if sp: sb['springs'] = sp
        js['extensions']['VRMC_springBone'] = sb; used.add('VRMC_springBone')

    js['extensionsUsed'] = sorted(used)
    for k in ('textures', 'images', 'materials', 'meshes'):
        if not js[k]: del js[k]
    if 'textures' not in js: del js['samplers']
    js['buffers'][0]['byteLength'] = len(blob)
    j = json.dumps(js, separators=(',', ':'), ensure_ascii=False).encode(); j += b' ' * (-len(j) % 4); blob += b'\0' * (-len(blob) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(blob)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(blob), 0x004E4942) + bytes(blob))
    return js
