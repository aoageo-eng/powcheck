// Flerspillerserver for Kraton. Lagrer ingenting: rom og navn ligger bare i minnet.
import http from 'http'; import fs from 'fs'; import path from 'path'; import crypto from 'crypto'; import {fileURLToPath} from 'url';
import {WebSocketServer} from 'ws';
import {Room, TPS} from '../motor.js';
const env = process.env, PORT = +(env.PORT || 8080), HOST = env.HOST || '127.0.0.1', MAX_ROOMS = +(env.MAX_ROOMS || 3), MAX_IN_ROOM = +(env.MAX_IN_ROOM || 30), PER_IP = +(env.PER_IP || 6);
const ORIGINS = (env.ORIGINS || 'https://powcheck.no,https://www.powcheck.no').split(','), DEV = env.DEV === '1', LOBBY = +(env.LOBBY_TICKS || 250);
const rooms = new Map(), ips = new Map();
const code = () => { const A = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'; let c; do c = Array.from(crypto.randomBytes(5), b => A[b % A.length]).join(''); while (rooms.has(c)); return c; };
const clean = n => String(n ?? '').normalize('NFC').replace(/[^\p{L}\p{N} ._-]/gu, '').trim().slice(0, 18) || 'Spiller';
function make(priv) { if (rooms.size >= MAX_ROOMS) return null; const c = code(), r = new Room({manual: priv, wait: LOBBY, code: priv ? c : null, bots: 26, level: 1}); r.key = c; r.priv = priv; r.toks = new Map(); r.empty = 0; rooms.set(c, r); return r; }

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..'), types = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.woff2': 'font/woff2'};
const srv = http.createServer((q, s) => {
  if (q.url === '/helse') { s.setHeader('content-type', 'application/json'); return s.end(JSON.stringify({ok: true, rom: rooms.size, spillere: wss.clients.size})); }
  if (DEV) { let f = path.join(root, path.normalize(decodeURIComponent(q.url.split('?')[0]))); if (f.endsWith('/')) f += 'index.html'; if (f.startsWith(root + path.sep) && types[path.extname(f)] && fs.existsSync(f)) { s.setHeader('content-type', types[path.extname(f)]); return fs.createReadStream(f).pipe(s); } }
  s.statusCode = 404; s.end();
});
const wss = new WebSocketServer({noServer: true, maxPayload: 1024, perMessageDeflate: false});
srv.on('upgrade', (q, sock, head) => {
  const ip = (env.TRUST_PROXY === '1' && String(q.headers['x-forwarded-for'] || '').split(',').pop().trim()) || q.socket.remoteAddress;
  if (q.url !== '/ws' || (!DEV && !ORIGINS.includes(q.headers.origin)) || (ips.get(ip) || 0) >= PER_IP || wss.clients.size >= MAX_ROOMS * MAX_IN_ROOM) { sock.end('HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n'); return; }
  wss.handleUpgrade(q, sock, head, ws => { ips.set(ip, (ips.get(ip) || 0) + 1); ws.on('close', () => { const n = ips.get(ip) - 1; n > 0 ? ips.set(ip, n) : ips.delete(ip); }); client(ws); });
});
function client(ws) {
  let room = null, c = null, budget = 20, last = Date.now(); ws.alive = true; ws.on('pong', () => ws.alive = true); ws.on('error', () => {});
  const hello = setTimeout(() => { if (!room) ws.close(); }, 8000);
  const send = m => { if (ws.readyState !== 1) return; if (ws.bufferedAmount > 3e6) return ws.terminate(); ws.send(m instanceof Uint32Array ? m : JSON.stringify(m)); };
  const fail = text => { send({t: 'feil', text}); ws.close(); };
  ws.on('message', (d, bin) => {
    const t = Date.now(); budget = Math.min(20, budget + (t - last) / 1000 * 10); last = t; if (--budget < 0) { if (budget < -100) ws.terminate(); return; }
    if (bin) return; let m; try { m = JSON.parse(d); } catch { return; } if (!m || typeof m !== 'object') return;
    if (room) { try { room.recv(c, m); } catch (e) { console.error('kommando', e); } return; }
    if (m.hi !== 1) return; clearTimeout(hello);
    if (typeof m.tok === 'string') for (const r of rooms.values()) { const id = r.toks.get(m.tok); if (id) { for (const o of [...r.clients]) if (o.id === id) { r.clients.delete(o); o.ws?.terminate(); } return enter(r, m.tok, id); } }
    if (m.tok) return fail('Spillet er avsluttet.');
    let r; if (m.room === 'new') r = make(true); else if (m.room === 'public') r = [...rooms.values()].find(r => !r.priv && !r.g.started && r.clients.size < MAX_IN_ROOM) || make(false);
    else { r = rooms.get(String(m.room)); if (!r) return fail('Fant ikke rommet. Be om en ny lenke.'); if (r.g.started) return fail('Spillet i rommet har allerede startet.'); if (r.clients.size >= MAX_IN_ROOM) return fail('Rommet er fullt.'); }
    if (!r) return fail('Alle rom er opptatt akkurat nå. Prøv igjen om litt.');
    const tok = crypto.randomBytes(18).toString('base64url'); send({t: 'tok', tok}); const n = r.join(send, clean(m.name)); if (!n) return fail('Kunne ikke bli med.'); n.ws = ws; r.toks.set(tok, n.id); room = r; c = n;
  });
  const enter = (r, tok, id) => { send({t: 'tok', tok}); if (r.g.started || r.g.players[id].alive) { c = r.join(send, '', id); c.ws = ws; room = r; } else fail('Plassen din er borte. Bli med på nytt.'); };
  ws.on('close', () => { clearTimeout(hello); if (room && c && room.clients.has(c)) room.leave(c); });
}
let next = Date.now();
setInterval(() => { let k = 0; while (Date.now() >= next && k++ < 3) { next += 1000 / TPS; for (const [key, r] of rooms) {
  try { r.step(); } catch (e) { console.error('rom', key, e); for (const c of r.clients) c.ws?.close(); rooms.delete(key); continue; }
  r.empty = r.clients.size ? 0 : r.empty + 1; if (r.g.over) r.done = (r.done || 0) + 1; if (r.empty > (r.g.started ? 600 : 50) || r.done > 600) { for (const c of r.clients) c.ws?.close(); rooms.delete(key); } } } if (Date.now() - next > 1000) next = Date.now(); }, 20);
setInterval(() => { for (const w of wss.clients) { if (!w.alive) { w.terminate(); continue; } w.alive = false; w.ping(); } }, 25000);
srv.listen(PORT, HOST, () => console.log(`Kraton kjører på ${HOST}:${PORT}`));
