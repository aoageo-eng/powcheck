#!/usr/bin/env python3
"""PowCheck: fyller inn nyere modellkjøringer for Alpene mellom de faste oppdateringene (ca. kl. 11 og 23 norsk tid).

Bruk: python3 tools/fyll_modeller.py --trengs DATAMAPPE         skriver «ja» eller «nei: grunn»
      python3 tools/fyll_modeller.py RESERVEMAPPE DATAMAPPE     bytter modelltallene i DATAMAPPE/latest.json

ECMWF 9 km, UK Met Office og ECMWF-ensemblet er ikke klare når de faste oppdateringene går kl. 07:30 og 19:05. Jobben
.github/workflows/fyll.yml henter derfor modellene en gang til med tools/fetch_openmeteo.py (til RESERVEMAPPE) og kjører
dette skriptet. Bare modelltallene byttes: `om` og `eps` per sted, `omMeta` og setningen om modellmedianen i `notes`.
Periodene regnes fra samme kjøretidspunkt som før (kl. 07 eller 19). Målinger, GeoSphere, snow-forecast.com og rapportert
snø står urørt, og det gjør runs.json, mruns.json og arkiv/ også: «Meldt mot kom» skal etterprøve det som ble meldt kl.
07:30 og 19:05, ikke et varsel som er laget flere timer senere. `modeller` i latest.json og `fylt` i version.json sier når
tallene ble hentet. `published` endres ikke, så e-postvarslene går bare ut etter de faste oppdateringene.

En modell byttes bare når alle stedene som hadde den, får nye tall og kjøringen ikke er eldre enn den som ligger der.
Regnestykkene er de samme som i tools/snokart_fetch.py (om_blocks, ens_set og notes).
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

from fetch_openmeteo import iso, last_t0

UTC = timezone.utc
BLOCKS, OM_H = 28, (12, 24, 48, 72, 96, 120, 144, 168, 240, 336)
MAX_H = 9  # senere enn dette etter kl. 07 eller 19 er neste faste oppdatering for nær
# nøkkel på siden, Open-Meteo-modell, navn i metadataene (som i tools/snokart_fetch.py)
MODELS = [('ecmwf', 'ecmwf_ifs', 'ecmwf_ifs'), ('aifs', 'ecmwf_aifs025_single', 'ecmwf_aifs025_single'), ('gfs', 'gfs_global', 'ncep_gfs013'),
          ('icon', 'icon_global', 'dwd_icon'), ('iconeu', 'icon_eu', 'dwd_icon_eu'), ('icond2', 'icon_d2', 'dwd_icon_d2'),
          ('gdps', 'gem_global', 'cmc_gem_gdps_15km'), ('ch1', 'meteoswiss_icon_ch1', 'meteoswiss_icon_ch1'),
          ('ch2', 'meteoswiss_icon_ch2', 'meteoswiss_icon_ch2'), ('arpege', 'meteofrance_arpege_europe', 'meteofrance_arpege_europe'),
          ('ukmo', 'ukmo_global_deterministic_10km', 'ukmo_global_deterministic_10km')]
TREGE = ('ecmwf', 'ukmo', 'eps')  # de som ikke er klare til de faste oppdateringene


def ts(s):
    return datetime.fromisoformat(str(s).replace('Z', '+00:00')) if s else None


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def dump(path, obj):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, path)


def grunn_nei(latest, now):
    """Hvorfor det ikke skal fylles nå, eller None."""
    t0 = last_t0(now)
    if ts(latest.get('windowStart')) != t0:
        return f'den faste oppdateringen for {iso(t0)} er ikke publisert'
    if now - t0 > timedelta(hours=MAX_H):
        return 'for nær neste faste oppdatering'
    inits = [ts((latest['omMeta'].get(k) or {}).get('init')) for k in TREGE]
    if all(i and t0 - i <= timedelta(hours=8) for i in inits):  # 00- eller 12-kjøringen er inne
        return 'de nye kjøringene er allerede inne'
    return None


def om_blocks(by, t0):
    out = []
    for i in range(BLOCKS):
        hrs = [by.get(t0 + timedelta(hours=12 * i + h)) for h in range(1, 13)]
        out.append(round(sum(hrs), 1) if all(v is not None for v in hrs) else None)
    while len(out) > 12 and out[-1] is None:
        out.pop()
    return out


def pctl(xs, f):
    xs = sorted(xs); i = (len(xs) - 1) * f; lo = int(i); hi = min(lo + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (i - lo), 1)


def ens(members):
    e = {'n': len(members), 'p10': [], 'p50': [], 'p90': [], 'pr10': [], 'pr20': []}
    for hh in OM_H:
        xs = [sum(b[:hh // 12]) for b in members if len(b) >= hh // 12 and all(v is not None for v in b[:hh // 12])]
        ok = xs and len(xs) >= 0.8 * len(members)
        for n, f in (('p10', .1), ('p50', .5), ('p90', .9)):
            e[n].append(pctl(xs, f) if ok else None)
        for n, cm in (('pr10', 10), ('pr20', 20)):
            e[n].append(round(100 * sum(x >= cm for x in xs) / len(xs)) if ok else None)
    return e if e['p50'][0] is not None else None


def median_setning(places, navn):
    omv = {}
    for k, p in places.items():
        xs = sorted(sum(b[:2]) for b in (p.get('om') or {}).values() if b and b[0] is not None and b[1] is not None)
        if len(xs) >= 3:
            omv[k] = (xs[len(xs) // 2] if len(xs) % 2 else (xs[len(xs) // 2 - 1] + xs[len(xs) // 2]) / 2, len(xs))
    tm = [(v, k) for v, k in sorted(((v[0], k) for k, v in omv.items()), reverse=True)[:3] if v >= 1]
    return 'Modellmedianen (Open-Meteo) gir mest snø neste døgn i ' + ', '.join(
        navn[k] + ' (' + f'{v:.1f}'.replace('.', ',') + f' cm, {omv[k][1]} modeller)' for v, k in tm) + '.' if tm else None


def nye_notes(notes, places, navn):
    """Bytter bare setningen om modellmedianen. Kan den ikke lages, fjernes den gamle, for tallene i den gjelder ikke lenger."""
    a = notes.find('Modellmedianen (Open-Meteo)')
    b = notes.find(' modeller).', a)
    if a < 0 or b < 0:
        return notes
    s = median_setning(places, navn) if navn else None
    return ' '.join(x for x in (notes[:a].strip(), s, notes[b + len(' modeller).'):].strip()) if x)


def fyll(latest, om, en, now, navn=None):
    """Bytter tallene i latest på stedet. Gir (byttede modeller, hoppet over med grunn)."""
    t0, places, meta = ts(latest['windowStart']), latest['places'], latest['omMeta']
    byttet, hoppet = [], {}

    def init(kilde, navn_):
        v = ((kilde or {}).get('meta') or {}).get(navn_)
        return datetime.fromtimestamp(v, UTC) if v else None

    def punkt(kilde, k):
        p = places[k]; e = (kilde.get('points') or {}).get(p.get('omFrom') or k)
        return e if e and e.get('elev') == p.get('omElev') else None

    def bytt(key, felt, nye, it):
        gammel = ts((meta.get(key) or {}).get('init'))
        hadde = [k for k, p in places.items() if (p['eps'] if felt == 'eps' else (p.get('om') or {}).get(key))]
        mangler = [k for k in hadde if not nye.get(k)]
        if not it or now - it > timedelta(days=3):
            hoppet[key] = 'ukjent kjøring'
        elif gammel and it < gammel:
            hoppet[key] = 'eldre kjøring enn den som ligger der'
        elif gammel and it == gammel:
            hoppet[key] = 'samme kjøring'
        elif not any(nye.values()) or mangler:
            hoppet[key] = f'mangler data for {len(mangler)} steder'
        else:
            for k, p in places.items():
                if felt == 'eps':
                    p['eps'] = nye.get(k)
                else:
                    p.setdefault('om', {})[key] = nye.get(k)
            meta[key] = {**(meta.get(key) or {'label': key}), 'init': iso(it)}
            byttet.append(key)

    if om:
        times = [datetime.strptime(t, '%Y-%m-%dT%H:%M').replace(tzinfo=UTC) for t in om['time']]
        for key, modell, m in MODELS:
            nye = {}
            for k in places:
                e = punkt(om, k); v = e and (e.get('snowfall') or {}).get(modell)
                b = om_blocks(dict(zip(times, v)), t0) if v else None
                nye[k] = b if b and any(x is not None for x in b) else None
            bytt(key, 'om', nye, init(om, m))
    if en and ts(en['start'] + ':00Z') == t0 and en.get('blocks') == BLOCKS:
        nye = {}
        for k in places:
            e = punkt(en, k); nye[k] = ens(e['b']) if e and e.get('b') else None
        bytt('eps', 'eps', nye, init(en, 'ecmwf_ifs025_ensemble'))
    else:
        hoppet['eps'] = 'mangler eller gjelder et annet kjøretidspunkt'
    if byttet:
        latest['notes'] = nye_notes(latest.get('notes') or '', places, navn)
        latest['modeller'] = om['fetched'] if om else en['fetched']
    return byttet, hoppet


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    now = datetime.now(UTC).replace(microsecond=0)
    data = argv[1]
    latest = load(os.path.join(data, 'latest.json'))
    nei = grunn_nei(latest, now)
    if argv[0] == '--trengs':
        print(f'nei: {nei}' if nei else 'ja')
        return 0
    if nei:
        print(json.dumps({'status': 'ikke fylt', 'grunn': nei}, ensure_ascii=False))
        return 0

    def hent(fn):
        try:
            return load(os.path.join(argv[0], fn))
        except (OSError, ValueError):
            return None
    try:
        with open(os.path.join(data, '..', 'index.html'), encoding='utf-8') as f:
            navn = {a[0]: a[1] for a in finn_navn(f.read())}
    except (OSError, ValueError):
        navn = None
    byttet, hoppet = fyll(latest, hent('openmeteo.json'), hent('ensemble.json'), now, navn if navn and all(k in navn for k in latest['places']) else None)
    if byttet:
        version = load(os.path.join(data, 'version.json'))
        dump(os.path.join(data, 'latest.json'), latest)
        dump(os.path.join(data, 'version.json'), {**version, 'fylt': iso(now)})  # sist: siden henter nye data når denne endres
    print(json.dumps({'status': 'fylt' if byttet else 'ingenting nytt', 'byttet': byttet, 'hoppet': hoppet}, ensure_ascii=False))
    return 0


def finn_navn(html):
    """[[nøkkel, navn, …], …] fra PLACES i index.html."""
    i = html.index('PLACES = ') + len('PLACES = ')
    return json.JSONDecoder().raw_decode(html[i:].lstrip())[0]


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
