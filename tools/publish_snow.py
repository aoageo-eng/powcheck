#!/usr/bin/env python3
"""PowCheck: legger snødata fra morgen- og kveldsoppdateringen inn i data/ for nettsiden.

Bruk: python3 tools/publish_snow.py KILDEMAPPE DATAMAPPE [--seed MAPPE ...]
  KILDEMAPPE  mappen oppdateringen skrev til (latest.json, run.json og mrun.json)
  DATAMAPPE   data/ i repoet; latest.json, runs.json, mruns.json og version.json skrives her
  --seed      valgfrie mapper med eksporterte runs- og mruns-dokumenter (JSON) som fyller på historikken

Nettsiden leser de samme dataene som appen på claude.ai: siste kjøring (latest.json), kjøringene
for de siste 15 døgnene (runs.json, nyeste først, høyst 40) og de siste 10 modellkjøringene (mruns.json).
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

RUNS_DAYS, RUNS_MAX, MRUNS_MAX = 15, 40, 10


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

    version = {'updated': latest['updated'], 'run': latest.get('run'), 'windowStart': latest.get('windowStart'),
               'published': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
               'places': len(latest['places']), 'runs': len(runs), 'mruns': len(mruns)}
    dump(os.path.join(out, 'latest.json'), latest)
    dump(os.path.join(out, 'runs.json'), runs)
    dump(os.path.join(out, 'mruns.json'), mruns)
    dump(os.path.join(out, 'version.json'), version)  # sist: nettsiden henter nye data når denne endres
    print(json.dumps({'status': 'ok', **version}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
