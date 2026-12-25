"""えり: 胸から上の絵（bust）と同じ画角で3Dを撮り、重ねる
使い方: collar.py marks.json body.json モデル.vrm config.json 出力.jpg
左上 = 絵に、読んだえりの線（シャツ = 赤紫、上着 = 橙）。右上 = 3D。左下 = 絵に、3Dの線（緑）。右下 = 30度。下の段 = 330度と60度
左上の線が絵の線に乗っていなければ、道具ではなく marks.json の読み違い
動画と並べる板 出力_turn.jpg も書く（頭の作業フォルダーに frames.npz がある時）: 各向き、上 = 一周動画のコマ、中 = 3D、下 = コマに3Dの外の線。90度と180度のコマには、読んだ線も描く
目印を読むためのコマの書き出し: collar.py frames 頭の作業フォルダー 出力フォルダー → turn90.png と turn180.png（胸から上の絵と同じ 1440 画素の座標）"""
import sys, os, json, cv2, numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from overlay import render
def pick(d, t): z = np.load(os.path.join(d, 'frames.npz')); a = z['a']; i = int(np.abs((a - t + 180) % 360 - 180).argmin()); return z['F'][i], float(a[i])
def frames(d, out):
    for t in (90, 180): cv2.imwrite(f'{out}/turn{t}.png', cv2.resize(pick(d, t)[0], (1440, 1440), interpolation=cv2.INTER_CUBIC))
def turn(M, d, h, CX, vrm, cfg, out, A=(0, 30, 60, 90, 150, 180, 210, 270, 300, 330)):
    K = h['K']; T = M.get('turn_collar', {}); J, G = [], []; x0, x1, y0, y1 = 220, 1220, 956, 1400; k = .8
    for t in A:
        F, a = pick(d, t); F = cv2.resize(F, (1440, 1440), interpolation=cv2.INTER_CUBIC); q = np.radians(a); c = CX + h['x'] * np.cos(q) + h.get('z', 0) * np.sin(q); s = T.get({90: 'side', 180: 'back'}.get(t), {}); R = F.copy()
        for v in s.values():
            for l in (v.values() if isinstance(v, dict) else [v]): cv2.polylines(R, [np.rint(np.array(l, float)).astype(int)], False, (40, 40, 235), 2, cv2.LINE_AA)
        cut = lambda I: cv2.resize(I[y0:y1, x0:x1], None, fx=k, fy=k, interpolation=cv2.INTER_AREA); g = cut(R); cv2.putText(g, str(t), (8, 30), 0, 1, (0, 0, 220), 2); G.append((g, cut(F))); J.append(dict(name=str(t), angle=a, box=[c + (x0 - 720) * K, h['y'] + y0 * K, c + (x1 - 720) * K, h['y'] + y1 * K], size=[g.shape[1], g.shape[0]], pose='stand', bg='#ff00ff'))
    C = []
    for (g, o), r in zip(G, render(vrm, cfg, J)): m = (np.abs(r.astype(int) - [255, 0, 255]).sum(2) > 90).astype('uint8'); o = o.copy(); cv2.drawContours(o, cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, (0, 200, 0), 2); r = r.copy(); r[m == 0] = (226, 240, 250); C.append(np.vstack([g, r, o]))
    cv2.imwrite(out, np.vstack([np.hstack(C[:5]), np.zeros((14, C[0].shape[1] * 5, 3), 'uint8'), np.hstack(C[5:])]), [1, 90]); print('Compare every direction with its frame.', out)
def main(marks, body, vrm, cfg, out):
    M = json.load(open(marks)); B = M.get('bust_collar') or sys.exit('FAIL: marks.json has no bust_collar'); h = json.load(open(body))['head']; K = h['K']; CX = json.load(open(cfg)).get('CX', 511); A = cv2.imread(os.path.join(os.path.dirname(os.path.abspath(marks)), M['bust']))
    P = np.array([p for g in B.values() for s in g.values() for l in s.values() for p in l], float); H, W = A.shape[:2]; x0, y0 = np.maximum(P.min(0) - 25, 0).astype(int); x1, y1 = np.minimum(P.max(0) + 25, [W, H]).astype(int); S = [int(x1 - x0) * 2, int(y1 - y0) * 2]; box = [float(v) for v in ((x0 - 720) * K + h['x'] + CX, y0 * K + h['y'], (x1 - 720) * K + h['x'] + CX, y1 * K + h['y'])]
    R = render(vrm, cfg, [dict(name=str(a), angle=a, box=box, size=S, pose='stand', bg='#fef8ec') for a in (0, 30, 330, 60)]); a = cv2.resize(A[y0:y1, x0:x1], tuple(S), interpolation=cv2.INTER_CUBIC); r = a.copy(); o = a.copy()
    for k, c in (('shirt', (220, 40, 220)), ('jacket', (0, 130, 255))):
        for s in B[k].values():
            for l in s.values(): cv2.polylines(r, [((np.array(l, float) - [x0, y0]) * 2).astype(int)], False, c, 2, cv2.LINE_AA)
    o[cv2.dilate(cv2.Canny(cv2.GaussianBlur(R[0], (0, 0), 2.5), 25, 60), np.ones((3, 3))) > 0] = (0, 220, 0); cv2.imwrite(out, np.vstack([np.hstack([r, R[0]]), np.hstack([o, R[1]]), np.hstack([R[2], R[3]])]), [1, 92]); print('Open the image. No number passes the collar.', out)
    d = os.path.dirname(os.path.join(os.path.dirname(os.path.abspath(marks)), M['head']))
    if os.path.exists(d + '/frames.npz'): turn(M, d, json.load(open(body))['head'], CX, vrm, cfg, os.path.splitext(out)[0] + '_turn.jpg')
if __name__ == '__main__': frames(*sys.argv[2:4]) if sys.argv[1] == 'frames' else main(*sys.argv[1:6])
