# PowCheck

Snøkart for Alpene: varslet snøfall, målt økning i snødybde og snø rapportert av skistedene.
Siden ligger på https://aoageo-eng.github.io/powcheck/ (GitHub Pages, publisert fra main).

## Slik henger det sammen

- `index.html` er hele kartet. Det leser dataene i `data/` og ser etter nye data hvert femte minutt.
- `data/` fylles av de planlagte oppdateringene kl. 07:30 og 19:05 (november–mars). Etter at
  oppdateringen har skrevet til appen «Snøkart Alpene» på claude.ai, kjører den
  `tools/publish_snow.py` og dytter resultatet hit:
  - `latest.json` – siste kjøring
  - `runs.json` – kjøringene de siste 15 døgnene (nyeste først)
  - `mruns.json` – de siste 10 modellkjøringene
  - `version.json` – tidspunkt for siste publisering; siden henter de store filene bare når denne endres
- Vil du bruke et eget domene senere, legg det inn under Settings → Pages → Custom domain.
- Skriftene ligger i `assets/fonts`, så siden henter ingenting fra andre nettsteder.

Endrer du `tools/publish_snow.py`, må kontrollsummen i de planlagte oppdateringene endres også.

## Datakilder

GeoSphere Austria, SLF, Provincia di Bolzano, Regione Valle d’Aosta, snow-forecast.com,
MySwitzerland, OnTheSnow og Open-Meteo (CC BY 4.0). Tallene tilhører de respektive kildene.
