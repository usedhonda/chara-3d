"""正面の目・鼻・口が、選ばれた絵からどれだけ動いたかを測る: front.py 選ばれた絵.png できた正面.jpg 頭の作業フォルダー [出力.jpg]
できた正面は shots.py の front で撮る。はじめに全体の拡大と位置をそろえ、そのあと部品ごとのずれを測る"""
import sys, os, json, cv2, numpy as np
A, B = [cv2.imread(f) for f in sys.argv[1:3]]; W = sys.argv[3]; C = json.load(open(W + '/curves.json')); n = 1440; B = cv2.resize(B, (n, n)); g = lambda I: cv2.cvtColor(I, cv2.COLOR_BGR2GRAY).astype('float32')
# できた絵 → 選ばれた絵の座標（四角の左上 = 体の画素 331, 0）
q = json.load(open(sys.argv[5])) if len(sys.argv) > 5 else dict(cx=511, head=dict(K=.26, x=-.5, y=8)); h = q['head']; s = 4 * h['K']; tx = (q['cx'] + h['x'] - 331) * 4 - 720 * s; ty = h['y'] * 4; a, b = g(A), cv2.warpAffine(g(B), np.float32([[s, 0, tx], [0, s, ty]]), (n, n), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
eL, eR = C['eye']['L']['iris'], C['eye']['R']['iris']; m = json.load(open(W + '/head.json')); m = m.get('marks', m); L = np.c_[m['mouthL'], m['mouthR']].T; P = {'character left eye': (eL[0], eL[1], 105, 62), 'character right eye': (eR[0], eR[1], 105, 62)}; ny = m['nose_y']; P['Nose'] = (float(C.get('fx', 720)), ny, 46, 46); P['Mouth'] = (L[:, 0].mean(), L[:, 1].mean(), np.ptp(L[:, 0]) / 2 + 20, 40); o = {}
for nm, (x, y, w, h_) in P.items():
    x0, x1, y0, y1 = [int(v) for v in (x - w, x + w, y - h_, y + h_)]; t = a[y0:y1, x0:x1]; r = 14; R = cv2.matchTemplate(b[y0 - r:y1 + r, x0 - r:x1 + r], t, cv2.TM_CCOEFF_NORMED); _, v, _, (i, j) = cv2.minMaxLoc(R); f = lambda l, c, u: 0. if l + u - 2 * c == 0 else (l - u) / 2 / (l + u - 2 * c); dx = i - r + (f(R[j, i - 1], R[j, i], R[j, i + 1]) if 0 < i < 2 * r else 0); dy = j - r + (f(R[j - 1, i], R[j, i], R[j + 1, i]) if 0 < j < 2 * r else 0); o[nm] = (round(dx, 2), round(dy, 2), round(float(v), 3))
d = [np.hypot(v[0], v[1]) for v in o.values()]; print('per-feature offset (x, y, similarity)', o); print('mean offset', round(float(np.mean(d)), 2), 'px →', 'PASS' if np.mean(d) <= 2 else 'FAIL')
if len(sys.argv) > 4: cv2.imwrite(sys.argv[4], np.hstack([A[250:1100, 300:1140], cv2.warpAffine(B, np.float32([[s, 0, tx], [0, s, ty]]), (n, n), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP)[250:1100, 300:1140]]))
