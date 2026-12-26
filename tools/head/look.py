"""頭の部品を、手元ですぐ絵にして確かめる。使い方: look.py 作業フォルダー 出力.jpg [compare | 表情名,表情名...] [角度,角度...]
compare: 36方向（10度おき）を、上に動画、下に作った頭で並べ、画素の差を測る
nose: 鼻のまわりを、鼻先を追いながら4倍で切り出し、上に動画、下に作った頭で並べる（1段目は＋側、2段目は−側）
eyes: 両目を追いながら 2.5倍で切り出し、上に動画、下に作った頭で並べる（1段目は＋側、2段目は−側）
parts: 上に普段の色、下に部品ごとの色（抜き型の透明はそのまま）を同じ角度・同じ位置で並べ、見えている部品の名前と画素相当（1画素を 2×2 の点で調べた数 / 4）を、小さい物も全部出す。使い方: look.py 作業フォルダー 出力.jpg parts 角度,角度... [左,上,幅,高さ（絵の画素）] [表情名]"""
import sys, pickle; from common import *
from draw import View, vnormal
from hull import frames
def render(O, a, expr=None, k=.5, size=720, bg=(230, 241, 254), at=(-CX, 0), own=None):
    """奥から手前へではなく、部品ごとに深さを比べて描く。抜き型は 0.5 で切る。own に -1 で埋めた (高さ×2, 幅×2) を渡すと、縮める前の各点に見えている部品の番号が入る"""
    w_, h_ = size if isinstance(size, tuple) else (size, size); f = 2; Wn, Hn = w_ * f, h_ * f; Z = np.full((Hn, Wn), -1e9); I = np.zeros((Hn, Wn, 3), 'float32'); I[:] = bg   # at = 左上の位置（絵の画素）
    for i_, p in enumerate(O):
        V = p['V'].copy(); 
        for e, w in (expr or {}).items(): V = V + w * p.get('morph', {}).get(e, 0)
        T = p['T']; tx = p.get('tex'); cut = (p['UV'], tx[..., 3]) if tx is not None and tx.shape[2] > 3 else None   # 1つの部品の中で抜き型の板が重なっても、手前の透明な所が奥を隠さない
        if not p.get('two'): nr = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); r = np.radians(a); face = nr[:, 0] * np.sin(r) - nr[:, 2] * np.cos(r) > 0; T = T[face]
        R = View(V, T, a, at[0], at[1], k * f, Hn, Wn, cut); on = R.on
        if not on.any(): continue
        if p.get('tex') is not None:
            uv = R.get(p['UV']); t = p['tex']; m = cv2.remap(t, (uv[..., 0] * t.shape[1] - .5).astype('float32'), (uv[..., 1] * t.shape[0] - .5).astype('float32'), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype('float32'); c = m[..., :3]
        else: c = np.broadcast_to(np.array(p['color'], 'float32'), (Hn, Wn, 3))
        if p.get('matcap') is not None:   # 見る向きで決まる光（髪のふち）を、明るさの足し算で重ねる
            q = R.get(vnormal(p['V'], p['T'])); r = np.radians(a); x = q[..., 0] * np.cos(r) + q[..., 2] * np.sin(r); y = q[..., 1]; o = np.sign(((q[..., 0] * np.sin(r) - q[..., 2] * np.cos(r)) * on).sum()) or 1; e = p['matcap']; e = (cv2.remap(e, ((x * o + 1) / 2 * len(e) - .5).astype('float32'), ((y * o + 1) / 2 * len(e) - .5).astype('float32'), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) / 255.) ** 2.2; b = p.get('rimtex')
            if b is not None: e = e * (cv2.remap(b, (uv[..., 0] * b.shape[1] - .5).astype('float32'), (uv[..., 1] * b.shape[0] - .5).astype('float32'), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) / 255.) ** 2.2
            c = 255 * ((c / 255) ** 2.2 + e) ** (1 / 2.2)
        g = on & (R.z > Z); Z[g] = R.z[g]; I[g] = c[g]
        if own is not None: own[g] = i_
    return cv2.resize(I, (w_, h_), interpolation=cv2.INTER_AREA).clip(0, 255).astype('uint8')
def parts(O, a, expr, k, size, at):
    """部品ごとの単色の絵と、見えている部品 (画素相当, 名前, 色) を多い順に返す。1画素を 2×2 の点で調べ、深さと抜き型で隠れた点は数えない。画素相当 = 点の数 / 4。1画素に複数の部品がある時は、全体でいちばん小さい部品の色を置く（細い線が消えない）"""
    C = np.uint8([cv2.cvtColor(np.uint8([[[int(i * 180 / len(O)), (255, 150)[i % 2], (255, 170, 110)[i % 3]]]]), cv2.COLOR_HSV2BGR)[0, 0] for i in range(len(O))] + [(230, 241, 254)]); w, h = size; own = np.full((h * 2, w * 2), -1); render(O, a, expr, k, size, at=at, own=own); own[own < 0] = len(O); n = np.bincount(own.ravel(), minlength=len(O) + 1); n[-1] = own.size + 1
    q = own.reshape(h, 2, w, 2).transpose(0, 2, 1, 3).reshape(h, w, 4); I = C[np.take_along_axis(q, n[q].argmin(2)[..., None], 2)[..., 0]]; return I, [(n[i] / 4, O[i]['name'], tuple(int(v) for v in C[i])) for i in np.argsort(-n[:-1], kind='stable') if n[i]]
if __name__ == '__main__':
    W, out = sys.argv[1:3]; mode = sys.argv[3] if len(sys.argv) > 3 else 'compare'; O = pickle.load(open(W + '/head.pkl', 'rb'))['parts']; from concurrent.futures import ThreadPoolExecutor as TP
    if mode == 'compare':
        H = load(W); F, M, a = frames(H); A = [float(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else list(range(0, 360, 10)); L = list(TP(4).map(lambda q: render(O, q), A)); rows = []; c = 6 if len(A) > 6 else len(A); tip = json.dumps(H.get('hull', {})); y1 = int(np.load(W + '/hull.npz')['tip'] / H['scale']) + 8; sc = []
        for q, I in zip(A, L): f = F[int(np.abs((a - q + 180) % 360 - 180).argmin())]; d = np.abs(gb(f[:y1], 2) - gb(I[:y1], 2)).mean(2); m = cv2.dilate((np.abs(f[:y1].astype(int) - f[3, 3]).max(2) > 25).astype('uint8'), el(9)) > 0; sc.append(float(d[m].mean())); rows.append(np.vstack([f[:540], I[:540]]))
        s = .5 if len(A) > 6 else 1.; T = [cv2.resize(x, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) for x in rows]; cv2.imwrite(out, np.vstack([np.hstack(T[i:i + c]) for i in range(0, len(T) // c * c, c)]), [1, 90]); print('Color difference from video (0–255, lower is better)', {int(q): round(v, 1) for q, v in zip(A, sc)}, 'Mean', round(np.mean(sc), 1))
    elif mode in ('nose', 'eyes'):
        H = load(W); F, M, a = frames(H); m = H['marks']; sc = H['scale']; A = [float(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else [0, 8, 15, 25, 35, 45, 57, 65, 75, 90, 0, -8, -15, -25, -35, -45, -57, -65, -75, -90] if mode == 'nose' else [0, 20, 35, 45, 60, 75, 90, 0, -20, -35, -45, -60, -75, -90]; e = m['eyeInL'][0] - m['eyeInR'][0]; V = next(p['V'] for p in O if p['name'] == 'face')
        q = V[(np.abs(V[:, 0] + CX - (m['eyeInL'][0] + m['eyeInR'][0]) / 2) < e * .25) & (np.abs(V[:, 1] - m['nose_tip_y']) < e * .4)]; tip = q[q[:, 2].argmin()]; r = e * .55 / sc; g, up, dn = 4, 1.3, 1.1
        if mode == 'eyes': tip = np.mean([p['V'].mean(0) for p in O if p['name'] in ('irisL', 'irisR')], 0); r = (m['eyeOutL'][0] - m['eyeOutR'][0]) * .54 / sc; g, up, dn = 2.5, .48, .32
        def one(t):
            i = int(np.abs((a - t + 180) % 360 - 180).argmin()); b = np.radians(a[i]); cx, cy = tip[0] * np.cos(b) + tip[2] * np.sin(b), tip[1]; z = (int(2 * g * r), int((up + dn) * g * r)); c = cv2.warpAffine(F[i], np.float32([[g, 0, g * (r - (CX + cx) / sc)], [0, g, g * (r * up - cy / sc)]]), z, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); cv2.putText(c, f'{t:g}', (8, 26), 0, .8, (0, 0, 200), 2); return np.vstack([c, render(O, float(a[i]), size=z, k=g / sc, at=(cx - r * sc, cy - r * up * sc))])
        T = list(TP(4).map(one, A)); c = (10 if mode == 'nose' else 7) if len(A) > 10 else len(A); T += [np.zeros_like(T[0])] * (-len(T) % c); cv2.imwrite(out, np.vstack([np.hstack(T[i:i + c]) for i in range(0, len(T), c)]), [1, 92])
    elif mode == 'parts':
        A = [float(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else [0, 45, 90, 135, 180, -135, -90, -45]; x, y, w, h = [float(v) for v in sys.argv[5].split(',')] if len(sys.argv) > 5 else (0, 0, 1440, 1440); E = {sys.argv[6]: 1.} if len(sys.argv) > 6 else {}; k = 540 / h; z = (int(w * k), 540); P = (x - CX, y); L = list(TP(4).map(lambda a: (render(O, a, E, k, z, at=P),) + parts(O, a, E, k, z, P), A)); cols = []; print('visible px (2x2 samples / 4)')
        for a, (t, I, n) in zip(A, L):
            print(f'{a:g}', ', '.join(f'{b} {m:.2f}' for m, b, _ in n)); key = np.full((20 * len(O) + 8, z[0], 3), 255, 'uint8')
            for j, (m, b, c) in enumerate(n): cv2.rectangle(key, (6, 20 * j + 6), (24, 20 * j + 20), c, -1); cv2.putText(key, f'{b} {m:.2f} px', (30, 20 * j + 19), 0, .45, (0, 0, 0), 1, cv2.LINE_AA)
            cv2.putText(t, f'{a:g}', (8, 26), 0, .8, (0, 0, 200), 2); cols.append(np.vstack([t, I, key]))
        cv2.imwrite(out, np.hstack(cols), [1, 92])
    else:
        E = mode.split(','); A = [float(x) for x in (sys.argv[4] if len(sys.argv) > 4 else '0,30,-45').split(',')]; J = [(e, q) for q in A for e in E]; L = list(TP(4).map(lambda j: render(O, j[1], {} if j[0] == 'none' else {j[0]: 1.}, .5)[210:540, 170:550], J)); cv2.imwrite(out, np.vstack([np.hstack(L[i * len(E):(i + 1) * len(E)]) for i in range(len(A))]), [1, 92])
