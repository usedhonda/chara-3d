// 閲覧ページ: 回す・表情・姿勢・動きの再生・視線・まばたき・口パク
import { THREE, loadVRM, loadRoom, standPose, tPose, sample, applyPose, mixPose, advance, snap, duration } from '../src/core.js';
import { Stage } from '../src/stage.js';
import { CamPath, Floor } from '../src/show.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
const $ = s => document.querySelector(s), P = new URLSearchParams(location.hash.slice(1)), msg = $('#msg'), TEST = P.has('test');
const read = id => { const e = $(id), t = e.textContent.trim(); e.remove(); return t; };
const bin = Uint8Array.from(atob(read('#vrm')), c => c.charCodeAt(0)), cfg = JSON.parse(read('#config')), CLIPS = JSON.parse(read('#clips')), ROOMS = JSON.parse(read('#rooms'));
const FACE = { 'ふつう': {}, '笑顔': { happy: 1 }, 'わらう': { laugh: 1 }, 'にっこり': { joy: 1 }, 'おだやか': { relaxed: 1 }, 'むっ': { angry: 1 }, 'しょんぼり': { sad: 1 }, 'びっくり': { surprised: 1 }, '目をとじる': { blink: 1 }, 'ウインク': { blinkLeft: 1 }, 'ウインク（右）': { blinkRight: 1 }, '気合い': { kiai: 1 } };
const MOUTH = ['aa', 'ih', 'ou', 'ee', 'oh'], SPEED = { 'ふつう': 1, '半分': .5, '4分の1': .25 }, BACK = .45, LENS = 24;
const VIEW_LABEL = { '全身': 'Full Body', '上半身': 'Upper Body', '顔': 'Face' };
const FACE_LABEL = { 'ふつう': 'Neutral', '笑顔': 'Smile', 'わらう': 'Laugh', 'にっこり': 'Joy', 'おだやか': 'Relaxed', 'むっ': 'Angry', 'しょんぼり': 'Sad', 'びっくり': 'Surprised', '目をとじる': 'Close Eyes', 'ウインク': 'Left Wink', 'ウインク（右）': 'Right Wink', '気合い': 'Intense' };
const SPEED_LABEL = { 'ふつう': '1×', '半分': '½×', '4分の1': '¼×' };
const lookup = (labels, name) => Object.keys(labels).find(key => labels[key] === name) || name;
(async () => {
  // 細かく描いて縮める。髪のふちがなめらかになる
  const rn = new THREE.WebGLRenderer({ antialias: true, stencil: true, preserveDrawingBuffer: TEST }); let ratio = TEST ? Math.min(devicePixelRatio, 2) : Math.min(Math.max(devicePixelRatio * 1.5, 2), 3); rn.setPixelRatio(ratio); document.body.prepend(rn.domElement);
  const sc = new THREE.Scene(); sc.background = new THREE.Color(cfg.BG); const cam = new THREE.PerspectiveCamera(LENS, 1, .05, 60), oc = new OrbitControls(cam, rn.domElement); oc.enableDamping = true; oc.minDistance = .5; oc.maxDistance = 30; oc.zoomToCursor = true;
  const vrm = await loadVRM(bin.buffer, cfg); sc.add(vrm.scene); vrm.scene.traverse(o => { for (const m of [o.material].flat()) if (m?.alphaToCoverage) m.alphaToCoverage = false; });  // 重なった髪のふちが同時に透けて、背景の色の点が出るのを防ぐ
  const stage = new Stage(sc);   // 道具・お湯
  for (const c of CLIPS) if (c.room) { c.room.view = await loadRoom({ ...c.room, data: ROOMS[c.room.data] }); c.room.view.visible = false; sc.add(c.room.view); }   // 背景の部屋。その動きの間だけ出す
  const showRoom = c => { for (const { room: r } of CLIPS) if (r) r.view.visible = r === c?.room; floor.room(!!c?.room); sc.background.set(c?.room?.bg || cfg.BG); };
  const em = vrm.expressionManager, head = vrm.humanoid.getRawBoneNode('head');
  const { height: H, hipsRest } = vrm.info;
  // 市松の床と影。歩きでは、体はその場に残して、床と道具を後ろへ流す（足は床の目に対してすべらない）
  const floor = new Floor(sc, cfg.BG, null), shadow = floor.foot;
  // 今の時刻の姿勢。進む動きは、進んだ分を体から引いて、床と道具へ渡す
  const pose = (c, t) => { const P = sample(vrm, c, t, cfg), off = { x: 0, z: 0 }; floor.tiles.position.set(0, -.005, 0); if (c.travel) { const s = t / duration(c), k = hipsRest.y / c.restHips[1], m = v => { const a = floor.T * 2; return ((v % a) + a) % a; }; off.x = -c.travel[0] * s * k; off.z = -c.travel[2] * s * k; P.hips.x += off.x; P.hips.z += off.z; floor.tiles.position.x = m(off.x - st.lap * c.travel[0] * k); floor.tiles.position.z = m(off.z - st.lap * c.travel[2] * k); } if (c.room) { const p = c.room.pos || [0, 0, 0]; c.room.view.position.set(p[0] + off.x, p[1], p[2] + off.z); } stage.use(c, !!c.room); stage.update(t, off); return P; };
  const clear = () => { stage.use(null); showRoom(null); floor.tiles.position.set(0, -.005, 0); };
  const look = new THREE.Object3D(); sc.add(look); if (vrm.lookAt) vrm.lookAt.target = look;

  let st, rng, q = 1;   // q = 縦長の画面で、下の操作欄をよけるために遠ざける倍率
  const VIEW = { '全身': [.535, 4.05], '上半身': [.76, 1.96], '顔': [.89, 1.05] };
  const view = (n, a = 0) => { release(); if (st.cine) { st.cine = false; marks['#cine'](); } const [y, d0] = VIEW[n], y0 = y * H, d = d0 * H * q; st.view = n; oc.target.set(st.off.x, y0, st.off.z); cam.position.set(st.off.x + Math.sin(a) * d, y0 + (n === '全身' ? .05 : 0), st.off.z + Math.cos(a) * d); const k = oc.enableDamping; oc.enableDamping = false; oc.update(); oc.enableDamping = k; };

  const marks = {};
  // 動きに入っているカメラワーク。画面をドラッグしたら、その場の見え方のまま、手で回すほうへ渡す
  const paths = new Map(), filming = () => st.cine && st.clip?.camera;
  const film = dt => { const c = st.clip; if (!paths.has(c)) paths.set(c, new CamPath(vrm, c.camera)); const p = paths.get(c), T = (c.loop ? st.lap * duration(c) : 0) + st.time, k = p.at(c.loop ? T % p.end : T, st.paused ? 0 : dt); cam.position.copy(k.pos); oc.target.copy(k.target); cam.up.set(0, 1, 0); cam.lookAt(k.target); cam.fov = k.fov; cam.updateProjectionMatrix(); st.view = null; };
  const release = () => { if (cam.fov === LENS) return; const k = Math.tan(cam.fov * Math.PI / 360) / Math.tan(LENS * Math.PI / 360); cam.position.sub(oc.target).multiplyScalar(k).add(oc.target); cam.fov = LENS; cam.updateProjectionMatrix(); };
  const grab = () => { if (filming()) { st.cine = false; marks['#cine'](); release(); } };
  for (const e of ['pointerdown', 'wheel']) rn.domElement.addEventListener(e, grab, { capture: true, passive: true });
  const row = (id, L, f) => { const el = $(id); for (const [key, label] of L) { const b = document.createElement('button'); b.textContent = label; b.dataset.k = key; b.onclick = () => f(key); el.append(b); } marks[id] = k => el.querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.k === String(k))); };
  const has = n => !!em?.getExpression(n);
  row('#view', Object.keys(VIEW).map(n => [n, VIEW_LABEL[n]]), n => view(n));
  row('#face', Object.keys(FACE).filter(n => Object.keys(FACE[n]).every(has)).map(n => [n, FACE_LABEL[n]]), n => { st.face = n; marks['#face'](n); });
  row('#mouth', MOUTH.map((n, i) => [n, ['A', 'I', 'U', 'E', 'O'][i]]), n => { st.mouth = st.mouth === n ? null : n; marks['#mouth'](st.mouth); });
  row('#pose', [['stand', 'Standing'], ['T', 'T-pose']], n => { st.pose = n; stop(); marks['#pose'](n); });
  row('#motion', CLIPS.map((c, i) => [String(i), c.label || c.name]), i => play(+i));
  row('#speed', Object.keys(SPEED).map(n => [n, SPEED_LABEL[n]]), n => { st.speed = SPEED[n]; marks['#speed'](n); });
  if (!CLIPS.length) document.querySelectorAll('#motion,[data-motion]').forEach(e => (e.closest('.r') || e).style.display = 'none');

  const tog = (id, key) => { const b = $(id); marks[id] = () => b.classList.toggle('on', !!st[key]); b.onclick = () => { st[key] = !st[key]; marks[id](); }; };
  for (const [id, k] of [['#talk', 'talk'], ['#blink', 'blink'], ['#follow', 'follow'], ['#idle', 'idle'], ['#spin', 'spin'], ['#cine', 'cine'], ['#act', 'act'], ['#loop', 'loop'], ['#pause', 'paused']]) tog(id, k);
  $('#cine').addEventListener('click', () => { if (!st.cine) release(); }); if (!CLIPS.some(c => c.camera)) $('#cine').style.display = 'none';
  const seek = $('#seek'), frameLabel = $('#frame');
  const showFrame = () => { const c = st.clip; if (!c) { frameLabel.textContent = '－'; seek.value = 0; return; } const f = Math.round(st.time * c.fps) % c.frames; seek.value = f; frameLabel.textContent = `${f + 1}/${c.frames}`; };

  // 動きを始める。姿勢を 0 コマ目にしてから、ゆれる骨を合わせ直す
  function play(i) {
    const c = CLIPS[i]; st.clip = c; st.ci = i; st.time = 0; st.lap = 0; st.blend = null; st.paused = false; marks['#pause'](); marks['#motion'](i); seek.max = c.frames - 1;
    showRoom(c); cur = pose(c, 0); snap(vrm, cur); showFrame();
  }
  // 動きをやめて、なめらかに立ち姿へ戻る
  function stop() { release(); if (st.clip) st.blend = { from: cur, t: 0 }; st.clip = null; clear(); st.paused = false; marks['#pause'](); marks['#motion'](-1); showFrame(); }
  function goFrame(f) { if (!st.clip) play(st.ci ?? 0); const c = st.clip; st.paused = true; marks['#pause'](); st.time = Math.min(Math.max(f, 0), c.frames - 1) / c.fps; cur = pose(c, st.time); snap(vrm, cur); showFrame(); }
  seek.oninput = () => goFrame(+seek.value);
  $('#prev').onclick = () => goFrame(st.clip ? Math.round(st.time * st.clip.fps) - 1 : 0);
  $('#next').onclick = () => goFrame(st.clip ? Math.round(st.time * st.clip.fps) + 1 : 1);

  let cur;
  const s3 = Math.sin;
  const idle = (T, pose) => {
    const E = { ...(cfg.stand || {}) }, add = (n, x, y, z) => { const v = E[n] || [0, 0, 0]; E[n] = [v[0] + x, v[1] + y, v[2] + z]; };
    if (pose && st.idle) { add('chest', .5 * s3(T * 1.7), 0, .5 * s3(T * .6)); add('spine', 0, .8 * s3(T * .5), 0); add('neck', .6 * s3(T * .7 + 1), 1.5 * s3(T * .43), .6 * s3(T * .5)); add('head', .8 * s3(T * .9), 2 * s3(T * .43 - .3), s3(T * .5 - .3)); for (const [n, d] of [['left', 1], ['right', -1]]) { add(n + 'UpperArm', .8 * s3(T * .8 + d), 0, d * (1 + .6 * s3(T * 1.7 - .4))); add(n + 'LowerArm', -1.5 + s3(T * .8 + d), 0, 0); } }
    return standPose(vrm, E);
  };
  const step = dt => {
    st.T += dt; let moved = false;
    if (st.clip) {
      const c = st.clip, d = duration(c);
      if (!st.paused) {
        let t = st.time + dt * st.speed;
        if (t >= d && !st.loop && !c.loop) { st.time = d; cur = pose(c, d); showFrame(); stop(); }
        else { if (t >= d) { if (c.loop) { st.lap += Math.floor(t / d); t %= d; } else if (t >= d + .25) { t = 0; moved = true; } } st.time = t; }
      }
      if (st.clip) { cur = pose(c, st.time); showFrame(); }
    }
    if (!st.clip) {
      const target = st.pose === 'T' ? tPose(vrm) : idle(st.T, true);
      if (st.blend) { st.blend.t += dt; const u = Math.min(st.blend.t / BACK, 1); cur = mixPose(st.blend.from, target, u * u * (3 - 2 * u)); if (u >= 1) st.blend = null; }
      else cur = cur ? mixPose(cur, target, 1 - Math.exp(-dt * 9)) : target;
    }
    if (moved) snap(vrm, cur); else applyPose(vrm, cur);
    // 見る中心は、腰の横の動きをゆっくり追う
    const k = 1 - Math.exp(-dt * 3), dx = (cur.hips.x - hipsRest.x - st.off.x) * k, dz = (cur.hips.z - hipsRest.z - st.off.z) * k;
    st.off.x += dx; st.off.z += dz; oc.target.x += dx; oc.target.z += dz; cam.position.x += dx; cam.position.z += dz;
    shadow.position.x = cur.hips.x; shadow.position.z = cur.hips.z;
    // 表情・まばたき・口パク
    const t = { ...FACE[st.face] }, shut = /^(目をとじる|ウインク|にっこり)/.test(st.face); if (st.mouth) t[st.mouth] = 1;
    const own = st.act && st.clip?.face && st.face === 'ふつう' && !st.mouth && !st.talk; if (own) Object.assign(t, stage.face(st.time));   // 動きに入っている表情とまばたき
    if (st.blink && !shut && !own) { st.nb -= dt; if (st.nb < 0) { st.bt = 0; st.nb = 2.2 + rng() * 3.4; } if (st.bt >= 0) { st.bt += dt; const b = st.bt, v = b < .07 ? b / .07 : b < .11 ? 1 : b < .24 ? 1 - (b - .11) / .13 : -1; if (v < 0) st.bt = -1; t.blink = Math.max(v, 0); } }
    // 技の顔: 「ふつう」のまま動きを再生すると、構えはきりっと、技が決まるところで気合いの顔になる
    if (st.act && st.clip && st.face === 'ふつう' && has('kiai')) {
      const c = st.clip, f = st.time * c.fps, k = c.loop ? 0 : Math.max(0, ...[].concat(c.marks?.hits ?? c.marks?.peak ?? []).map(p => THREE.MathUtils.smoothstep(f, p - 14, p - 4) * (1 - THREE.MathUtils.smoothstep(f, p + 12, p + 30))));
      t.kiai = k; t.angry = (c.name === 'shikyu' ? .35 : .6) * (1 - k);
    }
    if (st.talk) { const j = Math.floor(st.T * 7.5), r = Math.abs(s3(j * 12.9898) * 43758.5453) % 1, m = MOUTH[Math.floor(r * 5)], a = Math.abs(s3(st.T * 7.5 * Math.PI)) * (r > .12 ? .9 : 0); t[m] = a; }
    for (const n of ['happy', 'laugh', 'joy', 'relaxed', 'angry', 'sad', 'surprised', 'kiai', ...MOUTH, 'blink', 'blinkLeft', 'blinkRight']) { const g = t[n] || 0, direct = n === 'blink' && (own || st.blink && !shut); st.w[n] = direct ? g : (st.w[n] || 0) + (g - (st.w[n] || 0)) * (1 - Math.exp(-dt * (MOUTH.includes(n) ? 26 : 14))); if (Math.abs(st.w[n] - g) < 1e-3) st.w[n] = g; em?.setValue(n, st.w[n] * (n === 'blink' ? 1 - Math.max(st.w.joy || 0, st.w.blinkLeft || 0, st.w.blinkRight || 0) : 1)); }  // 閉じた目の分は、まばたきから引く
    const hp = head.getWorldPosition(new THREE.Vector3()), front = hp.clone().add(new THREE.Vector3(0, .07, 5)), yaw = Math.abs(Math.atan2(cam.position.x - hp.x, cam.position.z - hp.z)), far = THREE.MathUtils.smoothstep(yaw, .6, 1.05);  // 横を向きすぎたら視線は正面へ戻す
    if (st.follow) look.position.copy(cam.position).lerp(front, far); else look.position.copy(front);
    const gl = st.act && st.clip ? stage.look(st.time) : null, la = vrm.lookAt; if (la) { la.autoUpdate = !gl; if (gl) { const a = 1 - Math.exp(-dt * 22); la.yaw += (gl[0] - la.yaw) * a; la.pitch += (gl[1] - la.pitch) * a; } }   // 動きに入っている目の向き
    advance(vrm, dt);
  };
  const tick = dt => { if (st.spin && !filming()) { const p = cam.position.clone().sub(oc.target).applyAxisAngle(new THREE.Vector3(0, 1, 0), dt * .6); cam.position.copy(oc.target).add(p); } oc.update(); step(dt); if (filming()) film(dt); };
  const draw = () => rn.render(sc, cam);
  const fit = () => {
    const W = innerWidth, Ht = innerHeight, narrow = W <= 700, ui = $('#ui').getBoundingClientRect(); rn.setSize(W, Ht); cam.aspect = W / Ht; if (!filming()) cam.fov = LENS;
    const free = narrow ? Math.max(ui.top, Ht * .4) : Ht, nq = narrow ? Math.max(1, (Ht / free) * .78) : .75;
    if (st.view) { cam.position.sub(oc.target).multiplyScalar(nq / q).add(oc.target); } q = nq;
    cam.setViewOffset(W, Ht, narrow ? 0 : -Math.round(ui.right / 2), narrow ? Math.round((Ht - free) / 2) : 0, W, Ht); cam.updateProjectionMatrix();
  };
  // すべてをはじめの状態にする（試験でも使う）
  function reset() {
    let seed = 1; rng = TEST ? () => (seed = (seed * 16807) % 2147483647) / 2147483647 : Math.random;
    clear(); st = { T: 0, lap: 0, pose: 'stand', face: 'ふつう', mouth: null, talk: false, blink: true, follow: false, idle: true, act: true, spin: false, cine: true, loop: false, paused: false, speed: 1, clip: null, ci: null, time: 0, blend: null, off: { x: 0, z: 0 }, w: {}, nb: 1.8, bt: -1, view: null };
    seek.max = CLIPS[0] ? CLIPS[0].frames - 1 : 0; cur = null; for (const x of em?.expressions || []) x.weight = 0;
    for (const id of ['#talk', '#blink', '#follow', '#idle', '#spin', '#cine', '#act', '#loop', '#pause']) marks[id]();
    marks['#face']('ふつう'); marks['#mouth'](null); marks['#pose']('stand'); marks['#motion'](-1); marks['#speed']('ふつう'); showFrame();
    fit(); view('全身'); st.cine = true; marks['#cine'](); cur = idle(0, true); snap(vrm, cur); step(0);
  }
  for (const x of em?.expressions || []) x.overrideBlink = 'none';  // 笑顔とまばたきの足し引きは、この下で自分でする
  reset(); addEventListener('resize', () => { fit(); });
  if (P.has('view') || P.has('a')) {
    const name = lookup(VIEW_LABEL, P.get('view'));
    view(Object.hasOwn(VIEW, name) ? name : '全身', (+P.get('a') || 0) * Math.PI / 180);
  }
  msg.remove();
  let last = performance.now(), slow = 0;
  const loop = () => { const n = performance.now(), dt = Math.min((n - last) / 1000, .1); last = n; tick(dt); draw(); if (ratio > 1 && slow !== null) { slow = Math.max(0, slow + (dt > .024 ? 1 : -1)); if (slow > 90) { ratio = Math.max(1, ratio / 1.5); rn.setPixelRatio(ratio); fit(); slow = ratio > 1 ? 0 : null; } } requestAnimationFrame(loop); };  // 重い時だけ細かさを下げる
  // 試験では自動で進めず、決まった時間だけ外から進める
  window.chara = { vrm, cam, rn, sc, oc, reset, view, play, run: s => { for (let i = 0; i < Math.round(s * 60); i++) tick(1 / 60); draw(); }, draw, get state() { return st; }, clips: CLIPS.map(c => c.label), frames: CLIPS.map(c => c.frames) };
  // Set the opening state with #play=0&t=9&view=Full%20Body&a=30&face=Smile.
  // Setting an angle disables the animated camera; restore it with cam=1. Set test to freeze at the specified time.
  const face = lookup(FACE_LABEL, P.get('face'));
  if (Object.hasOwn(FACE, face)) { st.face = face; marks['#face'](st.face); }
  if (P.has('cam')) { st.cine = P.get('cam') !== '0'; marks['#cine'](); }
  if (P.has('play') && CLIPS[+P.get('play')]) play(+P.get('play'));
  if (TEST) window.chara.run(+P.get('t') || .5); else loop();
})().catch(e => { console.error(e); msg.textContent = 'Unable to load the viewer: ' + e.message; });
