"""頭の部品を、手元ですぐ絵にして確かめる。使い方: look.py 作業フォルダー 出力.jpg [compare | 表情名,表情名...] [角度,角度...]
compare: 36方向（10度おき）を、上に動画、下に作った頭で並べ、画素の差を測る"""
import sys, pickle; from common import *
from draw import View
from hull import frames
def render(O, a, expr=None, k=.5, size=720, bg=(230, 241, 254)):
    """奥から手前へではなく、部品ごとに深さを比べて描く。抜き型は 0.5 で切る"""
    n = size; Z = np.full((n, n), -1e9); I = np.zeros((n, n, 3), 'float32'); I[:] = bg; f = 2; N = n * f
    Z = np.full((N, N), -1e9); I = np.zeros((N, N, 3), 'float32'); I[:] = bg
    for p in O:
        V = p['V'].copy(); 
        for e, w in (expr or {}).items(): V = V + w * p.get('morph', {}).get(e, 0)
        R = View(V, p['T'], a, -CX, 0, k * f, N, N); on = R.on
        if not p.get('two'): T = p['T']; nr = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); r = np.radians(a); face = nr[:, 0] * np.sin(r) - nr[:, 2] * np.cos(r) > 0; T2 = T[face]; R = View(V, T2, a, -CX, 0, k * f, N, N); on = R.on
        if not on.any(): continue
        if p.get('tex') is not None:
            uv = R.get(p['UV']); t = p['tex']; q = (N // 2048 + 1); m = cv2.remap(t, (uv[..., 0] * t.shape[1] - .5).astype('float32'), (uv[..., 1] * t.shape[0] - .5).astype('float32'), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype('float32'); c = m[..., :3]
            if t.shape[2] > 3: on = on & (m[..., 3] > 127)
        else: c = np.broadcast_to(np.array(p['color'], 'float32'), (N, N, 3))
        g = on & (R.z > Z); Z[g] = R.z[g]; I[g] = c[g]
    return cv2.resize(I, (n, n), interpolation=cv2.INTER_AREA).clip(0, 255).astype('uint8')
if __name__ == '__main__':
    W, out = sys.argv[1:3]; mode = sys.argv[3] if len(sys.argv) > 3 else 'compare'; O = pickle.load(open(W + '/head.pkl', 'rb'))['parts']; from concurrent.futures import ThreadPoolExecutor as TP
    if mode == 'compare':
        H = load(W); F, M, a = frames(H); A = [float(x) for x in sys.argv[4].split(',')] if len(sys.argv) > 4 else list(range(0, 360, 10)); L = list(TP(4).map(lambda q: render(O, q), A)); rows = []; c = 6 if len(A) > 6 else len(A); tip = json.dumps(H.get('hull', {})); y1 = int(np.load(W + '/hull.npz')['tip'] / H['scale']) + 8; sc = []
        for q, I in zip(A, L): f = F[int(np.abs((a - q + 180) % 360 - 180).argmin())]; d = np.abs(gb(f[:y1], 2) - gb(I[:y1], 2)).mean(2); m = cv2.dilate((np.abs(f[:y1].astype(int) - f[3, 3]).max(2) > 25).astype('uint8'), el(9)) > 0; sc.append(float(d[m].mean())); rows.append(np.vstack([f[:540], I[:540]]))
        s = .5 if len(A) > 6 else 1.; T = [cv2.resize(x, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) for x in rows]; cv2.imwrite(out, np.vstack([np.hstack(T[i:i + c]) for i in range(0, len(T) // c * c, c)]), [1, 90]); print('Color difference from video (0–255, lower is better)', {int(q): round(v, 1) for q, v in zip(A, sc)}, 'Mean', round(np.mean(sc), 1))
    else:
        E = mode.split(','); A = [float(x) for x in (sys.argv[4] if len(sys.argv) > 4 else '0,30,-45').split(',')]; J = [(e, q) for q in A for e in E]; L = list(TP(4).map(lambda j: render(O, j[1], {} if j[0] == 'none' else {j[0]: 1.}, .5)[210:540, 170:550], J)); cv2.imwrite(out, np.vstack([np.hstack(L[i * len(E):(i + 1) * len(E)]) for i in range(len(A))]), [1, 92])
