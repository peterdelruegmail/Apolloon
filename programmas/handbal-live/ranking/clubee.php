<?php
declare(strict_types=1);
require_once __DIR__ . '/../clubee.php';

/** Read a balanced JSON array without treating brackets inside strings as syntax. */
function rankingArrayEnd(string $text, int $start): ?int {
    $depth = 0;
    $quoted = false;
    $escaped = false;
    $length = strlen($text);
    for ($i = $start; $i < $length; $i++) {
        $c = $text[$i];
        if ($quoted) {
            if ($escaped) $escaped = false;
            elseif ($c === '\\') $escaped = true;
            elseif ($c === '"') $quoted = false;
        } elseif ($c === '"') $quoted = true;
        elseif ($c === '[') $depth++;
        elseif ($c === ']' && --$depth === 0) return $i + 1;
    }
    return null;
}

function rankingGroups(string $html): array {
    $chunks = [];
    $offset = 0;
    // Read complete transport arrays instead of a recursive/backtracking regex:
    // real Clubee pages contain payload strings larger than PCRE's stack limit.
    while (($marker = strpos($html, 'self.__next_f.push(', $offset)) !== false) {
        $start = strpos($html, '[', $marker);
        if ($start === false) break;
        $end = rankingArrayEnd($html, $start);
        if ($end === null) break;
        $offset = $end;
        $transport = json_decode(substr($html, $start, $end - $start), true);
        if (is_array($transport) && ($transport[0] ?? null) === 1 && is_string($transport[1] ?? null)) {
            $chunks[] = $transport[1];
        }
    }
    if (!$chunks) throw new RuntimeException('Geen herkenbare Clubee-paginagegevens gevonden.');

    $groups = [];
    $seen = [];
    // RSC payloads can continue across adjacent transport chunks.
    $text = implode('', $chunks);
    preg_match_all('/"standingsStats"\s*:\s*\[/', $text, $positions, PREG_OFFSET_CAPTURE);
    foreach ($positions[0] as [$marker, $offset]) {
        $start = $offset + strlen($marker) - 1;
        $end = rankingArrayEnd($text, $start);
        if ($end === null) continue;
        $blocks = json_decode(substr($text, $start, $end - $start), true);
        if (!is_array($blocks)) continue;
        foreach ($blocks as $block) {
            if (!is_array($block)) continue;
            $key = json_encode($block);
            if (isset($seen[$key])) continue;
            $seen[$key] = true;
            $name = 'Groep ' . (count($groups) + 1);
            foreach (['name', 'title', 'label', 'phase', 'phaseName', 'groupName', 'poule'] as $field) {
                if (isset($block[$field]) && is_string($block[$field]) && trim($block[$field]) !== '') {
                    $name = trim($block[$field]);
                    break;
                }
            }
            $rows = [];
            foreach (($block['rows'] ?? []) as $row) {
                if (!is_array($row)) continue;
                $team = is_array($row['group'] ?? null) ? $row['group'] : [];
                $entry = [
                    'position' => count($rows) + 1,
                    'team' => $team['full_name'] ?? $team['name'] ?? '',
                    'team_id' => $team['id'] ?? null,
                    'logo' => $team['pic'] ?? null,
                ];
                foreach (['mp', 'w', 'd', 'l', 'gs', 'ga', 'gd', 'pts'] as $i => $stat) {
                    $entry[$stat] = $row['stat' . ($i + 1)] ?? null;
                }
                $rows[] = $entry;
            }
            $groups[] = ['name' => $name, 'standings' => $rows];
        }
    }
    if (!$groups) throw new RuntimeException('Geen klassement gevonden. Controleer competitie en seizoen.');
    return $groups;
}

function rankingFetch(string $url): string {
    $body = clubeeFetchBatch([$url], false, $statuses, 'Mozilla/5.0 (compatible; ApolloonRanking/1.0)')[0];
    if ($body === null) throw new RuntimeException('Clubee is momenteel niet bereikbaar. Probeer opnieuw.', ($statuses[0] ?? 0) === 503 ? 503 : 502);
    return $body;
}
function rankingCached(string $source): array {
    try {
        $entry = handbalCacheArray('ranking', $source, static fn(): array => rankingGroups(rankingFetch($source)));
        return ['groups' => $entry['value'], 'checked_at' => gmdate('Y-m-d\TH:i:s\Z', $entry['fetchedAt'])];
    } catch (RuntimeException $error) {
        $fallback = handbalCacheRead('ranking', $source, 86400);
        if (!$fallback || !is_array($groups = json_decode($fallback['body'], true)) || !$groups) throw $error;
        return ['groups' => $groups, 'checked_at' => gmdate('Y-m-d\TH:i:s\Z', $fallback['fetchedAt']),
            'warning' => 'Clubee is niet bereikbaar; de laatst beschikbare rangschikking wordt getoond.'];
    }
}
