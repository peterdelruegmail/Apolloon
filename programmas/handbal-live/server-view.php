<?php
declare(strict_types=1);
require_once __DIR__ . '/team-names.php';
require_once __DIR__ . '/clubs.php';
require_once __DIR__ . '/ranking-links.php';

/** All dynamic markup is escaped here before it is sent to the browser. */
function viewEscape(?string $value): string {
    return htmlspecialchars($value ?? '', ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}
function viewDate(string $value): ?DateTimeImmutable {
    if (!preg_match('/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/D', $value)) return null;
    $date = DateTimeImmutable::createFromFormat('!Y-m-d', $value, new DateTimeZone('Europe/Brussels'));
    return $date && $date->format('Y-m-d') === $value ? $date : null;
}
function viewDisplayDate(string $value): string {
    return substr($value, 8, 2) . '/' . substr($value, 5, 2) . '/' . substr($value, 0, 4);
}
function viewInputDate(string $value): string {
    if (preg_match('~^(\d{2})/(\d{2})/(\d{4})$~D', $value, $m)) return "$m[3]-$m[2]-$m[1]";
    return $value;
}
function viewOptions(array $competitions, string $source): string {
    $groups = [];
    foreach ($competitions as $competition) {
        $groups[$competition['group'] ?: 'Competities'][] = $competition;
    }
    $html = '<option value="club"' . ($source === 'club' ? ' selected' : '')
        . '>Alle matchen van onze club</option>';
    foreach ($groups as $group => $items) {
        $html .= '<optgroup label="' . viewEscape($group) . '">';
        foreach ($items as $item) {
            $selected = $source === $item['source'] || str_starts_with($source, $item['source'] . '/');
            $html .= '<option value="' . viewEscape($selected ? $source : $item['source']) . '"'
                . ($selected ? ' selected' : '') . '>' . viewEscape($item['name']) . '</option>';
        }
        $html .= '</optgroup>';
    }
    return $html;
}
function viewTeamImage(array $game, string $side, bool $ticker = false): string {
    $logo = $game[$side . 'Logo'] ?? '';
    $parts = is_string($logo) ? parse_url($logo) : false;
    if (!$parts || ($parts['scheme'] ?? '') !== 'https' || isset($parts['user']) || isset($parts['pass'])
        || !in_array($parts['host'] ?? '', ['www.clubee.com', 'clubee.com',
            'clubee-websites-prod.s3.eu-central-1.amazonaws.com', 'd28kyj1r8oju1l.cloudfront.net'], true)) return '';
    $src = ' src="' . viewEscape($logo) . '"';
    if ($ticker) return '<img class="ticker-logo" width="22" height="22" decoding="async"' . $src . ' alt="">';
    return '<img loading="lazy"' . $src . ' alt="'
        . viewEscape('Logo ' . displayTeamName($game[$side])) . '">';
}
function viewTeam(array $game, string $side): string {
    return '<div class="match-team">' . viewTeamImage($game, $side)
        . '<div>' . viewEscape(displayTeamName($game[$side])) . '</div></div>';
}
function viewTickerTeam(array $game, string $side): string {
    $name = '<span>' . viewEscape(displayTeamName($game[$side])) . '</span>';
    $image = viewTeamImage($game, $side, true);
    return '<span class="ticker-team">'
        . ($side === 'home' ? $name . $image : $image . $name) . '</span>';
}
function viewRankingLink(?string $url): string {
    $url = $url === null ? null : competitionRankingUrl($url);
    return $url === null ? '' : '<a target="_blank" rel="noopener" href="' . viewEscape($url) . '">Open Ranking</a>';
}
function viewMatches(array $games, bool $showRankings = false): string {
    $html = '';
    foreach ($games as $game) {
        $id = basename($game['id']);
        if (!preg_match('/^[1-9][0-9]{0,11}$/D', $id)) continue;
        $score = !empty($game['cancelled']) ? 'Afgelast' : ($game['score'] ?: '-');
        if (!empty($game['notUpdated'])) $score .= ' (niet bijgewerkt)';
        $html .= '<article class="match-card"><div class="match-date">'
            . viewEscape(viewDisplayDate($game['date']) . (!empty($game['time']) ? ' om ' . $game['time'] : ''))
            . '</div><div class="match-teams">' . viewTeam($game, 'home')
            . '<div class="match-score">' . viewEscape($score) . '</div>'
            . viewTeam($game, 'away') . '</div><div class="match-links">';
        $html .= '<a target="_blank" rel="noopener" href="wedstrijdblad.html?match=' . $id . '">Open wedstrijdblad</a>';
        $html .= '<a target="_blank" rel="noopener" href="score.html?match=' . $id . '">Live Score</a>';
        if ($showRankings) $html .= viewRankingLink($game['rankingUrl'] ?? null);
        $html .= '</div></article>';
    }
    return $html;
}
function viewTicker(array $games): string {
    if (!$games) return 'Geen wedstrijden van Apolloon Spurs in deze periode';
    $html = '';
    foreach ($games as $game) {
        $score = $game['cancelled'] ? 'Afgelast' : ($game['score'] ?: '-');
        if (!empty($game['notUpdated'])) $score .= ' (niet bijgewerkt)';
        $html .= '<span class="match"><time datetime="' . viewEscape($game['date']) . '">'
            . viewEscape(substr($game['date'], 8, 2) . '/' . substr($game['date'], 5, 2) . ' ' . ($game['time'] ?? ''))
            . '</time>' . viewTickerTeam($game, 'home') . '<strong class="score">'
            . viewEscape($score) . '</strong>' . viewTickerTeam($game, 'away') . '</span>';
    }
    return $html;
}

/** Calendar navigation uses Belgian dates, independent of the visitor's timezone. */
function viewPeriod(array $query, DateTimeImmutable $today): array {
    $monday = $today->setTime(0, 0)->modify('-' . ((int)$today->format('N') - 1) . ' days');
    $from = viewInputDate($query['from'] ?? $monday->format('Y-m-d'));
    $to = viewInputDate($query['to'] ?? $monday->modify('+6 days')->format('Y-m-d'));
    $action = $query['action'] ?? '';
    if ($action === 'current') {
        $from = $monday->format('Y-m-d');
        $to = $monday->modify('+6 days')->format('Y-m-d');
    }
    $first = viewDate($from);
    $last = viewDate($to);
    if (!$first || !$last || $first > $last || (int)$first->diff($last)->format('%a') > 366) {
        throw new RuntimeException('Kies geldige datums en een oplopende periode van maximaal een jaar.', 400);
    }
    if (in_array($action, ['prev', 'next'], true)) {
        $shift = $action === 'prev' ? '-7 days' : '+7 days';
        $from = $first->modify($shift)->format('Y-m-d');
        $to = $last->modify($shift)->format('Y-m-d');
    }
    return [$from, $to];
}
function viewSelectGames(array $games, string $from, string $to, bool $clubFirst, string $club = 'HBC Apolloon Spurs'): array {
    $games = array_values(array_filter($games, fn($game) => $game['date'] >= $from && $game['date'] <= $to));
    usort($games, fn($a, $b) => ($clubFirst && $club !== '' ? (int)clubHasGame($b, $club) - (int)clubHasGame($a, $club) : 0)
        ?: strcmp($a['date'], $b['date'])
        ?: strcmp(str_pad($a['time'] ?? '', 5, '0', STR_PAD_LEFT), str_pad($b['time'] ?? '', 5, '0', STR_PAD_LEFT)));
    return $games;
}
