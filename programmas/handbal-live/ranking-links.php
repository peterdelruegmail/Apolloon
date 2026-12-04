<?php
declare(strict_types=1);

/** Only public Handball Belgium ranking routes are accepted. */
function competitionRankingUrl(string $value): ?string {
    if (!preg_match('~^(?:https://(?:www\.)?clubee\.com)?/handballbelgium/standings-371073v4/leagues/([1-9][0-9]*)/seasons/([1-9][0-9]*)/?$~D', $value, $match)) return null;
    return 'https://www.clubee.com/handballbelgium/standings-371073v4/leagues/' . $match[1] . '/seasons/' . $match[2];
}

/** Use Clubee's own navigation so the default season is never hardcoded. */
function competitionRankingFromHtml(string $html): ?string {
    preg_match_all('~<a\b[^>]*\bhref="([^"]+)"~i', $html, $links);
    foreach ($links[1] as $href) {
        $url = competitionRankingUrl(html_entity_decode($href, ENT_QUOTES | ENT_HTML5, 'UTF-8'));
        if ($url !== null) return $url;
    }
    return null;
}
