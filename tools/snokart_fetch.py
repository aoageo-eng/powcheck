#!/usr/bin/env python3
# PowCheck: henter snødata direkte og skriver latest.json, run.json, mrun.json, arkiv.json og debug.json.
# arkiv.json er kjøringens post i databasen bak «Meldt mot kom» (se tools/publish_snow.py og README).
# Bruk: python3 tools/snokart_fetch.py [utmappe]. De planlagte oppdateringene kl. 07:30 og 19:05 kjører skriptet fra en klon
# av repoet og kontrollerer sha256 først: endres skriptet, må kontrollsummen i oppdateringene endres også.
import html, json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

UTC, OSLO, ZRH, ROME = timezone.utc, ZoneInfo('Europe/Oslo'), ZoneInfo('Europe/Zurich'), ZoneInfo('Europe/Rome')
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/snokart'
HDR = {'User-Agent': 'Mozilla/5.0 (compatible; Snokart-Alpene/1.0; personal snow map)'}
# nøkkel|navn|bredde|lengde|snow-forecast-slug|onthesnow-sti|myswitzerland-id|målestasjon (near = nærmeste egnede)|land
PL = [dict(zip('key name lat lon sf ots mys st cc'.split(), l.split('|'))) for l in """
cham|Chamonix|45.8912|6.888|Chamonix|northern-alps/chamonix-mont-blanc||near|FR
vdi|Val d’Isère|45.45|6.95|Val-d-Isere|northern-alps/val-disere||near|FR
tig|Tignes|45.46|6.905|Tignes|northern-alps/tignes||near|FR
vt|Val Thorens|45.2745|6.5797|Val-Thorens|northern-alps/val-thorens||near|FR
cour|Courchevel|45.41|6.635|Courchevel|northern-alps/courchevel||near|FR
arcs|Les Arcs|45.59|6.8|Les-Arcs|northern-alps/les-arcs-bourg-st-maurice||near|FR
plag|La Plagne|45.51|6.69|La-Plagne|northern-alps/la-plagne||near|FR
adh|Alpe d’Huez|45.095|6.07|Alpe-d-Huez|northern-alps/alpe-dhuez||near|FR
dalp|Les Deux Alpes|45.005|6.14|Les-Deux-Alpes|northern-alps/les-2-alpes||near|FR
serr|Serre Chevalier|44.93|6.56|Serre-Chevalier|southern-alps/serre-chevalier||near|FR
avo|Avoriaz|46.19|6.77|Avoriaz|northern-alps/avoriaz||slf:ILI2|FR
zer|Zermatt|46.0422|7.7274|Zermatt||zermatt-matterhorn-170|slf:ZER4,ZER2|CH
verb|Verbier|46.085|7.25|Verbier||verbier-132|slf:ATT2|CH
saas|Saas-Fee|46.095|7.93|Saas-Fee||saas-fee-176|slf:SAA4|CH
stm|St. Moritz|46.505|9.815|St-Moritz||st-moritz-77|slf:BEV2|CH
dav|Davos|46.825|9.83|Davos||davos-69|slf:WFJ2|CH
laax|Laax|46.84|9.23|Flims-Laax||laax-67|slf:CMA2|CH
eng|Engelberg|46.8|8.41|Engelberg||engelberg-titlis-73|slf:TIT2|CH
andm|Andermatt|46.635|8.6|Andermatt||andermatt-oberalp-sedrun-111|slf:GOS3|CH
cran|Crans-Montana|46.33|7.48|Crans-Montana||crans-montana-142|slf:VDS2|CH
grin|Grindelwald|46.64|8.03|Grindelwald||grindelwald-jungfrau-ski-region-228|slf:FIR2|CH
sta|St. Anton|47.1354|10.2306|St-Anton|tyrol/st-anton-am-arlberg||tawes:11308|AT
lech|Lech|47.2|10.145|Lech|vorarlberg/lech-zuers-am-arlberg||tawes:11308|AT
isch|Ischgl|46.99|10.3|Ischgl|tyrol/ischgl||slf:SMN2|AT
sol|Sölden|46.955|10.96|Solden|tyrol/soelden||tawes:11316|AT
obg|Obergurgl|46.855|11.02|Obergurgl|tyrol/obergurgl-hochgurgl||tawes:11127|AT
mayr|Mayrhofen|47.16|11.83|Mayrhofen|tyrol/mayrhofen||tawes:11250|AT
stub|Stubai|46.99|11.13|Stubai-Glacier|tyrol/stubaier-glacier||tawes:11316|AT
kitz|Kitzbühel|47.425|12.37|Kitzbuhel|tyrol/kitzbuehel||tawes:8989044|AT
saal|Saalbach|47.39|12.61|Saalbach|salzburg/saalbach-hinterglemm-leogang-fieberbrunn||tawes:11366|AT
otau|Obertauern|47.25|13.56|Obertauern|salzburg/obertauern||near|AT
vg|Val Gardena|46.5466|11.7247|Selva-Gardena|trentino/val-gardena||bz:Seiser Alm Zallinger|IT
cort|Cortina|46.53|12.13|Cortina|veneto/cortina-dampezzo||near|IT
liv|Livigno|46.52|10.15|Livigno|lombardia/livigno||slf:BER2|IT
cerv|Cervinia|45.94|7.65|Cervinia|aosta-valley/cervinia-breuil||valle:Valtournenche - Lago Goillet|IT
crmy|Courmayeur|45.8|6.96|Courmayeur|aosta-valley/courmayeur||valle:Courmayeur - Ferrachet|IT
meri|Méribel|45.428|6.557|Meribel|northern-alps/meribel||near|FR
menu|Les Menuires|45.3769|6.505|Les-Menuires|northern-alps/les-menuires||near|FR
rosi|La Rosière|45.6265|6.8504|La-Rosiere|northern-alps/la-rosiere-1850||valle:La Thuile - La Grande Tête|FR
gets|Les Gets|46.1553|6.6672|Les-Gets|northern-alps/les-gets||near|FR
morz|Morzine|46.1791|6.7091|Morzine|northern-alps/morzine||slf:ILI2|FR
flai|Flaine|46.0057|6.6925|Flaine|northern-alps/flaine||near|FR
clus|La Clusaz|45.9057|6.4256|La-Clusaz|northern-alps/la-clusaz||near|FR
mege|Megève|45.856|6.618|Megeve|northern-alps/megeve||near|FR
cont|Les Contamines|45.8217|6.7285|Les-Contamines|northern-alps/les-contamines-montjoie||near|FR
vcen|Val Cenis|45.274|6.817|Val-Cenis|northern-alps/val-cenis-vanoise||near|FR
chro|Chamrousse|45.1258|5.8791|Chamrousse|northern-alps/chamrousse||near|FR
mgen|Montgenèvre|44.9308|6.7233|Montgenevre|southern-alps/montgenevre||near|FR
vars|Vars|44.5972|6.6886|Vars|southern-alps/vars||near|FR
riso|Risoul|44.6223|6.6333|Risoul|southern-alps/risoul||near|FR
orre|Les Orres|44.4985|6.5553|Les-Orres|southern-alps/les-orres||near|FR
pral|Pra-Loup|44.3677|6.6049|Pra-Loup|southern-alps/praloup||near|FR
auro|Auron|44.2265|6.9331|Auron|southern-alps/auron||near|FR
isol|Isola 2000|44.1931|7.1328|Isola-2000|southern-alps/isola-2000||near|FR
aros|Arosa Lenzerheide|46.78|9.68|Arosa||arosa-lenzerheide-66|near|CH
adel|Adelboden|46.49|7.56|Adelboden||adelboden-102|near|CH
weng|Wengen|46.605|7.92|Wengen||wengen-jungfrau-ski-region-91|near|CH
murr|Mürren|46.56|7.89|Murren||schilthorn-muerren-jungfrau-ski-region-93|near|CH
gsta|Gstaad|46.475|7.285|Gstaad||ferienregion-gstaad-227|near|CH
vill|Villars|46.3|7.06|Villars||villars-gryon-147|near|CH
cpry|Champéry|46.18|6.87|Champery||portes-du-soleil-champery-les-crosets-champoussin-morgins-13|near|CH
nend|Nendaz|46.19|7.3|Nendaz||nendaz-4-vallees-139|near|CH
grim|Grimentz|46.18|7.58|Grimentz||grimentz-zinal-anniviers-140|near|CH
leuk|Leukerbad|46.38|7.63|Leukerbad||leukerbad-83|near|CH
airo|Airolo|46.53|8.61|Airolo||airolo-pesciuem-162|near|CH
klos|Klosters|46.87|9.88|Klosters||klosters-121|near|CH
flum|Flumserberg|47.09|9.28|Flumserberg||flumserberg-113|near|CH
savo|Savognin|46.6|9.6|Savognin||savognin-129|near|CH
garg|Gargellen|46.9676|9.9192|Gargellen|vorarlberg/gargellen||near|AT
galt|Galtür|46.9662|10.1622|Galtur|tyrol/galtuer-silvretta||near|AT
serf|Serfaus-Fiss-Ladis|47.0407|10.5962|Serfaus|tyrol/serfaus-fiss-ladis||near|AT
naud|Nauders|46.8754|10.5091|Nauders|tyrol/nauders||near|AT
kaun|Kaunertal|46.8642|10.7133|Kaunertal|tyrol/kaunertaler-glacier||near|AT
kuht|Kühtai|47.2142|11.025|Kuhtai|tyrol/kuehtai||near|AT
seef|Seefeld|47.3319|11.1998|Seefeld|tyrol/seefeld-rosshuette||near|AT
htux|Hintertux|47.1069|11.675|Hintertux|tyrol/hintertuxer-glacier||tawes:11250|AT
skiw|SkiWelt Wilder Kaiser|47.45|12.2439|Ellmau|tyrol/skiwelt-wilder-kaiser-brixental||near|AT
zell|Zell am See|47.3264|12.7723|Zell-am-See|salzburg/zell-am-see-schmittenhoehe||near|AT
kapr|Kaprun Kitzsteinhorn|47.2292|12.7265|Kaprun|salzburg/kitzsteinhorn-maiskogel-kaprun||near|AT
gast|Bad Gastein|47.1681|13.0973|Badgastein|salzburg/bad-hofgastein||near|AT
flac|Flachau|47.3534|13.3855|Flachau|salzburg/flachau||near|AT
schl|Schladming|47.3936|13.6932|Schladming|styria/schladming-planai-hochwurzen||near|AT
kats|Katschberg|47.0589|13.6164|Katschberg-Aineck|carinthia/katschberg||near|AT
hblu|Heiligenblut|47.0405|12.8409|Heiligenblut|carinthia/heiligenblut||near|AT
turr|Turracher Höhe|46.9144|13.875|Turracherhohe|styria/turracher-hoehe||near|AT
bkkh|Bad Kleinkirchheim|46.8124|13.7988|Bad-Kleinkirchheim|carinthia/bad-kleinkirchheim||near|AT
nass|Nassfeld|46.566|13.28|Nassfeld|carinthia/nassfeld-hermagor||near|AT
hsto|Hinterstoder|47.699|14.1567|Hinterstoder|upper-austria/hinterstoder||near|AT
garm|Garmisch-Partenkirchen|47.4722|11.0625|Garmisch-Partenkirchen|bavaria/garmisch-partenkirchen||near|DE
ober|Oberstdorf|47.41|10.28|Oberstdorf|||near|DE
abad|Alta Badia|46.6086|11.8951|Corvara|trentino/alta-badia||near|IT
kron|Kronplatz|46.74|11.96|Brunico|||near|IT
cana|Canazei|46.4835|11.8056|Canazei|trentino/canazei-belvedere||near|IT
arab|Arabba|46.4728|11.9682|Arabba|veneto/arabba-marmolada||near|IT
madc|Madonna di Campiglio|46.2252|10.8238|Madonna-di-Campiglio|trentino/madonna-di-campiglio||near|IT
tona|Passo Tonale|46.2594|10.5103|Passo-Tonale|trentino/pontedilegno-tonale-adamello-ski||near|IT
borm|Bormio|46.4638|10.3755|Bormio|lombardia/bormio||near|IT
made|Madesimo|46.4281|9.3428|Madesimo|lombardia/madesimo||near|IT
cpol|Champoluc|45.8333|7.7333|Champoluc|aosta-valley/champoluc-monterosa-ski||valle:Ayas - Alpe Aventine|IT
pila|Pila|45.6689|7.3167|Pila|aosta-valley/pila||near|IT
thui|La Thuile|45.7167|6.9475|La-Thuile|aosta-valley/la-thuile||valle:La Thuile - Villaret|IT
sest|Sestriere|44.9588|6.8758|Sestriere|piemonte/sestriere||near|IT
kgor|Kranjska Gora|46.4756|13.7585|Kranjska-Gora|slovenia/kranjska-gora||near|SI
voge|Vogel|46.2757|13.8351|Vogel|slovenia/vogel||near|SI
kani|Kanin|46.3515|13.4888|Kanin|slovenia/kanin-bovec||near|SI
krva|Krvavec|46.3013|14.5275|Krvavec|slovenia/krvavec||near|SI
""".strip().split('\n')]
for p in PL: p['lat'], p['lon'] = float(p['lat']), float(p['lon'])
SLF_META = {'ILI2': ('Les Collines', 2022), 'ZER4': ('Stafelalp', 2408), 'ZER2': ('Zermatt ZER2', 2752), 'ATT2': ('Lac des Vaux', 2550),
            'SAA4': ('Gibidum', 2680), 'BEV2': ('Valetta', 2512), 'WFJ2': ('Weissfluhjoch', 2536), 'CMA2': ('La Fuorcla', 2325),
            'TIT2': ('Titlisboden', 2149), 'GOS3': ('Gütsch', 2209), 'VDS2': ('Donin du Jour', 2385), 'FIR2': ('Schmidigen-Bidmeren', 2111),
            'SMN2': ('Ravaischer Salaas', 2512), 'BER2': ('Motta Bianca', 2447)}
TAWES_META = {'11308': ('Warth', 1478), '11316': ('Pitztaler Gletscher', 2864), '11127': ('Obergurgl', 1941), '11250': ('Hintertux', 1505),
              '8989044': ('Hahnenkamm', 1667), '11366': ('Saalbach', 975)}
LAT0, LAT1, LON0, LON1 = 43.9, 48.1, 5.2, 15.1  # kartets utstrekning
NOW = datetime.now(UTC).replace(microsecond=0)
SRC, ERR = {}, {}  # kilde -> [ok, totalt], kilde -> første feilmelding


def iso(dt): return dt.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ') if dt else None
def q(dt): return dt.astimezone(UTC).strftime('%Y-%m-%dT%H:%M')
def pt(s):
    dt = datetime.fromisoformat(s.replace('Z', '+00:00'))
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
def num(v): return None if v is None else (int(float(v)) if float(v).is_integer() else round(float(v), 1))
def tally(src, ok, err=None):
    SRC.setdefault(src, [0, 0]); SRC[src][1] += 1
    if ok: SRC[src][0] += 1
    elif err and src not in ERR: ERR[src] = str(err)[:200]


HOSTFAIL = {}
def get(url, tries=2, timeout=40):
    host, last = url.split('/')[2], None
    if HOSTFAIL.get(host, 0) >= 4: raise RuntimeError(f'hoppet over: {host} feilet gjentatte ganger')
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=timeout) as r:
                b = r.read()
            HOSTFAIL[host] = 0
            return b
        except urllib.error.HTTPError as e:
            last = f'HTTP {e.code}: {e.read()[:150].decode("utf-8", "replace")}'
            if 'request limit exceeded' in last.lower():  # dagskvote brukt opp: ikke prøv igjen, og hopp over resten mot samme vert
                HOSTFAIL[host] = 4; raise RuntimeError(last)
            if e.code not in (429, 500, 502, 503, 504): break
        except Exception as e:
            last = f'{type(e).__name__}: {e}'
        time.sleep(5 * (i + 1))
    HOSTFAIL[host] = HOSTFAIL.get(host, 0) + 1
    raise RuntimeError(last)


def find_t0(now):
    loc, c = now.astimezone(OSLO), []
    for d in (0, 1):
        day = (loc - timedelta(days=d)).date()
        for hh in (7, 19):
            t = datetime(day.year, day.month, day.day, hh, tzinfo=OSLO).astimezone(UTC)
            if t <= now: c.append(t)
    return max(c)


T0 = find_t0(NOW)
RUN = 'morgen' if T0.astimezone(OSLO).hour == 7 else 'kveld'

# ---------- GeoSphere (modell, 1 km): alle 36 punkter i én forespørsel ----------
GEO = 'https://dataset.api.hub.geosphere.at/v1/timeseries/forecast/nwp-v2-1h-1km'
def geo_req(start, end, offset):
    ll = '&'.join(f'lat_lon={p["lat"]},{p["lon"]}' for p in PL)
    d = json.loads(get(f'{GEO}?parameters=sf&{ll}&start={q(start)}&end={q(end)}&forecast_offset={offset}'))
    ts, feats, out = [pt(t) for t in d['timestamps']], d['features'], {}
    for f in feats:  # koble hvert gitterpunkt til nærmeste sted
        lon, lat = f['geometry']['coordinates'][:2]
        p = min(PL, key=lambda p: (p['lat'] - lat) ** 2 + (p['lon'] - lon) ** 2)
        if abs(p['lat'] - lat) < 0.03 and abs(p['lon'] - lon) < 0.03: out[p['key']] = f['properties']['parameters']['sf']['data']
    return pt(d['reference_time']), ts, out
def wsum(ts, vals, a, b):
    need, s, n = round((b - a).total_seconds() / 3600), 0.0, 0
    for t, v in zip(ts, vals):
        if a < t <= b:
            if v is None: return None
            s, n = s + v, n + 1
    return round(s, 2) if n == need else None
def geo_run(start, end, max_ref):
    last = None
    for off in range(0, 7):
        try:
            ref, ts, vals = geo_req(start, end, off)
        except RuntimeError as e:
            last = e
            if 'HTTP 4' in str(e): break
            continue
        if ref <= max_ref: return ref, ts, vals
    raise RuntimeError(last or 'fant ingen modellkjøring som dekker vinduet')

geo, m_prev, geo_ref = {}, {}, None
try:
    geo_ref, ts, vals = geo_run(T0, T0 + timedelta(hours=60), T0)
    for p in PL:
        v = vals.get(p['key'])
        geo[p['key']] = {f'h{h}': (wsum(ts, v, T0, T0 + timedelta(hours=h)) if v else None) for h in (12, 24, 48, 60)}
        tally('geosphere', v is not None and geo[p['key']]['h12'] is not None, 'mangler punkt')
except Exception as e:
    for p in PL: tally('geosphere', False, e)
try:
    _, ts, vals = geo_run(T0 - timedelta(hours=12), T0, T0 - timedelta(hours=12))
    for p in PL:
        v = vals.get(p['key']); m_prev[p['key']] = wsum(ts, v, T0 - timedelta(hours=12), T0) if v else None
        tally('geosphere_forrige', m_prev[p['key']] is not None, 'mangler timer')
except Exception as e:
    for p in PL: tally('geosphere_forrige', False, e)

# ---------- snow-forecast.com 6day/mid (modell + «Snow Conditions») ----------
PERIOD_END = {'AM': 12, 'PM': 18, 'night': 30}
def clean(s): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()
def row(h, name):
    m = re.search(r'<tr class="forecast-table__row[^"]*" data-row="%s"(.*?)</tr>' % re.escape(name), h, re.S)
    return re.findall(r'<td([^>]*)>(.*?)</td>', m.group(1), re.S) if m else []
def sf_val(cell):
    m = re.search(r'data-value="(-?[\d.]+)"', cell)
    if m: return float(m.group(1))
    t = clean(cell)
    return 0.0 if t in ('', '—', '-', '–') else float(t)
def sf_parse(h):
    t, r = clean(h), {}
    m = re.search(r'Issued by Snow-Forecast\.com at: (\d{1,2}) ?(am|pm) \(local time\) / (\d{1,2}) ([A-Z][a-z]{2}) (\d{4})', t)
    issued = None
    if m:
        hh = int(m.group(1)) % 12 + (12 if m.group(2) == 'pm' else 0)
        issued = datetime.strptime(f'{m.group(3)} {m.group(4)} {m.group(5)}', '%d %b %Y').replace(hour=hh, tzinfo=OSLO)
        r['issued'] = f'{m.group(1)} {m.group(2)} {int(m.group(3))} {m.group(4)}'
    me = re.search(r'Weather Forecast for .{0,80}? at (\d{3,4}) ?m', t)
    r['elev'] = int(me.group(1)) if me else None
    # Høyden på toppen, midt i fjellet og bunnen av anlegget, brukes til regnrisikoen i lavere terreng
    mt = re.search(r'Elevation (\d{3,4}) m (\d{3,4}) m (\d{3,4}) m', t)
    r['top'], r['mid'], r['bot'] = (int(x) for x in mt.groups()) if mt else (None, None, None)
    cols = []
    for a, c in row(h, 'days'):
        span = re.search(r'colspan="(\d+)"', a); dd = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', a + c)
        cols += [dd.group(1) if dd else None] * (int(span.group(1)) if span else 1)
    per = [clean(c) for _, c in row(h, 'time')]
    snow = [sf_val(c) for _, c in row(h, 'snow')]
    nmax, nmin = len(row(h, 'temperature-max')), len(row(h, 'temperature-min'))
    # Regn (mm) og frysenivå (m) midt i fjellet per periode. Valgfrie: mangler en rad eller har den feil lengde,
    # utelates feltet, og snøtallene brukes som før.
    extra = {}
    for name, key in (('rain', 'rain'), ('freezing-level', 'fl')):
        try:
            vals = [sf_val(c) for _, c in row(h, name)]
        except ValueError:
            continue
        if len(vals) == len(snow): extra[key] = vals
    counts = (len(cols), len(snow), nmax, nmin)
    p = None
    if len(set(counts + (len(per),))) == 1 and cols and None not in cols and set(per) <= set(PERIOD_END):
        p = []
        for i, (d, pp, cm) in enumerate(zip(cols, per, snow)):
            end = datetime.fromisoformat(d).replace(tzinfo=OSLO) + timedelta(hours=PERIOD_END[pp])
            if end.astimezone(UTC) > T0 and len(p) < 18:
                p.append({'d': d, 'p': pp, 'cm': num(cm), **{k: num(v[i]) for k, v in extra.items()}})
    r['p'], r['counts'] = p, '/'.join(map(str, counts))
    blk = (re.search(r'Snow Conditions (.{0,400})', t) or [None, ''])[1]
    def depth(lbl):
        mm = re.search(lbl + r': ?(—|\d+(?:\.\d+)?)', blk)
        return num(mm.group(1)) if mm and mm.group(1) != '—' else None
    last = None
    ml = re.search(r'Last snowfall: ?(\d{1,2}) ([A-Z][a-z]{2})(?: (\d{4}))?', blk)
    if ml:
        today = NOW.astimezone(OSLO).date()
        y = int(ml.group(3)) if ml.group(3) else today.year
        dt = datetime.strptime(f'{ml.group(1)} {ml.group(2)} {y}', '%d %b %Y').date()
        if not ml.group(3) and dt > today: dt = dt.replace(year=y - 1)
        last = dt.isoformat()
    sfc = {'top': depth('Top snow depth'), 'bot': depth('Bottom snow depth'), 'fresh': depth('Fresh snowfall depth'), 'last': last}
    r['sfc'] = sfc if any(v is not None for v in sfc.values()) else None
    r['stale'] = bool(issued and NOW - issued.astimezone(UTC) > timedelta(days=3))
    if r['stale']: r['p'], r['sfc'] = None, None
    return r
def sf_job(p):
    try:
        r = sf_parse(get(f'https://www.snow-forecast.com/resorts/{p["sf"]}/6day/mid').decode('utf-8', 'replace'))
        return p['key'], r, None
    except Exception as e:
        return p['key'], None, e
SF = {}
with ThreadPoolExecutor(3) as ex:
    for k, r, e in ex.map(sf_job, PL):
        SF[k] = r
        tally('snowforecast', bool(r and r.get('p')), e or ('utdatert side' if r and r.get('stale') else f'kolonner {r and r.get("counts")}'))

# ---------- Målestasjoner: SLF, GeoSphere TAWES, Valle d’Aosta ----------
def obs_from(series, tol=timedelta(hours=1)):
    s = sorted((t, v) for t, v in series if v is not None)
    past = [x for x in s if x[0] <= T0]
    if not past or T0 - past[-1][0] > timedelta(hours=3): return None
    tn, hn = past[-1]
    def at(target):
        b = min(s, key=lambda x: abs(x[0] - target))
        return b[1] if abs(b[0] - target) <= tol else None
    out = {'t': iso(tn), 'hs': round(hn, 1)}
    for hh in (12, 24, 48, 72, 168):
        v = at(tn - timedelta(hours=hh)); out[f'd{hh}'] = round(hn - v, 1) if v is not None else None
    try: n = new_snow([x for x in s if tn - timedelta(hours=24, minutes=30) <= x[0] <= tn], tn)
    except Exception: n = None  # anslaget skal aldri stoppe resten
    out['n24'] = None if n is None else round(max(n, out['d24'] or 0), 1)  # aldri mindre enn netto økning
    return out
def med(xs):
    xs = sorted(xs); n = len(xs)
    return (xs[(n - 1) // 2] + xs[n // 2]) / 2
def new_snow(s, tn, hours=24, step=1.0, max_drop=5.0):
    """Nysnøanslag (cm) for døgnet før tn: summen av økningene i snødybden time for time. Målingene glattes først
    (median innen ±30 min rundt hver hele time, så løpende median over tre timer), og en økning teller først når den er
    mer enn `step` cm over siste bunnpunkt, så støy fra sensoren ikke summeres opp. Snø som falt og satte seg igjen
    samme døgn, kommer dermed med, i motsetning til i netto endring. Faller snødybden brått (mer enn `max_drop` cm på en
    time: målefeil, eller snø som blåser bort), flyttes ikke bunnpunktet, så det som bygger seg opp igjen, ikke telles
    som ny snø før nivået fra før fallet er passert. Mangler start, slutt eller mer enn tre timer: None."""
    x = []
    for i in range(hours + 1):
        g = tn - timedelta(hours=hours - i)
        xs = [v for t, v in s if abs((t - g).total_seconds()) <= 1800]
        x.append(med(xs) if xs else None)
    if x[0] is None or x[-1] is None or sum(v is None for v in x) > 3: return None
    for i in range(1, len(x) - 1):  # fyll korte hull lineært
        if x[i] is None:
            j = next(k for k in range(i + 1, len(x)) if x[k] is not None)
            x[i] = x[i - 1] + (x[j] - x[i - 1]) / (j - i + 1)
    y = [med(x[max(0, i - 1):i + 2]) for i in range(len(x))]  # løpende median over tre timer (to i endene)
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

OBS = {}
slf_codes = sorted({c for p in PL if p['st'].startswith('slf:') for c in p['st'][4:].split(',')})
def slf_job(code):
    try:
        d = json.loads(get(f'https://measurement-api.slf.ch/public/api/imis/station/{code}/measurements?period_in_days=7'))
        return code, despike([(pt(r['measure_date']), float(r['HS'])) for r in d if r.get('HS') is not None]), None
    except Exception as e:
        return code, None, e
SLF = {}
with ThreadPoolExecutor(3) as ex:
    for code, ser, e in ex.map(slf_job, slf_codes):
        SLF[code] = obs_from(ser) if ser else None
        if e: ERR.setdefault('slf', f'{code}: {e}')
for p in PL:
    if not p['st'].startswith('slf:'): continue
    for code in p['st'][4:].split(','):
        o = SLF.get(code)
        if o:
            name, elev = SLF_META[code]
            OBS[p['key']] = {'src': 'SLF', 'station': f'{code} {name}', 'sid': code, 'elev': elev, **o}
            break
    tally('slf', p['key'] in OBS, ERR.get('slf') or 'ingen måling ved T0')

try:
    ids = sorted({p['st'][6:] for p in PL if p['st'].startswith('tawes:')})
    d = json.loads(get('https://dataset.api.hub.geosphere.at/v1/station/historical/tawes-v1-10min?parameters=SCHNEE&station_ids='
                       + ','.join(ids) + f'&start={q(T0 - timedelta(days=7, hours=2))}&end={q(T0)}'))
    ts = [pt(t) for t in d['timestamps']]
    TAW = {str(f['properties']['station']): obs_from(despike([(t, v) for t, v in zip(ts, f['properties']['parameters']['SCHNEE']['data']) if v is not None]))
           for f in d['features']}
except Exception as e:
    TAW = {}; ERR['tawes'] = str(e)[:200]
for p in PL:
    if p['st'].startswith('tawes:'):
        sid = p['st'][6:]; o = TAW.get(sid)
        if o: OBS[p['key']] = {'src': 'GeoSphere', 'station': f'TAWES {sid} {TAWES_META[sid][0]}', 'sid': sid, 'elev': TAWES_META[sid][1], **o}
        tally('tawes', bool(o), ERR.get('tawes') or 'ingen måling ved T0')

IT_MON = {m: i + 1 for i, m in enumerate('gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre'.split())}
def pdf_text(b):
    with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
        f.write(b); f.flush()
        try:
            return subprocess.run(['pdftotext', '-layout', f.name, '-'], capture_output=True, text=True, timeout=60).stdout
        except FileNotFoundError:
            import pypdf
            return '\n'.join(pg.extract_text(extraction_mode='layout') for pg in pypdf.PdfReader(f.name).pages)
VSEC = re.compile(r'^[ \t]*(\S[^\n]*?)[ \t]*\n[ \t]*Quota: (\d+) m s\.l\.m\.[^\n]*\n[ \t]*Coordinate WGS84: latitudine (\d+\.\d+); longitudine (\d+\.\d+)', re.M)
def valle_stations(text):  # alle stasjoner i én sone-PDF: navn -> (høyde, bredde, lengde, serie)
    hm = re.search(r'(\d{1,2}) (' + '|'.join(IT_MON) + r') (\d{4}) - (\d{2}):(\d{2})', text)
    if not hm: raise RuntimeError('fant ikke dato i PDF')
    ms, out = list(VSEC.finditer(text)), {}
    for i, m in enumerate(ms):
        sec = text[m.end():ms[i + 1].start() if i + 1 < len(ms) else len(text)]
        try: ser = valle_series(sec, int(hm.group(1)), IT_MON[hm.group(2)], int(hm.group(3)))
        except StopIteration: continue
        out[m.group(1).strip()] = (int(m.group(2)), float(m.group(3)), float(m.group(4)), ser)
    return out
def valle_series(sec, hday, hmon, hyear):
    sec = sec[:sec.find('Torna')] if 'Torna' in sec else sec[:4000]
    lines = sec.split('\n'); hdr = next(l for l in lines if 'Giorno-Ora' in l)
    cT, cH = hdr.find('T('), hdr.find('H(')
    out = []
    for l in lines:
        m = re.match(r'^\s*(\d{1,2}) - (\d{2}):(\d{2})', l)
        if not m: continue
        day = int(m.group(1)); mon, yr = hmon, hyear
        if day > hday:
            mon, yr = (12, yr - 1) if hmon == 1 else (hmon - 1, yr)
        t = datetime(yr, mon, day, int(m.group(2)), int(m.group(3)), tzinfo=ROME)
        for nm in re.finditer(r'-?\d+(?:\.\d+)?', l[m.end():]):
            pos = m.end() + nm.start()
            if abs(pos - cH) < abs(pos - cT): out.append((t.astimezone(UTC), float(nm.group(0))))
    return despike(out)
VALLE = {}
for z in 'ABCD':
    try:
        VALLE.update(valle_stations(pdf_text(get(f'https://cf.regione.vda.it/allegati/bollettini/dettaglio/nivometri_Zona_{z}.pdf', tries=3, timeout=60))))
        tally('valle_soner', True)
    except Exception as e:
        tally('valle_soner', False, f'sone {z}: {e}')
VOBS = {n: obs_from(v[3]) for n, v in VALLE.items()}
for p in PL:
    if p['st'].startswith('valle:'):
        name = p['st'][6:]; o = VOBS.get(name)
        if o: OBS[p['key']] = {'src': 'Valle d’Aosta', 'station': name.replace(' - ', ' '), 'sid': name, 'elev': VALLE[name][0], **o}
        tally('valle', bool(o), ERR.get('valle_soner') or ('ingen måling ved T0' if name in VALLE else f'fant ikke {name}'))

# ---------- Flere målestasjoner til kartet: alle snøstasjoner hos SLF (siste døgn), GeoSphere TAWES og Valle d’Aosta ----------
STATIONS = []
def st_add(sid, name, src, lat, lon, elev, o):
    if o and LAT0 <= lat <= LAT1 and LON0 <= lon <= LON1:
        STATIONS.append({'id': str(sid), 'name': name, 'src': src, 'lat': round(lat, 4), 'lon': round(lon, 4), 'elev': num(elev), **o})
try:
    meta = {x['code']: x for x in json.loads(get('https://measurement-api.slf.ch/public/api/imis/stations'))}
    by = {}
    for x in json.loads(get('https://measurement-api.slf.ch/public/api/imis/measurements', timeout=90)):
        if x.get('HS') is not None: by.setdefault(x['station_code'], []).append((pt(x['measure_date']), float(x['HS'])))
    for code, ser in sorted(by.items()):
        m = meta.get(code)
        o = obs_from(despike(ser)) if m else None
        if m: st_add(code, m.get('label') or code, 'SLF', m['lat'], m['lon'], m.get('elevation'), o)
        tally('slf_stasjoner', bool(o), 'ingen måling ved T0')
except Exception as e:
    tally('slf_stasjoner', False, e)
try:
    tm = json.loads(get('https://dataset.api.hub.geosphere.at/v1/station/historical/tawes-v1-10min/metadata'))
    alp = {x['id']: x for x in tm['stations'] if x.get('is_active') and 45.8 <= x['lat'] <= 47.9 and x['lon'] <= LON1 and (x.get('altitude') or 0) >= 700}
    d = json.loads(get('https://dataset.api.hub.geosphere.at/v1/station/historical/tawes-v1-10min?parameters=SCHNEE&station_ids='
                       + ','.join(sorted(alp)) + f'&start={q(T0 - timedelta(days=7, hours=2))}&end={q(T0)}', timeout=90))
    ts = [pt(t) for t in d['timestamps']]
    for f in d['features']:
        sid = str(f['properties']['station']); m = alp.get(sid)
        ser = [(t, v) for t, v in zip(ts, f['properties']['parameters']['SCHNEE']['data']) if v is not None]
        if not m or len(ser) < 10: continue
        o = obs_from(despike(ser))
        st_add(sid, m['name'].title(), 'GeoSphere', m['lat'], m['lon'], m.get('altitude'), o)
        tally('tawes_stasjoner', bool(o), 'ingen måling ved T0')
except Exception as e:
    tally('tawes_stasjoner', False, e)
for n, (elev, lat, lon, ser) in sorted(VALLE.items()):
    st_add(n, n.replace(' - ', ' '), 'Valle d’Aosta', lat, lon, elev, VOBS.get(n))
    tally('valle_stasjoner', bool(VOBS.get(n)), 'ingen måling ved T0')

# ---------- Nærmeste målestasjon for steder uten fast stasjon (høyst NEAR_KM unna) ----------
NEAR_KM, NEAR_MIN_ELEV = 12, 1100  # bare stasjoner i samme land og minst 1100 moh., så vi ikke låner tall fra dalbunnen eller over en fjellkjede
NEAR_CC = {'SLF': 'CH', 'GeoSphere': 'AT', 'Valle d’Aosta': 'IT'}
def km(a, b, c, d): return ((a - c) * 111.2) ** 2 + ((b - d) * 111.2 * 0.69) ** 2
NEAR = {}
for p in PL:
    if p['st'] != 'near' or p['key'] in OBS: continue
    cand = [s for s in STATIONS if NEAR_CC.get(s['src']) == p['cc'] and (s['elev'] or 0) >= NEAR_MIN_ELEV]
    best = min(cand, key=lambda s: km(p['lat'], p['lon'], s['lat'], s['lon']), default=None)
    if best and km(p['lat'], p['lon'], best['lat'], best['lon']) <= NEAR_KM ** 2: NEAR[p['key']] = best
# SLF-stasjonene på kartet kommer fra samleendepunktet, som bare dekker siste døgn: om morgenen mangler da målingen ved
# døgnets start. For stasjonene som brukes her, hentes stasjonens egne 7 døgn (som for de faste stasjonene).
with ThreadPoolExecutor(3) as ex:
    NEAR_SLF = {code: (obs_from(ser) if ser else None) for code, ser, e in ex.map(slf_job, sorted({b['id'] for b in NEAR.values() if b['src'] == 'SLF'}))}
for p in PL:
    if p['st'] != 'near': continue
    best = NEAR.get(p['key'])
    if best:
        o = (NEAR_SLF.get(best['id']) if best['src'] == 'SLF' else None) or {k: best.get(k) for k in ('t', 'hs', 'd12', 'd24', 'd48', 'd72', 'd168', 'n24')}
        OBS[p['key']] = {'src': best['src'], 'station': f'{best["name"]} (nærmeste)', 'sid': best['id'], 'elev': best['elev'], **o}
    tally('naermeste', p['key'] in OBS, f'ingen stasjon innen {NEAR_KM} km i samme land over {NEAR_MIN_ELEV} moh.')

# ---------- Rapportert snø: MySwitzerland (CH) og OnTheSnow (FR, AT, IT, DE, SI) ----------
def age_txt(hours): return f'{round(hours)} timer' if hours < 72 else f'{round(hours / 24)} døgn'
def mys_parse(h, url):
    t = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', h, flags=re.S)
    t = clean(re.sub(r'<[^>]+>', ' | ', t)); t = re.sub(r'(\s*\|\s*)+', ' | ', t)
    def cm(lbl):
        m = re.search(re.escape(lbl) + r'\s*\|\s*(?:at \d+ metres\s*\|\s*)?(\d+(?:\.\d+)?) cm', t)
        return num(m.group(1)) if m else None
    r = {'src': 'MySwitzerland', 'url': url, 't': None, 'ok': False, 'why': None, 'h24': cm('New snow in ski area (past 24h)'),
         'h24v': cm('New snow in resort (past 24h)'), 'h72': None, 'dTop': cm('Depth of snow on upper runs'),
         'dBot': cm('Depth of snow in resort'), 'base': None, 'lifts': None, 'km': None, 'opens': None}
    m = re.search(r'Lifts open \| (\d+)/(\d+)', t)
    if m: r['lifts'] = [int(m.group(1)), int(m.group(2))]
    m = re.search(r'Pistes open \(open today/total\) \| ([\d.]+)/([\d.]+) km', t)
    if m: r['km'] = [num(m.group(1)), num(m.group(2))]
    m = re.search(r'Last update: (\d{2})\.(\d{2})\.(\d{4}), (\d{2}):(\d{2})', t)
    if m: r['t'] = iso(datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)), int(m.group(4)), int(m.group(5)), tzinfo=ZRH))
    closed = not r['lifts'] or r['lifts'][0] == 0
    m = re.search(r'Start of season: \| (\d{2})\.(\d{2})\.(\d{4})', t)
    if m and closed:
        d = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
        if d >= NOW.astimezone(OSLO).date(): r['opens'] = d.isoformat()
    note = None
    if r['dTop'] is not None and r['dBot'] is not None and r['dBot'] > r['dTop']:
        r['dTop'] = r['dBot'] = None; note = 'snødybdene virker byttet om'
    age = (NOW - pt(r['t'])).total_seconds() / 3600 if r['t'] else None
    if 'does not provide current data' in t: r['why'] = 'stasjonen leverer ikke data'
    elif age is None: r['why'] = 'mangler tidspunkt'
    elif age > 36: r['why'] = f'rapporten er {age_txt(age)} gammel'
    elif r['h24'] is None and r['h24v'] is None: r['why'] = 'mangler snøtall'
    elif closed and not r['h24'] and not r['h24v']: r['why'] = 'stengt, bare nuller'
    else: r['ok'] = True
    if note: r['why'] = '; '.join(x for x in (r['why'], note) if x)
    return r
OTS_REF = re.compile(r'\$[0-9a-f]+')
def ots_record(h, slug):  # Next.js-data: postene viser til hverandre med «$id», så vi slår opp snow, lifts og status
    ch = re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', h, re.S)
    s = ''.join(json.loads('"' + c + '"') for c in ch).encode('utf-8', 'surrogatepass')
    # Hver post er «id:innhold» og linjeskift. Unntaket er tekstposter, «id:T<antall byte, heksadesimalt>,<tekst>»: de har ikke
    # linjeskift etter seg, så posten etter begynner rett bak teksten.
    refs, i = {}, 0
    while i < len(s):
        mm = re.compile(rb'([0-9a-z]*):(?:T([0-9a-f]+),)?').match(s, i)
        if mm and mm.group(2): i = mm.end() + int(mm.group(2), 16); continue
        e = s.find(b'\n', i); e = len(s) if e < 0 else e
        if mm: refs[mm.group(1).decode()] = s[mm.end():e].decode('utf-8', 'replace')
        i = e + 1
    def res(v):
        if isinstance(v, str) and OTS_REF.fullmatch(v) and v[1:] in refs:
            try: return json.loads(refs[v[1:]])
            except Exception: return None
        return v
    for raw in refs.values():
        if slug not in raw: continue
        try: stack = [json.loads(raw)]
        except Exception: continue
        while stack:
            o = stack.pop()
            if isinstance(o, dict):
                if o.get('slug') == slug and 'snow' in o and 'status' in o:
                    o = {**o, **{k: res(o.get(k)) for k in ('snow', 'lifts', 'status', 'km')}}
                    if isinstance(o['snow'], dict): return o
                stack.extend(o.values())
            elif isinstance(o, list): stack.extend(o)
    return None
def ots_rep(o, url):
    sn, li, km, st = o.get('snow') or {}, o.get('lifts') or {}, o.get('km') or {}, o.get('status') or {}
    t = pt(o['updatedAt']) if o.get('updatedAt') else None
    lo, lt, base, top = li.get('open'), li.get('total'), sn.get('base'), sn.get('summit')
    r = {'src': 'OnTheSnow', 'url': url, 't': iso(t), 'ok': False, 'why': None, 'h24': num(sn.get('last24')), 'h24v': None,
         'h72': num(sn.get('last72')), 'dTop': num(top), 'dBot': num(base),
         'base': None,  # dTop/dBot dekker snødybden
         'lifts': [lo, lt] if lo is not None and lt is not None else None,
         'km': [num(km.get('open')), num(km.get('total'))] if km.get('open') is not None and km.get('total') is not None else None, 'opens': None}
    od = st.get('openingDate')
    if not lo and od and od >= NOW.astimezone(OSLO).date().isoformat(): r['opens'] = od
    age = (NOW - t).total_seconds() / 3600 if t else None
    if age is None: r['why'] = 'mangler tidspunkt'
    elif not lo: r['why'], r['t'] = 'stengt', None  # stengt: rapportens tall og tidspunkt er ikke aktuelle
    elif age > 36: r['why'] = f'rapporten er {age_txt(age)} gammel'
    elif r['h24'] is None and r['h72'] is None: r['why'] = 'mangler snøtall'
    else: r['ok'] = True
    return r
def rep_job(p):
    try:
        if p['mys']:
            url = f'https://snow.myswitzerland.com/snow_reports/{p["mys"]}/'
            return p['key'], 'myswitzerland', mys_parse(get(url).decode('utf-8', 'replace'), url), None
        if p['ots']:
            url = f'https://www.onthesnow.co.uk/{p["ots"]}/skireport'
            o = ots_record(get(url).decode('utf-8', 'replace'), p['ots'].split('/')[1])
            return p['key'], 'onthesnow', (ots_rep(o, url) if o else None), (None if o else 'fant ikke stedet i sidens data')
    except Exception as e:
        return p['key'], ('myswitzerland' if p['mys'] else 'onthesnow'), None, e
    return p['key'], None, None, None
REP = {}
with ThreadPoolExecutor(3) as ex:
    for k, src, r, e in ex.map(rep_job, PL):
        if src: REP[k] = r; tally(src, r is not None, e)

# ---------- Open-Meteo: mange modeller side om side (snøfall i cm, 12-timersblokker fra T0) ----------
# nøkkel i appen: (Open-Meteo-modell, metadata-navn, visningsnavn)
OM_MODELS = [('ecmwf', 'ecmwf_ifs', 'ecmwf_ifs', 'ECMWF IFS 9 km'), ('aifs', 'ecmwf_aifs025_single', 'ecmwf_aifs025_single', 'ECMWF AIFS (KI)'),
             ('gfs', 'gfs_global', 'ncep_gfs013', 'GFS'), ('icon', 'icon_global', 'dwd_icon', 'ICON global'),
             ('iconeu', 'icon_eu', 'dwd_icon_eu', 'ICON-EU 7 km'), ('icond2', 'icon_d2', 'dwd_icon_d2', 'ICON-D2 2 km'),
             ('gdps', 'gem_global', 'cmc_gem_gdps_15km', 'GDPS (Canada)'), ('ch1', 'meteoswiss_icon_ch1', 'meteoswiss_icon_ch1', 'MeteoSwiss ICON-CH1 1 km'),
             ('ch2', 'meteoswiss_icon_ch2', 'meteoswiss_icon_ch2', 'MeteoSwiss ICON-CH2 2 km'), ('arpege', 'meteofrance_arpege_europe', 'meteofrance_arpege_europe', 'ARPEGE (Météo-France)'),
             ('ukmo', 'ukmo_global_deterministic_10km', 'ukmo_global_deterministic_10km', 'UK Met Office 10 km')]
OM_BLOCKS, OM_H = 28, (12, 24, 48, 72, 96, 120, 144, 168, 240, 336)  # 14 døgn frem
OM_ELEV = {p['key']: (SF.get(p['key']) or {}).get('elev') for p in PL}  # samme høyde som snow-forecast.com (midt i fjellet)
# Spar forespørsler: et sted innen 8 km fra et større sted (tidligere i PL) bruker modelldataene derfra
OM_R, OM_FROM, OM_PTS = 8, {}, []
for p in PL:
    r = next((q for q in OM_PTS if km(p['lat'], p['lon'], q['lat'], q['lon']) <= OM_R ** 2), None)
    if r: OM_FROM[p['key']] = r['key']; OM_ELEV[p['key']] = OM_ELEV[r['key']]
    else: OM_PTS.append(p)
def om_blocks(times, vals):
    out = []
    for i in range(OM_BLOCKS):
        a, b = T0 + timedelta(hours=12 * i), T0 + timedelta(hours=12 * (i + 1))
        hrs = [v for t, v in zip(times, vals) if a < t <= b]
        out.append(round(sum(hrs), 1) if len(hrs) == 12 and all(v is not None for v in hrs) else None)
    while len(out) > 12 and out[-1] is None: out.pop()  # kutt tomme blokker etter modellens rekkevidde (minst 6 døgn beholdes)
    return out
def om_req(host, path, models, chunk, extra=''):
    la = ','.join(str(p['lat']) for p in chunk); lo = ','.join(str(p['lon']) for p in chunk)
    el = ','.join(str(OM_ELEV[p['key']]) if OM_ELEV[p['key']] else 'nan' for p in chunk)
    url = (f'https://{host}/v1/{path}?latitude={la}&longitude={lo}&elevation={el}&hourly=snowfall&models={models}'
           f'&start_hour={q(T0)}&end_hour={q(T0 + timedelta(hours=12 * OM_BLOCKS))}&timezone=UTC{extra}')
    d = json.loads(get(url, timeout=90))
    return d if isinstance(d, list) else [d]
OM, OM_META, OM_ENS = {p['key']: {} for p in PL}, {}, {}
# Modelldataene hentes først fra grenen om-cache, som GitHub Actions i powcheck-repoet fyller rett før hver kjøring med
# Open-Meteos betalte nøkkel (tools/fetch_openmeteo.py). Mangler de eller passer de ikke, spørres Open-Meteos gratis-API
# direkte (det avviser ofte denne maskinen med HTTP 429 fordi IP-adressen deles med andre). OM_REQ sier hva som skal
# hentes og lagres i mrun.json (ikke latest.json, som er nær grensen på 256 KiB i appens database). Reserven brukes bare
# når punkt og høyde stemmer, vinduet dekkes og dataene er
# høyst 6 timer gamle; modellkjøringstidspunktene (omMeta) kommer da også derfra.
OM_REQ = {'models': [[m[1], m[2]] for m in OM_MODELS], 'pts': [[p['key'], p['lat'], p['lon'], OM_ELEV[p['key']]] for p in OM_PTS]}
OM_CACHE_URL = 'https://raw.githubusercontent.com/aoageo-eng/powcheck/om-cache/'
ROT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def fra_om_cache(navn):
    """Leser en fil i grenen om-cache med git, med tilgangen klonen skriptet ligger i har. Det virker også når repoet er
    privat. Går det ikke, prøves den åpne adressen, som bare finnes så lenge repoet er offentlig."""
    try:
        subprocess.run(['git', '-C', ROT, 'fetch', '-q', '--depth', '1', 'origin', '+om-cache:refs/powcheck/om-cache'],
                       check=True, capture_output=True, timeout=90, env=dict(os.environ, GIT_TERMINAL_PROMPT='0'))
        return subprocess.run(['git', '-C', ROT, 'show', 'refs/powcheck/om-cache:' + navn], check=True, capture_output=True, timeout=30).stdout
    except Exception:
        return get(f'{OM_CACHE_URL}{navn}?t={int(NOW.timestamp())}', timeout=60)  # spørrestrengen omgår mellomlagringen
OM_CACHE, OM_CACHE_PTS = {}, set()
def om_cache():
    if not OM_CACHE:
        try:
            c = json.loads(fra_om_cache('openmeteo.json'))
            f, times = pt(c['fetched']), [pt(t + ':00Z') for t in c['time']]
            if not NOW - timedelta(hours=6) <= f <= NOW + timedelta(minutes=10): raise RuntimeError(f'ikke fersk (hentet {iso(f)})')
            if times[0] > T0 or times[-1] < T0 + timedelta(hours=12 * OM_BLOCKS): raise RuntimeError(f'dekker ikke vinduet ({c["start"]}–{c["end"]})')
            OM_CACHE.update(c, times=times)
        except Exception as e:
            OM_CACHE['err'] = str(e)[:200]
    return None if 'err' in OM_CACHE else OM_CACHE
def om_from_cache(p):
    c = om_cache()
    e = c and c['points'].get(p['key'])
    if not e or [e['lat'], e['lon'], e['elev']] != [p['lat'], p['lon'], OM_ELEV[p['key']]]: return False
    for key, om, _, _ in OM_MODELS:
        b = om_blocks(c['times'], (e['snowfall'].get(om) if om in c['models'] else None) or [None] * len(c['times']))
        OM[p['key']][key] = b if any(v is not None for v in b) else None
    OM_CACHE_PTS.add(p['key'])
    return True
CHUNKS = [OM_PTS[i:i + 25] for i in range(0, len(OM_PTS), 25)]
for chunk in CHUNKS:
    chunk = [p for p in chunk if not om_from_cache(p)]  # punktene reserven dekker, spørres ikke direkte
    if not chunk: continue
    try:
        res = om_req('api.open-meteo.com', 'forecast', ','.join(m[1] for m in OM_MODELS), chunk)
        for p, d in zip(chunk, res):
            h = d['hourly']; times = [pt(t + ':00Z') for t in h['time']]
            for key, om, _, _ in OM_MODELS:
                b = om_blocks(times, h.get(f'snowfall_{om}') or [None] * len(times))
                OM[p['key']][key] = b if any(v is not None for v in b) else None
    except Exception as e:
        for p in chunk:
            for key, *_ in OM_MODELS: OM[p['key']][key] = None; ERR.setdefault('om_' + key, str(e)[:200])
for k, r in OM_FROM.items(): OM[k] = dict(OM[r])
for p in PL:
    for key, *_ in OM_MODELS: tally('om_' + key, (OM[p['key']].get(key) or [None])[0] is not None, 'ingen data for første 12 t (utenfor modellens område?)')
for key, _, meta, label in OM_MODELS + [('eps', None, 'ecmwf_ifs025_ensemble', 'ECMWF ENS (51 medlemmer)')]:
    try:
        if key != 'eps' and OM_CACHE_PTS:  # modelldataene kom fra reserven: kjøringstidspunktet derfra hører til dem
            t = OM_CACHE['meta'][meta]
        else:
            t = json.loads(get(f'https://api.open-meteo.com/data/{meta}/static/meta.json', tries=1, timeout=20))['last_run_initialisation_time']
        it = datetime.fromtimestamp(t, UTC)
        OM_META[key] = {'label': label, 'init': iso(it) if NOW - it < timedelta(days=3) else None}
    except Exception:
        OM_META[key] = {'label': label, 'init': None}
# Varsel mot fasit: døgnsummer for døgn 1, 2, 3, 4, 5 og 10 etter T0 (døgn d = T0+24(d-1) … T0+24d)
LEADS = (1, 2, 3, 4, 5, 10)
DAYS = tuple(range(1, 15))  # arkiv.json: alle døgn 1–14
def day_sum(b, d):
    if not b or len(b) < 2 * d: return None
    x, y = b[2 * d - 2], b[2 * d - 1]
    return None if x is None or y is None else round(x + y, 1)
ENS_DAY, ENS_D14 = {}, {}
# ECMWF-ensemblet: percentiler og sannsynlighet for samlet snø etter 12 t … 14 døgn
def pctl(xs, f):
    xs = sorted(xs); i = (len(xs) - 1) * f; lo = int(i); hi = min(lo + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (i - lo), 1)
def ens_set(key, members):
    """Percentiler, sannsynligheter og døgnmedianer for ett punkt fra medlemmenes 12-timersblokker (regnet fra T0)."""
    tot = {hh: [] for hh in OM_H}
    dsum = [[] for _ in LEADS]
    for b in members:
        for i, dd in enumerate(LEADS):
            v = day_sum(b, dd)
            if v is not None: dsum[i].append(v)
        for hh in OM_H:
            part = b[:hh // 12]
            if len(part) == hh // 12 and all(v is not None for v in part): tot[hh].append(sum(part))
    e = {'n': len(members), 'p10': [], 'p50': [], 'p90': [], 'pr10': [], 'pr20': []}
    for hh in OM_H:
        xs = tot[hh]; ok = len(xs) >= 0.8 * len(members) and xs
        e['p10'].append(pctl(xs, .1) if ok else None); e['p50'].append(pctl(xs, .5) if ok else None); e['p90'].append(pctl(xs, .9) if ok else None)
        e['pr10'].append(round(100 * sum(x >= 10 for x in xs) / len(xs)) if ok else None)
        e['pr20'].append(round(100 * sum(x >= 20 for x in xs) / len(xs)) if ok else None)
    OM_ENS[key] = e if e['p50'][0] is not None else None
    ENS_DAY[key] = [pctl(xs, .5) if xs and len(xs) >= 0.8 * len(members) else None for xs in dsum]
    # Til arkivet: døgnsummenes 10-, 50- og 90-persentil for døgn 1–14 (samme regel: minst 80 % av medlemmene har døgnet)
    d14 = [[v for v in (day_sum(b, dd) for b in members) if v is not None] for dd in DAYS]
    ENS_D14[key] = {a: [pctl(xs, f) if xs and len(xs) >= 0.8 * len(members) else None for xs in d14] for a, f in (('e10', .1), ('e', .5), ('e90', .9))}
# Først reserven: GitHub-jobben henter ensemblet med den betalte nøkkelen og lagrer medlemmenes 12-timersblokker regnet
# fra samme T0 i grenen om-cache (ensemble.json). Den brukes når den er fersk, gjelder samme T0 og punkt og høyde stemmer.
ENS_CACHE, ENS_CACHE_PTS = {}, set()
try:
    ec = json.loads(fra_om_cache('ensemble.json'))
    ef = pt(ec['fetched'])
    if not NOW - timedelta(hours=6) <= ef <= NOW + timedelta(minutes=10): raise RuntimeError(f'ikke fersk (hentet {iso(ef)})')
    if pt(ec['start'] + ':00Z') != T0 or ec.get('blocks') != OM_BLOCKS: raise RuntimeError(f'gjelder ikke denne kjøringen (start {ec["start"]})')
    ENS_CACHE.update(ec)
except Exception as e:
    ENS_CACHE['err'] = str(e)[:200]
ens_rest = []
for p in OM_PTS:
    ep = ENS_CACHE.get('points', {}).get(p['key'])
    if ep and [ep['lat'], ep['lon'], ep['elev']] == [p['lat'], p['lon'], OM_ELEV[p['key']]] and ep.get('b'):
        ens_set(p['key'], ep['b']); ENS_CACHE_PTS.add(p['key'])
    else:
        ens_rest.append(p)
for chunk in [ens_rest[i:i + 10] for i in range(0, len(ens_rest), 10)]:  # mindre biter: 51 medlemmer × 14 døgn er mye data
    try:
        res = om_req('ensemble-api.open-meteo.com', 'ensemble', 'ecmwf_ifs025', chunk)
        for p, d in zip(chunk, res):
            h = d['hourly']; times = [pt(t + ':00Z') for t in h['time']]
            ens_set(p['key'], [om_blocks(times, h[k]) for k in h if k.startswith('snowfall')])
    except Exception as e:
        for p in chunk: OM_ENS[p['key']] = None; ERR.setdefault('om_eps', str(e)[:200])
if ENS_CACHE_PTS:  # ensemblet kom fra reserven: kjøringstidspunktet derfra hører til det
    try:
        it = datetime.fromtimestamp(ENS_CACHE['meta']['ecmwf_ifs025_ensemble'], UTC)
        OM_META['eps']['init'] = iso(it) if NOW - it < timedelta(days=3) else None
    except Exception:
        pass
for k, r in OM_FROM.items(): OM_ENS[k] = OM_ENS.get(r); ENS_DAY[k] = ENS_DAY.get(r); ENS_D14[k] = ENS_D14.get(r)
for p in PL: tally('om_eps', OM_ENS.get(p['key']) is not None, 'ingen medlemmer med data')

# ---------- Bygg dokumentene ----------
places = {}
for p in PL:
    k, s = p['key'], SF.get(p['key'])
    places[k] = {'geo': geo.get(k, {'h12': None, 'h24': None, 'h48': None, 'h60': None}),
                 'sf': ({'issued': s.get('issued'), 'elev': s.get('elev'), 'top': s.get('top'), 'mid': s.get('mid'), 'bot': s.get('bot'),
                         'p': s.get('p')} if s and s.get('issued') else None),
                 'sfc': s.get('sfc') if s else None, 'obs': OBS.get(k), 'rep': REP.get(k),
                 'om': OM.get(k), 'omElev': OM_ELEV.get(k), 'omFrom': OM_FROM.get(k), 'eps': OM_ENS.get(k)}
NAME = {p['key']: p['name'] for p in PL}
def top(vals, n=3): return sorted(((v, k) for k, v in vals.items() if v is not None and v > 0), reverse=True)[:n]
notes = []
# Høydepunktene nevner bare steder med minst 1 mm vann, 1 cm målt økning eller 1 cm i modellmedianen. Mindre enn det er ikke
# snø å snakke om (og ble før skrevet som «0 mm vann»).
t24 = [(v, k) for v, k in top({k: (v or {}).get('h24') for k, v in geo.items()}) if v >= 1]
o12 = [(v, k) for v, k in top({k: o.get('d12') for k, o in OBS.items()}) if v >= 1]
fails = [k for k, (ok, n) in SRC.items() if ok < n and not k.endswith('_stasjoner') and k != 'naermeste' and not k.startswith('om_')]
omv = {}
for k, mods in OM.items():
    xs = sorted(sum(b[:2]) for b in (mods or {}).values() if b and b[0] is not None and b[1] is not None)
    if len(xs) >= 3: omv[k] = (xs[len(xs) // 2] if len(xs) % 2 else (xs[len(xs) // 2 - 1] + xs[len(xs) // 2]) / 2, len(xs))
tm = [(v, k) for v, k in top({k: v[0] for k, v in omv.items()}) if v >= 1]
if t24: notes.append('Mest snø ventes neste døgn i ' + ', '.join(f'{NAME[k]} ({v:.0f} mm vann)' for v, k in t24) + '.')
elif not tm: notes.append('Ingen snø av betydning ventes neste døgn: under 1 mm vann hos GeoSphere og under 1 cm i modellmedianen overalt.')
if o12: notes.append('Målt mest økning i snødybde siste 12 t: ' + ', '.join(f'{NAME[k]} (+' + f'{v:g}'.replace('.', ',') + ' cm)' for v, k in o12) + '.')
else: notes.append('Ingen målt økning i snødybde på 1 cm eller mer siste 12 t.')
if tm: notes.append('Modellmedianen (Open-Meteo) gir mest snø neste døgn i ' + ', '.join(NAME[k] + ' (' + f'{v:.1f}'.replace('.', ',') + f' cm, {omv[k][1]} modeller)' for v, k in tm) + '.')
omfail = [k[3:] for k, (ok, n) in SRC.items() if k.startswith('om_') and ok == 0]
if omfail: notes.append('Ingen data fra modellene: ' + ', '.join(omfail) + '.')
notes.append(f'Brukbar rapportert snø for {sum(1 for r in REP.values() if r and r["ok"])} steder.'
             + (' Ufullstendig fra: ' + ', '.join(fails) + '.' if fails else ''))
latest = {'updated': iso(NOW), 'run': RUN, 'windowStart': iso(T0), 'geoRef': iso(geo_ref), 'omMeta': OM_META, 'omH': list(OM_H), 'places': places, 'stations': STATIONS, 'notes': ' '.join(notes)}
run_id = T0.astimezone(UTC).strftime('%Y-%m-%dT%H')
def med3(xs):
    xs = sorted(xs); n = len(xs)
    if n < 3: return None
    return round(xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2, 1)
SF_END = {'AM': 12, 'PM': 18, 'night': 30}
def sf_day(s, d):
    if not s or not isinstance(s.get('p'), list): return None
    ends = []
    for q in s['p']:
        try:
            e = datetime.strptime(str(q['d'])[:10], '%Y-%m-%d').replace(tzinfo=OSLO) + timedelta(hours=SF_END.get(q.get('p'), 18))
            ends.append((e, float(q.get('cm') or 0)))
        except Exception: continue
    if not ends: return None
    a = T0 + timedelta(hours=24 * (d - 1) + (3 if d > 1 else 0)); b = T0 + timedelta(hours=24 * d + 3)
    if max(e for e, _ in ends) < b - timedelta(hours=9): return None  # dekker ikke hele døgnet
    return round(sum(c for e, c in ends if a < e <= b), 1)
FC, TR = {}, {}
for p in PL:
    k = p['key']; mods = OM.get(k) or {}; g0 = geo.get(k) or {}; r = REP.get(k)
    FC[k] = {'m': [med3([v for v in (day_sum(b, d) for b in mods.values() if b) if v is not None]) for d in LEADS],
             'e': ENS_DAY.get(k) or [None] * len(LEADS),
             's': [sf_day(SF.get(k), d) for d in LEADS],
             'g': [g0.get('h24'), round(g0['h48'] - g0['h24'], 1) if g0.get('h48') is not None and g0.get('h24') is not None else None]}
    FC[k] = {a: v for a, v in FC[k].items() if any(x is not None for x in v)}  # tomme serier tas ikke med
    rep24 = (r.get('h24') if r.get('h24') is not None else r.get('h24v')) if r and r.get('ok') else None
    TR[k] = {'rep': rep24, 'obs': (OBS.get(k) or {}).get('d24')}
run = {'start': iso(T0 - timedelta(hours=12)), 'end': iso(T0), 't': iso(T0),
       'm': {p['key']: m_prev.get(p['key']) for p in PL}, 'hs': {p['key']: (OBS.get(p['key']) or {}).get('hs') for p in PL},
       'leads': list(LEADS), 'fc': FC, 'tr': TR}
mrun = {'end': iso(T0), 't0': iso(T0), 'init': {k: v['init'] for k, v in OM_META.items()}, 'om': {key: {p['key']: OM[p['key']].get(key) for p in PL} for key, *_ in OM_MODELS}, 'omReq': OM_REQ}
# ---------- arkiv.json: kjøringens post i databasen for «Meldt mot kom» ----------
# fc: varslet snø per sted for døgn 1–14 etter T0 (døgn d = T0+24(d-1) … T0+24d), i cm snø: m = modellmedianen (minst 3
#     modeller), e/e10/e90 = ECMWF-ensemblets median og 10-/90-persentil av døgnsummene, s = snow-forecast.com,
#     om = hver modell; g = GeoSphere for døgn 1–2 i mm vann. Listene kuttes etter siste døgn med tall.
# obs: fasit ved T0 for steder med målestasjon: hs = snødybde, d24 = netto endring siste døgn, n24 = nysnøanslag (summen
#     av økningene time for time, se new_snow), sid/st/elev/km = stasjonen, høyden og avstanden fra stedet.
# st: de samme tallene for alle snøstasjonene på kartet, så fasiten kan regnes om senere.
SKEY = {'SLF': 'slf', 'GeoSphere': 'tawes', 'Valle d’Aosta': 'valle'}
def trim(xs):
    xs = list(xs) if xs else []
    while xs and xs[-1] is None: xs.pop()
    return xs
AFC, AOBS, ARKIV_ERR = {}, {}, None
try:  # en feil her skal ikke stoppe kartet: da skrives ingen arkiv.json, og feilen står i debug.json
    ST_POS = {(s['src'], str(s['id'])): s for s in STATIONS}
    for p in PL:
        k = p['key']; mods = OM.get(k) or {}; ed = ENS_D14.get(k) or {}
        f = {'m': trim(med3([v for v in (day_sum(b, d) for b in mods.values() if b) if v is not None]) for d in DAYS),
             'e': trim(ed.get('e')), 'e10': trim(ed.get('e10')), 'e90': trim(ed.get('e90')),
             's': trim(sf_day(SF.get(k), d) for d in DAYS), 'g': trim(FC[k].get('g')),
             'om': {m: trim(day_sum(b, d) for d in DAYS) for m, b in mods.items() if b}}
        f['om'] = {m: v for m, v in f['om'].items() if v}
        AFC[k] = {a: v for a, v in f.items() if v}
        o = OBS.get(k)
        if o:
            s = ST_POS.get((o['src'], str(o['sid'])))
            AOBS[k] = {'sid': f'{SKEY.get(o["src"], o["src"])}:{o["sid"]}', 'src': o['src'], 'st': o['station'], 'elev': o['elev'],
                       'km': round(km(p['lat'], p['lon'], s['lat'], s['lon']) ** 0.5, 1) if s else None,
                       't': o['t'], 'hs': o['hs'], 'd24': o.get('d24'), 'n24': o.get('n24')}
    arkiv = {'v': 2, 't0': iso(T0), 'run': RUN, 'updated': iso(NOW), 'days': len(DAYS), 'init': {k: v['init'] for k, v in OM_META.items()},
             'geoRef': iso(geo_ref), 'omFrom': OM_FROM, 'pl': {p['key']: [p['name'], p['cc'], p['lat'], p['lon']] for p in PL}, 'fc': AFC, 'obs': AOBS,
             'st': {f'{SKEY.get(s["src"], s["src"])}:{s["id"]}': {a: s[a] for a in ('t', 'hs', 'd24', 'n24') if s.get(a) is not None} for s in STATIONS}}
except Exception as e:
    arkiv, ARKIV_ERR = None, f'{type(e).__name__}: {e}'[:200]
debug = {'updated': iso(NOW), 'method': 'skript (direkte henting)', 'runId': run_id,
         'sources': {k: (f'ok {ok}/{n}' if ok == n else f'feil {ok}/{n}: {ERR.get(k, "")}') for k, (ok, n) in SRC.items()},
         'counts': {'sfP': sum(1 for v in places.values() if v['sf'] and v['sf']['p']), 'sfc': sum(1 for v in places.values() if v['sfc']),
                    'obs': sum(1 for v in places.values() if v['obs'] and v['obs'].get('hs') is not None),
                    'repOk': sum(1 for v in places.values() if v['rep'] and v['rep']['ok']), 'repNull': sum(1 for v in places.values() if not v['rep']),
                    'stations': len(STATIONS), 'omPoints': len(OM_PTS),
                    'fasit': len(AOBS), 'fasitN24': sum(1 for o in AOBS.values() if o['n24'] is not None)},
         'sfLen': {k: (len(v['sf']['p']) if v['sf'] and v['sf']['p'] is not None else None) for k, v in places.items()},
         'sfNote': {k: SF[k]['counts'] for k in SF if SF[k] and SF[k].get('p') is None}}
debug['sources']['sydtirol'] = 'ikke hentet ennå (agenten henter Val Gardena)'
debug['sources']['om_reserve'] = (f'brukt for {len(OM_CACHE_PTS)}/{len(OM_PTS)} punkter, hentet {OM_CACHE["fetched"]} ({OM_CACHE.get("via")})' if OM_CACHE_PTS
                                  else f'feil: {OM_CACHE["err"]}' if 'err' in OM_CACHE
                                  else 'feil: ingen punkter stemte med forespørselen' if OM_CACHE
                                  else 'ikke brukt (Open-Meteo svarte direkte)')
debug['sources']['om_eps_reserve'] = (f'brukt for {len(ENS_CACHE_PTS)}/{len(OM_PTS)} punkter, hentet {ENS_CACHE["fetched"]} ({ENS_CACHE.get("via")})' if ENS_CACHE_PTS
                                      else f'feil: {ENS_CACHE["err"]}' if 'err' in ENS_CACHE
                                      else 'feil: ingen punkter stemte med forespørselen')
debug['sources']['arkiv'] = f'feil: {ARKIV_ERR}' if ARKIV_ERR else f'ok: fasit for {len(AOBS)} steder, nysnøanslag for {sum(1 for o in AOBS.values() if o["n24"] is not None)}'
# Felt som er null, tas ikke med i geo, obs, rep, sfc og stasjonene i latest.json: PowCheck leser et manglende felt som
# null, og filen blir mindre. Ingen tall endres.
def nonull(d): return {k: v for k, v in d.items() if v is not None} if isinstance(d, dict) else d
latest_doc = dict(latest, places={k: {f: (nonull(v) if f in ('geo', 'obs', 'rep', 'sfc') else v) for f, v in p.items()} for k, p in latest['places'].items()},
                  stations=[nonull(s) for s in latest['stations']])
os.makedirs(OUT, exist_ok=True)
for name, doc in (('latest', latest_doc), ('run', run), ('mrun', mrun), ('arkiv', arkiv), ('debug', debug)):
    if doc is None: continue  # arkiv.json mangler bare når den feilet (se debug.json)
    with open(os.path.join(OUT, name + '.json'), 'w', encoding='utf-8') as f: json.dump(doc, f, ensure_ascii=False)
dead = SRC.get('geosphere', [0, 1])[0] == 0 and SRC.get('snowforecast', [0, 1])[0] == 0
print(json.dumps({'status': 'FEIL: ingen kilder svarte' if dead else 'ok', 'T0': iso(T0), 'run': RUN, 'run_id': run_id, 'geoRef': iso(geo_ref),
                  'sources': debug['sources'], 'counts': debug['counts'], 'notes': latest['notes']}, ensure_ascii=False, indent=1))
sys.exit(2 if dead else 0)
