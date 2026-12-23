import {W, H, N, TPS, LAND, terrain, deposits, KIND, BUILD, RULES, Room, ALLY, NUKE, MINE, PEAK, shape} from './motor.js?v=2';
import {SERVER} from './config.js?v=2';
const $ = id => document.getElementById(id), nf = new Intl.NumberFormat('nb-NO');
const kort = n => n >= 1e6 ? (n / 1e6).toFixed(1).replace('.', ',') + ' M' : n >= 1e4 ? (n / 1e3).toFixed(n < 1e5 ? 1 : 0).replace('.', ',') + 'k' : nf.format(Math.round(n));
const el = (t, props = {}, ...kids) => { const e = document.createElement(t); for (const k in props) k in e ? e[k] = props[k] : e.setAttribute(k, props[k]); e.append(...kids); return e; };
const store = {get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} }};
const local = ['localhost', '127.0.0.1'].includes(location.hostname);
const URL_WS = SERVER || (local ? `ws://${location.host}/ws` : '');

// ---------- tilstand
let S = null, net = null, tool = null, panel = null;
const fresh = () => ({you: 0, owner: new Uint8Array(N), players: new Map(), b: [], bmap: new Map(), units: new Map(), fx: [], stats: new Map(), me: null, tick: 0, at: performance.now(), started: false, host: 0, manual: false, code: null, over: false, labels: [], allies: new Map(), dust: [], dirty: true, reqs: new Set()});
const now = () => S.started && !S.over ? S.tick + Math.min(12, (performance.now() - S.at) / 1000 * TPS) : S.tick;
const dustAt = (x, y) => { for (const c of S.dust) if ((c.x - x) ** 2 + (c.y - y) ** 2 <= c.r * c.r) return true; return false; };
const igjen = t => { const s = Math.max(0, Math.ceil((t - now()) / TPS)); return `${s / 60 | 0}:${String(s % 60).padStart(2, '0')}`; };
const send = m => net && net.send(m);
const pct = () => +$('pct').value / 100;

// ---------- farger
const hsl = (h, s, l) => { const a = s * Math.min(l, 1 - l), f = n => { const k = (n + h / 30) % 12; return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); }; return [f(0), f(8), f(4)]; };
const colors = [[0, 0, 0]]; for (let i = 1; i < 256; i++) { let h = i * 137.508 % 360; if (h > 32 && h < 62) h += 34; colors.push(hsl(h, [.42, .55, .34][i % 3], [.5, .6, .43][(i / 3 | 0) % 3])); }
const colOf = id => id === S.you ? [255, 209, 92] : colors[id];
const css = id => `rgb(${colOf(id)})`;

// ---------- kartbilde: hav med dybdetrinn, land med relieff
const cv = $('kart'), cx = cv.getContext('2d'), off = document.createElement('canvas'); off.width = W; off.height = H;
const ox = off.getContext('2d'), img = ox.createImageData(W, H), px = new Uint32Array(img.data.buffer), base = new Uint8Array(N * 3);
{ const d = new Uint8Array(N).fill(255), q = []; for (let i = 0; i < N; i++) if (terrain[i]) { d[i] = 0; q.push(i); }
  for (let k = 0; k < q.length; k++) { const i = q[k], x = i % W; if (d[i] > 40) break; for (const n of [x ? i - 1 : i + W - 1, x < W - 1 ? i + 1 : i - W + 1, i - W, i + W]) if (n >= 0 && n < N && d[n] === 255) { d[n] = d[i] + 1; q.push(n); } }
  const sea = [[43, 104, 124], [33, 86, 107], [25, 70, 91], [18, 56, 76], [14, 45, 63]], land = [0, [92, 108, 102], [122, 126, 108], [164, 160, 142]];
  for (let i = 0; i < N; i++) { let c; if (terrain[i]) { const g = terrain[i] - (i > W ? terrain[i - W - 1] : 1), r = ((i * 2654435761 >>> 0) % 7) - 3; c = land[terrain[i]].map(v => v + g * 14 + r); } else c = sea[d[i] <= 2 ? 0 : d[i] <= 6 ? 1 : d[i] <= 13 ? 2 : d[i] <= 26 ? 3 : 4]; base.set(c, i * 3); } }
function paint(i) {
  const o = S ? S.owner[i] : 0; let r = base[i * 3], g = base[i * 3 + 1], b = base[i * 3 + 2];
  if (o) { const c = colOf(o), x = i % W, w = S.owner, edge = (x && w[i - 1] !== o) || (x < W - 1 && w[i + 1] !== o) || (i >= W && w[i - W] !== o) || (i < N - W && w[i + W] !== o), al = S.allies.has(o), k = edge ? .92 : .66, m = edge ? .62 : 1; if (al && (edge || (x + (i / W | 0)) % 6 === 0)) { r = 125; g = 255; b = 196; if (edge) { px[i] = 0xffc4ff7d; return; } } r = (r * (1 - k) + c[0] * k) * m; g = (g * (1 - k) + c[1] * k) * m; b = (b * (1 - k) + c[2] * k) * m; }
  if (S && S.dust.length && terrain[i] && dustAt(i % W, i / W | 0)) { r = r * .5 + 92; g = g * .5 + 104; b = b * .5 + 20; }
  px[i] = 0xff000000 | (b & 255) << 16 | (g & 255) << 8 | r & 255;
}
const paintAll = () => { for (let i = 0; i < N; i++) paint(i); };
paintAll(); ox.putImageData(img, 0, 0);

// ---------- kamera
const cam = {x: W * .54, y: H * .42, z: 2}; let vw = 0, vh = 0, dpr = 1;
const minZ = () => Math.max(vw / W, vh / H) * .8;
function resize() { dpr = Math.min(2, devicePixelRatio || 1); vw = innerWidth; vh = innerHeight; cv.width = vw * dpr; cv.height = vh * dpr; clamp(); }
function clamp() { cam.z = Math.max(minZ(), Math.min(16, cam.z)); cam.x = Math.max(0, Math.min(W, cam.x)); cam.y = Math.max(0, Math.min(H, cam.y)); }
addEventListener('resize', resize); cam.z = Math.max(innerWidth / W, innerHeight / H) * 1.15; resize();
const toS = (x, y) => [(x - cam.x) * cam.z + vw / 2, (y - cam.y) * cam.z + vh / 2], toM = (sx, sy) => [(sx - vw / 2) / cam.z + cam.x, (sy - vh / 2) / cam.z + cam.y];
const zoomAt = (sx, sy, f) => { const [mx, my] = toM(sx, sy); cam.z *= f; clamp(); cam.x = mx - (sx - vw / 2) / cam.z; cam.y = my - (sy - vh / 2) / cam.z; clamp(); };

// ---------- ikoner (24x24)
const I = {
  city: 'M4 21V10h5V4h7v7h4v10z', mine: 'M12 3l3.5 18h-2.6l-.5-3h-2.800l-.5 3H6.500z', port: 'M12 3a2.500 2.500 0 0 1 1.200 4.700V10h3v2h-3v6.500c2.500-.4 4-2 4.500-4.500h2.300c-.6 4.500-3.500 7-8 7s-7.400-2.500-8-7h2.300c.5 2.500 2 4.100 4.500 4.500V12h-3v-2h3V7.700A2.500 2.500 0 0 1 12 3z',
  airport: 'M12 2c1 0 1.500 1.200 1.500 2.500V9l8 5v2l-8-2.500V18l2.500 2v1.500L12 20.500 8 21.500V20l2.500-2v-4.500l-8 2.500v-2l8-5V4.500C10.500 3.200 11 2 12 2z',
  sam: 'M12 2l4 6v7l3 4v2h-4v-2H9v2H5v-2l3-4V8z', fort: 'M4 4h3v3h3V4h4v3h3V4h3v9c0 4-4 7-8 8.500C8 20 4 17 4 13z',
  silo: 'M12 1c2.500 2 3.500 5 3.500 8v5l3 3v4h-4v-2h-5v2h-4v-4l3-3V9c0-3 1-6 3.500-8zM12 7a2 2 0 1 0 0 4 2 2 0 0 0 0-4z', bomber: 'M12 2l2 6 9 7v2l-9-2-1 5h-2l-1-5-9 2v-2l9-7z', ship: 'M3 14h3V9h4V5h3v4h4v5h4l-3 6H6z'};
const P = Object.fromEntries(Object.entries(I).map(([k, v]) => [k, new Path2D(v)]));
const SYM = {oil: 'Olje', gas: 'Gass', iron: 'Fe', copper: 'Cu', lithium: 'Li', rare: 'Nd', uranium: 'U', gold: 'Au'}, DCOL = {oil: '#ece6d6', gas: '#a8dbea', iron: '#e79a78', copper: '#f0b47c', lithium: '#e3b8ea', rare: '#b9c7ff', uranium: '#b9ef8e', gold: '#ffdc73'};
const icon = (k, x, y, s, c, rot = 0) => { cx.save(); cx.translate(x, y); if (rot) cx.rotate(rot); cx.scale(s / 24, s / 24); cx.translate(-12, -12); cx.fillStyle = c; cx.fill(P[k]); cx.restore(); };

// ---------- tegning
let ptr = null, last = 0, lastLab = 0;
function labels() { const C = 10, gw = Math.ceil(W / C), gh = Math.ceil(H / C), m = new Map();
  for (let i = 0; i < N; i++) { const o = S.owner[i]; if (!o) continue; let a = m.get(o); if (!a) m.set(o, a = new Uint16Array(gw * gh)); a[(i / W / C | 0) * gw + (i % W / C | 0)]++; }
  S.labels = []; for (const [o, a] of m) { let b = -1, k = 0, tot = 0; for (let j = 0; j < a.length; j++) { if (!a[j]) continue; tot += a[j]; const v = a[j] * 2 + (a[j - 1] || 0) + (a[j + 1] || 0) + (a[j - gw] || 0) + (a[j + gw] || 0); if (v > b) { b = v; k = j; } } S.labels.push([o, (k % gw + .5) * C, ((k / gw | 0) + .5) * C, tot]); } }
const pathPos = (u, t) => { const f = Math.max(0, Math.min(1, (t - u.t0) / (u.t1 - u.t0))) * (u.path.length - 1), k = Math.min(u.path.length - 2, f | 0), a = u.path[k], b = u.path[k + 1] ?? a, r = f - k; let ax = a % W, bx = b % W; if (Math.abs(ax - bx) > W / 2) bx = ax; const ay = a / W | 0, by = b / W | 0; return [ax + (bx - ax) * r + .5, ay + (by - ay) * r + .5]; };
function frame(ts) {
  requestAnimationFrame(frame); if (document.hidden) return; const dt = Math.min(50, ts - last); last = ts; if (held.size && S) { for (const k of held) { cam.x += WASD[k][0] * dt * .9 / cam.z; cam.y += WASD[k][1] * dt * .9 / cam.z; } clamp(); }
  if (S?.dirty) { ox.putImageData(img, 0, 0); S.dirty = false; }
  cx.setTransform(dpr, 0, 0, dpr, 0, 0); cx.fillStyle = '#0e2d3f'; cx.fillRect(0, 0, vw, vh);
  const [X0, Y0] = toS(0, 0); cx.imageSmoothingEnabled = cam.z < 1.5; cx.drawImage(off, X0, Y0, W * cam.z, H * cam.z);
  if (!S) return; const t = now(), vis = (x, y, m = 40) => x > -m && y > -m && x < vw + m && y < vh + m;
  if (ts - lastLab > 900) { labels(); lastLab = ts; }
  const taken = new Set(S.b.filter(b => b.dep !== undefined).map(b => b.dep)), mining = tool === 'mine';
  cx.textAlign = 'center'; cx.textBaseline = 'middle';
  for (const d of deposits) { if (taken.has(d.id)) continue; const [x, y] = toS(d.x + .5, d.y + .5); if (!vis(x, y)) continue; const big = cam.z > 3 || mining;
    if (!big) { cx.fillStyle = '#0b2230'; cx.fillRect(x - 3.5, y - 3.5, 7, 7); cx.fillStyle = DCOL[d.kind]; cx.fillRect(x - 2.5, y - 2.5, 5, 5); continue; }
    cx.font = '600 12px "Barlow Condensed",sans-serif'; const w = cx.measureText(SYM[d.kind]).width + 8; cx.fillStyle = '#0b2230'; cx.fillRect(x - w / 2 - 1, y - 9, w + 2, 18); cx.fillStyle = DCOL[d.kind]; cx.fillRect(x - w / 2, y - 8, w, 16); cx.fillStyle = '#12262f'; cx.fillText(SYM[d.kind], x, y + .5);
    if (cam.z > 5) { cx.font = '500 12px Inter,sans-serif'; cx.lineWidth = 3; cx.strokeStyle = '#0b2230cc'; cx.strokeText(d.name, x, y + 18); cx.fillStyle = '#e9f1ef'; cx.fillText(d.name, x, y + 18); } }
  // rekkevidde for valgt verktøy
  if (ptr && tool && S.started) { const [mx, my] = toM(...ptr), ring = (x, y, r, c) => { const [a, b] = toS(x, y); cx.beginPath(); cx.arc(a, b, r * cam.z, 0, 7); cx.strokeStyle = c; cx.lineWidth = 1.5; cx.setLineDash([6, 5]); cx.stroke(); cx.setLineDash([]); };
    if (tool === 'light' || tool === 'heavy') { ring(mx, my, RULES.bomb[tool].r, '#ff8d75'); for (const b of S.b) if (b.o === S.you && b.type === 'airport' && b.mil) ring(b.x, b.y, RULES.bombRange(b.mil), '#ff8d7599'); }
    if (NUKE[tool]) ring(mx, my, NUKE[tool].r, '#ff8d75'); if (tool === 'sam') ring(mx, my, RULES.samR, '#8fdcae'); if (tool === 'fort') ring(mx, my, RULES.fortR, '#8fdcae'); }
  const bs = Math.max(13, Math.min(26, cam.z * 4.5));
  for (const b of S.b) { const [x, y] = toS(b.x + .5, b.y + .5); if (!vis(x, y)) continue; if (cam.z < 1.7 && b.o !== S.you && b.type !== 'airport') continue;
    cx.beginPath(); b.type === 'airport' ? cx.roundRect(x - bs * .56, y - bs * .56, bs * 1.12, bs * 1.12, 3) : cx.arc(x, y, bs * .56, 0, 7); cx.fillStyle = '#0b2230'; cx.fill(); cx.lineWidth = 2; cx.strokeStyle = css(b.o); cx.stroke(); icon(b.type, x, y, bs * .78, b.type === 'mine' ? DCOL[deposits[b.dep].kind] : '#e9f1ef');
    if (b.type === 'airport' && b.mil) { cx.fillStyle = '#ff8d75'; for (let k = 0; k < b.ready; k++) cx.fillRect(x - bs * .5 + k * 5, y + bs * .66, 4, 3); } }
  for (const u of S.units.values()) { let x, y, rot = 0; if (u.path) [x, y] = pathPos(u, t); else { const f = Math.max(0, Math.min(1, (t - u.t0) / (u.t1 - u.t0))); x = u.x0 + (u.x1 - u.x0) * f + .5; y = u.y0 + (u.y1 - u.y0) * f + .5; rot = Math.atan2(u.y1 - u.y0, u.x1 - u.x0) + Math.PI / 2; }
    const [a, b] = toS(x, y); if (!vis(a, b)) continue; const nuke = u.k === 'nuke', mil = u.k === 'boat' || u.k === 'bomber' || nuke, s = Math.max(8, Math.min(20, cam.z * (mil ? 4 : 2.6))) * (u.heavy ? 1.3 : nuke ? u.h === 'hydro' ? 1.9 : 1.5 : 1) + (mil ? 4 : 0), c = css(u.o);
    if (mil && u.o !== S.you && !u.back) { cx.beginPath(); cx.arc(a, b, s * .8, 0, 7); cx.strokeStyle = '#ff8d75'; cx.lineWidth = 1.5; cx.stroke(); }
    if (nuke) { const [p, q] = toS(u.x1 + .5, u.y1 + .5); cx.beginPath(); cx.arc(p, q, NUKE[u.h].r * cam.z, 0, 7); cx.fillStyle = `rgba(255,120,90,${.12 + .1 * Math.sin(ts / 160)})`; cx.fill(); cx.strokeStyle = '#ff8d75'; cx.lineWidth = 2; cx.stroke(); }
    const ic = u.path ? 'ship' : nuke ? 'sam' : u.k === 'bomber' ? 'bomber' : 'airport'; icon(ic, a, b, s + 4, '#0b2230', rot); icon(ic, a, b, s, mil ? c : '#e9f1ef', rot); }
  for (const f of S.fx) { const k = (ts - f.at) / f.d; if (k >= 1) continue; const [x, y] = toS(f.x + .5, f.y + .5); cx.globalAlpha = 1 - k;
    if (f.k === 'boom') { cx.beginPath(); cx.arc(x, y, f.r * cam.z * (.3 + .9 * Math.sqrt(k)), 0, 7); cx.fillStyle = '#ffb37a'; cx.fill(); cx.lineWidth = 3; cx.strokeStyle = '#fff1d8'; cx.stroke(); }
    else if (f.k === 'sam') { const [a, b] = toS(f.a + .5, f.b + .5); cx.beginPath(); cx.moveTo(a, b); cx.lineTo(x, y); cx.strokeStyle = f.ok ? '#8fdcae' : '#e9f1ef'; cx.lineWidth = 2; cx.stroke(); }
    else { cx.font = '500 13px "JetBrains Mono",monospace'; cx.lineWidth = 3; cx.strokeStyle = '#0b2230'; cx.strokeText('+' + f.n, x, y - 14 - k * 18); cx.fillStyle = '#ffd15c'; cx.fillText('+' + f.n, x, y - 14 - k * 18); } cx.globalAlpha = 1; }
  S.fx = S.fx.filter(f => ts - f.at < f.d);
  for (const [o, x, y, n] of S.labels) { const p = S.players.get(o); if (!p) continue; const s = Math.min(34, Math.sqrt(n) * cam.z * .15); const al = S.allies.get(o); if (s < 9 && o !== S.you && !al) continue; const [a, b] = toS(x, y); if (!vis(a, b, 100)) continue; const z = Math.max(12, s);
    cx.font = `600 ${z}px "Barlow Condensed",sans-serif`; cx.lineWidth = Math.max(3, z / 6); cx.lineJoin = 'round'; cx.strokeStyle = '#0b2230d0'; cx.strokeText(p.name, a, b); cx.fillStyle = al ? '#7dffc4' : '#fff'; cx.fillText(p.name, a, b); if (al) { cx.font = '600 13px "Barlow Condensed",sans-serif'; const txt = `Alliert ${igjen(al)}`, w = cx.measureText(txt).width + 12, yy = b - z * .5 - 13; cx.fillStyle = al - t < ALLY.warn ? '#ffd15c' : '#7dffc4'; cx.beginPath(); cx.roundRect(a - w / 2, yy - 9, w, 18, 4); cx.fill(); cx.fillStyle = '#0b2230'; cx.fillText(txt, a, yy + .5); } const st = S.stats.get(o);
    if (st && z > 13) { cx.font = `500 ${z * .62}px "JetBrains Mono",monospace`; cx.strokeText(kort(st[1]), a, b + z * .85); cx.fillText(kort(st[1]), a, b + z * .85); } }
}
requestAnimationFrame(frame);

// ---------- meldinger inn
const readTiles = u => { if (u[0] === 1) { let i = 0; for (let k = 1; k < u.length; k++) { const n = u[k] >>> 8; S.owner.fill(u[k] & 255, i, i + n); i += n; } paintAll(); }
  else { for (let k = 1; k < u.length; k++) S.owner[u[k] >>> 8] = u[k] & 255; for (let k = 1; k < u.length; k++) { const i = u[k] >>> 8, x = i % W; paint(i); if (x) paint(i - 1); if (x < W - 1) paint(i + 1); if (i >= W) paint(i - W); if (i < N - W) paint(i + W); } } S.dirty = true; };
function log(text, kind = '', ms = 7000) { const L = $('logg'), l = L.lastChild; if (kind === 'err' && l?.textContent === text) return l; const d = el('div', {className: kind}, text); L.append(d); const plain = [...L.children].filter(c => !c.classList.contains('req')); if (plain.length > (innerWidth < 700 ? 3 : 6)) plain[0].remove(); setTimeout(() => d.remove(), ms); return d; }
function recv(m) {
  if (!S) return; if (m instanceof Uint32Array) return readTiles(m);
  if (m.t === 'hello') { Object.assign(S, {you: m.you, started: m.started, tick: m.tick, at: performance.now(), host: m.host, manual: m.manual, code: m.code}); S.players = new Map(m.players.map(p => [p.id, p])); waitBox(); }
  else if (m.t === 'players') { S.players = new Map(m.list.map(p => [p.id, p])); S.host = m.host; waitBox(); }
  else if (m.t === 'start') { S.started = true; S.at = performance.now(); $('venter').hidden = true; setTimeout(() => S && focusMe(), 400); log('Spillet er i gang. Trykk på land ved siden av deg for å utvide', 'good'); }
  else if (m.t === 'wait') { S.wait = m.s; waitBox(); }
  else if (m.t === 'b') { S.b = m.list; S.bmap = new Map(m.list.map(b => [b.id, b])); if (panel) drawPanel(); }
  else if (m.t === 's') { S.tick = m.tick; S.at = performance.now(); S.stats = new Map(m.s.map(r => [r[0], [r[1], r[2], r[3]]])); S.me = m.me; const A = new Map(m.me.allies), diff = A.size !== S.allies.size || [...A.keys()].some(k => !S.allies.has(k)), nd = S.dust.length; S.allies = A; S.dust = S.dust.filter(c => c.until > S.tick); if (diff || nd !== S.dust.length) { paintAll(); S.dirty = true; } hud(); }
  else if (m.t === 'dust') { S.dust = m.list; paintAll(); S.dirty = true; }
  else if (m.t === 'feil') { quit(m.text); }
  else if (m.t === 'ev') for (const e of m.list) {
    if (e.e === 'msg') log(e.text, e.kind); else if (e.e === 'unit') S.units.set(e.u.id, e.u); else if (e.e === 'gone') S.units.delete(e.id);
    else if (e.e === 'boom') S.fx.push({k: 'boom', x: e.x, y: e.y, r: e.r, at: performance.now(), d: e.until ? 2600 : 900}), e.until && (S.dust.push({x: e.x, y: e.y, r: e.r, until: e.until}), paintAll(), S.dirty = true); else if (e.e === 'sam') S.fx.push({k: 'sam', a: e.x0, b: e.y0, x: e.x1, y: e.y1, ok: e.ok, at: performance.now(), d: 700});
    else if (e.e === 'cash') { if (S.fx.length < 40) S.fx.push({k: 'cash', x: e.x, y: e.y, n: e.n, at: performance.now(), d: 1400}); }
    else if (e.e === 'renew') { const p = S.players.get(e.from); if (!p) continue; const d = log(`Alliansen med ${p.name} utløper om ett minutt`, 'req', 25000); d.append(el('button', {textContent: 'Forny', onclick: () => { send({a: 'ally', to: e.from}); d.remove(); }}), el('button', {textContent: 'La utløpe', onclick: () => d.remove()})); }
    else if (e.e === 'req') { const p = S.players.get(e.from); if (!p) continue; const d = log(`${p.name} vil inngå allianse`, 'req', 19000); d.append(el('button', {textContent: 'Godta', onclick: () => { send({a: 'ally', to: e.from}); d.remove(); }}), el('button', {textContent: 'Nei', onclick: () => d.remove()})); }
    else if (e.e === 'dead') { const p = S.players.get(e.id); if (p) p.alive = false; if (e.id === S.you) result('Du er slått ut', 'Du kan se på resten av spillet eller starte på nytt.'); }
    else if (e.e === 'over') { S.over = true; const p = S.players.get(e.id); result(e.id === S.you ? 'Du vant' : `${p.name} vant`, `Spillet varte i ${Math.round(S.tick / 600)} minutter.`); } }
}
function result(h, t) { const v = $('venter'); v.hidden = false; v.replaceChildren(el('strong', {textContent: h}), t, el('div', {}, el('button', {textContent: 'Til menyen', onclick: () => quit()}), S.over ? '' : el('button', {textContent: 'Se videre', onclick: () => v.hidden = true}))); }
function waitBox() {
  if (S.started) return; const v = $('venter'), people = [...S.players.values()].filter(p => !p.bot && p.alive).length; v.hidden = false; const kids = [el('strong', {textContent: 'Trykk på kartet der du vil starte'})];
  if (S.code) { const link = `${location.origin}${location.pathname}?rom=${S.code}`; kids.push(`Romkode ${S.code}. ${people} spiller${people === 1 ? '' : 'e'} inne. `, el('div', {}, el('button', {textContent: 'Kopier lenke', onclick: async e => { try { await navigator.clipboard.writeText(link); e.target.textContent = 'Kopiert'; } catch { prompt('Kopier lenken', link); } }}))); }
  else if (!S.manual) kids.push(`Starter om ${S.wait ?? '…'} sekunder. ${people} spiller${people === 1 ? '' : 'e'} inne.`);
  if (S.manual) kids.push(S.host === S.you ? el('div', {}, el('button', {className: 'hoved', textContent: 'Start spillet', onclick: () => send({a: 'start'})})) : ' Venter på at verten starter.');
  v.replaceChildren(...kids);
}

// ---------- HUD
const RES = [['money', 'Penger'], ['oil', 'Olje'], ['metal', 'Metall'], ['min', 'Mineraler']], resEl = {};
for (const [k, n] of RES) { const b = el('b', {textContent: '0'}), s = el('small'); resEl[k] = [b, s]; $('res').append(el('span', {}, el('em', {textContent: n}), b, s)); }
$('res').onclick = () => { panel = panel?.k === 'inn' ? null : {k: 'inn'}; drawPanel(); }; $('allknapp').onclick = () => { panel = panel?.k === 'all' ? null : {k: 'all'}; drawPanel(); };
{ const pts = Array.from({length: 101}, (_, i) => `${i},${(32 - 28 * shape(i / 100)).toFixed(1)}`).join(' '), g = `0,34 ${pts} 100,34`; $('tbar').innerHTML = `<svg viewBox="0 0 100 34" preserveAspectRatio="none"><defs><clipPath id="klipp"><rect id="fyll" width="0" height="34"/></clipPath></defs><polygon points="${g}" fill="#2b5468"/><polygon points="${g}" fill="#ffd15c" clip-path="url(#klipp)"/><line x1="${PEAK * 100}" x2="${PEAK * 100}" y1="0" y2="34" stroke="#8fdcae" stroke-dasharray="3 3" vector-effect="non-scaling-stroke"/><line id="etter" y1="0" y2="34" stroke="#fff" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`; }
new ResizeObserver(() => document.documentElement.style.setProperty('--bunn', $('bunn').offsetHeight + 'px')).observe($('bunn'));
const rate = (v, d = 1) => Math.abs(v) < .05 ? '0/s' : (v < 0 ? '−' : '+') + (Math.abs(v) < 100 ? Math.abs(v).toFixed(d).replace('.', ',') : kort(Math.abs(v))) + '/s';
const TOOLS = [['mine', 'Uttak'], ['city', 'By'], ['airport', 'Flyplass'], ['port', 'Havn'], ['fort', 'Festning'], ['sam', 'Luftvern'], ['silo', 'Rakettsilo'], ['light', 'Bombetokt'], ['heavy', 'Tungt tokt'], ['atom', 'Atombombe'], ['hydro', 'Hydrogenbombe'], ['market', 'Marked']], tEl = {};
const costTxt = ([m, a = 0, b = 0]) => [m && `${kort(m)} kr`, a && `${a} metall`, b && `${b} mineral`].filter(Boolean).join(' · ');
TOOLS.forEach(([k, n], i) => { const s = el('small'), b = el('button', {title: BUILD[k]?.info || ({light: 'Krever bombefly og 15 olje', heavy: 'Krever bombefly, 40 olje og 40 mineraler', atom: 'Rammer alt i sirkelen, også deg selv og allierte', hydro: 'Dobbelt så stor radius som atombomben', market: 'Kjøp og selg ressurser'})[k], onclick: () => pick(k)}, n, s); b.setAttribute('aria-pressed', 'false'); tEl[k] = [b, s]; $('verktoy').append(b); });
function pick(k) { if (k === 'market') { tool = null; panel = panel?.k === 'market' ? null : {k: 'market'}; drawPanel(); } else tool = tool === k ? null : k; for (const t in tEl) tEl[t][0].setAttribute('aria-pressed', String(t === tool)); }
const can = ([m, a = 0, b = 0]) => S.me && S.me.money >= m && S.me.metal >= a && S.me.min >= b;
let rosterN = 10;
function hud() {
  const m = S.me; if (!m) return; for (const [k] of RES) resEl[k][0].textContent = kort(m[k]); { const r = m.rate; resEl.money[1].textContent = rate(r.tax + r.gold + r.air + r.sea, 0); resEl.oil[1].textContent = rate(r.oil - r.fuel); resEl.metal[1].textContent = rate(r.metal); resEl.min[1].textContent = rate(r.min); }
  const s = Math.max(0, (RULES.maxTicks - S.tick) / TPS | 0); $('tid').textContent = `${s / 60 | 0}:${String(s % 60).padStart(2, '0')}`; $('tid').title = 'Tid igjen';
  const f = Math.min(1, m.troops / m.max), ef = f * (1 - pct()) * 100, E = $('etter'); $('fyll').setAttribute('width', f * 100); E.setAttribute('x1', ef); E.setAttribute('x2', ef); const sh = shape(f); $('vekst').textContent = `+${kort(m.grow)}/s ${sh > .93 ? 'på topp' : f < PEAK ? 'øker' : 'avtar'} (${Math.round(f * 100)} %)`; $('vekst').className = sh < .5 ? 'lav' : '';
  $('allknapp').textContent = `Allianser: ${m.allies.length}`; $('allknapp').className = m.allies.length ? 'har' : ''; $('ttxt').textContent = `${kort(m.troops)} / ${kort(m.max)}`;
  for (const k in BUILD) { const c = BUILD[k].cost(m.nb[k]); tEl[k][1].textContent = costTxt(c); tEl[k][0].classList.toggle('dyr', !can(c)); }
  const ready = S.b.reduce((n, b) => n + (b.o === S.you && b.ready || 0), 0); for (const k of ['light', 'heavy']) { tEl[k][1].textContent = `${ready} fly klar${ready === 1 ? 't' : 'e'}`; tEl[k][0].disabled = !ready; tEl[k][0].classList.add('bombe'); } const hang = S.b.some(b => b.o === S.you && b.mil), silos = S.b.filter(b => b.o === S.you && b.type === 'silo'), klar = silos.filter(b => b.cd <= S.tick).length, vent = silos.length ? Math.min(...silos.map(b => b.cd)) : 0;
  for (const k of ['light', 'heavy']) tEl[k][0].hidden = !hang; for (const k of ['atom', 'hydro']) { const B = tEl[k][0]; B.hidden = !silos.length; B.disabled = !klar; B.classList.add('bombe'); B.classList.toggle('dyr', !can(NUKE[k].cost)); tEl[k][1].textContent = klar ? costTxt(NUKE[k].cost) : `lades ${igjen(vent)}`; if (!klar && tool === k) pick(k); }
  tEl.market[1].textContent = 'kjøp/selg'; if (!ready && (tool === 'light' || tool === 'heavy')) pick(tool);
  const top = [...S.stats].filter(([id]) => S.players.get(id)?.alive).sort((a, b) => b[1][0] - a[1][0]), n = innerWidth < 700 ? 5 : rosterN, show = top.slice(0, n), mi = top.findIndex(r => r[0] === S.you); if (mi >= n) show.push(top[mi]);
  const R = $('rader'); while (R.children.length > show.length) R.lastChild.remove();
  show.forEach(([id, st], k) => { let li = R.children[k]; if (!li) { const b = el('button', {}, el('i'), el('span'), el('b')); b.onclick = () => { panel = {k: 'player', id: +b.dataset.id}; drawPanel(); const l = S.labels.find(l => l[0] === +b.dataset.id); if (l) { cam.x = l[1]; cam.y = l[2]; clamp(); } }; li = el('li', {}, b); R.append(li); }
    const b = li.firstChild; b.dataset.id = id; b.className = id === S.you ? 'meg' : ''; b.children[0].style.background = css(id); b.children[1].textContent = S.players.get(id).name + (S.allies.has(id) ? ' (alliert)' : st[2] ? ' (forræder)' : ''); b.children[2].textContent = (st[0] / LAND * 100).toFixed(1).replace('.', ',') + ' %'; });
  const key = m.att.map(a => a[0] + '-' + a[1]).join(), K = $('kamp'); if (K.dataset.k !== key) { K.dataset.k = key; K.replaceChildren(...m.att.map(a => { const out = a[0] === S.you, b = el('button', {className: out ? '' : 'inn', title: out ? 'Trekk tilbake' : 'Motangrep'}); b.onclick = () => out ? send({a: 'retreat', to: a[1]}) : counter(a[0]); return b; })); }
  m.att.forEach((a, i) => { const out = a[0] === S.you, n = S.players.get(out ? a[1] : a[0])?.name || 'ledig land'; if (K.children[i]) K.children[i].textContent = out ? `Angriper ${n}: ${kort(a[2])} (trekk tilbake)` : `${n} angriper: ${kort(a[2])}`; });
  if (panel && panel.k !== 'airport') drawPanel(true); else if (panel) drawPanel(true);
}
function counter(id) { const i = S.owner.indexOf(id); if (i >= 0) send({a: 'attack', x: i % W, y: i / W | 0, pct: pct()}); }
let panelKey = '';
function drawPanel(soft) {
  const E = $('panel'); if (!panel || !S) { E.hidden = true; panelKey = ''; return; } const m = S.me; let kids = [], key;
  const row = (...k) => el('div', {className: 'rad'}, ...k), btn = (t, f, dis) => el('button', {textContent: t, onclick: f, disabled: !!dis});
  if (panel.k === 'airport') { const b = S.bmap.get(panel.id); if (!b || b.o !== S.you) { panel = null; return drawPanel(); } const free = RULES.airSlots - b.civ - b.mil, cu = RULES.civUp(b.civ + 1), mu = RULES.milUp(b.mil), q = [!free || b.civ >= 3 || !can(cu), !free || b.mil >= 3 || !can(mu), !b.mil || b.planes >= b.mil * 2 || !can(RULES.bomber)]; key = JSON.stringify([b.id, b.civ, b.mil, b.planes, b.ready, q]);
    kids = [el('h2', {textContent: 'Flyplass'}), el('div', {className: 'plasser'}, ...Array.from({length: 5}, (_, i) => i < b.civ ? el('i', {className: 'civ', textContent: 'Terminal'}) : i < b.civ + b.mil ? el('i', {className: 'mil', textContent: 'Hangar'}) : el('i', {textContent: 'Ledig'}))),
      el('p', {textContent: `Terminaler gir hyppigere ruter. Hver hangar rommer to bombefly og øker rekkevidden. Bombefly: ${b.planes} av ${b.mil * 2}, ${b.ready} klare.`}),
      row(btn(`Kommersiell terminal: ${costTxt(cu)}`, () => send({a: 'up', b: b.id, k: 'civ'}), q[0])), row(btn(`Militær hangar: ${costTxt(mu)}`, () => send({a: 'up', b: b.id, k: 'mil'}), q[1])), row(btn(`Nytt bombefly: ${costTxt(RULES.bomber)}`, () => send({a: 'bomber', b: b.id}), q[2]))]; }
  else if (panel.k === 'inn') { if (!m) return; const r = m.rate, mine = {}; for (const b of S.b) if (b.o === S.you && b.dep !== undefined) { const d = deposits[b.dep].kind; mine[d] = (mine[d] || 0) + 1; }
    const tr = (a, v, c = '') => el('tr', {className: c}, el('td', {textContent: a}), el('td', {textContent: v, className: v[0] === '−' ? 'min' : ''})), rows = [], ut = res => Object.entries(mine).filter(([k]) => KIND[k][0] === res).map(([k, n]) => tr(`${KIND[k][1]}, ${n} uttak`, rate(n * MINE[res] * TPS)));
    rows.push(tr('Penger', rate(r.tax + r.gold + r.air + r.sea), 'sum'), tr('Skatt fra land og byer', rate(r.tax)), tr('Flyruter', rate(r.air)), tr('Skipshandel', rate(r.sea)), ...ut('money'));
    rows.push(tr('Olje', rate(r.oil - r.fuel), 'sum'), ...ut('oil'), tr('Drivstoff til fly', rate(-r.fuel)), tr('Metall', rate(r.metal), 'sum'), ...ut('metal'), tr('Mineraler', rate(r.min), 'sum'), ...ut('min'));
    key = 'inn' + rows.map(x => x.textContent).join(); kids = [el('h2', {textContent: 'Inntekter'}), el('table', {}, el('tbody', {}, ...rows)), el('p', {textContent: 'Fly og skip vises som snitt over omtrent et halvt minutt.', style: 'margin:10px 0 0'})]; }
  else if (panel.k === 'all') { if (!m) return; const L = m.allies; key = 'all' + L.map(a => a[0] + igjen(a[1])).join() + m.renew + (panel.br || '') + (m.banned > S.tick ? igjen(m.banned) : '');
    kids = [el('h2', {textContent: 'Allianser'}), el('p', {textContent: m.banned > S.tick ? `Du brøt en allianse. Nye allianser er mulig om ${igjen(m.banned)}.` : L.length ? 'Kan fornyes det siste minuttet hvis begge vil. Brudd koster 15 % av pengene dine, gir svakt forsvar i ett minutt og sperrer nye allianser i to.' : 'Du har ingen allierte. Trykk på en spiller i stillingen for å foreslå en allianse.'})];
    for (const [id, t] of L) { const late = t - S.tick <= ALLY.warn, asked = m.renew.includes(id); kids.push(row(el('span', {textContent: `${S.players.get(id)?.name} ${igjen(t)}`}), el('span', {}, btn(asked ? 'Venter' : 'Forny', () => send({a: 'ally', to: id}), !late || asked), ' ', btn(panel.br === id ? 'Bekreft brudd' : 'Bryt', () => { if (panel.br === id) { panel.br = 0; send({a: 'unally', to: id}); } else { panel.br = id; drawPanel(); } })))); } }
  else if (panel.k === 'market') { key = 'market' + (m ? RES.slice(1).map(([k]) => [m[k] < RULES.lot, m.money < RULES.market[k][1] * RULES.lot]).join() : '');
    kids = [el('h2', {textContent: 'Marked'}), el('p', {textContent: `Hver handel er på ${RULES.lot} enheter.`}), ...RES.slice(1).map(([k, n]) => row(el('span', {textContent: n}), el('span', {}, btn(`Selg +${RULES.market[k][0] * RULES.lot}`, () => send({a: 'market', r: k}), !m || m[k] < RULES.lot), ' ', btn(`Kjøp −${RULES.market[k][1] * RULES.lot}`, () => send({a: 'market', r: k, buy: true}), !m || m.money < RULES.market[k][1] * RULES.lot))))]; }
  else if (panel.k === 'dep') { const d = deposits[panel.id], c = BUILD.mine.cost(m?.nb.mine || 0), own = d.sea || S.owner[d.y * W + d.x] === S.you; if (S.b.some(b => b.dep === d.id)) { panel = null; return drawPanel(); } key = 'dep' + d.id + can(c) + own;
    kids = [el('h2', {textContent: d.name}), el('p', {textContent: `${KIND[d.kind][1]}. Gir ${({oil: 'olje', metal: 'metall', min: 'mineraler', money: 'penger'})[KIND[d.kind][0]]}.${d.sea ? ' Feltet ligger til havs og krever at du eier kyst i nærheten.' : own ? '' : ' Du må eie området først.'}`}), row(btn(`Bygg uttak: ${costTxt(c)}`, () => send({a: 'build', t: 'mine', dep: d.id}), !own || !can(c)))]; }
  else { const p = S.players.get(panel.id), st = S.stats.get(panel.id); if (!p) { panel = null; return drawPanel(); } const ally = S.allies.has(p.id); key = 'p' + p.id + ally + p.alive + (st ? kort(st[1]) : '') + S.reqs.has(p.id);
    kids = [el('h2', {textContent: p.name}), el('p', {textContent: st ? `${kort(st[1])} tropper, ${(st[0] / LAND * 100).toFixed(1).replace('.', ',')} % av landjorda.${p.bot ? ' Bot.' : ''}` : ''})]; if (p.id !== S.you && p.alive) kids.push(row(ally ? btn('Se alliansen', () => { panel = {k: 'all'}; drawPanel(); }) : btn(S.reqs.has(p.id) ? 'Forespørsel sendt' : 'Foreslå allianse', () => { send({a: 'ally', to: p.id}); const s = S; s.reqs.add(p.id); setTimeout(() => s.reqs.delete(p.id), 15000); }, S.reqs.has(p.id)), btn('Angrip', () => counter(p.id), ally))); }
  if (soft && key === panelKey) return; panelKey = key; E.hidden = false; E.replaceChildren(el('button', {className: 'lukk', textContent: 'Lukk', onclick: () => { panel = null; drawPanel(); }}), ...kids);
}

// ---------- input
function click(sx, sy, alt) {
  if (!S) return; const [fx, fy] = toM(sx, sy), x = Math.floor(fx), y = Math.floor(fy); if (x < 0 || y < 0 || x >= W || y >= H) return;
  if (!S.started) return send({a: 'spawn', x, y}); const o = S.owner[y * W + x], tol = Math.max(3, 16 / cam.z), near = (L, f = () => true) => L.filter(f).map(b => [Math.hypot(b.x + .5 - fx, b.y + .5 - fy), b]).filter(r => r[0] < tol).sort((a, b) => a[0] - b[0])[0]?.[1];
  const used = new Set(S.b.map(b => b.dep));
  if (alt && o && o !== S.you) { panel = {k: 'player', id: o}; return drawPanel(); }
  if (tool === 'mine') { const d = near(deposits, d => !used.has(d.id)); if (d) { send({a: 'build', t: 'mine', dep: d.id}); pick('mine'); } else log('Trykk på en forekomst (merket på kartet)', 'err'); return; }
  if (tool === 'light' || tool === 'heavy') return send({a: 'bomb', x, y, heavy: tool === 'heavy'});
  if (NUKE[tool]) { send({a: 'nuke', x, y, h: tool === 'hydro'}); return pick(tool); }
  if (tool) { send({a: 'build', t: tool, x, y}); return pick(tool); }
  const b = near(S.b, b => b.o === S.you && b.type === 'airport'); if (b) { panel = {k: 'airport', id: b.id}; return drawPanel(); }
  const d = near(deposits, d => !used.has(d.id)); if (d && (o === S.you || d.sea)) { panel = {k: 'dep', id: d.id}; return drawPanel(); }
  if (panel) { panel = null; drawPanel(); } if (o === S.you) return;
  if (S.allies.has(o)) { panel = {k: 'player', id: o}; return drawPanel(); }
  if (!terrain[y * W + x]) return send({a: 'boat', x, y, pct: pct()}); send({a: 'attack', x, y, pct: pct()});
}
const pts = new Map(); let moved = 0, downAt = 0, pinch = 0;
cv.addEventListener('pointerdown', e => { try { cv.setPointerCapture(e.pointerId); } catch {} pts.set(e.pointerId, [e.clientX, e.clientY]); if (pts.size === 1) { moved = 0; downAt = performance.now(); } else { moved = 99; pinch = 0; } });
cv.addEventListener('pointermove', e => { ptr = [e.clientX, e.clientY]; const p = pts.get(e.pointerId); if (!p) return; const dx = e.clientX - p[0], dy = e.clientY - p[1];
  if (pts.size === 1) { moved += Math.abs(dx) + Math.abs(dy); if (moved > 7) { cam.x -= dx / cam.z; cam.y -= dy / cam.z; clamp(); } } pts.set(e.pointerId, [e.clientX, e.clientY]);
  if (pts.size === 2) { const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoomAt((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, d / pinch); pinch = d; } });
const up = e => { if (!pts.delete(e.pointerId)) return; pinch = 0; if (e.type === 'pointerup' && !pts.size && moved <= 7 && e.button !== 2) click(e.clientX, e.clientY, e.pointerType === 'touch' && performance.now() - downAt > 450); };
cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up); cv.addEventListener('contextmenu', e => { e.preventDefault(); if (e.pointerType !== 'touch') click(e.clientX, e.clientY, true); });
cv.addEventListener('wheel', e => { e.preventDefault(); zoomAt(e.clientX, e.clientY, Math.exp(-Math.max(-120, Math.min(120, e.deltaY)) * .002)); }, {passive: false});
const WASD = {KeyW: [0, -1], KeyA: [-1, 0], KeyS: [0, 1], KeyD: [1, 0]}, held = new Set(); addEventListener('keyup', e => held.delete(e.code)); addEventListener('blur', () => held.clear());
addEventListener('keydown', e => { if (!S || e.target.matches('input:not([type=range]),select')) return; if (!e.ctrlKey && !e.metaKey && !e.altKey && WASD[e.code]) { held.add(e.code); e.preventDefault(); return; } const n = +e.key; if (n >= 1 && n <= 9 && !tEl[TOOLS[n - 1][0]][0].disabled && !tEl[TOOLS[n - 1][0]][0].hidden) pick(TOOLS[n - 1][0]); else if (e.key === 'Escape') { if (tool) pick(tool); panel = null; drawPanel(); } });
$('pct').oninput = () => $('pctv').textContent = $('pct').value + ' %';
let sikker = 0; $('avslutt').onclick = () => { if (S?.over || performance.now() - sikker < 3000) { $('avslutt').textContent = 'Avslutt'; return quit(); } sikker = performance.now(); $('avslutt').textContent = 'Sikker?'; setTimeout(() => $('avslutt').textContent = 'Avslutt', 3000); };
$('listeknapp').onclick = () => { const o = $('rader').hidden = !$('rader').hidden; $('listeknapp').setAttribute('aria-expanded', String(!o)); };
const focusMe = () => { labels(); const l = S.labels.find(l => l[0] === S.you); if (l) { cam.x = l[1]; cam.y = l[2]; cam.z = Math.max(cam.z, 4.5); clamp(); } };

// ---------- tilkobling
function begin() { S = fresh(); panel = null; if (tool) pick(tool); paintAll(); $('logg').replaceChildren(); $('kamp').replaceChildren(); $('kamp').dataset.k = ''; $('rader').replaceChildren(); $('meny').hidden = true; $('hud').hidden = false; drawPanel(); }
const navn = () => { const n = $('navn').value.trim().slice(0, 18) || 'Spiller'; store.set('kraton-navn', n); return n; };
function quit(msg) { net?.close(); net = null; S = null; paintAll(); ox.putImageData(img, 0, 0); $('hud').hidden = true; $('meny').hidden = false; $('nettinfo').textContent = msg || info(); }
function solo() { begin(); const room = new Room({level: +$('niva').value, manual: true}); let c; c = room.join(m => recv(m instanceof Uint32Array ? m : structuredClone(m)), navn()); const h = setInterval(() => room.step(), 1000 / TPS); net = {send: m => room.recv(c, m), close: () => clearInterval(h)}; window.__rom = local ? room : undefined; }
function online(room) {
  begin(); let ws, dead = false, tries = 0, tok = null; const q = navn(); $('venter').hidden = false; $('venter').replaceChildren('Kobler til …');
  const open = () => { ws = new WebSocket(URL_WS); ws.binaryType = 'arraybuffer'; ws.onopen = () => { ws.send(JSON.stringify({hi: 1, name: q, room, tok})); };
    ws.onmessage = e => { if (typeof e.data !== 'string') return recv(new Uint32Array(e.data)); const m = JSON.parse(e.data); if (m.t === 'tok') { tok = m.tok; tries = 0; S.units.clear(); return; } recv(m); };
    ws.onclose = () => { if (dead || !S) return; if (S.over) return; if (tries++ < 5 && (tok || tries < 2)) { log('Mistet forbindelsen. Prøver igjen', 'err'); setTimeout(() => dead || open(), 900 * tries); } else quit('Fikk ikke kontakt med spillserveren. Prøv igjen om litt.'); }; };
  open(); net = {send: m => ws.readyState === 1 && ws.send(JSON.stringify(m)), close: () => { dead = true; ws.close(); }};
}
const info = () => URL_WS ? '' : 'Flerspiller åpner når spillserveren er koblet til. Du kan spille mot boter nå.';
$('navn').value = store.get('kraton-navn') || ''; $('solo').onclick = solo; $('offentlig').onclick = () => online('public'); $('privat').onclick = () => online('new');
$('offentlig').disabled = $('privat').disabled = !URL_WS; $('nettinfo').textContent = info();
const rom = new URLSearchParams(location.search).get('rom'); if (rom && URL_WS && /^[A-Z0-9]{4,6}$/.test(rom)) { $('offentlig').textContent = `Bli med i rom ${rom}`; $('offentlig').className = 'hoved'; $('offentlig').onclick = () => online(rom); }
