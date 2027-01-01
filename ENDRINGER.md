# Endringslogg

Alt som er endret på PowCheck, nyeste øverst. Dataoppdateringene morgen og kveld er ikke med. Koden i parentes er
commiten: `https://github.com/aoageo-eng/powcheck/commit/<kode>` viser nøyaktig hva som ble endret. Nye endringer føres inn
her når de gjøres (se `CLAUDE.md`).

## 1. januar 2027

- **Velg intervall:** Et kryss ved linjen under kartet gir en slider der begge ender kan dras, i Alpene og Norge. Man kan også flytte hele
  intervallet eller trykke på en dag. Kart, stedskort, søyler, liste, tabeller og avspilling følger intervallet. Periodeknappene over kartet
  er som før. (652db7c)
- **«Auto» i Alpene:** Auto setter nå sammen GeoSphere det første døgnet, snow-forecast.com så langt det rekker og økningen i medianen fra
  ECMWF-ensemblet. Før byttet den kilde etter hvor lang perioden var, så summen kunne falle når perioden ble lengre (Tignes 31. desember: 103 cm
  for 5 døgn, 71 cm for 7). Tallene for 2 døgn og for 7 døgn og lengre blir derfor andre enn før. (652db7c)
- **Norge:** Rutenettet har nå alle halvdøgnene, i et mer kompakt format. Med Auto viser kartflaten MET Nordic så langt den rekker og deretter
  modellmedianen, også når perioden er lengre enn MET Nordic. (652db7c)

## 31. desember 2026

- **Favoritter:** Stjernen i stedskortet legger stedet på en egen linje øverst, med snømengden for perioden og kilden som er valgt.
  Favorittene får alltid navn på kartet så lenge det er plass, og en stjerne i listen. De lagres bare i nettleseren, uten konto, og
  personvernsiden sier det. (e943d7c)
- **Delingsbilde:** Lenker til PowCheck viser nå et bilde med logoen og kartet, ett for Alpene og ett for Norge. (e943d7c)

## 29. desember 2026

- **Flytting til Gigahost, klargjøring:** `hosting/hent.php` sender www.powcheck.no videre til powcheck.no, slik GitHub gjør i dag, og gir
  varseltjenesten sin egen `.htaccess`. Uten den ville lenkene i varsel-e-postene sluttet å virke når hovedsiden ble lagt i mappen over.
  Finnes det en `.htaccess` som skriptet ikke har laget selv, stopper det uten å endre noe. Ingenting er endret på sidene.
- **Klart for privat repo:** Jobbene på GitHub og skriptene for Alpene henter repoet og modelldataene i `om-cache` med egen tilgang, så de skal
  virke også når repoet blir privat. Kontrollsummen for `tools/snokart_fetch.py` er byttet i begge de planlagte oppdateringene. Ingenting er
  endret på sidene.

## 28. desember 2026

- **Søk på Norge-kartet:** Feltet «Søk sted» står nå under kartet, som i Alpene. Det finner stedene på navn og område, også uten æ, ø og å,
  zoomer inn og åpner stedskortet. Når kartet viser «Målt», søker det i målestasjonene. (09ea6d8)
- **Søk i Alpene:** Kortet kuttet trefflisten, så bare det første treffet var synlig. Rettet. Begge kartene åpner listen oppover når det er
  lite plass under, for eksempel når tastaturet er oppe på mobil. (09ea6d8)
- **Rettet etter full test av nettstedet:** (3b66e76)
  - Norge-kartet vises også når `version.json` eller rutenettet mangler, og sier fra når snødataene ikke kan hentes. Det prøver igjen av seg selv.
  - «Meldt mot kom» for Norge sa at målingene kom fra samme stasjon som kartet viser. Det stemte ikke for 14 av 42 steder, og teksten er rettet.
  - Listen for Norge viser snømengden uten å dra sidelengs på mobil. Der er typen bare et symbol, og området er skjult.
  - Engelsk: klokkeslettene på «Forecast vs. observed», et notat på Alpe-siden, «MET Norway», og de samme ordene for Kommer og Har kommet på begge kartene.
  - Norske stasjonsnavn skrives som navn: «Bodø VI», «Botnen i Førde», «Hemsedal – Hølto».
  - Overskriften i Alpene sier «neste døgn», «Mest snø» sier hvor mange andre steder som har like mye, og modelltabellen har de samme periodene som over kartet.
  - Tydeligere grå tall på «Meldt mot kom», tabellene der kan rulles med tastaturet, og like marger og høydetall på begge kartene.
- **Alpene starter i 2D:** Nye besøkende får det flate kartet. Velger man 3D, husker nettleseren det til neste gang. (8e0db85)
- **«Meldt mot kom» for Norge:** Ny utgave av siden for 42 norske steder, med snødybden fra værstasjonene i Frost (Meteorologisk institutt)
  og varslene siden 17. desember, også varselet fra Yr. Lenke øverst på Norge-kartet, og Alpene og Norge byttes øverst på siden. (3be3b20)
- **«Meldt mot kom», rettferdig sammenligning:** Kilder med under halvparten så mange døgn som de andre står i grått og nederst. (3be3b20)
- **Norge, «Målt»:** Snødybden på 368 stasjoner vises nå på kartet. Stasjoner som måler én gang i døgnet, viste kl. 01, men måler kl. 07. Rettet. (3be3b20)
- **Nytt ikon:** En hake som går opp til en fjelltopp i snøfargene og løser seg opp i puddersnø, det samme merket som på Instagram.
  `favicon.svg` er en forenklet utgave for fanen, og `assets/ikon-180.png` brukes når siden legges på Hjem-skjermen.
- **Ferskere modeller til fast tid:** Jobben `Fyll` startes nå kl. 11:02 og 23:02 av to planlagte oppgaver, fordi GitHub startet den flere
  timer for sent eller ikke i det hele tatt.
- **«Meldt mot kom» får data igjen:** Databasen hadde stått stille siden 17. desember. De 22 kjøringene som manglet, er fylt inn, og nye
  kjøringer lagres ved hver oppdatering. Døgn der målestasjonen har hoppet mer enn 120 cm (målefeil), er ikke med i fasiten. (961788b)
- **Alpene, snø rapportert av skistedene:** OnTheSnow hadde endret formatet på sidene sine, så ingen av de 80 stedene ble lest. Det er
  rettet, og tallene kommer tilbake fra neste oppdatering. Kontrollsummene i morgen- og kveldsoppdateringen er byttet samtidig. (961788b)
- **«Om PowCheck»:** Ny side, powcheck.no/om, på norsk og engelsk: hva kartet kan, at alt er gratis og uten betalingsmur, og hvordan
  varslene har truffet. Lenke nederst på Alpene, Norge og «Meldt mot kom». `hosting/hent.php` tar med siden.
- **Flytting til Gigahost, klargjøring:** `hosting/hent.php` legger bare filene nettsiden trenger, ut på webhotellet. Prøves på en skjult
  testadresse. powcheck.no ligger fortsatt på GitHub Pages.
- **Personvernside:** Ny side, powcheck.no/personvern, på norsk og engelsk: hva som lagres, hva det brukes til, og hvordan det slettes.
  Lenke nederst på Alpene, Norge og «Meldt mot kom», og i skjemaet for PowCheck-varsel.
- **Alpene og Norge, stedskortet følger perioden:** Kortet viser nå alltid perioden som er valgt over kartet, både for snø som
  kommer og snø som har kommet. Søylene er fra samme kilde som tallet og summeres til det. Før viste de alltid modellmedianen
  for 7 døgn, og vinden høyst 3. Vind og temperatur følger perioden i inntil 7 døgn. Detaljene under viser det samme valget, med den
  valgte perioden uthevet, og «Se snøen komme» spiller av den samme perioden og ender på tallene på kartet. (d6e79b3)
- **Alpene, målt nysnø:** «Har kommet» viser nå summen av økningene i snødybden i stedet for netto endring, som ofte ble 0 over
  flere døgn fordi snøen setter seg. Målt snø for 48 timer, 72 timer og 7 døgn finnes nå for 47–48 steder, mot 14 før, og målestasjonene er
  med på kartet også for disse periodene. Åpenbare målefeil tas ut. (d6e79b3)
- **Alpene, modellert snø som har kommet:** Svikter GeoSphere, brukes Open-Meteo-medianen for de timene som mangler. (d6e79b3)

## 27. desember 2026

- **Ny fargeskala for snø:** Ti tydelige trinn fra 1 til 100+ cm, med tallene i et bånd rett under kartet, på Alpene og Norge.
  Samme farge betyr nå alltid samme antall cm, også i 12-timerssøylene og tabellene. Valgene «Skala» og «Farger» er borte. (35fdf03)
- **Raskere 3D-kart:** Kartet ble tegnet mange ganger per skjermbilde når man snudde det (163 ble målt). Nå tegnes det én gang, og
  ikke i det hele tatt når det står stille. Snøfargene legges på av grafikkortet, og terrenget er lettere på mobil. Én finger
  sidelengs snur kartet. Fnuggene faller bare i avspillingen. (35fdf03)
- **Ferskere modeller ca. kl. 11 og 23:** ECMWF 9 km, UK Met Office og ECMWF-ensemblet er ikke klare kl. 07:30 og 19:05, og lå
  derfor alltid én kjøring bak. Den nye jobben `Fyll` bytter inn de nye modellkjøringene for Alpene og Norge. Målinger,
  arkivet bak «Meldt mot kom» og e-postvarslene følger fortsatt de faste oppdateringene. (1d544ad)
- **Alpene, «Snøgrense og regn»:** Periodene er nå samlet under en linje med ukedag og dato, og skrives helt ut: formiddag,
  ettermiddag og natt. (afef484)
- **Norge, «Snøgrense og nedbør»:** Ny tabell i detaljene for hvert sted, med snø, nedbør, frysenivå og snøgrense for dag og
  natt de neste sju døgnene, samlet per dato. (afef484)

## 25. desember 2026

- **Norge, ni nye steder:** Skisentrene Kjemsåsen (Mosjøen), Grong, Levanger (Torsbustaden), Meråker og Åre, og toppturområdene
  Kjerringtinden, Børgefjell, Skjækerfjella og Mannfjellet.
- **Norge, «Auto»:** Er perioden lengre enn varselet fra MET, brukes MET så langt det rekker og modellmedianen for resten, i stedet
  for medianen for hele perioden. (62785a6)
- **Norge og Alpene, vindpiler:** Fargen viser nå vindstyrken: grå under 5 m/s, lyseblå 5–9, blå 10–14 og lilla fra 15. På
  Norge-kartet står fargene i «Vind»-boksen. Pilene er også mindre og tynnere. (79c01af)
- **Norge, varsel fra MET:** «Auto» bruker nå varselet fra Meteorologisk institutt, det samme som vises på Yr, for de 49 stedene
  så langt det rekker (9–10 døgn), og så modellmedianen. MET Norge kan også velges som kilde. Stedskortet viser både nedbør i mm
  og snø i cm, og overgangen fra snø til regn er gradvis mellom 0 og 2 °C. Hentes hver tredje time av den nye jobben `MET`. (0ec6868)
- **Norge, «Målt»:** Klargjort, men skjult til hemmeligheten `FROST_CLIENT_ID` er lagt inn: målt snødybde fra værstasjonene i
  Frost på kartet, i en liste og i stedskortet.
- **Alpene og Norge, PowCheck-varsel:** Slått på for alle. Knappen «Varsle meg» ved hvert sted lager et varsel på e-post når en
  valgt mengde nysnø er varslet innen et valgt antall døgn. Prøvd med bekreftelse og varsel til Gmail.
- **PowCheck-varsel, oppsett:** Innstillingsfilen er enklere å fylle ut, og nøkkelen som signerer lenkene, lages av seg selv.

## 24. desember 2026

- **Alpene og Norge, «Vis spredning»:** Spredning er nå en avkryssing ved siden av kilden, med en merknad over kartet når den
  er på. Hvert sted får ett tall fra 0 og oppover: høyeste minus laveste valgte modell. Erstatter pluss og minus fra
  medianen, som lå ute tidligere samme dag. (b1275d4)
- **Alpene og Norge, kartskrift:** Navn og tall på kartene, også i 3D, har fått skriften Alegreya Sans. (b1275d4)
- **Alpene og Norge, PowCheck-varsel:** Klargjort, men ikke slått på: knapp ved hvert sted for varsel på e-post når det er
  varslet en valgt mengde nysnø innen et valgt antall døgn. Tjenesten som sender, er testet, men ikke satt opp på webhotellet.
  `?sted=` i adressen åpner et sted.
- **Alpene og Norge, spredning:** «Spredning» viser nå hvor langt høyeste og laveste modell ligger fra medianen: varm farge
  og + for mer snø, kald farge og − for mindre. Kartflaten viser det største av de to avvikene, og tallene ved stedene viser
  begge. Før viste den bare forskjellen mellom høyeste og laveste modell. (3f2cc07)

## 23. desember 2026

- **Alpene, 3D-kartet:** Mye raskere. Snøfargene regnes ut i bakgrunnen, så kartet fryser ikke lenger når du bytter
  periode, kilde eller farger, og «Se snøen komme» starter med en gang. På mobil regnes kartet ikke lenger ut på nytt
  når adresselinjen glir inn eller ut mens du ruller. Snøfargene er de samme som før. (f27ca87)
- **Norge, stedskort:** Et klikk på et sted åpner et kort rett under kartet, på PC ved siden av det, med varselet, bunn og
  topp, hvor høyt det kan regne, vind og temperatur og snøen per 12 timer. Listen «Mest snø» er tatt bort. (64f9883)
- **Norge, vind:** Bryteren «Vind» viser vindpiler på kartet. (2e64cf3)
- **Norge og Alpene, vind og temperatur:** Hvert sted har en kort notis om hva vinden og temperaturen betyr for snøen.
  (2e64cf3, 88459e5)
- **Jobben for Norge:** Rettet en feil som kunne stoppe publiseringen når main var endret i mellomtiden. (251b890)
- **Alle sidene:** Besøkstall med Cloudflare Web Analytics. (b2d5934)
- **Kraton:** Troppevekst, inntekter, allianser med utløp, atomvåpen og WASD. (15fa858)

## 22. desember 2026

- **Kartene:** Stedsnavn med samme størrelse uansett zoom, og større byer er navngitt. (211d8a3)
- **Kraton:** Nytt spill på powcheck.no/game. (5ca1efc)

## 20. desember 2026

- **Alpene:** Kartet i 3D, søk etter skisted, «Se snøen komme» og regnfare i lavere terreng. (1d4a8a8)

## 18. desember 2026

- **Alpene og Norge:** Kompakt oppsett på mobil. (6bc6037)

## 17. desember 2026

- **Norge:** Nytt snøkart på powcheck.no/norge med 49 skisentre og toppturområder, og faner for Alpene og Norge. (4ce7bde,
  209d3fc)
- **Snøskred:** Boks under kartet og lenke til riktig varslingstjeneste for hvert sted. (4ce7bde, b14d10b)
- **«Meldt mot kom»:** Database med varslene for døgn 1–14, nysnøanslag, statistikk per land og nedlasting som CSV. (c0691b8)
  Skriptene som fyller databasen, ble satt tilbake samme kveld i påvente av nye kontrollsummer. (99ba0bf)

## 16. desember 2026

- **Alpene:** Høydepunktene nevner bare snø som betyr noe. (3c0ad7a)

## 15. desember 2026

- **«Meldt mot kom»:** Ny side som sammenligner varslene med målt snødybde, og et arkiv over alle kjøringene. (dc11b56,
  0e18d1e)
- **Alpene:** Høydepunktene øverst, valgbar fargeskala og zoom med musehjul eller klyp. (03bd058, e9d297c)
- **Data:** Modelldataene hentes med Open-Meteos betalte nøkkel, og oppdateringsskriptet er flyttet inn i repoet. (c10042f,
  bdb5706)

## 9. desember 2026

- **Domene:** Siden flyttet til powcheck.no. (9278db4)

## 7. desember 2026

- **Data:** Reservehenting fra Open-Meteo via GitHub. (737d031)
- **Alpene:** Valgfri grense for hvor mange modeller som er enige. (c2184bd)

## 6. desember 2026

- Første versjon av PowCheck, med snøkart for Alpene. (065dc98)
