"""背景の部屋（GLB）の形を読み、カメラの前に部屋の物が来ていないかを計る。camera.py が呼ぶ"""
import json, struct, numpy as np
from scipy.spatial.transform import Rotation as R
CT = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
def tris(b, r):
    """部屋の三角形（面 × 3点 × xyz）を、台本の room の大きさ・向き・場所に置いて返す。圧縮された GLB は読めないので None"""
    n = struct.unpack('<I', b[12:16])[0]; g = json.loads(b[20:20 + n]); B = b[28 + n:]; N = g['nodes']; out = []
    if set(g.get('extensionsRequired', [])) - {'KHR_materials_unlit', 'KHR_texture_transform', 'KHR_mesh_quantization'}: return None
    def acc(i, pos=False):
        a = g['accessors'][i]; v = g['bufferViews'][a['bufferView']]; k = dict(SCALAR=1, VEC3=3)[a['type']]; d = np.dtype(CT[a['componentType']]); x = np.ndarray((a['count'], k), d, B, v.get('byteOffset', 0) + a.get('byteOffset', 0), (v.get('byteStride') or d.itemsize * k, d.itemsize))
        return x.astype(int) if not pos else np.maximum(x / np.iinfo(d).max, -1.) if a.get('normalized') and d.kind != 'f' else x.astype(float)   # 整数で書かれた点（KHR_mesh_quantization）も読む
    def walk(i, M):
        a = N[i]
        if 'matrix' in a: L = np.array(a['matrix'], float).reshape(4, 4).T
        else: L = np.eye(4); L[:3, :3] = R.from_quat(a.get('rotation', [0, 0, 0, 1])).as_matrix() * np.array(a.get('scale', [1, 1, 1]), float); L[:3, 3] = a.get('translation', [0, 0, 0])
        M = M @ L
        for p in g['meshes'][a['mesh']]['primitives'] if 'mesh' in a else []:
            if p.get('mode', 4) != 4: continue
            P = acc(p['attributes']['POSITION'], True); I = acc(p['indices'])[:, 0] if 'indices' in p else np.arange(len(P)); out.append((P @ M[:3, :3].T + M[:3, 3])[I.reshape(-1, 3)])
        for c in a.get('children', []): walk(c, M)
    for i in g['scenes'][g.get('scene', 0)]['nodes']: walk(i, np.eye(4))
    return R.from_euler('y', r.get('yaw', 0), degrees=True).apply(np.concatenate(out).reshape(-1, 3) * r.get('scale', 1)).reshape(-1, 3, 3) + np.array(r.get('pos', [0, 0, 0]), float)
class Room:
    def __init__(s, T):
        s.T = T; s.c = T.mean(1); s.r = np.linalg.norm(T - s.c[:, None], axis=2).max(1); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); s.flat = np.abs(n[:, 1]) > .95 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)   # flat = 床や台の上の面
    def first(s, o, D, far, y):
        """点 o から向き D（長さ1）へ進んで、最初に当たるまでの距離。far より先と、高さ y より下の床・台の面は見ない"""
        m = (np.linalg.norm(s.c - o, axis=1) - s.r < far) & ~(s.flat & (s.c[:, 1] < y)); T = s.T[m]; out = np.full(len(D), np.inf)
        if not len(T): return out
        a = T[:, 0]; e1, e2 = T[:, 1] - a, T[:, 2] - a; q0 = o - a; q = np.cross(q0, e1); w = (e2 * q).sum(1)
        for i, d in enumerate(D):
            p = np.cross(d, e2); k = (e1 * p).sum(1); k = np.where(np.abs(k) < 1e-12, np.nan, k)
            with np.errstate(invalid='ignore'): u, v, t = (q0 * p).sum(1) / k, (q @ d) / k, w / k; h = t[(u >= 0) & (v >= 0) & (u + v <= 1) & (t > .02)]
            if len(h): out[i] = h.min()
        return out
    def view(s, C, yaw, up, see, mm, asp=.8, nx=9, ny=11):
        """見る先 C を、この向きから撮った時の (手前の物が画面をふさぐ割合, すぐ前をかすめる割合, 見る先が隠れるか)"""
        d = see / 2 * mm / 12; y, u = np.radians([yaw, up]); f = -np.array([np.sin(y) * np.cos(u), np.sin(u), np.cos(y) * np.cos(u)]); o = C - f * d; o[1] = max(o[1], .06); r = np.array([np.cos(y), 0, -np.sin(y)]); w = np.cross(r, f); h = 12 / mm
        X, Y = np.meshgrid(np.linspace(-.95, .95, nx) * h * asp, np.linspace(.95, -.95, ny) * h); D = (f + X[..., None] * r + Y[..., None] * w).reshape(-1, 3); n = np.linalg.norm(D, axis=1); t = s.first(o, D / n[:, None], .75 * d * n.max(), C[1]) / n; q = C - o; L = np.linalg.norm(q)
        return (t < .7 * d).mean(), (t < .3 * d).mean(), s.first(o, (q / L)[None], L, C[1])[0] < L - .12
