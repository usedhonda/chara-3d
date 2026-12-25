#!/usr/bin/env python3
"""画面を出さない Chrome で VRM の静止画と動画を撮る。
shot.py jobs.json 出力先 --vrm X.vrm --config config.json [--gpu]"""
import argparse, json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.parse, http.server
ap = argparse.ArgumentParser(); ap.add_argument('jobs'); ap.add_argument('out'); ap.add_argument('--vrm', required=True); ap.add_argument('--config', required=True)
ap.add_argument('--gpu', action='store_true', help='Render with Metal (faster, with minor pixel differences from CPU rendering)'); ap.add_argument('--limit', type=float, default=1800); a = ap.parse_args()
H = os.path.dirname(os.path.abspath(__file__)); jdir = os.path.dirname(os.path.abspath(a.jobs)); os.makedirs(a.out, exist_ok=True)
jobs = json.load(open(a.jobs, encoding='utf-8'))
for j in jobs:
    if j.get('motion'):
        j['_clip'] = j['motion'] if os.path.isabs(j['motion']) else os.path.join(jdir, j['motion'])
    if j['name'] != os.path.basename(j['name']): sys.exit('name cannot contain /: ' + j['name'])
work = tempfile.mkdtemp(prefix='shot'); js = os.path.join(work, 'shot.js')
subprocess.run([H + '/node_modules/.bin/esbuild', H + '/src/shot.js', '--bundle', '--minify', '--format=iife', '--outfile=' + js, '--log-level=error'], check=True)
F = {'/': ('text/html', b'<!doctype html><meta charset=utf-8><link rel=icon href=data:,><body style="margin:0"><script src="/shot.js"></script>'),
     '/shot.js': ('text/javascript', js), '/jobs.json': ('application/json', json.dumps(jobs).encode()), '/config.json': ('application/json', a.config), '/model.vrm': ('model/gltf-binary', a.vrm)}
for i, j in enumerate(jobs):
    if j.get('_clip'): F[f'/clip/{i}'] = ('application/json', j['_clip'])
for k, (t, v) in list(F.items()):
    if isinstance(v, str): F[k] = (t, open(v, 'rb').read())
done = threading.Event(); status = [0]; ff = {}
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(s, *x): pass
    def do_GET(s):
        t, b = F.get(s.path, ('text/plain', b'')); s.send_response(200 if s.path in F else 404); s.send_header('Content-Type', t); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_POST(s):
        b = s.rfile.read(int(s.headers.get('Content-Length', 0))); p = s.path.split('/')
        try:
            if p[1] == 'log':
                m = b.decode(); print(m[:1500], flush=True)
                if m.startswith(('DONE', 'ERR')): status[0] = int(m.startswith('ERR')); done.set()
            elif p[1] == 'save':
                open(os.path.join(a.out, os.path.basename(urllib.parse.unquote(p[2]))), 'wb').write(b)
            elif p[1] == 'frame':
                i = int(p[2])
                if i not in ff:
                    ff[i] = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(jobs[i].get('fps', 60)), '-i', '-', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', os.path.join(a.out, jobs[i]['name'] + '.mp4')], stdin=subprocess.PIPE)
                ff[i].stdin.write(b)
            elif p[1] == 'end':
                f = ff.pop(int(p[2])); f.stdin.close()
                if f.wait(): raise RuntimeError('ffmpeg failed')
        except Exception as ex:
            print('Failed to receive output', ex); status[0] = 1; done.set()
        s.send_response(200); s.send_header('Content-Length', '0'); s.end_headers()
sv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler); threading.Thread(target=sv.serve_forever, daemon=True).start()
prof = os.path.join(work, 'profile'); CHROME = os.environ.get('CHROME') or ('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' if sys.platform == 'darwin' else 'google-chrome')
gl = ['--use-angle=metal', '--enable-gpu'] if a.gpu and sys.platform == 'darwin' else ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']
t0 = time.time()
c = subprocess.Popen(['nice', '-n', '10', CHROME, '--headless=new', *gl, '--user-data-dir=' + prof, '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--mute-audio', '--window-size=800,600', f'http://127.0.0.1:{sv.server_address[1]}/'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    ok = done.wait(a.limit)
finally:
    c.terminate()
    try: c.wait(10)
    except Exception: c.kill()
    sv.shutdown()
    for f in ff.values(): f.kill()
    shutil.rmtree(work, ignore_errors=True)
print(f'Total time {time.time() - t0:.1f}s' if ok else 'Timed out'); sys.exit(status[0] if ok else 2)
