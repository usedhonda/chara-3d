"""頭の道具の共通部分。座標は正面の絵の画素（1440四方）。X は右が＋（本人の左）、Y は下が＋、Z は奥が＋。回る軸は X=0（絵の横の真ん中）"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE + '/../lib', HERE + '/../face/face']
import cv2, numpy as np
from scipy.interpolate import PchipInterpolator
CX = 720.
LUM = np.array([.114, .587, .299], 'float32')
SM = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
gb = lambda a, s: cv2.GaussianBlur(np.asarray(a, 'float32'), (0, 0), s, borderType=cv2.BORDER_REPLICATE)
el = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
def pc(x, y): f = PchipInterpolator(x, y); a, b = x[0], x[-1]; return lambda q: f(np.clip(q, a, b))
def smooth1(a, s): return cv2.GaussianBlur(np.asarray(a, 'float32')[None], (0, 0), s, borderType=cv2.BORDER_REPLICATE)[0].astype(float)
def load(W):
    h = json.load(open(W + '/head.json')); h['W'] = W
    if 'depth' not in h and os.path.exists(W + '/depth.json'): h['depth'] = json.load(open(W + '/depth.json'))   # depth.py の読み。head.json に "depth": false と書けば使わない
    return h
def curves(W): c = json.load(open(W + '/curves.json')); return c
def pushpull(I, w, sc=(1.5, 3, 6, 12, 24, 48, 96, 200)):
    """w のある所の色を、無い所へなめらかに広げる"""
    I = I.astype('float32'); w = (np.asarray(w) > 0).astype('float32'); h, wd = w.shape; c = np.zeros_like(I) + (I * w[..., None]).sum((0, 1)) / max(w.sum(), 1)
    for s in sc[::-1]:
        q = max(1, int(s / 6)); z = (max(8, wd // q), max(8, h // q)); A = cv2.GaussianBlur(cv2.resize(I * w[..., None], z, interpolation=cv2.INTER_AREA), (0, 0), s / q); W0 = cv2.GaussianBlur(cv2.resize(w, z, interpolation=cv2.INTER_AREA), (0, 0), s / q)
        v = cv2.resize(A / np.maximum(W0, 1e-6)[..., None], (wd, h), interpolation=cv2.INTER_LINEAR); k = SM(cv2.resize(W0, (wd, h), interpolation=cv2.INTER_LINEAR) / .22)[..., None]; c = c * (1 - k) + v * k
    return c
def polymask(P, h, w, up=4):
    m = np.zeros((h * up, w * up), 'uint8'); cv2.fillPoly(m, [np.rint((np.asarray(P, float) + .5) * up * 16).astype(int)], 255, cv2.LINE_8, 4); return cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype('float32') / 255
def sdist(P, x0, y0, w, h, K=1.):
    """絵の範囲（左上 x0,y0、1画素 = 1/K）で、多角形までの距離（外が＋、絵の画素）"""
    up = max(1, int(np.ceil(4 / K))); m = np.zeros((h * up, w * up), 'uint8'); q = (np.asarray(P, float) - [x0, y0] + .5) * K * up; cv2.fillPoly(m, [np.rint((q - .5) * 16).astype(int)], 1, cv2.LINE_8, 4); d = cv2.distanceTransform(1 - m, cv2.DIST_L2, 5) - cv2.distanceTransform(m, cv2.DIST_L2, 5); d = cv2.resize(d, (w, h), interpolation=cv2.INTER_AREA) if up > 1 else d; return d / (K * up)
def inside(poly, x, y):
    a, b = poly, np.roll(poly, -1, 0); r = np.zeros(len(x), bool)
    for p, q in zip(a, b): c = (p[1] > y) != (q[1] > y); r ^= c & (x < (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1] + 1e-12) + p[0])
    return r
def biggest(m, seed=None):
    n, l, s, _ = cv2.connectedComponentsWithStats(m.astype('uint8')); return l == (1 + np.argmax(s[1:, 4])) if n > 1 else m.astype(bool)
