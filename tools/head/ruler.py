"""耳のまわりを読むための、目盛りつきの拡大板。使い方: ruler.py 作業フォルダー 出力.jpg [角度,角度,…] [y0,y1]
一周動画のコマ（ずれと色をそろえた物）を、耳のある側だけ拡大して並べる。目盛り = コマの画素。x は頭の軸からの横の距離、y は上から。
角度は＋が本人の左。－を書くと反対側を、左右を裏返さずに出す"""
import sys; from common import *
from hull import frames
def main(W, out, A='20,35,50,65,80,95', yy=None):
    H = load(W); F, M, a = frames(H); n = F.shape[2]; s = H['scale']; K = 5; ey = H['marks']['irisL'][1] / s; y0, y1 = [int(v) for v in yy.split(',')] if yy else (int(ey - .05 * n), int(ey + .28 * n)); R = []
    for g in [float(v) for v in A.split(',')]:
        i = int(np.abs((a - g + 180) % 360 - 180).argmin()); sg = 1 if g >= 0 else -1; m = .30 * n * abs(np.cos(np.radians(g))) + .06 * n * abs(np.sin(np.radians(g))); x0, x1 = sorted((int(sg * (m - .22 * n)), int(sg * (m + .06 * n)))); c = F[i][y0:y1, n // 2 + x0:n // 2 + x1]; c = cv2.resize(c, None, fx=K, fy=K, interpolation=cv2.INTER_CUBIC)
        for x in range((x0 // 10 + 1) * 10, x1, 10): X = (x - x0) * K; big = x % 50 == 0; cv2.line(c, (X, 0), (X, c.shape[0]), (60, 170, 60) if big else (190, 215, 190), 1); cv2.putText(c, str(x), (X + 2, 14), 0, .42, (0, 90, 0), 1, cv2.LINE_AA)
        for y in range((y0 // 10 + 1) * 10, y1, 10): Y = (y - y0) * K; big = y % 50 == 0; cv2.line(c, (0, Y), (c.shape[1], Y), (60, 60, 200) if big else (200, 200, 230), 1); cv2.putText(c, str(y), (2, Y - 2), 0, .42, (0, 0, 180), 1, cv2.LINE_AA)
        cv2.putText(c, f'{g:g} deg', (c.shape[1] - 130, 40), 0, .8, (0, 0, 255), 2, cv2.LINE_AA); R.append(c)
    w = max(c.shape[1] for c in R); R = [cv2.copyMakeBorder(c, 3, 3, 3, w - c.shape[1] + 3, cv2.BORDER_CONSTANT, value=(255, 255, 255)) for c in R]; cv2.imwrite(out, np.vstack([np.hstack((R + [np.full_like(R[0], 255)] * 2)[k:k + 3]) for k in range(0, len(R), 3)]), [1, 90])
if __name__ == '__main__': main(*sys.argv[1:5])
