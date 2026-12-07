#!/usr/bin/env python3
"""PowCheck/Snøkart Alpene: henter snøfall fra Open-Meteo som reserve for de planlagte oppdateringene.

Bruk: python3 tools/fetch_openmeteo.py LATEST.JSON UTFIL

Kjøres av GitHub Actions (.github/workflows/openmeteo.yml) før hver oppdatering, fra GitHubs maskiner.
Oppdateringsskriptet bruker resultatet bare når Open-Meteo avviser maskinen det selv kjører på (for eksempel
HTTP 429 fordi IP-adressen deles med andre). Hvilke modeller og punkter som hentes, står i omReq i
data/latest.json, som oppdateringsskriptet skriver, så forespørslene blir de samme som skriptet ellers sender.
Henter timesverdier for snøfall fra siste kjøretidspunkt (kl. 07 eller 19 norsk tid) og 15 døgn frem, og
tidspunktet for siste kjøring av hver modell. Får ingen punkter data, avslutter skriptet med kode 1 uten å
skrive noe, så en eldre fil ikke blir erstattet av en tom.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

UTC, OSLO = timezone.utc, ZoneInfo('Europe/Oslo')
HDR = {'User-Agent': 'PowCheck/1.0 (+https://github.com/aoageo-eng/powcheck)'}
CHUNK, SPAN_H = 25, 360  # punkter per forespørsel (som oppdateringsskriptet), timer fra starttidspunktet


def q(dt):
    return dt.astimezone(UTC).strftime('%Y-%m-%dT%H:%M')


def iso(dt):
    return dt.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')


def get(url, timeout=90):
    last = None
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = f'HTTP {e.code}: {e.read()[:200].decode("utf-8", "replace")}'
            if e.code == 429 and 'minutely' in last.lower():  # minuttgrensen: vent og prøv igjen
                time.sleep(65)
                continue
            if e.code not in (500, 502, 503, 504):  # dags- og timegrensen og andre feil: ikke prøv igjen
                break
        except Exception as e:
            last = f'{type(e).__name__}: {e}'
        time.sleep(10 * (i + 1))
    raise RuntimeError(last)


def last_t0(now):
    """Siste kjøretidspunkt (kl. 07 eller 19 norsk tid) som ikke er i fremtiden, som i oppdateringsskriptet."""
    loc, c = now.astimezone(OSLO), []
    for d in (0, 1):
        day = (loc - timedelta(days=d)).date()
        for hh in (7, 19):
            t = datetime(day.year, day.month, day.day, hh, tzinfo=OSLO).astimezone(UTC)
            if t <= now:
                c.append(t)
    return max(c)


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    src, out = argv
    with open(src, encoding='utf-8') as f:
        req = json.load(f).get('omReq')
    if not req or not req.get('models') or not req.get('pts'):
        print(json.dumps({'status': f'FEIL: omReq mangler i {src}'}, ensure_ascii=False))
        return 1

    now = datetime.now(UTC).replace(microsecond=0)
    start = last_t0(now)
    end = start + timedelta(hours=SPAN_H)
    models = [m[0] for m in req['models']]
    pts = req['pts']  # [nøkkel, bredde, lengde, høyde (None = uten høydejustering)]
    res = {'fetched': iso(now), 'via': 'GitHub Actions' if os.environ.get('GITHUB_ACTIONS') else 'manuelt',
           'start': q(start), 'end': q(end), 'models': models, 'meta': {}, 'errors': [], 'time': None, 'points': {}}

    for i in range(0, len(pts), CHUNK):
        chunk = pts[i:i + CHUNK]
        url = ('https://api.open-meteo.com/v1/forecast?latitude=' + ','.join(str(p[1]) for p in chunk)
               + '&longitude=' + ','.join(str(p[2]) for p in chunk)
               + '&elevation=' + ','.join(str(p[3]) if p[3] else 'nan' for p in chunk)
               + '&hourly=snowfall&models=' + ','.join(models)
               + f'&start_hour={q(start)}&end_hour={q(end)}&timezone=UTC')
        try:
            d = json.loads(get(url))
            d = d if isinstance(d, list) else [d]
            if len(d) != len(chunk):
                raise RuntimeError(f'fikk {len(d)} svar for {len(chunk)} punkter')
            got, axis = {}, res['time']
            for p, x in zip(chunk, d):
                h = x['hourly']
                if axis is None:
                    axis = h['time']
                elif h['time'] != axis:
                    raise RuntimeError('ulik tidsakse mellom punktene')
                got[p[0]] = {'lat': p[1], 'lon': p[2], 'elev': p[3], 'snowfall': {m: h.get(f'snowfall_{m}') for m in models}}
            res['time'] = axis
            res['points'].update(got)
        except Exception as e:
            res['errors'].append(f'punkt {i + 1}–{i + len(chunk)}: {e}'[:300])
        time.sleep(2)

    for _, meta in req['models']:
        try:
            m = json.loads(get(f'https://api.open-meteo.com/data/{meta}/static/meta.json', timeout=30))
            res['meta'][meta] = m['last_run_initialisation_time']
        except Exception:
            res['meta'][meta] = None

    status = 'ok' if res['points'] and not res['errors'] else ('delvis' if res['points'] else 'FEIL: ingen punkter fikk data')
    print(json.dumps({'status': status, 'fetched': res['fetched'], 'via': res['via'], 'start': res['start'], 'end': res['end'],
                      'points': f"{len(res['points'])}/{len(pts)}", 'errors': res['errors']}, ensure_ascii=False))
    if not res['points']:
        return 1
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, separators=(',', ':'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
