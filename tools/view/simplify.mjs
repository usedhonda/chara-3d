// 面を減らす（light.py が呼ぶ）: node simplify.mjs 入出力フォルダー。in.json の部品ごとに、頂点は動かさず、三角形だけを間引く
import fs from 'node:fs'; import { MeshoptSimplifier as M } from 'meshoptimizer'
await M.ready; const d = process.argv[2] + '/', J = JSON.parse(fs.readFileSync(d + 'in.json')), f = (n, T) => { const b = fs.readFileSync(d + n); return new T(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)) }
const P = J.parts.map(p => ({ ...p, T: f(p.id + '.tri', Uint32Array), V: f(p.id + '.pos', Float32Array), A: f(p.id + '.att', Float32Array) }))
const run = e => P.map(p => M.simplifyWithAttributes(p.T, p.V, 3, p.A, J.weights.length, J.weights, null, 0, e, ['ErrorAbsolute', 'LockBorder'])[0]), n = R => R.reduce((s, r) => s + r.length / 3, 0)
let e = 5e-5, R = run(e); while (n(R) > J.want && e < .02) { e *= 1.15; R = run(e) }
P.forEach((p, i) => fs.writeFileSync(d + p.id + '.out', Buffer.from(R[i].buffer, R[i].byteOffset, R[i].byteLength)))
console.log(JSON.stringify({ error_mm: +(e * 1000).toFixed(3), tris: n(R) }))
