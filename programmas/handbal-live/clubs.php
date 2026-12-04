<?php
declare(strict_types=1);

/** Canonical club names, without the competition/category suffix used by Clubee. */
function clubName(string $team): string {
    static $names = [];
    return $names[$team] ?? ($names[$team] = clubNormaliseName($team));
}

function clubNormaliseName(string $team): string {
    $name = trim(preg_replace('/\s+/u', ' ', preg_replace('/\s*\(.*$/u', '', $team)));
    if (preg_match('/^Heren 1 SHL Besox Handbalclub Izegem$/iu', $name)) return 'Besox Izegem';
    if (str_starts_with($name, 'Maasmechelen 65')) return 'Maasmechelen 65';
    $name = trim(preg_replace('/\s+(?:Cup|Scup|D[123]?|U\d+|B18|G\s?\d+|M\d+|JM\d+|J14P|Promo|CLH|Lotto|Beker|regiobeker|FitHB|G-Wings|Seniors|SHL|Damen|Herren|\d+)(?:\s.*|$)/iu', '', $name));
    $aliases = [
        'apolloon spurs' => 'HBC Apolloon Spurs', 'besox handbalclub izegem' => 'Besox Izegem',
        'buggenhout' => 'Elita Buggenhout',
        'dameshandbalclub overpelt' => 'DHC Overpelt', 'db gent' => 'HC Don Bosco Gent',
        'hbc dendermonde' => 'Dendermonde', 'derdaele sp. pelt' => 'Derdaele Sporting Pelt',
        'sporting pelt' => 'Derdaele Sporting Pelt', 'desselgemse' => 'Desselgemse Handbalclub',
        'e. aarschot' => 'Handbalclub Eagles Aarschot', 'ehc tournai' => 'Estudiantes Tournai',
        'elita lebbeke' => 'Lebbeke', 'elita lebbeke -' => 'Lebbeke', 'eupen' => 'KTSV Eupen',
        'hbc evergem' => 'Evergem', 'hc eynatten-raeren' => 'Eynatten-Raeren',
        'handbalclub groot berlare' => 'Groot Berlare', 'h. bilzen' => 'Handbal Hestia Bilzen',
        'h. tessenderlo' => 'Hannibal Tessenderlo', 'handbal lokeren' => 'Lokeren',
        'handbalclub aalst' => 'Aalst', 'handbalclub roeselare' => 'Roeselare',
        'handbalclub thor' => 'Thor', 'hb sint-truiden' => 'Sint-Truiden', 'hc atomix' => 'AtomiX',
        'hc kraainem' => 'Kraainem', 'hc pentagoon kortessem' => 'Pentagoon Kortessem',
        'p. kortessem' => 'Pentagoon Kortessem', 'hc perwez pbh' => 'Perwez',
        'hc sprimont' => 'Sprimont', 'hc visé bm' => 'Visé BM', 'hsc tubize' => 'Tubize',
        'hubo' => 'HUBO Handbal', 'hv kwanten arena' => 'Kwanten Arena',
        "hvh 't noorden b" => "HvH 't Noorden", 'kreasa handbal houthalen' => 'Kreasa Houthalen',
        'renaissance montegnée hc' => 'Renaissance Montegnée', 'union beynoise handball' => 'Union Beynoise',
        'united brussels hc sélection coupe dames' => 'United Brussels',
        'united west b' => 'United West', 'united west l' => 'United West', 'united west t-b' => 'United West',
    ];
    // Unicode case-insensitive matching works without the optional mbstring extension.
    foreach ($aliases as $alias => $canonical) {
        if (preg_match('/^' . preg_quote($alias, '/') . '$/iu', $name)) return $canonical;
    }
    if (preg_match('/^(?:Bye|TBA|HC Test|KIDS DAY|BTB Aachen|Compiègne|Diekirch CHEV|Dudelange|Gelpe-Strombach|Hazebrouck|HC Weiden|Merkstein|Riemke|Saint-Amand)$/iu', $name)) return '';
    static $catalog = null;
    $catalog = $catalog ?? require __DIR__ . '/club-catalog.php';
    foreach ($catalog as $canonical) {
        if (preg_match('/^' . preg_quote($canonical, '/') . '$/iu', $name)) return $canonical;
    }
    return $name;
}

function clubDataDirectory(): string {
    $configured = getenv('HANDBAL_LIVE_CACHE_DIR');
    if (is_string($configured) && $configured !== '') return rtrim($configured, '/\\');
    return sys_get_temp_dir() . '/handbal-live-' . substr(hash('sha256', __DIR__), 0, 16);
}

/** A lightweight starting list: opening the dropdown never downloads calendars. */
function clubDirectory(): array {
    $names = require __DIR__ . '/club-catalog.php';
    $cached = json_decode((string)@file_get_contents(clubDataDirectory() . '/clubs-v1.json'), true);
    if (is_array($cached)) foreach ($cached as $name) {
        if (is_string($name) && $name !== '' && strlen($name) <= 200) $names[] = $name;
    }
    $names = array_values(array_unique($names));
    usort($names, 'strnatcasecmp');
    return $names;
}

function clubHasGame(array $game, string $club): bool {
    return ($game['homeClub'] ?? clubName($game['home'])) === $club
        || ($game['awayClub'] ?? clubName($game['away'])) === $club;
}

/** Random browser identifier; the actual preference stays on the server. */
function clubPreferenceId(): ?string {
    $id = $_COOKIE['handbal_live_visitor'] ?? '';
    return is_string($id) && preg_match('/^[a-f0-9]{64}$/D', $id) ? $id : null;
}

function clubPreferenceDirectory(): string {
    $configured = getenv('HANDBAL_LIVE_PREFERENCES_DIR');
    return is_string($configured) && $configured !== '' ? rtrim($configured, '/\\') : clubDataDirectory() . '/preferences';
}

function clubPreference(): string {
    $id = clubPreferenceId();
    if ($id === null) return '';
    $path = clubPreferenceDirectory() . '/' . $id . '.json';
    if (!is_file($path) || time() - (int)filemtime($path) > 31536000) return '';
    $preference = json_decode((string)@file_get_contents($path), true);
    $club = $preference['club'] ?? '';
    return is_string($club) && in_array($club, clubDirectory(), true) ? $club : '';
}

function clubSavePreference(string $club): void {
    $directory = clubPreferenceDirectory();
    if (!is_dir($directory) && !@mkdir($directory, 0700, true) && !is_dir($directory)) {
        throw new RuntimeException('De hosting kan je standaardclub niet bewaren.', 503);
    }
    $id = clubPreferenceId() ?? bin2hex(random_bytes(32));
    if (@file_put_contents($directory . '/' . $id . '.json', json_encode(['club' => $club], JSON_UNESCAPED_UNICODE), LOCK_EX) === false) {
        throw new RuntimeException('De hosting kan je standaardclub niet bewaren.', 503);
    }
    $path = str_replace('\\', '/', dirname($_SERVER['SCRIPT_NAME'] ?? '/'));
    setcookie('handbal_live_visitor', $id, ['expires' => time() + 31536000,
        'path' => rtrim($path, '/') . '/', 'secure' => !empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off',
        'httponly' => true, 'samesite' => 'Lax']);
}
