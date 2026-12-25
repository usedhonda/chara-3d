"""動きを撮る: film.py 作業フォルダー キャラ.vrm 動き.json 出力 sheet 秒,秒,… [向き] [x0,y0,x1,y1]   … 静止画を並べる
          film.py 作業フォルダー キャラ.vrm 動き.json 出力.mp4 video [向き] [x0,y0,x1,y1]        … 実際の速さの動画
          film.py 作業フォルダー キャラ.vrm 動き.json 出力.mp4 show             … 見せる動画（透視投影。台本の camera のとおりに回りこむ）
          film.py 作業フォルダー キャラ.vrm 動き.json 出力.jpg show 秒,秒,…       … 同じカメラの静止画を並べる
          film.py 作業フォルダー キャラ.vrm 動き.json 出力.jpg hands [番号,番号,…] … 持ち方の大写し。1行が1つの持ち方で、左から 指の側・手の甲・親指の側・つかむ直前・はなした直後"""
import sys, os, json, subprocess, tempfile, shutil, cv2, numpy as np
from concurrent.futures import ThreadPoolExecutor
W, vrm, mo, out, kind = sys.argv[1:6]; V = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../view'); r = sys.argv[6:]; t = tempfile.mkdtemp(); mo = os.path.abspath(mo); C = json.load(open(mo))
el = float(os.environ.get('EL', 10)); grid = bool(C.get('travel')); follow = os.environ.get('FOLLOW', '1') != '0'; size = [int(v) for v in os.environ.get('SIZE', '720,960').split(',')]
def shots(J, d=t):
    os.makedirs(d, exist_ok=True); json.dump(J, open(d + '/j.json', 'w')); p = subprocess.run([sys.executable, V + '/shot.py', d + '/j.json', d, '--vrm', vrm, '--config', W + '/config.json', '--gpu'], capture_output=True, text=True)
    if p.returncode: raise SystemExit(p.stdout[-2000:] + p.stderr[-1500:])
def movie(j, seconds, k=int(os.environ.get('PARTS', 4))):
    """動画を k 個に分けて同時に撮り、つなぐ"""
    fps = int(os.environ.get('FPS', 30)); n = max(1, round(seconds * fps)); c = [round(n * i / k) for i in range(k + 1)]; m = [i for i in range(k) if c[i + 1] > c[i]]
    with ThreadPoolExecutor(k) as ex: list(ex.map(lambda i: shots([dict(j, name='v', fps=fps, seconds=seconds, part=[c[i], c[i + 1]])], f'{t}/p{i}'), m))
    open(t + '/list', 'w').write(''.join(f"file 'p{i}/v.mp4'\n" for i in m)); subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-i', t + '/list', '-c', 'copy', '-movflags', '+faststart', t + '/v.mp4'], check=True); shutil.copy(t + '/v.mp4', out)
if kind == 'hands':   # 持っている手だけを、手の向きに合わせて大きく撮る
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import skel as K; from scipy.spatial.transform import Rotation as R
    sk = K.Skel(vrm); C.pop('room', None); json.dump(C, open(t + '/m.json', 'w')); H = [(sd, *e) for sd in K.SG for e in C.get('holds', {}).get(sd, [])]; pick = [int(v) - 1 for v in r[0].split(',')] if r else range(len(H)); J = []; see = float(os.environ.get('SEE', .25)); end = (C['frames'] - 1) / C['fps']
    def hand(sd, s):   # その時の、手の真ん中と向き
        i = min(int(round(s * C['fps'])), C['frames'] - 1); P = {'hips': np.array(C['hipsPos'][min(i, len(C['hipsPos']) - 1)])}; Q = {'hips': R.from_quat(C['bones']['hips'][i])}
        for b in sk.bones[1:]:
            a = K.PAR[b]
            while a not in sk.T: a = K.PAR[a]
            Q[b] = Q[a] * (R.from_quat(C['bones'][b][i]) if b in C['bones'] else R.identity()); P[b] = P[a] + Q[a].apply(sk.off(a, b))
        return (P[sd + 'Hand'] + 2 * P[sd + 'MiddleProximal']) / 3, Q[sd + 'Hand']
    for n in pick:
        sd, nm, t0, t1 = H[n]; m = (t0 + t1) / 2; g = K.SG[sd]
        for k, (s, d) in enumerate(((m, (.80, .30, .35) if nm == 'table' else (.75, -.55, .35)), (m, (-.10, .95, .30)), (m, (.25, .15, .95)), (max(t0 - .10, 0), (.55, .30, .80)), (min(t1 + .22, end), (.55, .30, .80)))):
            c, q = hand(sd, s); d = q.apply(np.array(d) * [g, 1, 1]); d /= np.linalg.norm(d); yaw = float(np.degrees(np.arctan2(d[0], d[2]))); up = float(np.clip(np.degrees(np.arcsin(d[1])), -35, 82)); J.append(dict(name=f'{n:02d}{k}', motion=t + '/m.json', time=s, size=[560, 560], near=see / 2 * 60 / 12 - .16, camera=dict(mm=60, shots=[dict(t=[0, end + 1], yaw=[yaw, yaw], up=[up, up], see=[see, see], at=[c.tolist()] * 2, mm=60)])))
    k = 4; A = [J[i::k] for i in range(k) if J[i::k]]
    with ThreadPoolExecutor(k) as ex: list(ex.map(lambda i: shots(A[i], f'{t}/h{i}'), range(len(A))))
    I = []
    for i, j in enumerate(J):   # 上に白い帯を足して、番号・手・持つ所・秒を書く
        im = cv2.imread(f'{t}/h{i % k}/{j["name"]}.png'); n = int(j['name'][:2]); sd, nm, t0, t1 = H[n]; bar = np.full((36, im.shape[1], 3), 255, np.uint8); cv2.putText(bar, (f'{n + 1}  {sd}  {nm}  {t0:.1f}-{t1:.1f}s', 'back', 'thumb side', f'before  {j["time"]:.2f}s', f'after  {j["time"]:.2f}s')[i % 5], (10, 26), cv2.FONT_HERSHEY_SIMPLEX, .75, (40, 40, 40), 2, cv2.LINE_AA); I.append(np.vstack([bar, im]))
    cv2.imwrite(out, np.vstack([np.hstack(I[i:i + 5]) for i in range(0, len(I), 5)]), [1, 90])
elif kind == 'show':
    K = C.get('camera') or sys.exit('This motion has no camera. Specify camera in the script and rerun act.py or walk.py.'); base = dict(motion=mo, camera=K, size=[int(v) for v in os.environ.get('SIZE', '1080,1350').split(',')])
    if r:
        T = [float(x) for x in r[0].split(',')]; shots([dict(base, name=f'{i:03d}', time=s) for i, s in enumerate(T)]); I = [cv2.resize(cv2.imread(f'{t}/{i:03d}.png'), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA) for i in range(len(T))]; n = min(len(T), int(os.environ.get('COLS', 5))); I += [np.full_like(I[0], 255)] * (-len(I) % n); cv2.imwrite(out, np.vstack([np.hstack(I[i:i + n]) for i in range(0, len(I), n)]), [1, 90])
    else: movie(base, max(s['t'][1] for s in K['shots']))
elif kind == 'sheet':
    T = [float(x) for x in r[0].split(',')]; A = [float(x) for x in r[1].split(',')] if len(r) > 1 else [0]; box = [float(x) for x in r[2].split(',')] if len(r) > 2 else None; J = [dict(name=f'{i:03d}', motion=mo, time=s, angle=a, elevation=el, size=size, grid=grid, **(dict(box=box) if box else dict(view='全身'))) for i, (a, s) in enumerate((a, s) for a in A for s in T)]
    shots(J); I = [cv2.imread(f'{t}/{j["name"]}.png') for j in J]; n = min(len(T), int(os.environ.get('COLS', 6))); I += [np.full_like(I[0], 255)] * (-len(I) % n); cv2.imwrite(out, np.vstack([np.hstack(I[i:i + n]) for i in range(0, len(I), n)]), [1, 90])
else:
    a = float(r[0]) if r else 0; box = [float(x) for x in r[1].split(',')] if len(r) > 1 else None; movie(dict(motion=mo, angle=a, elevation=el, size=size, grid=grid, follow=follow, **(dict(box=box) if box else dict(view='全身'))), float(os.environ.get('SECONDS_') or (C['frames'] if C['loop'] else C['frames'] - 1) / C['fps']))
