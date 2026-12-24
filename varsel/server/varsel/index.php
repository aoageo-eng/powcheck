<?php
// PowCheck-varsel: tar imot skjemaet fra powcheck.no (POST) og viser sidene bak lenkene i e-postene (?b= bekreft, ?s= se og slett).
// En lenke endrer ingenting før brukeren trykker på knappen, fordi e-postfiltre ofte åpner lenker på egen hånd.
declare(strict_types=1);
// varsel-privat/ skal ligge utenfor webmappen. Den letes opp i mappene over denne, opptil fire nivåer opp
for ($m = __DIR__, $i = 0; $i < 4; $i++) { $m = dirname($m); if (@is_file("$m/varsel-privat/lib.php")) break; }
require "$m/varsel-privat/lib.php";
header('X-Content-Type-Options: nosniff'); header('Referrer-Policy: no-referrer'); header('Cache-Control: no-store'); header('X-Robots-Tag: noindex');
header("Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'");

function svar(array $d, int $kode = 200): never { http_response_code($kode); header('Content-Type: application/json'); echo json_encode($d); exit; }
function side(string $sprak, string $tittel, string $html, int $kode = 200): never {
    http_response_code($kode); header('Content-Type: text/html; charset=UTF-8');
    echo '<!doctype html><html lang="', $sprak === 'en' ? 'en' : 'nb', '"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>', h($tittel), ' – PowCheck</title><style>:root{color-scheme:light dark}body{margin:0;padding:32px 18px;font:16px/1.5 system-ui,sans-serif;background:light-dark(#f3f5f8,#0f141b);color:light-dark(#18212c,#e7ecf2)}main{max-width:520px;margin:auto;background:light-dark(#fff,#161d26);border:1px solid light-dark(#d5dbe3,#2a3441);border-radius:14px;padding:22px 24px}h1{font-size:24px;line-height:1.2;margin:0 0 12px}button{font:600 15px system-ui;border:0;border-radius:9px;background:#1f5fa8;color:#fff;padding:11px 18px;cursor:pointer}button.s{background:light-dark(#e9eef4,#202a36);color:inherit;padding:8px 13px;font-size:14px}ul{list-style:none;padding:0;margin:0 0 18px}li{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid light-dark(#d5dbe3,#2a3441)}a{color:light-dark(#1f5fa8,#7fb2ee)}</style><main><h1>', h($tittel), '</h1>', $html, '<p><a href="', h(cfg()['side']), '">powcheck.no</a></p></main></html>'; exit;
}
function stedsnavn(array $v): string { try { return steder()[$v['omrade']][$v['sted']] ?? $v['sted']; } catch (Throwable) { return $v['sted']; } }
function ikkeFunnet(): never { side('no', 'Lenken virker ikke lenger', '<p>Varselet er slettet, eller lenken er for gammel. Du kan lage et nytt varsel på powcheck.no.</p><p lang="en">This link no longer works. The alert has been deleted or the link has expired. You can create a new alert on powcheck.no.</p>', 404); }

try {
    $post = $_SERVER['REQUEST_METHOD'] === 'POST'; $na = time();
    foreach ([$_GET['b'] ?? '', $_GET['s'] ?? ''] as $x) if (!is_string($x)) ikkeFunnet();

    if (isset($_GET['b'])) { // bekreft
        $v = finnKode('b', $_GET['b']); if (!$v || (!$v['bekreftet'] && fraUtc($v['opprettet']) < $na - 48 * 3600)) ikkeFunnet();
        $en = $v['sprak'] === 'en'; $navn = stedsnavn($v); $valg = "<p><b>" . h($navn) . '</b>: ' . h(valgTxt($v)) . '</p>';
        $mine = '<p><a href="' . h(lenke('s', $v)) . '">' . ($en ? 'See or delete your alerts' : 'Se eller slett varslene dine') . '</a></p>';
        if (!$post && !$v['bekreftet']) side($v['sprak'], $en ? 'Switch on the alert?' : 'Slå på varselet?', $valg . '<form method="post"><button>' . ($en ? 'Yes, switch on' : 'Ja, slå på') . '</button></form>');
        if (!$v['bekreftet']) {
            sql('DELETE FROM varsler WHERE epost = ? AND omrade = ? AND sted = ? AND cm = ? AND dogn = ? AND bekreftet IS NOT NULL', [$v['epost'], $v['omrade'], $v['sted'], $v['cm'], $v['dogn']]);
            if (sql('SELECT COUNT(*) FROM varsler WHERE epost = ? AND bekreftet IS NOT NULL', [$v['epost']])->fetchColumn() >= MAKS_PER_EPOST)
                side($v['sprak'], $en ? 'You have too many alerts' : 'Du har for mange varsler', '<p>' . ($en ? 'You can have ' . MAKS_PER_EPOST . ' alerts. Delete one first, then open the link again.' : 'Du kan ha ' . MAKS_PER_EPOST . ' varsler. Slett ett først, og åpne lenken på nytt.') . '</p>' . $mine);
            sql('UPDATE varsler SET bekreftet = ? WHERE id = ?', [utc($na), $v['id']]);
        }
        side($v['sprak'], $en ? 'The alert is on' : 'Varselet er på', $valg . '<p>' . ($en ? 'We will email you when the forecast reaches this. The alert lasts until 1 June.' : 'Du får e-post når prognosen når dette. Varselet gjelder til 1. juni.') . '</p>' . $mine);
    }

    if (isset($_GET['s'])) { // se og slett
        $v = finnKode('s', $_GET['s']); $ett = ($_POST['List-Unsubscribe'] ?? '') === 'One-Click';
        if (!$v) { if ($ett) { http_response_code(200); exit; } ikkeFunnet(); }
        $en = $v['sprak'] === 'en'; $slett = $_POST['slett'] ?? '';
        if ($post && ($ett || $slett === 'alle')) { // avmelding fra e-postprogrammet stopper alt
            sql('DELETE FROM varsler WHERE epost = ?', [$v['epost']]);
            side($v['sprak'], $en ? 'All alerts are deleted' : 'Alle varslene er slettet', '<p>' . ($en ? 'Your email address is deleted too.' : 'E-postadressen din er også slettet.') . '</p>');
        }
        if ($post && is_string($slett) && ctype_digit($slett)) sql('DELETE FROM varsler WHERE id = ? AND epost = ?', [(int) $slett, $v['epost']]);
        $alle = sql('SELECT * FROM varsler WHERE epost = ? AND bekreftet IS NOT NULL ORDER BY id', [$v['epost']])->fetchAll();
        if (!$alle) side($v['sprak'], $en ? 'You have no alerts' : 'Du har ingen varsler', '');
        $til = $slett === (string) $v['id'] ? lenke('s', $alle[0]) : ''; $ul = '';
        foreach ($alle as $x) { $x['sprak'] = $v['sprak']; $ul .= '<li><span><b>' . h(stedsnavn($x)) . '</b><br>' . h(valgTxt($x)) . '</span><form method="post" action="' . h($til) . '"><button class="s" name="slett" value="' . $x['id'] . '">' . ($en ? 'Delete' : 'Slett') . '</button></form></li>'; }
        side($v['sprak'], $en ? 'Your alerts' : 'Varslene dine', "<ul>$ul</ul>" . '<form method="post" action="' . h($til) . '"><button name="slett" value="alle">' . ($en ? 'Delete all alerts and my email' : 'Slett alle varsler og e-posten min') . '</button></form>');
    }

    if (!$post) { header('Location: ' . cfg()['side']); exit; }

    // nytt varsel fra skjemaet på powcheck.no
    $fra = rtrim(cfg()['side'], '/'); $o = $_SERVER['HTTP_ORIGIN'] ?? ''; if ($o !== $fra && $o !== str_replace('://', '://www.', $fra)) svar(['feil' => 'opphav'], 403);
    header("Access-Control-Allow-Origin: $o"); header('Vary: Origin');
    $f = fn(string $k): string => is_string($_POST[$k] ?? null) ? trim($_POST[$k]) : '';
    if ($f('nettside') !== '') svar(['ok' => true]); // felle for roboter
    $epost = strtolower($f('epost')); $omrade = $f('omrade'); $sted = $f('sted'); $sprak = $f('sprak') === 'en' ? 'en' : 'no'; $cm = $f('cm'); $dogn = (int) $f('dogn');
    if (strlen($epost) > 190 || !filter_var($epost, FILTER_VALIDATE_EMAIL) || !preg_match('/^[a-z0-9.!#$%&\'*+\/=?^_`{|}~@-]+$/', $epost)) svar(['feil' => 'epost'], 400);
    if (!ctype_digit($cm) || (int) $cm < 1 || (int) $cm > 200 || !in_array($dogn, DAGER, true) || !isset(steder()[$omrade][$sted])) svar(['feil' => 'valg'], 400);
    rydd($na);
    // grenser per døgn: 20 per nettadresse, 6 per e-post og 300 til sammen. Bare signerte avtrykk lagres, i ett døgn
    $merke = fn(string $s): string => hash_hmac('sha256', $s, cfg()['hemmelig']);
    foreach ([['ip', $merke($_SERVER['REMOTE_ADDR'] ?? ''), 20], ['epost', $merke($epost), 6], ['alt', 'alt', 300]] as [$type, $hvem, $maks])
        if (sql('SELECT COUNT(*) FROM forsok WHERE type = ? AND hvem = ?', [$type, $hvem])->fetchColumn() >= $maks) svar(['feil' => 'mange'], 429);
        else sql('INSERT INTO forsok (type, hvem, tid) VALUES (?, ?, ?)', [$type, $hvem, utc($na)]);
    sql('INSERT INTO varsler (epost, omrade, sted, cm, dogn, sprak, opprettet, utloper) VALUES (?, ?, ?, ?, ?, ?, ?, ?)', [$epost, $omrade, $sted, (int) $cm, $dogn, $sprak, utc($na), utc(nesteUtlop($na))]);
    $v = sql('SELECT * FROM varsler WHERE id = ?', [(int) db()->lastInsertId()])->fetch(); $navn = stedsnavn($v); $en = $sprak === 'en';
    try {
        sendMail($epost, $en ? "Confirm your PowCheck alert for $navn" : "Bekreft PowCheck-varselet for $navn",
            [$en ? "You asked for an email when the snow forecast for $navn shows " . valgTxt($v) . '.' : "Du har bedt om e-post når snøvarselet for $navn viser " . valgTxt($v) . '.', [$en ? 'Switch on the alert' : 'Slå på varselet', lenke('b', $v)], $en ? 'The link works for two days. If this was not you, ignore this email and nothing more will be sent.' : 'Lenken virker i to døgn. Var det ikke deg, kan du se bort fra e-posten. Da sendes ikke noe mer.'],
            ['PowCheck · powcheck.no', 'ANOLA GEO AS, org.nr. 926 998 579']);
    } catch (Throwable $e) { sql('DELETE FROM varsler WHERE id = ?', [$v['id']]); throw $e; }
    svar(['ok' => true]);
} catch (Throwable $e) {
    error_log('powcheck-varsel: ' . $e->getMessage());
    if (($_SERVER['REQUEST_METHOD'] ?? '') === 'POST' && !isset($_GET['b']) && !isset($_GET['s'])) svar(['feil' => 'server'], 500);
    side('no', 'Noe gikk galt', '<p>Prøv igjen senere.</p><p lang="en">Something went wrong. Please try again later.</p>', 500);
}
