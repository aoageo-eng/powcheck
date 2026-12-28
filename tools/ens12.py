#!/usr/bin/env python3
"""PowCheck: medianen i ECMWF-ensemblet for hver 12. time i Alpene, så stedskortet kan vise når snøen kommer.

Bruk: python3 tools/ens12.py ENSEMBLE.json DATAMAPPE

latest.json har bare medianen etter 12 t, 1, 2, 3 … 7, 10 og 14 døgn. Dette skriptet regner den samme medianen (samlet snø fra
kjøretidspunktet, 51 medlemmer) etter hver 12. time i 14 døgn, fra de samme medlemmene (ensemble.json fra
tools/fetch_openmeteo.py) og på samme måte som tools/snokart_fetch.py. Skriver DATAMAPPE/ens.json:
  t0      kjøretidspunktet tallene regnes fra
  p       per sted: 28 tall, samlet snø (cm) etter 12, 24, … 336 timer
Siden bruker et sted bare når tallene stemmer med dem i latest.json. En eldre henting erstatter aldri en nyere.
"""
import json
import os
import sys


def pctl(xs, f):
    xs = sorted(xs); i = (len(xs) - 1) * f; lo = int(i); hi = min(lo + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (i - lo), 1)


def median12(medlemmer, blokker=28):
    """Medianen av samlet snø etter hver blokk. None når færre enn 80 % av medlemmene rekker så langt."""
    ut = []
    for n in range(1, blokker + 1):
        xs = [sum(b[:n]) for b in medlemmer if len(b) >= n and all(v is not None for v in b[:n])]
        ut.append(pctl(xs, .5) if xs and len(xs) >= 0.8 * len(medlemmer) else None)
    return ut


def load(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def main(argv):
    if len(argv) != 2: print(__doc__); return 1
    en, latest, ut = load(argv[0]), load(os.path.join(argv[1], 'latest.json')), os.path.join(argv[1], 'ens.json')
    if not en or not en.get('points') or not latest:
        print(json.dumps({'status': 'hoppet over: mangler ensemble.json eller latest.json'}, ensure_ascii=False)); return 0
    gammel = load(ut) or {}
    if gammel.get('hentet', '') >= en['fetched']:
        print(json.dumps({'status': 'hoppet over: den som ligger der, er like ny eller nyere'}, ensure_ascii=False)); return 0
    m = {k: median12(p['b']) for k, p in en['points'].items() if p.get('b')}
    p = {k: m[r] for k, r in ((k, x.get('omFrom') or k) for k, x in latest['places'].items()) if r in m}
    doc = {'v': 1, 't0': en['start'] + ':00Z', 'hentet': en['fetched'], 'p': p}
    with open(ut + '.tmp', 'w', encoding='utf-8') as f: json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(ut + '.tmp', ut)
    print(json.dumps({'status': 'ok', 't0': doc['t0'], 'steder': len(p)}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
