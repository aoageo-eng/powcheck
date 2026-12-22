# Kraton
Strategispill på powcheck.no/game. Egen kode, ikke basert på OpenFront sin kildekode.

- `motor.js`: spillregler, boter og rom. Brukes både i nettleseren og på serveren.
- `geo.js`: forekomster, fjellkjeder og navn. `tools/lag_kart.mjs` lager `kartdata.js`.
- `klient.js`, `stil.css`, `index.html`: spillsiden.
- `server/`: flerspillerserver. Installeres med `server/install.sh <domene>`.
- `config.js`: adressen til serveren. Tom verdi slår av flerspiller.

Lokal test: `cd server && npm install && DEV=1 node server.mjs`, og åpne http://localhost:8080/game/
