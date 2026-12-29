<?php
// Henter siste utgave av PowCheck fra GitHub til webhotellet hos Gigahost. Kjøres av cron: php hent.php [innstillingsfil]
// Bare filene nettsiden trenger, legges ut (se skalUt). Skript, jobber, arkiv og dokumentasjon blir aldri lagt i webmappen.
// Innstillinger i config.php ved siden av (aldri i repoet): 'mal' webmappen, 'test' true = skjult for søkemotorer og uten
// besøksmåling, 'nokkel' lesenøkkel til repoet (tom så lenge det er offentlig).
declare(strict_types=1);
if (PHP_SAPI !== 'cli') { http_response_code(403); exit; }
const REPO = 'aoageo-eng/powcheck';
const MERKE = '# Lages av hosting/hent.php';
$c = require ($argv[1] ?? __DIR__ . '/config.php');
$mal = rtrim($c['mal'], '/'); $test = !empty($c['test']); $nokkel = $c['nokkel'] ?? '';
if (!is_dir($mal) || !is_writable($mal)) feil("webmappen finnes ikke: $mal");
$id = md5($mal); $status = __DIR__ . "/status-$id.json";
$las = fopen(__DIR__ . "/las-$id", 'c'); if (!$las || !flock($las, LOCK_EX | LOCK_NB)) exit("kjører allerede\n");

function feil(string $m): never { fwrite(STDERR, gmdate('c') . " FEIL: $m\n"); exit(1); }
function skalUt(string $f): bool {
    if (str_contains($f, '..')) return false;
    if (in_array($f, ['index.html', 'favicon.svg', 'varsel/steder.json'], true)) return true;
    if (preg_match('~^(assets|norge|meldt-mot-kom|om|personvern)/~', $f)) return true;
    if (preg_match('~^game/[^/]+\.(html|js|css)$~', $f)) return true;
    return str_starts_with($f, 'data/') && !preg_match('~^data/(arkiv/|norge/arkiv/|debug\.json$)~', $f);
}
function hent(string $url, string $nokkel, ?string $fil = null, array $hoder = []): string {
    $h = curl_init($url); $ut = $fil ? fopen($fil, 'wb') : null;
    curl_setopt_array($h, [CURLOPT_FOLLOWLOCATION => true, CURLOPT_MAXREDIRS => 3, CURLOPT_PROTOCOLS_STR => 'https', CURLOPT_REDIR_PROTOCOLS_STR => 'https', CURLOPT_FAILONERROR => true, CURLOPT_CONNECTTIMEOUT => 15, CURLOPT_TIMEOUT => 120,
        CURLOPT_USERAGENT => 'PowCheck-hosting', CURLOPT_HTTPHEADER => $hoder] + ($nokkel !== '' ? [CURLOPT_USERPWD => "x-access-token:$nokkel"] : []) + ($ut ? [CURLOPT_FILE => $ut] : [CURLOPT_RETURNTRANSFER => true]));
    $s = curl_exec($h); if ($ut) fclose($ut);
    if ($s === false) feil(parse_url($url, PHP_URL_HOST) . ': ' . curl_error($h));
    return is_string($s) ? $s : '';
}
function filer(string $rot): array {
    $ut = []; $i = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($rot, FilesystemIterator::SKIP_DOTS));
    foreach ($i as $x) if ($x->isFile() && !$x->isLink()) $ut[] = substr($x->getPathname(), strlen($rot) + 1);
    return $ut;
}
function slett(string $d): void {
    if (!is_dir($d)) return;
    foreach (new RecursiveIteratorIterator(new RecursiveDirectoryIterator($d, FilesystemIterator::SKIP_DOTS), RecursiveIteratorIterator::CHILD_FIRST) as $x) $x->isDir() && !$x->isLink() ? rmdir($x->getPathname()) : unlink($x->getPathname());
    rmdir($d);
}
function legg(string $til, string $s): void { // byttes i ett, så ingen besøkende får en halv fil
    if (!is_dir(dirname($til)) && !mkdir(dirname($til), 0755, true)) feil('kan ikke lage mappe');
    $t = dirname($til) . '/.ny-' . bin2hex(random_bytes(5));
    if (file_put_contents($t, $s) !== strlen($s) || !chmod($t, 0644) || !rename($t, $til)) { @unlink($t); feil("kan ikke skrive $til"); }
}

// 1. Er det noe nytt? Leser bare hvilken commit main står på
$refs = hent('https://github.com/' . REPO . '.git/info/refs?service=git-upload-pack', $nokkel);
if (!preg_match('~([0-9a-f]{40}) refs/heads/main\n~', $refs, $m)) feil('fant ikke main');
$sha = $m[1]; $for = is_file($status) ? json_decode((string) file_get_contents($status), true) : [];
$merke = $sha . '-' . md5_file(__FILE__) . ($test ? '-test' : '');
if (($for['merke'] ?? '') === $merke) { echo gmdate('c'), ' uendret ', substr($sha, 0, 7), "\n"; exit; }

// 2. Last ned og pakk ut i en egen mappe
$tmp = sys_get_temp_dir() . '/powcheck-' . bin2hex(random_bytes(6)); mkdir($tmp, 0700); register_shutdown_function(fn() => slett($tmp));
$pakke = "$tmp/a.tar.gz";
$nokkel === '' ? hent('https://codeload.github.com/' . REPO . "/tar.gz/$sha", '', $pakke) : hent('https://api.github.com/repos/' . REPO . "/tarball/$sha", $nokkel, $pakke, ['Accept: application/vnd.github+json']);
try { (new PharData($pakke))->extractTo("$tmp/ut"); } catch (Throwable $e) { feil('kan ikke pakke ut: ' . $e->getMessage()); }
$rot = glob("$tmp/ut/*", GLOB_ONLYDIR)[0] ?? feil('tom pakke');
$nye = array_values(array_filter(filer($rot), 'skalUt'));
foreach (['index.html', 'norge/index.html', 'data/latest.json', 'data/version.json', 'assets/site.css'] as $k) if (!in_array($k, $nye, true)) feil("$k mangler i pakken");
foreach (['data/latest.json', 'data/version.json'] as $k) if (!is_array(json_decode((string) file_get_contents("$rot/$k"), true))) feil("$k er ikke gyldig JSON");

// 3. Legg ut bare det som er endret. Sidene og version.json til slutt, så de aldri peker på filer som ikke er på plass
$rang = fn(string $f): int => str_ends_with($f, 'version.json') ? 2 : (str_ends_with($f, '.html') ? 1 : 0);
usort($nye, fn($a, $b) => $rang($a) <=> $rang($b) ?: strcmp($a, $b));
foreach ($test ? ['.htaccess'] : ['.htaccess', 'varsel/.htaccess'] as $k) if (is_file("$mal/$k") && !str_starts_with((string) file_get_contents("$mal/$k"), MERKE)) feil("$k er laget av noen andre. Se på den og flytt den først");
$endret = 0; $liste = [];
$ut = function (string $f, string $s) use ($mal, &$endret, &$liste): void { $liste[] = $f; if (is_file("$mal/$f") && hash_file('sha256', "$mal/$f") === hash('sha256', $s)) return; legg("$mal/$f", $s); $endret++; };
// Varseltjenesten ligger i undermappen varsel/ og arver .htaccess herfra. Den får sin egen først, ellers gir lenkene i e-postene 403
if (!$test) $ut('varsel/.htaccess', varselHtaccess());
$ut('.htaccess', htaccess($test)); $ut('robots.txt', $test ? "User-agent: *\nDisallow: /\n" : "User-agent: *\nAllow: /\n");
foreach ($nye as $f) {
    $s = (string) file_get_contents("$rot/$f");
    if ($test && str_ends_with($f, '.html')) $s = preg_replace('~<!-- Cloudflare Web Analytics -->.*?<!-- End Cloudflare Web Analytics -->~s', '', $s) ?? $s;
    $ut($f, $s);
}
// Filer vi selv la ut sist, men som er borte nå, slettes. Andre filer i webmappen røres ikke
$borte = 0; foreach (array_diff($for['filer'] ?? [], $liste) as $f) if (!str_contains($f, '..') && is_file("$mal/$f")) { unlink("$mal/$f"); $borte++; }
legg($status, json_encode(['merke' => $merke, 'sha' => $sha, 'tid' => gmdate('c'), 'filer' => $liste]));
echo gmdate('c'), ' lagt ut ', substr($sha, 0, 7), ': ', count($liste), " filer, $endret endret, $borte slettet\n";

function htaccess(bool $test): string {
    return MERKE . "\nDirectoryIndex index.html\nOptions -Indexes\nAddType font/woff2 .woff2\nAddDefaultCharset utf-8\n"
        . "<IfModule mod_rewrite.c>\nRewriteEngine On\n"
        . ($test ? '' : "RewriteCond %{HTTP_HOST} ^www\\.powcheck\\.no$ [NC]\nRewriteCond %{REQUEST_URI} !^/\\.well-known/\nRewriteRule ^ https://powcheck.no%{REQUEST_URI} [R=301,L]\n")
        . "RewriteCond %{HTTPS} !=on\nRewriteCond %{REQUEST_URI} !^/\\.well-known/\nRewriteRule ^ https://%{HTTP_HOST}%{REQUEST_URI} [R=301,L]\n</IfModule>\n"
        . "<IfModule mod_deflate.c>\nAddOutputFilterByType DEFLATE text/html text/css application/javascript text/javascript application/json image/svg+xml\n</IfModule>\n"
        . "<IfModule mod_headers.c>\nHeader set X-Content-Type-Options nosniff\nHeader set Referrer-Policy strict-origin-when-cross-origin\n" . ($test ? "Header set X-Robots-Tag \"noindex, nofollow\"\n" : '')
        . "Header set Cache-Control \"max-age=600\"\n<FilesMatch \"\\.woff2$\">\nHeader set Cache-Control \"max-age=2592000\"\n</FilesMatch>\n<FilesMatch \"^version\\.json$\">\nHeader set Cache-Control \"no-cache\"\n</FilesMatch>\n</IfModule>\n";
}
function varselHtaccess(): string { // samme hoder som varsel/index.php setter selv; uten dem gjelder hovedsidens, som lar sidene mellomlagres
    return MERKE . "\nDirectoryIndex index.php\n<IfModule mod_headers.c>\nHeader set Cache-Control \"no-store\"\nHeader set Referrer-Policy \"no-referrer\"\nHeader set X-Robots-Tag \"noindex\"\n</IfModule>\n";
}
