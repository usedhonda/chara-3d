"""格闘の動き35本を、キャラの骨へ移す: fight.py キャラ.vrm 出力フォルダー [技の名前,…]
足は、元の人の足の運びを、脚の長さの割合で縮めて使う。腕が服や胴に入る所は、腕だけを外へ開く。最後に全コマを検査し、技の表 moves.json（出の速さ、当たるコマ、届く距離）を書く
元の動き: CMU Graphics Lab Motion Capture Database（data/fight.json.gz の credit を、公開する物に書く）"""
import sys, os, json, gzip; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from skel import *
from scipy.ndimage import maximum_filter1d, uniform_filter1d, binary_opening
FPS = 60; HIT = dict(punch_combo='Hand', punch_step='Hand', lunge='Hand', jab='Hand', cross='Hand', hook='Hand', upper='Hand', sweep='Foot'); SOLE = ('Heel', 'Ball', 'Tip')
class Src:
    """元の骨組み（長さだけを持つ）"""
    def __init__(s, rest): s.T = {k: np.array(v) for k, v in rest.items()}; s.bones = [b for b in ORDER if b in s.T]
    off, fk = Skel.off, Skel.fk
def world(m, bones):
    """親に対する向き → 世界での向き。元のデータに無い骨は、親と同じ向き"""
    n = m['frames']; Q = {}
    for b in ORDER:
        if b in m['bones']: v = np.array(m['bones'][b], float); r = R.from_quat(np.vstack([v, np.repeat(v[-1:], n - len(v), 0)]) if len(v) < n else v[:n])
        elif b in bones: r = R.identity(n)
        else: continue
        p = PAR.get(b)
        while p and p not in Q: p = PAR.get(p)
        Q[b] = Q[p] * r if p else r
    return Q
def sole(sk, sd, A, Qf): return {p: A + Qf.apply(sk.off(sd + 'Foot', sd + p)) for p in SOLE}
def move(sk, src, m):
    n = m['frames']; Q = world(m, sk.bones); P0 = src.fk({b: Q.get(b, Q['hips']) for b in src.bones}, np.array(m['hips'], float)); ln = lambda s: sum(np.linalg.norm(s.off('left' + a, 'left' + b)) for a, b in (('UpperLeg', 'LowerLeg'), ('LowerLeg', 'Foot'))); k = ln(sk) / ln(src); T = sk.T
    j0 = (src.T['leftUpperLeg'] + src.T['rightUpperLeg']) / 2 - src.T['hips']; j1 = (T['leftUpperLeg'] + T['rightUpperLeg']) / 2 - T['hips']; hips = np.array(m['hips'], float); pel = hips + Q['hips'].apply(j0); foot = {}
    dy = T['leftFoot'][1] - k * src.T['leftFoot'][1]   # くるぶしの高さの差（靴底の厚み）
    for sd in SG:
        S0 = sole(src, sd, P0[sd + 'Foot'], Q[sd + 'Foot']); v = np.stack([np.r_[0, np.linalg.norm(np.diff(S0[p], axis=0), axis=1)] for p in SOLE]); w = np.exp(-(v - v.min(0)) / .0015); w = lowpass((w / w.sum(0)).T, 1.5); w /= w.sum(1, keepdims=True)   # 靴底のうち、元の人が床に止めている点を、このキャラの靴底の同じ点に合わせる（靴の長さの割合がちがうため）
        a = sum(w[:, [i]] * (S0[p] * k - Q[sd + 'Foot'].apply(sk.off(sd + 'Foot', sd + p))) for i, p in enumerate(SOLE)); a[:, 1] = P0[sd + 'Foot'][:, 1] * k + dy; low = np.min([v[:, 1] for v in sole(sk, sd, a, Q[sd + 'Foot']).values()], 0); a[:, 1] += lowpass(maximum_filter1d(np.maximum(-low, 0), 5), 1.2); foot[sd] = a
    hp = pel * k + [0, dy, 0] - Q['hips'].apply(j1); reach = ln(sk) * .9985; up = np.full(n, 9.)
    for sd in SG: j = Q['hips'].apply(sk.off('hips', sd + 'UpperLeg')); d = foot[sd] - hp - j; up = np.minimum(up, d[:, 1] + np.sqrt(np.maximum(reach ** 2 - d[:, 0] ** 2 - d[:, 2] ** 2, 0)))
    hp[:, 1] += -lowpass(maximum_filter1d(np.maximum(-up, 0), 7), 1.5); miss = 0.
    for sd in SG:
        # 膝の向きは元の人のまま。骨の長さの割合がちがう分だけ、足首が合うように直す
        A = hp + Q['hips'].apply(sk.off('hips', sd + 'UpperLeg')); L = [np.linalg.norm(sk.off(sd + a, sd + b)) for a, b in (('UpperLeg', 'LowerLeg'), ('LowerLeg', 'Foot'))]; pole = unit(P0[sd + 'LowerLeg'] - (P0[sd + 'UpperLeg'] + P0[sd + 'Foot']) / 2); K, C, ms = sk.two(A, foot[sd], *L, pole); on = np.concatenate([np.arange(a, b + 1) for a, b in m['contacts'][sd]] or [[]]).astype(int); miss = max(miss, float(ms[on].max()) if len(on) else 0.)   # in midairの足は、届く所まででよい
        for b, a, c in ((sd + 'UpperLeg', A, K), (sd + 'LowerLeg', K, C)):
            d0 = Q[b].apply(unit(sk.off(b, sd + ('LowerLeg' if 'Upper' in b else 'Foot')))); d1 = unit(c - a); x = np.cross(d0, d1); s = np.linalg.norm(x, axis=1, keepdims=True); Q[b] = R.from_rotvec(x / np.maximum(s, 1e-9) * np.arctan2(s, (d0 * d1).sum(1, keepdims=True))) * Q[b]
    # 腕: 胴へ入るコマだけ、ひじを外へ開く
    P = sk.fk(Q, hp); open_ = {}
    for sd, g in SG.items():
        arm = [b for b in sk.bones if b.startswith(sd) and not any(x in b for x in ('Leg', 'Foot', 'Toe', 'Shoulder'))]; ax = Q['chest'].apply([0, 0, 1.]); done = np.zeros(n, bool); need = np.zeros(n); A = P[sd + 'UpperArm']; e, w = P[sd + 'LowerArm'] - A, P[sd + 'Hand'] - A
        for deg in range(0, 57, 3): r = R.from_rotvec(ax * np.radians(deg * g)); c = sk.clash(A, A + r.apply(e), A + r.apply(w), Q['chest'], P['chest']); done |= c <= .008; need[~done] = min(deg + 3, 57)
        need = lowpass(maximum_filter1d(need, 17), 3.) if need.max() else need; r = R.from_rotvec(ax * np.radians(need * g)[:, None]); open_[sd] = need.max()
        for b in arm: Q[b] = r * Q[b]
    # 床についた手は、指を開く。手のひら（手首と中指の付け根の低い方から厚みの分下）が床から3cm以内で下を向き、ほぼ止まって0.2秒以上続くコマ。前後0.1秒でつなぐ
    P = sk.fk(Q, hp); flat = {}
    for sd in SG:
        h, k_ = P[sd + 'Hand'], P[sd + 'MiddleProximal']; on = (np.minimum(h[:, 1], k_[:, 1]) - .015 * sk.scale < .03) & (np.r_[0, np.linalg.norm(np.diff(h[:, [0, 2]], axis=0), axis=1)] * m['fps'] < .8) & (Q[sd + 'Hand'].apply([0, -1, 0])[:, 1] < -.5); on = binary_opening(on, np.ones(12)); w = uniform_filter1d(maximum_filter1d(on.astype(float), 7), 7); flat[sd] = int(on.sum())
        if not on.any(): continue
        F = [b for b in sk.bones if b.startswith(sd) and any(x in b for x in ('Thumb', 'Index', 'Middle', 'Ring', 'Little'))]; L = {b: Q[PAR[b]].inv() * Q[b] for b in F}
        for b in F: Q[b] = Q[PAR[b]] * R.from_rotvec(L[b].as_rotvec() * (1 - w)[:, None])
    P = sk.fk(Q, hp); bad = []; num = dict(arm_spread_deg=[int(open_[s]) for s in SG], leg_reach_error_mm=round(float(miss) * 1000, 1))
    if any(flat.values()): num['hand_on_floor_frames'] = [flat[s] for s in SG]
    slide = sink = 0.
    for sd in SG:
        S = sole(sk, sd, P[sd + 'Foot'], Q[sd + 'Foot']); sink = max(sink, -min(v[:, 1].min() for v in S.values()))
        for a, b in m['contacts'][sd]:   # 軸足は回ってよい。靴底のどこか1点が、床に止まっているか
            if b > a: slide = max(slide, float(np.min([np.linalg.norm(np.diff(v[a:b + 1, [0, 2]], axis=0), axis=1) for v in S.values()], 0).max()))
    cl = max(float(sk.clash(P[s + 'UpperArm'], P[s + 'LowerArm'], P[s + 'Hand'], Q['chest'], P['chest']).max()) for s in SG); num.update(foot_slide_mm_per_frame=round(slide * 1000, 1), floor_penetration_mm=round(float(sink) * 1000, 1), arm_penetration_mm=round(cl * 1000, 1))
    for no, s in ((miss > .006, 'Leg cannot reach'), (slide > .012, 'Planted foot slides'), (sink > .008, 'Foot penetrates the floor'), (cl > .016, 'Arm penetrates the torso')):
        if no: bad.append(s)
    face = dict(angry=[.55] * n); cam = dict(mm=45, shots=[dict(t=[0, max((n - (0 if m['loop'] else 1)) / m['fps'], 1.2)], yaw=[70, 40, -25], up=[14, 8, 4], see=[2.7, 2.3, 2.5], at='hips')])
    out = clip(sk, m['name'], m['label'], m['fps'], Q, hp, loop=m['loop'], contacts=m['contacts'], face=face, camera=cam); v, at, b = spin(out); num.update(joint_turn_deg_per_frame=round(v, 1), joint_turn_at=round(at, 2), joint=b)
    if v > 125: bad.append(f'{b} turns {v:.0f} degrees in one frame at {at:.2f}s')   # 正常な技の最大は118（下段げりの腕）
    info = dict(name=m['name'], label=m['label'], frames=n, fps=m['fps'], loop=m['loop'], travel=np.round(hp[-1] - hp[0], 3).tolist())
    if m['name'] in HIT or 'kick' in m['name']:   # 技の表: いちばん伸びる手足と、伸びている間のコマ
        q = HIT.get(m['name'], 'Foot'); f = hp * [1, 0, 1]; ext = {sd: np.linalg.norm((P[sd + q] - f)[:, [0, 2]], axis=1) for sd in SG}; pk = m['peak']; w = slice(max(pk - 12, 0), pk + 13); sd = max(SG, key=lambda s: ext[s][w].max()); e = ext[sd]; i = w.start + int(e[w].argmax()); on = e > e[0] + .8 * (e[i] - e[0]); a = b = i
        while a > 0 and on[a - 1]: a -= 1
        while b < n - 1 and on[b + 1]: b += 1
        info.update(limb=sd + q, startup=a, active=[a, b], peak=i, recovery=n - 1 - b, hit=np.round(P[sd + q][i], 3).tolist(), reach=round(float(e[i]), 3), height=round(float(P[sd + q][i, 1]), 3))
    out['marks'] = dict(peak=info.get('peak', m['peak']))
    return out, info, num, bad
def load(): return json.loads(gzip.decompress(open(H + '/data/fight.json.gz', 'rb').read()))
def main(vrm, out, names=None):
    D = load(); sk = Skel(vrm); src = {None: Src(D['rest']), **{k: Src(v) for k, v in D['rests'].items()}}; os.makedirs(out, exist_ok=True); T, ng = [], 0
    for m in D['moves']:
        if names and m['name'] not in names: continue
        c, i, num, bad = move(sk, src[m.get('rest')], m); json.dump(c, open(f'{out}/{m["name"]}.clip.json', 'w'), ensure_ascii=False, separators=(',', ':')); T.append({**i, 'pass': not bad}); ng += bool(bad); print(f"{m['name']}（{m['label']}）", num, 'PASS' if not bad else 'FAIL: ' + '、'.join(bad))
    json.dump(dict(credit=D['credit'], height=round(float(sk.T['hips'][1]), 3), moves=T), open(out + '/moves.json', 'w'), ensure_ascii=False, indent=1); print('PASS' if not ng else f'FAIL: {ng} moves'); return not ng
if __name__ == '__main__': sys.exit(0 if main(sys.argv[1], sys.argv[2], sys.argv[3].split(',') if len(sys.argv) > 3 else None) else 1)
