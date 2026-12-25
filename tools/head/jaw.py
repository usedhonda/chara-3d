"""動画のコマから、手前のあごの線（あごの先→髪か耳たぶまで）をなぞり、高さごとに横と奥行きを解く。使い方: jaw.py 作業フォルダー（hair.py のあと、build.py の前）
始点は、build.py の既定のあごの角を各角度へ写した線なので、人が読む点はいらない。できる物: curves.json の "jawline" = {"L": [[横, 高さ, 奥], …], "R": …}（絵の画素、先から上へ。左右は別々）と、線をコマに重ねた jaw.jpg（赤 = なぞった線、緑 = 解いた線を写し戻した物）
合わない時は head.json の "jaw_line" に同じ形で書く。"jaw_line": false なら使わない"""
import sys; from common import *; from hull import frames; import build as B

def guess(h):
    """既定のあごの角の線（右側も左の形に折り返す）: 先→耳たぶ [横, 高さ, 奥]"""
    lobe = h.earbox()[2]; y = np.linspace(h.chin - 1, lobe, 120); return {g: h.surface(g * h.jang(y), y, h.back, h.chin) * [g, 1, 1] for g in (1, -1)}

def follow(F, a, s, P, sg, R, hi, lo):
    """1つの側の線を、コマごとになぞる。返す: [(角度, 横, 高さ, コマ番号)]（動画の画素、sg<0 は左右を返したコマ）"""
    o = []; c0 = (F.shape[2] - 1) / 2
    for i in np.flatnonzero((a * sg >= 14) & (a * sg <= 62)):
        t = float(a[i] * sg); I = F[i] if sg > 0 else F[i][:, ::-1]; G = gb(I, .8) @ LUM; r = np.clip(gb(I, 5.) @ LUM - G, 0, 40).astype('float32'); x = c0 + (P[:, 0] * np.cos(np.radians(t)) + P[:, 2] * np.sin(np.radians(t))) / s; y = P[:, 1] / s; e = int(x.argmax()); x = np.maximum.accumulate(x) + np.arange(len(x)) * 1e-6   # 耳の下で折り返す手前まで
        xs = np.arange(int(x[0]) + 4, int(x[e]) + 1); y0 = np.interp(xs, x[:e + 1], y[:e + 1]); D = np.arange(-R, R + .1, .5); q = lambda A, d: cv2.remap(A.astype('float32'), np.repeat(xs[:, None], len(D), 1).astype('float32'), (y0[:, None] + D[None] + d).astype('float32'), 1)
        if len(xs) < 14: continue
        C = np.where(q(G, -5) > .62 * hi + .38 * lo, q(r, 0), -4.) - .012 * D[None] ** 2 * (14 / R) ** 2; b = C[0].copy(); K = []   # 線 = まわりより暗く、すぐ上が肌
        for k in range(1, len(xs)):
            v = np.stack([np.roll(b, j) - abs(j) * .8 for j in (-2, -1, 0, 1, 2)]); v[:, [0, 1, -1, -2]] -= 5; j = v.argmax(0); K.append(j); b = v.max(0) + C[k]
        j = int(b.argmax()); p = [j]
        for k in range(len(xs) - 1, 0, -1): j = (j - (K[k - 1][j] - 2)) % len(D); p.append(j)
        p = np.array(p[::-1]); ok = (q(r, 0)[np.arange(len(xs)), p] > 3.) & (q(G, -5)[np.arange(len(xs)), p] > .55 * hi + .45 * lo); bad = np.flatnonzero(cv2.blur((~ok).astype('float32')[None], (7, 1))[0] > .8); n = bad[0] - 3 if len(bad) else len(xs)   # 髪に当たったら終わり
        if n > 12: o.append((t, xs[:n].astype(float), smooth1(y0[:n] + D[p[:n]], 1.5), i))
    return o

def solve(o, s, c0, chin, top, fx):
    """高さごとに奥行きを解く。横は、選ばれた正面の絵の線の上（fx(高さ)）に決めておき、横 = X*cos + Z*sin がどの角度でも合う Z を出す（外れたコマは軽くする）。返す: [横, 高さ, 奥, 使ったコマの数, ずれの中央値]（絵の画素。ずれだけ動画の画素）"""
    r = []
    for y in np.arange(chin / s - 4, top / s, -2.):
        c, b = [], []; X = float(fx(y * s)) / s
        for t, x, yy, _ in o:
            q = np.maximum.accumulate(-yy)
            if yy.max() >= y >= -q[-1]: c.append(np.radians(t)); b.append(np.interp(-y, q + np.arange(len(q)) * 1e-6, x) - c0 - X * np.cos(np.radians(t)))
        if len(b) < 5 or np.degrees(np.ptp(c)) < 14: continue
        A, b = np.sin(c), np.array(b); w = np.ones(len(b))
        for _ in range(15): Z = float((A * b * w).sum() / (A * A * w).sum()); e = np.abs(A * Z - b); w = 1 / np.maximum(e, .5)
        r.append([X * s, y * s, Z * s, len(b), np.median(e)])
    return np.array(r)

def tip(F, a, s, X, Z, chin, hi, lo):
    """あごの先: 各コマで、あごの線の一番低い所の横位置を読み、奥行きを解く。先は丸いので、線の下のはしのまわりを2次の曲線で合わせる"""
    c0 = (F.shape[2] - 1) / 2; O = []
    for i in np.flatnonzero((np.abs(a) >= 12) & (np.abs(a) <= 52))[::2]:
        t = np.radians(a[i]); c = c0 + (X * np.cos(t) + Z * np.sin(t)) / s; xs = np.arange(int(c) - 34, int(c) + 35); y = np.arange(chin / s - 26, chin / s + 7, .5); G = gb(F[i], .8) @ LUM; r = np.clip(gb(F[i], 5.) @ LUM - G, 0, 40); q = lambda A, d: cv2.remap(A.astype('float32'), np.repeat(xs[:, None], len(y), 1).astype('float32'), np.repeat((y + d)[None], len(xs), 0).astype('float32'), 1); D = np.where(q(G, -5) > .62 * hi + .38 * lo, q(r, 0), -6.); b = D[0].copy(); K = []
        for m in range(1, len(xs)): v = np.stack([np.roll(b, j) - abs(j) * .5 for j in range(-4, 5)]); v[:, [0, 1, 2, 3, -1, -2, -3, -4]] -= 9; j = v.argmax(0); K.append(j); b = v.max(0) + D[m]
        j = int(b.argmax()); p = [j]
        for m in range(len(xs) - 1, 0, -1): j = (j - (K[m - 1][j] - 4)) % len(y); p.append(j)
        yy = smooth1(y[np.array(p[::-1])], 1.5); m = int(yy.argmax()); w = np.abs(xs - xs[m]) < 12; e = np.polyfit(xs[w] - xs[m], yy[w], 2)
        if 8 < m < len(xs) - 9 and e[0] < -.002: O.append((np.sin(t), xs[m] - e[1] / (2 * e[0]) - c0 - X / s * np.cos(t)))
    if len(O) < 8: return Z
    A, b = np.array(O).T; w = np.ones(len(b))
    for _ in range(15): z = float((A * b * w).sum() / (A * A * w).sum()); e = np.abs(A * z - b); w = 1 / np.maximum(e, .5)
    print('chin tip depth', round(z * s, 1), 'default', round(Z, 1), 'frames', len(O), 'median error', round(float(np.median(e)), 2)); return z * s

def main(W):
    H = load(W); s = H['scale']; F, M, a = frames(H); a = (np.asarray(a, float) + 180) % 360 - 180; L = np.load(W + '/layers.npz'); hi, lo = L['skincol'] @ LUM, L['haircol'] @ LUM; c0 = (F.shape[2] - 1) / 2; C = curves(W); C.pop('jawline', None); json.dump(C, open(W + '/curves.json', 'w'))
    if H.get('jaw_corner', True) is False or 'jaw_line' in H: print('jaw line not traced: head.json sets', 'jaw_line' if 'jaw_line' in H else 'jaw_corner'); return
    h = B.Head(W); h.back = h.skull(np.load(W + '/hair.npz')); h.edge = True; top = h.table(); h.jang = lambda y, ph=1.: top(y); P = guess(h); y1 = top_(h); out = {}
    for g in (1, -1):
        p = P[g]
        for R in (18, 8): o = follow(F, a, s, p, g, R, hi, lo); S = solve(o, s, c0, h.chin, y1, lambda y: h.front(y, g) + g * h.fx); print('side', 'L' if g > 0 else 'R', 'reach', R, 'frames', len(o), 'heights', len(S), 'median error', round(float(np.median(S[:, 4])), 2) if len(S) else None); p = blend(p, S) if len(S) > 5 else p
        out[g] = o, S, p
    ja = np.array(C['jaw']); cx = float(ja[ja[:, 1].argmax(), 0] - CX); zt = float(h.surface([float(h.phi(cx, h.chin - 1))], [h.chin - 1], h.back, h.chin)[0, 2]); zt = tip(F, a, s, cx, zt, h.chin, hi, lo)
    J = {e: [[round(g * float(v[0]), 1), round(float(v[1]), 1), round(float(v[2]), 1)] for v in out[g][1] if v[4] < 3.2] for e, g in (('L', 1), ('R', -1))}
    if min(map(len, J.values())) >= 8: C['jawline'] = dict(J, tip=[round(cx, 1), round(h.chin - 1, 1), round(zt, 1)]); json.dump(C, open(W + '/curves.json', 'w')); print('jaw line written. heights:', {e: [v[0][1], v[-1][1]] for e, v in J.items()})
    else: print('JAW LINE NOT FOUND: heights solved', {e: len(v) for e, v in J.items()}, '- the default corner is used. Look at jaw.jpg; if the line is visible in the frames, write "jaw_line" in head.json')
    k = 3.4; r = []
    for g in (1, -1):
        o, S, p = out[g]; c = []
        for t in (20, 30, 40, 50):
            i = int(np.abs(a - g * t).argmin()); I = F[i] if g > 0 else F[i][:, ::-1]; q = np.radians(a[i] * g); x0 = int(c0 - np.sin(q) * 95 - 110); y0 = int(h.chin / s - 97); f = cv2.resize(I[y0:y0 + 140, x0:x0 + 230], None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC); d = lambda X, Y, col, w: cv2.polylines(f, [np.rint(np.c_[X - x0 + .5, Y - y0 + .5] * k * 8).astype(int)], False, col, w, cv2.LINE_AA, 3)
            for v in o:
                if v[3] == i: d(v[1], v[2], (0, 0, 255), 2)
            j = np.array(J['L' if g > 0 else 'R'])
            if len(j) > 1: d(c0 + (j[:, 0] * g * np.cos(q) + j[:, 2] * np.sin(q)) / s, j[:, 1] / s, (0, 170, 0), 1)
            cv2.putText(f, str(g * t), (8, 28), 0, .9, (0, 0, 255), 2); c.append(f)
        r.append(np.hstack(c))
    cv2.imwrite(W + '/jaw.jpg', np.vstack(r), [1, 90])

def top_(h):
    """線の上のはし: 耳たぶの付け根が見えていればその少し下、見えなければ耳たぶの高さ"""
    return float(h.ear['notch'][1] * h.ear['s'] + 22 * h.u) if h.ear is not None and 'notch' in h.ear and np.isfinite(h.ear['notch']).all() else h.earbox()[2]

def blend(p, S):
    """次の回の始点: 解けた高さは解いた線、その上は、つなぎ目のずれを残したまま既定の線"""
    y = p[:, 1]; o = np.argsort(S[:, 1]); q = p.copy()
    for k in (0, 2): d = np.interp(y, S[o, 1], smooth1(S[o, k], 1.5)) - p[:, k]; q[:, k] = p[:, k] + np.where(y < S[:, 1].min(), d[np.abs(y - S[:, 1].min()).argmin()], d) * SM((p[0, 1] - y) / 6.)
    return q
if __name__ == '__main__': main(sys.argv[1])
