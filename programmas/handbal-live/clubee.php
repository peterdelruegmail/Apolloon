<?php
declare(strict_types=1);
require_once __DIR__ . '/server-cache.php';
function respond(array $body, int $status = 200): void {
    http_response_code($status);
    echo json_encode($body, JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE);
    exit;
}
function textValue(string $html): string {
    return trim(html_entity_decode(strip_tags($html), ENT_QUOTES | ENT_HTML5, 'UTF-8'));
}
function clubeeFetchError(string $message, int $status, bool $throwOnError): void {
    if ($throwOnError) throw new RuntimeException($message, $status);
    respond(['error' => $message], $status);
}
/** Common transport: six in-flight per request, bounded globally and by body size. */
function clubeeFetchBatch(array $urls, bool $api = false, ?array &$statuses = null, ?string $userAgent = null): array {
    $statuses = []; $results = [];
    if (!$urls) return [];
    if (!function_exists('curl_multi_init')) throw new RuntimeException('De hosting mist de PHP cURL-uitbreiding.', 503);
    foreach (array_chunk($urls, 6, true) as $batch) {
        $multi = curl_multi_init(); $handles = []; $permits = []; $bodies = [];
        try {
            foreach ($batch as $key => $url) {
                $results[$key] = null;
                $parts = parse_url($url);
                if (!$parts || ($parts['scheme'] ?? '') !== 'https'
                    || !in_array($parts['host'] ?? '', ['www.clubee.com', 'clubee.com', 'apiv3.clubee.com'], true)
                    || isset($parts['user']) || isset($parts['pass']) || isset($parts['port'])) {
                    $statuses[$key] = 400; continue;
                }
                $permit = handbalUpstreamPermit();
                if ($permit === null) { $statuses[$key] = 503; continue; }
                $permits[$key] = $permit;
                $handle = curl_init($url);
                if ($handle === false) { $statuses[$key] = 502; continue; }
                $handles[$key] = $handle; $bodies[$key] = '';
                $limit = $api ? HANDBAL_JSON_LIMIT : HANDBAL_HTML_LIMIT;
                $options = [CURLOPT_FOLLOWLOCATION => false, CURLOPT_CONNECTTIMEOUT => 5,
                    CURLOPT_TIMEOUT => $api ? 10 : 20, CURLOPT_SSL_VERIFYPEER => true, CURLOPT_SSL_VERIFYHOST => 2,
                    CURLOPT_HTTPHEADER => $api ? ['Accept: application/json', 'X-Website: handballbelgium', 'Cache-Control: no-cache']
                        : ['Accept: text/html', 'Cache-Control: no-cache'],
                    CURLOPT_WRITEFUNCTION => static function ($handle, string $chunk) use (&$bodies, $key, $limit): int {
                        if (strlen($bodies[$key]) + strlen($chunk) > $limit) return 0;
                        $bodies[$key] .= $chunk;
                        return strlen($chunk);
                    }];
                if ($userAgent !== null) $options[CURLOPT_USERAGENT] = $userAgent;
                if (!curl_setopt_array($handle, $options) || curl_multi_add_handle($multi, $handle) !== CURLM_OK) {
                    curl_close($handle); unset($handles[$key]); $statuses[$key] = 502;
                }
            }
            if ($handles) do {
                $code = curl_multi_exec($multi, $running);
                if ($code !== CURLM_OK) throw new RuntimeException('Clubee ophalen is mislukt.', 502);
                if ($running && curl_multi_select($multi, 0.2) === -1) usleep(10000);
            } while ($running);
            $completed = [];
            while (($info = curl_multi_info_read($multi)) !== false) {
                if ($info['msg'] === CURLMSG_DONE) $completed[spl_object_id($info['handle'])] = $info['result'];
            }
            foreach ($handles as $key => $handle) {
                $status = (int)curl_getinfo($handle, CURLINFO_HTTP_CODE);
                $statuses[$key] = $status;
                if (($completed[spl_object_id($handle)] ?? -1) === CURLE_OK && curl_errno($handle) === 0 && $status === 200) $results[$key] = $bodies[$key];
            }
        } finally {
            foreach ($handles as $handle) { curl_multi_remove_handle($multi, $handle); curl_close($handle); }
            curl_multi_close($multi);
            foreach ($permits as $permit) { flock($permit, LOCK_UN); fclose($permit); }
        }
    }
    return $results;
}
function fetchClubee(string $source, bool $throwOnError = false): string {
    try {
        $body = clubeeFetchBatch([$source], false, $statuses)[0];
        if ($body !== null) return $body;
        $status = $statuses[0] ?? 0;
        throw new RuntimeException($status === 503 ? 'Clubee wordt intensief geraadpleegd; probeer straks opnieuw.' :
            'Clubee kon niet worden opgehaald' . ($status && $status !== 200 ? ' (HTTP ' . $status . ')' : '') . '.', $status === 503 ? 503 : 502);
    } catch (RuntimeException $error) { clubeeFetchError($error->getMessage(), $error->getCode() ?: 502, $throwOnError); }
}
function clubeeMatchBodyValid(string $url, string $body): bool {
    if (strlen($body) > HANDBAL_JSON_LIMIT || !preg_match('~^https://apiv3\.clubee\.com/scenes/([1-9][0-9]{0,11})\?language=en$~D', $url, $m)) return false;
    $game = json_decode($body, true);
    return is_array($game) && (string)($game['id'] ?? '') === $m[1]
        && is_array($game['team1'] ?? null) && is_array($game['team2'] ?? null)
        && (scoreValue($game) !== null || !empty($game['cancelled'])
            || (in_array($game['score1'] ?? null, [null, ''], true) && in_array($game['score2'] ?? null, [null, ''], true)));
}
/** Same 15-second cache for individual score pages, ticker and all club views. */
function clubeeMatchEntries(array $urls, ?callable $loader = null): array {
    return handbalCacheBatch('live-match', $urls, $loader ?? static fn(array $pending): array => clubeeFetchBatch($pending, true), 'clubeeMatchBodyValid');
}
function fetchClubeeMatch(string $id, ?string &$checkedAt = null): ?array {
    if (!preg_match('/^[1-9][0-9]{0,11}$/D', $id)) return null;
    try {
        $entry = clubeeMatchEntries(['https://apiv3.clubee.com/scenes/' . $id . '?language=en'])[0];
        if ($entry === null) return null;
        $checkedAt = gmdate('Y-m-d\TH:i:s\Z', $entry['fetchedAt']);
        return json_decode($entry['body'], true);
    } catch (RuntimeException $error) { return null; }
}
function scoreValue(array $game): ?string {
    // Een nul is een geldige score; afwezige of lege scores zijn onbekend.
    $a = $game['score1'] ?? null;
    $b = $game['score2'] ?? null;
    $valid = static fn($value): bool => is_int($value) && $value >= 0
        || is_string($value) && preg_match('/^[0-9]+$/D', $value) === 1;
    if (!$valid($a) || !$valid($b)) return null;
    return (string)$a . ' - ' . (string)$b;
}

/** Find a complete transport array, including brackets and escapes inside strings. */
function clubeeArrayEnd(string $text, int $start): ?int {
    $depth = 0;
    $quoted = false;
    $escaped = false;
    for ($i = $start, $length = strlen($text); $i < $length; $i++) {
        $char = $text[$i];
        if ($quoted) {
            if ($escaped) $escaped = false;
            elseif ($char === '\\') $escaped = true;
            elseif ($char === '"') $quoted = false;
        } elseif ($char === '"') $quoted = true;
        elseif ($char === '[') $depth++;
        elseif ($char === ']' && --$depth === 0) return $i + 1;
    }
    return null;
}
/** RSC records can span multiple Next.js transport chunks. */
function clubeePageValues(string $html): iterable {
    $chunks = [];
    $offset = 0;
    while (($marker = strpos($html, 'self.__next_f.push(', $offset)) !== false) {
        $start = strpos($html, '[', $marker);
        if ($start === false) break;
        $end = clubeeArrayEnd($html, $start);
        if ($end === null) break;
        $offset = $end;
        $payload = json_decode(substr($html, $start, $end - $start), true);
        if (is_array($payload) && ($payload[0] ?? null) === 1 && is_string($payload[1] ?? null)) {
            $chunks[] = $payload[1];
        }
    }
    foreach (explode("\n", implode('', $chunks)) as $line) {
        $position = strpos($line, ':');
        if ($position === false) continue;
        $value = json_decode(substr($line, $position + 1), true);
        if (is_array($value)) yield $value;
    }
}
/** Limit diagnostic text without requiring the mbstring extension. */
function clubeeExcerpt(string $text, int $length): string {
    return preg_match('/^.{0,' . $length . '}/us', $text, $match) === 1 ? $match[0] : '';
}
