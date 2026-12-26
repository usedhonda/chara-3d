"""大きく拡大して、上=元の絵や動画、下=3D で並べる: close.py 作業フォルダー モデル.vrm config.json 出力.jpg 見る所 ...
見る所（1回に1種類）:
  head                     頭を8つの向きで（上=一周動画の同じ向き）
  45:90,30,630,560         動画の 45 度のコマの、この四角だけ（コマの画素。いくつでも並べられる）
  body                     体の小さい所: そで口、手、すそと靴（上=正面・横・後ろの絵）
  front:660,680,740,870    front / side / back の絵の、この四角だけ
  skin                     ほおの赤みの広がり。色の地図にして動画と並べる（黄色いほど赤い）
  face=joy face=laugh:.5:30 face=blinkRight+aa   表情だけの大写し（名前[:強さ[:向き]]）。元の絵は付かないので expressions.jpg と見比べる
全身の大きさで見ると、手首のこぶ、割れたそで口、靴のにじみは見落とす。出す前に head と body を必ず見る"""
import os, sys, json, cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from overlay import render
def label(g, s): cv2.putText(g, s, (8, 30), 0, .9, (255, 255, 255), 6); cv2.putText(g, s, (8, 30), 0, .9, (0, 0, 220), 2); return g
def red(g): f = cv2.GaussianBlur(g.astype('float32'), (0, 0), 3); m = (f[..., 2] > 215) & (f[..., 2] - f[..., 0] > 12); return cv2.applyColorMap(np.where(m, np.clip((.95 - f[..., 1] / np.maximum(f[..., 2], 1)) / .15, 0, 1) * 255, 0).astype('uint8'), cv2.COLORMAP_VIRIDIS)
if __name__ == '__main__':
    if len(sys.argv) < 6: sys.exit(__doc__)
    W, vrm, cfg, out, *want = sys.argv[1:]; q = json.load(open(W + '/body/body.json')); h, cx = q['head'], q.get('cx', 511); z = np.load(W + '/head/frames.npz'); F, a = z['F'], z['a']; n = F.shape[2]; u = 1440 * h['K'] / n
    M = json.load(open(W + '/head/head.json')); eL, eR = [np.array(M['marks'][k]) / M.get('scale', 2.) for k in ('irisL', 'irisR')]; e, ey = eL[0] - eR[0], (eL[1] + eR[1]) / 2; tip = float(np.load(W + '/head/hull.npz')['rows'][-1]); face = [n / 2 - 1.06 * e, ey - .77 * e, n / 2 + 1.06 * e, ey + 1.15 * e]; jobs, top = [], []
    def turn(t, b, w=520): i = int(np.abs((a - t + 180) % 360 - 180).argmin()); r = np.radians(a[i]); c = 511 + h['x'] * np.cos(r) + h.get('z', 0) * np.sin(r); jobs.append(dict(angle=float(a[i]), box=[c + (b[0] - n / 2) * u, h['y'] + b[1] * u, c + (b[2] - n / 2) * u, h['y'] + b[3] * u], size=[w, int(w * (b[3] - b[1]) / (b[2] - b[0]))])); return i
    def video(t, b, w=520): i = turn(t, b, w); k = w / (b[2] - b[0]); top.append(label(cv2.warpAffine(F[i], np.float32([[k, 0, -b[0] * k], [0, k, -b[1] * k]]), tuple(jobs[-1]['size']), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), f'{t:g}'))
    def art(v, b, H=460): b = [int(round(x)) for x in b]; I = cv2.imread(f'{W}/body/{v}.png'); jobs.append(dict(angle=dict(front=0, side=90, back=180)[v], box=b, size=[int(H * (b[2] - b[0]) / (b[3] - b[1])), H])); top.append(label(cv2.resize(I[max(b[1], 0):b[3], max(b[0], 0):b[2]], tuple(jobs[-1]['size']), interpolation=cv2.INTER_CUBIC), v))
    for s in want:
        if s == 'head':
            for t in (0, 20, 30, 45, 60, 90, 330, 315): video(t, [n / 2 - 1.85 * e, max(ey - 1.95 * e, 0), n / 2 + 1.85 * e, min(tip + .055 * n, n)])
        elif s == 'skin':
            for t in (0, 30, 45, 330, 315): video(t, face)
        elif s == 'body':
            c = np.array(q['cuff'][3] if q.get('cuff') else q['forearm'][-1], float); x, y, bx = c[0], c[1], q.get('back_cx', cx); foot = q['leg']['rows'][-1][0] if q.get('leg') else q['ankle'][0][1]
            for v, m in (('front', cx + x), ('front', cx - x), ('back', bx + x), ('back', bx - x)): art(v, [m - 35, y - 35, m + 35, y + 35])
            art('side', [cx - 60, y - 45, cx + 30, y + 45])
            for v, m in (('front', cx + x), ('front', cx - x), ('back', bx + x), ('back', bx - x)): art(v, [m - 40, y - 35, m + 40, y + 155])
            for v, m in (('front', cx), ('side', cx - 31), ('back', bx)): art(v, [m - 130, foot - 60, m + 130, 1520])
        elif s.startswith('face='): k, w, t, *_ = (s[5:] + '::').split(':'); turn(float(t or 0), face); jobs[-1]['expression'] = {x: float(w or 1) for x in k.split('+')} if k not in ('', '-') else {}; top.append(None)
        else: v, b = s.split(':'); b = [float(x) for x in b.split(',')]; art(v, b) if v in ('front', 'side', 'back') else video(float(v), b, 640)
    for i, j in enumerate(jobs): j.update(name=str(i), pose='stand', bg='#fef8ec')
    R = render(vrm, cfg, jobs); C = []
    for i, (g, r) in enumerate(zip(top, R)): C.append(label(r, want[i][5:]) if g is None else np.vstack([red(g), red(r)] if 'skin' in want else [g, r]))
    rows, line, width = [], [], 0   # 高さがそろった物を横に並べ、2600 画素で折り返す
    for c in C:
        if line and (width + c.shape[1] > 2600 or line[0].shape[0] != c.shape[0]): rows.append(np.hstack(line)); line, width = [], 0
        line.append(c); width += c.shape[1]
    rows.append(np.hstack(line)); w = max(r.shape[1] for r in rows); cv2.imwrite(out, np.vstack([cv2.copyMakeBorder(r, 0, 6, 0, w - r.shape[1], cv2.BORDER_CONSTANT, value=(128,) * 3) for r in rows]), [1, 92]); print(out, 'top = source, bottom = 3D')
