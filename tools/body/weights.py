"""骨ごとの重み。関節の位置（記入表の joints）から自動で決まる"""
import numpy as np
from shape import ss
SD = {1: 'left', -1: 'right'}
def hat3(t): t = np.clip(t, 0, 1); return np.clip(1 - 2 * t, 0, 1), 1 - abs(2 * t - 1), np.clip(2 * t - 1, 0, 1)
class W:
    def __init__(s, q, r):
        J = {k: np.array(v, float) for k, v in q['joints'].items()}; s.J = J; s.r = r; s.q = q; s.k = (q['ground'] - q['top']) * 929 / 1486 / 929; s.sp = [('hips', J['hips'][1] - 30), ('spine', J['spine'][1] - 32), ('chest', J['chest'][1] - 30), ('upperChest', J['upperChest'][1] - 12)]; a, e, w = J['UpperArm'], J['LowerArm'], J['Hand']; s.AX = (w - a)[:2] / np.linalg.norm((w - a)[:2]); s.DE = float((e - a)[:2] @ s.AX); s.DW = float((w - a)[:2] @ s.AX); s.a = a
    def dense(s, names, w): o = np.zeros((len(w), len(s.r.nodes))); [np.add.at(o, (slice(None), s.r.ix[n]), w[:, j]) for j, n in enumerate(names)]; return o
    def torso(s, y): h = np.array([v for _, v in s.sp]); o = np.zeros((len(y), 4)); q = np.interp(-y, -h, [0, 1, 2, 3]); i = np.clip(q.astype(int), 0, 2); f = ss(q - i); n = np.arange(len(y)); o[n, i] = 1 - f; o[n, i + 1] = f; return [n for n, _ in s.sp], o
    def frac(s, V, sg): x = sg * V[:, 0]; a = s.a; return ss(.5 + (x - (a[0] + 1)) / 84. + np.maximum(V[:, 1] - (a[1] + 42), 0) / 104.)
    def arm(s, V, sg, t=None):
        sd = SD[sg]; a = s.a; x = sg * V[:, 0]; P = np.stack([x, V[:, 1]], 1) - a[:2]; d = P @ s.AX; t = s.frac(V, sg) if t is None else t; tn, tw = s.torso(V[:, 1]); h, m, l = hat3(t); c = ss((x - a[0] * .3) / (a[0] * .6)) * (1 - ss((V[:, 1] - a[1] - 25) / 34)); r = ss((d - 46) / 100); rr = P @ np.array([s.AX[1], -s.AX[0]]); u = (1 - ss((d - 8) / 140)) * (.35 + .65 * ss((rr + 17) / 34)); a0, a1, a2 = hat3(ss((d - (s.DE - 40)) / 80)); f = ss((d - (s.DE + 58)) / max(s.DW - s.DE - 75, 20)); g = ss((d - (s.DW - 13)) / 22)
        return tn + [sd + b for b in ('Shoulder', 'ArmHalf', 'ArmTop', 'ArmSwing', 'UpperArm', 'ElbowHalf', 'LowerArm', 'ForeTwist', 'Hand')], np.concatenate([tw * (h * (1 - c))[:, None], np.stack([h * c, m, l * a0 * u, l * a0 * (1 - u) * (1 - r), l * a0 * (1 - u) * r, l * a1, l * a2 * (1 - f), l * a2 * f * (1 - g), l * a2 * f * g], 1)], 1)
    def body(s, V):
        """胴。肩の近くだけ腕に引かれ、首の付け根は首に少しついて行く"""
        n, o = s.torso(V[:, 1]); D = s.dense(n, o); a = s.a
        for sg in (1, -1): sd = SD[sg]; x = sg * V[:, 0]; q = ss((x - a[0] * .45) / (a[0] * .7)) * (1 - ss((V[:, 1] - a[1] - 20) / 60)); w = s.dense(*s.arm(V, sg)); D = D * (1 - q[:, None]) + w * q[:, None]; e = .4 * np.exp(-(((x - a[0] - 2) / 26) ** 2 + ((V[:, 1] - a[1] - 48) / 34) ** 2)); D *= (1 - e)[:, None]; D[:, s.r.ix[sd + 'ArmHalf']] += e
        k = .5 * (1 - ss((V[:, 1] - 298) / 22)) if False else .5 * (1 - ss((V[:, 1] - (s.J['neck'][1] - 22)) / 24)) * (1 - ss((np.abs(V[:, 0]) - 34) / 26)); D *= (1 - k)[:, None]; D[:, s.r.ix['neck']] += k; return D
    def neck(s, V): y0, y1 = s.J['head'][1], s.J['neck'][1]; h = 1 - ss((V[:, 1] - y0 + 2) / 26); t = ss((V[:, 1] - y1 + 8) / 30); return s.dense(['head', 'neck', 'upperChest'], np.stack([h, (1 - h) * (1 - t), (1 - h) * t], 1))
    def leg(s, g):
        sg = g.sg; sd = SD[sg]; V = g.V; X, Y, Z = V.T; cz, hz, xo = g.info.T; cr, wa, kn = g.crotch, V[:, 1].min() + 8, s.J['LowerLeg'][1]; x = np.clip(sg * X / np.maximum(xo, 1), 0, 1); f = np.clip(-(Z - cz) / np.maximum(hz, 1), -1, 1); a = ss((f + 1) / 2); lo = (1 - a) * ((cr + 21) * (1 - x) + (cr - 46) * x) + a * ((cr + 21) * (1 - x) + (cr - 89) * x); up = (1 - a) * 80 + a * 39; dn = (1 - a) * 106 + a * 76; st = np.maximum(lo - up, wa); st = np.maximum(st, s.q['skirt']['rows'][0][0] + 20) if s.q.get('outfit') == 'jacket' else st; c = ss(x / .3); st = st * c + np.maximum(st, cr - 6) * (1 - c); en = np.maximum(lo + dn, st + 76); h, m, l = hat3(ss((Y - st) / (en - st))); tw = ss((Y - cr + 4) / 254); hl = 72 + s.q['leg'].get('back_bend', 0) * (1 - a); a0, a1, a2 = hat3(ss((Y - (kn - hl)) / (2 * hl))); fr = ss(f * 1.6) * (1 - ss((Y - cr - 21) / 220)); names = ['hips'] + [sd + b for b in ('HipHalf', 'ThighFront', 'ThighSwing', 'UpperLeg', 'KneeHalf', 'LowerLeg')]; w = np.stack([h, m, l * fr, l * (1 - fr) * (1 - tw) * a0, l * (1 - fr) * tw * a0, l * a1, l * a2], -1); w /= w.sum(-1, keepdims=True); nv, nu = g.P.shape[:2]; lock = ((np.abs(X) < 3) & (Y < cr)).reshape(nv, nu); return s.dense(names, smooth(w, nv, nu, 6, True, lock))
    def skirt(s, V, y0, y1):
        """前掛け: 腰から下へ行くほど、近いほうのももについて行く"""
        y = V[:, 1]; u = (y - y0) / (y1 - y0); a = ss((u - .02) / .34); L = ss(.5 + V[:, 0] / 84.); half = a * (1 - np.abs(2 * a - 1)) * .5; n = ['hips', 'leftHipHalf', 'rightHipHalf', 'leftThighSwing', 'rightThighSwing']; return s.dense(n, np.stack([1 - a, half * L, half * (1 - L), (a - half) * L, (a - half) * (1 - L)], 1))
    def hem(s, V):
        """上着: 腰から上は胴と同じ。すそへ行くほど、近いほうの脚の付け根に少しついて行く。ただし、すそが脚の付け根の関節より上なら動かさない（関節より上は、脚を上げると後ろへ引っこみ、ズボンが前へ出る）"""
        D = s.body(V); y0, y1 = s.J['hips'][1] - 20, s.q['skirt']['rows'][0][0]; a = .55 * ss((V[:, 1] - y0) / (y1 - y0)) * ss((y1 - s.J['UpperLeg'][1]) / 60); L = ss(.5 + V[:, 0] / 120.); n = ['leftHipHalf', 'rightHipHalf']; return D * (1 - a)[:, None] + s.dense(n, np.stack([a * L, a * (1 - L)], 1))
    def foot(s, V, sg, kind):
        sd = SD[sg]; y = V[:, 1]; an = s.J['Foot'][1]; to = s.J['Toes'][2]; a0, a1, a2 = hat3(ss((y - (an - 36)) / 40)) if kind == 'ankle' else (0 * y, 0 * y, 1 + 0 * y); t = ss((-V[:, 2] + to + 26) / 52) * .85 * a2; return s.dense([sd + b for b in ('LowerLeg', 'AnkleHalf', 'Foot', 'Toes')], np.stack([a0, a1, a2 - t, t], 1))
    def finger(s, g):
        from rig import FN
        sd = SD[g.sg]; t = np.repeat(g.S, g.P.shape[1]); h = .2; a = ss((t + .12) / .42); b1, b2 = ss((t - 1 + h) / (2 * h)), ss((t - 2 + h) / (2 * h)); return s.dense([sd + 'Hand'] + [sd + x for x in FN[g.name]], np.stack([1 - a, a * (1 - b1), a * b1 * (1 - b2), a * b1 * b2], 1))
    def of(s, g, all_):
        k = g.kind; V = g.flat.reshape(-1, 3) if hasattr(g, 'flat') else g.V
        if k == 'torso' and s.q.get('outfit') == 'jacket': return s.hem(V)
        if k == 'torso': return s.body(V)
        if k in ('collar', 'jcollar'): return s.body(np.c_[V[:, 0] * .5, np.maximum(V[:, 1], s.J['neck'][1] - 14), V[:, 2]])
        if k == 'waistband': return s.dense(*s.torso(np.full(len(V), np.median(V[:, 1]))))
        if g.name.startswith('ribbon'): return s.body(np.c_[V[:, 0] * .5, np.maximum(V[:, 1], s.J['neck'][1] + 4), V[:, 2]])
        if k in ('skirt', 'bow', 'bow_back'): sk = next(p for p in all_ if p.kind == 'skirt').V[:, 1]; w = s.skirt(V, sk.min(), sk.max()); return w
        if k == 'leg': return s.leg(g)
        if k in ('sleeve', 'forearm', 'palm'): return s.dense(*s.arm(V, g.sg))
        if k == 'cuff': w = s.dense(*s.arm(np.tile(V.reshape(g.P.shape).mean((0, 1)) * 1., (1, 1)), g.sg)); return np.repeat(w, len(V), 0)
        if k == 'finger': return s.finger(g)
        return s.foot(V, g.sg, k)
def smooth(w, nv, nu, it, wrap, lock=None):
    G = w.reshape(nv, nu, -1).copy(); G0 = G.copy()
    for _ in range(it):
        a = (np.roll(G, 1, 1) + np.roll(G, -1, 1)) / 2; E = np.concatenate([G[:1], G, G[-1:]], 0); G = .4 * G + .3 * a + .3 * (E[:-2] + E[2:]) / 2
        if lock is not None: G[lock] = G0[lock]
    return G.reshape(nv * nu, -1)
def top4(w): J = np.argsort(-w, 1)[:, :4]; q = np.take_along_axis(w, J, 1); q = q / q.sum(1, keepdims=True); return np.where(q > 0, J, 0), q
