#!/usr/bin/env python3
"""PowCheck/Snøkart Alpene: henter snøfall fra Open-Meteo som reserve for de planlagte oppdateringene.

Bruk: python3 tools/fetch_openmeteo.py DATAMAPPE UTFIL

Kjøres av GitHub Actions (.github/workflows/openmeteo.yml) før hver oppdatering, fra GitHubs maskiner.
Oppdateringsskriptet bruker resultatet bare når Open-Meteo avviser maskinen det selv kjører på (for eksempel
HTTP 429 fordi IP-adressen deles med andre). Hvilke modeller og punkter som hentes, står i omReq i den nyeste
modellkjøringen i DATAMAPPE/mruns.json som har det (eller i DATAMAPPE/latest.json), som oppdateringsskriptet
skriver, så forespørslene blir de samme som skriptet ellers sender.
Henter timesverdier for snøfall fra siste kjøretidspunkt (kl. 07 eller 19 norsk tid) og 15 døgn frem, og
tidspunktet for siste kjøring av hver modell. Får ingen punkter data, avslutter skriptet med kode 1 uten å
skrive noe, så en eldre fil ikke blir erstattet av en tom.

Henter også ECMWF-ensemblet (ecmwf_ifs025, kontrollkjøringen og 50 medlemmer) for de samme punktene og lagrer hvert
medlems snøfall i 12-timersblokker regnet fra kjøretidspunktet, 14 døgn frem, i ensemble.json ved siden av UTFIL.
Det er nøyaktig det oppdateringsskriptet (tools/snokart_fetch.py) regner ut percentilene fra. Feiler ensemblet,
skrives bare modelldataene. Open-Meteos API Standard dekker ikke ensemble-API-et (det krever Professional eller
høyere, og kundeserveren svarer HTTP 403). Da hentes ensemblet fra den åpne serveren uten nøkkel, fra GitHubs maskin.

Med Open-Meteos betalte abonnement ligger API-nøkkelen som hemmeligheten OPEN_METEO_API_KEY i GitHub
(Settings → Secrets and variables → Actions). Da går forespørslene til kundeserveren customer-api.open-meteo.com,
som har egen kapasitet. Uten nøkkel brukes den gratis serveren. Nøkkelen skrives aldri til fil eller logg.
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
ENS_CHUNK, ENS_BLOCKS = 10, 28  # ensemblet: punkter per forespørsel og antall 12-timersblokker (14 døgn), som i oppdateringsskriptet
KEY = os.environ.get('OPEN_METEO_API_KEY', '').strip()
HOST = 'customer-api.open-meteo.com' if KEY else 'api.open-meteo.com'
EHOST = 'customer-ensemble-api.open-meteo.com' if KEY else 'ensemble-api.open-meteo.com'


def safe(s):
    """Fjerner nøkkelen fra tekst som kan havne i logg eller fil."""
    return str(s).replace(KEY, '***') if KEY else str(s)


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
    raise RuntimeError(safe(last))


def blocks12(times, vals, start, n=ENS_BLOCKS):
    """12-timerssummer fra start, som om_blocks i oppdateringsskriptet: blokk i dekker timene etter start+12i til og
    med start+12(i+1), og er None hvis noen av de 12 timene mangler. Tomme blokker til slutt kuttes (minst 12 beholdes)."""
    by = dict(zip(times, vals))
    out = []
    for i in range(n):
        hrs = [by.get(start + timedelta(hours=12 * i + h)) for h in range(1, 13)]
        out.append(round(sum(hrs), 1) if all(v is not None for v in hrs) else None)
    while len(out) > 12 and out[-1] is None:
        out.pop()
    return out


def fetch_ensemble(pts, start):
    """ECMWF-ensemblet for punktene, som 12-timersblokker per medlem regnet fra start."""
    end = start + timedelta(hours=12 * ENS_BLOCKS)
    res = {'fetched': iso(datetime.now(UTC).replace(microsecond=0)), 'via': 'GitHub Actions' if os.environ.get('GITHUB_ACTIONS') else 'manuelt',
           'api': 'kunde' if KEY else 'gratis', 'start': q(start), 'end': q(end), 'blocks': ENS_BLOCKS, 'model': 'ecmwf_ifs025',
           'meta': {}, 'errors': [], 'points': {}}
    host, key = EHOST, KEY
    for i in range(0, len(pts), ENS_CHUNK):
        chunk = pts[i:i + ENS_CHUNK]
        def url():
            return (f'https://{host}/v1/ensemble?latitude=' + ','.join(str(p[1]) for p in chunk)
                    + '&longitude=' + ','.join(str(p[2]) for p in chunk)
                    + '&elevation=' + ','.join(str(p[3]) if p[3] else 'nan' for p in chunk)
                    + '&hourly=snowfall&models=ecmwf_ifs025'
                    + f'&start_hour={q(start)}&end_hour={q(end)}&timezone=UTC'
                    + (f'&apikey={key}' if key else ''))
        try:
            try:
                raw = get(url())
            except RuntimeError as e:
                if not (key and str(e).startswith('HTTP 403')):
                    raise
                host, key = 'ensemble-api.open-meteo.com', ''  # abonnementet dekker ikke ensemblet: den åpne serveren
                res['api'] = 'gratis (abonnementet dekker ikke ensemble-API-et)'
                raw = get(url())
            d = json.loads(raw)
            d = d if isinstance(d, list) else [d]
            if len(d) != len(chunk):
                raise RuntimeError(f'fikk {len(d)} svar for {len(chunk)} punkter')
            for p, x in zip(chunk, d):
                h = x['hourly']
                times = [datetime.strptime(t, '%Y-%m-%dT%H:%M').replace(tzinfo=UTC) for t in h['time']]
                mem = [k for k in h if k.startswith('snowfall')]
                if mem:
                    res['points'][p[0]] = {'lat': p[1], 'lon': p[2], 'elev': p[3], 'b': [blocks12(times, h[k], start) for k in mem]}
        except Exception as e:
            res['errors'].append(safe(f'ensemble, punkt {i + 1}–{i + len(chunk)}: {e}')[:300])
        time.sleep(2)
    try:
        m = json.loads(get('https://api.open-meteo.com/data/ecmwf_ifs025_ensemble/static/meta.json', timeout=30))
        res['meta']['ecmwf_ifs025_ensemble'] = m['last_run_initialisation_time']
    except Exception:
        res['meta']['ecmwf_ifs025_ensemble'] = None
    return res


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


def find_req(data_dir):
    """omReq fra den nyeste modellkjøringen i mruns.json som har det, ellers fra latest.json."""
    def load(name):
        try:
            with open(os.path.join(data_dir, name), encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return None
    mruns = load('mruns.json')
    latest = load('latest.json')
    docs = sorted((x for x in mruns if isinstance(x, dict)), key=lambda x: str(x.get('end')), reverse=True) if isinstance(mruns, list) else []
    for d in docs + [latest if isinstance(latest, dict) else {}]:
        r = d.get('omReq')
        if isinstance(r, dict) and r.get('models') and r.get('pts'):
            return r
    return None


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    src, out = argv
    req = find_req(src)
    if not req:
        print(json.dumps({'status': f'FEIL: fant ikke omReq i {src}/mruns.json eller {src}/latest.json'}, ensure_ascii=False))
        return 1

    now = datetime.now(UTC).replace(microsecond=0)
    start = last_t0(now)
    end = start + timedelta(hours=SPAN_H)
    models = [m[0] for m in req['models']]
    pts = req['pts']  # [nøkkel, bredde, lengde, høyde (None = uten høydejustering)]
    res = {'fetched': iso(now), 'via': 'GitHub Actions' if os.environ.get('GITHUB_ACTIONS') else 'manuelt',
           'api': 'kunde' if KEY else 'gratis',
           'start': q(start), 'end': q(end), 'models': models, 'meta': {}, 'errors': [], 'time': None, 'points': {}}

    for i in range(0, len(pts), CHUNK):
        chunk = pts[i:i + CHUNK]
        url = (f'https://{HOST}/v1/forecast?latitude=' + ','.join(str(p[1]) for p in chunk)
               + '&longitude=' + ','.join(str(p[2]) for p in chunk)
               + '&elevation=' + ','.join(str(p[3]) if p[3] else 'nan' for p in chunk)
               + '&hourly=snowfall&models=' + ','.join(models)
               + f'&start_hour={q(start)}&end_hour={q(end)}&timezone=UTC'
               + (f'&apikey={KEY}' if KEY else ''))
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
            res['errors'].append(safe(f'punkt {i + 1}–{i + len(chunk)}: {e}')[:300])
        time.sleep(2)

    for _, meta in req['models']:
        try:
            m = json.loads(get(f'https://api.open-meteo.com/data/{meta}/static/meta.json', timeout=30))
            res['meta'][meta] = m['last_run_initialisation_time']
        except Exception:
            res['meta'][meta] = None

    status = 'ok' if res['points'] and not res['errors'] else ('delvis' if res['points'] else 'FEIL: ingen punkter fikk data')
    print(json.dumps({'status': status, 'fetched': res['fetched'], 'via': res['via'], 'api': res['api'], 'start': res['start'], 'end': res['end'],
                      'points': f"{len(res['points'])}/{len(pts)}", 'errors': res['errors']}, ensure_ascii=False))
    if not res['points']:
        return 1
    folder = os.path.dirname(os.path.abspath(out))
    os.makedirs(folder, exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, separators=(',', ':'))

    ens = fetch_ensemble(pts, start)
    estatus = 'ok' if ens['points'] and not ens['errors'] else ('delvis' if ens['points'] else 'FEIL: ingen punkter fikk data')
    print(json.dumps({'ensemble': estatus, 'start': ens['start'], 'points': f"{len(ens['points'])}/{len(pts)}",
                      'members': max((len(v['b']) for v in ens['points'].values()), default=0), 'errors': ens['errors']}, ensure_ascii=False))
    if ens['points']:
        with open(os.path.join(folder, 'ensemble.json'), 'w', encoding='utf-8') as f:
            json.dump(ens, f, ensure_ascii=False, separators=(',', ':'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
