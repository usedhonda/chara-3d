// One playable character: input -> state -> clip, with root motion, blending, and the striking limb exposed for hit tests.
// The page or game owns rendering. This file only needs a loaded VRM and the clips made by tools/move/fight.py.
import { THREE, sample, applyPose, mixPose, advance, snap, duration } from '../../tools/view/src/core.js';
const V = THREE.Vector3, UP = new V(0, 1, 0);
const LIMB = { rightHand: ['rightHand', 'rightMiddleProximal'], leftHand: ['leftHand', 'leftMiddleProximal'], rightFoot: ['rightFoot', 'rightToes'], leftFoot: ['leftFoot', 'leftToes'] };

// Frames kept on each side of the impact when game.json gives no timing for a move.
const WINDOW = [24, 36];

// Idle between moves: the guard that every hand-keyed move starts from, with a slow breath. It keeps the blends short.
function ready(c) {
  const n = 150, w = i => Math.sin(i / n * Math.PI * 2), q = new THREE.Quaternion(), d = new THREE.Quaternion(), bones = {}; for (const b in c.bones) bones[b] = [c.bones[b][0]];
  for (const [b, x] of [['chest', 1.3], ['spine', .8], ['leftUpperArm', -1.6], ['rightUpperArm', -1.6]]) if (c.bones[b]) bones[b] = Array.from({ length: n }, (_, i) => q.fromArray(c.bones[b][0]).multiply(d.setFromAxisAngle(new V(1, 0, 0), x * w(i) * Math.PI / 180)).toArray());
  return { ...c, name: 'ready', frames: n, loop: true, bones, hipsPos: Array.from({ length: n }, (_, i) => [c.hipsPos[0][0], c.hipsPos[0][1] - .006 * (1 + w(i)), c.hipsPos[0][2]]) };
}
export class Fighter {
  constructor(vrm, cfg, clips, moves, game) {
    this.attacks = Object.fromEntries(game.attacks.map(a => [a.id, a])); this.strikes = new Set(game.attacks.flatMap(a => a.moves)); this.timing = game.timing || {}; this.k = vrm.info.height / 1.6;   // k = body scale
    this.vrm = vrm; this.cfg = cfg; this.clips = Object.fromEntries(clips.map(c => [c.name, c])); this.moves = Object.fromEntries(moves.moves.map(m => [m.name, m]));
    this.root = new THREE.Group(); this.root.add(vrm.scene); this.pos = new V(); this.min = -Infinity; this.max = Infinity; this.weights = {}; this.blinkIn = 2; this.T = 0;
    this.clips.ready = ready(this.clips.walk_f); this.play('ready'); this.pose = this.at(0); this.put(); snap(vrm, null);
  }
  has(n) { return !!this.clips[n]; }
  // Captured kicks may face any direction. Turn each clip so its strike goes straight ahead.
  facing(c) { if (c.name === 'win') return this.winTurn ?? 0; const m = this.moves[c.name], h = c.hipsPos; if (!m?.hit || !this.strikes.has(c.name)) return 0; const p = h[m.peak], k = this.vrm.info.hipsRest.y / c.restHips[1]; return -Math.atan2(m.hit[0] - p[0] * k, m.hit[2] - p[2] * k); }
  // Horizontal hip travel at time t. Clips carry it in hipsPos, so it moves the root instead of the skeleton.
  travel(c, t) { const n = c.frames, f = Math.min(t * c.fps, n - 1), i = Math.floor(f), j = Math.min(i + 1, n - 1), k = f - i, h = c.hipsPos, s = this.vrm.info.hipsRest.y / c.restHips[1]; const [x, z] = [0, 2].map(a => (h[i][a] + (h[j][a] - h[i][a]) * k - h[0][a]) * s), y = this.yaw, S = Math.sin(y), C = Math.cos(y); return [x * C + z * S, z * C - x * S]; }
  at(t) { const c = this.clip, P = sample(this.vrm, c, Math.min(t, (c.frames - 1) / c.fps), this.cfg); P.hips.x = this.vrm.info.hipsRest.x; P.hips.z = this.vrm.info.hipsRest.z; if (this.yaw) P.q.hips.premultiply(new THREE.Quaternion().setFromAxisAngle(UP, this.yaw)); return P; }
  play(name, o = {}) {
    const c = this.clips[name]; if (!c) return false; const fps = c.fps, m = this.moves[name], hits = this.strikes.has(name), w = hits && (this.timing[name] || WINDOW);
    const cut = w && m?.peak != null ? [Math.max(0, m.peak - w[0]), Math.min(c.frames - 1, m.peak + w[1])] : [0, c.frames - 1];
    this.from = this.pose; this.mix = 0; this.fade = o.fade ?? .1; this.clip = c; this.yaw = this.facing(c); this.name = name; this.kind = o.kind || name; this.step = o.step || 0; this.loop = !!c.loop; this.t = cut[0] / fps; this.end = cut[1] / fps; this.hold = !!o.hold; this.rate = o.rate || 1; this.prev = this.travel(c, this.t); this.m = m; this.age = 0; return true;
  }
  get attacking() { return this.kind in this.attacks; }
  get busy() { return !this.loop && !this.hold; }
  // Frames until impact. Negative after it.
  get toHit() { return this.attacking ? this.m.peak - this.t * this.clip.fps : 99; }
  attack(kind) {
    const L = this.attacks[kind].moves.filter(n => this.has(n)); if (!L.length) return false;
    if (this.attacking) { if (this.toHit > -4) return false; const s = this.kind === kind ? (this.step + 1) % L.length : 0; return this.play(L[s], { kind, step: s, fade: .11 }); }   // cancel an attack once it has landed
    if (this.busy && this.age < .12) return false; return this.play(L[0], { kind, fade: .07 });
  }
  // input: { x: -1 | 0 | 1 (backward / forward), down, guard, press: name | null }
  update(dt, input) {
    this.T += dt;
    const p = input.press; if (p) { this.queued = p; this.queuedFor = .28; } else if ((this.queuedFor -= dt) < 0) this.queued = null;
    if (this.queued) { const q = this.queued, ok = q in this.attacks ? this.attack(q) : !this.busy && this.play(q, { fade: .08 }); if (ok) this.queued = null; }
    this.age += dt; this.t += dt * this.rate; const c = this.clip, free = !this.busy;
    if (this.loop) { const d = duration(c); if (this.t >= d) { this.t -= d; const e = this.travel(c, d), n = c.frames / (c.frames - 1); this.prev = [this.prev[0] - e[0] * n, this.prev[1] - e[1] * n]; } }
    else if (this.t >= this.end) { this.t = this.end; if (!this.hold) this.play('ready', { fade: .2 }); }
    if (free) { const want = input.guard ? 'block' : input.down ? 'duck' : input.x > 0 ? 'walk_f' : input.x < 0 ? 'walk_b' : 'ready'; if (this.name !== want && this.has(want)) { this.play(want, { hold: want === 'block' || want === 'duck', fade: .13 }); if (want === 'block') { this.t = .35; this.end = .75; } } }
    const v = this.travel(this.clip, this.t), dx = v[0] - this.prev[0], dz = v[1] - this.prev[1]; this.prev = v; this.pos.z = Math.min(Math.max(this.pos.z + dz, this.min), this.max); this.pos.x += dx; if (this.loop) this.pos.x *= Math.exp(-dt * 2);
    const P = this.at(this.t); if (this.from && this.mix < 1) { this.mix = Math.min(1, this.mix + dt / this.fade); const u = this.mix; this.pose = mixPose(this.from, P, u * u * (3 - 2 * u)); } else this.pose = P;
    this.put(); this.expression(dt); advance(this.vrm, dt);
  }
  put() { this.root.position.copy(this.pos); this.root.updateMatrixWorld(true); const hips = this.pose.hips.clone().add(this.pos); applyPose(this.vrm, { ...this.pose, hips });
    if (this.mix < 1) { this.vrm.humanoid.update(); const dip = Math.min(...['leftToes', 'rightToes'].map(b => this.vrm.humanoid.getRawBoneNode(b)?.getWorldPosition(new V()).y ?? 9)); if (dip < .01) { hips.y += .01 - dip; applyPose(this.vrm, { ...this.pose, hips }); } }   // a blend can push a foot through the floor for a few frames
  }
  limb(n) { const h = this.vrm.humanoid; return (LIMB[n] || [n]).map(b => h.getRawBoneNode(b)?.getWorldPosition(new V())).filter(Boolean); }
  // While a strike can hit: { move, kind, limb, points: [ankle, toes] or [wrist, knuckles] in world space, power }. Otherwise null.
  // A game with an opponent tests these points against the opponent's body and applies damage once per attack.
  get strike() { const m = this.m; if (!this.attacking || !m.limb) return null; const f = this.t * this.clip.fps; if (f < m.active[0] || f > m.active[1] + 1) return null; return { move: this.name, kind: this.kind, limb: m.limb, points: this.limb(m.limb), power: this.attacks[this.kind].power ?? 1 }; }
  expression(dt) {
    const e = this.vrm.expressionManager; if (!e) return; const has = n => !!e.getExpression(n), k = this.attacking ? Math.max(0, 1 - Math.abs(this.toHit) / 14) : 0, w = { angry: this.name === 'win' ? 0 : has('kiai') ? .55 * (1 - k) : .6, happy: this.name === 'win' ? .5 : 0, blink: 0 }; if (has('kiai')) w.kiai = k; else w.aa = k * .6;
    if ((this.blinkIn -= dt) < 0) { const b = -this.blinkIn; w.blink = b < .07 ? b / .07 : b < .11 ? 1 : Math.max(0, 1 - (b - .11) / .13); if (b > .24) this.blinkIn = 2 + (Math.sin(this.T * 91) * .5 + .5) * 3; }
    for (const n in w) if (has(n)) { this.weights[n] = n === 'blink' ? w[n] : (this.weights[n] || 0) + (w[n] - (this.weights[n] || 0)) * (1 - Math.exp(-dt * 18)); e.setValue(n, this.weights[n]); }
  }
}
