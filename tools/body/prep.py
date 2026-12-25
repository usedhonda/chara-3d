"""全身の3枚（正面・本人の左を向いた横・後ろ）の大きさと位置をそろえる。使い方: prep.py 正面.png 横.png 後ろ.png 作業フォルダー
横の絵は、鼻が絵の左を向くもの。できる物: front.png side.png back.png（1024×1536、頭のてっぺん 22、床 1508、体の真ん中 511）、prep.jpg（並べた絵）、size.json"""
import sys, os, json, cv2, numpy as np
TOP, GROUND, CX, Z0 = 22, 1508, 511, 510
def mask(a, tol=9):
    """外側とつながる地の色だけを背景とする（白い服を背景とまちがえない）"""
    h, w = a.shape[:2]; k = max(h // 120, 6); bg = np.median(np.r_[a[2:k, 2:k].reshape(-1, 3), a[2:k, -k:-2].reshape(-1, 3)], 0); m = (np.abs(cv2.GaussianBlur(a.astype('float32'), (0, 0), max(h / 1536, .8)) - bg).max(2) > tol).astype('uint8'); r = int(2 * h / 1536) * 2 + 1; m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((r, r), 'uint8')); n, lb = cv2.connectedComponents(1 - m, connectivity=4); rim = np.unique(np.r_[lb[0], lb[-1], lb[:, 0], lb[:, -1]]); m = 1 - np.isin(lb, rim[rim > 0]).astype('uint8'); n, lb, st, _ = cv2.connectedComponentsWithStats(m); return (lb == 1 + st[1:, 4].argmax()), bg
def runs(row):
    """1行の中の、ひと続きの所 [(左,右)…]"""
    d = np.diff(np.r_[0, row.astype(int), 0]); return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1) - 1))
def flat(a):
    """紙のざらつきのある背景を、1色にならす。もともと平らな背景なら何もしない"""
    h = a.shape[0]; m, bg = mask(a, 26); d = np.abs(cv2.GaussianBlur(a.astype('float32'), (0, 0), max(h / 1536, .8)) - bg).max(2); far = cv2.dilate(m.astype('uint8'), np.ones((9, 9), 'uint8')) == 0
    if (d[far] > 9).mean() < .01: return a
    k = np.clip(cv2.GaussianBlur(cv2.dilate(m.astype('uint8'), np.ones((3, 3), 'uint8')).astype('float32'), (0, 0), .7), 0, 1)[..., None]; print('Flattened the paper texture in the background'); return (a * k + bg * (1 - k)).clip(0, 255).astype('uint8')
def main(front, side, back, W):
    os.makedirs(W, exist_ok=True); O = {}; I = []; ok = True; unsure = []
    for n, f in (('front', front), ('side', side), ('back', back)):
        a = flat(cv2.imread(f)); m, bg = mask(a); y = np.flatnonzero(m.sum(1) > 2); s = (GROUND - TOP) / (y[-1] - y[0]); at = lambda v: int(y[0] + (v - TOP) / s)
        if n == 'side': c = np.mean([(r := np.flatnonzero(m[at(v)]))[[0, -1]].mean() for v in range(1395, 1415, 4)]); x0 = Z0   # 足首の真ん中を、奥行き 0 とする
        else: c = np.median([np.flatnonzero(m[at(v)])[[0, -1]].mean() for v in list(range(60, 200, 10)) + list(range(1000, 1400, 20))]); x0 = CX
        M = np.array([[s, 0, x0 - c * s], [0, s, TOP - y[0] * s]]); b = cv2.warpAffine(a, M, (1024, 1536), flags=cv2.INTER_AREA if s < .7 else cv2.INTER_LANCZOS4, borderValue=[float(v) for v in bg]); cv2.imwrite(f'{W}/{n}.png', b); m, _ = mask(b); O[n] = dict(scale=round(float(s), 4), bg=[float(v) for v in bg]); I.append(b)
        if y[0] < 3 or y[-1] > len(a) - 4: ok = False; print(f'FAIL: {n} reference crops the head or feet')
    # 高さの割合が合っているか: 横の線（すそ・腰ひも・靴）が出る高さを、220画素の帯ごとに比べる。よく似た帯（相関 .75 以上）だけを使い、ずれの中央値で決める。
    # 全体を1回で比べると、正面のえりと横の肩のように、別の物どうしが合ってしまう服がある（すその長い上着で起きた）
    g = {n: cv2.GaussianBlur(np.abs(cv2.Sobel(cv2.cvtColor(i, cv2.COLOR_BGR2GRAY).astype('float32'), cv2.CV_32F, 0, 1))[:, 380:640].mean(1)[None], (0, 0), 3)[0] for n, i in zip(('front', 'side', 'back'), I)}
    for n in ('side', 'back'):
        B = []
        for c in range(320, 1421, 55):
            a = g['front'][c - 110:c + 110]; q = [float(np.corrcoef(a[:len(b)], b)[0, 1]) for b in (g[n][c - 110 + d:c + 110 + d] for d in range(-40, 41))]; k = int(np.argmax(q))
            if q[k] >= .75 and 0 < k < 80: B.append((c, k - 40))
        O[n]['bands'] = B; best = float(np.median([d for _, d in B])) if len(B) >= 3 else None; O[n]['shift'] = best; seen = ' '.join(f'y{c}:{d:+d}' for c, d in B)
        if best is None: unsure.append(n); print(f'{n}: NOT JUDGED. Fewer than 3 heights show the same line as the front. In prep.jpg compare eyes, chin, waist, hems, and soles by eye; accept up to 14 px. ({seen})'); continue
        print(f'{n}: height difference from front reference {best:+.0f} px', 'PASS' if abs(best) <= 14 else 'FAIL (regenerate the reference to get 14 px or less)', f'({seen})'); ok &= abs(best) <= 14
    cv2.imwrite(W + '/prep.jpg', np.hstack(I)); json.dump(O, open(W + '/size.json', 'w'), indent=1); print('FAIL' if not ok else f"NOT JUDGED: {' and '.join(unsure)}. This is not a pass. Compare the heights in prep.jpg by eye and write down the result" if unsure else 'PASS'); return ok and not unsure
if __name__ == '__main__': sys.exit(0 if main(*sys.argv[1:5]) else 1)
