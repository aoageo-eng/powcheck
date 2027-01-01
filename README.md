# PowCheck

Snøkart for Alpene og Norge: varslet snøfall, målt økning i snødybde og snø rapportert av skistedene.
Siden ligger på https://powcheck.no (Alpene) og https://powcheck.no/norge/ (Norge), på GitHub Pages fra main.
Fanene øverst bytter mellom Alpene og Norge. Felles stiler for fanene, snøskredboksen og bunnteksten ligger i
`assets/site.css`.

Endringene på siden står i `ENDRINGER.md`, og reglene for den som skal endre noe, i `CLAUDE.md`.

## Slik henger det sammen

- `index.html` er hele kartet. Det leser dataene i `data/` og ser etter nye data hvert femte minutt.
  Snøfargene (varmekartet) regnes ut i en egen tråd i nettleseren (Web Worker) med de samme funksjonene og det samme
  resultatet som før, så siden ikke fryser mens flaten regnes. 3D-kartet (three.js i `assets/three/`) tegnes bare
  når kameraet beveger seg eller avspillingen går, én gang per skjermbilde, og senker oppløsningen selv når bildene kommer
  for sjelden. Når det står stille, tegnes ett skarpt bilde og så ingenting. Snøfargene legges oppå terrenget av grafikkortet. Siden starter med det flate kartet, og 3D hentes først når man
  velger det. Nettleseren husker valget. Uten grafikkort (bare programvaretegning) starter siden flatt også for dem som har valgt 3D. Kartet tegnes på nytt når bredden endres, ikke når bare høyden gjør det (adresselinjen på mobil).
- `assets/farger.js` er fargeskalaen for snømengde på begge kartene: ti faste trinn fra 1 til 100+ cm, og båndet med tall under
  kartet. Samme farge betyr samme antall cm uansett periode og kilde. Endres filen, må `?v=` økes på begge sidene.
- `assets/soyler.js` er søylene i stedskortet på begge sidene. Kortet følger alltid perioden som er valgt over kartet, forover og
  bakover. Søylene kommer fra samme kilde som tallet i kortet, og summen av dem er tallet på kartet. For modellmedianen og
  ECMWF-ensemblet er hver søyle økningen i medianen av samlet snø (summen av medianene per 12 timer er et annet tall).
  Oppgir kilden bare en sum for et lengre tidsrom, er søylen like bred som tidsrommet. Avspillingen bruker de samme tallene.
- `assets/tid.js` er linjen under kartet og navnene på periodene («neste 2 døgn», «helgen 2.–3. jan»). Uten kryss for «Velg intervall» gjelder
  periodeknappene over kartet, og linjen er bare avspillingen i Alpene. Med kryss kan begge ender dras i halve døgn, og tallet er snøen mellom
  dem: summen av 12-timersblokkene for én modell, medianen av modellenes summer, eller hvor mye medianen i ECMWF-ensemblet øker. En dag er
  døgnet som slutter kl. 19. Intervallet lagres ikke. Endres filen, må `?v=` økes på begge sidene.
- «Auto» i Alpene setter sammen én kilde per halvdøgn: GeoSphere det første døgnet, snow-forecast.com så langt det rekker for minst 90 % av
  stedene (vanligvis rundt fem døgn), og deretter økningen i medianen fra ECMWF-ensemblet (`ens.json`). Skiftet kommer på samme tidspunkt over hele
  kartet. Hvert halvdøgn har samme tall uansett periode, så summen faller aldri når perioden blir lengre. Uten `ens.json` brukes modellmedianen.
- `assets/favoritter.js` er favorittstedene på begge kartene: stjernen i stedskortet og linjen under «Mest snø». Linjen viser tallet for
  det som er valgt over kartet, og er skjult når det ikke er noen favoritter og når Norge viser «Målt». Listen ligger bare i nettleseren
  (`powcheck-fav` i localStorage).
- `assets/dele-alpene.jpg` og `assets/dele-norge.jpg` (1200 × 630) er bildene som vises når noen deler en lenke (`og:image`). Fargene i
  dem er et eksempel fra 28. og 29. desember 2026, ikke dagens varsel, så de har ingen tall.
- `data/` fylles av de planlagte oppdateringene kl. 07:30 og 19:05 (november–mars). Rett etter at
  skriptet har kjørt, kjører oppdateringen `tools/publish_snow.py` og dytter resultatet hit.
  (Appen «Snøkart Alpene» på claude.ai var forløperen til PowCheck og oppdateres ikke lenger.)
  - `latest.json` – siste kjøring
  - `runs.json` – kjøringene de siste 15 døgnene (nyeste først)
  - `mruns.json` – de siste 10 modellkjøringene
  - `version.json` – tidspunkt for siste publisering; siden henter de store filene bare når denne endres
  - `vaer.json` – vind og temperatur i fjellhøyde for stedene i Alpene (se «Vind og temperatur» under)
  - `historikk.json` – målt nysnø per 12 timer ved målestasjonene de siste 15 døgnene (se «Snøhistorikken» under)
  - `ens.json` – medianen i ECMWF-ensemblet etter hver 12. time i 14 døgn. Lages av `tools/ens12.py` i Norge-jobben (fra `om-cache`)
    og i `Fyll`. Siden bruker et sted bare når tallene stemmer med `eps` i `latest.json`, ellers vises bredere søyler
  - `debug.json` – status for hver kilde i siste kjøring, også når oppdateringen feiler (til feilsøking)
  - `arkiv/kjoringer/ÅÅÅÅ-MM/ÅÅÅÅ-MM-DDTHH.json` – **databasen bak «Meldt mot kom»**: én post per kjøring
    (`arkiv.json` fra skriptet), lagret for alltid. Se «Databasen» under.
  - `arkiv/stasjoner.json` – navn, kilde, posisjon og høyde for alle snøstasjonene som har vært med
  - `fasit/` – bygges på nytt fra databasen ved hver oppdatering og er det siden «Meldt mot kom» leser:
    `index.json` (stedene med fasit og kildene), `steder/STED/ÅÅÅÅ-MM.json` (fasit og varsler per døgn) og
    `statistikk.json` (summer for alle steder og per land, hele perioden og siste 30 døgn)
  - `arkiv/ÅÅÅÅ-MM.json`, `arkiv/modeller/` og `arkiv/index.json` – det eldre arkivformatet (døgn 1–5 og 10),
    som fortsatt skrives. Alt som står der, er også i databasen.
- `meldt-mot-kom/index.html` (https://powcheck.no/meldt-mot-kom/) sammenligner varslene 1–14 døgn før med
  fasiten, for ett skisted over tid og for alle stedene samlet (totalt og per land), og lar deg laste ned
  tallene som CSV. Den leser `data/fasit/`, og stedsnavnene kommer derfra. Med `?omrade=norge` viser samme side Norge
  fra `data/norge/fasit/` (se «Meldt mot kom for Norge»). Kilder med under halvparten så mange døgn som de andre står i grått,
  for et snitt fra få og snørike døgn kan ikke sammenlignes med de andre.
- `tools/snokart_fetch.py` er skriptet som henter alle dataene. De planlagte oppdateringene kjører det fra en
  klon av repoet og kontrollerer sha256 først, så endres skriptet, må kontrollsummen i oppdateringene endres også.
- Modelldataene og ECMWF-ensemblet fra Open-Meteo hentes av GitHub Actions (`.github/workflows/openmeteo.yml` og
  `tools/fetch_openmeteo.py`) til grenen `om-cache` (`openmeteo.json` og `ensemble.json`). Oppdateringene starter
  jobben selv rett før skriptet og venter på den. Skriptet bruker resultatet først og spør Open-Meteo direkte bare
  når det mangler, er eldre enn 6 timer eller gjelder et annet kjøretidspunkt. Jobben bruker Open-Meteos betalte
  kundeserver med nøkkelen i hemmeligheten `OPEN_METEO_API_KEY` (Settings → Secrets and variables → Actions).
  Nøkkelen skal aldri ligge i repoet, som er offentlig.
- Jobben `Fyll` (`.github/workflows/fyll.yml` og `tools/fyll_modeller.py`) fyller inn nyere modellkjøringer ca. kl. 11 og 23
  norsk tid. ECMWF 9 km, UK Met Office og ECMWF-ensemblet er ikke klare til de faste oppdateringene. Den bytter bare
  modelltallene i `data/latest.json` (feltet `modeller` sier når) og starter så Norge-jobben. `runs.json`, `mruns.json`,
  arkivene og `published` i `version.json` står urørt, så etterprøvingen og e-postvarslene gjelder tallene fra kl. 07:30 og
  19:05. Sidene laster tallene på nytt når `fylt` i `version.json` endres. Jobben bruker ikke `om-cache`. Timeplanen er i UTC og
  gjelder vintertid. GitHub starter den ofte flere timer for sent eller ikke i det hele tatt, så to planlagte oppgaver i Claude
  («Snøkart – ferskere modeller kl. 11» og «kl. 23») starter den kl. 11:02 og 23:02 norsk tid, november–mars. GitHubs egen
  timeplan står som reserve: er tallene alt ferske, stopper jobben etter noen sekunder.
- `norge/index.html` er Norge-kartet: 58 skisentre og toppturområder (to av skisentrene ligger i Sverige) og et rutenett på 25 km over fastlands-Norge.
  Dataene lages av `tools/norge_fetch.py`, som jobben `.github/workflows/norge.yml` kjører rett etter Open-Meteo-jobben (altså ved hver oppdatering).
  Jobben legger resultatet rett i `data/norge/` på main:
  - `latest.json` – stedene: 12-timersblokker per modell fremover (`b`) og bakover (`pb`, modellert), ECMWF-ensemblet
  - `vaer.json` – vind og temperatur i fjellhøyde for stedene (se «Vind og temperatur» under)
  - `grid.json` – rutenettet per modell: snøen i hvert halvdøgn 14 døgn fremover (`fd`, i mm, lagt sammen gir det summene avrundet til 0,1 cm) og
    summer for 12 t–7 døgn bakover (`p`, i cm). Siden leser også eldre filer med summer fremover (`f`); da stopper slideren bare ved tidspunktene i `fh`
  - `version.json` – siden henter de store filene bare når denne endres. Mangler den, hentes dataene likevel når kartet er tomt
  - `arkiv/ÅÅÅÅ-MM.json` – døgnsummer dag 1–5 per sted og modell for hver kjøring, til senere etterprøving
  - `met.json` – varselet fra Meteorologisk institutt og `stasjoner.json` – målt snødybde (se «MET Norge og målinger» under)
  Feiler Norge-steget, påvirker det ikke Alpe-dataene. Stedslisten står både i `tools/norge_fetch.py` og i
  `norge/index.html` (med kartkoordinater): legges et sted til, må det legges til begge steder.
  Et klikk på et sted, i kartet eller i listen, åpner stedskortet: rett under kartet på mobil og ved siden av kartet på
  brede skjermer (fra 900 px). Det viser varselet, bunn og topp, hvor høyt det kan regne, vind og temperatur og snøen per
  12 timer. Bunn og topp (`HTS` i siden) er hentet fra skiresort.com 23. desember 2026.
  Grunnkartet (Natural Earth, UTM sone 33) og høydekurvene (Copernicus DEM via Open-Meteo) er lagt inn i siden.
  Ensemblets median etter hver 12. time ligger i `eps.c` for hvert sted.
  «Har kommet» er modellert, ikke målt. Målt snødybde ligger under «Målt». Målinger fra NVE (seNorge, Varsom) er ikke med.
- Domenet powcheck.no står i `CNAME`. Ikke slett filen: uten den mister siden domenet.
  DNS-postene ligger hos Gigahost.
- Skriftene ligger i `assets/fonts`, så siden henter ingenting fra andre nettsteder.

Endrer du `tools/publish_snow.py`, må kontrollsummen i de planlagte oppdateringene endres også.

## Snøhistorikken (det som har kommet i Alpene)

Jobben `Historikk` (`.github/workflows/historikk.yml` og `tools/historikk.py`) starter når en fast oppdatering legger inn nye målinger, og
skriver `data/historikk.json`. Den henter ingenting utenfra: tallene er fra `latest.json`, `mruns.json` og git-historikken, så en
kjøring som mangler, fylles inn neste gang. Siden henter filen på nytt når den er eldre enn `latest.json`.

- Målt nysnø er summen av økningene i snødybden, 12 timer for 12 timer. Før 28. desember 2026 viste siden netto endring over hele
  perioden, som ofte er 0 etter noen døgn fordi snøen setter seg. Reglene for støy og målefeil står øverst i skriptet.
- Kontrollert mot nysnøanslaget time for time i databasen (6.–17. desember 2026): 633 døgn ved GeoSphere-stasjonene ga 790 cm
  mot 862, og 99 % av døgnene lå innen 2 cm. 104 døgn ved SLF-stasjonene, nesten uten snø, ga 63 cm mot 101 (85 % innen 2 cm). Tallet er altså heller for lavt enn for
  høyt.
- Minst tre firedeler av perioden må ha målinger. Mangler noe, står det i kortet hvor mye som er dekket.
- Mangler GeoSphere-modellen for en periode, brukes modellmedianen fra Open-Meteo-kjøringen som startet da perioden begynte
  (`om` i filen), og kilden sier det.

## Webhotellet hos Gigahost (prøves)

`hosting/hent.php` kjøres av cron på webhotellet. Det ser etter ny commit på main, laster den ned og legger ut det som er endret.
Verktøy, jobber, arkiv og dokumentasjon legges aldri ut. Nye filer som nettsiden trenger, må tillates i `skalUt()`. Innstillingene
ligger i `hoved.php` (hovedsiden) og `test.php` (testsiden) på webhotellet, aldri i repoet.

- Hovedsiden ligger i `public_html`, og varseltjenesten i undermappen `public_html/varsel`. Undermappen arver `.htaccess` fra hovedsiden,
  så skriptet lager en egen til den. Endres hodene i `varsel/server/varsel/index.php`, må `varselHtaccess()` endres også.
- Skriptet på webhotellet oppdateres ikke av seg selv når `hosting/hent.php` endres.

## Om-siden

`om/index.html` (https://powcheck.no/om/) presenterer PowCheck på norsk og engelsk. Skjermbildene og Chamonix-eksempelet (`TALL` i
skriptet) er fra 28. desember 2026 og oppdateres ikke av seg selv; datoene står på siden. Treff, snødøgn og falske alarmer leses fra
`data/fasit/statistikk.json`. Endres antall steder,
modeller eller perioder, må teksten endres samtidig.

## Personvernsiden

`personvern/index.html` (https://powcheck.no/personvern/) forklarer på norsk og engelsk hva som lagres og hvor lenge. Endres det hva
siden, varseltjenesten eller målingen lagrer, må teksten og datoen nederst endres samtidig.

## PowCheck-varsel (e-post om nysnø)

Slått på 25. desember 2026. Tjenesten kjører på webhotellet hos Gigahost (varsel.powcheck.no), og cron ser etter nye varsler hvert
15. minutt. Filene der oppdateres ikke av seg selv når `varsel/server/` endres. Oppsettet står i `varsel/server/OPPSETT.md`.

- `assets/varsel.js` lager knappen ved siden av hvert sted (stedskortet og listen, Alpene og Norge) og skjemaet: mengde
  (1–200 cm), periode (1, 2, 3, 5, 7 eller 10 døgn) og e-post. Er `API` øverst i filen tom, vises ingenting på sidene.
- `varsel/server/` er PHP-tjenesten som ligger på varsel.powcheck.no: `varsel/index.php` tar imot skjemaet og viser sidene
  bak lenkene i e-postene, og `varsel-privat/send.php` kjøres av cron, sjekker hvert varsel én gang per oppdatering og sender.
- Regelen står både i `assets/varsel.js` og i `varsel-privat/lib.php`: medianen av modellene som dekker hele perioden (minst
  tre), sammenlignet med grensen. Den kan avvike fra «Auto» på kartet. Etter et varsel kommer det ikke et nytt for samme valg
  før perioden er over. Er dataene mer enn 18 timer gamle, sendes ingenting.
- Et varsel må bekreftes fra e-posten. Ubekreftede slettes etter to døgn, resten 1. juni. Ingen sporing i e-postene.
- `varsel/steder.json` lages av `tools/lag_varselsteder.py`. Kjør det når et sted legges til eller bytter navn.
- `?sted=nøkkel` i adressen åpner kortet for stedet.

## MET Norge og målinger (Norge-siden)

Jobben `.github/workflows/met.yml` går hver tredje time fra november til mars og rett etter Norge-jobben.

- `tools/met_fetch.py` henter Locationforecast fra api.met.no for stedene på Norge-siden, det samme varselet som vises på Yr, og skriver
  `data/norge/met.json`: snø (`b`, cm) og nedbør (`mm`) i 12-timersblokker fra samme `t0` som `latest.json`. MET oppgir ikke snø.
  Andelen snø går jevnt fra alt ved 0 °C til ingenting ved 2 °C, og 1 mm gir 0,7 cm, som hos Open-Meteo. Varselet begynner ved
  inneværende time, så timene fra `t0` til nå tas fra forrige henting (`h`). Stemmer ikke `t0`, bruker siden modellene som før.
- «Auto» for stedene er MET Norge så langt varselet rekker (9–10 døgn). Er perioden lengre, legges modellmedianen til
  for resten, halvdøgn for halvdøgn. Kartflaten har ikke varselet fra MET og
  bruker MET Nordic så langt den rekker, og deretter medianen fra Open-Meteo. MET Norge er ikke med i medianen, «Enige om» eller spredningen, for MET Nordic er
  allerede der.
- `tools/frost_fetch.py` henter målt snødybde fra værstasjonene i Frost og skriver `data/norge/stasjoner.json`. Det krever
  hemmeligheten `FROST_CLIENT_ID` (Settings → Secrets and variables → Actions). Uten filen er «Målt» skjult på siden.
- METs vilkår: oppgi hvem vi er i `User-Agent`, ikke hent på nytt før `Expires`, krediter MET (CC BY 4.0), og ikke gi inntrykk av at
  siden er laget av Yr, NRK eller MET. Data hentes fra METs API-er, ikke fra yr.no.

## Vind og temperatur

`tools/vaer_fetch.py` henter vind og temperatur for alle stedene i Norge og Alpene og skriver `data/norge/vaer.json` og
`data/vaer.json`. Jobben `vind` i `.github/workflows/norge.yml` kjører det parallelt med `norge_fetch.py`, på sin egen
maskin. Skriptet er ikke med i kontrollsummene til de planlagte oppdateringene.

- Kilden er snittet av ECMWF-ensemblet (51 medlemmer) og GFS-ensemblet (31 medlemmer) fra Open-Meteos åpne ensemble-API,
  uten nøkkel. Svikter det, blir forrige resultat stående, og sidene skjuler vinden når det er mer enn 36 timer eldre enn
  snødataene.
- Vinden regnes i fri luft fra trykkflatene, ikke fra modellenes vind 10 m over bakken, som er altfor svak i fjellet. I Norge
  gjelder den 300 m over høyden snøen regnes for, i Alpene midt mellom midten og toppen av anlegget. Temperaturen gjelder
  samme høyde som snøen.
- Kontrollert 17.–23. desember 2026 mot målingene på 66 av SLFs ryggstasjoner i Sveits: når det blåste minst 5 m/s, var
  modellvinden 98 % av målt vind i snitt, med retningen innen 45° i 78 % av timene. Det typiske avviket (median) for
  temperaturen var 0,8 °C. I Norge lå vinden i samme styrkeklasse som fjellværet hos Varsom i seks av åtte varsler (fire
  regioner, 21.–23. desember) og ett trinn over i de to andre. På Gaustatoppen stemte den med yr 23. desember, men på en
  utsatt topp som Juvvasshøe hadde yr omtrent det dobbelte.
- For Norge har blokkene med nedbør også frysenivået (`fl`), vektet etter når nedbøren kommer. Stedskortet setter
  regngrensen 100 m under det. Avstanden er satt ut fra åtte varsler hos Varsom 23. desember 2026, der regngrensen i snitt
  lå 105 m under dette frysenivået, og er ikke kontrollert mot andre varsler ennå. På Alpe-siden kommer frysenivået fra
  snow-forecast.com, og grensen ligger 300 m under. Tabellen «Snøgrense og nedbør» i detaljene på Norge-siden viser de samme
  tallene for hver 12-timersblokk (dag og natt). Snø og nedbør er fra MET når kilden er Auto eller MET Norge.
- `assets/vaer.js` er felles for begge sidene. Den tegner vindpilene på Norge-kartet (bryteren «Vind») og lager notisen på
  hvert sted om hva vinden og temperaturen betyr for snøen. Grensene og kildene for dem står øverst i filen.

## Databasen for «Meldt mot kom»

Hver kjøring lagres som én post i `data/arkiv/kjoringer/`, med:

- `fc` – varslet snø per sted for døgn 1–14 etter kjøringen (døgn d = de 24 timene som slutter 24·d timer etter
  kjøringen), i cm snø: `m` modellmedianen (minst 3 modeller), `e`/`e10`/`e90` ECMWF-ensemblets median og 10- og
  90-persentil, `s` snow-forecast.com og `om` hver av de 11 modellene. `g` er GeoSphere for døgn 1–2, i mm vann.
  Listene slutter etter siste døgn kilden har tall for.
- `obs` – fasiten ved kjøringen, for steder med målestasjon: `hs` snødybde, `d24` netto endring siste døgn, `n24`
  nysnøanslaget og stasjonen (`sid`, `st`, `elev`, `km` = avstand fra stedet).
- `st` – de samme målingene for alle snøstasjonene på kartet, så fasiten kan regnes om senere.
- `init` (modellkjøringene), `pl` (stedene) og `omFrom` (steder som deler modelldata).

Nysnøanslaget (`n24`) er summen av økningene i snødybden time for time siste døgn, etter glatting (median per time
og løpende median over tre timer). Økninger under 1 cm regnes som støy, og etter et brått fall på mer enn 5 cm på en
time teller det som bygger seg opp igjen, først når nivået fra før fallet er passert. Anslaget er aldri lavere enn
netto økning. Mangler netto endring i en post, men snødybden finnes ved samme stasjon i kjøringen 24 t før
(24 t ± 1 t mellom målingene), regner `publish_snow.py` den ut på samme måte som skriptet.

Kjøringene fra før databasen fantes (fra 22. november 2026), er fylt inn av `tools/fasit_backfill.py` fra det eldre
arkivet, git-historikken til `data/` og stasjonenes egen historikk. Postene er merket `etterfylt`, og alle tall som
fantes i flere kilder, ble sammenlignet uten avvik. Kjøringene 18.–28. desember 2026 ble fylt inn på samme måte 28. desember,
fordi databasen sto stille disse dagene. Ensemblets spenn (`e10`/`e90`) finnes for kvelden 17. desember og fra kvelden
28. desember 2026. Nysnøanslaget mangler for de sveitsiske stasjonene 18.–22. desember, og finnes ikke for Valle d’Aosta og Sydtirol. Må kjøringer fylles inn igjen, bruk `--etter ÅÅÅÅ-MM-DDTHH`, så de eldre postene blir
stående urørt: SLF gir bare de siste 7 døgnene.

Døgn der snødybden ved stasjonen har endret seg mer enn 120 cm, regnes som målefeil og er ikke med i fasiten (`MAX_CM` i
`tools/publish_snow.py`). Målingen står fortsatt i posten.

## «Meldt mot kom» for Norge

`tools/norge_fasit.py` går i jobben `MET` etter varselet og målingene, og lager det samme som for Alpene i `data/norge/`:
`arkiv/kjoringer/` (databasen) og `fasit/` (filene siden leser). Reglene for fasit og statistikk er de samme, for skriptet bruker
`build_fasit` i `tools/publish_snow.py`.

- **Varslene** lagres én gang per fast kjøring (kl. 07 og 19): de 11 modellene, medianen, ECMWF-ensemblet per døgn (`ensdogn.json`) og
  varselet fra MET (`met.json`, feltet `s`). Tall hentet mer enn 4 timer etter kjøringen, altså av `Fyll`, brukes ikke.
- **Målingene** er snødybden fra Frost. MET retter feil de første dagene, så postene oppdateres i tre døgn og står deretter urørt.
- **Stasjonene** står i `STASJONER` og er valgt av `velg_stasjoner()`: høyst 25 km unna og 400 høydemeter forskjell, og lavest sum av
  km og høydeforskjell delt på 15. Målepunktene til fjellskredovervåkningen er utelatt, for de står på åpne rygger der vinden tar
  snøen. 42 av 58 steder har en stasjon. 10 av dem måler bare kl. 07, så de mangler døgnet til kl. 19 og nysnøanslaget.
- Kjøringene 17.–28. desember 2026 er fylt inn med `--historikk` fra git og Frost. Kontrollert mot rådataene: 34 427 modelltall, 4 554 medianer, 303 tall
  fra MET og 843 målinger uten avvik. MET er med fra kvelden 25. desember. Ensemblet er bare med for 1 døgn før til og med 28. desember.
- Døgnverdiene i Frost har kl. 00 UTC som tidspunkt, men gjelder kl. 06 UTC. Forskyvningen (`timeOffset`) må legges til.

## Datakilder

GeoSphere Austria, SLF, Provincia di Bolzano, Regione Valle d’Aosta, snow-forecast.com,
MySwitzerland, OnTheSnow og Open-Meteo (CC BY 4.0). Tallene tilhører de respektive kildene.
Norge: Open-Meteo (CC BY 4.0) med modellene fra MET Norge, ECMWF, NOAA, DWD, ECCC, Météo-France, UK Met Office,
KNMI og DMI. Kart: Natural Earth (offentlig eiendom).
