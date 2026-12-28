/* PowCheck: søylene i stedskortet, felles for Alpe- og Norge-siden.
   Søylene viser alltid perioden som er valgt over kartet, fra samme kilde som tallet i kortet, og summen av bitene er alltid det tallet.
   En bit er {a, b, v}: snø (cm) fra blokk a til blokk b, der blokk 0 begynner der perioden begynner og hver blokk er 12 timer.
   v er null når kilden ikke har tall. De fleste bitene er én blokk. Noen kilder oppgir bare summen for et lengre tidsrom, og da
   er biten like bred som tidsrommet, og høyden er snittet per 12 timer.
   Soyler.kum    – biter fra samlet snø etter gitte tidspunkter
   Soyler.median – biter som til sammen gir medianen av modellenes summer (ikke summen av medianene, som er et annet tall)
   Soyler.dekket – hvor mange blokker som har tall
   Soyler.hver12 – samlet snø etter hver blokk, til avspillingen
   Soyler.tegn   – diagrammet som element */
const Soyler = (() => {
  const H12 = 12 * 3600e3, NS = 'http://www.w3.org/2000/svg';
  const DROP = 'M0,-6.5C2.6,-2.8 3.8,-1.1 3.8,1.1A3.8,3.8 0 1 1 -3.8,1.1C-3.8,-1.1 -2.6,-2.8 0,-6.5Z';
  const med = xs => { const a = [...xs].sort((x, y) => x - y), n = a.length; return n % 2 ? a[(n - 1) / 2] : (a[n / 2 - 1] + a[n / 2]) / 2; };
  const mk = (tag, at, txt) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); if (txt != null) e.textContent = txt; return e; };

  /* slutt: blokkene tidspunktene ligger etter, f.eks. [1, 2, 4] for 12, 24 og 48 timer. sum: samlet snø da. n: blokker i perioden */
  function kum(slutt, sum, n) {
    const out = []; let a = 0, s = 0;
    slutt.forEach((b, i) => { if (b > n || sum[i] == null) return; out.push({a, b, v: sum[i] - s}); a = b; s = sum[i]; });
    if (a < n) out.push({a, b: n, v: null}); return out;
  }
  const lopende = b => { let s = 0; return b.map(v => (s += +v)); };
  /* rader: én liste per modell med minst n blokker, alle med tall */
  function median(rader, n) { const k = rader.map(b => lopende(b.slice(0, n))); return kum([...Array(n)].map((_, i) => i + 1), [...Array(n)].map((_, i) => med(k.map(r => r[i]))), n); }
  const dekket = bits => bits.reduce((s, x) => s + (x.v == null ? 0 : x.b - x.a), 0);
  const total = bits => bits.reduce((s, x) => s + (x.v || 0), 0);
  function hver12(bits, n) { const out = [0]; let s = 0;
    for (const x of bits) for (let i = x.a; i < x.b; i++) { s += (x.v || 0) / (x.b - x.a); out.push(s); } while (out.length <= n) out.push(s); return out; }

  /* o: {bits, n (blokker i perioden), t0 (ms, der perioden begynner), en, farge (cm → css), cm (tallformat), topp (linjen over), regn ((t0, t1, v) → {lvl, txt} eller null),
         ekstra (bit → tekst til verktøytipset)}. Gir null når det ikke er noe å dele opp: under to blokker eller ikke snø. */
  function tegn(o) {
    const {bits, n, t0} = o; if (n < 2 || !(total(bits) >= 0.5)) return null;
    const loc = o.en ? 'en-GB' : 'nb-NO', fmt = x => { const f = new Intl.DateTimeFormat(loc, {timeZone: 'Europe/Oslo', ...x}); return t => f.format(new Date(t)).replace('.', '').replace(',', ''); };
    const uke = fmt({weekday: 'short'}), ukeDag = t => `${uke(t)} ${dag(t)}`, dag = fmt({day: 'numeric'}), time = t => +new Intl.DateTimeFormat('en-GB', {timeZone: 'Europe/Oslo', hour: '2-digit', hourCycle: 'h23'}).format(new Date(t));
    const naar = t => `${ukeDag(t)} ${o.en ? '' : 'kl. '}${String(time(t)).padStart(2, '0')}`;
    const W = 280, H = 72, top = 22, bh = H - top - 14, bw = Math.min(W / n, 44), per = x => (x.v || 0) / (x.b - x.a), max = Math.max(5, ...bits.map(per));
    const svg = mk('svg', {viewBox: `0 0 ${W} ${H}`, class: 'pbars', role: 'img', 'aria-label': o.topp}), peak = bits.reduce((m, x) => (x.v != null && (!m || per(x) > per(m)) ? x : m), null);
    for (const x of bits) {
      const s = t0 + x.a * H12, e = t0 + x.b * H12, v = per(x), x0 = x.a * bw, w = (x.b - x.a) * bw, g = mk('g', {});
      if (x.v == null) { g.append(mk('rect', {x: (x0 + 1.2).toFixed(1), y: top + bh - 2, width: Math.max(1, w - 2.4).toFixed(1), height: 2, fill: 'currentColor', 'fill-opacity': .22}), mk('title', {}, `${naar(s)}–${naar(e)}: ${o.en ? 'no data' : 'ingen data'}`)); svg.append(g); continue; }
      const h = Math.max(v >= 0.5 ? 2 : 0, v / max * bh), y = top + bh - h, r = o.regn?.(s, e, x.v);
      g.append(mk('rect', {x: (x0 + Math.min(1.2, bw * .1)).toFixed(1), y: y.toFixed(1), width: (w - Math.min(2.4, bw * .2)).toFixed(1), height: h.toFixed(1), rx: 1.5, fill: v >= 0.5 ? o.farge(v) : 'none'}));
      // usynlig flate over hele høyden, så verktøytipset også finnes for lave søyler
      g.append(mk('rect', {x: x0.toFixed(1), y: 0, width: w.toFixed(1), height: H, fill: 'transparent'}));
      if (r?.lvl) g.append(mk('path', {d: DROP, class: 'bdrop l' + r.lvl, transform: `translate(${(x0 + w / 2).toFixed(1)},${(y - 5).toFixed(1)}) scale(${bw < 14 ? .62 : .8})`}));
      g.append(mk('title', {}, `${naar(s)}–${naar(e)}: ${o.cm(x.v)} cm${o.ekstra?.(x) || ''}${r?.lvl ? ' · ' + r.txt : ''}`));
      if (x.v >= 0.5 && (x === peak || n <= 6 || (x.b - x.a > 1 && x.v >= 1))) g.append(mk('text', {x: (x0 + w / 2).toFixed(1), y: Math.max(9, y - (r?.lvl ? 13 : 3)).toFixed(1), 'text-anchor': 'middle', class: 'bpeak'}, o.cm(x.v)));
      svg.append(g);
    }
    // Under søylene: hver blokk ved korte perioder, ellers dagen under dagblokken (07–19), annenhver dag med dato når perioden er lang
    let d = 0;
    for (let i = 0; i < n; i++) { const t = t0 + i * H12, h = time(t), dagtid = h >= 5 && h <= 9; let txt = '';
      if (n <= 6) txt = dagtid ? uke(t + H12 / 2) : (o.en ? 'night' : 'natt');
      else if (dagtid) { txt = n > 14 ? (d % 2 ? '' : ukeDag(t + H12 / 2)) : uke(t + H12 / 2); d++; }
      if (txt) svg.append(mk('text', {x: ((i + .5) * bw).toFixed(1), y: H - 2, 'text-anchor': 'middle', class: 'bday'}, txt)); }
    const el = document.createElement('div'), cap = document.createElement('div'); el.className = 'pchart'; cap.className = 'pcap'; cap.textContent = o.topp; el.append(cap, svg); return el;
  }
  /* Linjen over søylene. per: «neste 10 døgn», bits og n som over. kilde og cm (summen) tas bare med når søylene viser noe annet enn tallet i kortet. */
  function topp({per, kilde, bits, n, cm, en}) {
    const d = dekket(bits), bred = bits.some(x => x.v != null && x.b - x.a > 1), P = per[0].toUpperCase() + per.slice(1), t = k => en ? String(k / 2) : String(k / 2).replace('.', ',');
    return [`${P}, ${en ? 'cm per 12 hours' : 'cm per 12 timer'}${bred ? (en ? ' (average in the wide bars)' : ' (snitt i de brede søylene)') : ''}`, kilde,
      cm == null ? '' : en ? `${cm} cm in total` : `til sammen ${cm} cm`, d < n ? (en ? `data for ${t(d)} of ${t(n)} days` : `tall for ${t(d)} av ${t(n)} døgn`) : ''].filter(Boolean).join(' · ');
  }
  return {kum, median, dekket, total, hver12, tegn, topp};
})();
if (typeof module !== 'undefined') module.exports = Soyler;
