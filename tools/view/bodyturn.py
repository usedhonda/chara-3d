"""組み立てた全身を、全身の一周動画の同じ向きに重ねる。赤 = 3Dが余っている、青 = 3Dが足りない。上から 動画・3D・重ね
使い方: bodyturn.py body.mp4 angles.npz モデル.vrm config.json 出力.jpg [角度,角度,…]
angles.npz は turn.py が全身の動画の検査で書く。もう1枚 出力_mid.jpg = 肩から腰の拡大（上が動画、下が3D）
動画の回転の中心は体の中心と少しずれるので、体のずれ（横 = c*cos + z*sin）を全部の向きから解いて、引いてから重ねる。頭と体のずれの差 = 頭の前後のずれ。これも数字で出す
数字は見る順番だけ。動画の腕やひだは少しずつ動くので、合格の根拠にしない"""
import os, sys, json, cv2, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, '../body')]
from overlay import render
from prep import mask
KEY = (255, 0, 255); TOP, GROUND, CX = 22, 1508, 511

def main(mov, ang, vrm, cfg, out, A='0,30,60,90,120,150,180,210,240,270,300,330'):
    A = [int(v) for v in A.split(',')]; z = np.load(ang); a = z['a'] if 'a' in z else z[z.files[0]]; a = np.asarray(a, float).ravel(); v = cv2.VideoCapture(mov); n = int(v.get(7)); T = []; M = []; rows = []
    def frame(i): v.set(1, i); return v.read()[1]
    f0 = frame(0); m0 = mask(f0)[0]; y = np.flatnonzero(m0.sum(1) > 2); s = (GROUND - TOP) / (y[-1] - y[0]); band = np.flatnonzero(m0[int(y[0] + .02 * np.ptp(y)):int(y[0] + .12 * np.ptp(y))].any(0)); cx = (band[0] + band[-1]) / 2   # 大きさと中心は正面の1コマで決めて、全部の向きに同じ物を使う
    I = [int(np.abs((a - t + 180) % 360 - 180).argmin()) for t in A]; B = [-10, 0, 1032, 1536]; w, h = 521, 768; k = .5
    J = [dict(name=str(t), angle=float(a[i]), box=B, size=[w, h], pose='stand', bg='#ff00ff') for t, i in zip(A, I)]; R = render(vrm, cfg, J); G = []; X = []
    for i, r in zip(I, R): f = frame(i); W0 = np.float32([[s * k, 0, (CX - B[0] - cx * s) * k], [0, s * k, (TOP - y[0] * s) * k]]); X.append((cv2.warpAffine(mask(f)[0].astype('float32'), W0, (w, h)) > .5, np.abs(r.astype(int) - KEY).sum(2) > 90))
    def drift(y0, y1):
        q = [min(range(-24, 25), key=lambda d: (np.roll(m[y0:y1], d, 1) ^ x[y0:y1]).sum()) / k for x, m in X]; t = np.radians(a[I]); M_ = np.c_[np.cos(t), np.sin(t)]; e = np.ones(len(t))
        for _ in range(12): c = np.linalg.lstsq(M_ * e[:, None], np.array(q) * e, rcond=None)[0]; e = 1 / np.sqrt(np.maximum(np.abs(M_ @ c - q), 1.))
        return c, np.abs(M_ @ c - q).max()
    (hc, he), (bc, be) = drift(10, 100), drift(170, 700); print(f'turntable centre against the body: side {bc[0]:+.1f}, depth {bc[1]:+.1f} px (fit error up to {be:.0f})\nhead against the body: side {hc[0] - bc[0]:+.1f}, depth {hc[1] - bc[1]:+.1f} px (fit error up to {he:.0f}). Negative depth = move the head forward by that much')
    for t, i, r in zip(A, I, R):
        W = np.float32([[s * k, 0, (CX - B[0] - cx * s - bc[0] * np.cos(np.radians(a[i])) - bc[1] * np.sin(np.radians(a[i]))) * k], [0, s * k, (TOP - y[0] * s) * k]]); f = frame(i); g = cv2.warpAffine(f, W, (w, h), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE); x = cv2.warpAffine(mask(f)[0].astype('float32'), W, (w, h)) > .5; m = np.abs(r.astype(int) - KEY).sum(2) > 90
        o = (cv2.cvtColor(cv2.cvtColor(g, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR) * .45 + 140).clip(0, 255).astype('uint8'); o[m & ~x] = (40, 40, 235); o[x & ~m] = (235, 110, 20); p = r.copy(); p[~m] = (226, 240, 250); cv2.putText(g, str(t), (12, 40), 0, 1.1, (0, 0, 200), 2)
        rows.append((100 * (m ^ x).sum() / x.sum(), t, 100 * (m & ~x).sum() / x.sum(), 100 * (x & ~m).sum() / x.sum())); G.append((g, p, o))
    for e, t, q, d in sorted(rows, reverse=True): print(f'{t:>4} deg  extra {q:.1f}%  missing {d:.1f}%')
    N = (len(G) + 1) // 2; cut = lambda c, y0, y1, e: cv2.resize(c[y0:y1, 90:430], None, fx=e, fy=e, interpolation=cv2.INTER_CUBIC); col = lambda L: np.hstack([np.vstack(c) for c in L]); pad = lambda L: L + [tuple(np.full_like(c, 255) for c in L[0])] * (N - len(L))
    cv2.imwrite(out, np.vstack([col(pad(G[:N])), col(pad(G[N:]))]), [1, 88]); q = [(cut(g, 110, 400, 1.6), cut(p, 110, 400, 1.6)) for g, p, _ in G]; b = os.path.splitext(out)[0] + '_mid.jpg'; cv2.imwrite(b, np.vstack([col(pad(q[:N])), col(pad(q[N:]))]), [1, 90]); print('Look first at the angles printed on top. These numbers never pass a model.', out, b)
if __name__ == '__main__': main(*sys.argv[1:])
