# Oppsett av PowCheck-varsel hos Gigahost

Webhotellet Small holder: PHP, én MySQL-database, cron, underdomener, SSL og e-post.

1. **Webhotell.** Bestill Small i Flux.
2. **Domene.** Webhotell → Domener → Legg til domene → powcheck.no. **Fjern haken «Oppdater DNS-oppføringene automatisk».** Med
   haken på erstatter Flux A-postene for `@` og `www`, og da forsvinner nettsiden. Dialogen viser postene; legg inn bare disse for
   hånd under DNS: `MX`, `A` for `mail` og `smtp`, SPF (`TXT` på roten), DKIM og DMARC. Ikke rør A-postene 185.199.108.153,
   185.199.109.153, 185.199.110.153 og 185.199.111.153, eller CNAME `www` → `aoageo-eng.github.io`.
3. **Underdomene.** Under Domener: velg powcheck.no øverst og opprett underdomenet `varsel`. Legg inn en `A`-post for `varsel` til
   IP-adressen til webhotellet hvis den ikke kommer av seg selv, og slå på SSL for det.
4. **E-post og database.** E-post: opprett `noreply@powcheck.no` og helst `contact@powcheck.no`. Databaser → Opprett database: velg navn
   og passord. Brukernavnet blir det samme som databasenavnet, og verten er `localhost`. Tabellene lages av seg selv.
5. **Filer.** Innholdet i `varsel/` skal ligge i mappen til underdomenet. Mappen `varsel-privat/` skal ligge høyere opp, helst utenfor
   `public_html`; `index.php` finner den opptil fire nivåer opp.
6. **Innstillinger.** Kopier `varsel-privat/config.eksempel.php` til `config.php` samme sted og fyll inn databasenavnet og de to
   passordene øverst. Nøkkelen som signerer lenkene lages av seg selv i filen `.hemmelig`. Ingen av de to filene skal inn i repoet.
7. **Cron.** Hvert 15. minutt: `php /full/sti/til/varsel-privat/send.php`
8. **Prøv.** Sett `API` i `assets/varsel.js` til `https://varsel.powcheck.no/`, øk `?v=` på begge sidene, og lag et varsel til deg
   selv. Sjekk at bekreftelsen kommer frem, også til Gmail og Outlook, og at varselet kommer etter neste cron-kjøring.
