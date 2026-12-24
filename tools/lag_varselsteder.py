#!/usr/bin/env python3
"""Lager varsel/steder.json fra stedslistene i index.html og norge/index.html. Kjør på nytt når et sted legges til eller bytter navn.
Varseltjenesten (varsel/server/) henter filen fra powcheck.no for å kontrollere stedet og sette navnet i e-postene."""
import json, pathlib, re
R = pathlib.Path(__file__).resolve().parent.parent
def steder(fil):
    m = re.search(r'const PLACES ?= ?(\[\[.*?\]\]);', (R / fil).read_text(encoding='utf-8'), re.S)
    return {p[0]: p[1] for p in json.loads(m.group(1))}
ut = {'alpene': steder('index.html'), 'norge': steder('norge/index.html')}
(R / 'varsel/steder.json').write_text(json.dumps(ut, ensure_ascii=False, indent=0) + '\n', encoding='utf-8')
print({k: len(v) for k, v in ut.items()})
