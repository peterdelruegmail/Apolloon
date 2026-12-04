<?php
declare(strict_types=1);
require_once __DIR__ . '/../../programmas/handbal-live/club-ticker-data.php';

function verify(bool $condition, string $message): void {
    if (!$condition) throw new RuntimeException($message);
}

$directory = sys_get_temp_dir() . '/handbal-calendar-test-' . bin2hex(random_bytes(8));
$previous = getenv('HANDBAL_LIVE_CACHE_DIR');
putenv('HANDBAL_LIVE_CACHE_DIR=' . $directory);
$path = $directory . '/calendar-all-clubs-v2.json';
$stagePath = $directory . '/calendar-progress-v1.json';
$sources = [];
for ($i = 1; $i <= 9; $i++) $sources[] = 'https://www.clubee.com/handballbelgium/test-' . $i . 'v4';
$batches = [];
$fetch = static function (array $urls) use (&$batches): array {
    $batches[] = count($urls);
    verify(count($urls) <= 4, 'Each request must fetch at most four divisions');
    return array_map(static function (string $url): string {
        preg_match('/test-(\d+)v4/', $url, $match);
        $game = ['id' => $match[1], 'start_date' => '2026-11-24T18:00:00+00:00',
            'team1' => ['name' => 'HBC Apolloon Spurs U12 VHV R'], 'team2' => ['name' => 'Aalst U12 VHV R']];
        return '<script>self.__next_f.push(' . json_encode([1, '1:' . json_encode(['games' => [$game]]) . "\n"]) . ')</script>';
    }, $urls);
};
$neverFetch = static function (): array { throw new RuntimeException('Navigation must not fetch upstream data'); };
try {
    $first = tickerCalendar(false, $sources, $fetch);
    verify(!empty($first['loading']) && $batches === [], 'Cold start separates the menu from division requests');
    verify(!is_file($path), 'Partial calendars must never be published as complete');
    $second = tickerCalendar(false, [], $fetch);
    verify(!empty($second['loading']) && str_contains($second['warning'], '4/9'), 'First batch retains progress');
    verify(!is_file($path), 'Four of nine divisions is not a complete calendar');
    $third = tickerCalendar(false, [], $fetch);
    verify(!empty($third['loading']) && str_contains($third['warning'], '8/9'), 'Second batch resumes without restarting');
    $complete = tickerCalendar(false, [], $fetch);
    verify(empty($complete['loading']) && count($complete['games']) === 9, 'Final batch publishes all games');
    verify($batches === [4, 4, 1], 'Every division fetched exactly once');
    verify(!is_file($stagePath), 'Completed progress is removed');

    // Reproduce expiry beyond the former five-minute TTL: next/previous week must stay local.
    $complete['fetchedAt'] = time() - 1800;
    tickerWriteCalendar($path, $complete);
    $before = file_get_contents($path);
    $started = microtime(true);
    $navigated = tickerCalendar(true, [], $neverFetch);
    verify(count($navigated['games']) === 9, 'Expired soft cache still serves week navigation');
    verify(microtime(true) - $started < 1, 'Week navigation must not wait for upstream');
    verify(file_get_contents($path) === $before && !is_file($stagePath), 'Navigation does not rebuild or overwrite the calendar');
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

    $renewing = tickerCalendar(false, $sources, $fetch);
    verify(empty($renewing['loading']) && count($renewing['games']) === 9 && isset($renewing['warning']), 'Refresh keeps complete results available');
    verify(!empty($renewing['refreshing']) && $renewing['retryAfter'] === 1, 'Explicit refresh can finish its batches while periodic polling is off');
    tickerCalendar(false, [], $fetch);
    $failed = tickerCalendar(false, [], static fn() => [null, null, null, null]);
    verify(count($failed['games']) === 9 && isset($failed['warning']), 'Failed refresh retains the last complete calendar');
    verify(file_get_contents($path) === $before, 'Failure never corrupts the complete cache');
    verify(tickerReadCache($stagePath)['next'] === 4, 'Failed batches keep their retry position');

    unlink($path);
    $lock = fopen($directory . '/calendar.lock', 'c');
    flock($lock, LOCK_EX);
    $concurrent = tickerCalendar(false, [], $neverFetch);
    verify(!empty($concurrent['loading']), 'Concurrent cold requests return progress without blocking');
    flock($lock, LOCK_UN); fclose($lock);
    try {
        tickerCalendar(false, [], static fn() => ['<html>not a calendar</html>']);
        throw new RuntimeException('Unrecognised calendars must fail');
    } catch (RuntimeException $error) {
        verify($error->getCode() === 502, 'Cold incomplete calendar must return an explicit upstream error');
    }
    echo "Incremental calendar, fast week navigation, concurrency and outage regression checks passed.\n";
} finally {
    foreach ([$path, $stagePath, $directory . '/calendar.lock', $directory . '/clubs-v1.json', $directory . '/live-scores-v1.json'] as $file) {
        if (is_file($file)) unlink($file);
    }
    if (is_dir($directory)) rmdir($directory);
    putenv($previous === false ? 'HANDBAL_LIVE_CACHE_DIR' : 'HANDBAL_LIVE_CACHE_DIR=' . $previous);
}
