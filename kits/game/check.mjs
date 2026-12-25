// Test a playable page: node check.mjs play.html output_folder
// Presses every key and on-screen button, plays every attack, and saves a sheet of the frames at full extension.
import { spawn } from 'node:child_process'; import { mkdtempSync, writeFileSync, rmSync, mkdirSync } from 'node:fs'; import { tmpdir } from 'node:os'; import { join, resolve } from 'node:path'; import { pathToFileURL } from 'node:url';
const [page, out] = process.argv.slice(2); if (!out) { console.log('node check.mjs play.html output_folder'); process.exit(1); } mkdirSync(out, { recursive: true });
const mac = process.platform === 'darwin', bin = process.env.CHROME || (mac ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' : 'google-chrome'), dir = mkdtempSync(join(tmpdir(), 'chara-game-')), wait = ms => new Promise(r => setTimeout(r, ms));
const P = spawn(bin, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + dir, '--hide-scrollbars', '--no-first-run', ...(mac ? ['--use-angle=metal'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']), 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const quit = async code => { P.kill(); await wait(300); rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); process.exit(code); };
const base = await new Promise((ok, ng) => { let s = ''; P.stderr.on('data', d => { s += d; const m = s.match(/ws:\/\/([^/]+)\//); if (m) ok('http://' + m[1]); }); setTimeout(() => ng(Error('Chrome did not start')), 20000); });
const tab = await (await fetch(base + '/json/new?about:blank', { method: 'PUT' })).json(), ws = new WebSocket(tab.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r); let id = 0; const q = {}, err = [];
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id) q[m.id]?.(m.result || m.error); else if (m.method === 'Runtime.exceptionThrown') err.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); else if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') err.push(m.params.args.map(a => a.value || a.description).join(' ')); };
const send = (method, params = {}) => new Promise(r => { q[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
const ev = async x => { const r = await send('Runtime.evaluate', { expression: x, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result?.value; };
await send('Runtime.enable'); await send('Page.enable'); await send('Emulation.setDeviceMetricsOverride', { width: 1000, height: 760, deviceScaleFactor: 1, mobile: false }); await send('Page.navigate', { url: pathToFileURL(resolve(page)).href + '#test&nodemo&lang=en' });
let ok = false; for (let i = 0; i < 200 && !ok && !err.length; i++) { await wait(200); ok = await ev('!!window.chara'); }
let bad = 0; const say = (pass, text) => { if (!pass) bad++; console.log(pass ? 'PASS' : 'FAIL', text); };
if (!ok) { say(false, 'page did not load: ' + err.join(' | ')); await quit(1); }
const got = await ev('(' + (() => {
  const { me, rn, tick, draw } = window.chara, k = me.k, hips = me.vrm.humanoid.getRawBoneNode('hips'), V = me.pos.constructor, R = [], shots = [];
  const W = 420, H = 319, grab = label => { draw(); const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d'); x.drawImage(rn.domElement, 0, 0, W, H); x.font = '600 15px sans-serif'; x.fillStyle = '#2b2530'; x.fillText(label, 10, 22); shots.push(c); };
  const run = n => { for (let i = 0; i < n; i++) tick(1 / 60); }, rest = () => { me.pos.set(0, 0, 0); me.play('ready'); me.queued = null; run(30); };
  rest(); grab('ready');
  for (const a of Object.values(me.attacks)) a.moves.forEach((n, step) => {
    rest(); me.play(n, { kind: a.id, step, fade: .07 }); let jump = 0, was = hips.getWorldPosition(new V()), side = null, done = false, live = false, low = 9;
    for (let i = 0; i < 240 && me.name !== 'ready'; i++) {
      tick(1 / 60); const p = hips.getWorldPosition(new V()); jump = Math.max(jump, p.distanceTo(was) * 100); was = p; live ||= !!me.strike; for (const f of ['leftFoot', 'rightFoot']) low = Math.min(low, ...me.limb(f).map(q => q.y));
      if (me.name === n && (me.strike || me.toHit <= 0 && !done)) { const t = me.limb(me.m.limb).map(q => q.sub(p)).sort((x, y) => Math.hypot(y.x, y.z) - Math.hypot(x.x, x.z))[0]; side = Math.min(side ?? 999, Math.abs(Math.atan2(t.x, t.z)) * 180 / Math.PI); if (!done && me.toHit <= 0) { done = true; grab(a.id + ' / ' + n); } }
    }
    const why = [!done && 'never reaches full extension', side > 40 && `strikes ${side.toFixed(0)} degrees off the forward direction`, !live && 'strike data never appears', jump > 15 * k && `body jumps ${jump.toFixed(0)} cm in one frame`, low < -.03 && `foot sinks ${(-low * 100).toFixed(0)} cm into the floor`, me.name !== 'ready' && 'never returns to ready'].filter(Boolean); R.push([!why.length, `${a.id} / ${n}` + (why.length ? ': ' + why.join(', ') : ` (${side.toFixed(0)} degrees off, largest step ${jump.toFixed(0)} cm)`)]);
  });
  for (const a of Object.values(me.attacks)) if (a.moves.length > 1) { rest(); const seen = []; let i = 0; for (; i < 600 && seen.length < a.moves.length; i++) { if (me.name !== seen.at(-1) && a.moves.includes(me.name)) seen.push(me.name); if (!(i % 8)) { chara.down(a.id); chara.up(a.id); } tick(1 / 60); } R.push([seen.join() === a.moves.join(), `${a.id} combo: ${seen.join(' > ')}`]); }
  for (const [n, t, label] of [['block', .5, 'guard'], ['duck', .4, 'duck'], ['win', 1.4, 'pose']]) if (me.has(n)) { rest(); if (n !== 'win') chara.down(label === 'guard' ? 'guard' : 'down'); else me.play('win'); for (let i = 0; i < t * 60; i++) tick(1 / 60); grab(label); chara.up('guard'); chara.up('down'); }
  const cols = 4, s = document.createElement('canvas'); s.width = W * cols; s.height = H * Math.ceil(shots.length / cols); const x = s.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, s.width, s.height); shots.forEach((c, i) => x.drawImage(c, i % cols * W, Math.floor(i / cols) * H)); rest(); return { R, sheet: s.toDataURL('image/jpeg', .9), attacks: Object.values(me.attacks).map(a => [a.id, a.key]) };
}).toString() + ')()');
for (const [p, t] of got.R) say(p, t); writeFileSync(join(out, 'moves.jpg'), Buffer.from(got.sheet.split(',')[1], 'base64'));
// real key presses and real clicks, through the browser
const run = s => ev(`(()=>{for(let i=0;i<${Math.round(s * 60)};i++)chara.tick(1/60)})()`), z = () => ev('chara.me.pos.z'), kind = () => ev('chara.me.kind'), reset = () => ev('(()=>{const m=chara.me;m.pos.set(0,0,0);m.play("ready");m.queued=null;for(let i=0;i<20;i++)chara.tick(1/60)})()');
const key = (type, code) => send('Input.dispatchKeyEvent', { type, code, key: code });
for (const [code, sign] of [['ArrowRight', 1], ['ArrowLeft', -1]]) { await reset(); const a = await z(); await key('keyDown', code); await run(.6); await key('keyUp', code); const b = await z(); say((b - a) * sign > .1, `${code} moves ${((b - a) * 100).toFixed(0)} cm`); }
const miss = [], covered = []; for (const [a, k] of got.attacks) { await reset(); await key('keyDown', 'Key' + k); await run(.05); await key('keyUp', 'Key' + k); if (await kind() !== a) miss.push(k); }
say(!miss.length, `attack keys ${got.attacks.map(a => a[1]).join(' ')}` + (miss.length ? `: no response from ${miss.join(' ')}` : ''));
for (const [w, h, name] of [[1000, 760, 'desktop'], [390, 844, 'phone']]) { await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: false }); await wait(150); covered.length = 0;
  for (const [a] of got.attacks) { await reset(); const [x, y] = await ev(`(()=>{const r=document.querySelector('[data-a="${a}"]').getBoundingClientRect();return[r.x+r.width/2,r.y+r.height/2]})()`); await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', clickCount: 1 }); await run(.05); await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', clickCount: 1 }); if (await kind() !== a) covered.push(a); }
  say(!covered.length, `${name} buttons` + (covered.length ? `: no response from ${covered.join(' ')}` : '')); await reset(); await ev('chara.draw()'); const s = await send('Page.captureScreenshot', { format: 'png' }); writeFileSync(join(out, name + '.png'), Buffer.from(s.data, 'base64')); }
say(!err.length, 'page errors: ' + (err.slice(0, 3).join(' | ') || 'none')); console.log(bad ? `FAIL: ${bad} checks` : 'PASS'); await quit(bad ? 1 : 0);
