# Oppsett av PowCheck-varsel hos Gigahost

Webhotellet Small holder: PHP, én MySQL-database, cron, underdomener, SSL og e-post.

1. **Webhotell.** Bestill Small i Flux. Behold DNS-postene til nettsiden: A-postene 185.199.108.153, 185.199.109.153,
   185.199.110.153 og 185.199.111.153, og CNAME `www` → `aoageo-eng.github.io`. Endres de, forsvinner powcheck.no.
2. **E-post.** Opprett `noreply@powcheck.no`, og helst også `contact@powcheck.no`, som svar går til. Legg inn MX, SPF, DKIM og
   DMARC som Gigahost oppgir. Uten SPF og DKIM havner varslene lett i søppelposten.
3. **Underdomene.** Opprett `varsel.powcheck.no` på webhotellet med SSL.
4. **Database.** Opprett en MySQL-database med egen bruker. Tabellene lages av seg selv.
5. **Filer.** Innholdet i `varsel/` skal ligge i webmappen til `varsel.powcheck.no`. Mappen `varsel-privat/` skal ligge ved siden
   av webmappen, ikke inni den. Er webmappen satt opp annerledes, må stien øverst i `index.php` rettes.
6. **Innstillinger.** Kopier `varsel-privat/config.eksempel.php` til `config.php` samme sted og fyll inn. Filen skal aldri inn i repoet.
7. **Cron.** Hvert 15. minutt: `php /full/sti/til/varsel-privat/send.php`
8. **Prøv.** Sett `API` i `assets/varsel.js` til `https://varsel.powcheck.no/`, øk `?v=` på begge sidene, og lag et varsel til deg
   selv. Sjekk at bekreftelsen kommer frem, også til Gmail og Outlook, og at varselet kommer etter neste cron-kjøring.
