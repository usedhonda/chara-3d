// 見せるカメラ（透視投影）と、奥行きの分かる床。撮影（shot.js）と、見るページ（view.js）の両方が使う
// camera = { mm, shots: [{ t:[始め,終わり], yaw, up, see, at, mm }] }
//   yaw 向き（度。0が正面、90が本人の左がわ） up 見下ろす角度（度） see 見る先で画面の高さに入る長さ（m） mm 焦点距離（縦24mmのフィルム）
//   数1つなら止まったまま。並びなら、同じ間かくで順に通る（始めと終わりはゆっくり = ベジェ補間）
//   at 見る先。"head"・"chest"・"hips"・"hands"（両手の真ん中）・"feet"、[x,y,z]、またはそれらの並び
import { THREE } from './core.js';
import { softMap } from './stage.js';
const V = THREE.Vector3, RAD = Math.PI / 180, ease = u => u * u * (3 - 2 * u);
function along(v, u) {   // 並びの値を、なめらかな曲線（Catmull-Rom）で通る
  if (!Array.isArray(v)) return v; const n = v.length - 1; if (!n) return v[0];
  const x = Math.min(u * n, n - 1e-9), i = Math.floor(x), f = x - i, g = k => v[Math.max(0, Math.min(n, k))];
  return .5 * (2 * g(i) + (g(i + 1) - g(i - 1)) * f + (2 * g(i - 1) - 5 * g(i) + 4 * g(i + 1) - g(i + 2)) * f * f + (3 * g(i) - g(i - 1) - 3 * g(i + 1) + g(i + 2)) * f * f * f);
}
export class CamPath {
  constructor(vrm, C) { this.vrm = vrm; this.C = C; this.end = Math.max(...C.shots.map(s => s.t[1])); this.last = null; this.soft = null; }
  target(a) {
    if (Array.isArray(a)) return new V(...a); const h = this.vrm.humanoid, w = n => h.getRawBoneNode(n).getWorldPosition(new V());
    if (a === 'hands') return w('leftHand').add(w('rightHand')).multiplyScalar(.5); if (a === 'feet') { const p = w('leftFoot').add(w('rightFoot')).multiplyScalar(.5); p.y = .16; return p; }
    if (a === 'head') { const p = w('head'); p.y += .07; return p; } if (a === 'chest') return w(h.getRawBoneNode('upperChest') ? 'upperChest' : 'chest'); if (a === 'hips') return w('hips');
    throw new Error('camera.at must be head, chest, hips, hands, feet, or [x,y,z]: ' + a);
  }
  // time 秒のカメラ。dt は前のコマからの秒（体の細かなゆれを追わないように、見る先を少し遅らせる）
  at(time, dt = 0) {
    const S = this.C.shots, i = Math.max(0, S.findLastIndex(s => time >= s.t[0] - 1e-6)), s = S[i], u = ease(Math.min(1, Math.max(0, (time - s.t[0]) / (s.t[1] - s.t[0])))), cut = i !== this.last; this.last = i;
    const list = Array.isArray(s.at) && typeof s.at[0] !== 'number' ? s.at : [s.at || 'chest'], P = list.map(a => this.target(a)), c = new V(...['x', 'y', 'z'].map(k => along(P.map(p => p[k]), u)));
    if (cut || !this.soft || !dt) this.soft = c.clone(); else this.soft.lerp(c, 1 - Math.exp(-dt * 9));
    const fov = 2 * Math.atan(12 / along(s.mm || this.C.mm || 50, u)), d = along(s.see, u) / 2 / Math.tan(fov / 2), y = along(s.yaw, u) * RAD, e = along(s.up ?? 6, u) * RAD;
    const pos = new V(Math.sin(y) * Math.cos(e), Math.sin(e), Math.cos(y) * Math.cos(e)).multiplyScalar(d).add(this.soft); pos.y = Math.max(pos.y, .06);
    return { pos, target: this.soft.clone(), fov: fov / RAD, cut };
  }
}
// 市松の床と、丸くぼかした影。遠くは背景の色へとける
export class Floor {
  constructor(sc, BG, clip, room = false) {   // room = 背景の部屋がある。市松と台の影は出さず、足の影だけ
    const bg = new THREE.Color(BG), g = this.g = new THREE.Group(), R = 8, T = this.T = .45, N = Math.ceil(R / T), v = [], c = [], ix = [], tone = [.93, .865];
    for (let i = -N; i < N; i++) for (let j = -N; j < N; j++) { const k = tone[(i + j) & 1], o = v.length / 3; if (Math.hypot(i + .5, j + .5) * T > R) continue; for (const [a, b] of [[0, 0], [1, 0], [1, 1], [0, 1]]) { const x = (i + a) * T, z = (j + b) * T, q = bg.clone().multiplyScalar(k).lerp(bg, THREE.MathUtils.smoothstep(Math.hypot(x, z), R * .25, R * .92)); v.push(x, 0, z); c.push(q.r, q.g, q.b); } ix.push(o, o + 2, o + 1, o, o + 3, o + 2); }
    const b = new THREE.BufferGeometry(); b.setAttribute('position', new THREE.Float32BufferAttribute(v, 3)); b.setAttribute('color', new THREE.Float32BufferAttribute(c, 3)); b.setIndex(ix);
    const m = this.tiles = new THREE.Mesh(b, new THREE.MeshBasicMaterial({ vertexColors: true, toneMapped: false })); m.position.y = -.005; m.renderOrder = -4; m.frustumCulled = false; g.add(m);
    const map = softMap();
    const dark = (w, d) => { const s = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false, toneMapped: false })); s.rotation.x = -Math.PI / 2; s.position.y = -.002; s.renderOrder = -1; g.add(s); return s; };
    this.foot = dark(.72, .72); this.room(room); const t = room ? null : clip?.props?.table; if (t) { const s = dark(1.7, 1.0), p = t.pos[0]; s.position.x = p[0]; s.position.z = p[2]; } sc.add(g);
  }
  room(on) { this.tiles.visible = !on; this.foot.position.y = on ? .003 : -.002; }
  // 歩いた先でも床が続くように、市松の2枚分ずつずらして付いていく（床の目は動いて見えない）
  follow(x, z) { const s = this.T * 2; this.tiles.position.x = Math.round(x / s) * s; this.tiles.position.z = Math.round(z / s) * s; this.foot.position.x = x; this.foot.position.z = z; }
  remove() { this.g.parent?.remove(this.g); }
}
