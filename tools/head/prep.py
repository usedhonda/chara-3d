"""絵を動画に重ね、以後の道具が使う材料を作る。使い方: prep.py 正面の絵.png 目印.json 顔の出力フォルダー 作業フォルダー
目印.json と顔の出力フォルダーは、character/03-face.md でPASSしたほう（傾きを直したなら marks2.json と out2）を渡す。
できる物: art.png（1440四方。動画の最初のコマ×2 と同じ位置）、head.json（場所の記録）"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + '/../lib')
import cv2, numpy as np, turn

def main(art, marks, face, W):
    os.makedirs(W, exist_ok=True); q = json.load(open(marks)); A = cv2.imread(art); assert A.shape[0] == A.shape[1], 'The front reference must be square'
    c = cv2.VideoCapture(q['video']); _, f0 = c.read(); n = f0.shape[0]
    g = lambda x: cv2.GaussianBlur(cv2.cvtColor(x, cv2.COLOR_BGR2GRAY).astype('float32'), (0, 0), 1)
    small = cv2.resize(A, (n, n), interpolation=cv2.INTER_AREA); M = np.eye(2, 3, dtype='float32')
    cc, M = cv2.findTransformECC(g(f0), g(small), M, cv2.MOTION_AFFINE, (3, 300, 1e-7), None, 5)
    k = A.shape[0] / n; s = 1440 / n; M2 = M.copy().astype(float)   # コマの画素 (x,y) → 絵の画素。どちらも 1440 の目盛りに直す
    L = np.array([[1/s, 0, .5/s-.5], [0, 1/s, .5/s-.5], [0, 0, 1]]); R = np.array([[k, 0, .5*k-.5], [0, k, .5*k-.5], [0, 0, 1]])
    T = R @ np.vstack([M2, [0, 0, 1]]) @ L; I = cv2.warpAffine(A, T[:2], (1440, 1440), flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    cv2.imwrite(W + '/art.png', I); off = np.abs(T[:2] @ np.array([[200, 1240, 200, 1240], [200, 200, 1000, 1000], [1, 1, 1, 1]]) / (A.shape[0] / 1440) - np.array([[200, 1240, 200, 1240], [200, 200, 1000, 1000]])).max()
    json.dump(dict(video=os.path.abspath(q['video']), face=os.path.abspath(face), marks={a: [v * s for v in b] if isinstance(b, list) and not isinstance(b[0], list) else b * s if a in ('nose_y', 'nose_tip_y', 'chin_y') else b for a, b in q.items() if a != 'video'}, scale=s), open(W + '/head.json', 'w'), ensure_ascii=False, indent=1)
    print(f'Image/video match {cc:.3f} (min 0.97), max adjustment {off:.1f} px'); print('PASS' if cc >= .97 else 'FAIL: the reference differs from the first video frame')
if __name__ == '__main__': main(*sys.argv[1:5])
