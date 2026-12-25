// Playable page: walk and attack in an open space. Everything a game needs from the character is in fighter.js.
import { THREE, loadVRM } from '../../tools/view/src/core.js';
import { Floor } from '../../tools/view/src/show.js';
import { Fighter } from './fighter.js';
const $ = s => document.querySelector(s), P = new URLSearchParams(location.hash.slice(1)), TEST = P.has('test'), read = id => { const e = $(id), t = e.textContent.trim(); e.remove(); return t; };
const cfg = JSON.parse(read('#config')), clips = JSON.parse(read('#clips')), moves = JSON.parse(read('#moves')), game = JSON.parse(read('#game')), bin = Uint8Array.from(atob(read('#vrm')), c => c.charCodeAt(0));
const JA = P.get('lang') ? P.get('lang') === 'ja' : /^ja/.test(navigator.language), T = (en, ja) => JA ? ja : en;
const KEYS = { ArrowRight: 'fwd', KeyD: 'fwd', ArrowLeft: 'back', KeyA: 'back', ArrowDown: 'down', KeyS: 'down', KeyG: 'guard', Space: 'dash', KeyB: 'backstep', Enter: 'win' }; for (const a of game.attacks) KEYS['Key' + a.key] = a.id;
const HOLD = ['fwd', 'back', 'down', 'guard'], BUTTONS = { move: [['back', '←', T('Back', '下がる')], ['fwd', '→', T('Forward', '進む')], ['down', '↓', T('Duck', 'しゃがむ')], ['guard', 'G', T('Guard', '防ぐ')], ['dash', 'Space', T('Dash', 'ダッシュ')]], act: [...game.attacks.map(a => [a.id, a.key, T(a.label, a.ja || a.label)]), ['win', 'Enter', T('Pose', '決めポーズ')]] };
(async () => {
  const rn = new THREE.WebGLRenderer({ antialias: true, stencil: true, preserveDrawingBuffer: TEST }); let ratio = TEST ? 1.5 : Math.min(Math.max(devicePixelRatio, 1.5), 2); rn.setPixelRatio(ratio); document.body.prepend(rn.domElement);
  const sc = new THREE.Scene(); sc.background = new THREE.Color(cfg.BG); const cam = new THREE.PerspectiveCamera(30, 1, .05, 60), vrm = await loadVRM(bin.buffer, cfg); vrm.scene.traverse(o => { for (const m of [o.material].flat()) if (m?.alphaToCoverage) m.alphaToCoverage = false; });
  const floor = new Floor(sc, cfg.BG, null), me = new Fighter(vrm, cfg, clips, moves, game), k = me.k; sc.add(me.root); me.winTurn = -.75;
  const look = new THREE.Object3D(); sc.add(look); if (vrm.lookAt) vrm.lookAt.target = look;
  // A streak that follows the striking hand or foot.
  const N = 26, geo = new THREE.BufferGeometry(), pa = new Float32Array(N * 6), ca = new Float32Array(N * 8), ix = [], red = new THREE.Color('#d8323c'); for (let i = 0; i < N - 1; i++) ix.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2); geo.setAttribute('position', new THREE.BufferAttribute(pa, 3)); geo.setAttribute('color', new THREE.BufferAttribute(ca, 4)); geo.setIndex(ix);
  const ribbon = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, side: THREE.DoubleSide, depthWrite: false, toneMapped: false })); ribbon.frustumCulled = false; ribbon.renderOrder = 5; sc.add(ribbon); let trail = [], owner = null;
  const streak = dt => {
    for (const q of trail) q.age += dt; trail = trail.filter(q => q.age < .2); if (owner !== me.clip) { owner = me.clip; if (me.attacking) trail = []; }
    if (me.attacking && me.m.limb && me.toHit < 14 && me.toHit > -8) { const [b, a] = me.limb(me.m.limb); trail.unshift({ a: a.clone().add(a.clone().sub(b).multiplyScalar(.4)), b, age: 0 }); } trail.length = Math.min(trail.length, N);
    for (let i = 0; i < N; i++) { const q = trail[Math.min(i, trail.length - 1)]; if (q) { q.a.toArray(pa, i * 6); q.b.toArray(pa, i * 6 + 3); } const w = q && i < trail.length - 1 ? (1 - q.age / .2) ** 1.4 * Math.min(1, i / 2) : 0; for (const [m, g] of [[0, .62], [4, 0]]) { red.toArray(ca, i * 8 + m); ca[i * 8 + m + 3] = w * g; } }
    ribbon.visible = trail.length > 2; geo.attributes.position.needsUpdate = geo.attributes.color.needsUpdate = true;
  };
  let demo = !P.has('nodemo'), T0 = 0;
  const held = new Set(); let press = null; const marks = {};
  const down = (a, user = true) => { if (user && demo) { demo = false; held.clear(); hint(); } if (HOLD.includes(a)) held.add(a); else press = a; marks[a]?.classList.add('on'); }, up = a => { held.delete(a); marks[a]?.classList.remove('on'); };
  addEventListener('keydown', e => { const a = KEYS[e.code]; if (!a || e.metaKey || e.ctrlKey) return; e.preventDefault(); if (!e.repeat) down(a); }); addEventListener('keyup', e => { const a = KEYS[e.code]; if (a) up(a); }); addEventListener('blur', () => { for (const a in marks) up(a); });
  for (const id in BUTTONS) for (const [a, k, l] of BUTTONS[id]) { const b = document.createElement('button'); b.innerHTML = `${l}<b>${k}</b>`; b.dataset.a = a; b.tabIndex = -1; b.onpointerdown = e => { e.preventDefault(); b.setPointerCapture?.(e.pointerId); down(a); }; b.onpointerup = b.onpointercancel = () => up(a); marks[a] = b; $('#' + id).append(b); }
  const hint = () => $('#hint').textContent = demo ? T('Demo. Press any key or button to take over.', 'お手本を再生中。キーかボタンを押すと、自分で動かせます。') : T('Drag to look around. Scroll to zoom.', 'ドラッグで見回す。スクロールで寄る。'); hint();
  const C = { yaw: -62, up: 7, see: 2.65 * k, y: .92 * k, f: new THREE.Vector3(0, .92 * k, 0) }, touches = new Map(); rn.domElement.onpointerdown = e => { touches.set(e.pointerId, [e.clientX, e.clientY]); rn.domElement.setPointerCapture(e.pointerId); }; rn.domElement.onpointermove = e => { const p = touches.get(e.pointerId); if (!p) return; if (touches.size === 1) { C.yaw -= (e.clientX - p[0]) * .35; C.up = Math.min(60, Math.max(-4, C.up + (e.clientY - p[1]) * .25)); } touches.set(e.pointerId, [e.clientX, e.clientY]); }; rn.domElement.onpointerup = rn.domElement.onpointercancel = e => touches.delete(e.pointerId); rn.domElement.addEventListener('wheel', e => { e.preventDefault(); C.see = Math.min(5 * k, Math.max(.7 * k, C.see * Math.exp(e.deltaY * .0012))); }, { passive: false });
  const fit = () => { const w = innerWidth, h = innerHeight; rn.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix(); };
  // The demo presses the same buttons a player would.
  const SCRIPT = [[.5, 'fwd', .75]]; let end = 1.35;
  for (const a of game.attacks) { for (const n of a.moves) { SCRIPT.push([end, a.id]); const w = me.timing[n] || [24, 36]; end += (w[0] + Math.min(w[1], 14)) / 60 + .1; } end += .7; SCRIPT.push([end, 'back', .35], [end + .45, 'fwd', .5]); end += 1.1; }
  SCRIPT.push([end, 'win']); const LAP = end + 2.2; let di = 0, dt0 = [];
  const auto = () => { const t = T0 % LAP; if (t < (auto.p ?? 0)) { di = 0; } auto.p = t; for (; di < SCRIPT.length && SCRIPT[di][0] <= t; di++) { const [, a, len] = SCRIPT[di]; down(a, false); dt0.push([a, t + (len || .12)]); } dt0 = dt0.filter(([a, e]) => t < e && t >= e - 2 || (up(a), false)); };
  const tick = dt => {
    T0 += dt; if (demo) auto();
    me.update(dt, { x: held.has('fwd') - held.has('back'), down: held.has('down'), guard: held.has('guard'), press }); press = null; streak(dt);
    const hip = vrm.humanoid.getRawBoneNode('hips').getWorldPosition(new THREE.Vector3()); floor.follow(hip.x, hip.z); floor.foot.scale.setScalar(1 - Math.min(.45, Math.max(0, hip.y - vrm.info.hipsRest.y))); look.position.set(hip.x, 1.35 * k, hip.z + 3);
    const see = C.see * Math.max(1, .95 / cam.aspect), y = C.yaw * Math.PI / 180, e = C.up * Math.PI / 180, d = see / 2 / Math.tan(cam.fov * Math.PI / 360); C.f.lerp(new THREE.Vector3(hip.x, C.see < 1.4 * k ? 1.2 * k : Math.max(C.y, hip.y * .97), hip.z), 1 - Math.exp(-dt * 8));
    cam.position.set(Math.sin(y) * Math.cos(e), Math.sin(e), Math.cos(y) * Math.cos(e)).multiplyScalar(d).add(C.f); cam.position.y = Math.max(.08, cam.position.y); cam.lookAt(C.f); cam.setViewOffset(innerWidth, innerHeight, 0, Math.round(innerHeight * (cam.aspect < 1 ? .1 : .06)), innerWidth, innerHeight);   // keep the feet above the buttons
  };
  const draw = () => rn.render(sc, cam); fit(); addEventListener('resize', fit); $('#msg').remove(); tick(0);
  window.chara = { me, C, cam, rn, down, up, tick, draw, run: s => { for (let i = 0; i < Math.round(s * 60); i++) tick(1 / 60); draw(); } };
  if (TEST) { window.chara.run(+P.get('t') || 0); return; }
  let last = performance.now(), slow = 0; const loop = () => { const n = performance.now(), dt = Math.min((n - last) / 1000, .05); last = n; tick(dt); draw(); slow = Math.max(0, slow + (dt > .024 ? 1 : -1)); if (slow > 90 && ratio > 1) { ratio = Math.max(1, ratio / 1.4); rn.setPixelRatio(ratio); fit(); slow = 0; } requestAnimationFrame(loop); }; loop();
})().catch(e => { console.error(e); $('#msg') ? $('#msg').textContent = 'Unable to load: ' + e.message : 0; });
