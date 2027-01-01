/* PowCheck: vind og temperatur i fjellhøyde, felles for Alpe- og Norge-siden.
   Dataene lages av tools/vaer_fetch.py (data/vaer.json og data/norge/vaer.json): én verdi per 12-timersblokk og sted.
   Vaer.wind  – den sterkeste vinden i et tidsrom og retningen den da kom fra (som i fjellværet hos Varsom)
   Vaer.arrow – vindpilen på kartet
   Vaer.note  – kort tekst om hva vinden og temperaturen betyr for snøen
   Vaer.box   – notisen som element, klar til å legges i stedskortet
   Grensene er i m/s, middelvind: løs snø begynner å flytte seg ved 4–5 (Meister, Annals of Glaciology 1989), 7–11 flytter
   mest til lesidene (Avalanche Canada), rundt 10 driver tørr nysnø langs bakken og fra 15 virvles den høyt opp (SNL). Fuktig snø
   krever mer vind, i snitt 9,9 mot 7,7 for tørr (Li og Pomeroy 1997), så den regnes ett trinn ned.
   Stolheiser går gjerne i varsom drift over 15 og stanses over 18 (Weathernews),
   og i stiv kuling (fra 14) er det vanskelig å orientere seg på snaufjellet (SNL). Snøens tyngde følger temperaturen omtrent som hos Jordan m.fl. 1999:
   lett under -5 °C, tung fra rundt -1 °C. Kaldere under snøfallet gir lettere snø øverst, mildere gir tyngre snø øverst. */
const Vaer = (() => {
  const H12 = 12 * 3600e3;
  const DIR = {no: ['nord', 'nordøst', 'øst', 'sørøst', 'sør', 'sørvest', 'vest', 'nordvest'],
    en: ['north', 'northeast', 'east', 'southeast', 'south', 'southwest', 'west', 'northwest']};
  const sec = d => Math.round((((d % 360) + 360) % 360) / 45) % 8;
  const cls = v => { const r = Math.round(v); return r < 5 ? 0 : r < 10 ? 1 : r < 15 ? 2 : 3; }; // under 5, 5–9, 10–14, 15 og mer
  const apart = (a, b) => Math.abs(((a - b + 540) % 360) - 180);
  const sum = xs => xs.reduce((s, x) => s + x, 0);

  /* Vinddataene brukes bare når de er laget høyst 36 timer fra kjøringen snøen vises for (t0 i ms). */
  const ok = (data, t0) => Math.abs(Date.parse(data?.t0) - t0) <= 36 * 3600e3;

  /* 12-timersblokkene med midtpunkt i tidsrommet [a, b). Mangler mer enn en firedel av dem, gis ingen. */
  function blocks(data, key, a, b) {
    const p = data?.places?.[key], t0 = Date.parse(data?.t0); if (!p || isNaN(t0)) return [];
    const out = [];
    p.w.forEach((w, i) => { const s = t0 + (i - data.back) * H12, m = s + H12 / 2;
      if (m > a && m < b && w != null) out.push({s, w, d: p.d[i], lo: p.lo[i], hi: p.hi[i], p: p.p[i] || 0, tp: p.tp[i], fl: p.fl?.[i] ?? null}); });
    return out.length >= 0.75 * Math.round((b - a) / H12) ? out : [];
  }
  const strongest = bs => bs.reduce((m, x) => x.w > m.w ? x : m);
  /* Skifter vinden? En annen blokk blåser nesten like sterkt, men fra en helt annen kant. */
  const turns = (bs, top) => bs.some(x => cls(x.w) >= 1 && x.w >= 0.6 * top.w && apart(x.d, top.d) > 75);

  function wind(data, key, a, b) {
    const bs = blocks(data, key, a, b); if (!bs.length) return null;
    const top = strongest(bs); return {v: top.w, d: top.d, t: top.s, c: cls(top.w), zw: data.places[key].zw};
  }

  /* ---- tekster ---- */
  const oslo = (t, o, lang) => new Intl.DateTimeFormat(lang === 'en' ? 'en-GB' : 'nb-NO', {timeZone: 'Europe/Oslo', ...o}).format(new Date(t));
  function when(t, lang) { // «fredag» for dagblokken 07–19 og «natt til lørdag» for nattblokken 19–07
    const night = !(+oslo(t, {hour: '2-digit', hour12: false}, 'no').replace(/\D/g, '') < 13);
    const day = x => oslo(x, {weekday: 'long'}, lang);
    return lang === 'en' ? day(t) + (night ? ' night' : '') : night ? 'natt til ' + day(t + H12) : day(t);
  }
  const from = (d, lang) => DIR[lang][sec(d)];
  const metres = (z, lang, gap = '') => { const n = Math.round(z / 50) * 50;
    return lang === 'en' ? `${n.toLocaleString('en-GB')} m` : `${String(n).replace(/\B(?=(\d{3})+$)/g, gap)} moh.`; };
  const deg = v => { const r = Math.round(v); return (r < 0 ? '−' : '') + Math.abs(r); };
  const period = (h, fut, lang) => lang === 'en' ? `${fut ? 'next' : 'last'} ${h <= 24 ? h + ' hours' : h / 24 + ' days'}`
    : `${fut ? 'neste' : 'siste'} ${h < 24 ? h + ' timer' : h === 24 ? 'døgn' : h / 24 + ' døgn'}`;

  // perioden er lengre enn vinden er hentet for
  const first = (h, all, fut, lang) => lang === 'en' ? `${fut ? 'first' : 'last'} ${h / 24} of ${all / 24} days` : `${fut ? 'de første' : 'de siste'} ${h / 24} av ${all / 24} døgn`;

  const TXT = {
    no: {
      fresh: { // nysnø i perioden, etter vindstyrken fra snøen kommer
        fut: [() => 'Lite vind, så nysnøen blir liggende jevnt.',
          (l) => `Vinden flytter noe av nysnøen: mer i ${l}vendte heng, mindre på ryggene.`,
          (l, u) => `Vinden flytter mye av nysnøen fra rygger og ${u}vendte sider over i ${l}vendte heng.`,
          (l, u) => `Så sterk vind pakker nysnøen hard og flytter den fra rygger og ${u}vendte sider over i ${l}vendte heng.`],
        past: [() => 'Det har vært lite vind, så nysnøen ligger trolig jevnt.',
          (l) => `Vinden har trolig flyttet noe av nysnøen: mer i ${l}vendte heng, mindre på ryggene.`,
          (l, u) => `Vinden har trolig flyttet mye av nysnøen fra rygger og ${u}vendte sider over i ${l}vendte heng.`,
          (l, u) => `Vinden har vært så sterk at nysnøen trolig er pakket hard og flyttet fra rygger og ${u}vendte sider over i ${l}vendte heng.`],
        eases: {fut: 'Vinden løyer før snøen kommer, så nysnøen blir liggende jevnt.', past: 'Vinden løyet før snøen kom, så nysnøen ligger trolig jevnt.'},
        turn: {fut: (l, c) => `Vinden flytter ${c > 1 ? 'mye' : 'noe'} av nysnøen, men skifter retning, så den kan samle seg i flere himmelretninger, mest i ${l}vendte heng.`,
          past: (l, c) => `Vinden har trolig flyttet ${c > 1 ? 'mye' : 'noe'} av nysnøen, men skiftet retning, så den kan ligge i flere himmelretninger, mest i ${l}vendte heng.`}},
      old: { // lite ny snø, men løs snø fra de siste dagene
        fut: [() => 'Det ventes lite ny snø. Med lite vind blir snøen fra de siste dagene liggende.',
          (l) => `Det ventes lite ny snø, men vinden kan flytte noe av snøen fra de siste dagene over i ${l}vendte heng.`,
          (l) => `Det ventes lite ny snø, men vinden kan flytte mye av snøen fra de siste dagene over i ${l}vendte heng.`],
        past: [() => 'Det har kommet lite ny snø, og det har vært lite vind.',
          (l) => `Det har kommet lite ny snø, men vinden har trolig flyttet noe løs snø over i ${l}vendte heng.`,
          (l) => `Det har kommet lite ny snø, men vinden har trolig flyttet mye løs snø over i ${l}vendte heng.`]},
      none: {fut: ['Det ventes lite ny snø og lite vind', 'Det ventes lite ny snø, og vinden har lite løs snø å flytte på.'],
        past: ['Det har kommet lite ny snø, og det har vært lite vind.', 'Det har kommet lite ny snø, og vinden har hatt lite løs snø å flytte på.'], same: ', så føret endrer seg lite.'},
      still: {fut: {wet: 'Plussgrader gjør nysnøen våt og tung, så vinden flytter lite av den.', damp: 'Rundt null grader gjør nysnøen fuktig og tung, så vinden flytter lite av den.', any: 'Når det blåser mest, er det så mildt at snøen er fuktig og flytter seg lite.', rain: 'Det er så mildt at noe av nedbøren kan komme som regn. Da blir snøen våt og tung, og vinden flytter lite av den.'},
        past: {wet: 'Snøen falt i plussgrader og er trolig våt og tung, så vinden har flyttet lite av den.', damp: 'Snøen falt rundt null grader og er trolig fuktig og tung, så vinden har flyttet lite av den.', any: 'Da det blåste mest, var det så mildt at snøen trolig var fuktig og flyttet seg lite.', rain: 'Noe av nedbøren kom trolig som regn, så snøen er trolig våt og tung, og vinden har flyttet lite av den.'}},
      storm: {lifts: 'Heiser kan stenge.', tour: 'Det blir vanskelig å ferdes på snaufjellet.'},
      slab: 'Se opp for fokksnøskred i lesidene, og sjekk skredvarselet.',
      rain: {fut: s => s ? 'Det er så mildt at noe av nedbøren kan komme som regn, og da blir snøen våt og tung.' : 'Nedbøren kan komme som regn i skiterrenget og gjøre snøen våt.',
        past: () => 'Noe av nedbøren kom trolig som regn, så snøen er trolig blitt våt'},
      thaw: {fut: s => (s ? 'Etterpå blir det mildt, og snøen blir våt' : 'Mildværet gjør snøen våt'), past: () => 'Det har vært mildt, så snøen er trolig blitt våt',
        crust: {fut: ' før den fryser til skare', past: ' og har frosset til skare'}},
      refreeze: {fut: 'Den fryser til skare når kulden kommer tilbake.', past: 'Den har trolig frosset til skare.'},
      trend: {up: 'Det blir mildere mens det snør, så tyngre snø legger seg oppå lettere og gjør nysnøen mindre stabil.',
        down: 'Det blir kaldere mens det snør, så den letteste snøen havner øverst.'},
      snow: {fut: {wet: 'Plussgrader gjør snøen våt og tung.', damp: 'Rundt null grader gjør snøen fuktig og tung.', mid: 'Temperaturen gir middels tung snø.', dry: 'Det er kaldt nok til lett og tørr snø.', packed: 'Det er kaldt, men vinden pakker snøen tettere.'},
        past: {wet: 'Snøen falt i plussgrader og er trolig våt og tung.', damp: 'Snøen falt rundt null grader og er trolig fuktig og tung.', mid: 'Snøen er trolig middels tung.', dry: 'Snøen falt i kulde og er trolig lett og tørr.', packed: 'Snøen falt i kulde, men vinden har trolig pakket den tettere.'}},
      cold: {fut: 'Kulden holder snøen tørr.', past: 'Kulden har holdt snøen tørr.'},
      title: 'Vind og temperatur', wind: (c, d, v) => `${c ? 'Vind' : 'Svak vind'} fra ${d}, opptil ${v} m/s`, at: 'rundt', on: 'på', to: 'til', most: 'mest'},
    en: {
      fresh: {
        fut: [() => 'Little wind, so the new snow will lie evenly.',
          (l) => `The wind moves some of the new snow: more on ${l}-facing slopes, less on the ridges.`,
          (l, u) => `The wind moves much of the new snow from ridges and ${u}-facing sides onto ${l}-facing slopes.`,
          (l, u) => `Wind this strong packs the new snow hard and moves it from ridges and ${u}-facing sides onto ${l}-facing slopes.`],
        past: [() => 'There has been little wind, so the new snow probably lies evenly.',
          (l) => `The wind has probably moved some of the new snow: more on ${l}-facing slopes, less on the ridges.`,
          (l, u) => `The wind has probably moved much of the new snow from ridges and ${u}-facing sides onto ${l}-facing slopes.`,
          (l, u) => `The wind has been so strong that the new snow is probably packed hard and moved from ridges and ${u}-facing sides onto ${l}-facing slopes.`],
        eases: {fut: 'The wind eases before the snow arrives, so the new snow will lie evenly.', past: 'The wind eased before the snow came, so the new snow probably lies evenly.'},
        turn: {fut: (l, c) => `The wind moves ${c > 1 ? 'much' : 'some'} of the new snow but changes direction, so it can collect on several aspects, mostly on ${l}-facing slopes.`,
          past: (l, c) => `The wind has probably moved ${c > 1 ? 'much' : 'some'} of the new snow but changed direction, so it may lie on several aspects, mostly on ${l}-facing slopes.`}},
      old: {
        fut: [() => 'Little new snow expected. With little wind, the snow from the last few days stays where it is.',
          (l) => `Little new snow expected, but the wind can move some of the snow from the last few days onto ${l}-facing slopes.`,
          (l) => `Little new snow expected, but the wind can move much of the snow from the last few days onto ${l}-facing slopes.`],
        past: [() => 'Little new snow has fallen, and there has been little wind.',
          (l) => `Little new snow has fallen, but the wind has probably moved some loose snow onto ${l}-facing slopes.`,
          (l) => `Little new snow has fallen, but the wind has probably moved a lot of loose snow onto ${l}-facing slopes.`]},
      none: {fut: ['Little new snow and little wind expected', 'Little new snow expected, and the wind has little loose snow to move.'],
        past: ['Little new snow has fallen, and there has been little wind.', 'Little new snow has fallen, and the wind has had little loose snow to move.'], same: ', so conditions change little.'},
      still: {fut: {wet: 'Above zero, so the new snow will be wet and heavy, and the wind moves little of it.', damp: 'Around zero, so the new snow will be damp and heavy, and the wind moves little of it.', any: 'When the wind is strongest, it is so mild that the snow is damp and moves little.', rain: 'It is mild enough for some of the precipitation to fall as rain. That makes the snow wet and heavy, and the wind moves little of it.'},
        past: {wet: 'The snow fell above zero and is probably wet and heavy, so the wind has moved little of it.', damp: 'The snow fell around zero and is probably damp and heavy, so the wind has moved little of it.', any: 'When the wind was strongest, it was so mild that the snow was probably damp and moved little.', rain: 'Some of the precipitation probably fell as rain, so the snow is probably wet and heavy, and the wind has moved little of it.'}},
      storm: {lifts: 'Lifts may close.', tour: 'Travel above the tree line will be difficult.'},
      slab: 'Watch for wind-slab avalanches on the lee slopes, and check the avalanche forecast.',
      rain: {fut: s => s ? 'It is mild enough for some of the precipitation to fall as rain, which makes the snow wet and heavy.' : 'The precipitation may fall as rain in the ski terrain and make the snow wet.',
        past: () => 'Some of the precipitation probably fell as rain, so the snow has probably become wet'},
      thaw: {fut: s => (s ? 'It turns mild afterwards, and the snow gets wet' : 'Mild weather makes the snow wet'), past: () => 'It has been mild, so the snow has probably become wet',
        crust: {fut: ' before it freezes to a crust', past: ' and frozen to a crust'}},
      refreeze: {fut: 'It freezes to a crust when the cold returns.', past: 'It has probably frozen to a crust.'},
      trend: {up: 'It turns milder while it snows, so heavier snow lands on top of lighter snow and makes the new snow less stable.',
        down: 'It turns colder while it snows, so the lightest snow ends up on top.'},
      snow: {fut: {wet: 'Above zero, so the snow will be wet and heavy.', damp: 'Around zero, so the snow will be damp and heavy.', mid: 'The temperature gives medium-weight snow.', dry: 'It is cold enough for light, dry snow.', packed: 'It is cold, but the wind packs the snow more densely.'},
        past: {wet: 'The snow fell above zero and is probably wet and heavy.', damp: 'The snow fell around zero and is probably damp and heavy.', mid: 'The snow is probably medium-weight.', dry: 'The snow fell in the cold and is probably light and dry.', packed: 'The snow fell in the cold, but the wind has probably packed it more densely.'}},
      cold: {fut: 'The cold keeps the snow dry.', past: 'The cold has kept the snow dry.'},
      title: 'Wind and temperature', wind: (c, d, v) => `${c ? 'Wind' : 'Light wind'} from the ${d}, up to ${v} m/s`, at: 'at about', on: 'at', to: 'to', most: 'strongest'}};

  const MAXH = 168, FRESH = 3, LOOSE = 5; // notisen følger perioden som er valgt, høyst 7 døgn (så langt vinden er hentet); cm som regnes som nysnø, og som løs snø fra før
  /* o: {data, key, t0 (ms), h (timer), fut, snow (cm per 12-timersblokk i perioden, eldste først), total (cm, som vist på siden),
         before (cm per 12-timersblokk de to døgnene før perioden, eldste først), rain (false: siden viser regnfaren selv), tour (toppturområde uten heiser), gap (tusenskille), lang,
         per (teksten for perioden når siden viser én dag, ellers regnes den ut)} */
  function note(o) {
    const h = Math.min(o.h, MAXH), lang = o.lang === 'en' ? 'en' : 'no', T = TXT[lang], tense = o.fut ? 'fut' : 'past';
    const a = o.fut ? o.t0 : o.t0 - h * 3600e3, bs = blocks(o.data, o.key, a, a + h * 3600e3); if (!bs.length) return null;
    const P = o.data.places[o.key], cm = bs.map(b => +(o.snow?.[Math.round((b.s - a) / H12)] ?? 0) || 0), mean = b => b.tp ?? (b.lo + b.hi) / 2;
    const total = o.total != null && h === o.h ? +o.total : sum(cm), fresh = total >= FRESH;
    // løs snø fra før: det som kom de to døgnene før perioden, etter siste gang det var plussgrader
    const pre = blocks(o.data, o.key, a - 4 * H12, a), mild = pre.reduce((t, b) => Math.round(b.hi) >= 1 ? b.s : t, -Infinity);
    const loose = sum((o.before || []).map((v, i) => a - (4 - i) * H12 > mild + H12 / 2 ? +v || 0 : 0)) >= LOOSE;
    // vinden teller fra snøen kommer: første blokk med minst 1 cm og en femdel av snøen
    const k0 = Math.max(0, cm.findIndex(v => v >= Math.max(1, 0.2 * sum(cm)))), since = fresh ? bs.slice(k0) : bs;
    const all = strongest(bs), top = strongest(since), c = cls(top.w), cAll = cls(all.w);
    const damp = Math.round(mean(top)) >= 0, k = damp && c > 0 ? c - 1 : c; // k: hvor mye snø vinden flytter. Fuktig snø krever sterkere vind enn tørr
    const lee = from(top.d + 180, lang), luv = from(top.d, lang), out = [];

    // Regn: nedbør i plussgrader som siden ikke regner som snø. Tø: minst 2 grader. Skare: kuldegrader igjen etterpå.
    const wet = bs.map((b, i) => o.rain !== false && b.tp != null && b.tp >= 1 && cm[i] < 0.35 * b.p ? b.p : 0), rain = sum(wet) >= 2;
    const lastSnow = cm.reduce((j, v, i) => v >= 1 ? i : j, -1), thawAt = bs.reduce((j, b, i) => Math.round(b.hi) >= 2 && (!fresh || i > lastSnow) ? i : j, -1);
    const thaw = thawAt >= 0, lastWarm = Math.max(thawAt, wet.reduce((j, v, i) => v > 0 ? i : j, -1)), crust = bs.slice(lastWarm + 1).some(b => Math.round(b.lo) <= -2);
    // temperaturen mens det snør, og om den endrer seg underveis
    const wsum = sum(cm.map((v, i) => bs[i].tp != null ? v : 0));
    const ts = wsum > 0 ? sum(cm.map((v, i) => bs[i].tp != null ? v * bs[i].tp : 0)) / wsum : sum(since.map(mean)) / since.length;
    const sn = bs.filter((b, i) => cm[i] >= 1), dt = h <= 72 && sn.length > 1 && total >= 5 ? mean(sn.at(-1)) - mean(sn[0]) : 0, r = Math.round(ts);
    const still = fresh && c > 0 && k === 0; // det blåser, men snøen er for fuktig til å flytte seg

    // vinden
    if (still) { out.push(T.still[tense][rain ? 'rain' : thaw || r < -1 ? 'any' : r >= 1 ? 'wet' : 'damp']); if (crust && (rain || thaw)) out.push(T.refreeze[tense]); }
    else if (fresh) out.push(c === 0 && cAll > 0 ? T.fresh.eases[tense] : k > 0 && turns(since, top) ? T.fresh.turn[tense](lee, k) : T.fresh[tense][k](lee, luv));
    else if (loose && (k > 0 || c === 0)) out.push(T.old[tense][Math.min(k, 2)](lee));
    else out.push(c ? T.none[tense][1] : T.none[tense][0] + (o.fut ? (rain || thaw ? '.' : T.none.same) : ''));
    if ((k >= 2 && (fresh || loose)) || (k === 1 && total >= 10)) out.push(T.slab);
    if (cAll === 3 && o.fut) out.push(T.storm[o.tour ? 'tour' : 'lifts']);

    // temperaturen: den ene setningen som betyr mest
    if (still) { /* sagt over */ }
    else if (rain) out.push(T.rain[tense](fresh) + (o.fut ? (crust && !fresh ? ' ' + T.refreeze.fut : '') : (crust ? T.thaw.crust.past : '') + '.'));
    else if (thaw) out.push(T.thaw[tense](fresh) + (crust ? T.thaw.crust[tense] : '') + '.');
    else if (fresh && o.fut && dt >= 4) out.push(T.trend.up);
    else if (fresh && o.fut && dt <= -4) out.push(T.trend.down);
    else if (fresh) out.push(T.snow[tense][r >= 1 ? 'wet' : r >= -1 ? 'damp' : r >= -4 ? 'mid' : k > 1 ? 'packed' : 'dry']);
    else if (bs.every(b => Math.round(b.hi) <= -1) && (loose || c === 0)) out.push(T.cold[tense]);

    const lo = Math.round(Math.min(...bs.map(b => b.lo))), hi = Math.round(Math.max(...bs.map(b => b.hi))), rest = bs.filter(b => b !== all);
    const peak = rest.length && cAll > 0 && all.w >= sum(rest.map(b => b.w)) / rest.length + 2; // nevn når det blåser mest bare når det skiller seg ut
    return {title: `${T.title} · ${o.per || (h < o.h ? first(h, o.h, o.fut, lang) : period(h, o.fut, lang))}`, head: T.wind(cAll, from(all.d, lang), Math.round(all.w)),
      sub: `${T.at} ${metres(P.zw, lang, o.gap)}${peak ? `, ${T.most} ${when(all.s, lang)}` : ''}`,
      temp: `${lo === hi ? deg(lo) : `${deg(lo)} ${T.to} ${deg(hi)}`} °C ${T.on} ${metres(P.zt, lang, o.gap)}`, text: out.join(' '), d: all.d, c: cAll, v: all.w};
  }

  /* ---- tegning ---- */
  const NS = 'http://www.w3.org/2000/svg';
  const mk = (tag, at) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); return e; };
  const LEN = [10, 12.5, 15, 18], WID = [1.2, 1.5, 1.9, 2.3], HEAD = [2.9, 3.4, 4, 4.6]; // skaft, strek og pilhode etter vindstyrken
  function shape(c, y) { // pil som peker nedover og ender i (0, y)
    const h = HEAD[c]; return `M0 ${y - LEN[c]}V${y - 0.4}M${-h * .82} ${y - h}L0 ${y}L${h * .82} ${y - h}`; }
  /* Pilen på kartet kommer inn mot stedet fra den kanten vinden kommer fra. u er kartenheter per skjermpiksel, turn meridiankonvergensen. */
  function arrow(x, y, u, wd, turn = 0) { const g = mk('g', {class: 'warrow w' + wd.c, transform: `translate(${x},${y}) rotate(${(wd.d - turn).toFixed(1)}) scale(${u})`});
    const d = shape(wd.c, -8); g.append(mk('path', {d, class: 'wh', 'stroke-width': WID[wd.c] + 2.2}), mk('path', {d, 'stroke-width': WID[wd.c]})); return g; }
  /* Flaten pilen dekker, i kartenheter, delt i ruter så skrå piler ikke sperrer mer enn de må */
  function arrowBoxes(x, y, u, wd, turn = 0) { const r = (wd.d - turn) * Math.PI / 180, s = Math.sin(r), k = -Math.cos(r), n = 3, out = [], m = HEAD[wd.c] * .7 * u;
    for (let i = 0; i <= n; i++) { const q = (8 + LEN[wd.c] * i / n) * u, a = x + s * q, b = y + k * q; out.push({x1: a - m, y1: b - m, x2: a + m, y2: b + m}); } return out; }
  function icon(d, c, size = 26) { const s = mk('svg', {class: 'warrow w' + c, viewBox: '-14 -14 28 28', width: size, height: size, 'aria-hidden': 'true'}), g = mk('g', {transform: `rotate(${d})`});
    g.append(mk('path', {d: shape(c, LEN[c] / 2), 'stroke-width': WID[c]})); s.append(g); return s; }
  function box(n) { const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
    const b = el('div', 'wx'), t = el('div', 'wxt'), f = el('div', 'wxf'); f.append(el('b', null, n.head), ` ${n.sub} · ${n.temp}`);
    t.append(el('div', 'wxh', n.title), f, el('p', null, n.text)); b.append(icon(n.d, n.c), t); return b; }

  return {MAXH, ok, blocks, wind, note, box, arrow, arrowBoxes, icon, from, when, cls, metres};
})();
if (typeof module !== 'undefined') module.exports = Vaer;
