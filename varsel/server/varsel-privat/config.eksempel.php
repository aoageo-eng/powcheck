<?php
// Kopier til config.php på webhotellet og fyll inn. config.php skal ALDRI inn i repoet eller sendes i chat eller e-post.
return [
    'db'       => 'mysql:host=localhost;dbname=NAVN;charset=utf8mb4',
    'db_bruker'=> 'BRUKER',
    'db_passord'=> 'PASSORD',
    'smtp_vert'=> 'E-POSTSERVEREN HOS GIGAHOST',
    'smtp_port'=> 465,            // 465 = ssl, 587 = starttls
    'smtp_sikkerhet' => 'ssl',    // 'ssl' eller 'starttls'
    'smtp_bruker'  => 'noreply@powcheck.no',
    'smtp_passord' => 'PASSORD',
    'fra'      => 'noreply@powcheck.no',
    'svar_til' => 'contact@powcheck.no', // tom streng hvis adressen ikke finnes
    'hemmelig' => 'MINST 32 TILFELDIGE TEGN', // signerer lenkene; byttes den, slutter gamle lenker å virke
    'adresse'  => 'https://varsel.powcheck.no/', // der index.php ligger
    'side'     => 'https://powcheck.no/',
];
