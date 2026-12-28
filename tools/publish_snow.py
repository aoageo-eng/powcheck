#!/usr/bin/env python3
"""PowCheck: legger snødata fra morgen- og kveldsoppdateringen inn i data/ for nettsiden.

Bruk: python3 tools/publish_snow.py KILDEMAPPE DATAMAPPE [--seed MAPPE ...]
  KILDEMAPPE  mappen oppdateringen skrev til (latest.json, run.json, mrun.json og arkiv.json)
  DATAMAPPE   data/ i repoet; latest.json, runs.json, mruns.json, version.json, arkiv/ og fasit/ skrives her
  --seed      valgfrie mapper med eksporterte runs- og mruns-dokumenter (JSON) som fyller på historikken

Kartet leser siste kjøring (latest.json), kjøringene for de siste 15 døgnene (runs.json, nyeste først, høyst 40)
og de siste 10 modellkjøringene (mruns.json).

Arkivet (DATAMAPPE/arkiv/) tar vare på hver kjøring for alltid:
  arkiv/kjoringer/ÅÅÅÅ-MM/ÅÅÅÅ-MM-DDTHH.json  databasen: én post per kjøring (arkiv.json fra skriptet), med varslene for
                               døgn 1–14 fra hver kilde og fasiten ved hver målestasjon (se README)
  arkiv/stasjoner.json         navn, kilde, posisjon og høyde for alle snøstasjonene som har vært med
  arkiv/ÅÅÅÅ-MM.json           kjøringene den måneden i det eldre formatet (som i runs.json, eldste først)
  arkiv/modeller/ÅÅÅÅ-MM.json  døgnsummene (cm) til hver Open-Meteo-modell for døgn 1–5 og 10 (eldre format)
  arkiv/index.json             månedene som finnes i det eldre formatet, og antall kjøringer
Måneden regnes i UTC etter kjøretidspunktet. En kjøring som finnes fra før, erstattes av den nyeste utgaven.

Fra databasen bygges filene siden «Meldt mot kom» leser (DATAMAPPE/fasit/), på nytt ved hver kjøring:
  fasit/index.json                  stedene med fasit, kildene og tidsrommet
  fasit/steder/STED/ÅÅÅÅ-MM.json    per sted og måned: fasiten for hvert døgn og hva hver kilde meldte 1–14 døgn før
  fasit/statistikk.json             summer for alle steder, per land, hele perioden og siste 30 døgn
Bare filer som er endret, skrives. Ingen tall i postene endres; statistikken er summer av dem. Døgn der snødybden ved
stasjonen har hoppet mer enn 120 cm (målefeil), er ikke med i fasiten.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

RUNS_DAYS, RUNS_MAX, MRUNS_MAX = 15, 40, 10
LEADS = (1, 2, 3, 4, 5, 10)
DAYS = 14                      # varslene i databasen: døgn 1–14
SNOW_CM, FA_CM = 5, 2          # snødøgn: minst 5 cm målt; falsk alarm: minst 5 cm meldt og under 2 cm målt
MAX_CM = 120                   # endrer snødybden seg mer enn dette på et døgn, er det en målefeil, og døgnet er ikke med i fasiten
OSLO = ZoneInfo('Europe/Oslo')
MODELS = [('ecmwf', 'ECMWF IFS 9 km'), ('aifs', 'ECMWF AIFS (KI)'), ('gfs', 'GFS'), ('icon', 'ICON global'),
          ('iconeu', 'ICON-EU 7 km'), ('icond2', 'ICON-D2 2 km'), ('gdps', 'GDPS (Canada)'), ('ch1', 'MeteoSwiss ICON-CH1 1 km'),
          ('ch2', 'MeteoSwiss ICON-CH2 2 km'), ('arpege', 'ARPEGE (Météo-France)'), ('ukmo', 'UK Met Office 10 km')]
SOURCES = ([('m', 'Modellmedianen'), ('e', 'ECMWF-ensemblet (median)'), ('s', 'snow-forecast.com')]
           + [('om:' + k, n) for k, n in MODELS])
COUNTRIES = {'CH': 'Sveits', 'AT': 'Østerrike', 'IT': 'Italia', 'FR': 'Frankrike', 'DE': 'Tyskland', 'SI': 'Slovenia'}


def load(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except ValueError:
        print(f'advarsel: {path} er ikke gyldig JSON og blir erstattet', file=sys.stderr)
        return default


def dump(path, obj):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, path)


def ts(s):
    return datetime.fromisoformat(str(s).replace('Z', '+00:00'))


def unwrap(d):
    """Eksporterte dokumenter kan ligge som {"id":…, "data":{…}}; selve dokumentet er da data."""
    return d['data'] if isinstance(d, dict) and isinstance(d.get('data'), dict) else d


def seed_docs(dirs):
    runs, mruns = [], []
    for root in dirs:
        for dp, _, files in os.walk(root):
            for fn in sorted(files):
                if not fn.endswith('.json'):
                    continue
                d = load(os.path.join(dp, fn))
                for x in (d if isinstance(d, list) else [d]):
                    x = unwrap(x)
                    if not isinstance(x, dict) or 'end' not in x:
                        continue
                    if 'om' in x:
                        mruns.append(x)
                    elif 'm' in x or 'hs' in x:
                        runs.append(x)
    return runs, mruns


def merge(*groups):
    """Slår sammen dokumenter etter sluttid; senere grupper vinner ved samme tidspunkt. Nyeste først."""
    by = {}
    for group in groups:
        for x in group:
            if isinstance(x, dict) and x.get('end'):
                by[x['end']] = x
    return sorted(by.values(), key=lambda x: ts(x['end']), reverse=True)


def day_sums(blocks, leads=LEADS):
    """Døgnsummer fra 12-timersblokker regnet fra kjøretidspunktet: døgn d er blokk 2d-1 og 2d."""
    out = []
    for d in leads:
        if not isinstance(blocks, list) or len(blocks) < 2 * d:
            out.append(None)
            continue
        x, y = blocks[2 * d - 2], blocks[2 * d - 1]
        out.append(None if x is None or y is None else round(x + y, 1))
    return out


def model_days(mrun, leads=LEADS):
    """Døgnsummene (cm) til hver modell for hvert sted, for døgn 1–5 og 10 etter kjøringen."""
    d = {}
    for model, per in (mrun.get('om') or {}).items():
        if not isinstance(per, dict):
            continue
        rows = {k: day_sums(b, leads) for k, b in per.items() if b}
        rows = {k: v for k, v in rows.items() if any(x is not None for x in v)}
        if rows:
            d[model] = rows
    return {'end': mrun.get('t0') or mrun.get('end'), 'init': mrun.get('init'), 'leads': list(leads), 'd': d}


def archive(out, runs, mruns):
    """Legger kjøringene inn i arkivet måned for måned og oppdaterer arkiv/index.json."""
    adir = os.path.join(out, 'arkiv')
    mdir = os.path.join(adir, 'modeller')
    os.makedirs(mdir, exist_ok=True)
    for folder, docs in ((adir, runs), (mdir, [model_days(m) for m in mruns if isinstance(m, dict)])):
        by_month = {}
        for x in docs:
            if isinstance(x, dict) and x.get('end'):
                by_month.setdefault(str(x['end'])[:7], []).append(x)
        for mon, xs in sorted(by_month.items()):
            path = os.path.join(folder, mon + '.json')
            old = load(path, []) or []
            dump(path, list(reversed(merge(old if isinstance(old, list) else [], xs))))  # eldste først
    months = sorted(fn[:-5] for fn in os.listdir(adir) if fn.endswith('.json') and fn[:4].isdigit())
    count = sum(len(load(os.path.join(adir, m + '.json'), []) or []) for m in months)
    dump(os.path.join(adir, 'index.json'), {'maaneder': months, 'kjoringer': count, 'leads': list(LEADS)})
    return {'maaneder': len(months), 'kjoringer': count}


# ---------- Databasen for «Meldt mot kom» ----------
SKEY = {'SLF': 'slf', 'GeoSphere': 'tawes', 'Valle d’Aosta': 'valle', 'Sydtirol': 'bz'}


def dump_changed(path, obj):
    """Skriver filen bare når innholdet er endret (færre endringer i git). Gir True når den ble skrevet."""
    s = json.dumps(obj, ensure_ascii=False, separators=(',', ':'))
    try:
        with open(path, encoding='utf-8') as f:
            if f.read() == s:
                return False
    except FileNotFoundError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(s)
    os.replace(tmp, path)
    return True


def rec_path(out, t0):
    return os.path.join(out, 'arkiv', 'kjoringer', t0[:7], t0[:13] + '.json')


def save_record(out, rec, latest):
    """Lagrer kjøringens post (arkiv.json). Steder som har måling i latest.json, men ikke i posten, tas med slik de står
    der: Val Gardena legges inn av oppdateringen etter at skriptet har kjørt."""
    obs = rec.setdefault('obs', {})
    for k, p in (latest.get('places') or {}).items():
        o = p.get('obs') if isinstance(p, dict) else None
        if k in obs or not isinstance(o, dict) or o.get('hs') is None:
            continue
        obs[k] = {'sid': f'{SKEY.get(o.get("src"), o.get("src"))}:{o.get("sid")}', 'src': o.get('src'), 'st': o.get('station'),
                  'elev': o.get('elev'), 'km': None, 't': o.get('t'), 'hs': o.get('hs'), 'd24': o.get('d24'), 'n24': o.get('n24')}
    dump_changed(rec_path(out, rec['t0']), rec)


def save_stations(out, latest):
    """arkiv/stasjoner.json: navn, kilde, posisjon og høyde for alle snøstasjonene som har vært på kartet."""
    path = os.path.join(out, 'arkiv', 'stasjoner.json')
    st = load(path, {}) or {}
    for s in latest.get('stations') or []:
        if isinstance(s, dict) and s.get('id') is not None:
            st[f'{SKEY.get(s.get("src"), s.get("src"))}:{s["id"]}'] = {a: s.get(a) for a in ('name', 'src', 'lat', 'lon', 'elev')}
    dump_changed(path, dict(sorted(st.items())))
    return len(st)


def load_records(out):
    recs, root = {}, os.path.join(out, 'arkiv', 'kjoringer')
    for dp, _, files in os.walk(root):
        for fn in files:
            if fn.endswith('.json'):
                r = load(os.path.join(dp, fn))
                if isinstance(r, dict) and r.get('t0'):
                    recs[r['t0']] = r
    return [recs[t] for t in sorted(recs)]


def at(xs, d):
    return xs[d - 1] if isinstance(xs, list) and len(xs) >= d else None


def trimmed(xs):
    if not xs:
        return None
    xs = list(xs)
    while xs and xs[-1] is None:
        xs.pop()
    return xs or None


def build_fasit(out, recs):
    """Bygger fasit/ fra postene. Et døgn med fasit er de 24 timene fram til en kjøring (kl. 07 eller 19 norsk tid), og
    fasiten er målingen i den kjøringen: netto endring i snødybde (d24) og nysnøanslaget (n24). «Meldt d døgn før» er det
    kjøringen 24·d timer tidligere meldte for døgn d, altså for akkurat det samme døgnet."""
    if not recs:
        return {'kjoringer': 0}
    names = {}
    for r in recs:
        names.update(r.get('pl') or {})
    by_hour = {int(ts(r['t0']).timestamp()) // 3600: r for r in recs}

    def rec_at(dt):  # kjøringen ved dt; ±1 t tas med for skiftet mellom sommer- og vintertid
        h = int(dt.timestamp()) // 3600
        return by_hour.get(h) or by_hour.get(h - 1) or by_hour.get(h + 1)

    def net24(r, k, o):
        """Netto endring siste døgn. Mangler den, men snødybden finnes ved samme stasjon i kjøringen 24 t før, og
        målingene ligger 24 t ± 1 t fra hverandre, er den snødybden nå minus snødybden da (som i skriptet)."""
        if o.get('d24') is not None or o.get('hs') is None or not o.get('t') or not o.get('sid'):
            return o.get('d24')
        p = (((rec_at(ts(r['t0']) - timedelta(hours=24)) or {}).get('obs') or {}).get(k)) or {}
        if p.get('hs') is None or not p.get('t') or p.get('sid') != o['sid']:
            return None
        return round(o['hs'] - p['hs'], 1) if abs((ts(o['t']) - ts(p['t'])).total_seconds() / 3600 - 24) <= 1 else None

    rows = {}
    for r in recs:
        end = ts(r['t0'])
        for k, o in (r.get('obs') or {}).items():
            if not isinstance(o, dict):
                continue
            o = dict(o, d24=net24(r, k, o))
            if any(o.get(a) is not None and abs(o[a]) > MAX_CM for a in ('d24', 'n24')):
                continue  # målefeil hos stasjonen (posten i databasen beholdes slik den ble målt)
            if o['d24'] is None and o.get('n24') is None:
                continue
            f = {}
            for d in range(1, DAYS + 1):
                fc = ((rec_at(end - timedelta(hours=24 * d)) or {}).get('fc') or {}).get(k)
                if not fc:
                    continue
                vals = [(a, at(fc.get(a), d)) for a in ('m', 'e', 'e10', 'e90', 's')]
                vals += [('om:' + m, at(xs, d)) for m, xs in (fc.get('om') or {}).items()]
                for a, v in vals:
                    if v is not None:
                        f.setdefault(a, [None] * DAYS)[d - 1] = v
            rows.setdefault(k, []).append({'end': r['t0'], 'd24': o.get('d24'), 'n24': o.get('n24'), 'hs': o.get('hs'),
                                           'sid': o.get('sid'), 'st': [o.get('st'), o.get('elev'), o.get('km')], 'f': f})

    order = {a: i for i, a in enumerate([s for s, _ in SOURCES] + ['e10', 'e90'])}
    places, written = [], 0
    for k, rr in sorted(rows.items()):
        months = {}
        for x in rr:
            months.setdefault(x['end'][:7], []).append(x)
        for mon, xs in sorted(months.items()):
            srcs = sorted({a for x in xs for a in x['f']}, key=lambda a: order.get(a, 99))
            doc = {'v': 2, 'key': k, 'mon': mon, 'end': [x['end'] for x in xs],
                   'o': {a: [x[a] for x in xs] for a in ('d24', 'n24', 'hs', 'sid')},
                   'st': {x['sid']: x['st'] for x in xs if x['sid']},
                   'f': {a: [trimmed(x['f'].get(a)) for x in xs] for a in srcs}}
            written += dump_changed(os.path.join(out, 'fasit', 'steder', k, mon + '.json'), doc)
        nm = names.get(k) or [k, '']
        places.append({'k': k, 'n': nm[0], 'cc': nm[1], 'mnd': sorted(months),
                       'd24': sum(1 for x in rr if x['d24'] is not None), 'n24': sum(1 for x in rr if x['n24'] is not None)})

    # Statistikk: summer per fasit, døgnets slutt (kl. 07/19), gruppe (alle/land), periode (alt/siste 30 døgn), kilde og døgn før
    ends = [ts(x['end']) for rr in rows.values() for x in rr]
    last = max(ends)
    cut30 = last - timedelta(days=30)
    S = {}
    for k, rr in rows.items():
        cc = (names.get(k) or [k, ''])[1]
        for x in rr:
            e = ts(x['end'])
            h = e.astimezone(OSLO).hour
            hour = '07' if abs(h - 7) <= abs(h - 19) else '19'
            keys = [(g, per) for g in ['alle'] + ([cc] if cc else []) for per in ['alt'] + (['30d'] if e > cut30 else [])]
            lo, hi = x['f'].get('e10'), x['f'].get('e90')
            for fasit in ('d24', 'n24'):
                if x[fasit] is None:
                    continue
                o = max(0.0, x[fasit])  # sank snødybden, regnes døgnet som 0 cm
                for a, arr in x['f'].items():
                    if a in ('e10', 'e90'):
                        continue
                    for i, v in enumerate(arr):
                        if v is None:
                            continue
                        spread = a == 'e' and lo and hi and lo[i] is not None and hi[i] is not None
                        for g, per in keys:
                            c = S.setdefault(fasit, {}).setdefault(hour, {}).setdefault(g, {}).setdefault(per, {}) \
                                 .setdefault(a, [[0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0] for _ in range(DAYS)])[i]
                            c[0] += 1; c[1] += v; c[2] += o; c[3] += abs(v - o)
                            if o >= SNOW_CM:
                                c[4] += 1; c[5] += int(v >= SNOW_CM)
                            elif o < FA_CM and v >= SNOW_CM:
                                c[6] += 1
                            if spread:
                                c[7] += 1; c[8] += int(lo[i] <= o <= hi[i])

    def pack(a, arrs):
        res = []
        for c in arrs:
            if not c[0]:
                res.append(None)
                continue
            res.append([c[0], round(c[1], 1), round(c[2], 1), round(c[3], 1), c[4], c[5], c[6]] + ([c[7], c[8]] if a == 'e' else []))
        return res

    def walk(d, depth):
        if depth == 4:
            return {a: pack(a, d[a]) for a in sorted(d, key=lambda a: order.get(a, 99))}
        return {k: walk(v, depth + 1) for k, v in sorted(d.items())}

    present = {p['cc'] for p in places}
    upd = recs[-1]['t0']
    stats = {'v': 2, 'updated': upd, 'first': min(ends).strftime('%Y-%m-%dT%H:%M:%SZ'), 'last': last.strftime('%Y-%m-%dT%H:%M:%SZ'),
             'snoCm': SNOW_CM, 'faCm': FA_CM,
             'felt': ['n', 'sumMeldt', 'sumMalt', 'sumAvvik', 'snodogn', 'treff', 'falskAlarm', 'nSpenn', 'iSpenn'],
             'kilder': SOURCES, 'grupper': [['alle', 'Alle steder']] + [[c, n] for c, n in COUNTRIES.items() if c in present],
             's': walk(S, 0)}
    written += dump_changed(os.path.join(out, 'fasit', 'statistikk.json'), stats)
    idx = {'v': 2, 'updated': upd, 'first': stats['first'], 'last': stats['last'], 'kjoringer': len(recs),
           'vinduer': len(ends), 'days': DAYS, 'snoCm': SNOW_CM, 'faCm': FA_CM, 'kilder': SOURCES, 'land': COUNTRIES,
           'steder': sorted(places, key=lambda p: p['n'])}
    written += dump_changed(os.path.join(out, 'fasit', 'index.json'), idx)
    return {'kjoringer': len(recs), 'steder': len(places), 'dogn': len(ends), 'filer': written}


def main(argv):
    args, seeds, it = [], [], iter(argv)
    for a in it:
        if a == '--seed':
            seeds.append(next(it, ''))
        else:
            args.append(a)
    if len(args) != 2:
        print(__doc__)
        return 1
    src, out = args

    latest = load(os.path.join(src, 'latest.json'))
    if not (isinstance(latest, dict) and isinstance(latest.get('places'), dict) and latest['places'] and latest.get('updated')):
        print(json.dumps({'status': 'FEIL: latest.json mangler, er tom eller mangler updated'}, ensure_ascii=False))
        return 2

    os.makedirs(out, exist_ok=True)
    seed_runs, seed_mruns = seed_docs([s for s in seeds if s])
    run, mrun = unwrap(load(os.path.join(src, 'run.json'))), unwrap(load(os.path.join(src, 'mrun.json')))
    old_runs = load(os.path.join(out, 'runs.json'), []) or []
    old_mruns = load(os.path.join(out, 'mruns.json'), []) or []

    runs = merge(seed_runs, old_runs if isinstance(old_runs, list) else [], [run] if isinstance(run, dict) else [])
    if runs:
        cut = ts(runs[0]['end']) - timedelta(days=RUNS_DAYS)
        runs = [x for x in runs if ts(x['end']) >= cut][:RUNS_MAX]
    mruns = merge(seed_mruns, old_mruns if isinstance(old_mruns, list) else [], [mrun] if isinstance(mrun, dict) else [])[:MRUNS_MAX]

    arkiv = archive(out, runs, mruns)
    version = {'updated': latest['updated'], 'run': latest.get('run'), 'windowStart': latest.get('windowStart'),
               'published': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
               'places': len(latest['places']), 'runs': len(runs), 'mruns': len(mruns)}
    dump(os.path.join(out, 'latest.json'), latest)
    dump(os.path.join(out, 'runs.json'), runs)
    dump(os.path.join(out, 'mruns.json'), mruns)
    # Databasen for «Meldt mot kom». En feil her stopper ikke kartet: den står i utskriften under «fasit».
    try:
        rec = load(os.path.join(src, 'arkiv.json'))
        fasit = {}
        if isinstance(rec, dict) and rec.get('v') == 2 and rec.get('t0'):
            save_record(out, rec, latest)
        else:
            fasit['merknad'] = 'arkiv.json mangler: ingen ny post'
        fasit['stasjoner'] = save_stations(out, latest)
        fasit.update(build_fasit(out, load_records(out)))
    except Exception as e:
        fasit = {'feil': f'{type(e).__name__}: {e}'[:300]}
    dump(os.path.join(out, 'version.json'), version)  # sist: nettsiden henter nye data når denne endres
    print(json.dumps({'status': 'ok', **version, 'arkiv': arkiv, 'fasit': fasit}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
