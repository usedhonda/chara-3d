"""水平の一周・上から・下からで、浮いたかけらと、体の中に抜けた穴を数える。使い方: holes.py モデル.vrm config.json 出力.jpg [head]
派手な背景で撮り、本体とつながらない小さな塊（浮き）と、まわりを囲まれた背景（穴）を拾う。腕と体のあいだ、足のあいだのすき間も穴に数えるので、どちらも絵で見て決める。数は、良いモデルと悪いモデルを分けられなかったので、合格には使わない"""
import os, sys, cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from overlay import render
KEY = (255, 0, 255)
def main(vrm, cfg, out, part='all'):
    box = [361, 0, 661, 300] if part == 'head' else [-90, 0, 1112, 1536]; size = [700, 700] if part == 'head' else [780, 998]; V = [(a, 0) for a in range(0, 360, 20 if part == 'head' else 30)] + [(a, e) for e in (25, -25) for a in range(0, 360, 45)] + ([(0, 70), (180, 70), (0, -60)] if part == 'head' else [])
    if part == 'head': V = [(a, e) for a, e in V]
    R = render(vrm, cfg, [dict(name=f'{i:02d}', angle=a, elevation=e, box=box, size=size, pose='stand', bg='#ff00ff') for i, (a, e) in enumerate(V)]); P = []; bits = holes = 0
    for (a, e), r in zip(V, R):
        b = np.abs(r.astype(int) - KEY).sum(2) < 40; n, l, s, c = cv2.connectedComponentsWithStats((~b).astype('uint8'), connectivity=8); big = 1 + s[1:, 4].argmax(); o = r.copy(); o[b] = (226, 240, 250); F = [i for i in range(1, n) if i != big and s[i, 4] >= 3 and not (part == 'head' and s[i, 1] + s[i, 3] >= size[1] - 1)]
        m, k, t, d = cv2.connectedComponentsWithStats(b.astype('uint8'), connectivity=4); rim = set(np.unique(np.r_[k[0], k[-1], k[:, 0], k[:, -1]])); Q = [i for i in range(1, m) if i not in rim and t[i, 4] >= 6]
        for i in F: cv2.circle(o, tuple(int(v) for v in c[i]), 14, (0, 0, 255), 2)
        for i in Q: cv2.circle(o, tuple(int(v) for v in d[i]), 14, (255, 90, 0), 2)
        bits += len(F); holes += len(Q); cv2.putText(o, f'{a} / {e:+d}', (10, 30), 0, .8, (0, 0, 0), 2); P.append(o)
        if F or Q: print(f'{a:>4} deg, elevation {e:+d}: loose pieces {len(F)}, holes {len(Q)}')
    n = 7; P += [np.full_like(P[0], 255)] * (-len(P) % n); cv2.imwrite(out, np.vstack([np.hstack(P[i:i + n]) for i in range(0, len(P), n)]), [1, 88]); print(f'loose pieces {bits} (red circles), holes {holes} (blue circles). Open the image and check every circle. The counts never pass a model -> {out}')
if __name__ == '__main__': main(*sys.argv[1:])
