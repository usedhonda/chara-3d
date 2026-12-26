"""短い髪・両耳・首を、一周動画から起こす。build.py が作った head.pkl の目・口を引き継ぎ、髪・耳・首と顔の側面を作り直す。
使い方: shell.py 作業フォルダー open   耳をなぞるための絵（open.jpg、ear_L.png、ear_R.png）を作る
        shell.py 作業フォルダー        head.json に "shell" があれば head.pkl を作り直す（run.sh の最後に動く。元は head-first.pkl に残す）
考え方: 各向きの真正面のコマの中央1列をつないだ「開いた絵」を、下地（顔の横・首）と髪の両方に貼る。同じ絵なので、髪のふちがずれても穴や段に見えない。
記入（head.json の "shell"）: ears = {"L": [[向き, 高さ], …], "R": …}（向き: 正面 0、本人の左が＋。高さ: 絵の画素）。ほかは空なら、動画・目印・髪と肌の色から計算する。計算した値は shell_auto.json に出る
refine = true で左右の耳を別々に測り、耳裏・あご・首の色と形を補正。省略時は従来の処理。
補正時、書くと自動の値に勝つもの（ふつうは書かない。板を見て、下の困りごとが出た時だけ1つずつ）:
  場所    ear_front, ear_back = {"L": 度, "R": 度} 耳の前と後ろのふち ／ hairline, sideburn, collar = 高さ ／ lim = [[度…], [高さ…]] この高さより下は髪にしない（まゆやひげが髪になる時）
  髪      long_hair = 1 か 0。うなじの髪がえりまで届くか（ログの hair reaches the collar が見た目と違う時に、まず直す。耳の後ろと襟足の作り方が変わる） ／ ear_slope = 耳の後ろで髪が頭から離れる坂の長さ。大きいほど頭にそう（髪が耳の後ろで棚のように出る時は上げ、やせる時は下げる） ／ slim = 額の角を細くする割合。0 で切る ／ fin_fade = 刈り上げの上に黒い棒が立つ時は下げる
  耳      ear_out = {"L": 画素, "R": …} 顔の横からの張り出し（ログの opens と同じ数） ／ behind_ear = 耳の後ろを写すコマの向き（ear_back から何度うしろか）
  顔と首  cheek_light = 正面の絵のほおが影で暗い時、正面のほおを明るくして横に合わせる割合（0〜1。0 なら横を暗くして合わせる） ／ jaw_snap = 0 であごの線を絵に寄せない ／ jaw_line = あごの線を消し終える向き ／ jaw_to = 正面の絵を使う向き（ほおの下） ／ line = 輪郭線の太さ。0 で足さない ／ neck_lim = [[度の大きさ…], [高さ…]] この高さより下は首の肌にしない（服の色が首に出る時）
座標は絵の画素。X = r sin 向き、Z = -r cos 向き"""
import sys, pickle, shutil; from concurrent.futures import ThreadPoolExecutor; from common import *
from hull import frames
from scipy.interpolate import griddata, LinearNDInterpolator, NearestNDInterpolator
from scipy.spatial import cKDTree
SW, SH = 3600, 1440; PH = (np.arange(SW) + .5) / SW * 360 - 180; YY = np.arange(SH)[:, None] + .5; AP = np.abs(PH)[None]
polar = lambda r, ph, y: np.stack(np.broadcast_arrays(r * np.sin(np.radians(ph)), y, -r * np.cos(np.radians(ph))), -1)
ang = lambda V: np.degrees(np.arctan2(V[..., 0], -V[..., 2]))
remap = lambda I, x, y, f=cv2.INTER_CUBIC: cv2.remap(I, x.astype('float32'), y.astype('float32'), f, borderMode=cv2.BORDER_REPLICATE)
at = lambda I, ph, y, f=cv2.INTER_LINEAR: remap(I, ((ph + 180) % 360) * SW / 360 - .5, y - .5, f)
bgr8 = lambda c, al=None: (c if al is None else np.dstack([c, al * 255])).clip(0, 255).astype('uint8')
uvgrid = lambda nv, nu: np.stack(np.broadcast_arrays(np.linspace(0, 1, nu)[None], np.linspace(0, 1, nv)[:, None]), -1).reshape(-1, 2)
per = lambda v, ph: np.where(np.asarray(ph) > 0, v['L'], v['R']) if isinstance(v, dict) else np.full(np.shape(ph), float(v))   # 左右で違う値。向きの符号で選ぶ
wrapblur = lambda q, s, m: cv2.GaussianBlur(np.pad(np.asarray(q, 'float32'), ((0, 0), (m, m)), mode='wrap'), (0, 0), sigmaX=s[0], sigmaY=s[1], borderType=cv2.BORDER_REPLICATE)[:, m:-m]
EAR0 = np.array([[.25, .16], [.40, .03], [.55, 0], [.72, .05], [.88, .16], [.98, .33], [1, .5], [.92, .66], [.76, .80], [.60, .90], [.42, .98], [.25, 1], [.10, .97], [0, .88], [.02, .75], [.10, .60], [.18, .42], [.20, .28]])   # 耳のだいたいの形（前→後ろ、上→下）
def grid(nv, nu): i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu - 1), indexing='ij'); p = (i * nu + j).ravel(); return np.concatenate([np.stack([p, p + nu, p + 1], 1), np.stack([p + 1, p + nu, p + nu + 1], 1)])

class Src:
    """材料: コマ、開いた絵、輪郭、髪と肌の色の見分け"""
    def __init__(s, W):
        s.H = H = load(W); s.F, s.M, s.a = frames(H); s.N, s.n, s.K = len(s.F), s.F.shape[2], H['scale']; L = np.load(W + '/layers.npz'); s.hc, s.sk, s.hair = L['haircol'], L['skincol'], L['hair'].astype('float32'); s.art = cv2.imread(W + '/art.png').astype('float32'); s.C = curves(W); s.u = s.C['unit']; h = np.load(W + '/hull.npz'); s.top, s.tip = float(h['top']), float(h['tip']); s.CF = H.get('shell') or {}
        m = H['marks']; s.ye = (m['irisL'][1] + m['irisR'][1]) / 2; s.chin = m['chin_y']; s.bg = np.median(s.F[0][:20, :20].reshape(-1, 3), 0).astype('float32'); b = [p for k in ('browL', 'browR') for p in m.get(k, [])]; s.brow = min([p[1] for p in b], default=s.ye - 60 * s.u); s.brow_x = max([abs(p[0] - CX) for p in b], default=190.)
        s.l0, s.l1 = float(s.hc @ LUM), float(s.sk @ LUM); s.r0 = float(s.hc[2] - s.hc[0]); s.r1 = max(float(s.sk[2] - s.sk[0]), s.r0 + 30)
    def fr(s, t): return int(np.abs((s.a - t + 180) % 360 - 180).argmin())
    def fl(s, c): return (c[..., :3] @ LUM - s.l0) / (s.l1 - s.l0)      # 明るさ: 髪 0、肌 1
    def fw(s, c): return (c[..., 2] - c[..., 0] - s.r0) / (s.r1 - s.r0)   # 赤み: 髪 0、肌 1
    def hairish(s, c): f = s.fl(c); return (f < s.CF.get('dark', .55)) & (s.fw(c) < .2 + .56 * f)
    def skinish(s, c): return (s.fl(c) > .45) & (s.fw(c) > .42)
    def sheet(s):
        S = np.zeros((SH, SW, 3), 'float32'); ys = YY / s.K - .5; r = s.CF.get('slit_r', 260.)
        for c in range(SW): i = s.fr(PH[c]); S[:, c] = remap(s.F[i], np.full((SH, 1), r * np.sin(np.radians(PH[c] - s.a[i])) / s.K + s.n / 2 - .5), ys)[:, 0]
        return S
    def shot(s, t, X, Y, Z):
        """向き t のコマ1枚を、立体の位置からそのまま写す。面が斜めで、開いた絵では引きのびる所に使う"""
        i = s.fr(t); q = np.radians(s.a[i]); return remap(s.F[i], (X * np.cos(q) + Z * np.sin(q)) / s.K + s.n / 2 - .5, Y / s.K - .5).astype('float32')
    def solids(s, step=3):
        """輪郭。白目や肌を背景と取りちがえないよう、中の穴は埋める"""
        ix = list(range(0, s.N, step)); B = np.zeros((len(ix), s.n, s.n), 'uint8')
        for j, i in enumerate(ix): q = cv2.morphologyEx(cv2.morphologyEx((np.abs(gb(s.F[i], .7) - s.bg).max(2) > 30).astype('uint8'), cv2.MORPH_CLOSE, el(5)), cv2.MORPH_OPEN, el(9)); q = biggest(q).astype('uint8'); cv2.drawContours(B[j], cv2.findContours(q, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], -1, 1, -1)
        return ix, B
    def edge(s, t, y):
        """向き t のコマの輪郭の左右の端（軸からの距離、絵の画素）を、高さ y（複数）で読む"""
        q = (np.abs(gb(s.F[s.fr(t)], .8) - s.bg).max(2) > 30).astype('uint8'); q = biggest(cv2.morphologyEx(q, cv2.MORPH_OPEN, el(5))); o = []
        for v in y: x = np.flatnonzero(q[int(np.clip(v / s.K, 0, s.n - 1))]); o.append((np.nan, np.nan) if not len(x) else (abs(x[0] - s.n / 2) * s.K, abs(x[-1] + 1 - s.n / 2) * s.K))
        return np.array(o)
    def skin_edge(s, t, y):
        """向き t のコマで、肌の見える左右の端（軸からの距離）。耳のまわりの髪は数えない"""
        q = cv2.morphologyEx(s.skinish(gb(s.F[s.fr(t)], 1.)).astype('uint8'), cv2.MORPH_OPEN, el(5)); o = []
        for v in y: x = np.flatnonzero(q[int(np.clip(v / s.K, 0, s.n - 1))]) - s.n / 2; o.append((abs(x[0]) * s.K + 5, abs(x[-1] + 1) * s.K + 5) if len(x) and x[0] < -40 and x[-1] > 40 else (np.nan, np.nan))
        return np.array(o)

def earbox(s):
    """耳のだいたいの場所。目の高さと顔の大きさから"""
    y0, y1 = s.ye - 62 * s.u, s.ye + 235 * s.u; return {q: [[g * (80 + 27 * x), y0 + (y1 - y0) * y] for x, y in EAR0] for q, g in (('L', 1), ('R', -1))}

def openboard(W, s):
    """耳をなぞる絵。目盛りは、横が向き（度）、縦が絵の高さ"""
    S = s.sheet(); E = s.CF.get('ears') or earbox(s); y0, y1 = int(s.ye - 190 * s.u), int(s.ye + 400 * s.u); known = 'ears' in s.CF
    I = bgr8(S); cv2.imwrite(W + '/open.jpg', cv2.resize(I, None, fx=.6, fy=.8, interpolation=cv2.INTER_AREA), [1, 92])
    for q, g in (('L', 1), ('R', -1)):
        a0, a1 = (62, 128) if g > 0 else (-128, -62); kx, ky = 18, 2.4; ph = a0 + (np.arange(int((a1 - a0) * kx)) + .5) / kx; y = y0 + (np.arange(int((y1 - y0) * ky)) + .5) / ky; P, Y = np.meshgrid(ph, y); J = bgr8(at(S, P, Y, cv2.INTER_CUBIC)); J = cv2.copyMakeBorder(J, 0, 40, 70, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        for d in range(int(np.ceil(a0 / 2) * 2), int(a1) + 1, 2):
            x = int((d - a0) * kx) + 70; b = d % 10 == 0; cv2.line(J, (x, 0), (x, len(y)), (200, 120, 0) if b else (225, 190, 150), 1); cv2.putText(J, str(d), (x - 14, len(y) + 26), 0, .5 if b else .38, (0, 0, 0), 1, cv2.LINE_AA)
        for v in range(int(np.ceil(y0 / 20) * 20), y1, 20): z = int((v - y0) * ky); b = v % 100 == 0; cv2.line(J, (70, z), (J.shape[1], z), (200, 120, 0) if b else (225, 190, 150), 1); cv2.putText(J, str(v), (6, z + 5), 0, .55 if b else .42, (0, 0, 0), 1, cv2.LINE_AA)
        p = np.array([[(x - a0) * kx + 70, (v - y0) * ky] for x, v in E[q]]); cv2.polylines(J, [np.int32(p)], True, (0, 0, 230) if known else (0, 170, 0), 2, cv2.LINE_AA); cv2.imwrite(W + f'/ear_{q}.png', J)
    print('Trace each ear in ear_L.png and ear_R.png: 12-20 points as [angle, height], once around.', 'Red = your current trace.' if known else 'Green = a rough guess of the size only, not a trace.'); print('open: done')

def auto(s, E):
    """人が書かなければ、動画から計算する値"""
    c = dict(ear_top=min(p[1] for q in E.values() for p in q), ear_low=max(p[1] for q in E.values() for p in q), ear_front=min(abs(p[0]) for q in E.values() for p in q), ear_back=max(abs(p[0]) for q in E.values() for p in q)); hy = []; t0 = int(s.top) + 70
    for x in range(-110, 111, 10): v = cv2.erode((s.hair[t0:int(s.ye), int(CX + x)] < .5).astype('uint8'), np.ones((40, 1), 'uint8'), anchor=(0, 0)); v = np.flatnonzero(v); hy += [t0 + v[0]] if len(v) else []
    c['hairline'] = float(np.percentile(hy, 25)) if hy else s.brow - 60             # 額の髪のはえぎわ。細いつやの白は数えない
    c['sideburn'] = c['ear_low'] - 20.                                              # もみあげの下のはし
    y = np.arange(c['ear_low'] + 40, min(s.chin + 220, SH - 8), 4.); b = np.nanmean([s.edge(90, y)[:, 1], s.edge(-90, y)[:, 0]], 0); f = np.nanmean([s.edge(90, y)[:, 0], s.edge(-90, y)[:, 1]], 0); w = np.nanmean([s.edge(0, y).mean(1), s.edge(180, y).mean(1)], 0)
    q = s.skinish(gb(s.F[s.fr(0)], 1.)); k = []   # 首の横幅: 正面のコマで、肌の見える幅。髪が首にかかっていても読める
    for v in y[y < s.chin + 110]: z = np.flatnonzero(q[int(v / s.K)]); k += [(z[-1] - z[0]) / 2 * s.K] if len(z) > 40 else []
    nx = min(float(np.nanmin(w)), float(np.percentile(k, 5)) if k else 1e3); n0 = y > s.tip - 80; d = b[n0] - np.minimum.accumulate(np.where(np.isfinite(b[n0]), b[n0], 1e3)); g = np.flatnonzero(d > 14); c['collar'] = float(min(y[n0][g[0]] - 10 if len(g) else 1e9, s.tip))   # えり: うなじで、背中側がまた外へ出はじめる高さ
    c['neck'] = [round(v, 1) for v in (nx, float(np.nanmedian(f[(y > s.chin + 24) & (y < s.chin + 70)])), min(float(np.nanmin(b)), 1.2 * nx))]
    own = {k: v for k, v in s.CF.items() if k != 'ears'}
    if own.get('refine'):
        for key, bound in (('ear_front', min), ('ear_back', max)):
            edges = {side: float(bound(abs(p[0]) for p in points)) for side, points in E.items()}
            override = own.get(key, {})
            if isinstance(override, dict):
                own[key] = edges | {side: abs(float(v)) for side, v in override.items()}
            else:
                own[key] = dict.fromkeys('LR', abs(float(override)))
    return c | own


def ear_traces(ears):
    traces = {}
    for side, sign in [('L', 1), ('R', -1)]:
        p = np.asarray(ears.get(side, []), float)
        if (p.ndim != 2 or p.shape[1] != 2 or len(p) < 3 or not np.isfinite(p).all()
                or not (sign * p[:, 0] > 0).all() or (np.ptp(p, axis=0) == 0).any()):
            raise SystemExit(f'shell: check ears.{side}. Trace the full ear with '
                             f'{"positive" if sign == 1 else "negative"} angles.')
        traces[side] = p
    return traces


def refine_face(s, c, parts, face, S):
    g_ = c.get
    # ---- 額の角: 輪郭は髪をふくむので、広くなりすぎる。髪のはえぎわを正面の絵（横位置）と開いた絵（向き）の両方で読み、軸からの距離を出して合わせる
    rows = np.arange(c['hairline'] + 24, s.brow - 4, 8.); hs = s.hairish(gb(S, 1.)).astype('float32'); hs = cv2.blur(hs, (25, 5)); ha = cv2.blur(s.hair, (15, 5)); f_ = []
    for y in rows:
        for g in (1, -1):
            x = np.arange(60, 330); q = ha[int(y), (CX + g * x).astype(int)] > .6; p = np.arange(15, 75, .1); k = hs[int(y), ((g * p + 180) * SW / 360).astype(int)] > .6
            if q.any() and k.any(): x, p = float(x[q.argmax()]), float(p[k.argmax()]); m = (np.abs(ang(face['V']) - g * p) < 4) & (np.abs(face['V'][:, 1] - y) < 14); f_ += [x / np.sin(np.radians(p)) / np.hypot(face['V'][m, 0], face['V'][m, 2]).mean()] if m.any() else []
    slim = g_('slim', float(np.clip(1 - np.median(f_), 0, .16)) if len(f_) > 6 else 0.); print('forehead corners: slimmer by', round(slim * 100, 1), '%', '(read', np.round(np.percentile(f_, [20, 50, 80]), 2).tolist() if f_ else None, ')')
    for p in parts:
        if p['name'] in ('face', 'line_face', 'line_jaw', 'under_jaw'): v = p['V']; q = np.abs(ang(v)); k = 1 - slim * SM((q - 34) / 12) * SM((86 - q) / 22) * SM((v[:, 1] - c['hairline'] + 65) / 70) * SM((s.brow + 50 - v[:, 1]) / 75); p['V'] = v * np.stack([k, k * 0 + 1, k], 1)

    # ---- あごの線: 正面の絵の濃い線をたどり、段のある所を寄せる。まわりの面もいっしょに動かす
    lj = next((p for p in parts if p['name'] == 'line_jaw'), None); jc = None if lj is None else lj['V'].reshape(-1, 8, 3).mean(1)
    if lj is not None and len(jc) >= 6 and (jc[:, 2] < -60).any() and g_('jaw_snap', 1):
        x = np.arange(-200, 201, 2); o = np.argsort(jc[:, 0]); fr_ = jc[o][jc[o, 2] < -60]; j0 = np.interp(x, fr_[:, 0], fr_[:, 1]); j0 = smooth1(j0, 9.); dy = np.arange(-36, 37); D = remap(s.fl(gb(s.art, 1.2)).astype('float32'), np.broadcast_to(x + CX, (73, 201)), j0 + dy[:, None], cv2.INTER_LINEAR).clip(0, 1); L = D[:, 0].copy(); B_ = []
        for k in range(1, 201): m = np.stack([np.r_[np.full(max(-e, 0), 1e6), L[max(e, 0):73 + min(e, 0)], np.full(max(e, 0), 1e6)] + .02 * abs(e) for e in range(-4, 5)]); b = m.argmin(0); B_.append(b - 4); L = m.min(0) + D[:, k]
        k = int(L.argmin()); path = [k]
        for b in B_[::-1]: k = int(np.clip(k + b[k], 0, 72)); path.append(k)
        path = np.array(path[::-1]); dark = D[path, np.arange(201)]; up = D[np.clip(path - 14, 0, 72), np.arange(201)]; ok = cv2.erode((cv2.blur(((dark < .4) & (up - dark > .3)).astype('float32')[None], (21, 1))[0] > .7).astype('uint8')[None], np.ones((1, 5), 'uint8'))[0] > 0; run = np.flatnonzero(ok); print('jaw line: found over', len(run) * 2, 'px, moved by up to', end=' ')
        if len(run) > 90:
            q = np.c_[x, j0 + smooth1(dy[path], 1.5)][ok]; dd, k = cKDTree(q).query(jc[:, :2]); mv = np.where(((k > 2) & (k < len(q) - 3) & (dd < 40) & (jc[:, 2] < -40))[:, None], q[k] - jc[:, :2], 0); mv = cv2.GaussianBlur(mv.astype('float32').reshape(-1, 1, 2), (0, 0), sigmaX=.1, sigmaY=4.).reshape(-1, 2); T_ = cKDTree(jc[:, :2]); print(round(float(np.abs(mv).max()), 1))
            for p in parts:
                if p['name'] in ('face', 'line_face', 'line_jaw', 'under_jaw'): v = p['V']; d, k = T_.query(v[:, :2], k=6); w = 1 / (d + 2) ** 2; w /= w.sum(1, keepdims=True); v = v.copy(); v[:, :2] += (mv[k] * w[..., None]).sum(1) * (SM(1 - d[:, 0] / 90) * SM((-v[:, 2] - 20) / 80))[:, None]; p['V'] = v
        else: print('0 (line too faint; kept)')

    return lj


def main(W):
    CF = load(W).get('shell') or {}
    if not CF: print('shell: not used (no "shell" in head.json)'); return
    if 'ears' not in CF: raise SystemExit('shell: "ears" is missing in head.json. Run: shell.py WORK open, then trace both ears')
    refine = CF.get('refine', False)
    EAR = ear_traces(CF['ears'])
    s = Src(W)
    c = auto(s, EAR)
    if not np.isfinite(c['neck']).all():
        raise SystemExit('shell: cannot measure neck. Set shell.neck to [half width, front, back].')
    with open(W + '/shell_auto.json', 'w') as out:
        json.dump(c, out, indent=1)
    print('shell values', {k: np.round(v, 1).tolist() for k, v in c.items() if not isinstance(v, (dict, bool, str))})
    g_ = c.get
    K, n, N, F, a = s.K, s.n, s.N, s.F, s.a
    et, eb = c['ear_top'], c['ear_low']
    if os.path.exists(W + '/head.pkl') and 'shell' not in (HP := pickle.load(open(W + '/head.pkl', 'rb'))): shutil.copy(W + '/head.pkl', W + '/head-first.pkl')
    else: HP = pickle.load(open(W + '/head-first.pkl', 'rb'))
    parts = HP['parts']; face = next(p for p in parts if p['name'] == 'face'); S = s.sheet(); hc = np.float32(s.hc)
    earm = np.zeros((SH, SW), 'uint8'); [cv2.fillPoly(earm, [np.int32(np.c_[(p[:, 0] + 180) * SW / 360, p[:, 1]])], 1) for p in EAR.values()]; earw = cv2.dilate(earm, el(13))

    # ---- 髪の抜き型 A（開いた絵の上）。まゆ・目・ひげは、向きごとの下限で外す
    if refine:
        bx = np.degrees(np.arcsin(min(s.brow_x / 300., .9))); eF, eB = per(c['ear_front'], PH), per(c['ear_back'], PH); eM = eB - 8   # 耳の後ろのふちは、左右で10度以上ちがうことがある。eM より後ろの髪は、色だけで決める
        lim = np.interp(AP[0], *CF['lim']) if 'lim' in CF else np.select([AP[0] < bx + 6, AP[0] < eF + 2, AP[0] < eM], [np.interp(AP[0], [bx, bx + 6], [s.brow - 40, s.brow - 24]), np.interp(AP[0], [bx + 6, bx + 18], [s.brow - 24, c['sideburn']]), et + 50.], 1000.); lim = lim[None]
    else:
        bx = np.degrees(np.arcsin(min(s.brow_x / 300., .9))); lim = np.interp(AP[0], *g_('lim', [[0, bx, bx + 6, bx + 18, c['ear_front'] - 6, c['ear_front'] + 2, c['ear_back'] - 8, c['ear_back'] + 1, c['ear_back'] + 5, 180], [s.brow - 40, s.brow - 40, s.brow - 24, c['sideburn'], c['sideburn'], et + 60, et + 40, eb, 1000, 1000]]))[None]
    side_all = s.top + .51 * (et - s.top); hx = np.arange(-250, 251, 10); t0 = int(s.top) + 70; he = []
    for x in hx: v = np.flatnonzero(cv2.erode((s.hair[t0:int(s.ye), int(CX + x)] < .5).astype('uint8'), np.ones((40, 1), 'uint8'), anchor=(0, 0))); he.append(min(t0 + v[0], c['hairline'] + 60) if len(v) else c['hairline'])
    he = cv2.erode(np.float32(he)[None], np.ones((1, 5), 'uint8'))[0]; q = 285 * np.sin(np.radians(PH)); lid = np.where(np.abs(PH) < 60, np.interp(q, hx, smooth1(he, 1.)) - g_('hairline_free', 26), 1e3); lid = np.minimum(lid, side_all); lid = smooth1(lid, 12.)[None]   # 額のはえぎわ（横位置ごと）。毛先の形は絵の抜き型にまかせ、ここより上だけを必ず髪にする
    if refine:
        raw = (s.hairish(gb(S, 1.)) & (YY < lim) & (earw == 0)) | (YY < lid); raw &= cv2.dilate(biggest(cv2.dilate(raw.astype('uint8'), el(9))).astype('uint8'), el(3)) > 0; solid = cv2.morphologyEx(raw.astype('uint8'), cv2.MORPH_CLOSE, el(27)) * (YY < lim) * (earm == 0)
        A = np.maximum(gb(raw, .8), cv2.erode(solid, el(9)).astype('float32') * (YY < eb + 86) * ((AP < bx + 14) | (AP > eM[None]) | (YY < et + 24))); core = cv2.morphologyEx(solid.astype('uint8'), cv2.MORPH_OPEN, el(31))   # 盛り上げるのは、まとまった髪だけ
        reach = float((A[int(c['collar'] - 14), (AP[0] > 135)] > .5).mean()); long_ = bool(g_('long_hair', reach > .27)); slope = g_('ear_slope', 6. if long_ else 26.); print('hair reaches the collar:', long_, f'(read {reach:.2f})')   # 髪がえりまで届くか。長い髪は耳の後ろで本当にふくらみ、短い髪は頭にそう
    else:
        raw = (s.hairish(gb(S, 1.)) & (YY < lim) & (earw == 0)) | (YY < lid); solid = cv2.morphologyEx(raw.astype('uint8'), cv2.MORPH_CLOSE, el(27)) * (YY < lim) * (earm == 0)
        A = np.maximum(gb(raw, .8), cv2.erode(solid, el(9)).astype('float32') * (YY < eb + 86) * ((AP < 52) | (AP > 100) | (YY < et + 24))); core = cv2.morphologyEx(solid.astype('uint8'), cv2.MORPH_OPEN, el(31))   # 盛り上げるのは、まとまった髪だけ
    dist = cv2.distanceTransform(cv2.copyMakeBorder(cv2.resize(core, (1440, SH), interpolation=cv2.INTER_NEAREST), 0, 0, 200, 200, cv2.BORDER_WRAP), cv2.DIST_L2, 5)[:, 200:-200] / 4.2; dist = cv2.resize(dist, (SW, SH))   # およそ「度」

    if refine:
        lj = refine_face(s, c, parts, face, S)

    # ---- ほお: 斜めで奥に見えるほおが動画の輪郭に届かない時だけ、外へ出す。正面から見た幅は変えない
    ix, body = s.solids(); yc = np.arange(s.ye - 57, s.chin - 27, 10.); pc = np.arange(-90, 91, 3.); rr = np.arange(120, 380, 1.); RC = np.full((len(yc), 61), 1e3)
    for j, i in enumerate(ix):
        q = np.sin(np.radians(pc - a[i])); h = np.abs(q) > .8
        if h.any(): z = cv2.remap(body[j], (q[h][:, None, None] * rr[None, None] / K + n / 2).repeat(len(yc), 1).reshape(-1, len(rr)).astype('float32'), np.broadcast_to(yc[None, :, None] / K, (h.sum(), len(yc), len(rr))).reshape(-1, len(rr)).astype('float32'), cv2.INTER_NEAREST).reshape(h.sum(), len(yc), -1) > 0; RC[:, h] = np.minimum(RC[:, h], np.where(z.all(2), 1e3, rr[(~z).argmax(2)]).T)
    RC = gb(cv2.medianBlur(RC.astype('float32'), 5), 1.5); xlo, xhi = (np.array([f([*face['V'][np.abs(face['V'][:, 1] - y) < 9, 0], 0]) for y in yc]) for f in (np.min, np.max)); most = 1.
    for p in parts:
        if p['name'] not in ('face', 'line_face', 'line_jaw', 'under_jaw') or not g_('cheek', 1): continue
        v = p['V']; q = ang(v); r = np.hypot(v[:, 0], v[:, 2]); t = remap(RC, (q[:, None] + 90) / 3, (v[:, 1, None] - yc[0]) / 10, cv2.INTER_LINEAR)[:, 0]; k = SM((np.abs(q) - 34) / 14) * SM((84 - np.abs(q)) / 14) * SM((v[:, 1] - s.ye + 37) / 50) * SM((s.chin - 28 - v[:, 1]) / 70); f = 1 + k * g_('cheek', 1) * (np.clip((t - g_('cheek_slack', 6.)) / np.maximum(r, 1), 1., 1.12) - 1); most = max(most, f.max()); X = v[:, 0] * f; Xc = np.where(X > 0, np.minimum(X, np.maximum(np.interp(v[:, 1], yc, xhi), v[:, 0]) + 2), np.maximum(X, np.minimum(np.interp(v[:, 1], yc, xlo), v[:, 0]) - 2)); w = SM((v[:, 1] - s.ye - 93) / 70); p['V'] = np.stack([Xc * w + X * (1 - w), v[:, 1], v[:, 2] * f], 1)
    print('cheek moved outward by up to', round(100 * (most - 1), 1), '%')

    # ---- 下地の半径: 顔の面 と 首の筒
    if refine:
        fv = face['V']; fph = ang(fv); jc = None if lj is None else lj['V'].reshape(-1, 8, 3).mean(1)
        def jaw_y(ph):
            """あごの線の高さ（向きごと）。線のない所は、耳たぶの下まで結ぶ"""
            if jc is None or not (np.abs(ang(jc)) < 60).any(): return np.interp(np.abs(ph), [0, 40, 70], [s.chin, s.chin - 50, eb])
            q = ang(jc); k = np.abs(q) < 60; o = np.argsort(q[k]); return np.interp(ph, np.r_[-c['ear_front']['R'], q[k][o], c['ear_front']['L']], np.r_[eb, smooth1(jc[k][o, 1], 3.), eb])
        frad = np.hypot(fv[:, 0], fv[:, 2]); wx = np.r_[fph - 360, fph, fph + 360]; wy = np.r_[fv[:, 1], fv[:, 1], fv[:, 1]] / 4.2; wr = np.r_[frad, frad, frad]; Fr = LinearNDInterpolator(np.c_[wx, wy], wr); NX, NF, NB = c['neck']; NI = g_('neck_in', 14.)
    else:
        fv = face['V']; fph = ang(fv); frad = np.hypot(fv[:, 0], fv[:, 2]); wx = np.r_[fph - 360, fph, fph + 360]; wy = np.r_[fv[:, 1], fv[:, 1], fv[:, 1]] / 4.2; wr = np.r_[frad, frad, frad]; NX, NF, NB = c['neck']; NI = g_('neck_in', 14.)
    def neck_r(ph, y): p = np.radians(ph); d = np.where(np.cos(p) > 0, NF + .16 * np.clip(y - s.chin, 0, None), NB); return 1 / np.sqrt((np.sin(p) / NX) ** 2 + (np.cos(p) / d) ** 2)
    if refine:
        rim = np.array([fv[(fph * g > per(c['ear_back'], g) + 6) & (fph * g < 165) & (fv[:, 1] < eb), 1].max(initial=eb - 70) for g in (1, -1)]) - 55; print('back skin of the head ends at', rim.round())   # 頭の面は、耳の後ろの下はしで内へ丸まる。丸まり始める高さ
        def base_r(ph, y):
            f = lambda e, d: (lambda q, w: q * (1 - w) + neck_r(ph, y) * w)(np.nan_to_num(Fr(ph, np.clip(y, fv[:, 1].min() + 11, e) / 4.2), nan=250.), SM((y - e) / d)); r = np.where(np.asarray(ph) > 0, *rim); w = SM((np.abs(ph) - per(c['ear_back'], ph) + 2) / 10); return f(eb - 20, 110) * (1 - w) + f(r, eb + 90 - r) * w
        def neck_s(ph, y):
            """首の筒の面。上は頭の中へすぼめて、ふちを見せない。耳の後ろだけは、頭の面の下のふちへつなぐ"""
            q = (neck_r(ph, y) - NI * SM((eb + 120 - y) / 30)) * (1 - .32 * SM((eb + 25 - y) / 85)); w = SM((np.abs(ph) - per(c['ear_back'], ph) + 2) / 10); return q * (1 - w) + np.maximum(q, base_r(ph, y) - 2 - 14 * SM((np.where(np.asarray(ph) > 0, *rim) + 16 - y) / 24)) * w
    else:
        def base_r(ph, y): q = np.nan_to_num(griddata((wx, wy), wr, (ph, np.clip(y, fv[:, 1].min() + 11, eb - 20) / 4.2), method='linear'), nan=250.); w = SM((y - eb + 20) / 110); return q * (1 - w) + neck_r(ph, y) * w

    # ---- 髪の面: 全コマの輪郭からけずった外形。生えぎわでは下地に寄せる
    YC = s.top + .64 * (et - s.top); YB, NT = c['collar'] + 120, 240; TH = np.arange(-180, 180, 360 / NT); E1 = np.linspace(-89.9, 0, 38); YL = np.linspace(YC, YB, 72)[1:]; E = np.radians(np.r_[E1, 0 * YL]); Y0 = np.r_[E1 * 0 + YC, YL]; NV = len(E); RR = np.arange(20, 460, 1.5); R = np.full((NV, NT, len(ix)), 1e3, 'float32')
    def carve(j):
        i = ix[j]
        for v in range(NV): q = np.sin(np.radians(TH - a[i])) * np.cos(E[v]); x = q[:, None] * RR / K + n / 2; m = cv2.remap(body[j], x.astype('float32'), np.broadcast_to((Y0[v] + np.sin(E[v]) * RR[None]) / K, x.shape).astype('float32'), cv2.INTER_NEAREST, borderValue=0) > 0; R[v, :, j] = np.where(m.all(1) | ((np.abs(q) < .25) & (E[v] > -1)), 1e3, RR[(~m).argmax(1)])
    with ThreadPoolExecutor(4) as pool: list(pool.map(carve, range(len(ix))))   # コマごとに分けて同時に削る
    Rs = np.sort(R, 2); cnt = (Rs < 1e3).sum(2); hi = np.take_along_axis(Rs, np.clip((cnt * g_('crown_q', .5)).astype(int), 2, None)[..., None], 2)[..., 0]; hi = np.where(hi > 900, Rs[..., 2], hi); kc = SM((-E - np.radians(50)) / np.radians(20))[:, None]; R = Rs[..., 2] * (1 - kc) + hi * kc   # てっぺんの高さはコマごとに少し違う。いちばん低いコマに合わせると平らになるので、中ほどにする
    R = np.pad(R, ((0, 0), (NT, NT)), mode='wrap').astype('float32'); R = cv2.GaussianBlur(cv2.medianBlur(R, 5), (0, 0), sigmaX=2., sigmaY=1.4, borderType=cv2.BORDER_REPLICATE)[:, NT:2 * NT].astype(float) - g_('shrink', 3); k = int(np.argmin(np.abs(Y0 - c['collar']))); R[k:] = R[k] + (np.arange(NV - k) * .8)[:, None]   # えりから下は、髪の外形が読めない
    if refine:
        hullR = R.copy(); Yg = Y0[:, None] + R * np.sin(E)[:, None]; Tg = np.broadcast_to(TH[None], R.shape); ap = np.abs(Tg); em = per(c['ear_back'], Tg) - 10; B = np.maximum(base_r(Tg, Yg), np.where(ap > em, neck_s(Tg, Yg), 0)) + 5
        tw = np.where(ap > em, np.interp(Yg, [et - 40, et + 30, eb - 40, eb + 70], [9., slope, slope, 9.]), np.interp(Yg, [et - 150, et - 30], [6., 15.])); lift = np.where(Yg < np.interp(TH, PH, lid[0])[None], 1., SM(at(dist, Tg, Yg) / tw)); lift = wrapblur(lift, (.8, .8), NT); Bd = np.where(E[:, None] > -.7, B / np.cos(np.maximum(E, -.7))[:, None], R); R = np.where(E[:, None] < -.02, R, np.maximum(Bd, R)) * lift + Bd * (1 - lift); R[0] = R[0].mean(); Rf = R
        def back(C, X, Y, Z, ph, al=None, low=50):
            """耳の後ろ: 面が後ろを向いていて、開いた絵では横に引きのびる。少し後ろから見たコマ1枚を写す"""
            for g in (1, -1):
                b = float(per(c['ear_back'], g)); t = b + g_('behind_ear', 18.); q = ph * g; w = (SM((q - b - (1 if al is not None else 8)) / 6) * SM((t + 6 - q) / 10) * SM((Y - et) / 50) * SM((c['collar'] + low - Y) / 20)).astype('float32')
                if w.max() <= 0: continue
                p = s.shot(g * t, X, Y, Z); C = C * (1 - w[..., None]) + p * w[..., None]
                if al is not None: h = s.hairish(gb(p, 1.)).astype('uint8'); k = cv2.morphologyEx(cv2.morphologyEx(h, cv2.MORPH_CLOSE, el(15)), cv2.MORPH_OPEN, el(9)); al = al * (1 - w) + w * np.maximum(gb(cv2.erode(k, el(5)), 2.), gb(s.hairish(p), .8) * (cv2.dilate(k, el(9)) > 0))
            return C if al is None else (C, al)
        def wall(C, X, Y, Z, ph, nm):
            """髪の面が耳の後ろで外へ立ち上がる所は、前を向く。前寄りのコマで、耳のすぐ後ろに見えている髪を写す"""
            q = np.degrees(np.arctan2(nm[..., 0], -nm[..., 2]))
            for g in (1, -1):
                b = float(per(c['ear_back'], g)); w = SM((ph * g - q * g - 18) / 16) * SM((ph * g - b + 12) / 6) * SM((165 - ph * g) / 10) * SM((Y - et) / 40) * SM((c['collar'] - Y) / 20)
                for t in (b - 12, b - 32): p = s.shot(g * t, X, Y, Z); h = cv2.morphologyEx(cv2.morphologyEx((s.hairish(gb(p, 1.)) & (np.abs(p - s.bg).max(2) > 70)).astype('uint8'), cv2.MORPH_CLOSE, el(15)), cv2.MORPH_OPEN, el(15)); k = gb(w * cv2.erode(h, el(7)), 3.)[..., None]; C = C * (1 - k) + p * k
            return C
    else:
        hullR = R.copy(); Yg = Y0[:, None] + R * np.sin(E)[:, None]; Tg = np.broadcast_to(TH[None], R.shape); ap = np.abs(Tg); B = base_r(Tg, Yg) + 5; B = np.where((ap > 95) & (Yg > eb - 60), np.maximum(B, neck_r(Tg, Yg) - NI + 4), B)
        tw = np.where(ap > 97, np.interp(Yg, [eb - 14, eb + 46], [3., 9.]), np.interp(Yg, [et - 150, et - 30], [6., 15.])); lift = np.where(Yg < np.interp(TH, PH, lid[0])[None], 1., SM(at(dist, Tg, Yg) / tw)); lift = wrapblur(lift, (.8, .8), NT); Bd = np.where(E[:, None] > -.7, B / np.cos(np.maximum(E, -.7))[:, None], R); R = np.where(E[:, None] < -.02, R, np.maximum(Bd, R)) * lift + Bd * (1 - lift); R[0] = R[0].mean()
    P = np.stack([R * np.cos(E)[:, None] * np.sin(np.radians(TH)), Y0[:, None] + R * np.sin(E)[:, None], -R * np.cos(E)[:, None] * np.cos(np.radians(TH))], -1); Pw = np.concatenate([P, P[:, :1]], 1)
    TW, THt = 4096, 2400; U = (np.arange(TW) + .5) / TW * 360 - 180; Pf = cv2.remap(Pw.astype('float32'), np.broadcast_to(((U + 180) / 360 * NT)[None], (THt, TW)).astype('float32'), np.broadcast_to(np.linspace(0, NV - 1, THt)[:, None], (THt, TW)).astype('float32'), cv2.INTER_LINEAR); Yp = Pf[..., 1]; Ug = np.broadcast_to(U[None], Yp.shape)
    g = gb(S, .8); bad = (YY < et - 117) & ((np.abs(g - s.bg).max(2) < 70) | (s.fl(g) > .82)) & ((AP > 45) | (YY < s.top + 80)); Sh = np.where(bad[..., None], hc, S); yt = np.minimum(s.top + 120, (s.top + np.interp(U, PH, lid[0]) - 8) / 2)[None]; C = at(Sh.astype('float32'), Ug, np.where(Yp < yt, 2 * yt - Yp, Yp), cv2.INTER_CUBIC)   # てっぺんは真横から見えないので、少し下の束を折り返す
    A2 = at(A.astype('float32'), Ug, Yp); lu = np.interp(U, PH, lid[0])[None]; A2 = np.where(Yp < lu, 1, A2); nm = np.cross(np.gradient(Pf, axis=1), np.gradient(Pf, axis=0)); nm /= np.linalg.norm(nm, axis=2, keepdims=True) + 1e-6
    if refine:
        wa = SM((np.abs(gb(nm, 6)[..., 2]) - .5) / .2) * SM((g_('front_hair', 46) - np.abs(U)[None]) / 8) * SM((Yp - s.top - 55) / 40) * SM((et + 40 - Yp) / 40); hm = remap(biggest(s.hair > .5).astype('float32') * s.hair, Pf[..., 0] + CX, Yp, cv2.INTER_LINEAR); C = C * (1 - wa[..., None]) + remap(s.art, Pf[..., 0] + CX, Yp) * wa[..., None]; A2 = A2 * (1 - wa) + hm * wa   # 正面は、正面の絵のまま
        nk = gb(nm, 9); nk *= np.sign((nk * (Pf - [0, 600, 0])).sum()); C = wall(C, *Pf.transpose(2, 0, 1), Ug, nk); C, A2 = back(C, *Pf.transpose(2, 0, 1), Ug, A2)
        op = cv2.dilate(cv2.morphologyEx((A2 > .5).astype('uint8'), cv2.MORPH_OPEN, el(15)), el(5)); A2 = np.where(Yp > c['collar'] - (40 if long_ else 8), A2 * op, A2); q = gb((s.fl(gb(C, 1.)) > .5) & (Yp > c['collar'] - 50) & long_, 2.).clip(0, 1); A2 = A2 * (1 - SM(q * 2)); C = C * (1 - q[..., None]) + hc * q[..., None]   # えりの白が毛のすき間に残るのを消す
        if long_: q = np.interp(U, np.linspace(-180, 180, 61), np.random.default_rng(3).uniform(.35, 1., 61)); A2 = A2 * SM((min(s.tip, c['collar'] + 40) - 6 - 62 * q * np.abs((U / 6.5 + .3 * np.sin(U / 5.)) % 1 * 2 - 1)[None] - Yp) / 5)
    else:
        wa = SM((np.abs(gb(nm, 6)[..., 2]) - .5) / .2) * SM((g_('front_hair', 46) - np.abs(U)[None]) / 8) * SM((Yp - s.top - 55) / 40); hm = remap(s.hair, Pf[..., 0] + CX, Yp, cv2.INTER_LINEAR); C = C * (1 - wa[..., None]) + remap(s.art, Pf[..., 0] + CX, Yp) * wa[..., None]; A2 = A2 * (1 - wa) + hm * wa   # 正面は、正面の絵のまま
        op = cv2.dilate(cv2.morphologyEx((A2 > .5).astype('uint8'), cv2.MORPH_OPEN, el(15)), el(5)); A2 = np.where(Yp > c['collar'] - 50, A2 * op, A2)
        if (A[int(c['collar'] - 14), (AP[0] > 135)] > .5).mean() > .4: q = np.interp(U, np.linspace(-180, 180, 61), np.random.default_rng(3).uniform(.35, 1., 61)); A2 = A2 * SM((min(s.tip, c['collar'] + 40) - 6 - 62 * q * np.abs((U / 6.5 + .3 * np.sin(U / 5.)) % 1 * 2 - 1)[None] - Yp) / 5)
    hair = dict(name='hair_out', V=Pw.reshape(-1, 3), T=grid(NV, NT + 1), UV=uvgrid(NV, NT + 1), tex=bgr8(C, np.clip((gb(A2, 1.) - .5) * 3 + .5, 0, 1)), two=True, th=np.broadcast_to(np.r_[TH, 180.][None], (NV, NT + 1)).ravel().copy())
    if refine:

        # 毛先の板の下のはし: 濃い髪が終わる高さを、向きごとに読む。刈り上げの上に板が出ると、黒い棒に見える
        fd = cv2.GaussianBlur(s.fl(np.clip(S, 0, 255)).clip(0, 1.2), (0, 0), sigmaX=45, sigmaY=14); y0 = int(side_all); mid = float(np.median(fd[int(s.top) + 100:max(y0, int(s.top) + 140)])); k = (fd > mid + g_('fin_fade', .16)) & (YY > y0); fend = np.where(k.any(0), k.argmax(0), SH).astype('float32'); fend = cv2.medianBlur(cv2.resize(fend[None], (720, 1), interpolation=cv2.INTER_AREA), 5)[0]; fend = np.interp(PH, np.linspace(-180, 180, 720), fend)
        print('dark hair', round(mid, 2), 'ends at', {d: int(np.interp(d, PH, fend)) for d in range(-180, 180, 20)})

    # ---- 毛先: 軸をふくむ板に、その向きの輪郭を真横から見たコマを貼る
    step = g_('fin', 10.); FT = np.arange(-180, 180, step); fw, IN, OU, hgt = 112, 30, 90, 1000; vf = np.linspace(0, NV - 1, hgt); gv = np.arange(NV); tiles, Vs, Ts, UVs, ths = [], [], [], [], []; cr = lambda q: np.interp(vf, gv, q)[:, None]; low = [g_('fin_front', c['hairline'] + 20), g_('fin_side', et - 20), g_('fin_low', min(s.tip, c['collar'] + 60) - 20)]; off = np.linspace(-IN, OU, fw)[None]
    for j, t in enumerate(FT):
        i = s.fr(t - 90); r = np.array([np.interp(t, np.r_[TH, 180], np.r_[hullR[v], hullR[v, 0]]) for v in range(NV)]); ra = cr(r) + off; px, py = ra * np.cos(cr(E)), cr(Y0) + ra * np.sin(cr(E)); q = remap(F[i], px * np.sin(np.radians(t - a[i])) / K + n / 2 - .25, py / K - .25).astype('float32')
        if refine:
            th = SM((r - base_r(np.full(NV, t), Y0 + r * np.sin(E)) - 9) / 10); rf = np.array([np.interp(t, np.r_[TH, 180], np.r_[Rf[v], Rf[v, 0]]) for v in range(NV)]); th[E < -.35] = 1.; th = th * np.where(E < -.02, 1., SM((rf - r + 34) / 20))   # 髪の面が外形より低い所では、板が宙に浮くので出さない
            al = np.clip((np.abs(q - s.bg).max(2) - 24) / 60, 0, 1) * (s.hairish(q) | ((s.fl(q) < .82) & (s.fw(q) < .33))); e = float(np.interp(t, PH, fend)); e = min(e, low[0]) - 25 if abs(t) < 75 else min(e, low[1]) if abs(t) < per(c['ear_back'], t) + 4 else min(e - (25 if e < c['collar'] - 30 else 0), low[2]); al *= off > -IN - 4 + np.clip(py - e + 110 - 14 * np.sin(j * 2.3), 0, None) * .62 + 5 * np.sin(py / 5.); al *= py < e; al *= at(gb(A > .5, 4.), np.full(py.shape, t), py) > .3
        else:
            th = SM((r - base_r(np.full(NV, t), Y0 + r * np.sin(E)) - 9) / 10); th[E < -.35] = 1.
            al = np.clip((np.abs(q - s.bg).max(2) - 24) / 60, 0, 1) * (s.hairish(q) | ((s.fl(q) < .82) & (s.fw(q) < .33))); al *= py < (low[0] if abs(t) < 75 else low[1] if abs(t) < c['ear_back'] + 4 else low[2] - 34 * np.abs((ra / 11 + j * .37) % 1 * 2 - 1))
        al *= cr(gb(th.reshape(-1, 1), 1.)[:, 0]); m = (al > .35).astype('uint8'); _, l, _, _ = cv2.connectedComponentsWithStats(m); keep = np.unique(l[:, :26]); al = al * cv2.dilate(np.isin(l, keep[keep > 0]).astype('uint8'), el(3)); dk = (s.fl(q) < .22) & (al > .7); q = np.where(dk[..., None], q, pushpull(q, dk, (1.5, 3, 6, 12, 24)) if dk.any() else np.zeros_like(q) + hc); f = 1 - 2 * (j % 2); tiles.append(bgr8(q, gb(al, .5))[:, ::f])   # 1枚おきに左右を返す。板の外のふちの隣に、となりの板の不透明な根元が来ると、点々が出る
        o = np.linspace(-IN, OU, 5)[None]; q = r[:, None] + o; p = np.stack([q * np.cos(E)[:, None] * np.sin(np.radians(t)), Y0[:, None] + q * np.sin(E)[:, None], -q * np.cos(E)[:, None] * np.cos(np.radians(t))], -1); Ts.append(grid(NV, 5) + NV * 5 * j); Vs.append(p.reshape(-1, 3)); UVs.append(np.stack(np.broadcast_arrays((j + np.linspace(.01, .99, 5)[None, ::f]) / len(FT), np.linspace(.001, .999, NV)[:, None]), -1).reshape(-1, 2)); ths.append(np.full(NV * 5, float(t)))
    fins = dict(name='hair_fin', V=np.concatenate(Vs), T=np.concatenate(Ts), UV=np.concatenate(UVs), tex=np.hstack(tiles), two=True, th=np.concatenate(ths))

    # ---- 耳: 前のふちはほおに沈め、後ろへ行くほど外へ開く。開く量は、正面と真後ろのコマの輪郭から読む
    ears = []
    for q, p in EAR.items():
        g = 1 if q == 'L' else -1; p0, p1 = np.abs(p[:, 0]).min(), np.abs(p[:, 0]).max(); y0, y1 = p[:, 1].min(), p[:, 1].max(); nv, nu = 40, 20; w = np.linspace(0, 1, nu)[None]; ph = np.broadcast_to(g * (p0 + (p1 - p0) * w), (nv, nu)); y = np.broadcast_to(np.linspace(y0, y1, nv)[:, None], (nv, nu))
        pl = np.concatenate([p[k] + (p[(k + 1) % len(p)] - p[k]) * np.linspace(0, 1, 60)[:, None] for k in range(len(p))]); near = [np.abs(pl[:, 1] - v) < 8 for v in y[:, 0]]; fe = gb(np.array([(pl[k, 0] * g).min() for k in near]).reshape(-1, 1), 1.2); be = gb(np.array([(pl[k, 0] * g).max() for k in near]).reshape(-1, 1), 1.2)   # 高さごとの、耳の前と後ろのふち
        edge = s.skin_edge if refine else s.edge
        we = np.clip((ph * g - fe) / (p1 - fe.min()), -.02, 1.)
        r0 = base_r(g * fe, y[:, :1])
        r0 = np.polyval(np.polyfit(y[:, 0] - y0, r0[:, 0], 2), y[:, :1] - y0)
        z = slice(8, 26)
        X = np.fmin(edge(0, y[z, 0])[:, int(g > 0)], edge(180, y[z, 0])[:, int(g < 0)])
        wb = np.clip((be - fe) / (p1 - fe.min()), .2, 1)[z, 0] ** .75 * (1 - .25 * (y[z, 0] - y0) / (y1 - y0))
        measured = (X / np.sin(np.radians(be[z, 0])) - r0[z, 0] + 6) / wb
        valid = measured[np.isfinite(measured)]
        got = float(np.percentile(valid, 30)) if len(valid) else np.nan
        out = g_('ear_out', {}).get(q, float(np.clip(got, 30, 130)))
        if not np.isfinite(out):
            raise SystemExit(f'shell: cannot measure ear {q}. Set shell.ear_out.{q} in picture pixels.')
        print(f'ear {q}: opens {out:.0f} (read {got:.0f})')
        r = r0 - 6 + out * np.clip(we, 0, 1) ** .75 * (1 - .25 * (y - y0) / (y1 - y0)); r = np.maximum(r, gb(base_r(ph, np.minimum(y, eb - 59)) - 6 + 13 * SM(we / .12) - 6 * np.clip(y - eb + 59, 0, None), .8))   # ほおの面に埋もれないように
        pu, yu = np.meshgrid(g * (p0 + (p1 - p0) * np.linspace(0, 1, 420)), np.linspace(y0, y1, 900)); ears.append(dict(name='ear' + q, V=polar(r, ph, y).reshape(-1, 3), T=grid(nv, nu), UV=uvgrid(nv, nu), tex=bgr8(at(S, pu, yu, cv2.INTER_CUBIC), gb(at(earm.astype('float32'), pu, yu), 2.)), two=True))

    # ---- 首と、顔の横の色。耳の下は、まわりの色で埋める
    if refine:
        hole = cv2.dilate(earm, el(17)) > 0; Sb = S.copy(); co = c['collar']; NT0 = et + 30; kh = cv2.morphologyEx((s.hairish(gb(S, 1.)) & (YY < min(s.tip, co + 40)) & (AP > eM[None])).astype('uint8'), cv2.MORPH_OPEN, el(7)); kh = cv2.morphologyEx(kh, cv2.MORPH_CLOSE, el(41)) > 0
    else:
        hole = cv2.dilate(earm, el(17)) > 0; Sb = S.copy(); co = c['collar']; NT0 = eb - 60; kh = cv2.morphologyEx((s.hairish(gb(S, 1.)) & (YY < min(s.tip, co + 40)) & ((AP > c['ear_front'] + 6) | (YY < eb - 20))).astype('uint8'), cv2.MORPH_OPEN, el(7)); kh = cv2.morphologyEx(kh, cv2.MORPH_CLOSE, el(41)) > 0
    for g in (1, -1):
        cx = np.flatnonzero(PH * g > 40); cx = cx[np.argsort(PH[cx] * g)]
        for y in np.flatnonzero(hole[:, cx].any(1)): k = np.flatnonzero(hole[y, cx]); f, b = cx[max(k[0] - 26, 0):max(k[0] - 2, 1)], cx[k[-1] + 3:k[-1] + 45]; cf, cb = np.median(S[y, f], 0), np.median(S[y, b], 0); w = SM((np.arange(len(k)) - len(k) * .62) / 30)[:, None]; Sb[y, cx[k]] = cf * (1 - w) + cb * w
    m = gb(hole, 4.)[..., None]; Sb = (Sb * (1 - m) + cv2.GaussianBlur(Sb, (0, 0), sigmaX=2., sigmaY=9.) * m).astype('float32'); g1 = gb(S, 1.5)
    if refine:
        rt = lambda q: (q[..., 2] - q[..., 0]) / np.maximum(q @ LUM, 20); r1 = float(rt(np.float32(s.sk))); q = rt(g1); q = (q > .68 * r1) & (q < 2.2 * r1) & (s.fl(g1) > .2) & (s.fl(g1) < 1.25) & (YY < s.chin + 190) & (earw == 0) & ~s.hairish(gb(S, 1.)) & (YY > np.where(AP > eF[None], NT0, jaw_y(PH)[None] + 10))
        if 'neck_lim' in CF: q &= YY < np.interp(AP, *CF['neck_lim'])
        q = cv2.morphologyEx(q.astype('uint8'), cv2.MORPH_OPEN, el(11)); _, l, _, _ = cv2.connectedComponentsWithStats(q); k = np.unique(np.r_[l[int(s.chin) + 20:int(s.chin) + 60, SW // 2 - 200:SW // 2 + 200].ravel(), l[int(eb) + 24:int(eb) + 70][:, (AP[0] > eF) & (AP[0] < eB)].ravel()]); skin = cv2.erode(np.isin(l, k[k > 0]).astype('uint8'), el(31)) > 0   # あごの下の肌から、とぎれずつながる肌だけ。えりや服は、赤みと輪郭の線で外れる
    else:
        skin = s.skinish(g1) & (YY > NT0) & (earw == 0) & (YY < np.interp(AP, *g_('neck_lim', [[0, 60, 85, 110, 140, 180], [co + 330, co + 250, co + 190, co + 105, co + 50, co + 35]]))) & ~s.hairish(gb(S, 1.)); skin = cv2.erode(skin.astype('uint8'), el(21)) > 0; skin |= (AP < 62) & (YY > s.chin + 12) & (YY < s.chin + 190) & (s.fw(g1) > .38) & (s.fl(g1) > .2)   # のどは、影の線も動画のまま使う
    if skin.sum() < 2000: print('NOTE: little bare neck found; the neck uses the skin color of the face'); tone = np.float32(s.sk) * .92
    else: tone = S[skin].mean(0)
    if refine:
        Nk = np.where(skin[..., None], S, pushpull(np.where(skin[..., None], S, tone), skin, (3, 6, 12, 24, 48, 96)) if skin.any() else tone).astype('float32'); near = cv2.dilate(kh.astype('uint8'), el(31)) > 0; own = YY < co - 6; m = np.maximum(gb(kh | (near & own & (not long_)), 2.), gb((YY < eb + 14) & (AP > eF[None] - 14), 4.))[..., None]; q = gb(long_ & (s.fl(g1) > .4) & (YY > co - 60), 2.)[..., None]; Nk = (Nk * (1 - m) + (Sb * (1 - q) + hc * q) * m).astype('float32'); nv, nu = 40, 97; Tn, Yn = np.meshgrid(np.linspace(-180, 180, nu), np.linspace(NT0, SH - 180, nv)); pu, yu = np.meshgrid(np.linspace(-180, 180, 2048), np.linspace(NT0, SH - 180, 1000)); neck = dict(name='neck_top', V=polar(neck_s(Tn, Yn), Tn, Yn).reshape(-1, 3), T=grid(nv, nu), UV=uvgrid(nv, nu), tex=bgr8(back(at(Nk, pu, yu, cv2.INTER_CUBIC), *polar(neck_s(pu, yu), pu, yu).transpose(2, 0, 1), pu, low=-20)), two=True)
    else:
        Nk = np.where(skin[..., None], S, pushpull(np.where(skin[..., None], S, tone), skin, (3, 6, 12, 24, 48, 96)) if skin.any() else tone).astype('float32'); m = gb(kh, 3.)[..., None]; Nk = (Nk * (1 - m) + hc * m).astype('float32'); nv, nu = 40, 97; Tn, Yn = np.meshgrid(np.linspace(-180, 180, nu), np.linspace(NT0, SH - 180, nv)); pu, yu = np.meshgrid(np.linspace(-180, 180, 2048), np.linspace(NT0, SH - 180, 1000)); neck = dict(name='neck_top', V=polar(neck_r(Tn, Yn) - NI * SM((eb + 120 - Yn) / 30), Tn, Yn).reshape(-1, 3), T=grid(nv, nu), UV=uvgrid(nv, nu), tex=bgr8(at(Nk, pu, yu, cv2.INTER_CUBIC)), two=True)
    t0 = face['tex'].astype('float32'); hh, ww = t0.shape[:2]; gx, gy = np.meshgrid((np.arange(ww // 4) + .5) / (ww // 4), (np.arange(hh // 4) + .5) / (hh // 4))
    if refine:
        vt = fv[face['T']]; q = np.cross(vt[:, 1] - vt[:, 0], vt[:, 2] - vt[:, 0]); fn = np.zeros_like(fv); [np.add.at(fn, face['T'][:, k], q) for k in range(3)]; fn *= np.sign((fn * (fv - [0, s.ye, 0])).sum()); val = np.c_[np.sin(np.radians(fph)), np.cos(np.radians(fph)), fv, fn[:, [0, 2]] / np.linalg.norm(fn, axis=1, keepdims=True).clip(1e-6)]   # 展開図の横位置は、そのままでは向きにならない。頂点から、向き・位置・面の向きを読む
        q = LinearNDInterpolator(face['UV'], val)(gx, gy); m = np.isnan(q[..., 0]); q[m] = NearestNDInterpolator(face['UV'], val)(gx[m], gy[m]); su, cu, xu, yu, zu, nx, nz = (cv2.resize(q[..., k].astype('float32'), (ww, hh), interpolation=cv2.INTER_LINEAR) for k in range(7)); pu, na = np.degrees(np.arctan2(su, cu)), np.degrees(np.arctan2(nx, -nz))
        side = back(at(Sb, pu, yu, cv2.INTER_CUBIC), xu, yu, zu, pu)
        edge_ = np.zeros_like(pu)
        for g in (1, -1):   # ほおの下とあごのかど: 開いた絵ではひげが横にのびる。面の向きに合うコマ1枚を写す
            k = (pu * g > 45) & (pu * g < 80) & (yu > eb) & (yu < s.chin - 60) & (na * g > 0); b = float(per(c['ear_back'], g)); t = float(np.clip(np.median(na[k] * g), 55, 100)) if k.sum() > 50 else 75.; print('jaw side', g, 'seen from', round(t))
            e = np.interp(yu, yc, smooth1(xhi if g > 0 else -xlo, 2.)); e = SM((xu * g - e + 62) / 26); w1 = np.maximum(SM((pu * g - 34) / 12), e * SM((pu * g - 14) / 8)) * SM((yu - eb + 10) / 40); edge_ = np.maximum(edge_, w1); far = SM((pu * g - 46) / 16)
            for v, w in ((55, w1 * SM((62 - pu * g) / 6)), (t, w1 * far), (b + 10, SM((na * g - pu * g - 14) / 14) * SM((pu * g - 58) / 10) * SM((yu - eb) / 24))): p = s.shot(g * v, xu, yu, zu); w = gb(w * (pu * g > 0) * (s.fl(gb(p, 6.)) > .5), 5.)[..., None]; side = side * (1 - w) + p * w
        jl = next((p['V'] for p in parts if p['name'] == 'line_jaw'), None); jx = np.arange(-250, 251, 10.); J = np.full(len(jx), s.chin + 0.)
    else:
        def uvmap(val): q = griddata(face['UV'], val, (gx, gy), method='linear'); m = np.isnan(q); q[m] = griddata(face['UV'], val, (gx[m], gy[m]), method='nearest'); return cv2.resize(q.astype('float32'), (ww, hh), interpolation=cv2.INTER_LINEAR)   # 展開図の横位置は、そのままでは向きにならない。頂点から、向きと高さを読む
        su, cu, yu, xu = (uvmap(v) for v in (np.sin(np.radians(fph)), np.cos(np.radians(fph)), fv[:, 1], fv[:, 0])); pu = np.degrees(np.arctan2(su, cu))
        side = at(Sb, pu, yu, cv2.INTER_CUBIC); jl = next((p['V'] for p in parts if p['name'] == 'line_jaw'), None); jx = np.arange(-250, 251, 10.); J = np.full(len(jx), s.chin + 0.)
    if jl is not None: q = np.array([max([v for x, v in jl[:, :2] if abs(x - e) < 9], default=np.nan) for e in jx]); k = np.isfinite(q); J = np.interp(jx, jx[k], q[k])
    Ju = np.interp(xu, jx, J).astype('float32'); yb = np.where(yu > Ju - 70, Ju - 70 + (np.minimum(yu, Ju) - Ju + 70) * 48 / 70, yu); ex = [np.interp(yu, yc, smooth1(q, 2.)) for q in (xlo, xhi)]; xb = np.clip(xu, ex[0] + 26, ex[1] - 26); ca = remap(s.art, xb + CX, yb); oh = remap(cv2.dilate(s.hair, el(9)), xb + CX, yb, cv2.INTER_LINEAR) > .3   # ほおの輪郭線とあごの線は拾わず、その手前までをのばす
    m = (SM((np.abs(pu) - 15) / 6) * SM((yu - eb + 85) / 30) * (1 - gb(oh, 3.)))[..., None]; t0[..., :3] = t0[..., :3] * (1 - m) + ca * m
    if refine:
        top_ = np.interp(yu, [s.brow - 45, s.brow], [g_('front_top', 33), g_('front_to', 41)]); w = SM((np.abs(pu) - np.where(yu < s.brow, top_, np.interp(yu, [eb - 60, eb + 40], [g_('front_to', 41), g_('jaw_to', 38)]))) / np.interp(yu, [eb - 110, eb - 10], [6, 12]))[..., None]
        w = np.maximum(w, gb(edge_, 3.)[..., None] * SM((yu - eb - 30) / 40)[..., None])
    else:
        top_ = np.interp(yu, [s.brow - 45, s.brow], [g_('front_top', 33), g_('front_to', 41)]); w = SM((np.abs(pu) - np.where(yu < s.brow, top_, np.interp(yu, [eb - 60, eb + 40], [g_('front_to', 41), g_('jaw_to', 54)]))) / np.interp(yu, [eb - 110, eb - 10], [6, 12]))[..., None]
    for g in (1, -1):   # 継ぎ目の両側で、肌の色の差を高さごとに測り、動画の側を絵に寄せる（後ろへ行くほど戻す）
        if refine:
            ga, gs = gb(t0[..., :3], 2.), gb(side, 2.); k = (pu * g > 28) & (pu * g < 44) & s.skinish(ga) & s.skinish(gs) & (np.abs(ga - gs).max(2) < 60) & (np.minimum(s.fl(ga), s.fl(gs)) > .7) & (yu < jaw_y(pu) - 20) & (yu > c['hairline'] + 40); D = np.zeros((hh, 3), 'float32'); n_ = k.sum(1); ok = n_ > 6
            if ok.sum() > 20: D[ok] = ((t0[..., :3] - side) * k[..., None]).sum(1)[ok] / n_[ok, None]; ry = np.arange(hh); D = np.stack([np.interp(ry, ry[ok], D[ok, q]) for q in range(3)], 1); D = cv2.GaussianBlur(D[:, None].astype('float32'), (0, 0), sigmaX=.01, sigmaY=hh / 10.)[:, 0].clip(-30, 30); give = (g_('cheek_light', .7) * SM(-(D @ LUM) / 12))[:, None]; print('cheek color', g, 'side minus front', (-D[ok].mean(0)).round().tolist()); side = side + (D * (1 - give))[:, None] * (SM((72 - pu * g) / 30) * (pu * g > 0) * SM(s.fl(gb(side, 2.)) / .7))[..., None]; t0[..., :3] -= (D * give)[:, None] * (SM((pu * g - 18) / 24) * SM(s.fl(ga) / .7) * SM((yu - c['hairline'] - 20) / 40))[..., None]   # 正面の絵のほおが影で暗い時は、横の色を暗くせず、正面のほおの外がわを明るくする
        else:
            k = (pu * g > 28) & (pu * g < 44) & s.skinish(gb(t0[..., :3], 2.)) & s.skinish(gb(side, 2.)); D = np.zeros((hh, 3), 'float32'); n_ = k.sum(1); ok = n_ > 6
            if ok.sum() > 20: D[ok] = ((t0[..., :3] - side) * k[..., None]).sum(1)[ok] / n_[ok, None]; ry = np.arange(hh); D = np.stack([np.interp(ry, ry[ok], D[ok, q]) for q in range(3)], 1); D = cv2.GaussianBlur(D[:, None].astype('float32'), (0, 0), sigmaX=.01, sigmaY=hh / 24.)[:, 0].clip(-40, 40); side = side + D[:, None] * (SM((100 - pu * g) / 45) * (pu * g > 0) * SM(s.fl(gb(side, 2.)) / .7))[..., None]
    if refine:
        t0[..., :3] = t0[..., :3] * (1 - w) + side * w;     q = s.art[int(s.chin) + 14:int(s.chin) + 52, int(CX) - 60:int(CX) + 60].reshape(-1, 3); q = q[s.fw(q) > .35]; under = np.median(q, 0) if len(q) > 400 else np.float32(s.sk) * [.72, .78, .84]; print('shadow under the chin', under.round().tolist())
        if skin.any(): under = .75 * under + .25 * tone
        ucol = lambda z: SM((z + 250 * s.u) / (190 * s.u))[..., None]; m = (SM((yu - jaw_y(pu).astype('float32') + 1) / 4) * SM((72 - np.abs(pu)) / 14))[..., None]; q = ucol(zu); t0[..., :3] = t0[..., :3] * (1 - m) + (under * (1 - q) + tone * q) * m; face['tex'] = bgr8(t0)   # あごの線より下は、絵の影の色から首の色へ
        ln = np.arange(-90, 91, 1.); j = np.clip(jaw_y(ln) - 16, 0, SH - 1); q = at(gb(np.clip(Sb, 0, 255), 6.), ln[None], j[None])[0]; w = SM((np.abs(ln) - 38) / 22)[:, None]
        keep = [p for p in parts if not p['name'].startswith('hair') and p['name'] not in ('neck_top', 'line_neck') + tuple(g_('drop', []))]; jb = g_('jaw_back', min(per(c['ear_front'], 1), per(c['ear_front'], -1)) - 8)
        fa = s.fl(gb(s.art, .7)); wd, ink = [], []
        for y in np.arange(eb + 20, s.chin - 70, 6.):   # 耳の下からあごの上まで、ほおの輪郭線の太さと色
            for g, e in ((1, np.interp(y, yc, xhi)), (-1, np.interp(y, yc, xlo))):
                x = np.arange(int(CX + e) - 22, int(CX + e) + 23); d = fa[int(y), x] < .42; n_, l = cv2.connectedComponents(d.astype('uint8')[None], connectivity=4); l = l[0]
                if n_ > 1: k = min(range(1, n_), key=lambda k: np.abs(np.flatnonzero(l == k) - 22).min()); k = x[l == k]; free = int(k[0] > x[0] and k[-1] < x[-1] and len(k) < 15); wd += [len(k)] * free; ink += [s.art[int(y), k[len(k) // 2]]] * free   # 髪とくっついて黒い所は数えない
        lw = g_('line', float(np.clip(np.median(wd), 2, 9)) if len(wd) > 8 else 0.); ink = np.median(ink, 0) if len(ink) > 8 else None; print('outline', round(lw, 1), 'px', None if ink is None else ink.round().tolist())
    else:
        t0[..., :3] = t0[..., :3] * (1 - w) + side * w; face['tex'] = bgr8(t0)
        q = s.art[int(s.chin) + 14:int(s.chin) + 52, int(CX) - 60:int(CX) + 60].reshape(-1, 3); q = q[s.fw(q) > .35]; under = np.median(q, 0) if len(q) > 400 else np.float32(s.sk) * [.72, .78, .84]; print('shadow under the chin', under.round().tolist())
        keep = [p for p in parts if not p['name'].startswith('hair') and p['name'] not in ('neck_top', 'line_neck') + tuple(g_('drop', []))]; jb = g_('jaw_back', c['ear_front'] - 8)
    for p in keep:
        v = p['V'][p['T']]
        if refine:
            if p['name'] == 'line_face' and lw and len(p['V']) == len(fv):   # 顔の輪郭線: 太さを絵に合わせ、額とほおの、線のない所にも足す
                o = p['V'] - fv; e = np.linalg.norm(o, axis=1, keepdims=True); h = np.hypot(fv[:, 0], fv[:, 2])[:, None]; aq = np.abs(fph); yj = jaw_y(fph); z = SM((aq - 8) / 14) * SM((fv[:, 1] - c['hairline'] + 6) / 12) * SM((yj - 4 - fv[:, 1]) / 14) * SM((np.interp(fv[:, 1], [eb - 70, eb + 10], [0, 1]) * (54 - per(c['ear_front'], fph) + 6) + per(c['ear_front'], fph) - 6 - aq) / 10); z = z[:, None] * lw
                o = np.where(e > .3, o / np.maximum(e, 1e-6) * np.maximum(e, z), fv * [1, 0, 1] / np.maximum(h, 1e-6) * z); p['V'] = fv + o; k = (np.abs(fv[:, 0]) < 165 * s.u) & (fv[:, 1] < s.ye + 90 * s.u) & (fv[:, 1] > s.brow - 20) | (np.abs(fv[:, 0]) < 75) & (fv[:, 1] < s.ye + 90 * s.u); f_ = face['T'][(z[face['T'], 0] > .4 * lw).all(1)]; q_ = p['T'][~(k[p['T']].all(1) | (fv[p['T'], 1] > yj[p['T']] - 3).any(1) | (aq[p['T']] > per(c['ear_front'], fph)[p['T']] - 10).any(1))]; p['T'] = np.concatenate([q_, f_[:, ::-1]]); v = p['V'][p['T']]
            if ink is not None and p['name'] in ('line_face', 'line_jaw') and 'color' in p: p['color'] = tuple(float(x) for x in ink)
            if p['name'] == 'line_jaw': p['T'] = p['T'][np.abs(ang(v)).max(1) < g_('jaw_line', 62)]; o = np.float32(p.pop('color')); p['tex'] = bgr8(np.repeat((o * (1 - w) + q * w)[None], 4, 0)); p['UV'] = np.stack([(ang(p['V']).clip(-90, 90) + 90.5) / 181, p['V'][:, 0] * 0 + .5], 1)   # あごの線は、耳へ向かって肌の色に薄れる
            if p['name'] == 'under_jaw': p['T'] = p['T'][(np.abs(ang(v)).max(1) < jb + 12) & (v[..., 1].min(1) > s.chin - 90)]; p.pop('color', None); k = np.linspace(0, 1, 64)[None, :, None]; p['tex'] = bgr8(np.repeat(under * (1 - k) + tone * k, 4, 0)); p['UV'] = np.stack([ucol(p['V'][:, 2])[:, 0] * .98 + .01, p['V'][:, 0] * 0 + .5], 1)   # 首と重なる横の無地は外し、あごの裏は絵の影の色にする
        else:
            if p['name'] == 'line_jaw': p['T'] = p['T'][np.abs(ang(v)).max(1) < g_('jaw_line', jb)]   # あごの線は、耳の下までのばさない
            if p['name'] == 'under_jaw': p['T'] = p['T'][(np.abs(ang(v)).max(1) < jb + 12) & (v[..., 1].min(1) > s.chin - 90)]; p.pop('tex', None); p['color'] = tuple(float(v) for v in under)   # 首と重なる横の無地は外し、あごの裏は絵の影の色にする
        if p['name'] == 'line_nose': p['T'] = p['T'][~((v[..., 1].min(1) < g_('nose_line', s.ye - 30 * s.u)) & (np.abs(v[..., 0]).max(1) < 84))]   # まゆの間に立つ短い線
    HP['parts'] = keep + [neck, hair, fins] + ears; HP['shell'] = True; pickle.dump(HP, open(W + '/head.pkl', 'wb')); q = bgr8(S); q[..., 1] = np.maximum(q[..., 1], (A > .5) * 150).astype('uint8'); cv2.polylines(q, [np.int32(np.c_[(p[:, 0] + 180) * SW / 360, p[:, 1]]) for p in EAR.values()], True, (0, 0, 255), 3); q = cv2.resize(q, None, fx=.5, fy=.7, interpolation=cv2.INTER_AREA)
    for d in range(-170, 180, 10): cv2.line(q, (int((d + 180) * 5), 0), (int((d + 180) * 5), 14 if d % 30 else 30), (200, 80, 0), 2); cv2.putText(q, str(d), (int((d + 180) * 5) - 14, 48), 0, .5, (200, 80, 0), 1, cv2.LINE_AA)
    for y in range(100, SH, 100): cv2.line(q, (0, int(y * .7)), (24, int(y * .7)), (200, 80, 0), 2); cv2.putText(q, str(y), (28, int(y * .7) + 5), 0, .5, (200, 80, 0), 1, cv2.LINE_AA)
    cv2.imwrite(W + '/shell.jpg', q, [1, 90]); print('shell: done')

if __name__ == '__main__': openboard(sys.argv[1], Src(sys.argv[1])) if sys.argv[2:] == ['open'] else main(sys.argv[1])
