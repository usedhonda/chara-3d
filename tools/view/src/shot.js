// jobs.json を順に撮る。静止画は PNG、動画は 1 コマずつ決まった時間だけ進めて PNG を送る
import { THREE, loadVRM, loadRoom, ortho, viewBox, namedPose, sample, applyPose, advance, snap, duration, lap } from './core.js';
import { Stage } from './stage.js';
import { CamPath, Floor } from './show.js';
const SS = 2;   // 2倍で撮って縮める（Retina の画面で見た時に近い）
const say = m => fetch('/log', { method: 'POST', body: String(m) });
const get = async u => (await fetch(u)).json();
(async () => {
  try {
    const J = await get('/jobs.json'), cfg = await get('/config.json'), t0 = performance.now();
    const vrm = await loadVRM(await (await fetch('/model.vrm')).arrayBuffer(), cfg);
    const sc = new THREE.Scene(); sc.add(vrm.scene);
    const rn = new THREE.WebGLRenderer({ antialias: true, stencil: true, preserveDrawingBuffer: true }); rn.setPixelRatio(SS); document.body.append(rn.domElement);
    const cam = new THREE.OrthographicCamera(), em = vrm.expressionManager, outline = new RegExp(cfg.outlineMeshes || '$^');
    const hemi = new THREE.HemisphereLight(0xffffff, 0x606060, 1.3), sun = new THREE.DirectionalLight(0xffffff, 2.0); hemi.visible = sun.visible = false; sc.add(hemi, sun, sun.target);
    const meshes = []; vrm.scene.traverse(o => { if (o.isMesh) meshes.push({ o, m: o.material, outline: outline.test(o.name) || outline.test(o.parent?.name || '') }); });
    const greyMat = new Map(), stage = new Stage(sc);
    const perform = (clip, t, P) => { if (!clip) return; const u = lap(clip, t)[1]; stage.update(u, P?.travel); const f = stage.face(u); for (const k in f) em.setValue(k, f[k]); const l = stage.look(u); if (l && vrm.lookAt) { vrm.lookAt.yaw = l[0]; vrm.lookAt.pitch = l[1]; vrm.lookAt.applier?.applyYawPitch(l[0], l[1]); } };
    const grid = (() => { const g = new THREE.Group(), m = new THREE.LineBasicMaterial({ color: 0xcfc3ae, toneMapped: false }), v = []; for (let i = -40; i <= 40; i++) { const x = i * .25; v.push(x, 0, -10, x, 0, 10, -10, 0, x, 10, 0, x); } const b = new THREE.BufferGeometry(); b.setAttribute('position', new THREE.Float32BufferAttribute(v, 3)); g.add(new THREE.LineSegments(b, m)); g.position.y = -.002; g.visible = false; sc.add(g); return g; })();
    const style = j => {
      hemi.visible = sun.visible = !!j.grey;
      for (const x of meshes) {
        const hide = (x.outline && (j.outline === false || j.grey)) || (j.hide && new RegExp(j.hide).test(x.o.name + '|' + (x.o.parent?.name || ''))); x.o.visible = !hide;
        const toGrey = m => { if (m.isOutline) { const c = m.clone(); c.visible = false; return c; } if (!greyMat.has(m)) { if (!x.o.geometry.attributes.normal) x.o.geometry.computeVertexNormals(); greyMat.set(m, new THREE.MeshStandardMaterial({ color: 0xb4b4b4, roughness: .9, side: m.side })); } return greyMat.get(m); };
        x.o.material = j.grey ? (Array.isArray(x.m) ? x.m.map(toGrey) : toGrey(x.m)) : x.m;
        for (const m of [x.m].flat()) if (m.isOutline) m.visible = j.outline !== false;
      }
    };
    await say('Loaded in ' + Math.round(performance.now() - t0) + 'ms, height ' + vrm.info.height.toFixed(3) + 'm, spring joints ' + (vrm.springBoneManager?.joints.size || 0) + ' expressions ' + em.expressions.length + ' outline meshes ' + meshes.filter(x => x.outline).length);
    const flat = document.createElement('canvas'), fx = flat.getContext('2d');
    const png = async url => { const e = rn.domElement; flat.width = e.width / SS; flat.height = e.height / SS; fx.imageSmoothingQuality = 'high'; fx.drawImage(e, 0, 0, flat.width, flat.height); const b = await new Promise(ok => flat.toBlob(ok, 'image/png')); await fetch(url, { method: 'POST', body: b }); };
    for (let ji = 0; ji < J.length; ji++) {
      const j = J[ji], tj = performance.now(), clip = j.motion ? await get('/clip/' + ji) : null;
      for (const x of em.expressions) x.weight = 0;
      const ex = typeof j.expression === 'string' ? { [j.expression]: 1 } : j.expression || {}; for (const k in ex) em.setValue(k, ex[k]);
      if (vrm.lookAt) { vrm.lookAt.autoUpdate = false; vrm.lookAt.yaw = (j.look || [0, 0])[0]; vrm.lookAt.pitch = (j.look || [0, 0])[1]; vrm.lookAt.applier?.applyYawPitch(vrm.lookAt.yaw, vrm.lookAt.pitch); }
      const room = j.camera && clip?.room ? await loadRoom(clip.room) : null; if (room) sc.add(room);   // 部屋は、見せる動画だけ。検査の絵には出さない
      stage.use(clip, !!room); grid.visible = !!j.grid; style(j); sc.background = new THREE.Color(j.bg || room && clip.room.bg || cfg.BG);
      // 範囲と大きさ。size が数なら高さの px、[幅,高さ] なら範囲の縦横比をそれに合わせて広げる
      let box = j.box || viewBox(vrm, cfg, j.view || '全身'); let [bw, bh] = [box[2] - box[0], box[3] - box[1]], w, ht;
      if (Array.isArray(j.size)) { [w, ht] = j.size; const mx = (box[0] + box[2]) / 2, my = (box[1] + box[3]) / 2; if (bw / bh < w / ht) bw = bh * w / ht; else bh = bw * ht / w; box = [mx - bw / 2, my - bh / 2, mx + bw / 2, my + bh / 2]; }
      else { ht = j.size || Math.round(bh); w = Math.round(bw * ht / bh); }
      const video = !!clip && !j.probe && (j.video ?? j.time === undefined); if (video) { w -= w % 2; ht -= ht % 2; }
      rn.setSize(w, ht);
      const a = j.angle || 0, el = j.elevation || 0, r = a * Math.PI / 180;
      sun.position.set(Math.sin(r - .7) * 3, 4, Math.cos(r - .7) * 3); sun.target.position.set(0, 0, 0);
      const follow = j.follow !== false, off = { x: 0, z: 0 }, hr = vrm.info.hipsRest;
      // 見せる動画だけ透視投影。くらべる絵と検査は正投影
      const path = j.camera ? new CamPath(vrm, j.camera) : null, floor = path ? new Floor(sc, j.bg || cfg.BG, clip, !!room) : null, lens = new THREE.PerspectiveCamera(27, w / ht, j.near || .05, 60);   // near = これより手前は写さない（持ち方の大写しで、体が前をふさがないように）
      const draw = (s = j.time || 0, dt = 0, show = true) => {   // show = false なら、カメラだけ進めて描かない
        if (!path) { if (!show) return; ortho(cam, cfg, a, el, box, off); return rn.render(sc, cam); }
        const c = path.at(s, dt), h = path.target('hips'); if (!show) return; floor.follow(h.x, h.z); lens.fov = c.fov; lens.position.copy(c.pos); lens.lookAt(c.target); lens.updateProjectionMatrix(); lens.updateMatrixWorld(); rn.render(sc, lens);
      };
      const track = (P, k) => { if (!follow || !clip) return; off.x += (P.hips.x - hr.x - off.x) * k; off.z += (P.hips.z - hr.z - off.z) * k; };
      if (j.probe) {
        const frames = []; for (let f = 0; f < clip.frames; f++) { applyPose(vrm, sample(vrm, clip, f / clip.fps, cfg)); vrm.humanoid.update(); vrm.scene.updateMatrixWorld(true); const o = {}; for (const n of j.probe) o[n] = vrm.humanoid.getRawBoneNode(n).getWorldPosition(new THREE.Vector3()).toArray(); frames.push(o); }
        await fetch('/save/' + encodeURIComponent(j.name) + '.json', { method: 'POST', body: JSON.stringify(frames) });
      } else if (j.dump) {   // ゆれる骨の、全コマの世界での向きと位置 [x,y,z,w,px,py,pz]
        const re = new RegExp(j.dump), N = []; vrm.scene.traverse(o => { if (o.isBone && re.test(o.name) && !N.some(n => n.name === o.name)) N.push(o); });
        let P = sample(vrm, clip, 0, cfg); snap(vrm, P); for (let i = 0; i < 30; i++) advance(vrm, 1 / 60);
        const out = { names: N.map(n => n.name), frames: [] }, q = new THREE.Quaternion(), w = new THREE.Vector3(), sc3 = new THREE.Vector3();
        for (let f = 0; f < clip.frames; f++) { applyPose(vrm, sample(vrm, clip, f / clip.fps, cfg)); if (f) advance(vrm, 1 / clip.fps); vrm.scene.updateMatrixWorld(true); out.frames.push(N.map(n => { n.matrixWorld.decompose(w, q, sc3); return [q.x, q.y, q.z, q.w, w.x, w.y, w.z].map(v => +v.toFixed(5)); })); }
        await fetch('/save/' + encodeURIComponent(j.name) + '.json', { method: 'POST', body: JSON.stringify(out) });
      } else if (j.springs) {   // ゆれの検査: 動きを通して再生し、節が当たりの形へどれだけ食い込むか（cm）
        let P = sample(vrm, clip, 0, cfg); snap(vrm, P); for (let i = 0; i < 30; i++) advance(vrm, 1 / 60);
        const w = new THREE.Vector3(), d = new THREE.Vector3(), o = { name: clip.name, worst_cm: -99, frame: 0, joint: '', contact: 0, nan: 0 }, n = Math.round(duration(clip) * 60);
        for (let i = 0; i <= n; i++) { applyPose(vrm, sample(vrm, clip, i / 60, cfg)); advance(vrm, 1 / 60); let hit = false;
          for (const s of vrm.springBoneManager.joints) { if (!s.child) continue; s.child.getWorldPosition(w); if (!Number.isFinite(w.x)) o.nan++; for (const g of s.colliderGroups) for (const c of g.colliders) { const q = -c.shape.calculateCollision(c.colliderMatrix, w, s.settings.hitRadius, d) * 100; if (q > o.worst_cm) { o.worst_cm = q; o.frame = i; o.joint = s.bone.name; } if (q > .8) hit = true; } } if (hit) o.contact++; }
        await say('springs ' + JSON.stringify(o));
      } else if (video) {
        const fps = j.fps || 60, secs = j.seconds || duration(clip), n = Math.max(1, Math.round(secs * fps)), [f0, f1] = j.part || [0, n];   // part = 受け持つコマ。動きは頭から進めるので、分けて撮ってもつなぎ目は変わらない
        let P = sample(vrm, clip, 0, cfg); track(P, 1); snap(vrm, P); for (let i = 0; i < 30; i++) advance(vrm, 1 / 60);
        for (let i = 0; i < f1; i++) { P = sample(vrm, clip, i / fps, cfg); applyPose(vrm, P); perform(clip, i / fps, P); if (i) advance(vrm, 1 / fps); track(P, i ? 1 - Math.exp(-3 / fps) : 1); draw(i / fps, 1 / fps, i >= f0); if (i >= f0) await png(`/frame/${ji}/${i}`); }
        await fetch('/end/' + ji, { method: 'POST' });
      } else {
        const stand = namedPose(vrm, 'stand', cfg);
        if (clip) {
          // 頭から指定の秒まで 60 分の 1 秒ずつ進めて、ゆれる骨もその時の形にする
          const tm = j.time || 0; snap(vrm, sample(vrm, clip, 0, cfg)); for (let i = 0; i < 30; i++) advance(vrm, 1 / 60);
          const n = Math.ceil(tm * 60); for (let i = 1; i <= n; i++) { applyPose(vrm, sample(vrm, clip, tm * i / n, cfg)); advance(vrm, tm / n); }
          const P = sample(vrm, clip, tm, cfg); applyPose(vrm, P); perform(clip, tm, P); em.update(); track(P, 1); vrm.humanoid.update(); vrm.scene.updateMatrixWorld(true);
        } else {
          const P = namedPose(vrm, j.pose, cfg);
          snap(vrm, stand); const n = j.settle ?? 0; for (let i = 0; i < n; i++) { applyPose(vrm, P); advance(vrm, 1 / 60); }
          if (n) { applyPose(vrm, P); vrm.humanoid.update(); em.update(); vrm.scene.updateMatrixWorld(true); } else snap(vrm, P);
        }
        draw(); await png('/save/' + encodeURIComponent(j.name) + '.png');
      }
      floor?.remove(); if (room) sc.remove(room);
      await say(`${j.name} ${w}x${ht} ${((performance.now() - tj) / 1000).toFixed(2)}s`);
    }
    await say('DONE ' + Math.round(performance.now() - t0) + 'ms');
  } catch (e) { await say('ERR ' + (e && e.stack || e)); }
})();
