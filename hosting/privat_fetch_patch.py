"""Legger git-lesing av om-cache inn i snokart_fetch.py (og fasit_backfill.py). Virker på gammel og ny utgave av skriptet."""
import sys
def r(s,a,b):
    assert s.count(a)==1,(a[:70],s.count(a)); return s.replace(a,b)
p=sys.argv[1]; s=open(p,encoding='utf-8').read()
if 'def fra_om_cache' in s: sys.exit('allerede lagt inn')
s=r(s,"OM_CACHE_URL = 'https://raw.githubusercontent.com/aoageo-eng/powcheck/om-cache/openmeteo.json'\n",
'''OM_CACHE_URL = 'https://raw.githubusercontent.com/aoageo-eng/powcheck/om-cache/'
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
''')
s=r(s,"json.loads(get(f'{OM_CACHE_URL}?t={int(NOW.timestamp())}', timeout=60))  # spørrestrengen omgår mellomlagringen","json.loads(fra_om_cache('openmeteo.json'))")
s=r(s,"ENS_CACHE_URL = 'https://raw.githubusercontent.com/aoageo-eng/powcheck/om-cache/ensemble.json'\n","")
s=r(s,"json.loads(get(f'{ENS_CACHE_URL}?t={int(NOW.timestamp())}', timeout=60))  # spørrestrengen omgår mellomlagringen","json.loads(fra_om_cache('ensemble.json'))")
open(p,'w',encoding='utf-8').write(s)
