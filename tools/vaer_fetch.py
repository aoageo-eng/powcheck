#!/usr/bin/env python3
"""PowCheck: henter vind og temperatur i fjellhøyde for alle stedene i Norge og Alpene.

Bruk: python3 tools/vaer_fetch.py DATAMAPPE        (for eksempel data)

Kjøres av jobben «vind» i .github/workflows/norge.yml, parallelt med tools/norge_fetch.py, altså ved hver planlagte
oppdatering, og når dette skriptet endres. Norge-kartet bruker resultatet til vindpilene, og begge sidene bruker det
til notisen om hva vinden og temperaturen betyr for snøen (assets/vaer.js).

Kilde: snittet av ECMWF-ensemblet (51 medlemmer, 0,25°) og GFS-ensemblet (31 medlemmer, 0,5°) fra Open-Meteo.
Vind og temperatur hentes på trykkflater (fri luft) og regnes om til fjellhøyde, ikke fra modellenes vind 10 m over
bakken: globale modeller har så glattet terreng at 10 m-vinden deres blir altfor svak i fjellet. Mot målingene på 66 av
SLFs ryggstasjoner 17.–23. desember 2026 ga 10 m-vinden i ECMWF-ensemblet 24 % av målt styrke når det blåste minst
5 m/s, mens dette skriptets metode i stasjonens høyde ga 98 %, med retningen innen 45° i 78 % av timene. Temperaturen
hadde et typisk avvik (median) på 0,8 °C. Ryggstasjonene ligger i åpent terreng, så i le og i skog blåser det mindre.

For hvert sted regnes vinden i øvre del av skiterrenget og temperaturen i høyden snøen regnes for:
  Norge   vind 300 m over høyden i STEDER (omtrent ved toppene), temperatur i høyden i STEDER
  Alpene  vind midt mellom midten og toppen av anlegget, temperatur midt i anlegget (høydene fra snow-forecast.com)

Filer: DATAMAPPE/norge/vaer.json og DATAMAPPE/vaer.json (Alpene), med samme oppsett:
  t0      kjøretidspunktet (kl. 07 eller 19 norsk tid), back = antall 12-timersblokker før t0
  places  per sted: zw og zt (høyden for vind og temperatur, moh.) og lister med én verdi per 12-timersblokk, eldste
          først. Blokk i dekker timene etter t0 + 12·(i - back) timer, til og med 12 timer senere, som snøblokkene.
          w   sterkeste timesvind (m/s)            d   vindretningen da det blåste mest (grader, dit vinden kommer fra)
          lo  laveste og hi høyeste temperatur     p   nedbør (mm)     tp  temperaturen mens nedbøren faller (null: opphold)
          fl  frysenivået mens nedbøren faller, moh. (bare Norge; Alpe-siden bruker frysenivået fra snow-forecast.com)
Ensemble-API-et er åpent uten nøkkel, som for snøensemblet, så skriptet bruker ikke den betalte nøkkelen. Mangler en hel
region, skrives ikke filen: forrige resultat blir stående, og sidene bruker det til det er 36 timer eldre enn snødataene.
Får ingen av regionene data, avslutter skriptet med kode 1.
"""
import json
import math
import os
import sys
import time
from datetime import datetime, timedelta, timezone

from fetch_openmeteo import find_req
from norge_fetch import STEDER, dump, get, iso, last_t0, load, q

UTC = timezone.utc
BACK, AHEAD = 14, 14            # 12-timersblokker før og etter t0 (7 døgn hver vei)
CHUNK, PAUSE = 25, 12.0         # punkter per forespørsel, og pause mellom dem (den åpne serveren tåler 600 kall i minuttet)
WIND_UP = 300                   # Norge: vinden regnes så mange meter over høyden i STEDER
LEVELS = {'norge': (1000, 925, 850, 700), 'alpene': (925, 850, 700)}  # trykkflater (hPa) som omslutter skiterrenget
OUT = {'norge': ('w', 'd', 'lo', 'hi', 'p', 'tp', 'fl'), 'alpene': ('w', 'd', 'lo', 'hi', 'p', 'tp')}  # listene i filene
FIELDS = ('geopotential_height', 'wind_speed', 'wind_direction', 'temperature')
URL = 'https://ensemble-api.open-meteo.com/v1/ensemble'
MODELS = ('ecmwf_ifs025_ensemble_mean', 'ncep_gefs05_ensemble_mean')


def places_norway():
    """[nøkkel, bredde, lengde, høyde for vind, høyde for temperatur]"""
    return [[s[0], s[3], s[4], s[5] + WIND_UP, s[5]] for s in STEDER]


def places_alps(data):
    """Stedene i latest.json. Koordinatene er punktene modellene regnes for (omReq); steder innen 8 km deler punkt."""
    pts = {p[0]: p for p in (find_req(data) or {}).get('pts', [])}
    out = []
    for key, p in ((load(os.path.join(data, 'latest.json'), None) or {}).get('places') or {}).items():
        pt = pts.get(p.get('omFrom') or key)
        if not pt:
            continue
        sf = p.get('sf') or {}
        mid = p.get('omElev') or sf.get('mid') or pt[3]
        if not mid:
            continue
        top = sf.get('top') or mid + 800
        out.append([key, pt[1], pt[2], round((mid + max(top, mid)) / 2), round(mid)])
    return out


def to_vec(speed, deg):
    r = math.radians(deg)
    return speed * math.sin(r), speed * math.cos(r)


def to_deg(x, y):
    return math.degrees(math.atan2(x, y)) % 360


def at_height(rows, z):
    """Vind og temperatur i høyden z fra trykkflatene [(høyde, vind, retning, temperatur)], lineært i høyden.
    Gir (vindstyrke, x, y, temperatur), der x og y peker dit vinden kommer fra. Over øverste flate brukes den."""
    rows = sorted(r for r in rows if None not in r)
    if not rows:
        return None
    lo = max((r for r in rows if r[0] <= z), default=rows[0], key=lambda r: r[0])
    hi = min((r for r in rows if r[0] >= z), default=rows[-1], key=lambda r: r[0])
    f = 0.0 if hi[0] == lo[0] else (z - lo[0]) / (hi[0] - lo[0])
    a, b = to_vec(lo[1], lo[2]), to_vec(hi[1], hi[2])
    return (lo[1] + (hi[1] - lo[1]) * f, a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, lo[3] + (hi[3] - lo[3]) * f)


def freezing(rows):
    """Høyden (moh.) der temperaturen er 0 °C: den øverste overgangen fra kuldegrader ned til plussgrader. Er det kaldt
    helt ned til nederste trykkflate eller mildt helt opp, forlenges temperaturen med 6,5 °C per 1000 m."""
    rows = sorted(r for r in rows if None not in r)
    if not rows:
        return None
    for lo, hi in zip(reversed(rows[:-1]), reversed(rows[1:])):
        if hi[3] <= 0 < lo[3]:
            return lo[0] + (hi[0] - lo[0]) * lo[3] / (lo[3] - hi[3])
    edge = rows[-1] if rows[-1][3] > 0 else rows[0]
    return edge[0] + edge[3] / 0.0065


def hours(h, levels, zw, zt):
    """Snittet av de to ensemblene time for time: {tid: (vind, x, y, temperatur, nedbør, frysenivå)}"""
    out = {}
    for i, t in enumerate(h['time']):
        wind, temp, rain, zero = [], [], [], []
        for m in MODELS:
            col = lambda name: (h.get(f'{name}_{m}') or [None] * (i + 1))[i]
            rows = [tuple(col(f'{f}_{lv}hPa') for f in FIELDS) for lv in levels]
            w, tt = at_height(rows, zw), at_height(rows, zt)
            if w and tt:
                wind.append(w[:3])
                temp.append(tt[3])
                zero.append(freezing(rows))
            if col('precipitation') is not None:
                rain.append(col('precipitation'))
        if wind:
            n = len(wind)
            out[datetime.strptime(t, '%Y-%m-%dT%H:%M').replace(tzinfo=UTC)] = (
                sum(w[0] for w in wind) / n, sum(w[1] for w in wind) / n, sum(w[2] for w in wind) / n,
                sum(temp) / n, sum(rain) / len(rain) if rain else 0.0, sum(zero) / n)
    return out


def summary(by, t0):
    """12-timersblokkene for ett sted (se øverst). Blokker med under 10 av 12 timer blir null."""
    out = {k: [] for k in OUT['norge']}
    for i in range(-BACK, AHEAD):
        hs = [by[t] for t in (t0 + timedelta(hours=12 * i + h) for h in range(1, 13)) if t in by]
        if len(hs) < 10:
            for k in out:
                out[k].append(None)
            continue
        # retningen vektes med vindstyrken i tredje potens, som er omtrent slik snøtransporten øker med vinden
        x = sum(h[0] ** 2 * h[1] for h in hs)
        y = sum(h[0] ** 2 * h[2] for h in hs)
        rain = sum(h[4] for h in hs)
        out['w'].append(round(max(h[0] for h in hs), 1))
        out['d'].append(round(to_deg(x, y)) % 360)
        out['lo'].append(round(min(h[3] for h in hs), 1))
        out['hi'].append(round(max(h[3] for h in hs), 1))
        out['p'].append(round(rain, 1))
        out['tp'].append(round(sum(h[3] * h[4] for h in hs) / rain, 1) if rain >= 0.3 else None)
        out['fl'].append(max(0, round(sum(h[5] * h[4] for h in hs) / rain / 10) * 10) if rain >= 0.3 else None)
    return out


def fetch(region, places, t0, errors):
    """Henter punktene i bolker og regner ut blokkene. Steder med samme koordinater hentes én gang."""
    levels = LEVELS[region]
    names = ['precipitation'] + [f'{f}_{lv}hPa' for lv in levels for f in FIELDS]
    pts = sorted({(p[1], p[2]) for p in places})
    start, end = t0 - timedelta(hours=12 * BACK - 1), t0 + timedelta(hours=12 * AHEAD)
    got = {}
    for i in range(0, len(pts), CHUNK):
        chunk = pts[i:i + CHUNK]
        if i:
            time.sleep(PAUSE)
        url = (URL + '?latitude=' + ','.join(str(p[0]) for p in chunk) + '&longitude=' + ','.join(str(p[1]) for p in chunk)
               + '&hourly=' + ','.join(names) + '&models=' + ','.join(MODELS)
               + f'&wind_speed_unit=ms&start_hour={q(start)}&end_hour={q(end)}&timezone=UTC')
        try:
            d = json.loads(get(url))
            d = d if isinstance(d, list) else [d]
            if len(d) != len(chunk):
                raise RuntimeError(f'fikk {len(d)} svar for {len(chunk)} punkter')
            got.update({p: x['hourly'] for p, x in zip(chunk, d)})
        except Exception as e:
            errors.append(f'{region}, punkt {i + 1}–{i + len(chunk)}: {e}'[:300])
    out = {}
    for key, la, lo, zw, zt in places:
        if (la, lo) in got:
            s = summary(hours(got[(la, lo)], levels, zw, zt), t0)
            if any(v is not None for v in s['w'][BACK:]):
                out[key] = {'zw': zw, 'zt': zt, **{k: s[k] for k in OUT[region]}}
    return out


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    data = argv[0]
    now = datetime.now(UTC).replace(microsecond=0)
    t0 = last_t0(now)
    ok = 0
    for region, places, path in (('norge', places_norway(), os.path.join(data, 'norge', 'vaer.json')),
                                 ('alpene', places_alps(data), os.path.join(data, 'vaer.json'))):
        errors = []
        if ok:
            time.sleep(PAUSE)
        got = fetch(region, places, t0, errors)
        if got:
            ok += 1
            dump(path, {'updated': iso(now), 't0': iso(t0), 'back': BACK, 'models': list(MODELS), 'places': got})
        status = 'ok' if len(got) == len(places) and not errors else 'delvis' if got else 'FEIL: ingen data'
        print(json.dumps({'region': region, 'status': status, 't0': iso(t0), 'steder': f'{len(got)}/{len(places)}', 'errors': errors[:4]}, ensure_ascii=False), flush=True)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
