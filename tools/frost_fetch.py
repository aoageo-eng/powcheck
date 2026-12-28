#!/usr/bin/env python3
"""PowCheck Norge: henter målt snødybde fra værstasjonene i Meteorologisk institutts åpne arkiv, Frost (https://frost.met.no).

Bruk: FROST_CLIENT_ID=… python3 tools/frost_fetch.py DATAMAPPE        (for eksempel data/norge)

Kjøres av GitHub Actions (.github/workflows/met.yml). Klient-ID-en er gratis og ligger bare i GitHub-hemmeligheten
FROST_CLIENT_ID. Uten den gjør skriptet ingenting, og siden viser ikke målinger. ID-en skrives aldri til fil eller logg.

Skriver DATAMAPPE/stasjoner.json: st = [id, navn, bredde, lengde, moh., cm, målt (UTC), endring 1 døgn, endring 3 døgn, kommune].
Tallene er som målt, uten avrunding eller justering. Bare målinger fra de siste 48 timene er med. Frost bruker −1 for bar eller
delvis bar mark (blir 0) og −3 når dybden ikke kunne måles (blir utelatt). Målinger med kvalitetskode over 4 er utelatt.
"""
import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from norge_fetch import HDR, UTC, dump, iso  # noqa: E402

HOST, ELEM, CHUNK, MAX_AGE_H = 'https://frost.met.no', 'surface_snow_thickness', 50, 48


def get(path, params, cid):
    hdr = dict(HDR, Authorization='Basic ' + base64.b64encode(f'{cid}:'.encode()).decode())
    url, last = f'{HOST}/{path}?{urllib.parse.urlencode(params)}', None
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=90) as r:
                return json.loads(r.read()).get('data') or []
        except urllib.error.HTTPError as e:
            if e.code in (404, 412):  # Frost svarer slik når ingen data passer
                return []
            last = f'HTTP {e.code}'
            if e.code not in (429, 500, 502, 503, 504):
                break
        except Exception as e:
            last = type(e).__name__
        time.sleep(10 * (i + 1))
    raise RuntimeError(last)


def parse(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(UTC)


def tid(ref, offset):
    """Tidspunktet målingen gjelder. Døgnverdiene har kl. 00 UTC som tidspunkt, og forskyvningen til kl. 06 UTC står for seg."""
    m = re.match(r'PT(\d+)H', offset or '')
    return parse(ref) + timedelta(hours=int(m.group(1)) if m else 0)


def depth(o):
    """Snødybden i cm, eller None når målingen ikke kan brukes."""
    v, q = o.get('value'), o.get('qualityCode')
    if v is None or (q is not None and q > 4) or o.get('unit') not in (None, 'cm'):
        return None
    return 0 if v == -1 else v if v >= 0 else None


def change(obs, t, v, hours):
    """Endring fra målingen nærmest `hours` timer før t, høyst tre timer unna."""
    c = [(abs((x - t).total_seconds() / 3600 + hours), w) for x, w in obs.items()]
    c = [a for a in c if a[0] <= 3]
    return round(v - min(c)[1], 1) if c else None


def main(argv, now=None):
    if len(argv) != 1:
        print(__doc__)
        return 2
    cid = os.environ.get('FROST_CLIENT_ID', '').strip()
    if not cid:
        print(json.dumps({'status': 'hoppet over: FROST_CLIENT_ID er ikke satt'}))
        return 0
    now = now or datetime.now(UTC).replace(microsecond=0)
    day = lambda d: d.strftime('%Y-%m-%d')
    series = get('observations/availableTimeSeries/v0.jsonld',
                 {'elements': ELEM, 'referencetime': f'{day(now - timedelta(days=3))}/{day(now + timedelta(days=1))}'}, cid)
    ids = sorted({x['sourceId'].split(':')[0] for x in series if x['sourceId'].startswith('SN')})
    meta, obs, errors = {}, {}, []
    for i in range(0, len(ids), CHUNK):
        part = ','.join(ids[i:i + CHUNK])
        try:
            for s in get('sources/v0.jsonld', {'ids': part}, cid):
                if s.get('countryCode') == 'NO' and (s.get('geometry') or {}).get('coordinates'):
                    meta[s['id']] = s
            for x in get('observations/v0.jsonld', {
                    'sources': part, 'elements': ELEM, 'timeresolutions': 'P1D,PT1H',
                    'referencetime': f'{iso(now - timedelta(days=5))}/{iso(now + timedelta(minutes=1))}'}, cid):
                for o in x.get('observations') or []:
                    v = depth(o)
                    if v is not None:
                        obs.setdefault(x['sourceId'].split(':')[0], {})[tid(x['referenceTime'], o.get('timeOffset'))] = v
        except Exception as e:
            errors.append(f'stasjon {i + 1}–{i + CHUNK}: {e}')
        time.sleep(1.1)
    st = []
    for k, by in obs.items():
        t, s = max(by), meta.get(k)
        if not s or now - t > timedelta(hours=MAX_AGE_H):
            continue
        lon, lat = s['geometry']['coordinates'][:2]
        st.append([k, s.get('name', k), round(lat, 4), round(lon, 4), s.get('masl'), by[t], iso(t),
                   change(by, t, by[t], 24), change(by, t, by[t], 72), s.get('municipality') or ''])
    if not st:
        print(json.dumps({'status': 'FEIL: ingen målinger', 'errors': errors[:5]}, ensure_ascii=False))
        return 1
    st.sort(key=lambda a: a[0])
    dump(os.path.join(argv[0], 'stasjoner.json'), {'updated': iso(now), 'st': st})
    print(json.dumps({'status': 'delvis' if errors else 'ok', 'stasjoner': len(st), 'errors': errors[:5]}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
