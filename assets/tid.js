/* PowCheck: perioden kartet viser. Felles for Alpe- og Norge-siden.
   Dataene er i 12-timersblokker fra kl. 07 og 19 norsk vintertid. Et vindu er {a, b, fra, til}: blokk a til b regnet fra kjøringen, og
   tidspunktene i ms. En dag er døgnet som slutter kl. 19 den dagen: snøen fra kvelden og natten før og gjennom dagen. Da er helgen
   (fredag kl. 19 til søndag kl. 19) nøyaktig lørdag pluss søndag.
   Tid.vindu  – vinduet for to blokker
   Tid.navn   – «neste 2 døgn», «lørdag 2. januar», «helgen 2.–3. januar», «2.–5. januar»
   Tid.kort   – overskriften på kolonnen i tabellene
   Tid.fraTil – «fra fre. 1. kl. 19 til lør. 2. kl. 19»
   Tid.slider – linjen under kartet. Til vanlig er den bare avspillingen. Med «Velg intervall» får den to ender å dra i, og dagene under */
const Tid = (() => {
  const H12 = 12 * 3600e3, DF = {};
  const f = (loc, o, t) => { const k = loc + JSON.stringify(o); return (DF[k] ||= new Intl.DateTimeFormat(loc, {timeZone: 'Europe/Oslo', ...o})).format(new Date(t)); };
  const loc = en => en ? 'en-GB' : 'nb-NO', dato = t => f('sv-SE', {year: 'numeric', month: '2-digit', day: '2-digit'}, t);
  const kveld = t => new Date(t).getUTCHours() === 18, ukedag = t => new Date(dato(t) + 'T12:00:00Z').getUTCDay(); // 0 er søndag
  const stor = s => s[0].toUpperCase() + s.slice(1), uke = (t, en, form) => f(loc(en), {weekday: form}, t).replace('.', ''), dag = (t, en) => f('en-GB', {day: 'numeric'}, t) + (en ? '' : '.'), mnd = (t, en) => f(loc(en), {month: 'long'}, t);
  const vindu = (t0, a, b) => ({a, b, fra: t0 + a * H12, til: t0 + b * H12});
  const punkt = (t, en) => en ? `${uke(t, en, 'short')} ${dag(t, en)}, ${f('en-GB', {hour: '2-digit', minute: '2-digit'}, t)}` : `${uke(t, en, 'short')}. ${dag(t, en)} kl. ${f('en-GB', {hour: '2-digit', hourCycle: 'h23'}, t).slice(0, 2)}`;
  // «36 timer», «2 døgn», «2,5 døgn»
  const lengde = (n, en) => { const d = n / 2; return n < 2 || n === 3 ? `${n * 12} ${en ? 'hours' : 'timer'}` : n === 2 ? (en ? '1 day' : '1 døgn') : `${en ? d : String(d).replace('.', ',')} ${en ? 'days' : 'døgn'}`; };
  const type = w => !(kveld(w.fra) && kveld(w.til)) ? '' : w.b - w.a === 2 ? 'dag' : w.b - w.a === 4 && ukedag(w.til) === 0 ? 'helg' : 'dager';
  // datoer: bare datoene når intervallet begynner eller slutter kl. 07, til overskriften. Klokkeslettene står ved slideren.
  function navn(w, en, datoer) {
    if (w.a === 0) return w.b === 2 ? (en ? 'next 24 hours' : 'neste døgn') : `${en ? 'next' : 'neste'} ${lengde(w.b, en)}`;
    const t = type(w), idag = dato(w.til) === dato(Date.now());
    if (t === 'dag') return `${idag ? (en ? 'today, ' : 'i dag, ') : ''}${uke(w.til, en, en && datoer ? 'short' : 'long')} ${dag(w.til, en)} ${mnd(w.til, en)}`;
    if (datoer && w.b - w.a === 1 && kveld(w.fra)) return `${en ? 'night to' : 'natt til'} ${dag(w.til, en)} ${mnd(w.til, en)}`;
    if (datoer && dato(w.fra) === dato(w.til)) return `${dag(w.til, en)} ${mnd(w.til, en)}`;
    if (t || datoer) { const f1 = w.fra + (kveld(w.fra) ? H12 : 0), m = x => datoer && t === 'helg' ? f(loc(en), {month: 'short'}, x) : mnd(x, en), m1 = m(f1), m2 = m(w.til); return `${t === 'helg' ? (en ? 'weekend ' : 'helgen ') : ''}${dag(f1, en)}${m1 === m2 ? '' : ' ' + m1}–${dag(w.til, en)} ${m2}`; }
    return `${punkt(w.fra, en)} – ${punkt(w.til, en)}`; }
  const kort = (w, en) => { const t = w.a ? type(w) : ''; return t === 'dag' ? `${stor(uke(w.til, en, 'short'))}${en ? ' ' : '. '}${dag(w.til, en)}` : t === 'helg' ? (en ? 'Weekend' : 'Helgen') : w.a === 0 ? stor(lengde(w.b, en)) : en ? 'Selected' : 'Valgt'; };
  const fraTil = (w, en) => en ? `from ${punkt(w.fra, en)} to ${punkt(w.til, en)}` : `fra ${punkt(w.fra, en)} til ${punkt(w.til, en)}`;

  /* o: {velg: (a, b, ferdig) →, spol: (blokk) →}. velg kalles mens man drar (ferdig er false) og når man slipper.
     Gir {sett(s), spill(x)} der s er {t0, n (antall blokker), a, b, en, intervall (true når endene kan dras), stopp (blokkene det er tall for, eller null
     for alle)}, og x er hvor avspillingen er, regnet i blokker fra a. Uten intervall viser linjen bare perioden fra a til b. */
  function slider(boks, o) {
    const mk = (cls, tag = 'div') => { const e = document.createElement(tag); e.className = cls; return e; };
    const txt = mk('tlt'), felt = mk('tlw'), v = mk('tlv'), ha = mk('tlk tla'), hb = mk('tlk tlb'), pil = mk('tlp'), dager = mk('tld');
    felt.append(v, ha, hb, pil); dager.setAttribute('aria-hidden', 'true'); boks.replaceChildren(txt, felt, dager);
    for (const e of [ha, hb, pil]) { e.tabIndex = 0; e.setAttribute('role', 'slider'); }
    let s = null, drag = null, bygd = '', x0 = null;
    const lo = () => s.intervall ? 0 : s.a, hi = () => s.intervall ? s.n : s.b, pos = i => (i - lo()) / (hi() - lo()) * 100;
    const alle = () => [...Array(s.n + 1).keys()].filter(i => !i || !s.stopp || s.stopp.includes(i)), naermest = (x, l) => l.reduce((m, i) => m == null || Math.abs(i - x) < Math.abs(m - x) ? i : m, null);
    const blokk = e => { const r = felt.getBoundingClientRect(); return lo() + (e.clientX - r.left) / r.width * (hi() - lo()); }, spol = x => o.spol?.(Math.max(0, Math.min(s.b - s.a, x - s.a)));
    const til = (a, b, ferdig) => { if (a == null || b == null || b <= a) return; const ny = a !== s.a || b !== s.b; if (ny) { s.a = a; s.b = b; tegn(); } if (ny || ferdig) o.velg(a, b, !!ferdig); };
    const settA = (x, f) => til(naermest(x, alle().filter(i => i < s.b)), s.b, f), settB = (x, f) => til(s.a, naermest(x, alle().filter(i => i > s.a)), f);
    // Flytt hele perioden med samme lengde. Finnes det ikke tall for nøyaktig samme lengde, velges den nærmeste.
    function flytt(a0, n, d) { const l = alle(), a = naermest(Math.max(0, Math.min(s.n - n, a0 + d)), l.filter(i => l.some(j => j > i))); til(a, naermest(a + n, l.filter(i => i > a)), false); }

    function bygg() { // dagene under linjen, bare når de er endret
      const k = [s.t0, s.n, s.en].join('|'); if (k === bygd) return; bygd = k; const c = []; let a = 0;
      for (let b = 1; b <= s.n; b++) { const t = s.t0 + b * H12; if (!kveld(t)) continue; const e = mk('tldag'); e.style.left = a / s.n * 100 + '%'; e.style.width = (b - a) / s.n * 100 + '%'; e.dataset.a = a; e.dataset.b = b; if ([0, 6].includes(ukedag(t))) e.classList.add('helg');
        if (b - a === 2) { const u = uke(t, s.en, 'short'), x = mk('lang', 'span'), y = mk('kortt', 'span'); x.textContent = `${u} ${f('en-GB', {day: 'numeric'}, t)}`; y.textContent = u.slice(0, 2); e.append(x, y); }
        c.push(e); a = b; }
      dager.replaceChildren(...c); }
    function tegn() { const en = s.en, w = vindu(s.t0, s.a, s.b), P = {a: pos(s.a) + '%', b: pos(s.b) + '%'}, paa = !!s.intervall, spiller = x0 != null;
      boks.classList.toggle('intervall', paa); v.style.left = ha.style.left = P.a; hb.style.left = P.b; v.style.width = pos(s.b) - pos(s.a) + '%'; ha.hidden = hb.hidden = !paa; txt.hidden = dager.hidden = !paa;
      for (const e of dager.children) e.classList.toggle('paa', +e.dataset.a >= s.a && +e.dataset.b <= s.b);
      pil.hidden = !spiller && (paa || !o.spol); pil.style.left = pos(s.a + (x0 || 0)) + '%';
      const t = `${s.a ? punkt(w.fra, en) : en ? 'Now' : 'Nå'} – ${punkt(w.til, en)}`; if (txt.textContent !== t) txt.textContent = t;
      const l = alle(), aria = (e, navn, min, max, now, t) => { e.setAttribute('aria-label', navn); e.setAttribute('aria-valuemin', min); e.setAttribute('aria-valuemax', max); e.setAttribute('aria-valuenow', now); e.setAttribute('aria-valuetext', t); };
      boks.setAttribute('role', 'group'); boks.setAttribute('aria-label', paa ? (en ? 'Interval on the map' : 'Intervallet på kartet') : en ? 'Playback' : 'Avspilling');
      aria(ha, en ? 'Start of the interval' : 'Intervallet begynner', 0, s.b, s.a, s.a ? punkt(w.fra, en) : en ? 'now' : 'nå'); aria(hb, en ? 'End of the interval' : 'Intervallet slutter', s.a, l[l.length - 1], s.b, punkt(w.til, en));
      aria(pil, en ? 'Time' : 'Tidspunkt', 0, s.b - s.a, +(x0 || 0).toFixed(2), punkt(s.t0 + (s.a + Math.ceil(x0 || 0)) * H12, en)); }

    // Dra i en ende, i hele intervallet eller i avspillingen. Et trykk på linjen flytter den nærmeste enden dit.
    felt.addEventListener('pointerdown', e => { if (!s || e.button) return; const x = blokk(e), inne = x > s.a && x < s.b, k = !s.intervall ? 'p' : e.target === ha ? 'a' : e.target === hb ? 'b' : x0 != null && (inne || e.target === pil) ? 'p' : inne ? 'v' : x < s.a ? 'a' : 'b';
      if (k === 'p' && !o.spol) return; drag = {k, x0: e.clientX, x, a: s.a, n: s.b - s.a, rort: false, id: e.pointerId, d: k === 'a' ? s.a - x : k === 'b' ? s.b - x : 0}; try { felt.setPointerCapture(e.pointerId); } catch (_) {} boks.classList.add('drar'); if (k === 'p') spol(x); });
    felt.addEventListener('pointermove', e => { if (!drag || e.pointerId !== drag.id) return; if (!drag.rort && Math.abs(e.clientX - drag.x0) < 4) return; drag.rort = true; const x = blokk(e);
      if (drag.k === 'p') spol(x); else if (drag.k === 'v') flytt(drag.a, drag.n, x - drag.x); else (drag.k === 'a' ? settA : settB)(x + (Math.abs(drag.d) < 3 ? drag.d : 0)); });
    const slutt = e => { if (!drag || e.pointerId !== drag.id) return; const g = drag; drag = null; boks.classList.remove('drar'); if (g.k === 'p') return;
      if (g.rort || e.type === 'pointercancel') { til(s.a, s.b, true); return; }
      if (e.target !== ha && e.target !== hb) { const x = g.x; if (g.k === 'v') (s.a === 0 || x - s.a > s.b - x ? settB : settA)(x, true); else (g.k === 'a' ? settA : settB)(x, true); } };
    felt.addEventListener('pointerup', slutt); felt.addEventListener('pointercancel', slutt);
    let ned = null; // pointerup i stedet for click: nettleseren sløyfer av og til klikket rett etter at man har dratt
    dager.addEventListener('pointerdown', e => { ned = e.button ? null : [e.pointerId, e.clientX, e.clientY]; });
    dager.addEventListener('pointerup', e => { const x = s && blokk(e), d = s && [...dager.children].find(c => x >= +c.dataset.a && x < +c.dataset.b); if (!d || !ned || ned[0] !== e.pointerId || Math.hypot(e.clientX - ned[1], e.clientY - ned[2]) > 8) return;
      let a = +d.dataset.a, b = +d.dataset.b; const l = alle(); if (!l.includes(a)) a = Math.max(...l.filter(i => i < a)); if (!l.includes(b)) b = Math.min(...l.filter(i => i > b)); if (Number.isFinite(a) && Number.isFinite(b)) til(a, b, true); });
    const tast = (e, naa, sett) => { const l = alle(), i = l.indexOf(naa), k = {ArrowLeft: i - 1, ArrowDown: i - 1, ArrowRight: i + 1, ArrowUp: i + 1, PageDown: i - 2, PageUp: i + 2, Home: 0, End: l.length - 1}[e.key]; if (k == null) return; e.preventDefault(); sett(l[Math.max(0, Math.min(l.length - 1, k))], true); };
    ha.addEventListener('keydown', e => tast(e, s.a, settA)); hb.addEventListener('keydown', e => tast(e, s.b, settB));
    pil.addEventListener('keydown', e => { const d = {ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1}[e.key]; if (!d) return; e.preventDefault(); spol(s.a + Math.round(x0 || 0) + d); });
    const smal = () => boks.classList.toggle('smal', felt.clientWidth / s.n * 2 < 46); new ResizeObserver(() => { if (s) smal(); }).observe(felt);
    return {sett(n) { const d = drag && drag.k !== 'p' ? {a: s.a, b: s.b} : {}; s = {...n, ...d}; x0 = null; bygg(); tegn(); smal(); }, spill(x) { if (s) { x0 = x; tegn(); } }}; }

  return {H12, vindu, navn, kort, fraTil, punkt, lengde, stor, slider};
})();
if (typeof module !== 'undefined') module.exports = Tid;
