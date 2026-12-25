"""全身の一周動画から、真横と真後ろのコマを選んで取り出す: sides.py body.mp4 出力フォルダー [横の秒 後ろの秒]
真横 = 手前の足と奥の足がいちばん重なるコマ。真後ろ = 輪郭がいちばん左右対称なコマ。turn.py が書いた ../body-turn/angles.npz があれば、90度と180度のコマを使う（すその長い服や、座った姿勢では、足の重なりが使えない）。無ければ、どちらも予定の秒（動画の 1/4 と 1/2）の前後 1.5 秒から探す（実際の動画は予定から1秒近くずれる）"""
import sys, os, cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prep import mask
def main(src, out, *at):
    v = cv2.VideoCapture(src); fps, n = v.get(5), int(v.get(7)); os.makedirs(out, exist_ok=True)
    def frame(i): v.set(1, i); return v.read()[1]
    def legs(m): y = np.flatnonzero(m.sum(1) > 2); return np.ptp(np.flatnonzero(m[int(y[0] + .72 * np.ptp(y)):].any(0)))
    def even(m): x = np.flatnonzero(m.any(0)); w = m[:, x[0]:x[-1] + 1]; f = w[:, ::-1]; return -(w & f).sum() / (w | f).sum()
    f = os.path.join(out, '../body-turn/angles.npz'); dg = np.load(f)['dg'].ravel() if os.path.exists(f) else None
    for k, (name, part, cost) in enumerate((('side', .25, legs), ('back', .5, even))):
        if len(at) > k: i = round(float(at[k]) * fps)
        else: c = part * (n - 1); I = [int(i) for i in np.arange(max(c - 1.5 * fps, 0), min(c + 1.5 * fps, n - 1), max(fps / 24, 1))]; i = min(I, key=lambda i: cost(mask(frame(i))[0]))
        if len(at) <= k and dg is not None:
            j = int(np.abs(dg - 360 * part).argmin())
            if abs(i - j) > .35 * fps and abs(dg[i] - 360 * part) > 5: print(f'Note: {name}: the angle readings say {j / fps:.2f}s, the silhouette says {i / fps:.2f}s. Open the picture. If it is not exact, run turn.py again with only @0=0 @12=360, or give the seconds yourself.')
            i = j
        cv2.imwrite(f'{out}/{name}.png', frame(i)); print(f'{name}: frame at {i / fps:.2f}s → {out}/{name}.png')
if __name__ == '__main__': main(*sys.argv[1:])
