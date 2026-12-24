<?php
// Kjøres av cron hvert 15. minutt: php varsel-privat/send.php
// Sjekker hvert bekreftet varsel én gang per ny oppdatering på powcheck.no, og sender én e-post per mottaker.
declare(strict_types=1);
if (PHP_SAPI !== 'cli' && !defined('VARSEL_CRON')) { http_response_code(403); exit; }
require_once __DIR__ . '/lib.php';
$las = fopen(sys_get_temp_dir() . '/powcheck-varsel-' . md5(cfg()['hemmelig']) . '.las', 'c'); if (!$las || !flock($las, LOCK_EX | LOCK_NB)) { echo "kjører allerede\n"; exit; }
$na = time(); rydd($na); $sendt = $feil = $sjekket = 0;
$treff = [];
foreach (['alpene' => ['data/', 'windowStart', 'om'], 'norge' => ['data/norge/', 't0', 'b']] as $omrade => [$mappe, $tid, $felt]) {
    try {
        if (!sql('SELECT 1 FROM varsler WHERE omrade = ? AND bekreftet IS NOT NULL LIMIT 1', [$omrade])->fetch()) continue;
        $utgave = (string) hent($mappe . 'version.json?t=' . $na)['published'];
        $alle = sql('SELECT * FROM varsler WHERE omrade = ? AND bekreftet IS NOT NULL AND (sjekket IS NULL OR sjekket <> ?) ORDER BY id', [$omrade, $utgave])->fetchAll();
        if (!$alle) continue;
        $data = hent($mappe . 'latest.json?v=' . rawurlencode($utgave)); $t0 = strtotime((string) $data[$tid]);
        if (!$t0 || $na - $t0 > 18 * 3600) { echo "$omrade: gamle data\n"; continue; } // aldri varsel på gamle tall
        $navn = steder()[$omrade];
        foreach ($alle as $v) {
            $sjekket++; $p = prognose($data['places'][$v['sted']][$felt] ?? null, (int) $v['dogn']);
            $klar = $v['varslet_t0'] === null || $t0 >= fraUtc($v['varslet_t0']) + $v['dogn'] * 86400; // forrige varslede periode er over
            if ($p && $klar && $p[0] >= (int) $v['cm'] && isset($navn[$v['sted']])) $treff[$v['epost']][] = $v + ['p' => $p, 't0' => $t0, 'navn' => $navn[$v['sted']], 'utgave' => $utgave];
            else sql('UPDATE varsler SET sjekket = ? WHERE id = ?', [$utgave, $v['id']]);
        }
    } catch (Throwable $e) { $feil++; echo "$omrade: ", $e->getMessage(), "\n"; }
}
foreach ($treff as $epost => $liste) {
    $en = $liste[0]['sprak'] === 'en'; $a = [];
    usort($liste, fn($x, $y) => $y['p'][0] <=> $x['p'][0]);
    foreach ($liste as $v) {
        $s = $v['sprak'] = $en ? 'en' : 'no'; [$m, $lo, $hi, $n] = $v['p']; $d = (int) $v['dogn'];
        $fra = (new DateTime('@' . $v['t0']))->setTimezone(new DateTimeZone('Europe/Oslo'))->format('d.m. H:i');
        $a[] = $en ? "{$v['navn']}: " . cmTxt($m, $s) . ' cm of new snow forecast for the next ' . ($d === 1 ? '24 hours' : "$d days") . ".\nThe $n models give between " . cmTxt($lo, $s) . ' and ' . cmTxt($hi, $s) . " cm. Counted from $fra (Oslo time). Your alert: " . valgTxt($v) . '.'
            : "{$v['navn']}: " . cmTxt($m, $s) . ' cm nysnø er varslet neste ' . ($d === 1 ? 'døgn' : "$d døgn") . ".\nDe $n modellene gir mellom " . cmTxt($lo, $s) . ' og ' . cmTxt($hi, $s) . " cm. Regnet fra $fra. Varselet ditt: " . valgTxt($v) . '.';
        $a[] = [$en ? "See {$v['navn']} on the map" : "Se {$v['navn']} på kartet", cfg()['side'] . ($v['omrade'] === 'norge' ? 'norge/' : '') . "?sted={$v['sted']}&lang=$s"];
    }
    $a[] = $en ? 'This is a forecast and can change. New snow and wind can raise the avalanche danger: always check the avalanche forecast before leaving groomed runs.' : 'Dette er en prognose og kan endre seg. Nysnø og vind kan øke skredfaren: sjekk alltid snøskredvarselet før du går utenfor preparerte løyper.';
    $f = $liste[0]; $s = $en ? 'en' : 'no'; $flere = count($liste) - 1;
    $emne = 'PowCheck: ' . cmTxt($f['p'][0], $s) . ' cm ' . ($en ? 'forecast in ' : 'varslet i ') . $f['navn'] . ($flere ? ($en ? " and $flere more" : " og $flere til") : '');
    try {
        sendMail($epost, $emne, $a, [$en ? 'You get this email because you created an alert on powcheck.no.' : 'Du får denne e-posten fordi du har laget et varsel på powcheck.no.', [$en ? 'See or delete your alerts' : 'Se eller slett varslene dine', lenke('s', $f)], 'ANOLA GEO AS, org.nr. 926 998 579'], lenke('s', $f));
        foreach ($liste as $v) sql('UPDATE varsler SET sjekket = ?, varslet_t0 = ? WHERE id = ?', [$v['utgave'], utc($v['t0']), $v['id']]);
        $sendt++;
    } catch (Throwable $e) { $feil++; echo 'e-post: ', $e->getMessage(), "\n"; } // prøves igjen ved neste kjøring
}
echo gmdate('c'), " sjekket $sjekket, sendt $sendt, feil $feil\n";
