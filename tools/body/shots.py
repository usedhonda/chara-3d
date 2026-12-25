"""組み立てた VRM を、決まった向きと姿勢で撮って1枚に並べる: shots.py 作業フォルダー 名前.vrm 出力.jpg turn|turn36|head36|half|pose|hand|neck|elbow|face|smile|front|nose|gaze"""
import sys, os, json, subprocess, tempfile, cv2, numpy as np
W, vrm, o, kind = sys.argv[1:5]; V = os.environ.get('CHARA_VIEW') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '../view'); st = json.load(open(W + '/config.json'))['stand']; st = {k: v for k, v in st.items() if k != '_hips'}
def P(**k): d = dict(st); d.update({b: v for b, v in k.items()}); return d
U = lambda z, x=0, y=0: dict(leftUpperArm=[x, y, z], rightUpperArm=[x, -y, -z]); L = lambda y, x=0: dict(leftLowerArm=[x, y, 0], rightLowerArm=[x, -y, 0])
J = []
if kind == 'turn': J = [dict(name=f'{i:02d}', angle=a, view='全身', size=[620, 1100], pose='stand') for i, a in enumerate((0, 45, 90, 135, 180, 225, 270, 315))]
if kind in ('turn36', 'head36'): J = [dict(name=f'{i:02d}', angle=i * 10, pose='stand', **(dict(view='全身', size=[420, 745]) if kind == 'turn36' else dict(box=[381, 20, 641, 300], size=[520, 560]))) for i in range(36)]
if kind == 'half': J = [dict(name=f'{i:02d}', angle=a, view='上半身', size=[900, 1000], pose='stand') for i, a in enumerate((0, 45, 90, 135, 180, 315))]
if kind == 'pose':
    Q = [('T', 0), ('T', 180), (P(**U(50), **L(0)), 0), (P(**U(50)), 150), (P(**U(-62, 0, -40), **L(-95)), 0), (P(**U(-62, 0, -40), **L(-95)), 60), (P(leftUpperLeg=[-75, 0, 3], leftLowerLeg=[80, 0, 0]), 45), (P(leftUpperLeg=[-28, 0, 3], rightUpperLeg=[22, 0, -3], rightLowerLeg=[25, 0, 0]), 60), (P(leftUpperLeg=[-28, 0, 3], rightUpperLeg=[22, 0, -3], rightLowerLeg=[25, 0, 0]), 200), (P(spine=[18, 0, 0], chest=[12, 0, 0], neck=[-10, 0, 0]), 90), (P(spine=[0, 25, 0], chest=[0, 15, 0], head=[0, 20, 8]), 0), (P(leftUpperLeg=[-85, 0, 8], rightUpperLeg=[-85, 0, -8], leftLowerLeg=[88, 0, 0], rightLowerLeg=[88, 0, 0]), 50)]
    J = [dict(name=f'{i:02d}', angle=a, view='全身', size=[700, 1000], pose=p) for i, (p, a) in enumerate(Q)]
    for j in J: j['box'] = [-90, -200, 1112, 1517]; j.pop('view')
if kind == 'hand': J = [dict(name=f'{i:02d}', angle=a, box=b, size=[700, 700], pose=p) for i, (a, b, p) in enumerate([(0, [660, 680, 860, 880], 'stand'), (90, [411, 680, 611, 880], 'stand'), (270, [411, 680, 611, 880], 'stand'), (180, [660, 680, 860, 880], 'stand')])]
if kind == 'neck': J = [dict(name=f'{i:02d}', angle=a, box=b, size=[900, 900], pose=p) for i, (a, b, p) in enumerate([(0, [411, 200, 611, 400], 'stand'), (45, [411, 200, 611, 400], 'stand'), (90, [391, 90, 591, 290], 'stand'), (135, [411, 200, 611, 400], 'stand')])]
if kind == 'elbow': J = [dict(name=f'{i:02d}', angle=a, box=b, size=[900, 900], pose=p) for i, (a, b, p) in enumerate([(0, [550, 330, 850, 630], P(**U(-62, 0, -40), **L(-95))), (90, [260, 330, 560, 630], P(**U(-62, 0, -40), **L(-95))), (45, [350, 380, 750, 780], P(**U(-70, 0, 0), **L(-70))), (180, [340, 1300, 680, 1540], 'stand')])]
if kind == 'face': E = ['neutral', 'blink', 'blinkLeft', 'blinkRight', 'happy', 'aa', 'ih', 'ou', 'ee', 'oh']; J = [dict(name=f'{i:02d}_{e}', angle=a, box=[401, 60, 621, 290], size=[440, 460], pose='stand', **({} if e == 'neutral' else dict(expression=e))) for i, a in enumerate((0, 30, -45)) for e in E]
if kind == 'smile': J = [dict(name=f'{i:02d}_{k}', angle=a, box=[416, 80, 606, 270], size=[520, 520], pose='stand', expression=e) for i, a in enumerate((0, 30, -45)) for k, e in enumerate([dict(happy=.4), dict(happy=1), dict(happy=1, blink=1), dict(laugh=1), dict(joy=1), dict(joy=.5)])]
if kind == 'front': J = [dict(name='00', angle=0, box=[331, 0, 691, 360], size=[1440, 1440], pose='stand')]
if kind == 'gaze': J = [dict(name=f'{i:02d}', angle=a, box=[431, 90, 591, 230], size=[640, 560], pose='stand', look=l) for i, (a, l) in enumerate([(0, [0, 0]), (0, [30, 0]), (0, [-30, 0]), (0, [0, 20]), (0, [0, -20]), (30, [0, 0]), (30, [30, 0]), (30, [-30, 0])])]
if kind == 'nose': J = [dict(name=f'{i:02d}', angle=a, box=[401, 40, 621, 290], size=[660, 750], pose='stand') for i, a in enumerate((30, 45, 60, 90, -30, -45, -60, -90))]
t = tempfile.mkdtemp(); json.dump(J, open(t + '/j.json', 'w')); r = subprocess.run([sys.executable, V + '/shot.py', t + '/j.json', t, '--vrm', vrm, '--config', W + '/config.json', '--gpu'], capture_output=True, text=True)
if r.returncode: print(r.stdout[-2500:], r.stderr[-1500:]); sys.exit(1)
I = [cv2.imread(f'{t}/{j["name"]}.png') for j in J]; n = {6: 3, 18: 6, 30: 10, 1: 1, 36: 9}.get(len(I), 4); R = [np.hstack((I[k:k + n] + [np.full_like(I[0], 255)] * n)[:n]) for k in range(0, len(I), n)]; cv2.imwrite(o, np.vstack(R), [1, 90])
