"""選ばれた表情の絵から、まぶた・まゆ・口の線をなぞって、そのまま形にする。
使い方: express.py 頭の作業フォルダー  →  expressions.json を読み、絵を正面の絵に重ねて expressions.jpg を書き、線の置きまちがいを数で調べる。合格したら build.py をもう一度動かす
expressions.json（点は、それぞれの表情の絵の画素。L = 本人の左 = 画面の右）:
{"blinkLeft": {"image": "wink.png", "lid": {"L": [[x,y], …]}, "brow": {"L": [[x,y],[x,y]]}, "mouth": {"upper": [[x,y], …], "lower": [[x,y], …]}},
 "aa": {"image": "aa.png", "mouth": {…}}, "pain": {…}}
lid = 閉じた目の線の真ん中、brow = まゆの真ん中の線の、内がわの端と外がわの端、mouth = 開いた口の上のふちと下のふち（口の端から端まで。閉じた口は同じ線を2回）。teeth（歯の下のふち）と tongue（舌の上のふち）は、描いてあれば足す。書いた物だけが置きかわり、ほかは道具の形のまま"""
import os, sys, json, cv2, numpy as np
CX = 720.
def fit(im, art):
    """表情の絵 → 正面の絵 の位置合わせ（大きさ・向き・ずれ）。顔のまん中は表情で動くので、特徴は全体から取り、外れ値を捨てる"""
    if im.shape == art.shape and np.abs(im.astype(int) - art).max(-1).mean() < 1.: return np.float64([[1, 0, 0], [0, 1, 0]]), 0., 999
    g = [cv2.cvtColor(v, cv2.COLOR_BGR2GRAY) for v in (im, art)]; s = cv2.SIFT_create(6000); (ka, da), (kb, db) = [s.detectAndCompute(v, None) for v in g]; m = [a for a, b in cv2.BFMatcher().knnMatch(da, db, k=2) if a.distance < .75 * b.distance]
    if len(m) < 30: return None, 99., len(m)
    A, B = np.float32([ka[q.queryIdx].pt for q in m]), np.float32([kb[q.trainIdx].pt for q in m]); M, ok = cv2.estimateAffinePartial2D(A, B, method=cv2.RANSAC, ransacReprojThreshold=5.)
    if M is None: return None, 99., 0
    k = ok.ravel() > 0; e = np.median(np.linalg.norm(A[k] @ M[:, :2].T + M[:, 2] - B[k], axis=1)); return M, float(e), int(k.sum())
def load(W):
    f = os.path.join(W, 'expressions.json')
    if not os.path.exists(f): return {}
    art = cv2.imread(W + '/art.png'); O = {}
    for n, e in json.load(open(f)).items():
        im = cv2.imread(os.path.join(W, e['image'])) if e.get('image') else art; M, er, c = fit(im, art); O[n] = dict(e, M=M, err=er, count=c, im=im); T = (lambda p: (np.array(p, float) @ M[:, :2].T + M[:, 2])) if M is not None else None
        for k in ('lid', 'brow', 'mouth'):
            if k in e and T: O[n][k] = {a: T(p) for a, p in e[k].items()}
    return O
def line(p): p = p[np.argsort(p[:, 0])]; return p[np.r_[True, np.diff(p[:, 0]) > .01]]
def smooth(x, y, X):
    from scipy.interpolate import PchipInterpolator as PI; return PI(x, y)(np.clip(X, x[0], x[-1])) if len(x) > 1 else np.full(np.shape(X), y[0])
def lipcurve(h, m):
    """口の形の表（mouth.py と同じ形）へ直す。横は口の端を合わせ、同じ横の位置で上下を読む"""
    U, L = line(m['upper']) - [CX, 0], line(m['lower']) - [CX, 0]; a, b = (U[0, 0] + L[0, 0]) / 2, (U[-1, 0] + L[-1, 0]) / 2; t = np.linspace(-1, 1, 33); X = (a + b) / 2 + (b - a) / 2 * t; end = 1 - np.clip((np.abs(t) - .9) / .1, 0, 1)
    u, l = smooth(U[:, 0], U[:, 1], X), smooth(L[:, 0], L[:, 1], X); mid = (u + l) / 2; l = np.maximum(l, u); u, l = mid + (u - mid) * end, mid + (l - mid) * end; ly = h.lip(h.lmx + t * h.lhw); u, l = [(v - ly) / h.lhw for v in (u, l)]; e = np.sqrt(np.maximum(0, 1 - t * t)); o = l - u; D = dict(x=(X - h.lmx) / h.lhw, up=u, lo=l, teeth=u + o * .23 * e, tongue=l - o * .28 * e)
    for k, far in (('teeth', u), ('tongue', l)):   # なぞった歯の下のふち・舌の上のふち。線の外（口の端）では、ふちにたたむ
        if k in m: q = line(m[k]) - [CX, 0]; v = (smooth(q[:, 0], q[:, 1], X) - ly) / h.lhw; w = np.clip(np.minimum(X - q[0, 0], q[-1, 0] - X) / (.08 * h.lhw) + 1, 0, 1); D[k] = np.clip(far + (v - far) * w, u, l)
    return D
def browmid(h, e, x):
    B = np.array(h.C['brow'][e], float); k = np.abs(B[:, 0] - x) < 6 * h.u; k = k if k.any() else np.abs(B[:, 0] - x) == np.abs(B[:, 0] - x).min(); return (B[k, 1].min() + B[k, 1].max()) / 2
def apply(h, FORM, MOUTH, WJ):
    """なぞった線で、表情の型を置きかえる（build.py が頭を作る前に呼ぶ）"""
    E = load(h.W)
    for n, e in E.items():
        if e['M'] is None: raise SystemExit(f'{n}: the drawing cannot be aligned with art.png. Run express.py first.')
        f = dict(FORM.get(n, {}))
        if 'lid' in e:
            f['e'] = {}
            for s, p in e['lid'].items():
                c, sg, _ = getattr(h, 'E' + s); q = line(np.c_[(p[:, 0] - CX - h.fx) * sg, p[:, 1]]); c['t' + n] = lambda v, q=q: smooth(q[:, 0], q[:, 1], np.asarray(v, float)); f['e'][s] = (1., 1., 't' + n, 0., WJ)
        if 'brow' in e: f.pop('b', None); f['b1'] = {s: tuple((p[1] - browmid(h, s, p[0])) / h.Q for p in v) for s, v in e['brow'].items()}
        if 'mouth' in e: MOUTH['t_' + n] = lipcurve(h, e['mouth']); f['m'] = dict(lip='t_' + n, out=(f.get('m') or {}).get('out', 0.))
        FORM[n] = f
    E and print('Expressions traced from drawings:', ', '.join(E)); return E
def main(W):
    C = json.load(open(W + '/curves.json')); art = cv2.imread(W + '/art.png'); E = load(W); bad = []; R = []; lip = C['lip']; u = C['unit']
    if not E: print('FAIL: no expressions.json in', W); return False
    for n, e in E.items():
        ng = lambda c, s: c or bad.append(f'{n}: {s}'); ng(e['M'] is not None and e['err'] < 4 and e['count'] >= 40, f"the drawing does not line up with art.png ({e['count']} matching points, {e['err']:.1f} px). Use the same face, size, and framing as art.png.")
        if e['M'] is None: continue
        J = cv2.warpAffine(e['im'], e['M'], art.shape[1::-1], flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); D = J.copy()
        for s, p in e.get('lid', {}).items():
            r = np.array(C['eye'][s]['ring'], float); p = line(p); w = np.ptp(r[:, 0]); ng(s in 'LR' and len(p) >= 5, f'lid.{s} needs at least five points'); ng(-.4 * w < p[0, 0] - r[:, 0].min() < .16 * w and -.16 * w < p[-1, 0] - r[:, 0].max() < .4 * w, f'lid.{s} must run from one corner of the eye to the other (x {r[:, 0].min():.0f} to {r[:, 0].max():.0f} in art.png)'); ng(r[:, 1].min() - .1 * w < p[:, 1].mean() < r[:, 1].max() + .15 * w, f'lid.{s} is not at the height of the eye'); cv2.polylines(D, [np.rint(p * 8).astype(int)], False, (40, 40, 230), 1, cv2.LINE_AA, 3)
        for s, p in e.get('brow', {}).items():
            b = np.array(C['brow'][s], float); ng(len(p) == 2 and abs(p[0, 0] - C['fx']) < abs(p[1, 0] - C['fx']), f'brow.{s} takes two points, the inner end first'); ng(np.abs(p[:, 1] - b[:, 1].mean()).max() < 45 * u, f'brow.{s} is far from the brow'); cv2.polylines(D, [np.rint(p * 8).astype(int)], False, (200, 120, 0), 1, cv2.LINE_AA, 3)
        if 'mouth' in e:
            U, L = [line(e['mouth'][k]) for k in ('upper', 'lower')]; ng(min(len(U), len(L)) >= 5, 'mouth.upper and mouth.lower need at least five points each'); ng(np.abs(U[[0, -1]] - L[[0, -1]]).max() < 9 * u, 'mouth.upper and mouth.lower must start and end at the same mouth corners'); ng(abs((U[0, 0] + U[-1, 0]) / 2 - lip['mid']) < .5 * lip['half'], 'the mouth is far from the mouth of art.png')
            for p, c in [(U, (40, 40, 230)), (L, (40, 150, 40))] + [(line(e['mouth'][k]), (200, 40, 200)) for k in ('teeth', 'tongue') if k in e['mouth']]: cv2.polylines(D, [np.rint(p * 8).astype(int)], False, c, 1, cv2.LINE_AA, 3)
        P = np.concatenate([np.array(C['eye'][s]['ring'], float) for s in 'LR'] + [np.array([[lip['mid'] - lip['half'], max(lip['y'])], [lip['mid'] + lip['half'], max(lip['y'])]])]); x0, y0 = (P.min(0) - 60 * u).astype(int); x1, y1 = (P.max(0) + 60 * u).astype(int); T = [cv2.resize(v[y0:y1, x0:x1], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC) for v in (art, J, D)]; cv2.putText(T[0], n, (10, 40), 0, 1.2, (0, 0, 0), 2, cv2.LINE_AA); R.append(np.hstack(T))
    if R: cv2.imwrite(W + '/expressions.jpg', np.vstack(R), [1, 88])
    [print('FAIL:', b) for b in bad]; print('Wrote', W + '/expressions.jpg', '' if bad else 'Numeric checks passed. Open the image: the lines must sit on the drawn lines. Then run build.py again.'); return not bad
if __name__ == '__main__': sys.exit(0 if main(sys.argv[1]) else 1)
