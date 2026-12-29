<?php
declare(strict_types=1);
require_once __DIR__ . '/../../programmas/handbal-live/club-ticker-data.php';

function verify(bool $condition, string $message): void {
    if (!$condition) throw new RuntimeException($message);
}

$root = sys_get_temp_dir() . '/handbal-calendar-test-' . bin2hex(random_bytes(8));
$previous = getenv('HANDBAL_LIVE_CACHE_DIR');
putenv('HANDBAL_LIVE_CACHE_DIR=' . $root);
$directory = tickerClubDirectory('HBC Apolloon Spurs');
$otherDirectory = tickerClubDirectory('HC Overpelt');
$emptyDirectory = tickerClubDirectory('Flémalle');
$path = $directory . '/calendar-v3.json';
$stagePath = $directory . '/progress-v3.json';
$sources = [];
for ($i = 1; $i <= 9; $i++) $sources[] = 'https://www.clubee.com/handballbelgium/test-' . $i . 'v4';
$batches = [];
$fetch = static function (array $urls) use (&$batches): array {
    $batches[] = count($urls);
    verify(count($urls) <= 6, 'Only six source pages may be retained together');
    return array_map(static function (string $url): string {
        preg_match('/test-(\d+)v4/', $url, $match);
        $game = ['id' => $match[1], 'start_date' => '2026-11-24T18:00:00+00:00',
            'team1' => ['name' => 'HBC Apolloon Spurs U12 VHV R'], 'team2' => ['name' => 'Aalst U12 VHV R']];
        $other = array_replace($game, ['id' => (string)(100 + (int)$match[1]),
            'team1' => ['name' => 'HC Overpelt U14 VHV R'], 'team2' => ['name' => 'HHV Meeuwen U14 VHV R']]);
        return '<a href="/handballbelgium/standings-371073v4/leagues/18702/seasons/220">Ranking</a><script>self.__next_f.push(' . json_encode([1, '1:' . json_encode(['games' => [$game, $other]]) . "\n"]) . ')</script>';
    }, $urls);
};
$neverFetch = static function (): array { throw new RuntimeException('Navigation must not fetch upstream data'); };
try {
    $complete = tickerCalendar(false, $sources, $fetch);
    verify(count($complete['games']) === 9, 'One call must return the complete club season');
    verify(!array_key_exists('loading', $complete) && !array_key_exists('retryAfter', $complete), 'No progress state or follow-up request');
    verify($complete['games'][0]['rankingUrl'] === 'https://www.clubee.com/handballbelgium/standings-371073v4/leagues/18702/seasons/220', 'Ranking survives the club cache');
    verify($batches === [6, 3], 'All sources are fetched exactly once within the same request');
    verify(!is_file($stagePath), 'No progress file is created');
    verify(!str_contains(file_get_contents($path), 'HC Overpelt'), 'Club cache must not contain unrelated matches');

    $other = tickerCalendar(false, array_slice($sources, 0, 1), $fetch, 'HC Overpelt', true);
    verify(count($other['games']) === 1 && $other['games'][0]['homeClub'] === 'HC Overpelt', 'A club change loads the other club completely in one call');
    verify(!str_contains(file_get_contents($otherDirectory . '/calendar-v3.json'), 'Apolloon'), 'Separate per-club storage');
    $empty = tickerCalendar(false, array_slice($sources, 0, 1), $fetch, 'Flémalle');
    verify($empty['games'] === [], 'A recognised season with no matches for the chosen club is valid');

    $complete['fetchedAt'] = time() - 172800;
    tickerWriteCalendar($path, $complete);
    $before = file_get_contents($path);
    $started = microtime(true);
    $navigated = tickerCalendar(true, [], $neverFetch);
    verify(count($navigated['games']) === 9, 'Old cache still serves week navigation');
    verify(microtime(true) - $started < 1, 'Week navigation must not wait for upstream');
    verify(file_get_contents($path) === $before && !is_file($stagePath), 'Navigation does not rebuild or overwrite the calendar');
    // Leftover files from an older deployment cannot trigger another scan or expose partial data.
    tickerWriteCalendar($stagePath, ['games' => [], 'fetchedAt' => time(), 'checkedAt' => gmdate('c')]);
    $polled = tickerCalendar(false, $sources, $neverFetch);
    verify(count($polled['games']) === 9 && isset($polled['warning']), 'Expired calendar refresh failure uses the last complete calendar with a warning and ignores legacy progress files');
    $result = tickerResult('2026-11-23', '2026-11-29', 'HBC Apolloon Spurs', true);
    verify(count($result['games']) === 9, 'Week navigation filters cached club games');
    verify($result['checkedAt'] === $complete['checkedAt'], 'Cached calendar time is reported honestly');
    $livePath = $directory . '/live-scores-v1.json';
    $checkedAt = gmdate('Y-m-d\TH:i:s\Z');
    verify(tickerSaveLiveGames($livePath, ['1' => ['date' => '2026-11-24', 'score' => '25 - 21', 'cancelled' => false, 'checkedAt' => $checkedAt]]), 'Save latest known scores');
    verify(tickerSaveLiveGames($livePath, ['2' => ['date' => '2026-11-24', 'score' => null, 'cancelled' => true, 'checkedAt' => $checkedAt]]), 'Merge updates from another club request');
    $result = tickerResult('2026-11-23', '2026-11-29', 'HBC Apolloon Spurs', true);
    $byId = array_column($result['games'], null, 'id');
    verify($byId[1]['score'] === '25 - 21' && $byId[2]['cancelled'], 'Week navigation keeps recent live scores and cancellations without network requests');

    $fetchCalls = 0;
    $failLate = static function (array $urls) use ($fetch, &$fetchCalls, $path, $before): array {
        verify(file_get_contents($path) === $before, 'No partially scanned calendar may overwrite complete results');
        return ++$fetchCalls === 2 ? array_fill(0, count($urls), null) : $fetch($urls);
    };
    $failed = tickerCalendar(false, $sources, $failLate, 'HBC Apolloon Spurs', true);
    verify($fetchCalls === 2 && count($failed['games']) === 9 && isset($failed['warning']), 'Failure after six sources keeps the last complete calendar');
    verify(file_get_contents($path) === $before, 'Failure never corrupts the complete cache');
    $legacy = $complete; unset($legacy['rankingLinks']);
    tickerWriteCalendar($path, $legacy);
    $batches = [];
    $migrated = tickerCalendar(true, $sources, $fetch);
    verify(!empty($migrated['rankingLinks']) && $batches === [6, 3], 'Legacy calendars are upgraded once, including week navigation');
    $batches = [];
    $renewed = tickerCalendar(false, $sources, $fetch, 'HBC Apolloon Spurs', true);
    verify(count($renewed['games']) === 9 && $batches === [], 'Manual reload or club selection cannot bypass a fresh 12-hour calendar');
    $expired = $renewed; $expired['fetchedAt'] = time() - HANDBAL_CALENDAR_TTL;
    tickerWriteCalendar($path, $expired);
    $batches = [];
    $renewed = tickerCalendar(false, $sources, $fetch, 'HBC Apolloon Spurs');
    verify($batches === [6, 3] && $renewed['fetchedAt'] > $expired['fetchedAt'], 'Periodic refresh renews the calendar after twelve hours');

    unlink($path);
    $lock = fopen($directory . '/calendar.lock', 'c');
    flock($lock, LOCK_EX);
    try {
        tickerCalendar(false, $sources, $neverFetch);
        throw new RuntimeException('A concurrent cold request must not publish incomplete results');
    } catch (RuntimeException $error) {
        verify($error->getCode() === 503, 'A concurrent cold request returns an explicit error, never a progress response');
    } finally { flock($lock, LOCK_UN); fclose($lock); }
    try {
        tickerCalendar(false, $sources, static fn() => ['<html>not a calendar</html>']);
        throw new RuntimeException('Unrecognised calendars must fail');
    } catch (RuntimeException $error) {
        verify($error->getCode() === 502 && !is_file($path), 'Cold incomplete calendar must return an explicit upstream error without a partial cache');
    }
    echo "Single-request loading, per-club cache, fast weeks and outage checks passed.\n";
} finally {
    foreach ([$directory, $otherDirectory, $emptyDirectory] as $folder) {
        foreach (['calendar-v3.json', 'progress-v3.json', 'calendar.lock', 'live-scores-v1.json'] as $name) {
            if (is_file($folder . '/' . $name)) unlink($folder . '/' . $name);
        }
        if (is_dir($folder)) rmdir($folder);
    }
    if (is_file($root . '/clubs-v1.json')) unlink($root . '/clubs-v1.json');
    if (is_dir($root)) rmdir($root);
    putenv($previous === false ? 'HANDBAL_LIVE_CACHE_DIR' : 'HANDBAL_LIVE_CACHE_DIR=' . $previous);
}
