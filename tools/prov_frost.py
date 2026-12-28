#!/usr/bin/env python3
"""Bare for testgrenen: henter snødybden fra alle norske snøstasjoner i Frost siden 16. desember 2026 til en fil (artefakt)."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frost_fetch as f
from datetime import datetime, timedelta
import urllib.request, urllib.parse, base64
cid = os.environ['FROST_CLIENT_ID'].strip()
now = datetime.now(f.UTC).replace(microsecond=0)
fra = '2026-12-14T00:00:00Z'
series = f.get('observations/availableTimeSeries/v0.jsonld', {'elements': f.ELEM, 'referencetime': '2026-12-14/' + (now + timedelta(days=1)).strftime('%Y-%m-%d')}, cid)
ids = sorted({x['sourceId'].split(':')[0] for x in series if x['sourceId'].startswith('SN')})
meta, obs, err = {}, {}, []
for i in range(0, len(ids), 40):
    part = ','.join(ids[i:i + 40])
    try:
        for s in f.get('sources/v0.jsonld', {'ids': part}, cid): meta[s['id']] = s
        time.sleep(1.1)
        for x in f.get('observations/v0.jsonld', {'sources': part, 'elements': f.ELEM, 'timeresolutions': 'P1D,PT1H', 'referencetime': fra + '/' + f.iso(now)}, cid):
            for o in x.get('observations') or []:
                obs.setdefault(x['sourceId'], []).append([x['referenceTime'], o.get('value'), o.get('qualityCode'), o.get('timeResolution'), o.get('timeOffset'), o.get('timeSeriesId'), o.get('unit')])
    except Exception as e: err.append(f'{i}: {e}')
    time.sleep(1.1)
# lisensen slik den står i svaret
u = f'{f.HOST}/observations/v0.jsonld?' + urllib.parse.urlencode({'sources': ids[0], 'elements': f.ELEM, 'referencetime': 'latest'})
r = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=dict(f.HDR, Authorization='Basic ' + base64.b64encode(f'{cid}:'.encode()).decode())), timeout=60).read())
json.dump({'fetched': f.iso(now), 'license': r.get('license'), 'series': series, 'meta': meta, 'obs': obs, 'err': err}, open(sys.argv[1], 'w'), ensure_ascii=False)
print(json.dumps({'status': 'ok', 'stasjoner': len(obs), 'maalinger': sum(map(len, obs.values())), 'lisens': r.get('license'), 'feil': err[:5]}))
