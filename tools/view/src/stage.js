// 動きのJSONに入っている道具（props）、お湯（streams）、表情（face）、目の向き（look）を、その時刻に合わせる
import * as THREE from 'three';
const lin = c => { const k = new THREE.Color().setRGB(c[0] / 255, c[1] / 255, c[2] / 255, THREE.SRGBColorSpace); return k; };
const qa = new THREE.Quaternion(), qb = new THREE.Quaternion();
// 器の中の飲み物: 器の向きの逆から、水平な面を器の中の座標で求め、面より上の点を面まで下げる。横の広がりは、その高さの器の太さに合わせる。量（面の下の体積）は変えない
const up = new THREE.Vector3(), qi = new THREE.Quaternion();
function pour(L, lv, q) {
  const { geo, v0, H, bin } = L, P = geo.attributes.position, n = v0.length / 3; up.set(0, 1, 0).applyQuaternion(qi.copy(q).invert()); const uy = Math.max(up.y, .2), sx = up.x / uy, sz = up.z / uy, rad = y => { const f = Math.min(Math.max(y / H, 0), 1) * 40, i = Math.min(Math.floor(f), 39); return bin[i] + (bin[i + 1] - bin[i]) * (f - i); }, cut = (h, x, z) => Math.min(Math.max(h - sx * x - sz * z, 0), H);
  const steep = Math.hypot(sx, sz); let h = lv * H;
  if (steep > .02) { const vol = k => { let s = 0; for (let a = 0; a < 16; a++) for (let b = 1; b <= 5; b++) { const r = bin[0] * (b - .5) / 5, t = a / 16 * 2 * Math.PI; s += cut(k, r * Math.cos(t), r * Math.sin(t)) * r; } return s; }, want = lv * H * (() => { let s = 0; for (let b = 1; b <= 5; b++) s += 16 * bin[0] * (b - .5) / 5; return s; })(); let a = -H * 3, b = H * 4; for (let i = 0; i < 24; i++) { h = (a + b) / 2; if (vol(h) < want) a = h; else b = h; } }
  for (let i = 0; i < n; i++) { const x = v0[i * 3], y = v0[i * 3 + 1], z = v0[i * 3 + 2], r = Math.hypot(x, z), f = y / H, r0 = rad(y); let c = r > 1e-6 ? r / r0 : 0, Y = f * cut(h, x, z), k = c * rad(Y) / Math.max(r, 1e-6); if (r > 1e-6) { Y = f * cut(h, x * k, z * k); } else k = 1; P.setXYZ(i, x * k, Y, z * k); }
  P.needsUpdate = true;
}
// 丸くぼかした影の絵
let soft; export const softMap = () => { if (soft) return soft; const cv = document.createElement('canvas'); cv.width = cv.height = 128; const x = cv.getContext('2d'), g = x.createRadialGradient(64, 64, 4, 64, 64, 64); g.addColorStop(0, 'rgba(0,0,0,.36)'); g.addColorStop(.45, 'rgba(0,0,0,.27)'); g.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = g; x.fillRect(0, 0, 128, 128); return soft = new THREE.CanvasTexture(cv); };
export class Stage {
  constructor(scene) { this.root = new THREE.Group(); scene.add(this.root); this.clip = null; }
  // room = 背景の部屋を出している。部屋に入っている物（room の印）は、ここでは描かない
  use(clip, room = false) {
    if (this.clip === clip) return; this.root.traverse(o => o.geometry?.dispose()); this.root.clear(); this.clip = clip; this.props = {}; this.shade = []; this.str = []; if (!clip) return;
    for (const name in clip.props || {}) {
      const d = clip.props[name], g = new THREE.Group(); g.name = 'prop_' + name; g.userData.level = [];
      for (const p of d.shape.parts) {
        const n = p.v.length / 3, geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(p.v, 3)); const col = new Float32Array(p.c.length), c = new THREE.Color();
        for (let i = 0; i < n; i++) { c.setRGB(p.c[i * 3], p.c[i * 3 + 1], p.c[i * 3 + 2], THREE.SRGBColorSpace); col.set([c.r, c.g, c.b], i * 3); }
        geo.setAttribute('color', new THREE.BufferAttribute(col, 3)); geo.setIndex(p.t);
        const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, toneMapped: false, side: THREE.DoubleSide, transparent: p.alpha < 1, opacity: p.alpha, depthWrite: p.alpha === 1 })); if (p.alpha < 1) { m.renderOrder = 6; const k = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false, side: THREE.DoubleSide, stencilWrite: true, stencilRef: 1, stencilZPass: THREE.ReplaceStencilOp })); k.renderOrder = 5; g.add(k); } let host = g;
        if (p.level) { host = new THREE.Group(); host.position.y = p.base; g.add(host); let H = 0; const bin = new Float32Array(41); for (let i = 0; i < n; i++) H = Math.max(H, p.v[i * 3 + 1]); for (let i = 0; i < n; i++) { const r = Math.hypot(p.v[i * 3], p.v[i * 3 + 2]), b = Math.round(p.v[i * 3 + 1] / H * 40); bin[b] = Math.max(bin[b], r); } let last = 0; const pts = []; for (let b = 0; b <= 40; b++) if (bin[b] > 0) pts.push([b, bin[b]]); for (let b = 0; b <= 40; b++) { while (last < pts.length - 2 && pts[last + 1][0] < b) last++; const [a0, r0] = pts[last], [a1, r1] = pts[Math.min(last + 1, pts.length - 1)]; bin[b] = a1 > a0 ? r0 + (r1 - r0) * Math.min(Math.max((b - a0) / (a1 - a0), 0), 1) : r0; } g.userData.level.push({ host, geo, full: +p.level || 1, v0: Float32Array.from(p.v), H, bin }); } host.add(m);
        if (p.line) { const lg = geo.clone(), v = lg.attributes.position; for (let i = 0; i < n; i++) v.setXYZ(i, p.v[i * 3] + p.n[i * 3] * p.line, p.v[i * 3 + 1] + p.n[i * 3 + 1] * p.line, p.v[i * 3 + 2] + p.n[i * 3 + 2] * p.line); lg.deleteAttribute('color'); const om = new THREE.MeshBasicMaterial({ color: lin([62, 46, 38]), side: THREE.BackSide, toneMapped: false }), o = new THREE.Mesh(lg, om); if (p.alpha < 1) { o.renderOrder = 7; om.transparent = true; om.stencilWrite = true; om.stencilRef = 1; om.stencilFunc = THREE.NotEqualStencilFunc; } host.add(o); }
      }
      g.visible = !(room && d.room); this.root.add(g); this.props[name] = g;
    }
    const T = clip.props?.table;   // 台に置いた物の影。持ち上げると、うすくなる
    if (T) {
      const v = T.shape.parts[0].v, p = T.pos[0], lim = [0, 1, 2].map(k => { let a = 1e9, b = -1e9; for (let i = k; i < v.length; i += 3) { a = Math.min(a, v[i]); b = Math.max(b, v[i]); } return [a + p[k], b + p[k]]; }); this.top = lim;
      for (const name in this.props) { if (name === 'table') continue; const q = clip.props[name].shape.parts[0].v; let h = 0, r = 0; for (let i = 1; i < q.length; i += 3) h = Math.max(h, q[i]); for (let i = 0; i < q.length; i += 3) if (q[i + 1] < h * .3) r = Math.max(r, Math.hypot(q[i], q[i + 2])); const s = new THREE.Mesh(new THREE.PlaneGeometry(r * 3.3, r * 3.3), new THREE.MeshBasicMaterial({ map: softMap(), transparent: true, depthWrite: false, toneMapped: false })); s.rotation.x = -Math.PI / 2; s.renderOrder = 1; this.root.add(s); this.shade.push([s, name]); }
    }
    for (const s of clip.streams || []) { const N = 14, M = 8, geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(N * M * 3), 3)); const ix = []; for (let i = 0; i < N - 1; i++) for (let j = 0; j < M; j++) { const a = i * M + j, b = i * M + (j + 1) % M; ix.push(a, a + M, b, b, a + M, b + M); } geo.setIndex(ix); const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: lin(s.color), toneMapped: false, side: THREE.DoubleSide, transparent: true, opacity: .92 })); m.frustumCulled = false; m.renderOrder = 4; this.root.add(m); this.str.push({ s, m, N, M }); }
  }
  // time 秒の形にする。off = くりかえしで進んだ分
  update(time, off = { x: 0, z: 0 }) {
    const c = this.clip; if (!c) return; const n = c.frames, L = c.loop; let f = Math.min(Math.max(time * c.fps, 0), L ? n - 1e-6 : n - 1); const i = Math.floor(f + 1e-6), k = Math.max(f - i, 0), j = L ? (i + 1) % n : Math.min(i + 1, n - 1), wrap = L && j < i && c.travel ? c.travel : [0, 0, 0], at = (a, x) => a[Math.min(x, a.length - 1)], mix = (a, b) => a.map((v, q) => v + (b[q] - v) * k);
    this.root.position.set(off.x, 0, off.z);
    for (const name in this.props) { const d = c.props[name], g = this.props[name], still = d.pos.length === 1, p1 = at(d.pos, j); g.position.fromArray(mix(at(d.pos, i), still ? p1 : p1.map((v, q) => v + wrap[q]))); g.quaternion.copy(qa.fromArray(at(d.rot, i)).slerp(qb.fromArray(at(d.rot, j)), k)); const lv = d.level ? at(d.level, i) + (at(d.level, j) - at(d.level, i)) * k : (d.shape.parts.some(p => p.level) ? d.fill ?? .8 : 1); for (const h of g.userData.level) { h.host.visible = lv > .01; pour(h, lv * h.full, g.quaternion); } }
    for (const [s, name] of this.shade) { const p = this.props[name].position, [X, Y, Z] = this.top, h = p.y - Y[1]; s.material.opacity = Math.max(0, 1 - Math.max(h, 0) / .16) ** 1.5; s.visible = h > -.02 && s.material.opacity > .01 && p.x > X[0] && p.x < X[1] && p.z > Z[0] && p.z < Z[1]; s.position.set(p.x, Y[1] + .0008, p.z); }
    for (const { s, m, N, M } of this.str) {
      // 落ちる水: いま高さ y にある水は、少し前に注ぎ口を出た水。出た時の場所と勢いから、重力だけで落とす。だから注ぎ口が動いても、出たあとの水は一緒に動かない
      const G = 9.8, V = s.v ?? .04, v = m.geometry.attributes.position, get = (A, x) => { const g = Math.max(x, 0), p = Math.floor(g + 1e-6), w = Math.max(g - p, 0), a = at(A, p), b = at(A, Math.min(p + 1, n - 1)); return Array.isArray(a) ? a.map((c, q) => c + (b[q] - c) * w) : a + (b - a) * w; }, F = i + k, end = get(s.b, F)[1];
      const drop = d => { const a = get(s.a, F - d * c.fps), e = get(s.dir, F - d * c.fps); return [a[0] + e[0] * V * d, a[1] + Math.min(e[1], 0) * V * d - G * d * d / 2, a[2] + e[2] * V * d]; };
      let lo = 0, hi = 1; for (let q = 0; q < 22; q++) { const d = (lo + hi) / 2; if (drop(d)[1] > end) lo = d; else hi = d; } let seen = false;
      for (let q = 0; q < N; q++) { const u = q / (N - 1), d = lo * u, [x, y, z] = drop(d), on = get(s.on, F - d * c.fps), r = on > .02 ? s.r * on * (1.15 - .35 * u) * (1 + .05 * Math.sin(u * 16 - time * 38)) : 0; seen ||= r > 0; for (let e = 0; e < M; e++) { const w = e / M * 2 * Math.PI; v.setXYZ(q * M + e, x + r * Math.cos(w), y, z + r * Math.sin(w)); } } m.visible = seen; v.needsUpdate = true;
    }
  }
  face(time) { const c = this.clip, o = {}; if (!c?.face) return o; const i = Math.min(Math.round(time * c.fps), c.frames - 1); for (const k in c.face) o[k] = c.face[k][i] || 0; return o; }
  look(time) { const c = this.clip; if (!c?.look) return null; return c.look[Math.min(Math.round(time * c.fps), c.frames - 1)]; }
}
