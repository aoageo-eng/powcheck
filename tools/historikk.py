#!/usr/bin/env python3
"""PowCheck: snøhistorikken for Alpene, målt nysnø per 12 timer ved hver målestasjon de siste 15 døgnene.

Bruk: python3 tools/historikk.py DATAMAPPE        (kjøres av .github/workflows/historikk.yml etter hver oppdatering)

Leser data/latest.json (og de siste utgavene av den i git-historikken, så en kjøring som ble hoppet over, kommer med),
data/mruns.json og det som ligger i data/historikk.json fra før. Skriver data/historikk.json:

  end    sluttidene for 12-timersblokkene, eldste først (kl. 06 og 18 UTC, som kjøringene)
  st     per stasjon: hs = målt snødybde (cm) ved hver sluttid, n = nysnø (cm) siden forrige gyldige måling
  m      per stasjon: navn, kilde, bredde, lengde og høyde
  pl     per sted: stasjonen stedet bruker, og navnet den vises med
  om     per sted: modellmedianen (Open-Meteo) for blokken, fra kjøringen som startet da blokken begynte. Brukes av
         siden bare for blokker der GeoSphere-modellen mangler.

Hvorfor nysnø og ikke netto endring: snø setter seg. Over flere døgn blir netto endring i snødybden ofte 0 eller negativ
selv om det har snødd. Nysnøen er derfor summen av økningene i snødybden, blokk for blokk. Reglene er de samme som i
nysnøanslaget bak «Meldt mot kom» (time for time), tilpasset 12 timer:
  - En økning teller først når den er mer enn 1 cm over siste bunnpunkt, så støy fra sensoren ikke summeres opp.
  - Ett enkelt punkt som spretter mer enn 15 cm opp eller ned og tilbake, er en målefeil og tas ut.
  - Et hopp på mer enn 80 cm på 12 timer telles aldri som snø.
  - Etter et brått fall (mer enn 15 cm på 12 timer) teller det som bygger seg opp igjen, først når nivået fra før fallet er
    passert, eller etter to døgn.
Målingene endres ikke: hs er tallene fra stasjonene. Snø som faller og setter seg innen samme 12 timer, kommer ikke med, så
nysnøen er heller litt for lav enn for høy.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

UTC, H12, BLOKKER = timezone.utc, timedelta(hours=12), 30
STEP, SPIKE, ENIG, MAKS_OPP, MAKS_NED, FROSSET = 1.0, 15.0, 5.0, 80.0, 15.0, 4
SKEY = {'SLF': 'slf', 'GeoSphere': 'tawes', 'Valle d’Aosta': 'valle', 'Sydtirol': 'bz'}
MIN_MODELLER = 3


def pt(s): return datetime.fromisoformat(str(s).replace('Z', '+00:00'))
def iso(t): return t.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
def sid(o): return f'{SKEY.get(o.get("src"), o.get("src"))}:{o.get("sid", o.get("id"))}'


def load(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return default


def utgaver(data):
    """latest.json fra git-historikken (eldste først) og den som ligger der nå, én per kjøretidspunkt."""
    docs = []
    try:
        git = ['git', '-C', data]
        rot = subprocess.run(git + ['rev-parse', '--show-toplevel'], capture_output=True, check=True, text=True).stdout.strip()
        rel = os.path.relpath(os.path.realpath(os.path.join(data, 'latest.json')), os.path.realpath(rot))
        for sha in reversed(subprocess.run(git + ['log', '--format=%H', '--', 'latest.json'], capture_output=True, check=True, text=True).stdout.split()):
            r = subprocess.run(git + ['show', f'{sha}:{rel}'], capture_output=True)
            try: docs.append(json.loads(r.stdout))
            except ValueError: continue
    except (OSError, subprocess.CalledProcessError) as e:
        print('git-historikken ble ikke lest:', e, file=sys.stderr)
    docs.append(load(os.path.join(data, 'latest.json')))
    ut = {}
    for d in docs:
        if isinstance(d, dict) and d.get('windowStart') and isinstance(d.get('places'), dict): ut[pt(d['windowStart'])] = d
    return [ut[t] for t in sorted(ut)]


def median(xs):
    xs = sorted(xs); n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def nysno(hs):
    """Nysnø (cm) for hver sluttid fra snødybden: n[i] gjelder tiden siden forrige gyldige måling. None der målingen mangler,
    er en målefeil eller er den første i serien."""
    v = list(hs)
    k = [i for i, x in enumerate(v) if x is not None]
    for a, b, c in zip(k, k[1:], k[2:]):  # ett enkelt punkt som spretter ut og tilbake
        if abs(hs[b] - hs[a]) > SPIKE and abs(hs[b] - hs[c]) > SPIKE and abs(hs[a] - hs[c]) <= ENIG: v[b] = None
    k = [i for i, x in enumerate(v) if x is not None]
    n, ref, sist, frys = [None] * len(v), None, None, 0
    for j, i in enumerate(k):
        x = v[i]
        if sist is None: ref = sist = x; continue
        if x - sist > MAKS_OPP:
            nest = [v[q] for q in k[j + 1:j + 5]]
            if not nest or any(q - sist <= MAKS_OPP / 2 for q in nest): continue  # målefeil: ser bort fra punktet
            ref, sist, frys = x, x, 0; continue                                   # nivået er flyttet (ikke snø)
        n[i] = 0.0
        if x > ref + STEP: n[i], ref, frys = round(x - ref, 1), x, 0
        elif sist - x > MAKS_NED: frys = FROSSET
        elif frys:
            frys -= 1
            if not frys: ref = x
        elif x < ref: ref = x
        sist = x
    return n


def bygg(data):
    gammel = load(os.path.join(data, 'historikk.json'), {}) or {}
    docs = utgaver(data)
    if not docs: return None
    t0 = pt(docs[-1]['windowStart'])
    end = [t0 - H12 * (BLOKKER - 1 - i) for i in range(BLOKKER)]
    ix = {t: i for i, t in enumerate(end)}
    HS, META, PL = {}, dict(gammel.get('m') or {}), dict(gammel.get('pl') or {})

    def sett(s, t, v, overskriv=True):
        # kjøringene ligger på hele 12 timer; skiftet mellom sommer- og vintertid flytter dem én time
        i = next((ix[x] for x in (t, t - timedelta(hours=1), t + timedelta(hours=1)) if x in ix), None)
        if i is None or v is None: return
        r = HS.setdefault(s, [None] * BLOKKER)
        if overskriv or r[i] is None: r[i] = round(float(v), 1)

    for s, x in (gammel.get('st') or {}).items():
        for t, v in zip(gammel.get('end') or [], x.get('hs') or []): sett(s, pt(t), v)
    avledet = []
    for d in docs:
        t = pt(d['windowStart'])
        for s in d.get('stations') or []:
            META[sid(s)] = [s.get('name'), s.get('src'), s.get('lat'), s.get('lon'), s.get('elev')]
        for o, k in [(s, None) for s in d.get('stations') or []] + [(p.get('obs'), k) for k, p in d['places'].items() if isinstance(p, dict)]:
            if not isinstance(o, dict) or o.get('hs') is None: continue
            s = sid(o); sett(s, t, o['hs'])
            if k: PL[k] = [s, o.get('station'), o.get('elev'), o.get('src')]
            for h in (12, 24, 48, 72, 168):
                if o.get(f'd{h}') is not None: avledet.append((s, t - timedelta(hours=h), o['hs'] - o[f'd{h}']))
    for s, t, v in avledet: sett(s, t, v, overskriv=False)  # kjøringer som mangler: snødybden står i endringen en senere kjøring oppga

    OM = {}
    for t, i in ((pt(x), i) for i, x in enumerate(gammel.get('end') or [])):
        if t in ix:
            for k, r in (gammel.get('om') or {}).items():
                if r[i] is not None: OM.setdefault(k, [None] * BLOKKER)[ix[t]] = r[i]
    for m in load(os.path.join(data, 'mruns.json'), []) or []:
        i = ix.get(pt(m.get('t0') or m.get('end')) + H12)
        if i is None: continue
        for k in docs[-1]['places']:
            xs = [b[k][0] for b in (m.get('om') or {}).values() if isinstance(b, dict) and b.get(k) and b[k][0] is not None]
            if len(xs) >= MIN_MODELLER: OM.setdefault(k, [None] * BLOKKER)[i] = round(median(xs), 1)

    st = {s: {'hs': r, 'n': nysno(r)} for s, r in sorted(HS.items()) if any(x is not None for x in r)}
    return {'v': 1, 't0': iso(t0), 'end': [iso(t) for t in end], 'st': st, 'm': {s: META[s] for s in st if s in META},
            'pl': {k: v for k, v in sorted(PL.items()) if v[0] in st}, 'om': dict(sorted(OM.items()))}


def main(argv):
    if len(argv) != 1: print(__doc__); return 1
    doc = bygg(argv[0])
    if not doc: print(json.dumps({'status': 'FEIL: fant ikke latest.json'}, ensure_ascii=False)); return 2
    path = os.path.join(argv[0], 'historikk.json')
    nytt = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
    try:
        with open(path, encoding='utf-8') as f: likt = f.read() == nytt
    except FileNotFoundError: likt = False
    if not likt:
        with open(path + '.tmp', 'w', encoding='utf-8') as f: f.write(nytt)
        os.replace(path + '.tmp', path)
    siste = sum(1 for s in doc['st'].values() if s['hs'][-1] is not None)
    print(json.dumps({'status': 'uendret' if likt else 'ok', 't0': doc['t0'], 'stasjoner': len(doc['st']), 'medSisteMåling': siste,
                      'steder': len(doc['pl']), 'kB': round(len(nytt.encode()) / 1024)}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
