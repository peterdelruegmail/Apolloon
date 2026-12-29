<?php
declare(strict_types=1);
require_once __DIR__ . '/../../programmas/handbal-live/club-ticker-data.php';
require_once __DIR__ . '/../../programmas/handbal-live/ranking/clubee.php';

function checkCache(bool $result, string $message): void {
    if (!$result) throw new RuntimeException($message);
}
// A cached plan must not delay a score until the scheduled kickoff, including after midnight.
$today = new DateTimeImmutable('2026-12-30 01:00:00', new DateTimeZone('Europe/Brussels'));
$calendarTime = '2026-12-29T18:00:00Z';
checkCache(needsLiveScore(['date' => '2026-12-30', 'time' => '20:00'], $calendarTime, $today), 'Today checked before kickoff');
checkCache(needsLiveScore(['date' => '2026-12-29', 'time' => '22:30'], $calendarTime, $today), 'Yesterday since snapshot remains eligible across midnight');
checkCache(!needsLiveScore(['date' => '2026-12-28'], $calendarTime, $today), 'Older scores need not be constantly queried');
checkCache(!needsLiveScore(['date' => '2026-12-31'], $calendarTime, $today), 'Future days not queried');
checkCache(!needsLiveScore(['date' => '2026-12-30', 'cancelled' => true], $calendarTime, $today), 'Cancelled matches need not be queried');
$root = sys_get_temp_dir() . '/handbal-cache-test-' . bin2hex(random_bytes(8));
$previous = getenv('HANDBAL_LIVE_CACHE_DIR');
putenv('HANDBAL_LIVE_CACHE_DIR=' . $root);
function removeTestCache(string $path): void {
    if (!is_dir($path)) { if (is_file($path)) unlink($path); return; }
    foreach (new FilesystemIterator($path) as $entry) removeTestCache($entry->getPathname());
    rmdir($path);
}
try {
    checkCache(HANDBAL_SCORE_TTL === 15 && HANDBAL_MENU_TTL === 43200 && HANDBAL_CALENDAR_TTL === 43200, 'User-selected expiry times');
    $url = 'https://apiv3.clubee.com/scenes/123456?language=en';
    $body = json_encode(['id' => 123456, 'team1' => ['name' => 'A'], 'team2' => ['name' => 'B'], 'score1' => 0, 'score2' => 0]);
    $calls = 0;
    $load = static function (array $pending) use (&$calls, $url, $body): array {
        $calls++;
        checkCache(array_values($pending) === [$url], 'Only one request for duplicated match IDs');
        return array_map(static fn() => $body, $pending);
    };
    $one = clubeeMatchEntries(['score' => $url, 'ticker' => $url], $load);
    $another = clubeeMatchEntries([$url], $load);
    checkCache($calls === 1 && $one['score'] === $one['ticker'] && $another[0] === $one['score'], 'One source call shared across visitors and paths');
    checkCache(scoreValue(json_decode($one['score']['body'], true)) === '0 - 0', 'Zero score preserved');
    $partial = json_encode(['id' => 123456, 'team1' => [], 'team2' => [], 'score1' => 4]);
    checkCache(!clubeeMatchBodyValid($url, $partial), 'Incomplete score cannot become a fresh cached result');
    $upcoming = ['id'=>123456, 'team1'=>[], 'team2'=>[], 'score1'=>'', 'score2'=>''];
    checkCache(clubeeMatchBodyValid($url, json_encode($upcoming)), 'Empty not-yet-played scores are valid unknown scores');
    $pendingGame = ['id'=>'123456', 'score'=>null];
    checkCache(tickerUpdateGame($pendingGame, $upcoming) && $pendingGame['score'] === null, 'Unknown scheduled score does not become an outage or zero score');
    $games = [['id' => '/handballbelgium/games/123456', 'date' => '2026-12-30', 'time' => '20:00', 'score' => null]];
    $updated = refreshCompetitionScores($games, $calendarTime, $today, static function ($urls, $api, &$times) use ($body) {
        checkCache(count($urls) === 1 && $api, 'Score refresh does not wait for kickoff');
        $times = [0 => '2026-12-29T23:59:50Z']; return [0 => $body];
    });
    checkCache($games[0]['score'] === '0 - 0' && $updated['checkedAt'] === '2026-12-29T23:59:50Z', 'Competition/API overlay preserves actual cache timestamp and zero');
    if (function_exists('pcntl_fork')) {
        $concurrentUrl = 'https://apiv3.clubee.com/scenes/987654?language=en';
        $concurrentBody = json_encode(['id'=>987654,'team1'=>['name'=>'A'],'team2'=>['name'=>'B']]);
        $marker = $root . '/concurrent-probe';
        $pid = pcntl_fork();
        if ($pid === 0) {
            $entry = clubeeMatchEntries([$concurrentUrl], static function () use ($marker, $concurrentBody) {
                file_put_contents($marker, 'started'); usleep(650000); return [0 => $concurrentBody];
            });
            exit($entry[0] === null ? 1 : 0);
        }
        checkCache($pid > 0, 'Concurrent test subprocess created');
        $deadline = microtime(true) + 2;
        while (!is_file($marker) && microtime(true) < $deadline) usleep(10000);
        checkCache(is_file($marker), 'First worker is fetching with slot held');
        $entry = clubeeMatchEntries([$concurrentUrl], static function () { throw new RuntimeException('Second worker must not contact upstream'); });
        pcntl_waitpid($pid, $status);
        checkCache(pcntl_wexitstatus($status) === 0 && $entry[0]['body'] === $concurrentBody, 'Two simultaneous PHP workers share one upstream response');
    }
    handbalCacheWrite('live-match', $url, $body, time() - 15);
    checkCache(handbalCacheRead('live-match', $url) === null, 'A 15-second-old score is expired');
    clubeeMatchEntries([$url], $load);
    checkCache($calls === 2, 'Expired score is refreshed');
    handbalCacheWrite('live-match', $url, $body, time() - 15);
    $badCalls = 0;
    $badLoad = static function (array $pending) use (&$badCalls): array { $badCalls++; return [0 => '{"id":999}']; };
    $bad = clubeeMatchEntries([$url], $badLoad);
    $again = clubeeMatchEntries([$url], $badLoad);
    checkCache($bad[0] === null && $again[0] === null && $badCalls === 1, 'Invalid response is not cached; failures briefly coalesce');
    $old = handbalCacheRead('live-match', $url, 3600);
    checkCache($old['body'] === $body, 'Failed fetch did not overwrite the last successful data');
    $loadCount = 0;
    $menuLoader = static function () use (&$loadCount): array { $loadCount++; return [['source' => 'test']]; };
    $menu = handbalCacheArray('menu', 'competition-menu', $menuLoader);
    handbalCacheWrite('menu', 'competition-menu', json_encode($menu['value']), time() - 43190);
    $cached = handbalCacheArray('menu', 'competition-menu', $menuLoader);
    checkCache($loadCount === 1 && time() - $cached['fetchedAt'] >= 43190, 'Menu remains cached for twelve hours and retains source time');
    handbalCacheWrite('menu', 'competition-menu', json_encode($menu['value']), time() - 43200);
    handbalCacheArray('menu', 'competition-menu', $menuLoader);
    checkCache($loadCount === 2, 'Menu renews at twelve hours');
    handbalCacheWrite('menu', 'other-key', '[]', time());
    checkCache(handbalCacheRead('menu', 'competition-menu') === null, 'Fixed-slot collision must not leak another key’s response');
    $fresh = handbalCacheArray('ranking', 'test-season', static fn() => [['name' => 'group']]);
    checkCache($fresh['value'][0]['name'] === 'group', 'Ranking stores parsed groups');
    handbalCacheWrite('ranking', 'test-season', json_encode($fresh['value']), time() - 300);
    checkCache(handbalCacheRead('ranking', 'test-season') === null && handbalCacheRead('ranking', 'test-season', 86400) !== null, 'Ranking fresh time 5 min; stale fallback available');
    $slots = [];
    for ($i = 0; $i < HANDBAL_UPSTREAM_CONCURRENCY; $i++) {
        $permit = handbalUpstreamPermit();
        checkCache(is_resource($permit), 'Connection permit available within global limit');
        $slots[] = $permit;
    }
    checkCache(handbalUpstreamPermit() === null, 'No thirteenth simultaneous upstream connection');
    foreach ($slots as $permit) { flock($permit, LOCK_UN); fclose($permit); }
    file_put_contents(handbalCacheDirectory() . '/budget.json', json_encode(['window' => intdiv(time(), 60), 'count' => HANDBAL_UPSTREAM_PER_MINUTE]));
    checkCache(handbalUpstreamPermit() === null, 'Global request budget enforced on cache misses');
    checkCache(handbalCacheRead('ranking', 'test-season', 86400) !== null, 'Cached response is available despite budget');
    checkCache((fileperms(handbalCacheDirectory()) & 0077) === 0, 'Cache directory private');
    echo "Shared server-cache tests passed (expiry, coalescing, invalid data, timestamps, budget and private storage).\n";
} finally {
    removeTestCache($root);
    putenv($previous === false ? 'HANDBAL_LIVE_CACHE_DIR' : 'HANDBAL_LIVE_CACHE_DIR=' . $previous);
}
