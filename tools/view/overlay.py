"""できた3Dの頭を、一周動画の同じ向きのコマに重ねる。赤 = 3Dが余っている、青 = 3Dが足りない。上から 動画・3D・重ね
使い方: overlay.py 作業フォルダー モデル.vrm config.json 出力.jpg [角度,角度,…]（先に頭と体の段を終えておく）
もう1枚 出力_edge.jpg = 斜めの顔の拡大（上が動画、下が3D）。ふちのギザギザ、線の切れ、ほおのふくらみはこちらで見る。数字には出ない
さらに 出力_board.jpg = 目隠しの順位付けに使う4段の板"""
import os, sys, json, subprocess, tempfile, cv2, numpy as np

def silhouette(I):
    b = np.median(np.r_[I[:15, :100].reshape(-1, 3), I[:15, -100:].reshape(-1, 3)], 0); k = (np.abs(I.astype(int) - b).max(2) > 28).astype('uint8'); n, l, s, _ = cv2.connectedComponentsWithStats(k)
    if n < 2: sys.exit('FAIL: the render or the frame is empty. Use the config.json saved next to the model.')
    k = (l == 1 + s[1:, 4].argmax()).astype('uint8'); f = np.zeros_like(k); cv2.drawContours(f, cv2.findContours(k, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, 1, -1); return f > 0

def render(vrm, cfg, jobs):
    t = tempfile.mkdtemp(); json.dump(jobs, open(t + '/j.json', 'w')); p = subprocess.run([sys.executable, os.path.dirname(os.path.abspath(__file__)) + '/shot.py', t + '/j.json', t, '--vrm', vrm, '--config', cfg, '--gpu'], capture_output=True, text=True)
    if p.returncode: sys.exit(p.stdout[-800:] + p.stderr[-800:])
    return [cv2.imread(f"{t}/{j['name']}.png") for j in jobs]

def board(names, G, R, bottom, out):
    """bottom = 髪の下端の行。そこから下（首・肩）は数えない"""
    T = []; worst = 0
    for t, g, m in zip(names, G, R):
        x, y = silhouette(g), silhouette(m); o = (cv2.cvtColor(cv2.cvtColor(g, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR) * .45 + 140).clip(0, 255).astype('uint8'); o[y & ~x] = (40, 40, 235); o[x & ~y] = (235, 110, 20); b = int(bottom); n = x[:b].sum(); e, d = 100 * (y & ~x)[:b].sum() / n, 100 * (x & ~y)[:b].sum() / n; worst = max(worst, e + d)
        print(f'{t:>4} deg  extra {e:.1f}%  missing {d:.1f}%'); T.append(np.vstack([g, m, o]))
    cv2.imwrite(out, np.hstack(T), [1, 90]); print(f'worst {worst:.1f}%  ->  {out}')

if __name__ == '__main__':
    W, vrm, cfg, out = sys.argv[1:5]; A = [int(v) for v in (sys.argv[5] if len(sys.argv) > 5 else '0,30,45,90,180,315').split(',')]; z = np.load(W + '/head/frames.npz'); F, a = z['F'], z['a']; n = F.shape[2]; d = np.load(W + '/head/hull.npz'); h = json.load(open(W + '/body/body.json'))['head']; K = h['K']; I = [int(np.abs((a - t + 180) % 360 - 180).argmin()) for t in A]; J = []
    for t, i in zip(A, I): q = np.radians(a[i]); cx = 511 + h['x'] * np.cos(q) + h.get('z', 0) * np.sin(q); J.append(dict(name=str(t), angle=float(a[i]), box=[cx - 720 * K, h['y'], cx + 720 * K, h['y'] + 1440 * K], size=[n, n], pose='stand'))
    R0 = render(vrm, cfg, J); board(A, [F[i] for i in I], R0, float(d['rows'][-1]) - .04 * n, out)
    # 斜めの顔の拡大。目の高さから髪の先までを、顔のある側に寄せて切り出す
    ey = json.load(open(W + '/head/head.json'))['marks']['irisL'][1] / 2; y0 = ey - .11 * n; z_ = float(d['rows'][-1]) + .03 * n - y0; S = 900; E = []; J = []
    for t in (40, 320, 60, 300):
        i = int(np.abs((a - t + 180) % 360 - 180).argmin()); q = np.radians(a[i]); cx = 511 + h['x'] * np.cos(q) + h.get('z', 0) * np.sin(q); m = n / 2 - np.sin(q) * .16 * n; x0 = m - z_ / 2; u = 1440 * K / n; E.append(cv2.warpAffine(F[i], np.float32([[S / z_, 0, -x0 * S / z_], [0, S / z_, -y0 * S / z_]]), (S, S), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)); J.append(dict(name=f'e{t}', angle=float(a[i]), box=[cx + (x0 - n / 2) * u, h['y'] + y0 * u, cx + (x0 + z_ - n / 2) * u, h['y'] + (y0 + z_) * u], size=[S, S], pose='stand'))
    b = os.path.splitext(out)[0]; Z = render(vrm, cfg, J); cv2.imwrite(b + '_edge.jpg', np.vstack([np.hstack(E), np.hstack(Z)]), [1, 92])
    k = [min(range(len(A)), key=lambda j: abs((A[j] - t + 180) % 360 - 180)) for t in (0, 45, 90, 180, 270, 315)]; f = lambda X, w: np.hstack([cv2.resize(x, (w, w), interpolation=cv2.INTER_AREA) for x in X])   # 目隠しの見比べ用: 名前も数字も入れない
    cv2.imwrite(b + '_board.jpg', np.vstack([f([F[I[j]] for j in k], 500), f([R0[j] for j in k], 500), f(E, 750), f(Z, 750)]), [1, 90]); print('edges ->', b + '_edge.jpg', ' blind board ->', b + '_board.jpg')
