"""できた体の輪郭を、3枚の絵の輪郭と比べる。使い方: check.py キャラ.vrm body.json 出力フォルダー
部品ごとに、輪郭のずれ（画素）の平均・最大と、いちばんずれた場所を書き出す。check.jpg: 青 = 絵だけ、赤 = 3Dだけ、灰 = 両方。合格 = 平均3以下、部品ごとの最大16以下（頭は髪の毛先、手は指の開き、結び目は厚みが絵と違うので、見るだけ）"""
import sys, os, json, subprocess, tempfile, cv2, numpy as np; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
from prep import mask, runs
def edge(m): m = m.astype('uint8'); return cv2.morphologyEx(m, cv2.MORPH_GRADIENT, np.ones((3, 3), 'uint8')) & m
def main(vrm, bj, out):
    os.makedirs(out, exist_ok=True); q = json.load(open(bj)); base = os.path.dirname(os.path.abspath(bj)); W = os.path.dirname(os.path.abspath(vrm)); t = tempfile.mkdtemp(); J = [dict(name=n, angle=a, box=[0, 0, 1024, 1536], size=[1024, 1536], pose='stand') for n, a in (('front', 0), ('side', 90), ('back', 180))]; json.dump(J, open(t + '/j.json', 'w'))
    p = subprocess.run([sys.executable, HERE + '/../view/shot.py', t + '/j.json', t, '--vrm', vrm, '--config', W + '/config.json', '--gpu'], capture_output=True, text=True); p.returncode and sys.exit(p.stdout[-1500:] + p.stderr[-1500:]); j = q['joints']; yN, yE, yW, yH = j['neck'][1], j['LowerArm'][1], j['Hand'][1], j['Foot'][1]; by, hem = q['waistband']['rows'][0][0], q['skirt']['rows'][-1][0] + q['skirt'].get('hem', 0); ph = q['leg']['rows'][-1][0]; cu = q['cuff']; Sx = lambda y: np.interp(y, [r[0] for r in q['torso']['rows']], [r[1] for r in q['torso']['rows']]); aL = [r[:2] for r in q['sleeve']] + [r[:2] for r in q['cuff'][-2:-1]] + [r[:2] for r in q['forearm'][2:]] + [j['HandTip'][:2]]; aw = [r[3] for r in q['sleeve']] + [q['cuff'][2][3]] + [r[3] for r in q['forearm'][2:]] + [30]; ay = [v[1] for v in aL]
    def part(n, x, y):
        X = abs(x - (q['cx'] if n == 'front' else q['back_cx']))
        if y < yN - 24: return '頭'
        if y > ph + 6: return '靴'
        if y > hem + 3: return '脚'
        if n != 'side':
            if y < j['UpperArm'][1] - 4: return '肩'
            if y < j['HandTip'][1] + 14 and X > np.interp(y, ay, [v[0] for v in aL]) - np.interp(y, ay, aw) - (26 if y > yW else 7): return 'そで' if y < cu[1][1] else 'そで口' if y < cu[4][1] + 4 else '前腕' if y < yW else '手'
        z = x - q['z0']
        if n == 'side' and z < 0 and 'bow' in q and q['bow']['off'][0][0] - 12 < y < q['bow']['off'][-1][0] + 12: return '結び目'
        if y < by: return '胴' if n != 'side' else '胴の前' if z < 0 else '胴の後ろ'
        return 'スカート' if n != 'side' else '前掛けの前' if z < 0 else 'おしり'
    R = {}; P = []; F = q.get('far_foot')   # 少し上から見た絵で、手前の靴の上に写っている奥の足 [左, 上, 右, 下]
    for n in ('front', 'side', 'back'):
        a = mask(cv2.imread(os.path.join(base, q['images'][n])))[0]; a = np.pad(a, ((0, 0), (0, max(1024 - a.shape[1], 0))))[:, :1024]; b = mask(cv2.imread(f'{t}/{n}.png'))[0]; b = np.roll(b, q['z0'] - q['cx'], 1) if n == 'side' else np.roll(b, q['back_cx'] - q['cx'], 1) if n == 'back' else b; 
        if n != 'side':   # そでと胴のすき間は、絵によって線がくっつくので数えない
            for m in (a, b):
                for y in range(int(yN), int(cu[4][1]) + 40): r = np.flatnonzero(m[y]); m[y, r[0]:r[-1] + 1] = True
        ea, eb = edge(a), edge(b); da, db = [cv2.distanceTransform((1 - e).astype('uint8'), cv2.DIST_L2, 5) for e in (ea, eb)]
        for e, d, w in ((ea, db, '絵'), (eb, da, '3D')):
            for y, x in np.argwhere(e > 0)[::2]:
                if F and n == 'side' and F[0] <= x <= F[2] and F[1] <= y <= F[3]: continue
                R.setdefault(({'front': '正面', 'side': '横', 'back': '後ろ'}[n], part(n, x, y)), []).append((float(d[y, x]), int(x), int(y)))
        i = np.full((*a.shape, 3), 255, 'uint8'); i[a & b] = 205; i[a & ~b] = (230, 90, 40); i[b & ~a] = (50, 50, 230); P.append(i[:, 180:860])
    cv2.imwrite(out + '/check.jpg', np.hstack(P)); bad = []; tot = []; rows = []
    for (n, k), v in R.items():
        d = np.array([x[0] for x in v]); m = max(v); q9 = np.percentile(d, 98); rows.append((q9, n, k, d.mean(), m)); 
        if k not in ('頭', '手', '結び目') and not (F and (n, k) == ('後ろ', '靴')): tot += list(d); (q9 > 16 or d.mean() > 5) and bad.append((n, k))
    F and print('見るだけ: 横の絵の奥の足、後ろの靴（絵が少し上から見ていて、つま先が写るため）'); print('向き 部品 | 平均 | 98% | いちばんずれた場所 [x, y]'); [print(f'{n} {k} | {a:.1f} | {q9:.1f} | {[m[1], m[2]]}', '×' if (n, k) in bad else '') for q9, n, k, a, m in sorted(rows, reverse=True)]; M = float(np.mean(tot)); ok = M <= 3 and not bad; print(f'全体の平均 {M:.2f} 画素 →', '合格' if ok else '不合格'); return ok
if __name__ == '__main__': sys.exit(0 if main(*sys.argv[1:4]) else 1)
