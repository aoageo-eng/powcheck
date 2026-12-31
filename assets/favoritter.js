/* PowCheck: favorittstedene, felles for Alpe- og Norge-siden. De lagres bare i nettleseren (localStorage) og sendes aldri noe sted.
   Fav.har / Fav.bytt – om et sted er favoritt, og bytt
   Fav.knapp – stjernen i stedskortet
   Fav.stripe – linjen øverst med favorittene og tallet for det som er valgt over kartet */
const Fav = (() => {
  const LAGER = 'powcheck-fav', STJERNE = 'M8 1.6l1.95 4.1 4.45.6-3.25 3.1.8 4.45L8 11.7l-3.95 2.15.8-4.45L1.6 6.3l4.45-.6z';
  const liste = x => Array.isArray(x) ? [...new Set(x.filter(k => typeof k === 'string'))] : [];
  function les() { try { const s = JSON.parse(localStorage.getItem(LAGER) || 'null') || {}; return {alpene: liste(s.alpene), norge: liste(s.norge)}; } catch (e) { return {alpene: [], norge: []}; } }
  let d = les(); const lyttere = [];
  // En annen fane kan ha endret listen
  addEventListener('storage', e => { if (e.key === LAGER || e.key === null) { d = les(); lyttere.forEach(f => f()); } });
  const har = (omr, k) => d[omr].includes(k);
  function bytt(omr, k) { const paa = !har(omr, k); d[omr] = paa ? [...d[omr], k] : d[omr].filter(x => x !== k); try { localStorage.setItem(LAGER, JSON.stringify(d)); } catch (e) {} lyttere.forEach(f => f()); return paa; }
  const mk = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
  function ikon() { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); s.setAttribute('viewBox', '0 0 16 16'); s.setAttribute('class', 'fstj'); s.setAttribute('aria-hidden', 'true'); p.setAttribute('d', STJERNE); s.append(p); return s; }
  function knapp(omr, k, navn, en) { const b = mk('button', 'fbtn'), paa = har(omr, k), t = paa ? (en ? `Remove ${navn} from favourites` : `Fjern ${navn} fra favorittene`) : (en ? `Add ${navn} to favourites` : `Legg ${navn} til i favorittene`);
    b.type = 'button'; b.setAttribute('aria-pressed', String(paa)); b.setAttribute('aria-label', t); b.title = t; b.append(ikon()); b.onclick = e => { e.stopPropagation(); bytt(omr, k); }; return b; }
  /* rader: [{key, navn, v, txt}] for favorittene, valgt: stedet som er åpent, velg: (key →) */
  function stripe(boks, {rader, valgt, velg, en}) {
    boks.hidden = !rader.length; if (!rader.length) { boks.replaceChildren(); return; }
    const x = boks.scrollLeft; boks.setAttribute('role', 'group'); boks.setAttribute('aria-label', en ? 'Favourites' : 'Favoritter');
    boks.replaceChildren(ikon(), ...rader.sort((a, b) => (b.v ?? -1) - (a.v ?? -1)).map(r => { const b = mk('button', 'favk'); b.type = 'button'; b.setAttribute('aria-pressed', String(r.key === valgt)); b.append(r.navn + ' ', mk('b', '', r.txt)); b.onclick = () => velg(r.key); return b; })); boks.scrollLeft = x; }
  return {har, bytt, knapp, stripe, ikon, liste: omr => [...d[omr]], endret: f => lyttere.push(f)};
})();
