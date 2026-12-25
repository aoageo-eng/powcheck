#!/usr/bin/env python3
"""PowCheck Norge: henter varselet fra Meteorologisk institutt (Locationforecast 2.0, det samme varselet som vises på Yr)
for stedene på Norge-siden og regner nedbøren om til snø.

Bruk: python3 tools/met_fetch.py DATAMAPPE        (for eksempel data/norge)

Kjøres av GitHub Actions (.github/workflows/met.yml) hver tredje time og rett etter Norge-jobben. Skriver DATAMAPPE/met.json:
  t0       starten på periodene, den samme som i latest.json, så tallene kan stilles ved siden av de andre modellene
  places   per sted: b = snø (cm) og mm = nedbør (mm) i 12-timersblokker fra t0, u = når MET sist oppdaterte varselet,
           h = timene fra t0 til 13 timer fram (mm, cm), lm/ex = Last-Modified og Expires fra svaret

Varselet begynner ved inneværende time. Timene mellom t0 og nå tas derfor fra forrige henting (h). Mangler de, blir den første
blokken tom, og siden bruker de andre modellene til neste t0.

Snø: MET oppgir nedbør i mm, ikke snø. Andelen som faller som snø går jevnt fra alt ved 0 °C og kaldere til ingenting ved
2 °C, altså halvparten ved 1 °C, som er snittet for den nordlige halvkule (Jennings mfl. 2018, doi:10.1038/s41467-018-03629-7).
1 mm gir 0,7 cm snø, som hos Open-Meteo, så kildene kan sammenlignes.

Vilkår (https://api.met.no/doc/TermsOfService): User-Agent med nettsted, høyst fire desimaler, ingen ny henting før Expires,
If-Modified-Since når varselet er hentet før. Dataene er lisensiert med CC BY 4.0. Får ingen steder data, skrives ingenting.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from norge_fetch import FB, HDR, STEDER, UTC, dump, iso, last_t0, load  # noqa: E402

URL = 'https://api.met.no/weatherapi/locationforecast/2.0/complete?lat={:.4f}&lon={:.4f}&altitude={}'
CM_PER_MM = 0.7
KEEP_H = 13  # timer fram i tid som spares til neste henting


def snow_part(t):
    """Andelen av nedbøren som faller som snø ved temperaturen t (°C)."""
    return min(1.0, max(0.0, (2.0 - t) / 2.0))


def parse(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(UTC)


def hourly(series):
    """Varselet som {slutt på timen: (mm, cm)}. Sekstimersverdiene fordeles jevnt, og temperaturen er den midt i timen,
    interpolert mellom tidspunktene i varselet."""
    out = {}
    pts = [(parse(x['time']), x['data']) for x in series]
    for i, (t, d) in enumerate(pts):
        span = 1 if 'next_1_hours' in d else 6 if 'next_6_hours' in d else 0
        mm = (d.get(f'next_{span}_hours') or {}).get('details', {}).get('precipitation_amount') if span else None
        ta = d['instant']['details'].get('air_temperature')
        if mm is None or ta is None:
            continue
        gap, tb = 0, ta
        if i + 1 < len(pts):
            gap = (pts[i + 1][0] - t).total_seconds() / 3600
            v = pts[i + 1][1]['instant']['details'].get('air_temperature')
            tb = ta if v is None else v
        for h in range(span):
            temp = ta + (tb - ta) * min(1.0, (h + .5) / gap) if gap else ta
            out[t + timedelta(hours=h + 1)] = (mm / span, mm / span * snow_part(temp) * CM_PER_MM)
    return out


def blocks(by, t0, j):
    """12-timerssummer fra t0 av verdi j (0 = mm, 1 = cm). None når en time mangler."""
    out = []
    for i in range(FB):
        hrs = [by.get(t0 + timedelta(hours=12 * i + h)) for h in range(1, 13)]
        out.append(round(sum(v[j] for v in hrs), 1) if all(hrs) else None)
    while out and out[-1] is None:
        out.pop()
    return out


def kept(old, old_t0):
    """Timene som ble spart fra forrige henting."""
    if not old or not old_t0:
        return {}
    return {old_t0 + timedelta(hours=i + 1): tuple(v) for i, v in enumerate(old.get('h') or []) if v}


def get(url, since=None):
    """(svar eller None når varselet er uendret, Last-Modified, Expires)"""
    hdr = dict(HDR, **({'If-Modified-Since': since} if since else {}))
    last = None
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=30) as r:
                return json.loads(r.read()), r.headers.get('Last-Modified'), r.headers.get('Expires')
        except urllib.error.HTTPError as e:
            if e.code == 304:
                return None, since, e.headers.get('Expires')
            last = f'HTTP {e.code}'
            if e.code not in (429, 500, 502, 503, 504):
                break
        except Exception as e:
            last = f'{type(e).__name__}: {e}'
        time.sleep(10 * (i + 1))
    raise RuntimeError(last)


def fresh(ex, now):
    try:
        return parsedate_to_datetime(ex) > now
    except (TypeError, ValueError):
        return False


def main(argv, now=None):
    if len(argv) != 1:
        print(__doc__)
        return 2
    out, now = argv[0], now or datetime.now(UTC).replace(microsecond=0)
    path = os.path.join(out, 'met.json')
    t0s = load(os.path.join(out, 'latest.json'), {}).get('t0')
    t0 = parse(t0s) if t0s else last_t0(now)
    prev = load(path, {})
    old_t0 = parse(prev['t0']) if prev.get('t0') else None
    places, errors, new = {}, [], 0
    for s in STEDER:
        key, old = s[0], (prev.get('places') or {}).get(s[0])
        same = bool(old) and old_t0 == t0
        if same and fresh(old.get('ex'), now):
            places[key] = old
            continue
        try:
            d, lm, ex = get(URL.format(s[3], s[4], s[5]), old.get('lm') if same else None)
            if d is None:
                places[key] = dict(old, ex=ex)
                continue
            by = kept(old, old_t0)
            by.update(hourly(d['properties']['timeseries']))
            n = max(0, int((now + timedelta(hours=KEEP_H) - t0).total_seconds() // 3600))
            hrs = [by.get(t0 + timedelta(hours=i + 1)) for i in range(n)]
            places[key] = {'u': d['properties']['meta']['updated_at'], 'b': blocks(by, t0, 1), 'mm': blocks(by, t0, 0),
                           'h': [[round(v[0], 3), round(v[1], 3)] if v else None for v in hrs], 'lm': lm, 'ex': ex}
            new += 1
        except Exception as e:
            errors.append(f'{key}: {e}'[:200])
            if same:
                places[key] = old
        time.sleep(0.2)
    if not places:
        print(json.dumps({'status': 'FEIL: ingen data', 'errors': errors[:8]}, ensure_ascii=False))
        return 1
    if new:
        dump(path, {'updated': iso(now), 't0': iso(t0), 'places': places})
    print(json.dumps({'status': 'delvis' if errors else 'ok', 'nye': new, 'steder': f'{len(places)}/{len(STEDER)}',
                      'errors': errors[:8]}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
