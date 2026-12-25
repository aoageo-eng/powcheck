<?php
// Kopier til config.php på webhotellet og fyll inn de tre øverste. config.php skal ALDRI inn i repoet eller sendes i chat eller e-post.
$database        = 'DATABASENAVN';      // hele navnet slik det står i Flux; det er også brukernavnet
$database_passord = 'DATABASEPASSORD';
$epost_passord   = 'EPOSTPASSORD';      // passordet til noreply@powcheck.no
// Inneholder et passord tegnet ' eller \, skriv \' eller \\ i stedet.

// Resten trenger du ikke å endre.
return [
    'db'       => "mysql:host=localhost;dbname=$database;charset=utf8mb4",
    'db_bruker'=> $database,
    'db_passord'=> $database_passord,
    'smtp_vert'=> 'mail.powcheck.no',
    'smtp_port'=> 465,            // 465 = ssl, 587 = starttls
    'smtp_sikkerhet' => 'ssl',    // 'ssl' eller 'starttls'
    'smtp_bruker'  => 'noreply@powcheck.no',
    'smtp_passord' => $epost_passord,
    'fra'      => 'noreply@powcheck.no',
    'svar_til' => 'contact@powcheck.no', // tom streng hvis adressen ikke finnes
    // Nøkkelen som signerer lenkene. Lages av seg selv første gang og ligger i filen .hemmelig. Slettes den, slutter gamle lenker å virke.
    'hemmelig' => (function (): string {
        $f = __DIR__ . '/.hemmelig';
        if (!is_file($f)) {
            $t = $f . '.' . bin2hex(random_bytes(6));
            if (file_put_contents($t, bin2hex(random_bytes(32))) !== 64) throw new RuntimeException('config: kan ikke lage .hemmelig');
            chmod($t, 0600); @link($t, $f) || is_file($f) || rename($t, $f); @unlink($t);
        }
        return trim((string) file_get_contents($f));
    })(),
    'adresse'  => 'https://varsel.powcheck.no/', // der index.php ligger
    'side'     => 'https://powcheck.no/',
];
