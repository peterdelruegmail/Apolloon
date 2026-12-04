<?php
declare(strict_types=1);
// Keep PHP errors out of the transport, including fatal memory/time-limit errors.
ini_set('display_errors', '0');
$jsonBufferLevel = ob_get_level();
ob_start();
$jsonReserve = str_repeat(' ', 65536);
register_shutdown_function(static function () use (&$jsonReserve, $jsonBufferLevel): void {
    $error = error_get_last();
    if (!$error || !in_array($error['type'], [E_ERROR, E_PARSE, E_CORE_ERROR, E_COMPILE_ERROR], true)) return;
    $jsonReserve = '';
    while (ob_get_level() > $jsonBufferLevel) ob_end_clean();
    http_response_code(503);
    header('Content-Type: application/json; charset=utf-8');
    echo '{"error":"De server kon de aanvraag niet voltooien. Probeer opnieuw; de kalenderscan wordt in kleine stappen uitgevoerd."}';
});
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
require_once __DIR__ . '/club-ticker-data.php';
require_once __DIR__ . '/server-view.php';
if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'GET') respond(['error' => 'Deze actie wordt niet ondersteund.'], 405);
foreach ($_GET as $value) if (!is_string($value)) respond(['error' => 'Ongeldige invoer.'], 400);
@set_time_limit(150);
try {
    if (($_GET['view'] ?? '') === 'ticker') {
        $directory = tickerClubDirectory('HBC Apolloon Spurs');
        $calendar = tickerReadCache($directory . '/calendar-v3.json');
        $reload = $calendar && time() - $calendar['fetchedAt'] >= 86400 && !is_file($directory . '/progress-v3.json');
        $data = tickerResult($_GET['start'] ?? null, $_GET['end'] ?? null, reload: (bool)$reload);
        respond(['html' => !empty($data['loading']) ? viewEscape($data['warning']) : viewTicker($data['games']),
            'loading' => !empty($data['loading']), 'refreshing' => !empty($data['refreshing']), 'retryAfter' => $data['retryAfter'] ?? 30,
            'hasGames' => !empty($data['games']), 'warning' => $data['warning'],
            'checkedAt' => (new DateTimeImmutable($data['checkedAt']))->setTimezone(new DateTimeZone('Europe/Brussels'))->format('H:i:s')]);
    }
    require_once __DIR__ . '/competition-data.php';
    require_once __DIR__ . '/competition-menu.php';
    $today = new DateTimeImmutable('today', new DateTimeZone('Europe/Brussels'));
    [$from, $to] = viewPeriod($_GET, $today);
    $action = $_GET['action'] ?? '';
    $requestedSource = $_GET['source'] ?? 'club';
    $source = in_array($requestedSource, ['club', 'apolloon'], true) ? 'club' : competitionSource($requestedSource);
    $club = $_GET['club'] ?? ($requestedSource === 'apolloon' ? 'HBC Apolloon Spurs' : clubPreference());
    $clubs = clubDirectory();
    if ($club !== '' && !in_array($club, $clubs, true)) throw new RuntimeException('Kies een club uit de lijst.', 400);
    $options = null;
    $menu = [];
    $menuError = null;
    if ($action === 'init') {
        try {
            $menu = competitionMenu();
            $found = $source === 'club';
            foreach ($menu as $item) {
                if ($source === $item['source'] || str_starts_with($source, $item['source'] . '/')) $found = true;
            }
            if (!$found) {
                $source = $menu[0]['source'];
                foreach ($menu as $item) if ($item['name'] === 'DIVISION 1 (M)') $source = $item['source'];
            }
            $options = viewOptions($menu, $source);
        } catch (RuntimeException $error) {
            $menuError = $error;
            $options = viewOptions([], $source);
            if ($source !== 'club') {
                $options .= '<option selected value="' . viewEscape($source) . '">Competitie - rechtstreekse link</option>';
            }
        }
    }
    // Return the validated form first, so an upstream outage never disables the controls.
    $clubFirst = ($_GET['clubFirst'] ?? $_GET['apolloon'] ?? '1') !== '0';
    $state = ['source' => $source, 'club' => $club, 'from' => $from, 'to' => $to, 'clubFirst' => $clubFirst ? '1' : '0'];
    $base = ['from' => viewDisplayDate($from), 'to' => viewDisplayDate($to), 'options' => $options,
        'club' => $club, 'clubs' => $action === 'init' ? $clubs : null,
        'query' => http_build_query($state), 'period' => viewDisplayDate($from) . ' - ' . viewDisplayDate($to)];
    if ($source === 'club' && $club === '') {
        respond($base + ['html' => '', 'count' => 0, 'waitingForClub' => true,
            'status' => 'Kies je club om de wedstrijden op te halen.']);
    }
    try {
        $allClub = $source === 'club';
        $navigation = in_array($action, ['prev', 'next', 'current'], true);
        $directory = tickerClubDirectory($club);
        $reload = $action === 'apply' && ($_GET['previousClub'] ?? '') !== $club;
        if ($allClub && $action === 'init') {
            $cached = tickerReadCache($directory . '/calendar-v3.json');
            $reload = $cached && time() - $cached['fetchedAt'] >= 86400;
        }
        if ($allClub && $menuError !== null) {
            // Do not repeat a failed 20-second menu request within this response.
            $cached = tickerReadCache($directory . '/calendar-v3.json');
            if ($cached) { $navigation = true; $reload = false; }
            else {
                $stage = tickerReadCache($directory . '/progress-v3.json');
                if (!$stage || time() - $stage['fetchedAt'] >= 1800) throw $menuError;
            }
        }
        $data = $allClub ? tickerResult($from, $to, $club, $navigation, array_column($menu, 'source'), (bool)$reload) : competitionGames($source);
        if (!empty($data['loading'])) {
            respond($base + ['html' => '', 'count' => 0, 'loading' => true, 'retryAfter' => $data['retryAfter'], 'status' => $data['warning']], 202);
        }
        $games = viewSelectGames($data['games'], $from, $to, $clubFirst, $club);
        $now = new DateTimeImmutable('now', new DateTimeZone('Europe/Brussels'));
        $urls = [];
        // The club ticker has already refreshed today's scores.
        foreach ($allClub ? [] : $games as $index => $game) {
            $id = basename($game['id']);
            if ($game['date'] === $now->format('Y-m-d') && (empty($game['time']) || str_pad($game['time'], 5, '0', STR_PAD_LEFT) <= $now->format('H:i'))
                && preg_match('/^[1-9][0-9]{0,11}$/D', $id)) {
                $urls[$index] = 'https://apiv3.clubee.com/scenes/' . $id . '?language=en';
            }
        }
        $failures = 0;
        foreach (tickerFetchPages($urls, true) as $index => $body) {
            $match = $body === null ? null : json_decode($body, true);
            if (!is_array($match) || (string)($match['id'] ?? '') !== basename($games[$index]['id'])
                || !is_array($match['team1'] ?? null) || !is_array($match['team2'] ?? null)) {
                $failures++;
            } elseif (($score = scoreValue($match)) !== null) {
                $games[$index]['score'] = $score;
            }
        }
        $checkedAt = (new DateTimeImmutable($data['checkedAt']))->setTimezone(new DateTimeZone('Europe/Brussels'))->format('H:i:s');
        $status = (count($games) ? count($games) . ' wedstrijden' : 'Geen wedstrijden in deze periode') . ' · opgehaald om ' . $checkedAt;
        if (!empty($data['warning'])) $status .= ' ' . $data['warning'];
        elseif (!empty($data['stale'])) $status .= ' De laatste succesvolle wedstrijdlijst wordt getoond.';
        if ($failures) $status .= ' ' . $failures . ' live-scorecontrole(s) mislukt; de score uit de wedstrijdlijst blijft staan.';
        respond($base + ['html' => viewMatches($games), 'count' => count($games), 'status' => $status,
            'refreshing' => !empty($data['refreshing']), 'retryAfter' => $data['retryAfter'] ?? 30]);
    } catch (Throwable $error) {
        // Keep the last displayed results only when their filters still match.
        respond($base + ['error' => $error instanceof RuntimeException ? $error->getMessage() : 'De server kon de wedstrijden niet verwerken. Probeer opnieuw.'], in_array($error->getCode(), [400, 404, 502, 503], true) ? $error->getCode() : 502);
    }
} catch (Throwable $error) {
    respond(['error' => $error instanceof RuntimeException ? $error->getMessage() : 'De server kon de aanvraag niet verwerken. Probeer opnieuw.'], in_array($error->getCode(), [400, 404, 502, 503], true) ? $error->getCode() : 502);
}
