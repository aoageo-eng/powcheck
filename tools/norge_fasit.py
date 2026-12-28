#!/usr/bin/env python3
"""PowCheck Norge: databasen og fasiten bak «Meldt mot kom» for Norge.

Bruk: FROST_CLIENT_ID=… python3 tools/norge_fasit.py DATAMAPPE              (for eksempel data/norge)
      python3 tools/norge_fasit.py DATAMAPPE --historikk [--frost FIL]      (fra roten av en full klon, ikke --depth 1)

Kjøres av .github/workflows/met.yml etter Norge-jobben og hver tredje time. Hver gang:
  1. Varslene fra den faste kjøringen (kl. 07 eller 19) lagres i DATAMAPPE/arkiv/kjoringer/ÅÅÅÅ-MM/ÅÅÅÅ-MM-DDTHH.json: snø per
     døgn 1–14 fra hver modell, medianen (minst 3 modeller), ECMWF-ensemblet og varselet fra MET (det som vises på Yr). De
     lagres én gang og endres ikke. Tall hentet mer enn MAX_ALDER timer etter kjøringen (jobben «Fyll») brukes ikke.
  2. Målingene hentes fra Frost (Meteorologisk institutt) for de siste OBS_DOGN døgnene og legges i postene. MET retter
     målinger de første dagene, så postene oppdateres til de er så gamle, og står deretter urørt.
  3. DATAMAPPE/fasit/ bygges på nytt med build_fasit fra publish_snow.py, altså med samme regler som for Alpene.

--historikk lager postene for alle kjøringene i git-historikken. Med --frost leses målingene fra en fil (som i testgrenen) i stedet
for fra Frost. Poster som finnes, beholder varslene sine.

Målingen er snødybden ved stasjonen i STASJONER, som er valgt med reglene i velg_stasjoner(): nærmest i avstand og høyde, høyst
MAX_KM unna og høyst MAX_DH høydemeter over eller under stedet. d24 er snødybden ved kjøringen minus 24 timer før. n24 er
nysnøanslaget, og krever timesmålinger. Stasjoner som bare måler én gang i døgnet, gjør det kl. 07. Tallene er som målt.
"""
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frost_fetch as frost  # noqa: E402
import publish_snow as ps  # noqa: E402
from norge_fetch import MODELS, STEDER, UTC, iso, last_t0  # noqa: E402

DAYS, MAX_ALDER, OBS_DOGN = 14, 4, 3
MAX_KM, MAX_DH = 25, 400

# Kildene slik siden viser dem. «s» er plassen snow-forecast.com har i Alpene; her er det varselet fra MET.
ps.MODELS = [(k, lab) for k, _, lab, _ in MODELS]
ps.SOURCES = ([('m', 'Modellmedianen'), ('s', 'MET Norge (Yr)'), ('e', 'ECMWF-ensemblet (median)')]
              + [('om:' + k, n) for k, n in ps.MODELS])
ps.COUNTRIES = {'N': 'Nord-Norge', 'T': 'Trøndelag', 'V': 'Vestlandet', 'O': 'Østlandet og Sørlandet'}
DEL = {'Finnmark': 'N', 'Troms': 'N', 'Nordland': 'N', 'Trøndelag': 'T', 'Møre og Romsdal': 'V', 'Vestland': 'V', 'Rogaland': 'V',
       'Agder': 'O', 'Telemark': 'O', 'Buskerud': 'O', 'Innlandet': 'O', 'Oslo': 'O'}
DEL_STED = {'riksgransen': 'N', 'are': 'T'}  # stedene i Sverige

# sted: (stasjon i Frost, navn, eier, moh., km fra stedet). Laget av velg_stasjoner(); se README.
STASJONER = {
    'kafjord': ('SN91130', 'Lyngen – Gjerdvassbu', 'MET', 710, 21.7),
    'lyngen': ('SN91130', 'Lyngen – Gjerdvassbu', 'MET', 710, 5.5),
    'tromso': ('SN90450', 'Tromsø', 'MET', 100, 6.7),
    'malselv': ('SN89985', 'Sjufjellet', 'MET', 1074, 17.5),
    'narvik': ('SN84880', 'Katterat', 'Bane NOR', 365, 20.9),
    'riksgransen': ('SN84900', 'Bjørnfjell', 'Bane NOR', 512, 2.2),
    'sulitjelma': ('SN81930', 'Storstilla', 'NVE', 565, 13.8),
    'mofjellet': ('SN79253', 'E12 Umbukta', 'Statens vegvesen', 533, 24.2),
    'levanger': ('SN69960', 'Buran', 'MET', 182, 12.2),
    'meraker': ('SN69380', 'Meråker – Vardetun', 'MET', 169, 4.7),
    'mannfjellet': ('SN69420', 'Kluksdal', 'MET', 521, 17.1),
    'vassfjellet': ('SN68110', 'Skistua', 'Trondheim kommune', 451, 16.7),
    'oppdal': ('SN66760', 'Oppdal – Maurhaugen', 'NVE', 660, 12.4),
    'romsdal': ('SN61810', 'Fv660 Vistdalsheia', 'Statens vegvesen', 500, 21.5),
    'stranda': ('SN60225', 'Fv60 Strandafjellet', 'Statens vegvesen', 504, 8.2),
    'hjorund': ('SN59695', 'Ørsta – Eitrefjell', 'MET', 690, 16.9),
    'bjorli': ('SN61630', 'Bjorli', 'Bane NOR', 579, 0.3),
    'strynefj': ('SN15951', 'Rv15 Breidalen II', 'Statens vegvesen', 929, 11.2),
    'sognefj': ('SN55290', 'Sognefjellhytta', 'MET', 1413, 0.6),
    'turtagro': ('SN55290', 'Sognefjellhytta', 'MET', 1413, 12.6),
    'vikafj': ('SN51991', 'Myrkdalen – Vetlebotn II', 'NVE', 707, 11.1),
    'myrkdalen': ('SN51991', 'Myrkdalen – Vetlebotn II', 'NVE', 707, 1.6),
    'voss': ('SN51990', 'Myrkdalen – Vetlebotn', 'MET', 700, 24.7),
    'eikedal': ('SN50310', 'Kvamskogen – Jonshøgdi', 'MET', 455, 10.5),
    'kvamskog': ('SN50310', 'Kvamskogen – Jonshøgdi', 'MET', 455, 2.1),
    'finse': ('SN53480', 'Klevavatnet', 'Bane NOR', 960, 20.7),
    'roldal': ('SN46430', 'Røldalsfjellet', 'MET', 1010, 6.5),
    'haukeli': ('SN33950', 'Haukeliseter Testfelt', 'MET', 990, 0.9),
    'sauda': ('SN46430', 'Røldalsfjellet', 'MET', 1010, 20.8),
    'sirdal': ('SN42940', 'Sirdal – Sinnes', 'MET', 560, 7.0),
    'hovden': ('SN40880', 'Hovden – Lundane', 'MET', 841, 2.2),
    'rauland': ('SN33240', 'Rauland II', 'MET', 796, 3.5),
    'gausta': ('SN31400', 'Fyriegg', 'MET', 1008, 4.7),
    'geilo': ('SN25630', 'Geilo – Oldebråten', 'MET', 772, 0.8),
    'hemsedal': ('SN25165', 'Rv52 Hemsedalsfjellet', 'Statens vegvesen', 1130, 22.8),
    'oslo': ('SN18950', 'Tryvannshøgda', 'MET', 514, 0.3),
    'beito': ('SN23550', 'Beitostølen II', 'MET', 962, 0.7),
    'valdresflye': ('SN13760', 'Fv51 Valdresflye', 'Statens vegvesen', 1390, 1.1),
    'rondane': ('SN16271', 'Høvringen II', 'MET', 940, 12.8),
    'kvitfjell': ('SN13420', 'Venabu', 'MET', 930, 20.2),
    'skeikampen': ('SN13060', 'Gausdal – Ovrehagen', 'MET', 552, 7.6),
    'hafjell': ('SN12960', 'Sjusjøen – Storåsen', 'MET', 930, 14.7),
}


def del_av(s):
    return DEL_STED.get(s[0]) or DEL.get(s[6], '')


# ---------- varslene ----------
def day_sum(b, d):
    if not isinstance(b, list) or len(b) < 2 * d or b[2 * d - 2] is None or b[2 * d - 1] is None:
        return None
    return round(b[2 * d - 2] + b[2 * d - 1], 1)


def med3(xs):
    xs = sorted(x for x in xs if x is not None)
    n = len(xs)
    return None if n < 3 else round(xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2, 1)


def dogn(b):
    return ps.trimmed([day_sum(b, d) for d in range(1, DAYS + 1)])


def fersk(updated, t0):
    return bool(updated) and ps.ts(updated) - ps.ts(t0) <= timedelta(hours=MAX_ALDER)


def varsler(latest, met=None, ens=None):
    """fc per sted fra latest.json (og met.json og ensdogn.json fra samme kjøring)."""
    fc, t0 = {}, latest['t0']
    metok = isinstance(met, dict) and met.get('t0') == t0
    ensok = isinstance(ens, dict) and ens.get('t0') == t0
    for k, p in (latest.get('places') or {}).items():
        om = {m: x for m, x in ((m, dogn(b)) for m, b in (p.get('b') or {}).items()) if x}
        if not om:
            continue
        f = {'m': ps.trimmed([med3([ps.at(x, d) for x in om.values()]) for d in range(1, DAYS + 1)])}
        if ensok and ens['d'].get(k):
            f['e10'], f['e'], f['e90'] = (ps.trimmed(x) for x in ens['d'][k])
        elif (p.get('eps') or {}).get('p50'):  # før ensdogn.json: bare første døgn, for de andre periodene er samlet fra start
            i = (latest.get('fh') or []).index(24)
            f['e10'], f['e'], f['e90'] = ([v] if (v := p['eps'][a][i]) is not None else None for a in ('p10', 'p50', 'p90'))
        if metok and fersk((met['places'].get(k) or {}).get('u'), t0):
            f['s'] = dogn(met['places'][k].get('b'))
        fc[k] = {**{a: v for a, v in f.items() if v}, 'om': om}
    return fc


def ny_post(latest):
    return {'v': 2, 't0': latest['t0'], 'run': latest['t0'][11:13] == '06' and 'morgen' or 'kveld', 'updated': latest['updated'],
            'days': DAYS, 'init': latest.get('init') or {}, 'pl': {s[0]: [s[1], del_av(s)] for s in STEDER if s[0] in latest['places']},
            'fc': {}, 'obs': {}}


def flett(rec, fc):
    """Legger inn det som mangler. Tall som er lagret, endres ikke."""
    for k, f in fc.items():
        old = rec['fc'].setdefault(k, {})
        for a, v in f.items():
            old.setdefault(a, v)


# ---------- målingene ----------
def despike(s, jump=15, agree=5):  # som i snokart_fetch.py
    s, keep = sorted(s), []
    for i, (t, v) in enumerate(s):
        if 0 < i < len(s) - 1 and abs(v - s[i - 1][1]) > jump and abs(v - s[i + 1][1]) > jump and abs(s[i - 1][1] - s[i + 1][1]) <= agree:
            continue
        keep.append((t, v))
    return keep


def serier(rows):
    """{stasjon: ([(tid, cm)] time for time, {tid: cm} døgnverdier)} fra (stasjon, tidspunkt, verdi, kvalitet, oppløsning, forskyvning)."""
    H, D = {}, {}
    for sid, ref, val, q, res, off in rows:
        v = frost.depth({'value': val, 'qualityCode': q})
        if v is None:
            continue
        if res == 'PT1H':
            H.setdefault(sid, {})[frost.tid(ref, off)] = v
        elif res == 'P1D':
            D.setdefault(sid, {})[frost.tid(ref, off)] = v
    return {s: (despike(H.get(s, {}).items()), D.get(s, {})) for s in set(H) | set(D)}


def fra_frost(ids, fra, til, cid):
    rows, ids = [], sorted(ids)
    for i in range(0, len(ids), 40):
        for x in frost.get('observations/v0.jsonld', {'sources': ','.join(ids[i:i + 40]), 'elements': frost.ELEM, 'timeresolutions': 'P1D,PT1H',
                                                      'referencetime': f'{iso(fra)}/{iso(til)}'}, cid):
            for o in x.get('observations') or []:
                if o.get('unit') in (None, 'cm'):
                    rows.append((x['sourceId'].split(':')[0], x['referenceTime'], o.get('value'), o.get('qualityCode'), o.get('timeResolution'), o.get('timeOffset')))
        time.sleep(1.1)
    return rows


def maaling(serie, t0):
    """Snødybden ved t0, endringen siste døgn og nysnøanslaget. Timesverdier høyst én time unna, ellers døgnverdien for t0."""
    h, d = serie
    H = dict(h)

    def at(t):
        for dt in (0, -1, 1):
            if t + timedelta(hours=dt) in H:
                return t + timedelta(hours=dt), H[t + timedelta(hours=dt)]
        return None

    now, prev = at(t0), at(t0 - timedelta(hours=24))
    td = next((t0 + timedelta(hours=x) for x in (0, 1, -1) if t0 + timedelta(hours=x) in d), None)
    if not (now and prev) and td:  # døgnverdi (06 UTC, altså kl. 07 om vinteren)
        p = d.get(td - timedelta(hours=24))
        return {'t': iso(td), 'hs': d[td], 'd24': None if p is None else round(d[td] - p, 1), 'n24': None}
    if not now:
        return None
    d24 = round(now[1] - prev[1], 1) if prev else None
    n = nysno([x for x in h if t0 - timedelta(hours=24, minutes=30) <= x[0] <= now[0]], now[0])
    return {'t': iso(now[0]), 'hs': now[1], 'd24': d24, 'n24': None if n is None else round(max(n, d24 or 0), 1)}


def nysno(s, tn, hours=24, step=1.0, max_drop=5.0):  # new_snow i snokart_fetch.py, som forklarer reglene
    med = lambda xs: (xs[(len(xs) - 1) // 2] + xs[len(xs) // 2]) / 2
    by = dict(s)
    x = [by.get(tn - timedelta(hours=hours - i)) for i in range(hours + 1)]
    if x[0] is None or x[-1] is None or sum(v is None for v in x) > 3:
        return None
    for i in range(1, len(x) - 1):
        if x[i] is None:
            j = next(k for k in range(i + 1, len(x)) if x[k] is not None)
            x[i] = x[i - 1] + (x[j] - x[i - 1]) / (j - i + 1)
    y = [med(sorted(x[max(0, i - 1):i + 2])) for i in range(len(x))]
    ref, tot, frozen = y[0], 0.0, False
    for prev, v in zip(y, y[1:]):
        if v > ref + step:
            tot, ref, frozen = tot + v - ref, v, False
        elif v < ref and not frozen:
            if prev - v > max_drop:
                frozen = True
            else:
                ref = v
    return tot


def legg_inn_obs(rec, S):
    for k, (sid, navn, eier, moh, km) in STASJONER.items():
        if k not in rec['pl'] or sid not in S:
            continue
        o, old = maaling(S[sid], ps.ts(rec['t0'])), rec['obs'].get(k) or {}
        if o and old.get('sid') == sid and any(o[a] is None and old.get(a) is not None for a in ('d24', 'n24')):
            continue  # et lagret tall byttes aldri ut med et tomt
        if o:
            rec['obs'][k] = {'sid': sid, 'src': eier, 'st': navn + ('' if eier == 'MET' else f' ({eier})'), 'elev': moh, 'km': km, **o}


def velg_stasjoner(meta, S, runs):
    """Stasjonen for hvert sted: høyst MAX_KM unna og MAX_DH høydemeter forskjell, med målinger for minst to tredeler av morgenkjøringene.
    Av dem velges den med lavest km + høydeforskjell/15. Stasjoner uten timesmålinger får 5 i tillegg, for de mangler kl. 19."""
    ut = {}
    morgen = [t for t in runs if t.hour == 6]
    for s in STEDER:
        best = None
        for sid, m in meta.items():
            g, moh = (m.get('geometry') or {}).get('coordinates'), m.get('masl')
            eier = (m.get('stationHolders') or [''])[0]
            if not g or moh is None or sid not in S or eier in UTELAT:
                continue
            r = math.pi / 180
            km = 6371 * math.hypot((g[0] - s[4]) * r * math.cos((g[1] + s[3]) / 2 * r), (g[1] - s[3]) * r)
            if km > MAX_KM or abs(moh - s[5]) > MAX_DH:
                continue
            ms = [maaling(S[sid], t) for t in morgen]
            if sum(1 for x in ms if x and x['d24'] is not None) < 2 / 3 * len(morgen):
                continue
            p = km + abs(moh - s[5]) / 15 + (0 if S[sid][0] else 5)
            if best is None or p < best[0]:
                best = (p, (sid, m.get('name') or sid, eier, moh, round(km, 1)))
        if best:
            ut[s[0]] = best[1]
    return ut


# Målepunktene til fjellskredovervåkningen står på åpne rygger der vinden tar snøen
UTELAT = {'NVE SEKSJON FOR FJELLSKRED'}


def git(*a):
    return subprocess.run(['git', *a], capture_output=True, check=True).stdout


def historikk(out):
    """Den første utgaven av latest.json og met.json for hver kjøring i git-historikken."""
    def utgaver(fil):
        for c in reversed(git('log', '--format=%H', '--', fil).decode().split()):
            try:
                d = json.loads(git('show', f'{c}:{fil}'))
            except (ValueError, subprocess.CalledProcessError):
                continue
            if d.get('t0'):
                yield d
    met = {}
    for d in utgaver(os.path.join(out, 'met.json')):
        met.setdefault(d['t0'], []).append(d)
    recs = {}
    for d in utgaver(os.path.join(out, 'latest.json')):
        if not fersk(d['updated'], d['t0']):
            continue
        rec = recs.setdefault(d['t0'], ny_post(d))
        rec['pl'].update(ny_post(d)['pl'])
        flett(rec, varsler(d))
        for m in met.get(d['t0'], []):
            flett(rec, varsler(d, m))
    return recs


def main(argv, now=None):
    args = [a for a in argv if not a.startswith('--')]
    hist = '--historikk' in argv
    fil = argv[argv.index('--frost') + 1] if '--frost' in argv else ''
    args = [a for a in args if a != fil]
    if len(args) != 1:
        print(__doc__)
        return 2
    out, now = args[0], now or datetime.now(UTC).replace(microsecond=0)
    recs = {r['t0']: r for r in ps.load_records(out)}
    merknad = []
    if hist:
        for t0, r in historikk(out).items():
            if t0 in recs:
                recs[t0]['pl'].update(r['pl'])
                flett(recs[t0], r['fc'])
            else:
                recs[t0] = {**r, 'etterfylt': True}
    else:
        latest = ps.load(os.path.join(out, 'latest.json'))
        if latest and latest.get('t0') == iso(last_t0(now)) and fersk(latest['updated'], latest['t0']):
            rec = recs.setdefault(latest['t0'], ny_post(latest))
            flett(rec, varsler(latest, ps.load(os.path.join(out, 'met.json')), ps.load(os.path.join(out, 'ensdogn.json'))))
        elif latest and latest.get('t0') not in recs:
            merknad.append(f"ingen ny post: varslene for {latest.get('t0')} er hentet {latest.get('updated')}")

    cid = os.environ.get('FROST_CLIENT_ID', '').strip()
    nye = [r for r in recs.values() if hist or now - ps.ts(r['t0']) <= timedelta(days=OBS_DOGN)]
    maalt = 0
    try:
        if fil:
            with open(fil, encoding='utf-8') as f:
                rows = [(k.split(':')[0], x[0], x[1], x[2], x[3], x[4]) for k, v in json.load(f)['obs'].items() for x in v]
        elif cid and nye:
            # fra midnatt døgnet før: døgnverdiene har kl. 00 UTC som tidspunkt i Frost, selv om de gjelder kl. 06
            fra = (min(ps.ts(r['t0']) for r in nye) - timedelta(hours=26)).replace(hour=0)
            rows = fra_frost({v[0] for v in STASJONER.values()}, fra, now, cid)
        else:
            rows = []
            merknad.append('ingen målinger: FROST_CLIENT_ID er ikke satt')
        S = serier(rows)
        for r in nye:
            legg_inn_obs(r, S)
            maalt += len(r['obs'])
    except Exception as e:  # uten målinger lagres varslene likevel
        merknad.append(f'målingene feilet: {type(e).__name__}: {e}'[:200])
    skrevet = sum(ps.dump_changed(ps.rec_path(out, t), r) for t, r in recs.items())
    alle = [recs[t] for t in sorted(recs)]
    fasit = ps.build_fasit(out, alle) if any(r['obs'] for r in alle) else {'merknad': 'ingen målinger ennå'}
    print(json.dumps({'status': 'ok', 'poster': len(recs), 'skrevet': skrevet, 'målinger': maalt, 'fasit': fasit, 'merknad': merknad}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
