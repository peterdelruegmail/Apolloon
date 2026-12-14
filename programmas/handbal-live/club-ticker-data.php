<?php
declare(strict_types=1);
require_once __DIR__ . '/competition-data.php';
require_once __DIR__ . '/clubs.php';
require_once __DIR__ . '/ranking-links.php';

/** Read only the public competition menu, never URLs supplied by visitors. */
function tickerSources(array $node, array &$sources, bool $inside = false): void {
    $inside = $inside || ($node['name'] ?? '') === 'COMPETITION';
    if ($inside && ($node['page']['type'] ?? '') === 'results'
        && is_string($node['url'] ?? null) && preg_match('/^[a-zA-Z0-9_-]+v4$/D', $node['url'])) {
        $sources['https://www.clubee.com/handballbelgium/' . $node['url']] = true;
    }
    foreach ($node as $child) if (is_array($child)) tickerSources($child, $sources, $inside);
}

/** All phases are present in the public Next.js payload, including youth groups. */
function tickerCollectGames(array $node, array &$games, int &$recognised, ?string $club = null, ?array &$clubs = null, ?string $rankingUrl = null): void {
    if (is_array($node['team1'] ?? null) && is_array($node['team2'] ?? null)
        && preg_match('/^[1-9][0-9]{0,11}$/D', (string)($node['id'] ?? ''))
        && is_string($node['start_date'] ?? null)) {
        $date = substr($node['start_date'], 0, 10);
        if (!tickerDate($date)) return;
        $recognised++;
        $home = $node['team1']['full_name'] ?? $node['team1']['name'] ?? '';
        $away = $node['team2']['full_name'] ?? $node['team2']['name'] ?? '';
        if (!is_string($home) || !is_string($away) || $home === '' || $away === '') return;
        $homeClub = ($node['team1']['country']['name'] ?? 'be') === 'be' ? clubName($home) : '';
        $awayClub = ($node['team2']['country']['name'] ?? 'be') === 'be' ? clubName($away) : '';
        if ($clubs !== null) foreach ([$homeClub, $awayClub] as $name) if ($name !== '') $clubs[$name] = true;
        // Discard other clubs immediately, before accumulating any match data.
        if ($club !== null && $homeClub !== $club && $awayClub !== $club) return;
        $id = (string)$node['id'];
        $gameRanking = $rankingUrl;
        if ($rankingUrl !== null && preg_match('/^[1-9][0-9]*$/D', (string)($node['competition']['id'] ?? ''))) {
            $gameRanking = preg_replace('~/leagues/[0-9]+/~', '/leagues/' . $node['competition']['id'] . '/', $rankingUrl);
        }
        $homePic = $node['team1']['pic'] ?? null;
        $awayPic = $node['team2']['pic'] ?? null;
        $homeLogo = is_string($homePic) ? logoUrl($homePic) : null;
        $awayLogo = is_string($awayPic) ? logoUrl($awayPic) : null;
        $games[$id] = ['id' => $id, 'home' => $home, 'away' => $away,
            'homeClub' => $homeClub, 'awayClub' => $awayClub,
            'homeLogo' => $homeLogo ?? ($games[$id]['homeLogo'] ?? null),
            'awayLogo' => $awayLogo ?? ($games[$id]['awayLogo'] ?? null),
            'date' => $date, 'time' => !empty($node['time_unknown']) ? '' : substr($node['start_date'], 11, 5),
            'score' => scoreValue($node), 'cancelled' => !empty($node['cancelled']),
            'rankingUrl' => $gameRanking];
        return;
    }
    foreach ($node as $child) if (is_array($child)) tickerCollectGames($child, $games, $recognised, $club, $clubs, $rankingUrl);
}

function tickerDate(string $value): ?DateTimeImmutable {
    if (!preg_match('/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/D', $value)) return null;
    $date = DateTimeImmutable::createFromFormat('!Y-m-d', $value, new DateTimeZone('Europe/Brussels'));
    return $date && $date->format('Y-m-d') === $value ? $date : null;
}

/** Bounded concurrency prevents one connection per division at the same time. */
function tickerFetchPages(array $urls, bool $api = false): array {
    if (!$urls) return [];
    if (!function_exists('curl_multi_init')) throw new RuntimeException('De hosting mist PHP cURL.', 503);
    $results = [];
    foreach (array_chunk($urls, 6, true) as $batch) {
        $multi = curl_multi_init();
        $handles = [];
        try {
            foreach ($batch as $key => $url) {
                $handle = curl_init($url);
                curl_setopt_array($handle, [CURLOPT_RETURNTRANSFER => true, CURLOPT_FOLLOWLOCATION => false,
                    CURLOPT_CONNECTTIMEOUT => 5, CURLOPT_TIMEOUT => 12,
                    CURLOPT_SSL_VERIFYPEER => true, CURLOPT_SSL_VERIFYHOST => 2,
                    CURLOPT_HTTPHEADER => $api
                        ? ['Accept: application/json', 'X-Website: handballbelgium', 'Cache-Control: no-cache']
                        : ['Accept: text/html', 'Cache-Control: no-cache']]);
                $handles[$key] = $handle;
                curl_multi_add_handle($multi, $handle);
            }
            do {
                $code = curl_multi_exec($multi, $running);
                if ($code !== CURLM_OK) throw new RuntimeException('Clubee ophalen is mislukt.', 502);
                if ($running) curl_multi_select($multi, 0.2);
            } while ($running);
            foreach ($handles as $key => $handle) {
                $body = curl_multi_getcontent($handle);
                $results[$key] = curl_errno($handle) === 0 && (int)curl_getinfo($handle, CURLINFO_HTTP_CODE) === 200
                    && is_string($body) ? $body : null;
            }
        } finally {
            foreach ($handles as $handle) { curl_multi_remove_handle($multi, $handle); curl_close($handle); }
            curl_multi_close($multi);
        }
    }
    return $results;
}

function tickerReadCache(string $path): ?array {
    $file = @fopen($path, 'rb');
    if (!$file) return null;
    try {
        if (!flock($file, LOCK_SH)) return null;
        $cache = json_decode((string)stream_get_contents($file), true);
        flock($file, LOCK_UN);
        return is_array($cache) && isset($cache['fetchedAt'], $cache['checkedAt'])
            && is_array($cache['games'] ?? null) ? $cache : null;
    } finally { fclose($file); }
}

function tickerClubDirectory(string $club): string {
    return clubDataDirectory() . '/club-' . hash('sha256', $club);
}

/** Load the complete chosen club in one request, releasing source pages as they are parsed. */
function tickerCalendar(bool $navigation = false, array $knownSources = [], ?callable $fetchPages = null,
    string $club = 'HBC Apolloon Spurs', bool $reload = false): array {
    $directory = tickerClubDirectory($club);
    if (!is_dir($directory) && !@mkdir($directory, 0700, true) && !is_dir($directory)) {
        throw new RuntimeException('De hosting kan de tickercache niet aanmaken.', 503);
    }
    $path = $directory . '/calendar-v3.json';
    $cache = tickerReadCache($path);
    if ($cache && !empty($cache['rankingLinks']) && !empty($cache['teamLogos']) && ($navigation || !$reload)) return $cache;
    $lock = @fopen($directory . '/calendar.lock', 'c');
    if (!$lock) throw new RuntimeException('De hosting kan de tickercache niet openen.', 503);
    try {
        if (!flock($lock, LOCK_EX | LOCK_NB)) {
            if (!$cache) throw new RuntimeException('De clubkalender wordt al opgehaald. Probeer straks opnieuw.', 503);
            $cache['warning'] = 'De clubkalender wordt opgehaald; de laatste volledige wedstrijdlijst wordt getoond.';
            return $cache;
        }
        $latest = tickerReadCache($path);
        if ($latest && !empty($latest['rankingLinks']) && !empty($latest['teamLogos']) && !$reload) return $latest;
        try {
            $sources = [];
            foreach ($knownSources as $source) {
                if (is_string($source) && preg_match('~^https://www\.clubee\.com/handballbelgium/[a-zA-Z0-9_-]+v4$~D', $source)) $sources[$source] = true;
            }
            if (!$sources) {
                foreach (clubeePageValues(fetchClubee('https://www.clubee.com/handballbelgium', true)) as $node) {
                    tickerSources($node, $sources);
                }
            }
            if (!$sources) throw new RuntimeException('De competitielijst kon niet worden gelezen.', 502);
            $games = []; $foundClubs = [];
            $fetch = $fetchPages ?? 'tickerFetchPages';
            // All sources finish within this request, without retaining every HTML response.
            foreach (array_chunk(array_keys($sources), 6) as $batch) {
                $pages = $fetch($batch);
                foreach ($batch as $index => $source) {
                    $body = $pages[$index] ?? null;
                    if (!is_string($body)) throw new RuntimeException('Niet alle Clubee-reeksen konden worden opgehaald.', 502);
                    $recognised = 0;
                    $rankingUrl = competitionRankingFromHtml($body);
                    foreach (clubeePageValues($body) as $node) tickerCollectGames($node, $games, $recognised, $club, $foundClubs, $rankingUrl);
                    if (!$recognised) throw new RuntimeException('Een Clubee-reeks bevat geen herkenbare wedstrijden; de clubkalender is niet volledig gecontroleerd.', 502);
                    unset($pages[$index], $body, $node);
                }
            }
            $games = array_values($games);
            usort($games, fn($a, $b) => strcmp($a['date'] . $a['time'] . $a['id'], $b['date'] . $b['time'] . $b['id']));
            $result = ['rankingLinks' => true, 'teamLogos' => true, 'club' => $club, 'games' => $games, 'fetchedAt' => time(), 'checkedAt' => gmdate('Y-m-d\TH:i:s\Z')];
            tickerWriteCalendar($path, $result);
            $clubs = array_values(array_unique(array_merge(clubDirectory(), array_keys($foundClubs))));
            @file_put_contents(clubDataDirectory() . '/clubs-v1.json', json_encode($clubs, JSON_UNESCAPED_UNICODE), LOCK_EX);
            return $result;
        } catch (RuntimeException $error) {
            if (!$cache) throw $error;
            $cache['warning'] = $error->getMessage() . ' De laatste volledige wedstrijdlijst wordt getoond.';
            return $cache;
        }
    } finally { flock($lock, LOCK_UN); fclose($lock); }
}

function tickerWriteCalendar(string $path, array $value): void {
    if (@file_put_contents($path, json_encode($value, JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE), LOCK_EX) === false) {
        throw new RuntimeException('De hosting kan de kalendercache niet opslaan.', 503);
    }
}

/** An incomplete live update must not erase a previously known result. */
function tickerUpdateGame(array &$game, ?array $match): bool {
    if ($match === null || (string)($match['id'] ?? '') !== $game['id']
        || !is_array($match['team1'] ?? null) || !is_array($match['team2'] ?? null)) return false;
    $score = scoreValue($match);
    $cancelled = !empty($match['cancelled']);
    if (!$cancelled && $score === null && (($game['score'] ?? null) !== null
        || ($match['score1'] ?? null) !== null || ($match['score2'] ?? null) !== null)) return false;
    $game['score'] = $score;
    $game['cancelled'] = $cancelled;
    return true;
}

/** Preserve successful score checks when week navigation uses the saved season. */
function tickerSaveLiveGames(string $path, array $updates): bool {
    $file = @fopen($path, 'c+');
    if (!$file) return false;
    try {
        if (!flock($file, LOCK_EX)) return false;
        $previous = json_decode((string)stream_get_contents($file), true);
        $games = is_array($previous['games'] ?? null) ? $previous['games'] : [];
        foreach ($updates as $id => $game) $games[$id] = $game;
        $games = array_filter($games, static fn($game) => is_array($game)
            && strtotime($game['checkedAt'] ?? '') >= time() - 86400);
        $json = json_encode(['games' => $games, 'fetchedAt' => time(), 'checkedAt' => gmdate('Y-m-d\TH:i:s\Z')]);
        rewind($file);
        if (!ftruncate($file, 0) || fwrite($file, $json) !== strlen($json)) return false;
        return fflush($file);
    } finally { flock($file, LOCK_UN); fclose($file); }
}

function tickerResult(?string $start = null, ?string $end = null, string $club = 'HBC Apolloon Spurs', bool $navigation = false, array $knownSources = [], bool $reload = false): array {
    $today = new DateTimeImmutable('today', new DateTimeZone('Europe/Brussels'));
    // Start on the most recent Wednesday, including today when it is Wednesday.
    $wednesday = $today->modify('-' . (((int)$today->format('N') + 4) % 7) . ' days');
    $start = $start ?? $wednesday->format('Y-m-d');
    $end = $end ?? $wednesday->modify('+6 days')->format('Y-m-d');
    if (!is_string($start) || !is_string($end) || !($from = tickerDate($start)) || !($to = tickerDate($end))
        || $from > $to || (int)$from->diff($to)->format('%a') > 366) {
        throw new RuntimeException('Kies start en end als JJJJ-MM-DD, met een oplopende periode van maximaal een jaar.', 400);
    }
    @set_time_limit(150);
    $calendar = tickerCalendar($navigation, $knownSources, null, $club, $reload);
    $games = array_values(array_filter($calendar['games'], fn($g) => $g['date'] >= $start && $g['date'] <= $end && clubHasGame($g, $club)));
    $livePath = tickerClubDirectory($club) . '/live-scores-v1.json';
    $live = tickerReadCache($livePath);
    $knownCheckedAt = $calendar['checkedAt'];
    foreach ($games as &$game) {
        $known = $live['games'][$game['id']] ?? null;
        if (is_array($known) && ($known['date'] ?? '') === $game['date']
            && ($known['checkedAt'] ?? '') >= $calendar['checkedAt']
            && strtotime($known['checkedAt']) >= time() - 86400) {
            $game['score'] = $known['score'];
            $game['cancelled'] = $known['cancelled'];
            $knownCheckedAt = max($knownCheckedAt, $known['checkedAt']);
        }
    }
    unset($game);
    $urls = [];
    foreach ($games as $index => $game) {
        if (!$navigation && !$game['cancelled'] && $game['date'] === $today->format('Y-m-d')) {
            $urls[$index] = 'https://apiv3.clubee.com/scenes/' . $game['id'] . '?language=en';
        }
    }
    $failures = 0;
    $updates = [];
    foreach (tickerFetchPages($urls, true) as $index => $body) {
        $match = $body === null ? null : json_decode($body, true);
        if (!tickerUpdateGame($games[$index], is_array($match) ? $match : null)) {
            $failures++;
            $games[$index]['notUpdated'] = true;
        } else {
            $updates[$games[$index]['id']] = ['date' => $games[$index]['date'], 'score' => $games[$index]['score'],
                'cancelled' => $games[$index]['cancelled'], 'checkedAt' => gmdate('Y-m-d\TH:i:s\Z')];
        }
    }
    $warning = $calendar['warning'] ?? '';
    if ($updates && !tickerSaveLiveGames($livePath, $updates)) $warning .= ($warning ? ' ' : '') . 'De laatste live scores konden niet worden bewaard voor weeknavigatie.';
    if ($failures) $warning .= ($warning ? ' ' : '') . $failures . ' scorecontrole(s) mislukt; zie niet bijgewerkt.';
    return ['games' => $games, 'start' => $start, 'end' => $end,
        'calendarCheckedAt' => $calendar['checkedAt'], 'checkedAt' => $navigation ? $knownCheckedAt : gmdate('Y-m-d\TH:i:s\Z'),
        'warning' => $warning, 'stale' => isset($calendar['warning'])];
}
