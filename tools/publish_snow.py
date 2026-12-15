#!/usr/bin/env python3
"""PowCheck: legger snødata fra morgen- og kveldsoppdateringen inn i data/ for nettsiden.

Bruk: python3 tools/publish_snow.py KILDEMAPPE DATAMAPPE [--seed MAPPE ...]
  KILDEMAPPE  mappen oppdateringen skrev til (latest.json, run.json og mrun.json)
  DATAMAPPE   data/ i repoet; latest.json, runs.json, mruns.json, version.json og arkiv/ skrives her
  --seed      valgfrie mapper med eksporterte runs- og mruns-dokumenter (JSON) som fyller på historikken

Nettsiden leser de samme dataene som appen på claude.ai: siste kjøring (latest.json), kjøringene
for de siste 15 døgnene (runs.json, nyeste først, høyst 40) og de siste 10 modellkjøringene (mruns.json).

Arkivet (DATAMAPPE/arkiv/) tar vare på hver kjøring for alltid, så siden «Meldt mot kom» kan sammenligne det
som ble meldt med det som kom:
  arkiv/ÅÅÅÅ-MM.json           kjøringene den måneden (som i runs.json, eldste først)
  arkiv/modeller/ÅÅÅÅ-MM.json  døgnsummene (cm) til hver Open-Meteo-modell for døgn 1–5 og 10 etter kjøringen
  arkiv/index.json             månedene som finnes, og antall kjøringer
Måneden regnes i UTC etter kjøretidspunktet. En kjøring som finnes fra før, erstattes av den nyeste utgaven.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

RUNS_DAYS, RUNS_MAX, MRUNS_MAX = 15, 40, 10
LEADS = (1, 2, 3, 4, 5, 10)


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
    dump(os.path.join(out, 'version.json'), version)  # sist: nettsiden henter nye data når denne endres
    print(json.dumps({'status': 'ok', **version, 'arkiv': arkiv}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
