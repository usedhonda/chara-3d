// まとめたページを実際に開いて撮る。使い方: node page.mjs ページ.html 出力フォルダー 名前=指定 …   指定の例: coffee='play=0&t=9&a=35'  face='face=笑顔&view=顔'
// ページの中でエラーが出たら止まる。ブラウザーの場所は環境変数 CHROME で変えられる
import { spawn } from 'node:child_process'; import { mkdtempSync, writeFileSync, rmSync, mkdirSync } from 'node:fs'; import { tmpdir } from 'node:os'; import { join, resolve } from 'node:path'; import { pathToFileURL } from 'node:url';
const [page, out, ...jobs] = process.argv.slice(2), size = (process.env.SIZE || '1200,860').split(',').map(Number), bin = process.env.CHROME || (process.platform === 'darwin' ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' : 'google-chrome');
const dir = mkdtempSync(join(tmpdir(), 'chara-page-')), wait = ms => new Promise(r => setTimeout(r, ms)); mkdirSync(out, { recursive: true });
const P = spawn(bin, ['--headless=new', '--remote-debugging-port=0', '--user-data-dir=' + dir, '--hide-scrollbars', '--no-first-run', ...(process.platform === 'darwin' ? ['--use-angle=metal'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']), 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const base = await new Promise((ok, ng) => { let s = ''; P.stderr.on('data', d => { s += d; const m = s.match(/ws:\/\/([^/]+)\//); if (m) ok('http://' + m[1]); }); setTimeout(() => ng(Error('ブラウザーが開かない')), 20000); });
let bad = 0;
const one = async j => {
  const k = j.indexOf('='), name = j.slice(0, k), url = pathToFileURL(resolve(page)).href + '#test&' + j.slice(k + 1).split('&').map(p => { const [a, b = ''] = p.split('='); return a + '=' + encodeURIComponent(b); }).join('&');
  const t = await (await fetch(base + '/json/new?about:blank', { method: 'PUT' })).json(), ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r); let id = 0; const q = {}, err = [];
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id) q[m.id]?.(m.result || m.error); else if (m.method === 'Runtime.exceptionThrown') err.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); else if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') err.push(m.params.args.map(a => a.value || a.description).join(' ')); };
  const send = (method, params = {}) => new Promise(r => { q[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
  await send('Runtime.enable'); await send('Page.enable'); await send('Emulation.setDeviceMetricsOverride', { width: size[0], height: size[1], deviceScaleFactor: 1, mobile: false }); await send('Page.navigate', { url });
  let ok = false; for (let i = 0; i < 200 && !ok && !err.length; i++) { await wait(200); ok = (await send('Runtime.evaluate', { expression: '!!window.chara && !document.querySelector("#msg")' })).result?.value; }
  await wait(300); const s = await send('Page.captureScreenshot', { format: 'png' }); writeFileSync(join(out, name + '.png'), Buffer.from(s.data, 'base64')); if (!ok || err.length) bad++; console.log(name, ok ? 'rendered successfully' : 'render failed', err.slice(0, 3).join(' | ')); ws.close();
};
await Promise.all(jobs.map(one)); P.kill(); await wait(300); rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); process.exit(bad ? 1 : 0);
