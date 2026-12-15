# PowCheck

Snøkart for Alpene: varslet snøfall, målt økning i snødybde og snø rapportert av skistedene.
Siden ligger på https://powcheck.no (GitHub Pages, publisert fra main).

## Slik henger det sammen

- `index.html` er hele kartet. Det leser dataene i `data/` og ser etter nye data hvert femte minutt.
- `data/` fylles av de planlagte oppdateringene kl. 07:30 og 19:05 (november–mars). Rett etter at
  skriptet har kjørt, kjører oppdateringen `tools/publish_snow.py` og dytter resultatet hit, før den
  skriver til appen «Snøkart Alpene» på claude.ai. Feil i appen stopper ikke nettsiden.
  - `latest.json` – siste kjøring
  - `runs.json` – kjøringene de siste 15 døgnene (nyeste først)
  - `mruns.json` – de siste 10 modellkjøringene
  - `version.json` – tidspunkt for siste publisering; siden henter de store filene bare når denne endres
  - `debug.json` – status for hver kilde i siste kjøring, også når oppdateringen feiler (til feilsøking)
  - `arkiv/` – alle kjøringer for alltid, én fil per måned (`ÅÅÅÅ-MM.json`), enkeltmodellenes døgnsummer i
    `arkiv/modeller/` og en oversikt i `arkiv/index.json`. Dette er historikken bak «Meldt mot kom».
- `meldt-mot-kom/index.html` (https://powcheck.no/meldt-mot-kom/) sammenligner varslene 1–5 og 10 døgn før
  med målt økning i snødybde for ett skisted over tid. Den leser `data/arkiv/`. Listen over skisteder
  (navn og land) er kopiert fra `index.html`: legges et sted til der, må det legges til her også.
- `tools/snokart_fetch.py` er skriptet som henter alle dataene. De planlagte oppdateringene kjører det fra en
  klon av repoet og kontrollerer sha256 først, så endres skriptet, må kontrollsummen i oppdateringene endres også.
- Modelldataene og ECMWF-ensemblet fra Open-Meteo hentes av GitHub Actions (`.github/workflows/openmeteo.yml` og
  `tools/fetch_openmeteo.py`) til grenen `om-cache` (`openmeteo.json` og `ensemble.json`). Oppdateringene starter
  jobben selv rett før skriptet og venter på den. Skriptet bruker resultatet først og spør Open-Meteo direkte bare
  når det mangler, er eldre enn 6 timer eller gjelder et annet kjøretidspunkt. Jobben bruker Open-Meteos betalte
  kundeserver med nøkkelen i hemmeligheten `OPEN_METEO_API_KEY` (Settings → Secrets and variables → Actions).
  Nøkkelen skal aldri ligge i repoet, som er offentlig.
- Domenet powcheck.no står i `CNAME`. Ikke slett filen: uten den mister siden domenet.
  DNS-postene ligger hos Gigahost.
- Skriftene ligger i `assets/fonts`, så siden henter ingenting fra andre nettsteder.

Endrer du `tools/publish_snow.py`, må kontrollsummen i de planlagte oppdateringene endres også.

## Datakilder

GeoSphere Austria, SLF, Provincia di Bolzano, Regione Valle d’Aosta, snow-forecast.com,
MySwitzerland, OnTheSnow og Open-Meteo (CC BY 4.0). Tallene tilhører de respektive kildene.
