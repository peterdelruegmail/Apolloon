<?php
declare(strict_types=1);

// Fixed-size slots bound the number of files even for arbitrary valid match IDs.
const HANDBAL_SCORE_TTL = 15;
const HANDBAL_CALENDAR_TTL = 43200;
const HANDBAL_MENU_TTL = 43200;
const HANDBAL_RANKING_TTL = 300;
const HANDBAL_HTML_LIMIT = 8000000;
const HANDBAL_JSON_LIMIT = 2000000;
const HANDBAL_UPSTREAM_CONCURRENCY = 12;
const HANDBAL_UPSTREAM_PER_MINUTE = 240;
const HANDBAL_FAILURE_COOLDOWN = 5;

function handbalCacheConfig(string $scope): array {
    return match ($scope) {
        'menu' => [1, HANDBAL_MENU_TTL, 131072],
        'competition' => [128, HANDBAL_CALENDAR_TTL, 524288],
        'calendar-page' => [1024, HANDBAL_CALENDAR_TTL, 524288],
        'live-match', 'score-page' => [256, HANDBAL_SCORE_TTL, 131072],
        'ranking' => [64, HANDBAL_RANKING_TTL, 262144],
        default => throw new InvalidArgumentException('Onbekende cachegroep.'),
    };
}
function handbalCacheDirectory(): string {
    $configured = getenv('HANDBAL_LIVE_CACHE_DIR');
    $root = is_string($configured) && $configured !== '' ? rtrim($configured, '/\\')
        : sys_get_temp_dir() . '/handbal-live-' . substr(hash('sha256', __DIR__), 0, 16);
    $directory = $root . '/upstream-v1';
    if ((!is_dir($directory) && !@mkdir($directory, 0700, true) && !is_dir($directory)) || is_link($directory)) {
        throw new RuntimeException('De tijdelijke servercache is niet beschikbaar.', 503);
    }
    if (!is_writable($directory) || (fileperms($directory) & 0077) !== 0) {
        throw new RuntimeException('De tijdelijke servercache is niet veilig beschrijfbaar.', 503);
    }
    return $directory;
}
function handbalCacheFile(string $scope, string $key): array {
    [$slots, $ttl, $max] = handbalCacheConfig($scope);
    $hash = hash('sha256', $key);
    $slot = hexdec(substr($hash, 0, 6)) % $slots;
    return [handbalCacheDirectory() . '/' . $scope . '-' . $slot, $hash, $ttl, $max];
}
/** An entry is valid only for the exact key, bounded size and actual retrieval time. */
function handbalCacheRead(string $scope, string $key, ?int $maxAge = null, ?int $now = null): ?array {
    [$file, $hash, $ttl, $max] = handbalCacheFile($scope, $key);
    $packed = @file_get_contents($file . '.cache', false, null, 0, $max + 101);
    if (!is_string($packed) || strlen($packed) > $max + 100) return null;
    $parts = explode("\n", $packed, 3);
    if (count($parts) !== 3 || $parts[0] !== $hash || !ctype_digit($parts[1])) return null;
    $fetchedAt = (int)$parts[1];
    $age = ($now ?? time()) - $fetchedAt;
    if ($age < 0 || $age >= ($maxAge ?? $ttl)) return null;
    $body = @gzdecode($parts[2], HANDBAL_HTML_LIMIT);
    return is_string($body) ? ['body' => $body, 'fetchedAt' => $fetchedAt] : null;
}
/** Called only while holding the slot lock. Atomic rename preserves the previous good entry. */
function handbalCacheWrite(string $scope, string $key, string $body, int $fetchedAt): void {
    [$file, $hash, , $max] = handbalCacheFile($scope, $key);
    if (strlen($body) > HANDBAL_HTML_LIMIT) return;
    $compressed = gzencode($body, 3);
    if (!is_string($compressed) || strlen($compressed) > $max) return;
    $tmp = @tempnam(dirname($file), 'entry-');
    if ($tmp === false) return;
    try {
        $data = $hash . "\n" . $fetchedAt . "\n" . $compressed;
        if (@chmod($tmp, 0600) && @file_put_contents($tmp, $data) === strlen($data)) @rename($tmp, $file . '.cache');
    } finally { if (is_file($tmp)) @unlink($tmp); }
}
/** Brief backoff on failures; the last successful entry is never overwritten. */
function handbalCacheFailedRecently(string $scope, string $key): bool {
    [$file, $hash] = handbalCacheFile($scope, $key);
    $data = @file_get_contents($file . '.failure', false, null, 0, 100);
    if (!is_string($data)) return false;
    $parts = explode("\n", $data);
    if (count($parts) !== 2 || $parts[0] !== $hash || !ctype_digit($parts[1])) return false;
    $age = time() - (int)$parts[1];
    return $age >= 0 && $age < HANDBAL_FAILURE_COOLDOWN;
}
function handbalCacheMarkFailure(string $scope, string $key): void {
    [$file, $hash] = handbalCacheFile($scope, $key);
    @file_put_contents($file . '.failure', $hash . "\n" . time(), LOCK_EX);
}

/** A coalesced batch of cache misses. No stale score is ever returned as fresh. */
function handbalCacheBatch(string $scope, array $keys, callable $load, callable $valid): array {
    $results = []; $pending = []; $locks = []; $waiting = [];
    $groups = [];
    foreach ($keys as $index => $key) $groups[$key][] = $index;
    try {
        foreach ($groups as $key => $indices) {
            $key = (string)$key;
            $entry = handbalCacheRead($scope, $key);
            if ($entry !== null && $valid($key, $entry['body'])) {
                foreach ($indices as $index) $results[$index] = $entry;
                continue;
            }
            if (handbalCacheFailedRecently($scope, $key)) {
                foreach ($indices as $index) $results[$index] = null;
                continue;
            }
            [$slot] = handbalCacheFile($scope, $key);
            // Fixed slot locks, never wait on another lock while holding a different one.
            if (!isset($locks[$slot])) {
                $lock = @fopen($slot . '.lock', 'c');
                if (!$lock || !flock($lock, LOCK_EX | LOCK_NB)) {
                    if ($lock) fclose($lock);
                    $waiting[$key] = $indices;
                    continue;
                }
                $locks[$slot] = $lock;
            }
            $entry = handbalCacheRead($scope, $key);
            if ($entry !== null && $valid($key, $entry['body'])) {
                foreach ($indices as $index) $results[$index] = $entry;
                continue;
            }
            if (handbalCacheFailedRecently($scope, $key)) {
                foreach ($indices as $index) $results[$index] = null;
                continue;
            }
            $pending[$indices[0]] = $key;
        }
        if ($pending) {
            try { $loaded = $load($pending); }
            catch (RuntimeException $error) {
                foreach ($pending as $key) handbalCacheMarkFailure($scope, $key);
                throw $error;
            }
            foreach ($pending as $index => $key) {
                $body = $loaded[$index] ?? null;
                $entry = is_string($body) && strlen($body) <= HANDBAL_HTML_LIMIT && $valid($key, $body)
                    ? ['body' => $body, 'fetchedAt' => time()] : null;
                if ($entry !== null) handbalCacheWrite($scope, $key, $entry['body'], $entry['fetchedAt']);
                else handbalCacheMarkFailure($scope, $key);
                foreach ($groups[$key] as $i) $results[$i] = $entry;
            }
        }
    } finally {
        foreach ($locks as $lock) { flock($lock, LOCK_UN); fclose($lock); }
    }
    // Wait for simultaneous requests together, after releasing our own locks.
    // At most three seconds in total, never one timeout per match.
    $deadline = microtime(true) + 3;
    while ($waiting) {
        foreach ($waiting as $key => $indices) {
            $entry = handbalCacheRead($scope, (string)$key);
            if ($entry === null || !$valid((string)$key, $entry['body'])) continue;
            foreach ($indices as $index) $results[$index] = $entry;
            unset($waiting[$key]);
        }
        if (!$waiting || microtime(true) >= $deadline) break;
        usleep(100000);
    }
    // Preserve input order, including unsuccessful entries.
    $ordered = [];
    foreach ($keys as $index => $_) $ordered[$index] = $results[$index] ?? null;
    return $ordered;
}
function handbalCacheArray(string $scope, string $key, callable $load): array {
    $entry = handbalCacheBatch($scope, [$key], static function (array $pending) use ($load): array {
        return [0 => json_encode($load(), JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE | JSON_THROW_ON_ERROR)];
    }, static fn(string $key, string $body): bool => is_array(json_decode($body, true)))[0];
    if ($entry === null) throw new RuntimeException('De gegevens worden al opgehaald. Probeer straks opnieuw.', 503);
    return ['value' => json_decode($entry['body'], true), 'fetchedAt' => $entry['fetchedAt']];
}
/** Limit real upstream connections globally, not requests served from cache or by IP. */
function handbalUpstreamPermit(): mixed {
    $directory = handbalCacheDirectory();
    $slot = null;
    for ($i = 0; $i < HANDBAL_UPSTREAM_CONCURRENCY; $i++) {
        $candidate = @fopen($directory . '/connection-' . $i . '.lock', 'c');
        if ($candidate && flock($candidate, LOCK_EX | LOCK_NB)) { $slot = $candidate; break; }
        if ($candidate) fclose($candidate);
    }
    if ($slot === null) return null;
    $budget = @fopen($directory . '/budget.json', 'c+');
    $allowed = false;
    try {
        if ($budget && flock($budget, LOCK_EX)) {
            $data = json_decode((string)stream_get_contents($budget, 200), true);
            $window = intdiv(time(), 60);
            $count = is_array($data) && ($data['window'] ?? -1) === $window ? (int)($data['count'] ?? 0) : 0;
            if ($count < HANDBAL_UPSTREAM_PER_MINUTE) {
                $json = json_encode(['window' => $window, 'count' => $count + 1]);
                rewind($budget);
                $allowed = ftruncate($budget, 0) && fwrite($budget, $json) === strlen($json) && fflush($budget);
            }
            flock($budget, LOCK_UN);
        }
    } finally { if ($budget) fclose($budget); }
    if (!$allowed) { flock($slot, LOCK_UN); fclose($slot); return null; }
    return $slot;
}
