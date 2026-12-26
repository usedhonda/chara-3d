"""体と頭を1つの VRM にする。使い方: build.py body.json 頭の部品.pkl 出力.vrm [app.json]"""
import os, sys, json, pickle, time; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/../head', HERE + '/../lib']
import numpy as np, cv2, shape as SH, rig as R, weights as WT, bake as BK, jacket as JK, out
SM = SH.ss
def shell(g, w, q=None):
    """外の線。ほかの部品に差しこむ端の列では、線を面の内側へしまう"""
    if g.kind in ('collar', 'jcollar'): N = SH.normals(g); s = 1 if ((g.V - [0, 0, 6]) * [1, 0, 1] * N).sum() > 0 else -1; return g.V + N * w * s, g.T[:, ::-1] if s > 0 else g.T   # えりは輪が開いているので、外向きを首の軸から決める
    n, m = g.P.shape[:2]; k = {'forearm': (6, 0), 'finger': (3, 0), 'sleeve': (2, 3), 'ankle': (3, 3), 'torso': (3, 0)}.get(g.kind, (0, 0)); r = np.arange(n); f = np.minimum(SM((r - k[0] * .5) / max(k[0] * .5, .1)) if k[0] else 1., SM((n - 1 - r - k[1] * .5) / max(k[1] * .5, .1)) if k[1] else 1.) * np.ones(n); w = np.repeat(w * f - 1.2 * (1 - f), m)[:, None]
    if g.kind == 'forearm':   # 親指の付け根が重なる所は、手のひらのふちの線を細くする（絵では、ここに線がない）
        C = g.P.mean(1); d = np.r_[0, np.linalg.norm(np.diff(C, axis=0), axis=1).cumsum()]; a = (d / d[-1] - g.fa) / (1 - g.fa) * .53; e = SM(((C[:, None, 2] - g.P[..., 2]) / np.ptp(g.P[..., 2], 1)[:, None] * 2 - .35) / .4) * (SM((a - .04) / .08) * (1 - SM((a - .28) / .08)))[:, None]; w = w * (1 - .7 * e.ravel()[:, None])
    if g.kind == 'sleeve' and q and 'cap' in q:   # 縫い目より内がわでは外の線を出さない。描いた縫い目と二重になる。上を向いた所だけは肩の外の線になるので、細くして残す
        S = SM((3 - SH.seam(q, g.V[:, 0], g.V[:, 1])) / 3) * (1 - SM((g.V[:, 1] - q['joints']['UpperArm'][1] - 10) / 30)); K = SM((-SH.normals(g)[:, 1] - np.interp(np.abs(g.V[:, 0]), [114, 125], [.6, .32])) / .2) * SM((np.abs(g.V[:, 0]) - 113) / 4); w = w * (1 - .45 * S * K)[:, None]; w = w - (w + 1.5) * (S * (1 - K))[:, None]
    if getattr(g, 'hide', None) is not None: w = w - (w + 1.5) * g.hide[:, None]
    V = g.V + SH.normals(g) * w; return V, g.T[:, ::-1]
def join(L):
    n = 0; o = dict(V=[], T=[], J=[], W=[], UV=[])
    for a in L: o['V'].append(a['V']); o['T'].append(a['T'] + n); o['J'].append(a['J']); o['W'].append(a['W']); o['UV'].append(a.get('UV', np.zeros((len(a['V']), 2)))); n += len(a['V'])
    return {k: np.concatenate(v) for k, v in o.items()}
def body(q, base, H=None):
    r = R.Rig(q); gs = SH.build(q); w = WT.W(q, r); v = BK.Views(q, base); SC = dict(torso=4., collar=4., jcollar=4., bow=3., bow_back=1.5, finger=3., shoe=2.4, sole=1.5, ankle=1., leg=1.7, skirt=2.2, waistband=2.4, sleeve=2.2, cuff=2.2, forearm=2.6) | (dict(ankle=2.4, sole=2.4) if q.get('outfit') == 'jacket' else {}); ims, al = [], []
    jk = q.get('outfit') == 'jacket'; zone = np.zeros((1700, 4096), 'uint8'); co = next(p for p in gs if p.kind == 'collar'); f = SH.normals(co)[:, 2] < .3
    for t in co.T:
        if f[t].all(): cv2.fillConvexPoly(zone, np.rint((co.V[t][:, :2] + [q['cx'], 0]) * 4).astype(int), 1)
    zone = cv2.dilate(zone, BK.el(17))   # 正面から見てえりに隠れる所。胴には、絵のえりを二重に描かない
    if jk and 'front' in q['jcollar']:   # 上着のえりの下と、そのすぐ外。胴に絵のえりのふちが残ると、ななめで線が二重に見える。折り返しとの境の近くは残す
        zone[:] = 0; co = next(p for p in gs if p.kind == 'jcollar')
        for t in co.T:
            if co.V[t][:, 2].min() > -30: cv2.fillConvexPoly(zone, np.rint((co.V[t][:, :2] + [q['cx'], 0]) * 4).astype(int), 1)
        zone = cv2.dilate(zone, BK.el(15))
    st = None
    if q.get('project') and not jk:   # 見えている面へ、その向きの絵をそのまま写す（project.py）
        import project as PJ; h = q['head']; p_ = np.array(q['bow']['front'], float) - [q['cx'], 0] if 'bow' in q else None
        for g in gs:
            if g.name in ('bow', 'bow_back'): g.outline = p_
        st = PJ.Stage(gs, q, v, base, [(np.asarray(p['V'], float) * h['K'] + [h['x'], h['y'], h.get('z', 0.)], np.asarray(p['T'])) for p in H['parts'] if p['name'].startswith('hair') or p['name'] in ('face', 'skin', 'head')] if H else [])
    for g in gs:
        if st and g.kind in PJ.KINDS: i, a = st.bake(g)[0], None
        elif st and hasattr(g, 'outline'): i, a = st.card(g)
        else: i, a = BK.bake(g, v, q, SC.get(g.kind, 2.), None if jk and 'front' not in q['jcollar'] else zone)
        ims.append(np.dstack([i, np.full(i.shape[:2], 255.) if a is None else a]))
    if 'cap' in q: BK.armband(gs, ims, q)
    ks = [[i for i, g in enumerate(gs) if bool(g.two) == b] for b in (False, True)]; at, Rc = [None, None], [None] * len(gs)   # 透けない部品と、板の部品で、絵を分けて詰める
    for b, K in enumerate(ks):
        at[b], rc = BK.pack([ims[i] for i in K])
        for i, x in zip(K, rc): Rc[i] = x
    solid, card, S = [], [], {'line': [], 'line_dark': []}
    for g, rc in zip(gs, Rc):
        g.J, g.W = WT.top4(w.of(g, gs)); s, u, t = BK.uv(g, rc, at[int(bool(g.two))].shape); a = dict(V=g.V[s], T=t, J=g.J[s], W=g.W[s], UV=u); (card if g.two else solid).append(a)
        if g.kind not in ('bow', 'bow_back', 'ankle') and (st or g.kind != 'skirt'): V, T = shell(g, ({'finger': .8, 'collar': .9} | q.get('line_w', {})).get(g.kind, q.get('line_w', {}).get('all', 1.25)), q); T = T[~((JK.inside(q, g.V[:, 0], g.V[:, 1], 6) > 0) & (g.V[:, 2] < 0))[T].any(1)] if jk and g.kind == 'torso' else T; k = g.kind in ('leg', 'shoe', 'sole', 'waistband', 'skirt'); S['line_dark' if k else 'line'].append(dict(V=V, T=T, J=g.J, W=g.W))
    P = [dict(name='body_main', tex=at[0][..., :3].copy(), **join(solid)), dict(name='body_cloth', tex=at[1], two=True, cut=True, **join(card))]
    for k, L in S.items(): a = join(L); a.pop('UV'); P.append(dict(name=k + '_body', color=q['colors'][k], **a))
    return r, P, gs, w, at
def head(q, r, w, H):
    """頭の部品を、体と同じ座標・骨へ。髪のゆれる骨と、目の骨を足す"""
    h = q['head']; K, off = h['K'], np.array([h['x'], h['y'], h.get('z', 0.)]); g = lambda V: np.asarray(V, float) * K + off; O = H['parts']; hd = r.ix['head']; hair = next(p for p in O if p['name'] == 'hair_out'); V, th = hair['V'], hair['th']; r.freeze(); tip = V[:, 1].max(); top = V[:, 1].min(); y0 = top + .52 * (tip - top); sp = []; L = []
    def at(t, y): k = np.flatnonzero(np.abs((th - t + 180) % 360 - 180) < 2.); o = k[np.argsort(V[k, 1])]; return np.array([np.interp(y, V[o, 1], V[o, i]) for i in range(3)])
    side = [-62, -95, -130, -165, 165, 130, 95, 62]; bang = [-34, -6, 24]; yb = H['u'] * 0 + top + .36 * (tip - top); y1b = top + .56 * (tip - top)
    for i, t in enumerate(side + bang):
        b = i >= len(side); ys = np.linspace(yb if b else y0, y1b if b else tip - 6, 3); nm = [f'hair{i}_{j}' for j in range(3)]
        for j, y in enumerate(ys): r.add(nm[j], 'head' if j == 0 else nm[j - 1], r.at('head', g(at(t, y))))
        L.append((t, ys, nm, b)); s_ = q.get('hair', {}); sp.append(dict(name=f'hair{i}', joints=nm, stiffness=s_.get('front', 4.) if b else s_.get('side', 1.5), gravity=.15 if b else s_.get('side_gravity', 1.1), drag=.45, radius=.012, groups=['body']))
    r.freeze(); nb = len(r.nodes)
    def hw(V, th):
        n = len(V); M = np.zeros((n, nb)); th = np.broadcast_to(np.asarray(th, float), n); fb = np.where(np.abs(th) >= 48, 1., SM((V[:, 1] - y1b) / (.07 * (tip - top)))); 
        for front in (0, 1):
            C = sorted([c for c in L if c[3] == bool(front)], key=lambda c: c[0]); ts = np.array([c[0] for c in C], float); fw = 1 - fb if front else fb; ix = np.flatnonzero(fw > 0); t = th[ix]
            if front: i = np.clip(np.searchsorted(ts, t) - 1, 0, len(ts) - 2); f = np.clip((t - ts[i]) / (ts[i + 1] - ts[i]), 0, 1); i2 = i + 1
            else: ext = np.r_[ts[-1] - 360, ts, ts[0] + 360]; i0 = np.clip(np.searchsorted(ext, t) - 1, 0, len(ext) - 2); f = np.clip((t - ext[i0]) / (ext[i0 + 1] - ext[i0]), 0, 1); m = len(ts); i, i2 = (i0 - 1) % m, i0 % m; f = np.where((ext[i0 + 1] - ext[i0]) > 100, np.round(f), f)
            for a, k in ((i, (1 - f) * fw[ix]), (i2, f * fw[ix])):
                for c in range(len(C)):
                    s = a == c; ys, nm = C[c][1], C[c][2]; y = V[ix[s], 1]; z = np.clip((y - ys[0]) / (ys[1] - ys[0]), 0, 1.999); j = np.minimum(z.astype(int), 1); u = np.clip((z - j) * 2, 0, 1); k0 = SM((y - ys[0] + 30) / 80.); rows = ix[s]; ww = k[s]; prev = np.array([hd] + [r.ix[x] for x in nm]); M[rows, hd] += ww * (1 - k0); np.add.at(M, (rows, prev[j]), ww * k0 * (1 - u)); np.add.at(M, (rows, prev[j + 1]), ww * k0 * u)
        return WT.top4(M)
    for e, sd in (('L', 'leftEye'), ('R', 'rightEye')):   # 瞳は平らな板なので、目の骨の回転をうすめて、ずっと奥の中心から回す（面の上をすべる）
        X = next(p for p in O if p['name'] == 'iris' + e)['V']; c = X.mean(0); n = np.linalg.svd(X - c)[2][2]; n = n * np.sign(n[2]); r.add(sd, 'head', r.at('head', g(c + n * 35))); r.add('eyeSlide' + e, 'head', r.at('head', g(c + n * 1000)), dict(type='rotation', source=sd, weight=.095))
    r.freeze(); P = []; morphs = {}
    for p in O:
        p = dict(p); n = len(p['V']); V0 = p['V']; p['V'] = g(V0); neck = p.pop('neck', False); th = p.pop('th', None); bone = p.pop('bone', None)
        if neck: D = w.neck(p['V']); D = np.pad(D, ((0, 0), (0, len(r.nodes) - D.shape[1]))); p['J'], p['W'] = WT.top4(D)
        elif th is not None: p['J'], p['W'] = hw(V0, th)
        else: J = np.zeros((n, 4), int); J[:, 0] = r.ix['eyeSlide' + bone[-1]] if bone else hd; Wt = np.zeros((n, 4)); Wt[:, 0] = 1; p['J'], p['W'] = J, Wt
        if p['name'] == 'hair_in' or p['name'].startswith('hair_rear'): pass
        p['morph'] = {k: d * K for k, d in p.get('morph', {}).items() if np.abs(d).max() > .02}
        if not p['morph']: p.pop('morph')
        P.append(p)
    ex = {}; pr = set(out.PRESETS)
    for n in sorted({k for p in P for k in p.get('morph', {})}):
        if not n.startswith('Fcl_'): ex[n] = dict(morphs={(p['name'], n): 1. for p in P if n in p.get('morph', {})}, preset=n in pr)
    if 'joy' in ex: ex['joy'].update(blink='block', look='block')
    for n in ('blinkLeft', 'blinkRight'):
        if n in ex: ex[n]['mouth'] = 'blend'
    N = lambda b: r.SK[b] if False else np.asarray(r.nodes[r.ix[b]]['pos']); u = N('neck'); col = [dict(group='body', node='neck', a=u.tolist(), b=N('head').tolist(), r=.040), dict(group='body', node='upperChest', a=(N('leftUpperArm') * .8 + u * .2 + [0, -.012, 0]).tolist(), b=(N('rightUpperArm') * .8 + u * .2 + [0, -.012, 0]).tolist(), r=.045)]; return P, ex, sp, col
def stand(r, hand=None):
    """見る道具の立ち姿（絵と同じ姿勢）。hand = [前腕のひねり, 手のひねり, 手首の横の曲げ, 指の曲がりの倍率]: 絵が手の甲や手のひらを正面に向けている時に合わせる（body.json の stand_hand。始めは [36, 22, -11, .6] で手の甲が正面）"""
    c = {b: [round(float(v), 3) for v in R.Rot.from_quat(q).as_euler('ZYX', degrees=True)[::-1]] for b, q in r.draw.items() if abs(q[3]) < 1 - 1e-9}; c['_hips'] = round(float(r.hips0[1] - r.TS['hips'][1]), 5)
    if hand:
        for sd, g in (('left', 1), ('right', -1)):
            for k, i, v in ((sd + 'LowerArm', 0, hand[0]), (sd + 'Hand', 0, hand[1]), (sd + 'Hand', 1, g * hand[2])): c.setdefault(k, [0., 0., 0.])[i] = round(c.get(k, [0., 0., 0.])[i] + v, 3)
            for k in [k for k in c if k.startswith(sd) and k[len(sd):].startswith(('Index', 'Middle', 'Ring', 'Little'))]: c[k] = [round(v * hand[3], 3) for v in c[k]]
    return c
if __name__ == '__main__':
    t = time.time(); f, hp, o = sys.argv[1:4]; q = json.load(open(f)); base = os.path.dirname(os.path.abspath(f)); app = json.load(open(sys.argv[4])) if len(sys.argv) > 4 else {}; Hh = pickle.load(open(hp, 'rb')); r, P, gs, w, at = body(q, base, Hh); Q, ex, sp, col = head(q, r, w, Hh); P += Q; cv2.imwrite(os.path.splitext(o)[0] + '-atlas.jpg', np.vstack([x[..., :3] for x in at])); out.save(o, r, P, springs=sp, colliders=col, expressions=ex, meta=app.get('meta')); json.dump(dict(title=app.get('title', 'chara-3d'), S=r.S, GROUND=q['ground'], CX=q['cx'], BG='#fef8ec', outlineMeshes='^line_|_line$', stand=stand(r, q.get('stand_hand'))), open(os.path.join(os.path.dirname(os.path.abspath(o)), 'config.json'), 'w'), ensure_ascii=False, indent=1); pickle.dump(dict(rig=r, parts=P), open(os.path.splitext(o)[0] + '.pkl', 'wb')); print('Exported', o, round(os.path.getsize(o) / 1e6, 1), 'MB', sum(len(p['V']) for p in P), 'points', len(r.nodes), 'bones', [x.shape for x in at], round(time.time() - t, 1), 's')
