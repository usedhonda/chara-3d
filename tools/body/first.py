"""全身の一周動画の、最初のコマに使う絵を作る: first.py 正面の全身.png 出力.png
人物につながっていない切れ端を消し、縦長 9:16（1080×1920）の真ん中に置く。人物は描き直さない（大きさをそろえるだけ）"""
import sys, os, cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prep import mask
def main(src, dst, W=1080, H=1920, tall=.88):
    a = cv2.imread(src); m, bg = mask(a); y = np.flatnonzero(m.sum(1) > 2); x = np.flatnonzero(m[y[0] + (y[-1] - y[0]) // 2:].any(0)); s = H * tall / (y[-1] - y[0]); wide = np.ptp(np.flatnonzero(m.any(0))) * s
    if wide > W * .92: s *= W * .92 / wide
    k = cv2.GaussianBlur(cv2.dilate(m.astype('uint8'), np.ones((7, 7), 'uint8')).astype('float32'), (0, 0), 1.5)[..., None]; a = a * k + bg * (1 - k)
    M = np.array([[s, 0, W / 2 - (x[0] + x[-1]) / 2 * s], [0, s, H / 2 - (y[0] + y[-1]) / 2 * s]]); cv2.imwrite(dst, cv2.warpAffine(a.clip(0, 255).astype('uint8'), M, (W, H), flags=cv2.INTER_CUBIC, borderValue=[float(v) for v in bg])); print('Wrote', dst, f'Character height: {(y[-1] - y[0]) * s:.0f} px')
if __name__ == '__main__': main(*sys.argv[1:3])
