# PowCheck

Snøkart for Alpene: varslet snøfall, målt økning i snødybde og snø rapportert av skistedene.
Siden ligger på https://powcheck.anolageo.com og vises på anolageo.com/powcheck.

## Slik henger det sammen

- `index.html` er hele kartet. Det leser dataene i `data/` og ser etter nye data hvert femte minutt.
- `data/` fylles av de planlagte oppdateringene kl. 07:30 og 19:05 (november–mars). Etter at
  oppdateringen har skrevet til appen «Snøkart Alpene» på claude.ai, kjører den
  `tools/publish_snow.py` og dytter resultatet hit:
  - `latest.json` – siste kjøring
  - `runs.json` – kjøringene de siste 15 døgnene (nyeste først)
  - `mruns.json` – de siste 10 modellkjøringene
  - `version.json` – tidspunkt for siste publisering; siden henter de store filene bare når denne endres
- `CNAME` setter adressen powcheck.anolageo.com for GitHub Pages.
- Skriftene ligger i `assets/fonts`, så siden henter ingenting fra andre nettsteder.

Endrer du `tools/publish_snow.py`, må kontrollsummen i de planlagte oppdateringene endres også.

## Datakilder

GeoSphere Austria, SLF, Provincia di Bolzano, Regione Valle d’Aosta, snow-forecast.com,
MySwitzerland, OnTheSnow og Open-Meteo (CC BY 4.0). Tallene tilhører de respektive kildene.
