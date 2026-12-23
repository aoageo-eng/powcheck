// Spillmotoren. Samme kode kjører i nettleseren (alene) og på serveren (flerspiller).
import kart from './kartdata.js';
import {W, H, DEPOSITS, NATIONS, toXY} from './geo.js';
export {W, H};
export const N = W * H, TPS = 10;

const raw = typeof Buffer !== 'undefined' ? Buffer.from(kart, 'base64') : Uint8Array.from(atob(kart), c => c.charCodeAt(0));
export const terrain = new Uint8Array(N);
let _land = 0;
for (let i = 0; i < N; i++) { terrain[i] = raw[i >> 2] >> ((i & 3) * 2) & 3; if (terrain[i]) _land++; }
export const LAND = _land;
const comp = new Uint16Array(N); // hvilken landmasse hver rute hører til
{ let c = 0; for (let i = 0; i < N; i++) if (terrain[i] && !comp[i]) { const q = [i]; comp[i] = ++c; for (let k = 0; k < q.length; k++) { const j = q[k], x = j % W; for (const n of [x ? j - 1 : j + W - 1, x < W - 1 ? j + 1 : j - W + 1, j - W, j + W]) if (n >= 0 && n < N && terrain[n] && !comp[n]) { comp[n] = c; q.push(n); } } } }

export const KIND = { // hva forekomsten gir
  oil: ['oil', 'Olje'], gas: ['oil', 'Gass'], iron: ['metal', 'Jern'], copper: ['metal', 'Kobber'],
  lithium: ['min', 'Litium'], rare: ['min', 'Sjeldne jordarter'], uranium: ['min', 'Uran'], gold: ['money', 'Gull']};
export const deposits = DEPOSITS.map(([kind, name, lo, la], id) => {
  let [x, y] = toXY(lo, la);
  if (!terrain[y * W + x]) { // flytt til land hvis kysten er like ved
    let best = 9; const [ox, oy] = [x, y];
    if (kind !== 'oil' && kind !== 'gas') best = 40;
    const r = best === 9 ? 1 : 6;
    for (let dy = -r; dy <= r; dy++) for (let dx = -r; dx <= r; dx++) { const X = ox + dx, Y = oy + dy, d = dx * dx + dy * dy;
      if (X >= 0 && X < W && Y >= 0 && Y < H && terrain[Y * W + X] && d < best) { best = d; x = X; y = Y; } }
  }
  return {id, kind, name, x, y, sea: !terrain[y * W + x]};
});

// Kostnad: [penger, metall, mineraler]. n = hvor mange du har av typen fra før.
export const BUILD = {
  city:    {name: 'By', cost: n => [400 + 300 * n, 0, 0], info: 'Flere tropper og skatteinntekter'},
  mine:    {name: 'Uttak', cost: n => [250 + 90 * n, 0, 0], info: 'Brønn eller gruve på en forekomst'},
  port:    {name: 'Havn', cost: n => [450 + 300 * n, 0, 0], info: 'Handelsskip mellom havner'},
  airport: {name: 'Flyplass', cost: n => [800 + 450 * n, 30, 0], info: 'Starter med én kommersiell terminal'},
  sam:     {name: 'Luftvern', cost: n => [600 + 300 * n, 60, 10], info: 'Skyter ned bombefly i nærheten'},
  fort:    {name: 'Festning', cost: n => [250 + 120 * n, 20, 0], info: 'Dobbelt så dyrt å angripe rundt'},
  silo:    {name: 'Rakettsilo', cost: n => [2000 + 1500 * n, 150, 50], info: 'Kreves for atom- og hydrogenbomber'}};
export const MINE = {oil: .16, metal: .16, min: .1, money: .8}; // per tikk og uttak
export const ALLY = {ticks: 5 * 60 * TPS, warn: 60 * TPS, traitor: 60 * TPS, ban: 120 * TPS, fine: .15};
export const NUKE = {atom: {name: 'Atombombe', r: 15, cost: [2500, 150, 200], reload: 60 * TPS, stop: .45, dust: 60 * TPS}, hydro: {name: 'Hydrogenbombe', r: 32, cost: [9000, 400, 700], reload: 150 * TPS, stop: .25, dust: 120 * TPS}};
export const RULES = {fortR: 13, samR: 20, samReload: 45, airSlots: 5, airMax: 3, offshoreR: 26, winShare: .55, maxTicks: 30 * 60 * TPS, boatMax: 3, tileGap: 5,
  bomber: [350, 40, 0], bomb: {light: {r: 4, oil: 15, min: 0}, heavy: {r: 9, oil: 40, min: 40}},
  civUp: l => [500 * l, 20 * l, 0], milUp: l => [500 + 450 * l, 50 + 30 * l, 0],
  bombRange: mil => 90 + 60 * mil, market: {oil: [2, 5], metal: [2, 5], min: [5, 11]}, lot: 50};
export const maxTroops = p => 1800 + 62 * Math.pow(p.tiles, .75) + p.nb.city * 6000;
// Troppevekst per tikk: raskest når du har 30 % av maks, null ved fullt
export const PEAK = .3;
export const shape = f => f >= 1 ? 0 : Math.max(.08 * (1 - f), Math.pow(f / PEAK, .6) * Math.pow((1 - f) / (1 - PEAK), 1.4));
export const growth = (t, m) => .62 * (3 + Math.pow(.42 * m, .73) / 38) * shape(Math.max(0, t) / m);
export const income = p => 1 + .0007 * p.tiles + p.nb.city * .6; // per tikk

const D8 = [[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]];
const each4 = (i, f) => { const x = i % W; f(x ? i - 1 : i + W - 1); f(x < W - 1 ? i + 1 : i - W + 1); if (i >= W) f(i - W); if (i < N - W) f(i + W); };
const dist = (ax, ay, bx, by) => Math.hypot(ax - bx, ay - by);
const coastal = i => { let c = false; if (terrain[i]) each4(i, n => { if (!terrain[n]) c = true; }); return c; };
const CMD = new Set(['spawn', 'attack', 'boat', 'build', 'up', 'bomber', 'bomb', 'ally', 'unally', 'market', 'retreat', 'nuke']);

export class Game {
  constructor({seed = Math.random() * 2 ** 32 >>> 0, bots = 28, level = 1} = {}) {
    this.s = seed; this.level = level; this.tick = 0; this.started = false; this.over = null;
    this.owner = new Uint8Array(N); this.players = [null]; this.buildings = new Map(); this.units = new Map(); this.attacks = [];
    this.nid = 1; this.dirty = new Set(); this.ev = []; this.bdirty = false; this.requests = new Map(); this.craters = []; this.paths = new Map();
    this.prev = new Int32Array(N); this.stamp = new Uint32Array(N); this.sid = 0; this.inFront = new Uint8Array(N);
    const pool = NATIONS.map(n => [this.rnd(), n]).sort((a, b) => a[0] - b[0]).slice(0, bots);
    for (const [, [name, lo, la]] of pool) {
      const p = this.add(name, true), [x, y] = toXY(lo, la);
      const t = this.nearLand(x, y, 12); if (t >= 0) this.placeSpawn(p, t);
    }
  }
  rnd() { let t = this.s += 0x6D2B79F5; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296; }
  add(name, bot = false) {
    if (this.players.length > 200) return null;
    const p = {id: this.players.length, name, bot, tiles: 0, troops: 0, money: 400, oil: 60, metal: 80, min: 20, alive: true, spawn: -1, allies: new Map(), renew: new Set(), decided: new Map(), banned: 0, acc: {}, rate: {tax: 0, gold: 0, air: 0, sea: 0, oil: 0, metal: 0, min: 0, fuel: 0},
      nb: {city: 0, mine: 0, port: 0, airport: 0, sam: 0, fort: 0, silo: 0}, traitor: 0, hostile: new Map(), think: 0, seaAt: 0};
    this.players.push(p); return p;
  }
  nearLand(x, y, r) { let b = -1, bd = 1e9; for (let Y = Math.max(0, y - r); Y <= Math.min(H - 1, y + r); Y++) for (let X = Math.max(0, x - r); X <= Math.min(W - 1, x + r); X++) { const d = (X - x) ** 2 + (Y - y) ** 2, i = Y * W + X; if (d < bd && terrain[i] && !this.owner[i]) { bd = d; b = i; } } return b; }
  setOwner(i, o) {
    const a = this.owner[i]; if (a === o) return;
    if (a) this.players[a].tiles--; if (o) this.players[o].tiles++;
    this.owner[i] = o; this.dirty.add(i);
  }
  placeSpawn(p, t) {
    if (p.spawn >= 0) for (let i = 0; i < N; i++) if (this.owner[i] === p.id) this.setOwner(i, 0);
    p.spawn = t; p.troops = 1500; const q = [t], s = new Set(q);
    for (let k = 0; k < q.length && k < 52; k++) { this.setOwner(q[k], p.id); each4(q[k], n => { if (terrain[n] && !this.owner[n] && !s.has(n)) { s.add(n); q.push(n); } }); }
  }
  start() {
    for (const p of this.players) if (p && p.alive && p.spawn < 0) for (let k = 0; k < 4000; k++) { const i = this.rnd() * N | 0; if (terrain[i] === 1 && !this.owner[i] && this.nearLand(i % W, i / W | 0, 3) >= 0) { this.placeSpawn(p, i); break; } }
    this.started = true; this.tick = 0;
  }
  say(p, text, kind = '') { this.ev.push({e: 'msg', to: p, text, kind}); }
  pay(p, [m, me = 0, mi = 0], oil = 0) { if (p.money < m || p.metal < me || p.min < mi || p.oil < oil) return false; p.money -= m; p.metal -= me; p.min -= mi; p.oil -= oil; return true; }
  got(p, k, v) { p.acc[k] = (p.acc[k] || 0) + v; }
  isAlly(a, b) { return a === b || (a && this.players[a].allies.has(b)); }
  hostile(a, b) { const u = b && this.players[a].hostile.get(b); return u > this.tick; }
  anger(a, b) { if (a && b) { this.players[b].hostile.set(a, this.tick + 900); this.players[a].hostile.set(b, this.tick + 600); } }

  // ---- kommandoer. Returnerer feiltekst eller null
  cmd(id, c) {
    const p = this.players[id]; if (!p || !p.alive || this.over || !c || !CMD.has(c.a)) return null;
    const int = v => Number.isInteger(v);
    const i = int(c.x) && int(c.y) && c.x >= 0 && c.x < W && c.y >= 0 && c.y < H ? c.y * W + c.x : -1;
    if (c.a === 'spawn') { if (this.started || i < 0) return null; const t = this.nearLand(c.x, c.y, 4); if (t < 0) return 'Velg et ledig sted på land'; this.placeSpawn(p, t); return null; }
    if (!this.started) return null;
    const pct = Math.max(.05, Math.min(1, +c.pct || .3));
    switch (c.a) {
      case 'attack': { if (i < 0) return null; const to = this.owner[i];
        if (!terrain[i]) return 'Velg land'; if (to === id) return null; if (this.isAlly(id, to)) return 'Dere er allierte. Bryt alliansen først';
        if (!to) { let same = false; for (let k = 0; k < N; k++) if (this.owner[k] === id && comp[k] === comp[i]) { same = true; break; } if (!same) return this.boat(p, i, pct); }
        return this.attack(p, to, Math.floor(p.troops * pct), i); }
      case 'boat': return i < 0 ? null : this.boat(p, i, pct);
      case 'build': return this.build(p, c.t, i, c.dep);
      case 'up': { const b = this.mineB(id, c.b, 'airport'); if (!b || (c.k !== 'civ' && c.k !== 'mil')) return null;
        if (b.civ + b.mil >= RULES.airSlots || b[c.k] >= RULES.airMax) return 'Ingen ledig plass på flyplassen';
        if (!this.pay(p, c.k === 'civ' ? RULES.civUp(b.civ + 1) : RULES.milUp(b.mil))) return 'Ikke råd';
        b[c.k]++; this.bdirty = true; return null; }
      case 'bomber': { const b = this.mineB(id, c.b, 'airport'); if (!b) return null; if (!b.mil) return 'Bygg militær del først'; if (b.planes >= b.mil * 2) return 'Hangarene er fulle';
        if (!this.pay(p, RULES.bomber)) return 'Ikke råd'; b.planes++; b.ready++; this.bdirty = true; return null; }
      case 'bomb': return i < 0 ? null : this.bomb(p, i, c.heavy === true);
      case 'ally': { const q = this.players[c.to]; if (!int(c.to) || !q || !q.alive || q === p) return null;
        if (p.allies.has(q.id)) { const left = p.allies.get(q.id) - this.tick; if (left > ALLY.warn) return 'Kan fornyes det siste minuttet'; p.renew.add(q.id);
          if (q.renew.has(id)) { const t = this.tick + ALLY.ticks; p.allies.set(q.id, t); q.allies.set(id, t); p.renew.delete(q.id); q.renew.delete(id); this.say(id, `Alliansen med ${q.name} er fornyet`, 'good'); this.say(q.id, `Alliansen med ${p.name} er fornyet`, 'good'); } return null; }
        if (p.banned > this.tick) return `Du brøt en allianse og må vente ${Math.ceil((p.banned - this.tick) / TPS)} s`; if (q.banned > this.tick) return `${q.name} brøt nylig en allianse og kan ikke inngå nye ennå`;
        const back = q.id * 1000 + id; if (this.requests.get(back) > this.tick) { this.requests.delete(back); const t = this.tick + ALLY.ticks; p.allies.set(q.id, t); q.allies.set(id, t); p.hostile.delete(q.id); q.hostile.delete(id);
          this.attacks = this.attacks.filter(a => { const x = (a.from === id && a.to === q.id) || (a.from === q.id && a.to === id); if (x) this.players[a.from].troops += a.troops; return !x; });
          this.say(id, `Du er nå alliert med ${q.name}`, 'good'); this.say(q.id, `Du er nå alliert med ${p.name}`, 'good'); return null; }
        const k = id * 1000 + q.id; if (this.requests.get(k) > this.tick) return 'Forespørsel er allerede sendt'; this.requests.set(k, this.tick + 200); this.ev.push({e: 'req', to: q.id, from: id}); return null; }
      case 'unally': { const q = this.players[c.to]; if (!int(c.to) || !q || !p.allies.has(c.to)) return null; this.betray(p, q); return null; }
      case 'nuke': return i < 0 ? null : this.launch(p, i, c.h === true ? 'hydro' : 'atom');
      case 'market': { const m = Object.hasOwn(RULES.market, c.r) && RULES.market[c.r]; if (!m) return null; const L = RULES.lot;
        if (c.buy) { if (p.money < m[1] * L) return 'Ikke råd'; p.money -= m[1] * L; p[c.r] += L; } else { if (p[c.r] < L) return 'Du har for lite å selge'; p[c.r] -= L; p.money += m[0] * L; } return null; }
      case 'retreat': for (const a of this.attacks) if (a.from === id && a.to === c.to) a.stop = true; return null;
    }
    return null;
  }
  betray(p, q) {
    p.allies.delete(q.id); q.allies.delete(p.id); p.renew.delete(q.id); q.renew.delete(p.id); p.traitor = this.tick + ALLY.traitor; p.banned = this.tick + ALLY.ban;
    const f = p.money * ALLY.fine; p.money -= f; q.money += f; this.anger(p.id, q.id); this.say(0, `${p.name} brøt alliansen med ${q.name}`, 'bad');
    this.say(p.id, `Straff: ${Math.round(f)} kr i bot, svakt forsvar i 60 s og ingen nye allianser på 2 min`, 'bad'); this.say(q.id, `Du fikk ${Math.round(f)} kr i erstatning`, 'good');
  }
  stepAllies() {
    for (const p of this.players) if (p && p.alive) for (const [id, t] of [...p.allies]) if (id > p.id) { const q = this.players[id], left = t - this.tick;
      if (left <= 0) { p.allies.delete(id); q.allies.delete(p.id); p.renew.delete(id); q.renew.delete(p.id); this.say(p.id, `Alliansen med ${q.name} er utløpt`); this.say(id, `Alliansen med ${p.name} er utløpt`); }
      else if (left <= ALLY.warn && left > ALLY.warn - 10) { this.ev.push({e: 'renew', to: p.id, from: id}, {e: 'renew', to: id, from: p.id}); } }
  }
  launch(p, i, k) {
    const B = NUKE[k], to = this.owner[i]; if (!to || to === p.id) return 'Velg et mål hos en motstander'; if (this.isAlly(p.id, to)) return 'Dere er allierte. Bryt alliansen først';
    if (!p.nb.silo) return 'Bygg en rakettsilo først'; const x = i % W, y = i / W | 0; let best = null, bd = 1e9;
    for (const b of this.buildings.values()) if (b.o === p.id && b.type === 'silo' && b.cd <= this.tick) { const d = dist(b.x, b.y, x, y); if (d < bd) { bd = d; best = b; } }
    if (!best) return 'Siloen lades fortsatt'; if (!this.pay(p, B.cost)) return 'Ikke råd';
    best.cd = this.tick + B.reload; this.bdirty = true; this.anger(p.id, to); this.say(0, `${p.name} har skutt opp en ${B.name.toLowerCase()} mot ${this.players[to].name}`, 'bad');
    this.unit({k: 'nuke', h: k, o: p.id, x0: best.x, y0: best.y, x1: x, y1: y, t1: this.tick + Math.ceil(bd / 2.6) + 40}); return null;
  }
  fallout(u) {
    const B = NUKE[u.h], r = B.r, hit = new Map(), by = this.players[u.o];
    for (let Y = Math.max(0, u.y1 - r); Y <= Math.min(H - 1, u.y1 + r); Y++) for (let X = Math.max(0, u.x1 - r); X <= Math.min(W - 1, u.x1 + r); X++) { const i = Y * W + X, o = this.owner[i], d = (X - u.x1) ** 2 + (Y - u.y1) ** 2;
      if (o && d <= r * r && (d < r * r * .75 || this.rnd() < .5)) { hit.set(o, (hit.get(o) || 0) + 1); this.setOwner(i, 0); } }
    const c = {x: u.x1, y: u.y1, r, until: this.tick + B.dust}; this.craters.push(c); this.ev.push({e: 'boom', x: c.x, y: c.y, r, until: c.until});
    for (const b of [...this.buildings.values()]) if (dist(b.x, b.y, u.x1, u.y1) <= r) { this.say(b.o, `${BUILD[b.type].name} ødelagt av ${B.name.toLowerCase()}`, 'bad'); this.moveB(b, 0); }
    for (const [o, n] of hit) { const q = this.players[o]; q.troops *= 1 - Math.min(.75, (u.h === 'hydro' ? .06 : .03) + n / (q.tiles + n) * 1.5); if (o !== u.o) { if (by.allies.has(o)) this.betray(by, q); else this.anger(u.o, o); } if (!q.tiles) this.kill(q, o === u.o ? null : by); }
  }
  dusty(x, y) { for (const c of this.craters) if ((c.x - x) ** 2 + (c.y - y) ** 2 <= c.r * c.r) return true; return false; }
  mineB(id, b, type) { const x = this.buildings.get(b); return x && x.o === id && x.type === type ? x : null; }

  attack(p, to, troops, hint, landed = false) {
    if (troops < 10) return 'For få tropper';
    const front = this.scan(p.id, to);
    if (!front.length) return landed ? 'Ingen grense' : this.boat(p, hint, troops / Math.max(1, p.troops));
    if (!landed) p.troops -= troops;
    if (to) { this.anger(p.id, to);
      const o = this.attacks.find(a => a.from === to && a.to === p.id);
      if (o) { const k = Math.min(o.troops, troops); o.troops -= k; troops -= k; if (troops < 1) return null; } }
    const ex = this.attacks.find(a => a.from === p.id && a.to === to);
    if (ex) { ex.troops += troops; return null; }
    if (to && this.players[to]) this.say(to, `${p.name} angriper deg`, 'bad');
    this.attacks.push({from: p.id, to, troops, front, acc: 0, rescan: 0}); return null;
  }
  scan(from, to) { const f = [], o = this.owner; for (let i = 0; i < N; i++) if (o[i] === to && terrain[i]) { const x = i % W;
    if ((x && o[i - 1] === from) || (x < W - 1 && o[i + 1] === from) || (i >= W && o[i - W] === from) || (i < N - W && o[i + W] === from)) f.push(i); } return f; }
  borders(id) { const s = new Map(), o = this.owner; for (let i = 0; i < N; i++) if (o[i] === id) { const x = i % W; const t = n => { if (terrain[n] && o[n] !== id) s.set(o[n], (s.get(o[n]) || 0) + 1); };
    if (x) t(i - 1); if (x < W - 1) t(i + 1); if (i >= W) t(i - W); if (i < N - W) t(i + W); } return s; }
  near(i, o) { let c = 0; each4(i, n => { if (this.owner[n] === o) c++; }); return c; }

  stepAttack(a) {
    const p = this.players[a.from], q = a.to ? this.players[a.to] : null;
    if (a.stop || !p.alive || (q && (!q.alive || p.allies.has(q.id)))) { p.troops += a.troops * (a.stop ? .8 : 1); return false; }
    const f = a.front, dens = q ? q.troops / Math.max(1, q.tiles) : 0;
    const ratio = q ? Math.max(.35, Math.min(2.2, a.troops / Math.max(1, q.troops))) : 1.25;
    a.acc += .6 + Math.min(f.length, 600) * .075 * ratio; let n = a.acc | 0; a.acc -= n; let tries = n * 6 + 12;
    const forts = q ? [...this.buildings.values()].filter(b => b.type === 'fort' && b.o === a.to) : [];
    while (n > 0 && tries-- > 0) {
      if (!f.length) { if (a.rescan++ > 3) { p.troops += a.troops; return false; } a.front = this.scan(a.from, a.to); if (!a.front.length) { p.troops += a.troops; return false; } return true; }
      let k = this.rnd() * f.length | 0; const k2 = this.rnd() * f.length | 0; if (this.near(f[k2], a.from) > this.near(f[k], a.from)) k = k2;
      const i = f[k], nb = this.near(i, a.from);
      if (this.owner[i] !== a.to || !nb) { f[k] = f[f.length - 1]; f.pop(); continue; }
      const T = terrain[i]; if (T > 1 && this.rnd() < (T === 3 ? .6 : .3)) continue;
      let cost = T === 3 ? 3.4 : T === 2 ? 2.3 : 1.5;
      if (q) { cost = (1 + dens * 1.12) * (T === 3 ? 1.6 : T === 2 ? 1.25 : 1); if (q.traitor > this.tick) cost *= .6; const x = i % W, y = i / W | 0; if (forts.some(b => dist(b.x, b.y, x, y) <= RULES.fortR)) cost *= 2; }
      if (this.craters.length && this.dusty(i % W, i / W | 0)) cost = cost * 3 + 3;
      if (a.troops < cost) { p.troops += a.troops; return false; }
      a.troops -= cost; if (q) q.troops = Math.max(0, q.troops - dens);
      f[k] = f[f.length - 1]; f.pop(); this.setOwner(i, a.from); this.captured(i, a.from); n--; a.rescan = 0;
      each4(i, m => { if (terrain[m] && this.owner[m] === a.to) f.push(m); });
    }
    if (f.length > 6000) a.front = this.scan(a.from, a.to);
    if (q && q.tiles < 40) { for (let i = 0; i < N; i++) if (this.owner[i] === q.id) { this.setOwner(i, p.id); this.captured(i, p.id); } p.money += q.money * .5; this.kill(q, p); p.troops += a.troops; return false; }
    return true;
  }
  captured(i, o) { const x = i % W, y = i / W | 0; for (const b of this.buildings.values()) if (b.x === x && b.y === y) this.moveB(b, o); }
  moveB(b, o) { if (b.o) this.players[b.o].nb[b.type]--; this.bdirty = true; if (!o) { this.buildings.delete(b.id); return; } b.o = o; this.players[o].nb[b.type]++; if (b.type === 'airport') { b.planes = 0; b.ready = 0; b.mil = 0; b.civ = Math.max(1, b.civ - 1); } }
  kill(q, by) {
    if (!q.alive) return; q.alive = false; q.troops = 0;
    for (const b of [...this.buildings.values()]) if (b.o === q.id) this.moveB(b, by ? by.id : 0);
    for (const p of this.players) if (p) p.allies.delete(q.id); q.allies.clear();
    this.attacks = this.attacks.filter(a => a.from !== q.id);
    this.say(0, by ? `${q.name} er slått ut av ${by.name}` : `${q.name} er slått ut`); this.ev.push({e: 'dead', id: q.id});
  }

  build(p, type, i, dep) {
    if (!Object.hasOwn(BUILD, type)) return null; let x, y, d = null;
    if (type === 'mine') { d = deposits[dep]; if (!Number.isInteger(dep) || !d) return null; x = d.x; y = d.y; i = y * W + x;
      if ([...this.buildings.values()].some(b => b.dep === d.id)) return 'Forekomsten er allerede i drift';
      if (d.sea ? !this.ownsNear(p.id, x, y, RULES.offshoreR) : this.owner[i] !== p.id) return d.sea ? 'Du må eie kyst nærmere feltet' : 'Du må eie området først'; }
    else { if (i < 0) return null; x = i % W; y = i / W | 0; if (this.owner[i] !== p.id) return 'Bygg på eget land';
      if (type === 'port' && !coastal(i)) { let b = -1, bd = 30; for (let Y = Math.max(0, y - 5); Y <= Math.min(H - 1, y + 5); Y++) for (let X = Math.max(0, x - 5); X <= Math.min(W - 1, x + 5); X++) { const j = Y * W + X, q = (X - x) ** 2 + (Y - y) ** 2; if (q < bd && this.owner[j] === p.id && coastal(j)) { bd = q; b = j; } } if (b < 0) return 'Havn må ligge ved kysten'; x = b % W; y = b / W | 0; }
      for (const b of this.buildings.values()) if (dist(b.x, b.y, x, y) < RULES.tileGap) return 'For nær en annen bygning'; }
    if (!this.pay(p, BUILD[type].cost(p.nb[type]))) return 'Ikke råd';
    const b = {id: this.nid++, type, o: p.id, x, y, cd: 40}; if (d) b.dep = d.id; if (type === 'silo') b.cd = this.tick + 150; if (type === 'airport') Object.assign(b, {civ: 1, mil: 0, planes: 0, ready: 0});
    this.buildings.set(b.id, b); p.nb[type]++; this.bdirty = true; return null;
  }
  ownsNear(id, x, y, r) { for (let Y = Math.max(0, y - r); Y <= Math.min(H - 1, y + r); Y++) for (let X = Math.max(0, x - r); X <= Math.min(W - 1, x + r); X++) if (this.owner[Y * W + X] === id && dist(X, Y, x, y) <= r) return true; return false; }

  // Korteste sjøvei fra nærmeste egen kyst til målet
  sea(target, ok, limit = 160000) {
    const st = ++this.sid, S = this.stamp, P = this.prev, q = []; S[target] = st; P[target] = -1;
    each4(target, n => { if (!terrain[n]) { S[n] = st; P[n] = target; q.push(n); } });
    for (let k = 0; k < q.length && k < limit; k++) { const i = q[k], x = i % W, y = i / W | 0;
      for (const [dx, dy] of D8) { const Y = y + dy; if (Y < 0 || Y >= H) continue; const n = Y * W + (x + dx + W) % W; if (S[n] === st) continue; S[n] = st;
        if (terrain[n]) { if (!dx !== !dy && ok(n)) { const path = [n]; let c = i; while (c >= 0) { path.push(c); c = P[c]; } return path; } S[n] = 0; continue; }
        P[n] = i; q.push(n); } }
    return null;
  }
  unit(u) { u.id = this.nid++; u.t0 = this.tick; this.units.set(u.id, u); const {path, ...r} = u; if (path) { r.path = path.filter((_, k) => k % 4 === 0 || k === path.length - 1); }
    delete r.troops; this.ev.push({e: 'unit', u: r}); return u; }
  boat(p, i, pct) {
    if (this.tick < p.seaAt) return 'Flåten laster fortsatt'; let c = 0; for (const u of this.units.values()) if (u.k === 'boat' && u.o === p.id) c++; if (c >= RULES.boatMax) return 'Maks tre invasjonsflåter om gangen';
    const x = i % W, y = i / W | 0; let t = -1, bd = 1e9;
    for (let Y = Math.max(0, y - 14); Y <= Math.min(H - 1, y + 14); Y++) for (let X = Math.max(0, x - 14); X <= Math.min(W - 1, x + 14); X++) { const j = Y * W + X, d = (X - x) ** 2 + (Y - y) ** 2; if (d < bd && coastal(j) && this.owner[j] !== p.id && !this.isAlly(p.id, this.owner[j])) { bd = d; t = j; } }
    if (t < 0) return 'Fant ingen kyst å lande på der'; p.seaAt = this.tick + 15;
    const path = this.sea(t, n => this.owner[n] === p.id); if (!path) return 'Fant ingen sjøvei dit';
    const troops = Math.floor(p.troops * pct); if (troops < 20) return 'For få tropper'; p.troops -= troops;
    if (this.owner[t]) this.say(this.owner[t], `${p.name} sender en invasjonsflåte mot deg`, 'bad');
    this.unit({k: 'boat', o: p.id, path, t1: this.tick + Math.ceil(path.length * (p.nb.port ? 1.1 : 1.7)) + 5, target: t, troops}); return null;
  }
  bomb(p, i, heavy) {
    const to = this.owner[i]; if (!to || to === p.id) return 'Velg et mål hos en motstander'; if (this.isAlly(p.id, to)) return 'Dere er allierte. Bryt alliansen først';
    const x = i % W, y = i / W | 0, B = RULES.bomb[heavy ? 'heavy' : 'light']; let best = null, bd = 1e9, any = false;
    for (const b of this.buildings.values()) if (b.o === p.id && b.type === 'airport' && b.ready > 0) { any = true; const d = dist(b.x, b.y, x, y); if (d <= RULES.bombRange(b.mil) && d < bd) { bd = d; best = b; } }
    if (!best) return any ? 'Målet er utenfor rekkevidde' : 'Ingen bombefly er klare';
    if (!this.pay(p, [0, 0, B.min], B.oil)) return heavy ? 'Krever 40 olje og 40 mineraler' : 'Krever 15 olje';
    best.ready--; this.bdirty = true; this.anger(p.id, to); this.say(to, `Bombefly fra ${p.name} er på vei`, 'bad');
    this.unit({k: 'bomber', o: p.id, x0: best.x, y0: best.y, x1: x, y1: y, t1: this.tick + Math.ceil(bd / 1.6) + 5, base: best.id, heavy, back: false}); return null;
  }
  explode(u) {
    const r = RULES.bomb[u.heavy ? 'heavy' : 'light'].r, hit = new Map(), R2 = r * r;
    for (let Y = Math.max(0, u.y1 - r); Y <= Math.min(H - 1, u.y1 + r); Y++) for (let X = Math.max(0, u.x1 - r); X <= Math.min(W - 1, u.x1 + r); X++) { const i = Y * W + X, o = this.owner[i], d = (X - u.x1) ** 2 + (Y - u.y1) ** 2;
      if (d <= R2 && o && !this.isAlly(u.o, o)) { hit.set(o, (hit.get(o) || 0) + 1); if (d < R2 * .7 || this.rnd() < .5) this.setOwner(i, 0); } }
    for (const [o, n] of hit) { const q = this.players[o]; q.troops *= 1 - Math.min(.35, (u.heavy ? .05 : .025) + n / Math.max(1, q.tiles + n) * 1.5); }
    for (const b of [...this.buildings.values()]) if (dist(b.x, b.y, u.x1, u.y1) <= r && !this.isAlly(u.o, b.o)) { this.say(b.o, `${BUILD[b.type].name} ødelagt av bomber`, 'bad'); this.moveB(b, 0); }
    this.ev.push({e: 'boom', x: u.x1, y: u.y1, r});
    for (const o of hit.keys()) if (!this.players[o].tiles) this.kill(this.players[o], this.players[u.o]);
  }
  stepUnits() {
    for (const u of [...this.units.values()]) {
      if (u.k === 'nuke' || (u.k === 'bomber' && !u.back)) { const nuke = u.k === 'nuke' && NUKE[u.h], f = (this.tick - u.t0) / (u.t1 - u.t0), x = u.x0 + (u.x1 - u.x0) * f, y = u.y0 + (u.y1 - u.y0) * f; let shot = false;
        for (const b of this.buildings.values()) if (b.type === 'sam' && b.cd <= this.tick && !this.isAlly(u.o, b.o) && dist(b.x, b.y, x, y) <= RULES.samR) { b.cd = this.tick + RULES.samReload; const ok = this.rnd() < (nuke ? nuke.stop : .65); this.ev.push({e: 'sam', x0: b.x, y0: b.y, x1: Math.round(x), y1: Math.round(y), ok}); if (ok) { shot = true; this.say(u.o, nuke ? `${nuke.name}n ble skutt ned` : 'Et bombefly ble skutt ned', 'bad'); this.say(b.o, `Luftvernet skjøt ned ${nuke ? 'en ' + nuke.name.toLowerCase() : 'et bombefly'}`, 'good'); break; } }
        if (shot && nuke) { this.drop(u); continue; } if (shot) { const a = this.buildings.get(u.base); if (a && a.o === u.o && a.planes) { a.planes--; this.bdirty = true; } this.drop(u); continue; } }
      if (this.tick < u.t1) continue; this.drop(u); const p = this.players[u.o];
      if (u.k === 'boat') { if (!p.alive) continue; const o = this.owner[u.target]; if (this.isAlly(p.id, o)) { p.troops += u.troops; continue; }
        const q = this.players[o], cost = o ? 3 + q.troops / q.tiles : 2; if (u.troops <= cost) continue; this.setOwner(u.target, p.id); this.captured(u.target, p.id);
        if (o && !q.tiles) this.kill(q, p); else if (o) q.troops = Math.max(0, q.troops - cost); if (this.attack(p, o, u.troops - cost, u.target, true)) p.troops += u.troops - cost; }
      else if (u.k === 'nuke') this.fallout(u);
      else if (u.k === 'bomber') { if (!u.back) { this.explode(u); const b = this.buildings.get(u.base); if (b && b.o === u.o && b.planes) this.unit({k: 'bomber', o: u.o, x0: u.x1, y0: u.y1, x1: b.x, y1: b.y, t1: this.tick + (u.t1 - u.t0), base: u.base, back: true}); }
        else { const b = this.buildings.get(u.base); if (b && b.o === u.o && b.ready < b.planes) { b.ready++; this.bdirty = true; } } }
      else { const b = this.buildings.get(u.to); if (!b) continue; const src = u.k === 'plane' ? 'air' : 'sea'; p.money += u.pay; this.got(p, src, u.pay); if (b.o !== u.o) { this.players[b.o].money += u.pay * .6; this.got(this.players[b.o], src, u.pay * .6); } this.ev.push({e: 'cash', to: u.o, x: b.x, y: b.y, n: Math.round(u.pay)}); if (b.o !== u.o) this.ev.push({e: 'cash', to: b.o, x: b.x, y: b.y, n: Math.round(u.pay * .6)}); }
    }
  }
  drop(u) { this.units.delete(u.id); this.ev.push({e: 'gone', id: u.id}); }
  stepBuildings() {
    const air = [], port = []; for (const b of this.buildings.values()) { if (b.type === 'airport' && b.civ) air.push(b); if (b.type === 'port') port.push(b); }
    for (const b of [...this.buildings.values()]) { const p = this.players[b.o];
      if (b.type === 'mine') { const d = deposits[b.dep]; if (d.sea && this.tick % 50 === b.id % 50 && !this.ownsNear(b.o, b.x, b.y, RULES.offshoreR)) { this.moveB(b, 0); continue; }
        const r = KIND[d.kind][0]; p[r] += MINE[r]; this.got(p, r === 'money' ? 'gold' : r, MINE[r]); }
      if ((b.type !== 'airport' && b.type !== 'port') || --b.cd > 0) continue;
      const isAir = b.type === 'airport'; if (isAir && !b.civ) { b.cd = 50; continue; }
      const L = (isAir ? air : port).filter(o => o !== b && this.players[o.o].alive && !this.hostile(b.o, o.o)); b.cd = isAir ? Math.round(170 / b.civ) : 190; if (!L.length) continue;
      const o = L[this.rnd() * L.length | 0], d = dist(b.x, b.y, o.x, o.y), foreign = (o.o !== b.o ? 1.5 : .8) / (1 + .22 * (p.nb[b.type] - 1)); // avtagende utbytte
      if (isAir) { const fuel = p.oil >= 3; if (fuel) { p.oil -= 3; this.got(p, 'fuel', 3); } this.unit({k: 'plane', o: b.o, x0: b.x, y0: b.y, x1: o.x, y1: o.y, t1: this.tick + Math.ceil(d / 1.3) + 10, to: o.id, pay: (30 + d * .35) * foreign * (fuel ? 1.4 : .7)}); }
      else { if (this.units.size > 260) continue; const key = b.id * 1e6 + o.id; let path = this.paths.get(key);
        if (path === undefined) { const from = b.y * W + b.x; path = this.sea(o.y * W + o.x, n => n === from); if (this.paths.size > 150) this.paths.clear(); this.paths.set(key, path); }
        if (path) this.unit({k: 'ship', o: b.o, path, t1: this.tick + Math.ceil(path.length * 1.6) + 10, to: o.id, pay: (40 + Math.min(600, path.length) * .3) * foreign}); }
    }
  }

  // ---- boter
  think(p) {
    const lv = this.level; p.think = this.tick + 14 + (this.rnd() * 22 | 0) + (2 - lv) * 14;
    for (const k of [...this.requests.keys()]) if (k % 1000 === p.id) { this.requests.delete(k); const f = k / 1000 | 0, q = this.players[f]; if (q.alive && p.allies.size < 2 && p.banned <= this.tick && q.banned <= this.tick && this.rnd() < (this.hostile(p.id, f) ? .15 : .6)) { this.requests.set(k, this.tick + 5); this.cmd(p.id, {a: 'ally', to: f}); } else this.say(f, `${p.name} avslo alliansen`); }
    for (const [id, t] of [...p.allies]) if (t - this.tick < ALLY.warn && p.decided.get(id) !== t) { p.decided.set(id, t); if (this.rnd() < .65) this.cmd(p.id, {a: 'ally', to: id}); }
    const mx = maxTroops(p), full = p.troops / mx, busy = this.attacks.some(a => a.from === p.id), B = this.borders(p.id);
    if (!busy) {
      if (B.has(0) && full > .22) this.attack(p, 0, p.troops * .4 | 0, p.spawn);
      else if (full > [.62, .5, .42][lv]) { let t = null, bs = 0; for (const [o, len] of B) if (o && !p.allies.has(o)) { const q = this.players[o], s = p.troops / (q.troops + 1) * (this.hostile(p.id, o) ? 1.5 : 1) * Math.min(1, len / 15); if (s > bs) { bs = s; t = o; } }
        if (t && bs > [1.8, 1.35, 1.1][lv]) this.attack(p, t, p.troops * .55 | 0, p.spawn);
        else if (this.rnd() < .12) { for (let k = 0; k < 30; k++) { const i = this.rnd() * N | 0; if (terrain[i] && this.owner[i] !== p.id && dist(i % W, i / W | 0, p.spawn % W, p.spawn / W | 0) < 130 && coastal(i)) { this.boat(p, i, .3); break; } } } } }
    // økonomi
    const buy = r => { if (p.money > RULES.market[r][1] * RULES.lot * 2) this.cmd(p.id, {a: 'market', r, buy: true}); };
    if (this.rnd() < .5) { const d = deposits.find(d => ![...this.buildings.values()].some(b => b.dep === d.id) && (d.sea ? this.ownsNear(p.id, d.x, d.y, RULES.offshoreR) : this.owner[d.y * W + d.x] === p.id)); if (d && !this.build(p, 'mine', -1, d.id)) return; }
    const spot = () => { for (let k = 0; k < 300; k++) { const x = (p.spawn % W) + ((this.rnd() - .5) * 90 | 0), y = (p.spawn / W | 0) + ((this.rnd() - .5) * 60 | 0); if (x >= 0 && x < W && y >= 0 && y < H && this.owner[y * W + x] === p.id && this.near(y * W + x, p.id) === 4) return y * W + x; } return -1; };
    const r = this.rnd(), want = r < .3 ? 'city' : r < .5 ? 'port' : r < .75 ? 'airport' : r < .85 ? 'fort' : r < .97 || !lv || this.tick < 3600 ? 'sam' : 'silo';
    if (p.nb[want] < (want === 'silo' ? 1 : 2 + p.tiles / 2500)) { const c = BUILD[want].cost(p.nb[want]); if (p.money >= c[0]) { if (p.metal < c[1]) buy('metal'); else if (p.min < c[2]) buy('min'); else this.build(p, want, spot()); } }
    if (lv && this.rnd() < .35) for (const b of this.buildings.values()) if (b.o === p.id && b.type === 'airport') {
      if (b.mil < lv && p.money > 1400) this.cmd(p.id, {a: 'up', b: b.id, k: 'mil'}); else if (b.civ < 2 && p.money > 1200) this.cmd(p.id, {a: 'up', b: b.id, k: 'civ'}); else if (b.planes < b.mil * 2 && p.money > 900) this.cmd(p.id, {a: 'bomber', b: b.id});
      if (b.ready && p.oil >= 15) { const T = [...this.buildings.values()].filter(t => t.o !== p.id && this.hostile(p.id, t.o) && dist(t.x, t.y, b.x, b.y) < RULES.bombRange(b.mil)); if (T.length) { const t = T[this.rnd() * T.length | 0]; this.bomb(p, t.y * W + t.x, p.min >= 90 && p.oil > 60); } } break; }
  }

  botNuke(p) {
    if (!p.nb.silo || this.rnd() > .12) return; const k = this.level > 1 && p.money > 14000 && this.rnd() < .4 ? 'hydro' : 'atom', c = NUKE[k].cost; if (p.money < c[0] * 1.6) return;
    if (p.min < c[2]) { this.cmd(p.id, {a: 'market', r: 'min', buy: true}); return; } if (p.metal < c[1]) { this.cmd(p.id, {a: 'market', r: 'metal', buy: true}); return; }
    const T = [...this.buildings.values()].filter(b => b.o !== p.id && this.hostile(p.id, b.o) && !p.allies.has(b.o) && this.players[b.o].tiles > 1500); if (T.length) { const t = T[this.rnd() * T.length | 0]; if (!this.ownsNear(p.id, t.x, t.y, NUKE[k].r)) this.launch(p, t.y * W + t.x, k); }
  }
  step() {
    if (!this.started || this.over) return; this.tick++;
    for (const p of this.players) if (p && p.alive) {
      if (!p.tiles) { this.kill(p); continue; }
      const m = maxTroops(p); p.troops = p.troops < m ? Math.min(m, p.troops + growth(p.troops, m) * (p.bot ? [.7, .9, 1.05][this.level] : 1)) : p.troops - (p.troops - m) * .01;
      const tax = income(p); p.money += tax; this.got(p, 'tax', tax);
      if (this.tick % 10 === 0) { for (const k in p.rate) { const v = p.acc[k] || 0; p.rate[k] = k === 'air' || k === 'sea' || k === 'fuel' ? p.rate[k] * .96 + v * .04 : v; } p.acc = {}; }
      if (p.bot && this.tick >= p.think) { this.think(p); if (this.level) this.botNuke(p); }
    }
    this.attacks = this.attacks.filter(a => { const keep = this.stepAttack(a); return keep; }).filter(a => this.players[a.from].alive);
    this.stepBuildings(); this.stepUnits(); if (this.tick % 10 === 0) { this.stepAllies(); this.craters = this.craters.filter(c => c.until > this.tick); }
    if (this.tick % 10 === 0) { const L = this.players.filter(p => p && p.alive).sort((a, b) => b.tiles - a.tiles);
      if (L[0] && (L.length === 1 || L[0].tiles >= LAND * RULES.winShare || this.tick >= RULES.maxTicks)) { this.over = L[0].id; this.ev.push({e: 'over', id: L[0].id}); } }
  }
}

// ---- rom: pakker et spill og sender samme meldinger enten mottakeren er lokal eller på nett
export class Room {
  constructor(opts = {}) { this.g = new Game(opts); this.opts = opts; this.clients = new Set(); this.wait = opts.wait ?? 250; this.manual = !!opts.manual; this.n = 0; this.hostId = 0; this.lastRoster = ''; }
  join(send, name, back) {
    let p = back && this.g.players[back]; if (!p) { if (this.g.started) return null; p = this.g.add(name); if (!p) return null; }
    const c = {send, id: p.id}; this.clients.add(c); if (!this.hostId) this.hostId = p.id;
    send({t: 'hello', you: p.id, started: this.g.started, tick: this.g.tick, players: this.roster(), host: this.hostId, manual: this.manual, code: this.opts.code || null});
    send(this.full()); send({t: 'b', list: [...this.g.buildings.values()]});
    if (this.g.craters.length) send({t: 'dust', list: this.g.craters});
    for (const u of this.g.units.values()) { const {path, troops, ...r} = u; if (path) r.path = path.filter((_, k) => k % 4 === 0 || k === path.length - 1); send({t: 'ev', list: [{e: 'unit', u: r}]}); }
    this.cast({t: 'players', list: this.roster(), host: this.hostId}); return c;
  }
  leave(c) { this.clients.delete(c); if (!this.g.started && c.id) { const p = this.g.players[c.id]; if (p.spawn >= 0) for (let i = 0; i < N; i++) if (this.g.owner[i] === p.id) this.g.setOwner(i, 0); p.alive = false; } if (c.id === this.hostId) { const n = [...this.clients][0]; this.hostId = n ? n.id : 0; this.cast({t: 'players', list: this.roster(), host: this.hostId}); } }
  roster() { return this.g.players.slice(1).map(p => ({id: p.id, name: p.name, bot: p.bot, alive: p.alive})); }
  full() { const o = this.g.owner, r = []; let c = o[0], s = 0; for (let i = 1; i <= N; i++) if (i === N || o[i] !== c) { r.push((i - s) * 256 + c); s = i; c = o[i]; } const u = new Uint32Array(r.length + 1); u[0] = 1; u.set(r, 1); return u; }
  cast(m) { for (const c of this.clients) c.send(m); }
  recv(c, m) {
    if (!m || typeof m !== 'object') return;
    if (m.a === 'start') { if (this.manual && c.id === this.hostId && !this.g.started) this.begin(); return; }
    const err = this.g.cmd(c.id, m); if (err) c.send({t: 'ev', list: [{e: 'msg', text: err, kind: 'err'}]});
  }
  begin() { this.g.start(); this.cast({t: 'start'}); }
  step() {
    const g = this.g; this.n++;
    if (!g.started && !this.manual) { if (this.n >= this.wait) this.begin(); else if (this.n % 10 === 0) this.cast({t: 'wait', s: Math.ceil((this.wait - this.n) / TPS)}); }
    g.step();
    if (g.dirty.size) { const u = new Uint32Array(g.dirty.size + 1); u[0] = 2; let k = 1; for (const i of g.dirty) u[k++] = i * 256 + g.owner[i]; g.dirty.clear(); this.cast(u); }
    if (g.bdirty) { g.bdirty = false; this.cast({t: 'b', list: [...g.buildings.values()]}); }
    if (g.ev.length) { const L = g.ev; g.ev = []; for (const c of this.clients) { const l = L.filter(e => !e.to || e.to === c.id); if (l.length) c.send({t: 'ev', list: l}); } }
    if (this.n % 5 === 0) { const s = g.players.slice(1).map(p => [p.id, p.tiles, Math.round(p.troops), p.traitor > g.tick ? 1 : 0]);
      for (const c of this.clients) { const p = g.players[c.id]; c.send({t: 's', tick: g.tick, s, me: {money: Math.floor(p.money), oil: Math.floor(p.oil), metal: Math.floor(p.metal), min: Math.floor(p.min), troops: Math.round(p.troops), max: Math.round(maxTroops(p)), grow: growth(p.troops, maxTroops(p)) * TPS, rate: p.rate, banned: p.banned, traitor: p.traitor, renew: [...p.renew], nb: p.nb, allies: [...p.allies], alive: p.alive,
        att: g.attacks.filter(a => a.from === p.id || a.to === p.id).map(a => [a.from, a.to, Math.round(a.troops)])}}); } }
  }
}
