"""体の目印 marks.json を絵に重ねて確かめる: marks.py marks.json 出力.jpg
出力.jpg は、左から 正面の上半分（2倍）、正面の全身、後ろの全身。点と線に名前が付く。読み違いに多い形（順番が逆、左右が逆、色を取る場所が模様の上）も数で調べる"""
import sys, os, json, cv2, numpy as np; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
from prep import mask, CX
import jacket as JK
NEED = 'dir bust head height_m colors collar_top collar_tip bib_corner side elbow_y cuff wrist fingertip belt apron_hem_y crotch_y knee_y pants_hem_y'.split()
def main(f, out):
    M = json.load(open(f)); base = os.path.dirname(os.path.abspath(f)); D = os.path.join(base, M.get('dir', '.')); bad = []; ng = lambda c, s: c or bad.append(s)
    if M.get('outfit') == 'jacket': return jacket(M, base, D, out)
    lost = [k for k in NEED if k not in M]
    if lost: print('FAIL: missing landmarks:', ' '.join(lost)); return False
    for k in ('bust', 'head'): ng(os.path.exists(os.path.join(base, M[k])), f'{k} file is missing: {M[k]} (use a path relative to marks.json)')
    I = cv2.imread(D + '/front.png'); B = cv2.imread(D + '/back.png'); m = mask(I)[0]; pts = {k: M[k] for k in ('collar_top', 'collar_tip', 'bib_corner', 'wrist', 'fingertip')} | {f'side{i}': v for i, v in enumerate(M['side'])} | {f'cuff{i}': v for i, v in enumerate(M['cuff'])}
    for k, (x, y) in pts.items(): ng(x > CX, f'{k} has x={CX} or less. Use the character left, which is on the right side of the image.'); ng(m[int(y) - 4:int(y) + 5, int(x) - 4:int(x) + 5].any(), f'{k} is outside the character silhouette')
    col = {}
    for k in ('shirt', 'apron', 'pants', 'shoe', 'skin'):
        x, y = M['colors'][k]; p = I[int(y) - 4:int(y) + 5, int(x) - 4:int(x) + 5].reshape(-1, 3).astype(float); col[k] = np.median(p, 0); ng(p.std(0).max() < 9, f'colors.{k} is on a line or pattern (variation {p.std(0).max():.0f}). Choose a flat-color area.')
    for a, b in (('shirt', 'apron'), ('apron', 'pants'), ('shirt', 'skin')):
        if np.abs(col[a] - col[b]).max() <= 12: print(f'Note: colors.{a} and colors.{b} are nearly the same. This is fine if the drawing uses one color for both; otherwise check the sampled locations.')
    seq = [('collar_top', M['collar_top'][1]), ('collar_tip', M['collar_tip'][1]), ('bib_corner', M['bib_corner'][1]), ('belt top', M['belt'][0]), ('belt bottom', M['belt'][1]), ('crotch_y', M['crotch_y']), ('apron_hem_y', M['apron_hem_y']), ('pants_hem_y', M['pants_hem_y'])]; arm = [('cuff top', M['cuff'][0][1]), ('cuff bottom', M['cuff'][1][1]), ('wrist', M['wrist'][1]), ('fingertip', M['fingertip'][1])]; ng(M['crotch_y'] < M['knee_y'] < M['pants_hem_y'], 'knee_y must be between crotch_y and pants_hem_y')
    for q in (seq, arm):
        for (a, u), (b, v) in zip(q, q[1:]): ng(u < v, f'Incorrect vertical order: {a} ({u}) should be above {b} ({v}).')
    hl = float(np.hypot(*np.subtract(M['fingertip'], M['wrist']))); ng(100 < hl < 170, f'Wrist-to-fingertip length is {hl:.0f} px. Expected range is 110–150.')
    x, y = [int(v) for v in M['fingertip']]; low = np.flatnonzero(m[y - 40:y + 60, x - 14:x + 15].any(1)); ng(len(low) and abs(low[-1] - 40) <= 14, f'fingertip differs from the lowest point of the hand (y = {y - 40 + (low[-1] if len(low) else 0)})')
    V = I.copy(); W = B.copy(); T = cv2.resize(I[240:900, 330:850], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC); red, blu, grn = (40, 40, 230), (220, 110, 20), (40, 150, 40); put = lambda J, s, p, c, k=.5: cv2.putText(J, s, p, 0, k, c, 1, cv2.LINE_AA); L = {'belt0': M['belt'][0], 'belt1': M['belt'][1], 'elbow_y': M['elbow_y'], 'apron_hem_y': M['apron_hem_y'], 'knee_y': M['knee_y'], 'pants_hem_y': M['pants_hem_y'], 'crotch_y': M['crotch_y']}
    for k, y in L.items():
        for J in ([W] if k == 'crotch_y' else [V]): cv2.line(J, (230, int(y)), (800, int(y)), blu, 1); put(J, k, (232, int(y) - 4), blu)
        if y < 900 and k != 'crotch_y': cv2.line(T, (0, int(y - 240) * 2), (1040, int(y - 240) * 2), blu, 1); put(T, k, (4, int(y - 240) * 2 - 4), blu, .6)
    for k, (x, y) in pts.items(): p = (int((x - 330) * 2), int((y - 240) * 2)); cv2.drawMarker(T, p, red, cv2.MARKER_CROSS, 22, 2); put(T, k, (p[0] + 12, p[1] - 6), red, .6); cv2.drawMarker(V, (int(x), int(y)), red, cv2.MARKER_CROSS, 12, 1)
    for k, (x, y) in M['colors'].items(): cv2.circle(V, (int(x), int(y)), 7, grn, 2); put(V, k, (int(x) + 10, int(y) + 4), grn)
    if M.get('bow'): cv2.polylines(T, [((np.array(M['bow'], float) - [330, 240]) * 2).astype(int)], True, (200, 40, 200), 2, cv2.LINE_AA)
    h = 1320; cv2.imwrite(out, np.hstack([T[:h]] + [cv2.resize(J[:, 200:830], (int(630 * h / 1536), h), interpolation=cv2.INTER_AREA) for J in (V, W)]), [1, 90]); [print('FAIL:', b) for b in bad]; print('Wrote', out, 'Numeric checks passed. Open the image and inspect the landmark positions.' if not bad else ''); return not bad
def jacket(M, base, D, out):
    bad = []; ng = lambda c, s: c or bad.append(s); lost = [k for k in JK.NEED if k not in M]
    if lost: print('FAIL: missing landmarks:', ' '.join(lost)); return False
    for k in ('bust', 'head'): ng(os.path.exists(os.path.join(base, M[k])), f'{k} file is missing: {M[k]} (use a path relative to marks.json)')
    I = cv2.imread(D + '/front.png'); B = cv2.imread(D + '/back.png'); m = mask(I)[0]; pts = {k: M[k] for k in JK.CXY} | {f'side{i}': v for i, v in enumerate(M['side'])} | {f'cuff{i}': v for i, v in enumerate(M['cuff'])}
    for k, (x, y) in pts.items(): ng(x > CX, f'{k} has x={CX} or less. Use the character left, which is on the right side of the image.'); ng(m[int(y) - 4:int(y) + 5, int(x) - 4:int(x) + 5].any(), f'{k} is outside the character silhouette')
    ng(len(M['side']) >= 7, 'side needs at least 7 points from the shoulder seam to the hem corner'); ng(all(a[1] < b[1] for a, b in zip(M['side'], M['side'][1:])), 'side points must run from top to bottom'); ng(abs(M['side'][-1][1] - M['jacket_hem_y']) < 14, 'the last side point must be the hem corner'); ng(len(M['opening']) >= 7, 'opening needs at least 7 points')
    for k in ('shirt', 'jacket', 'pants', 'shoe', 'skin'): x, y = M['colors'][k]; q = I[int(y) - 4:int(y) + 5, int(x) - 4:int(x) + 5].reshape(-1, 3).astype(float); ng(q.std(0).max() < 14, f'colors.{k} is on a line or fold (variation {q.std(0).max():.0f}). Choose a flatter area.')
    s = JK.seq(M); [ng(u < v, f'Incorrect vertical order: {a} ({u}) should be above {b} ({v}).') for (a, u), (b, v) in zip(s, s[1:])]; o = np.array(M['opening'], float); ng(o[:, 1].min() > M['button_y'], 'the opening must start below the button'); ng(o[:, 1].max() >= M['jacket_hem_y'], 'the opening must reach below the jacket hem')
    hl = float(np.hypot(*np.subtract(M['fingertip'], M['wrist']))); ng(90 < hl < 170, f'Wrist-to-fingertip length is {hl:.0f} px. Expected range is 90–150.')
    red, blu, grn = (40, 40, 230), (30, 170, 240), (60, 200, 60); y0 = 230; T = cv2.resize(I[y0:890, 330:850], None, fx=2.4, fy=2.4, interpolation=cv2.INTER_CUBIC); g = lambda p_: tuple(int(v) for v in ((p_[0] - 330) * 2.4, (p_[1] - y0) * 2.4)); V = I.copy(); W = B.copy()
    cv2.polylines(T, [np.array([g(v) for v in M['opening']])], True, (240, 60, 240), 2, cv2.LINE_AA); cv2.polylines(T, [np.array([g(v) for v in M['side']])], False, grn, 1, cv2.LINE_AA)
    for k, v in pts.items(): cv2.drawMarker(T, g(v), red, cv2.MARKER_CROSS, 20, 2); cv2.putText(T, k, (g(v)[0] + 10, g(v)[1] - 6), 0, .5, blu, 1, cv2.LINE_AA)
    for k in ('button_y', 'elbow_y', 'jacket_hem_y', 'knee_y', 'pants_hem_y', 'pants_hem_back_y'): cv2.line(V, (230, int(M[k])), (800, int(M[k])), blu, 1); cv2.putText(V, k, (232, int(M[k]) - 4), 0, .5, (220, 110, 20), 1, cv2.LINE_AA)
    for k, y in (('back_collar0', M['back_collar'][0]), ('back_collar1', M['back_collar'][1]), ('crotch_y', M['crotch_y'])): cv2.line(W, (230, int(y)), (800, int(y)), blu, 1); cv2.putText(W, k, (232, int(y) - 4), 0, .5, (220, 110, 20), 1, cv2.LINE_AA)
    for k, (x, y) in M['colors'].items(): cv2.circle(V, (int(x), int(y)), 7, grn, 2); cv2.putText(V, k, (int(x) + 10, int(y) + 4), 0, .5, grn, 1, cv2.LINE_AA)
    h = T.shape[0]; cv2.imwrite(out, np.hstack([T] + [cv2.resize(J[:, 200:830], (int(630 * h / 1536), h), interpolation=cv2.INTER_AREA) for J in (V, W)]), [1, 90]); [print('FAIL:', b) for b in bad]; print('Wrote', out, 'Numeric checks passed. Open the image and inspect the landmark positions.' if not bad else ''); return not bad
if __name__ == '__main__': sys.exit(0 if main(*sys.argv[1:3]) else 1)
