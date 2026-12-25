"""輪郭の関門。頭を一周36方向（10度おき）で動画に重ね、髪の外形と顔の輪郭（ほお〜あご）を比べる。これに合格するまで、目・口・表情・色を直さない
使い方: outline.py 作業フォルダー 出力.jpg   （先に run.sh で head.pkl を作る）
できる物: 出力.jpg（全36方向の重ね。赤 = 3Dが余る、青 = 足りない）、出力_zoom.jpg（斜め8方向の拡大。上が動画、下が3D）
ずれ = ふちの横位置の差、ガタつき = その差がなめらかに変わらずに細かくゆれる量（どちらも頭の高さに対する％）"""
import sys, pickle; from common import *
KEY = (255, 0, 255)   # 3Dは肌とまちがえない色の背景で撮って、形を読む

def solid(I):
    b = np.median(np.r_[I[:15, :100].reshape(-1, 3), I[:15, -100:].reshape(-1, 3)], 0); k = (np.abs(I.astype(int) - b).max(2) > 28).astype('uint8'); k = biggest(k).astype('uint8'); f = np.zeros_like(k); cv2.drawContours(f, cv2.findContours(k, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, 1, -1); return f > 0

def hairmask(I): return cv2.morphologyEx(solid(I).astype('uint8'), cv2.MORPH_OPEN, el(11)) > 0   # 細い遊び毛は数えない

def facemask(I, mid, y0, y1):
    """顔の肌。目・まゆ・口は穴として埋める"""
    k = ((gb(I, .8) @ LUM > mid) & solid(I)).astype('uint8'); k[:int(y0 - .02 * len(I))] = 0; k[int(y1):] = 0; k = cv2.morphologyEx(k, cv2.MORPH_OPEN, el(7)); k = biggest(k).astype('uint8') if k.any() else k; f = np.zeros_like(k); cv2.drawContours(f, cv2.findContours(k, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, 1, -1); return f > 0

def edges(m, ys):
    r = np.full((len(ys), 2), np.nan)
    for i, y in enumerate(ys):
        x = np.flatnonzero(m[y])
        if len(x): r[i] = x[0], x[-1]
    return r

def compare(p, q, H, sides=(0, 1)):
    """ふちの差を、ゆっくりした差（ずれ）と細かいゆれ（ガタつき）に分ける。返す: ％の組"""
    o = [0., 0.]
    for s in sides:
        d = (q - p)[:, s]; ok = np.isfinite(d)
        if ok.sum() < 20: continue
        d = np.interp(np.arange(len(d)), np.flatnonzero(ok), d[ok]); w = d - smooth1(d, .045 * H); o[0] = max(o[0], np.percentile(np.abs(d), 90) / H * 100); o[1] = max(o[1], np.sqrt((w ** 2).mean()) / H * 100)
    return o

def measure(A, G, R, top, eye, chin, tip, mid):
    """G = 動画のコマ、R = 3D。行の位置はコマの画素"""
    H = chin - top; yh = np.arange(int(top + .05 * H), int(tip - .10 * H)); yf = np.arange(int(eye + .10 * H), int(chin - .05 * H)); T = []
    for a, g, m in zip(A, G, R):
        v = dict(hair=compare(edges(hairmask(g), yh), edges(hairmask(m), yh), H)); t = (a + 180) % 360 - 180
        if 15 <= abs(t) <= 60: v['face'] = compare(edges(facemask(g, mid, eye, chin), yf), edges(facemask(m, mid, eye, chin), yf), H, (0,) if t > 0 else (1,))   # 斜めで奥にある側のほお
        T.append(v)
    return T

def report(A, T):
    """悪い向きから順に出す。合格とは言わない: この数字は、本人が良いと言った模型を不合格の模型より悪く採点した（2026-12-25）。決めるのは絵"""
    w = sorted(zip(A, T), key=lambda t: -max(x for q in t[1].values() for x in (q[0] / 3, q[1] / .5)))
    print('Inspect these directions first (% of head height, for ranking only):')
    for a, v in w[:8]: print(f'{a:>4} deg  ' + ', '.join(f'{k} offset {q[0]:.1f} wobble {q[1]:.2f}' for k, q in v.items()))
    print('NO VERDICT FROM NUMBERS. Open both images at full size and answer the outline questions in character/04-head.md.'); return [a for a, _ in w[:8]]

def over(g, m):
    x, y = solid(g), solid(m); o = (np.repeat((g @ LUM)[..., None], 3, 2) * .45 + 140).clip(0, 255).astype('uint8'); o[y & ~x] = (40, 40, 235); o[x & ~y] = (235, 110, 20); return o

def boards(A, G, R, S, eye, tip, out, bad=()):
    """R = 見せる絵、S = KEY の背景で撮った絵"""
    n = G[0].shape[0]; q = int(min(tip + .05 * n, n)); c = []
    for a, g, m, k in zip(A, G, R, S): t = np.vstack([m[:q], over(g, k)[:q]]); t = cv2.resize(t, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); cv2.putText(t, f'{int(a)}' + (' LOOK' if a in bad else ''), (6, 20), 0, .6, (0, 0, 210), 2, cv2.LINE_AA); c.append(t)
    w = 9; c += [c[0] * 0 + 255] * (-len(c) % w); cv2.imwrite(out, np.vstack([np.hstack(c[i:i + w]) for i in range(0, len(c), w)]), [1, 90]); z = []
    y0 = int(eye - .10 * n); s = int(tip + .03 * n) - y0
    for t in (30, 40, 50, 60, 330, 320, 310, 300):
        if t not in A: continue
        i = A.index(t); x0 = int(np.clip(n / 2 - np.sin(np.radians(t)) * .14 * n - s / 2, 0, n - s)); z.append(np.vstack([cv2.resize(I[y0:y0 + s, x0:x0 + s], (640, 640), interpolation=cv2.INTER_CUBIC) for I in (G[i], R[i])]))
    e = os.path.splitext(out)[0] + '_zoom.jpg'; cv2.imwrite(e, np.vstack([np.hstack(z[:4]), np.hstack(z[4:8])]), [1, 92]); print(out, e)

if __name__ == '__main__':
    from look import render; from hull import frames; from concurrent.futures import ThreadPoolExecutor as TP
    W, out = sys.argv[1:3]; O = pickle.load(open(W + '/head.pkl', 'rb'))['parts']; H = load(W); s = H['scale']; F, M, a = frames(H); d = np.load(W + '/hull.npz'); L = np.load(W + '/layers.npz'); n = F.shape[2]
    A = list(range(0, 360, 10)); I = [int(np.abs((a - t + 180) % 360 - 180).argmin()) for t in A]; G = [F[i] for i in I]; f = lambda bg: list(TP(4).map(lambda i: render(O, float(a[i]), size=n, k=1 / s, bg=bg), I)); R, S = f((230, 241, 254)), f(KEY); top = float(np.flatnonzero(solid(G[0]).any(1))[0]); mid = float((L['haircol'] @ LUM + L['skincol'] @ LUM) / 2); eye, chin, tip = H['marks']['irisL'][1] / s, H['marks']['chin_y'] / s, float(d['tip']) / s
    T = measure(A, G, S, top, eye, chin, tip, mid); bad = report(A, T); boards(A, G, R, S, eye, tip, out, bad)
