<?php
// PowCheck-varsel: felles funksjoner for index.php (skjema og lenker) og send.php (cron). Krever PHP 8.1 med PDO, openssl og curl.
declare(strict_types=1);
const DAGER = [1, 2, 3, 5, 7, 10], MIN_MODELLER = 3, MAKS_PER_EPOST = 20;
const T_FORMAT = 'Y-m-d H:i:s'; // alltid UTC

function cfg(): array { static $c; return $c ??= require (getenv('VARSEL_CONFIG') ?: __DIR__ . '/config.php'); }
function utc(int $t): string { return gmdate(T_FORMAT, $t); }
function fraUtc(string $s): int { return (int) strtotime($s . ' UTC'); }

function db(): PDO {
    static $d; if ($d) return $d; $c = cfg();
    if (strlen($c['hemmelig'] ?? '') < 32 || str_starts_with($c['hemmelig'], 'MINST')) throw new RuntimeException('config: hemmelig er ikke satt');
    $d = new PDO($c['db'], $c['db_bruker'] ?? null, $c['db_passord'] ?? null, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC]);
    $my = $d->getAttribute(PDO::ATTR_DRIVER_NAME) === 'mysql';
    $id = $my ? 'INT UNSIGNED AUTO_INCREMENT PRIMARY KEY' : 'INTEGER PRIMARY KEY AUTOINCREMENT'; $slutt = $my ? ' DEFAULT CHARSET=utf8mb4' : '';
    $d->exec("CREATE TABLE IF NOT EXISTS varsler (id $id, epost VARCHAR(190) NOT NULL, omrade VARCHAR(10) NOT NULL, sted VARCHAR(20) NOT NULL, cm INT NOT NULL, dogn INT NOT NULL,
        sprak VARCHAR(2) NOT NULL, opprettet VARCHAR(19) NOT NULL, bekreftet VARCHAR(19) NULL, sjekket VARCHAR(40) NULL, varslet_t0 VARCHAR(19) NULL, utloper VARCHAR(19) NOT NULL)$slutt");
    $d->exec("CREATE TABLE IF NOT EXISTS forsok (type VARCHAR(10) NOT NULL, hvem VARCHAR(64) NOT NULL, tid VARCHAR(19) NOT NULL)$slutt");
    return $d;
}
function sql(string $q, array $a = []): PDOStatement { $s = db()->prepare($q); $s->execute($a); return $s; }

// Lenkene er signert, så det trengs ingen lagrede koder. $hva: 'b' = bekreft, 's' = se og slett
function lenkekode(string $hva, array $v): string { return $v['id'] . '-' . substr(hash_hmac('sha256', "$hva|{$v['id']}|{$v['epost']}|{$v['opprettet']}", cfg()['hemmelig']), 0, 40); }
function finnKode(string $hva, string $kode): ?array {
    if (!preg_match('/^(\d{1,9})-[0-9a-f]{40}$/', $kode, $m)) return null;
    $v = sql('SELECT * FROM varsler WHERE id = ?', [(int) $m[1]])->fetch();
    return $v && hash_equals(lenkekode($hva, $v), $kode) ? $v : null;
}
function lenke(string $hva, array $v): string { return cfg()['adresse'] . "?$hva=" . lenkekode($hva, $v); }
function nesteUtlop(int $na): int { $aar = (int) gmdate('Y', $na); $t = gmmktime(0, 0, 0, 6, 1, $aar); return $t > $na ? $t : gmmktime(0, 0, 0, 6, 1, $aar + 1); }
function rydd(int $na): void {
    sql('DELETE FROM varsler WHERE (bekreftet IS NULL AND opprettet < ?) OR utloper <= ?', [utc($na - 48 * 3600), utc($na)]);
    sql('DELETE FROM forsok WHERE tid < ?', [utc($na - 24 * 3600)]);
}

function hent(string $sti): array {
    $h = curl_init(cfg()['side'] . $sti);
    curl_setopt_array($h, [CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 40, CURLOPT_FAILONERROR => true, CURLOPT_USERAGENT => 'PowCheck-varsel/1.0']);
    $s = curl_exec($h); if ($s === false) throw new RuntimeException("$sti: " . curl_error($h));
    $d = json_decode($s, true); if (!is_array($d)) throw new RuntimeException("$sti: ikke JSON"); return $d;
}
function steder(): array { // lagres lokalt i ett døgn; faller tilbake til gammel kopi når powcheck.no ikke svarer
    static $s; if ($s) return $s; $f = sys_get_temp_dir() . '/powcheck-steder-' . md5(cfg()['hemmelig']) . '.json';
    if (is_file($f) && filemtime($f) > time() - 86400 && ($s = json_decode((string) file_get_contents($f), true))) return $s;
    try { $s = hent('varsel/steder.json'); file_put_contents($f, json_encode($s)); }
    catch (Throwable $e) { $s = is_file($f) ? json_decode((string) file_get_contents($f), true) : null; if (!$s) throw $e; }
    return $s;
}

// Samme regel som i assets/varsel.js: median av modellene som dekker hele perioden, minst tre. Gir [median, lavest, høyest, antall]
function prognose(?array $blokker, int $dogn): ?array {
    $n = $dogn * 2; $xs = [];
    foreach ($blokker ?? [] as $b) { if (!is_array($b) || count($b) < $n) continue; $d = array_slice($b, 0, $n); if (in_array(null, $d, true)) continue; $xs[] = array_sum($d); }
    $k = count($xs); if ($k < MIN_MODELLER) return null; sort($xs); $m = intdiv($k, 2);
    return [$k % 2 ? $xs[$m] : ($xs[$m - 1] + $xs[$m]) / 2, $xs[0], $xs[$k - 1], $k];
}
function cmTxt(float $v, string $sprak): string { $t = $v < .5 ? '0' : ($v < 10 ? (string) (round($v * 2) / 2) : (string) round($v)); return $sprak === 'en' ? $t : str_replace('.', ',', $t); }
function valgTxt(array $v): string { $n = (int) $v['dogn'];
    return $v['sprak'] === 'en' ? "at least {$v['cm']} cm within " . ($n === 1 ? '1 day' : "$n days") : "minst {$v['cm']} cm i løpet av $n døgn"; }
function h(string $s): string { return htmlspecialchars($s, ENT_QUOTES, 'UTF-8'); }

// Avsnitt: tekst, eller [tekst, lenke] for en knapp. Gir både ren tekst og HTML, uten bilder og sporing
function sendMail(string $til, string $emne, array $avsnitt, array $bunn, ?string $stopp = null): void {
    $c = cfg(); $t = ''; $u = '';
    foreach ($avsnitt as $a) {
        if (is_array($a)) { $t .= "$a[0]:\n$a[1]\n\n"; $u .= '<p style="margin:0 0 18px"><a href="' . h($a[1]) . '" style="display:inline-block;background:#1f5fa8;color:#fff;text-decoration:none;font-weight:600;padding:11px 18px;border-radius:8px">' . h($a[0]) . '</a></p>'; }
        else { $t .= "$a\n\n"; $u .= '<p style="margin:0 0 14px">' . nl2br(h($a)) . '</p>'; }
    }
    $t .= "--\n"; $b = [];
    foreach ($bunn as $a) { $t .= is_array($a) ? "$a[0]: $a[1]\n" : "$a\n"; $b[] = is_array($a) ? '<a href="' . h($a[1]) . '" style="color:#1f5fa8">' . h($a[0]) . '</a>' : h($a); }
    $html = '<!doctype html><html><body style="margin:0;padding:24px;background:#f3f5f8;font:15px/1.5 Arial,sans-serif;color:#18212c"><div style="max-width:520px;margin:auto;background:#fff;border:1px solid #d5dbe3;border-radius:12px;padding:22px 24px">'
        . $u . '<p style="margin:20px 0 0;padding-top:12px;border-top:1px solid #d5dbe3;color:#5b6776;font-size:12px">' . implode('<br>', $b) . '</p></div></body></html>';
    $skille = 'pc' . bin2hex(random_bytes(12)); $kod = fn($s) => chunk_split(base64_encode($s));
    $hode = ['Date: ' . gmdate('D, d M Y H:i:s') . ' +0000', "From: PowCheck <{$c['fra']}>", "To: <$til>", 'Subject: ' . implode("\r\n ", array_map(fn($x) => '=?UTF-8?B?' . base64_encode($x) . '?=', mb_str_split($emne, 20, 'UTF-8'))),
        'Message-ID: <' . bin2hex(random_bytes(12)) . strstr($c['fra'], '@') . '>', 'MIME-Version: 1.0', 'Auto-Submitted: auto-generated', "Content-Type: multipart/alternative; boundary=\"$skille\""];
    if (!empty($c['svar_til'])) $hode[] = "Reply-To: <{$c['svar_til']}>";
    if ($stopp) { $hode[] = "List-Unsubscribe: <$stopp>"; $hode[] = 'List-Unsubscribe-Post: List-Unsubscribe=One-Click'; }
    $del = fn($type, $s) => "--$skille\r\nContent-Type: text/$type; charset=UTF-8\r\nContent-Transfer-Encoding: base64\r\n\r\n" . $kod($s);
    smtp($til, implode("\r\n", $hode) . "\r\n\r\n" . $del('plain', $t) . $del('html', $html) . "--$skille--\r\n");
}
function smtp(string $til, string $data): void {
    $c = cfg(); $sik = $c['smtp_sikkerhet'];
    $f = @stream_socket_client(($sik === 'ssl' ? 'ssl://' : 'tcp://') . $c['smtp_vert'] . ':' . $c['smtp_port'], $nr, $feil, 20);
    if (!$f) throw new RuntimeException("SMTP: $feil"); stream_set_timeout($f, 20);
    $si = function (?string $k, int $vent) use ($f): void {
        if ($k !== null) fwrite($f, "$k\r\n");
        do { $l = fgets($f, 2048); if ($l === false) throw new RuntimeException('SMTP: forbindelsen ble brutt'); } while (($l[3] ?? ' ') === '-');
        if ((int) $l !== $vent) throw new RuntimeException('SMTP: ' . trim($l));
    };
    try {
        $navn = substr((string) strstr($c['fra'], '@'), 1); $si(null, 220); $si("EHLO $navn", 250);
        if ($sik === 'starttls') { $si('STARTTLS', 220); if (!stream_socket_enable_crypto($f, true, STREAM_CRYPTO_METHOD_TLS_CLIENT)) throw new RuntimeException('SMTP: TLS feilet'); $si("EHLO $navn", 250); }
        if ($c['smtp_bruker'] !== '') { $si('AUTH LOGIN', 334); $si(base64_encode($c['smtp_bruker']), 334); $si(base64_encode($c['smtp_passord']), 235); }
        $si("MAIL FROM:<{$c['fra']}>", 250); $si("RCPT TO:<$til>", 250); $si('DATA', 354);
        $si(preg_replace('/^\./m', '..', rtrim($data, "\r\n")) . "\r\n.", 250); @fwrite($f, "QUIT\r\n");
    } finally { fclose($f); }
}
