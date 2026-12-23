# Arbeidsregler for PowCheck

Gjelder alle økter som endrer noe her, i og utenfor prosjektet «snøkart». Unntaket er de to planlagte oppdateringene
(«Snøkart Alpene – morgen» kl. 07:30 og «Snøkart Alpene – kveld» kl. 19:05): de følger bare sin egen oppskrift og endrer bare
`data/`.

## Før du begynner

- Les `README.md` (hvordan alt henger sammen) og de øverste punktene i `ENDRINGER.md` (hva som nettopp er gjort).
- Kjør `git fetch` og start fra `origin/main`. Flere økter jobber her samtidig, og nye data kommer inn morgen og kveld.

## Låste skript

`tools/snokart_fetch.py` og `tools/publish_snow.py` er låst med sha256 i begge de planlagte oppdateringene. Endres en av dem på
main uten at kontrollsummene byttes samtidig, stopper snødataene for Alpene.

- Endre dem bare når eieren har sagt ja til å bytte kontrollsummene i begge oppdateringene.
- Gjør begge deler rett etter hverandre, og ikke mens en oppdatering kjører (ca. kl. 07:30–07:55 og 19:05–19:30).
- Kontrollsummen regnes uten blanke tegn på slutten av filen, så `sha256sum` gir feil svar:
  `python3 -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read().rstrip()).hexdigest())" tools/snokart_fetch.py`

De andre skriptene i `tools/` er ikke låst.

## Publisering

- `main` er nettsiden: det som pushes, ligger ute etter et par minutter. Endringer går rett til main, uten pull request, med
  mindre eieren ber om noe annet.
- Aldri force-push til main. Blir en push avvist, kjør `git pull --rebase`. Kolliderer filer i `data/`, gjelder versjonen på main.
- Se at GitHub-jobbene og utrullingen av siden blir grønne etterpå.

## Test før publisering

- Alpene og Norge, på mobil (390 px bred) og PC, på norsk og engelsk, uten skriptfeil.
- Siden skal virke også når en datafil mangler eller er gammel.

## Etter hver endring

- Før en linje inn i `ENDRINGER.md`, og oppdater `README.md` når noe virker på en ny måte.
- Har en sak fått ny status, oppdater planen «PowCheck – plan og tidslinje» i Claude Docs. Den ligger utenfor repoet fordi
  repoet er offentlig.

## Innhold

- Ikke finn på, rund av eller juster tall. Si hva som er målt og hva som er modellert, og oppgi kilden.
- All tekst på sidene finnes på norsk og engelsk.
- Alt i repoet er offentlig, både på GitHub og på powcheck.no: ingen nøkler, passord, planer eller personopplysninger.
  Open-Meteo-nøkkelen ligger bare i GitHub-hemmeligheten `OPEN_METEO_API_KEY`.

## Filer som henger sammen

- `assets/site.css` og `assets/vaer.js` brukes av flere sider. Øk `?v=` på begge sidene når `vaer.js` endres.
- De norske stedene står både i `tools/norge_fetch.py` og i `norge/index.html`.
- `game/` er et eget spill (Kraton). Ikke rør det når oppgaven gjelder snøkartet.
