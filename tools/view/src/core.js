// VRM の読みこみ、姿勢、動き、撮る向き。shot.js とページで共通。寸法は config から読む
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { VRMLoaderPlugin } from '@pixiv/three-vrm';

export async function loadVRM(buf, cfg) {
  const l = new GLTFLoader(); l.register(p => new VRMLoaderPlugin(p));
  const g = await new Promise((ok, ng) => l.parse(buf, '', ok, ng)), vrm = g.userData.vrm;
  vrm.scene.traverse(o => { o.frustumCulled = false; for (const m of [o.material].flat()) if (m) { m.toneMapped = false; if (m.map) m.map.anisotropy = 8; if (m.alphaTest > 0) m.alphaToCoverage = true; } });
  for (const m of vrm.materials || []) m.update?.(0);   // 透ける境目（alphaTest）は update で初めて描く側に渡る
  vrm.scene.updateMatrixWorld(true);
  // T の形（0 回転）での生の骨の向きを覚える。立ち姿からの回転 E（x 本人の左、y 上、z 前）を骨ごとに当てる
  const h = vrm.humanoid, R = {};
  for (const n of Object.keys(h.humanBones)) { const o = h.getRawBoneNode(n); if (!o) continue; const q = new THREE.Quaternion(), p = new THREE.Quaternion(); o.getWorldQuaternion(q); o.parent.getWorldQuaternion(p); R[n] = { q: q.clone().invert(), p }; }
  const hips = h.getNormalizedBoneNode('hips'), rest = hips.getWorldPosition(new THREE.Vector3());
  vrm.scene.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(vrm.scene);
  const head = h.getRawBoneNode('head').getWorldPosition(new THREE.Vector3());
  vrm.info = { R, hipsRest: rest, height: box.max.y, headY: head.y };
  return vrm;
}

// 背景の部屋（光を焼きこんだ GLB）。動きのファイルの room に、中身ごと入っている
export async function loadRoom(r) {
  const b = Uint8Array.from(atob(r.data), c => c.charCodeAt(0)), g = await new Promise((ok, ng) => new GLTFLoader().parse(b.buffer, '', ok, ng)), o = g.scene;
  o.traverse(m => { m.frustumCulled = false; for (const k of [m.material].flat()) if (k) { k.toneMapped = false; if (k.map) k.map.anisotropy = 8; } });
  o.scale.setScalar(r.scale || 1); o.position.fromArray(r.pos || [0, 0, 0]); o.rotation.y = (r.yaw || 0) * Math.PI / 180; o.updateMatrixWorld(true); return o;
}

// ---- 姿勢 = { q: { 骨名: Quaternion }, hips: Vector3（世界の位置） } ----
const e = new THREE.Euler(), t = new THREE.Quaternion();
export function standPose(vrm, E = {}) {
  const q = {}, { R, hipsRest } = vrm.info;
  for (const n in R) { const v = E[n] || [0, 0, 0]; e.set(v[0] * Math.PI / 180, v[1] * Math.PI / 180, v[2] * Math.PI / 180, v[3] || 'ZYX'); q[n] = R[n].p.clone().multiply(t.setFromEuler(e)).multiply(R[n].q); }
  const h = hipsRest.clone(); if (E._hips) h.y += E._hips;   // 立ち姿の腰の高さ（T-poseとの差、m）
  return { q, hips: h };
}
export function tPose(vrm) { const q = {}; for (const n in vrm.info.R) q[n] = new THREE.Quaternion(); return { q, hips: vrm.info.hipsRest.clone() }; }
export function namedPose(vrm, p, cfg) { if (p === 'T') return tPose(vrm); if (!p || p === 'stand') return standPose(vrm, cfg.stand || {}); return standPose(vrm, { ...(cfg.stand || {}), ...p }); }
export function applyPose(vrm, P) {
  vrm.sash = P.sash || null;
  const h = vrm.humanoid; for (const n in P.q) h.getNormalizedBoneNode(n).quaternion.copy(P.q[n]);
  const node = h.getNormalizedBoneNode('hips'); node.parent.updateWorldMatrix(true, false); node.position.copy(P.hips); node.parent.worldToLocal(node.position);
}
export function mixPose(a, b, k) {
  const q = {}; for (const n in a.q) q[n] = a.q[n].clone().slerp(b.q[n] || a.q[n], k);
  const s = a.sash && k < 1 ? { ...a.sash, w: (a.sash.w0 ?? a.sash.w) * (1 - k), w0: a.sash.w0 ?? a.sash.w } : null;   // 動きから立ち姿へ戻る間は、計算ずみの帯から、ゆれる骨の帯へなめらかに渡す
  return { q, hips: a.hips.clone().lerp(b.hips, k), sash: s };
}

// ---- 動き（chara-3d-motion/1） ----
export const duration = c => (c.loop ? c.frames : c.frames - 1) / c.fps;
// 何周目の何秒か。体と道具が、継ぎ目で同じ周になるように、必ずここで決める
export const lap = (c, time) => { const d = duration(c); if (!c.loop) return [0, Math.min(Math.max(time, 0), d)]; const n = Math.floor(time / d + 1e-6); return [n, Math.max(0, time - n * d)]; };
const qa = new THREE.Quaternion(), qb = new THREE.Quaternion();
export function sample(vrm, clip, time, cfg) {
  const n = clip.frames, [turns, tm] = lap(clip, time);
  let f = tm * clip.fps; if (Math.abs(f - Math.round(f)) < 1e-4) f = Math.round(f);
  const i = Math.floor(f), k = f - i, i0 = clip.loop ? i % n : Math.min(i, n - 1), i1 = clip.loop ? (i + 1) % n : Math.min(i + 1, n - 1);
  const P = standPose(vrm, cfg.stand || {}), scale = vrm.info.hipsRest.y / clip.restHips[1];
  for (const name in clip.bones) if (P.q[name]) { const a = clip.bones[name], m = a.length - 1; P.q[name].copy(qa.fromArray(a[Math.min(i0, m)]).slerp(qb.fromArray(a[Math.min(i1, m)]), k)).normalize(); }
  const h0 = clip.hipsPos[i0], h1 = clip.hipsPos[i1];
  P.hips.set(h0[0] + (h1[0] - h0[0]) * k, h0[1] + (h1[1] - h0[1]) * k, h0[2] + (h1[2] - h0[2]) * k).multiplyScalar(scale);
  if (clip.loop && clip.travel) { const c = turns; P.travel = { x: clip.travel[0] * c * scale, z: clip.travel[2] * c * scale }; if (i1 < i0) { P.hips.x += clip.travel[0] * k * scale; P.hips.z += clip.travel[2] * k * scale; } P.hips.x += P.travel.x; P.hips.z += P.travel.z; }   // 歩き: くりかえすたびに、1周で進む分だけ前へ
  if (clip.sash) P.sash = { c: clip.sash, i0, i1, k, w: 1 };
  return P;
}
// 帯の先: 動きごとに、ズボンの形にぶつけて前もって計算した向きを、ゆれる骨の結果に重ねる
function putSash(vrm) {
  const s = vrm.sash; if (!s) return; vrm.sashBones ??= s.c.names.map(n => vrm.scene.getObjectByName(n)); const A = s.c.frames[s.i0], B = s.c.frames[s.i1];
  vrm.sashBones.forEach((b, i) => { qa.fromArray(A[i]).slerp(qb.fromArray(B[i]), s.k); b.quaternion.slerp(qa, s.w); b.updateMatrix(); });
  vrm.sashBones[0].parent.updateMatrixWorld(true);
}

// 姿勢を当てると目の骨も戻るので、視線は毎回かけ直す（yaw に入れ直すと、次の update で骨へ反映される）
function look(vrm, dt) { const l = vrm.lookAt; if (l) { l.yaw = l.yaw; l.update(dt); } }
// 長い dt は 1/60 秒より細かく割って、ゆれる骨を進める
export function advance(vrm, dt) {
  vrm.humanoid.update(); look(vrm, dt); vrm.expressionManager?.update(); vrm.nodeConstraintManager?.update(); vrm.scene.updateMatrixWorld(true);
  const n = Math.max(1, Math.ceil(dt * 60 - 1e-6)); for (let i = 0; i < n; i++) vrm.springBoneManager?.update(dt / n);
  putSash(vrm);
}
// 姿勢を当てて、ゆれる骨を今の姿勢に合わせ直す
export function snap(vrm, P) {
  const dt = 0;
  if (P) applyPose(vrm, P);
  vrm.humanoid.update(); look(vrm, dt); vrm.expressionManager?.update(); vrm.nodeConstraintManager?.update(); vrm.scene.updateMatrixWorld(true); vrm.springBoneManager?.reset(); putSash(vrm);
}

// ---- 絵と同じ平行な見え方。a = 向き（45 で本人の左前）、el = 見下ろす角度、box = 絵の画素 [x0,y0,x1,y1] ----
export function ortho(cam, cfg, a, el, box, off = { x: 0, z: 0 }) {
  const { S, GROUND, CX } = cfg, r = Math.PI / 180, [x0, y0, x1, y1] = box, cx = (x0 + x1) / 2 - CX, cy = (y0 + y1) / 2;
  cam.left = -(x1 - x0) / 2 * S; cam.right = -cam.left; cam.top = (y1 - y0) / 2 * S; cam.bottom = -cam.top; cam.near = .01; cam.far = 40;
  const right = new THREE.Vector3(Math.cos(a * r), 0, -Math.sin(a * r)), b = new THREE.Vector3(Math.sin(a * r), 0, Math.cos(a * r)).multiplyScalar(Math.cos(el * r)).add(new THREE.Vector3(0, Math.sin(el * r), 0));
  const c = new THREE.Vector3(off.x, (GROUND - cy) * S, off.z).addScaledVector(right, cx * S);
  cam.position.copy(c).addScaledVector(b, 10); cam.up.set(0, 1, 0); if (Math.abs(el) > 85) cam.up.set(-Math.sin(a * r), 0, -Math.cos(a * r)); cam.lookAt(c); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
}
// 「全身」「上半身」「顔」の範囲（絵の画素）。config の views があればそれを使う
export function viewBox(vrm, cfg, name) {
  if (cfg.views?.[name]) return cfg.views[name];
  const { S, GROUND, CX } = cfg, { height: H, headY, hipsRest } = vrm.info;
  const b = (top, bottom, w) => [CX - w / 2 / S, GROUND - top / S, CX + w / 2 / S, GROUND - bottom / S].map(Math.round);
  if (name === '上半身') return b(H + .05, hipsRest.y - .05, (H + .1 - hipsRest.y) * .9);
  if (name === '顔') return b(H + .03, headY - .09, H + .12 - headY);
  return b(H + .09, -.07, (H + .16) * .62);
}
export { THREE };
