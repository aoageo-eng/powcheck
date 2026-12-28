#!/usr/bin/env python3
"""PowCheck: fyller databasen for «Meldt mot kom» (data/arkiv/kjoringer/) med kjøringene fra før databasen fantes.

Bruk (fra roten av en full klon av repoet, ikke --depth 1):  python3 tools/fasit_backfill.py [--ingen-nett] [--etter ÅÅÅÅ-MM-DDTHH]
Med --etter skrives bare kjøringene etter det tidspunktet. Postene fra før blir stående urørt: SLF gir bare de siste 7 døgnene, så
nysnøanslaget i eldre poster ville ellers gått tapt.

Kildene, i denne rekkefølgen:
  1. data/arkiv/ÅÅÅÅ-MM.json og data/arkiv/modeller/ÅÅÅÅ-MM.json: varslene (døgn 1–5 og 10) og fasiten (netto endring)
     for hver kjøring siden 22. november 2026.
  2. Git-historikken til data/mruns.json, data/latest.json og data/runs.json: hver publisert kjøring siden 6. desember
     2026 med alle modellenes 12-timersblokker (døgn 1–14), snow-forecast.com sine perioder og målestasjonene.
  3. Grenen om-cache (ensemble.json): ECMWF-ensemblets medlemmer for den siste kjøringen.
  4. Stasjonenes egen historikk: GeoSphere TAWES for hele perioden og SLF for de siste 7 døgnene, til nysnøanslaget (n24).
Tall som finnes i flere kilder, sammenlignes, og avvik skrives ut. Døgnsummer, modellmedianen og ensemblets persentiler
regnes på samme måte som i tools/snokart_fetch.py. En post som skriptet selv har lagret (uten «etterfylt»), endres ikke.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publish_snow as ps  # noqa: E402

UTC, OSLO = timezone.utc, ZoneInfo('Europe/Oslo')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
DAYS = ps.DAYS
LEADS = (1, 2, 3, 4, 5, 10)
NOW = datetime.now(UTC).replace(microsecond=0)
OFFLINE = '--ingen-nett' in sys.argv
ETTER = sys.argv[sys.argv.index('--etter') + 1] if '--etter' in sys.argv else ''
HDR = {'User-Agent': 'Mozilla/5.0 (compatible; PowCheck/1.0; backfill of snow verification archive)'}


def iso(dt): return dt.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
def pt(s):
    dt = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


# ---------- Stedene (fra skriptet) ----------
SRC = open(os.path.join(ROOT, 'tools', 'snokart_fetch.py'), encoding='utf-8').read()
PLTXT = re.search(r'PL = \[dict\(zip\(.*?\"\"\"\n(.*?)\"\"\"', SRC, re.S).group(1)
PL = [dict(zip('key name lat lon sf ots mys st cc'.split(), l.split('|'))) for l in PLTXT.strip().split('\n')]
for p in PL: p['lat'], p['lon'] = float(p['lat']), float(p['lon'])
PLMAP = {p['key']: [p['name'], p['cc'], p['lat'], p['lon']] for p in PL}
POS = {p['key']: p for p in PL}
def km2(a, b, c, d): return ((a - c) * 111.2) ** 2 + ((b - d) * 111.2 * 0.69) ** 2
OM_FROM, OM_PTS = {}, []  # som i skriptet: steder innen 8 km fra et større sted deler modelldata
for p in PL:
    r = next((q for q in OM_PTS if km2(p['lat'], p['lon'], q['lat'], q['lon']) <= 64), None)
    if r: OM_FROM[p['key']] = r['key']
    else: OM_PTS.append(p)


# ---------- Samme regnestykker som i skriptet ----------
def day_sum(b, d):
    if not b or len(b) < 2 * d: return None
    x, y = b[2 * d - 2], b[2 * d - 1]
    return None if x is None or y is None else round(x + y, 1)
def med3(xs):
    xs = sorted(xs); n = len(xs)
    if n < 3: return None
    return round(xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2, 1)
def pctl(xs, f):
    xs = sorted(xs); i = (len(xs) - 1) * f; lo = int(i); hi = min(lo + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (i - lo), 1)
SF_END = {'AM': 12, 'PM': 18, 'night': 30}
def sf_day(s, d, T0):
    if not s or not isinstance(s.get('p'), list): return None
    ends = []
    for q in s['p']:
        try:
            e = datetime.strptime(str(q['d'])[:10], '%Y-%m-%d').replace(tzinfo=OSLO) + timedelta(hours=SF_END.get(q.get('p'), 18))
            ends.append((e, float(q.get('cm') or 0)))
        except Exception: continue
    if not ends: return None
    a = T0 + timedelta(hours=24 * (d - 1) + (3 if d > 1 else 0)); b = T0 + timedelta(hours=24 * d + 3)
    if max(e for e, _ in ends) < b - timedelta(hours=9): return None
    return round(sum(c for e, c in ends if a < e <= b), 1)
def med(xs):
    xs = sorted(xs); n = len(xs)
    return (xs[(n - 1) // 2] + xs[n // 2]) / 2
def new_snow(s, tn, hours=24, step=1.0, max_drop=5.0):
    x = []
    for i in range(hours + 1):
        g = tn - timedelta(hours=hours - i)
        xs = [v for t, v in s if abs((t - g).total_seconds()) <= 1800]
        x.append(med(xs) if xs else None)
    if x[0] is None or x[-1] is None or sum(v is None for v in x) > 3: return None
    for i in range(1, len(x) - 1):
        if x[i] is None:
            j = next(k for k in range(i + 1, len(x)) if x[k] is not None)
            x[i] = x[i - 1] + (x[j] - x[i - 1]) / (j - i + 1)
    y = [med(x[max(0, i - 1):i + 2]) for i in range(len(x))]
    ref, tot, frozen = y[0], 0.0, False
    for prev, v in zip(y, y[1:]):
        if v > ref + step: tot, ref, frozen = tot + v - ref, v, False
        elif v < ref and not frozen:
            if prev - v > max_drop: frozen = True
            else: ref = v
    return tot
def despike(s, jump=15, agree=5):
    s = sorted(s); keep = []
    for i, (t, v) in enumerate(s):
        if 0 < i < len(s) - 1 and abs(v - s[i - 1][1]) > jump and abs(v - s[i + 1][1]) > jump and abs(s[i - 1][1] - s[i + 1][1]) <= agree:
            continue
        keep.append((t, v))
    return keep
def n24_at(series, T0, d24):
    """Nysnøanslaget ved T0 slik skriptet regner det (siste måling høyst 3 t før T0, aldri under netto økning)."""
    s = [x for x in series if x[0] <= T0]
    if not s or T0 - s[-1][0] > timedelta(hours=3): return None
    tn = s[-1][0]
    n = new_snow([x for x in s if tn - timedelta(hours=24, minutes=30) <= x[0] <= tn], tn)
    return None if n is None else round(max(n, d24 or 0), 1)
def arr14(vals, leads=LEADS):
    out = [None] * DAYS
    for d, v in zip(leads, vals or []):
        if d <= DAYS: out[d - 1] = v
    return out


# ---------- 1–2: arkivet og git-historikken ----------
def git(*a):
    return subprocess.run(['git', '-C', ROOT, *a], capture_output=True, check=True).stdout
def at_commit(sha, path):
    try: return json.loads(git('show', f'{sha}:{path}'))
    except Exception: return None

RUN, MOD, MRUN, LATEST = {}, {}, {}, {}
for mon in (ps.load(os.path.join(DATA, 'arkiv', 'index.json'), {}) or {}).get('maaneder', []):
    for x in ps.load(os.path.join(DATA, 'arkiv', mon + '.json'), []) or []: RUN[x['end']] = x
    for x in ps.load(os.path.join(DATA, 'arkiv', 'modeller', mon + '.json'), []) or []: MOD[x['end']] = x
shas = git('log', '--reverse', '--format=%H', 'main', '--', 'data/latest.json', 'data/mruns.json').decode().split()
for sha in shas:  # eldste først: nyere utgaver av samme kjøring vinner
    lt = at_commit(sha, 'data/latest.json')
    if isinstance(lt, dict) and lt.get('windowStart'): LATEST[lt['windowStart']] = lt
    for m in at_commit(sha, 'data/mruns.json') or []:
        t = isinstance(m, dict) and (m.get('t0') or m.get('end'))
        if t and isinstance(m.get('om'), dict): MRUN[t] = m
    for r in at_commit(sha, 'data/runs.json') or []:
        if isinstance(r, dict) and r.get('end') and r['end'] not in RUN: RUN[r['end']] = r
print(f'kilder: arkivet {len(RUN)} kjøringer, modellarkivet {len(MOD)}, git: {len(shas)} commits, mruns {len(MRUN)}, latest {len(LATEST)}')


# ---------- 3: ensemblet for siste kjøring fra om-cache ----------
ENS = {}
if not OFFLINE:
    try:
        rot = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # leses med git, så det virker også med privat repo
        subprocess.run(['git', '-C', rot, 'fetch', '-q', '--depth', '1', 'origin', '+om-cache:refs/powcheck/om-cache'], check=True, capture_output=True, timeout=120)
        ec = json.loads(subprocess.run(['git', '-C', rot, 'show', 'refs/powcheck/om-cache:ensemble.json'], check=True, capture_output=True, timeout=30).stdout)
        t0 = iso(pt(ec['start'] + ':00Z'))
        e14 = {}
        for key, ep in (ec.get('points') or {}).items():
            members = ep.get('b') or []
            d14 = [[v for v in (day_sum(b, dd) for b in members) if v is not None] for dd in range(1, DAYS + 1)]
            e14[key] = {a: [pctl(xs, f) if xs and len(xs) >= 0.8 * len(members) else None for xs in d14] for a, f in (('e10', .1), ('e', .5), ('e90', .9))}
        for k, r in OM_FROM.items(): e14[k] = e14.get(r)
        ENS[t0] = e14
        print(f'ensemblet: {t0}, {len(e14)} steder')
    except Exception as e:
        print('ensemblet: ikke hentet:', e)


# ---------- Bygg postene ----------
def trim(xs):
    xs = list(xs or [])
    while xs and xs[-1] is None: xs.pop()
    return xs
mism = {'m': 0, 's': 0, 'e': 0, 'om': 0, 'd24': 0}
checked = {'m': 0, 's': 0, 'e': 0, 'om': 0, 'd24': 0}
def check(kind, a, b):
    if a is None or b is None: return
    checked[kind] += 1
    if abs(a - b) > 0.051:
        mism[kind] += 1
        if mism[kind] <= 5: print(f'  avvik {kind}: {a} mot {b}')

recs = {}
for t0 in sorted(set(RUN) | set(MRUN) | set(LATEST)):
    T0 = pt(t0)
    run, mrun, mod, lt = RUN.get(t0), MRUN.get(t0), MOD.get(t0), LATEST.get(t0)
    used = [n for n, x in (('arkivet', run), ('mruns.json', mrun), ('modellarkivet', mod if not mrun else None), ('latest.json', lt)) if x]
    rec = {'v': 2, 't0': t0, 'run': 'morgen' if T0.astimezone(OSLO).hour < 12 else 'kveld', 'days': DAYS,
           'etterfylt': {'tid': iso(NOW), 'kilder': used}, 'init': (mrun or mod or {}).get('init') or {}, 'pl': PLMAP,
           'fc': {}, 'obs': {}, 'st': {}}
    places = (lt or {}).get('places') or {}
    for p in PL:
        k = p['key']
        rf = ((run or {}).get('fc') or {}).get(k) or {}
        f = {}
        if mrun:
            om = {m: (per or {}).get(k) for m, per in mrun['om'].items()}
            f['om'] = {m: trim(day_sum(b, d) for d in range(1, DAYS + 1)) for m, b in om.items() if b}
            f['m'] = trim(med3([v for v in (day_sum(b, d) for b in om.values() if b) if v is not None]) for d in range(1, DAYS + 1))
            if mod:
                for m, per in (mod.get('d') or {}).items():
                    old, new = (per or {}).get(k) or [], f['om'].get(m) or []
                    for i, d in enumerate(LEADS):
                        check('om', old[i] if i < len(old) else None, new[d - 1] if d <= len(new) else None)
            for i, d in enumerate(LEADS):
                check('m', (rf.get('m') or [None] * 6)[i], f['m'][d - 1] if len(f['m']) >= d else None)
        else:
            if mod: f['om'] = {m: trim(arr14((per or {}).get(k))) for m, per in (mod.get('d') or {}).items() if (per or {}).get(k)}
            if rf.get('m'): f['m'] = trim(arr14(rf['m']))
        e14 = (ENS.get(t0) or {}).get(k)
        if e14:
            for i, d in enumerate(LEADS): check('e', (rf.get('e') or [None] * 6)[i], e14['e'][d - 1])
            f.update({a: trim(e14[a]) for a in ('e', 'e10', 'e90')})
        elif rf.get('e'):
            f['e'] = trim(arr14(rf['e']))
        sfp = (places.get(k) or {}).get('sf')
        s_new = [sf_day(sfp, d, T0) for d in range(1, DAYS + 1)] if sfp else None
        s_old = arr14(rf.get('s')) if rf.get('s') else None
        if s_new and s_old:
            bad0 = mism['s']
            for d in LEADS: check('s', s_old[d - 1], s_new[d - 1])
            f['s'] = trim(s_new if mism['s'] == bad0 else s_old)
        elif s_new or s_old:
            f['s'] = trim(s_new or s_old)
        if rf.get('g'): f['g'] = trim(rf['g'])
        f['om'] = {m: v for m, v in (f.get('om') or {}).items() if v}
        f = {a: v for a, v in f.items() if v}
        if f: rec['fc'][k] = f
        # Fasiten: målestasjonen fra latest.json, ellers tallene i arkivet
        o = (places.get(k) or {}).get('obs')
        tr = ((run or {}).get('tr') or {}).get(k) or {}
        hs = ((run or {}).get('hs') or {}).get(k)
        if isinstance(o, dict) and o.get('hs') is not None:
            st = next((s for s in (lt.get('stations') or []) if s.get('src') == o.get('src') and str(s.get('id')) == str(o.get('sid'))), None)
            rec['obs'][k] = {'sid': f'{ps.SKEY.get(o.get("src"), o.get("src"))}:{o.get("sid")}', 'src': o.get('src'), 'st': o.get('station'),
                             'elev': o.get('elev'), 'km': round(km2(p['lat'], p['lon'], st['lat'], st['lon']) ** 0.5, 1) if st else None,
                             't': o.get('t'), 'hs': o.get('hs'), 'd24': o.get('d24'), 'n24': o.get('n24')}
            check('d24', tr.get('obs'), o.get('d24'))
        elif tr.get('obs') is not None or hs is not None:
            rec['obs'][k] = {'sid': None, 'src': None, 'st': None, 'elev': None, 'km': None, 't': None, 'hs': hs, 'd24': tr.get('obs'), 'n24': None}
    for s in (lt or {}).get('stations') or []:
        rec['st'][f'{ps.SKEY.get(s.get("src"), s.get("src"))}:{s.get("id")}'] = {a: s[a] for a in ('t', 'hs', 'd24', 'n24') if s.get(a) is not None}
    recs[t0] = rec
print('kontroller (avvik/sammenlignet):', {k: f'{mism[k]}/{checked[k]}' for k in checked})


# ---------- 4: nysnøanslaget fra stasjonenes historikk ----------
def get(url, timeout=120):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=timeout) as r: return r.read()
        except Exception as e:
            last = e; time.sleep(5 * (i + 1))
    raise last
SER = {}
if not OFFLINE:
    first, last = min(pt(t) for t in recs), max(pt(t) for t in recs)
    taw = sorted({sid.split(':', 1)[1] for r in recs.values() for sid in list(r['st']) + [o['sid'] for o in r['obs'].values() if o.get('sid')]
                  if sid and sid.startswith('tawes:')})
    for i in range(0, len(taw), 10):
        ids = taw[i:i + 10]
        try:
            d = json.loads(get('https://dataset.api.hub.geosphere.at/v1/station/historical/tawes-v1-10min?parameters=SCHNEE&station_ids='
                               + ','.join(ids) + f'&start={(first - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")}&end={last.strftime("%Y-%m-%dT%H:%M")}'))
            ts = [pt(t) for t in d['timestamps']]
            for ft in d['features']:
                ser = [(t, v) for t, v in zip(ts, ft['properties']['parameters']['SCHNEE']['data']) if v is not None]
                if ser: SER[f'tawes:{ft["properties"]["station"]}'] = despike(ser)
        except Exception as e:
            print('TAWES', ids, 'feilet:', e)
    slf = sorted({o['sid'].split(':', 1)[1] for r in recs.values() for o in r['obs'].values() if (o.get('sid') or '').startswith('slf:')})
    def slf_job(code):
        try:
            d = json.loads(get(f'https://measurement-api.slf.ch/public/api/imis/station/{code}/measurements?period_in_days=7'))
            return code, despike([(pt(r['measure_date']), float(r['HS'])) for r in d if r.get('HS') is not None])
        except Exception as e:
            print('SLF', code, 'feilet:', e); return code, None
    with ThreadPoolExecutor(3) as ex:
        for code, ser in ex.map(slf_job, slf):
            if ser: SER[f'slf:{code}'] = ser
    print(f'historikk: {sum(k.startswith("tawes:") for k in SER)} TAWES-stasjoner, {sum(k.startswith("slf:") for k in SER)} SLF-stasjoner')
def d24_at(series, T0):
    s = [x for x in series if x[0] <= T0]
    if not s or T0 - s[-1][0] > timedelta(hours=3): return None
    tn, hn = s[-1]
    b = min(series, key=lambda x: abs(x[0] - (tn - timedelta(hours=24))))
    return round(hn - b[1], 1) if abs(b[0] - (tn - timedelta(hours=24))) <= timedelta(hours=1) else None
# Stasjonen bak fasiten ble ikke lagret før 6. desember. Stedet får stasjonen fra den første kjøringen som har den, men
# bare når stasjonens egen historikk gir nøyaktig samme netto endring som ble publisert den gangen.
first_sid = {}
for t0 in sorted(recs):
    for k, o in recs[t0]['obs'].items():
        if o.get('sid') and k not in first_sid: first_sid[k] = {a: o.get(a) for a in ('sid', 'src', 'st', 'elev', 'km')}
linked = 0
for t0, rec in recs.items():
    for k, o in rec['obs'].items():
        c = first_sid.get(k)
        if o.get('sid') or o.get('d24') is None or not c or c['sid'] not in SER: continue
        d = d24_at(SER[c['sid']], pt(t0))
        if d is not None and abs(d - o['d24']) <= 0.05:
            o.update(c); linked += 1
            rec['etterfylt']['stasjon'] = 'stasjonen fra første kjøring med stasjon, bekreftet av samme netto endring i stasjonens historikk'
print('stasjon koblet til eldre fasit:', linked)
filled = 0
for t0, rec in recs.items():
    T0, here = pt(t0), 0
    for k, o in rec['obs'].items():
        ser = SER.get(o.get('sid') or '')
        if ser and o.get('n24') is None:
            n = n24_at(ser, T0, o.get('d24'))
            if n is not None: o['n24'] = n; here += 1
    for sid, v in rec['st'].items():
        if sid in SER and 'n24' not in v:
            n = n24_at(SER[sid], T0, v.get('d24'))
            if n is not None: v['n24'] = n; here += 1
    if here: rec['etterfylt']['n24'] = 'regnet ut av stasjonens historikk (GeoSphere TAWES, SLF siste 7 døgn)'
    filled += here
print('nysnøanslag fylt inn:', filled)


# ---------- Skriv postene (ikke over poster skriptet har lagret selv) ----------
for t0 in sorted(LATEST): ps.save_stations(DATA, LATEST[t0])  # arkiv/stasjoner.json: alle stasjonene som har vært med
written = kept = 0
for t0, rec in sorted(recs.items()):
    if t0[:13] <= ETTER: continue
    path = ps.rec_path(DATA, t0)
    old = ps.load(path)
    if isinstance(old, dict) and not old.get('etterfylt'):
        kept += 1; continue
    written += ps.dump_changed(path, rec)
print(f'poster: {len(recs)}, skrevet {written}, beholdt (lagret av skriptet) {kept}')
print('fasit:', ps.build_fasit(DATA, ps.load_records(DATA)))
