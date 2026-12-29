<?php
declare(strict_types=1);
require __DIR__ . '/../../programmas/handbal-live/competition-data.php';
require __DIR__ . '/../../programmas/handbal-live/competition-menu.php';
require __DIR__ . '/../../programmas/handbal-live/server-view.php';
require __DIR__ . '/../../programmas/handbal-live/club-ticker-data.php';
function check(bool $condition, string $message): void {
    if (!$condition) throw new RuntimeException($message);
}
function badRequest(callable $call): void {
    try { $call(); } catch (RuntimeException $error) {
        check($error->getCode() === 400, 'Expected HTTP 400');
        return;
    }
    throw new RuntimeException('Invalid input accepted');
}
$today = new DateTimeImmutable('2026-11-24', new DateTimeZone('Europe/Brussels'));
check(viewPeriod([], $today) === ['2026-11-23', '2026-11-29'], 'Belgian current week');
check(viewPeriod(['from' => '28/12/2026', 'to' => '03/01/2027', 'action' => 'next'], $today)
    === ['2027-01-04', '2027-01-10'], 'Next week across year boundary');
check(viewPeriod(['from' => '2026-03-30', 'to' => '2026-04-05', 'action' => 'prev'], $today)
    === ['2026-03-23', '2026-03-29'], 'Previous week across daylight saving');
check(viewPeriod(['from' => 'bad', 'to' => 'bad', 'action' => 'current'], $today)
    === ['2026-11-23', '2026-11-29'], 'Current week repairs invalid date fields');
badRequest(fn() => viewPeriod(['from' => '31/02/2026'], $today));
badRequest(fn() => viewPeriod(['from' => '2026-11-25', 'to' => '2026-11-24'], $today));
badRequest(fn() => viewPeriod(['from' => '2020-01-01', 'to' => '2026-01-01'], $today));
foreach (['http://clubee.com/handballbelgium/testv4', 'https://evil.example/handballbelgium/testv4',
    'https://clubee.com:443/handballbelgium/testv4', 'https://user@clubee.com/handballbelgium/testv4',
    'https://clubee.com/handballbelgium/../testv4'] as $url) {
    badRequest(fn() => competitionSource($url));
}
check(competitionSource('https://www.clubee.com/handballbelgium/testv4?ignored=1#fragment')
    === 'https://www.clubee.com/handballbelgium/testv4', 'Canonical source');
check(competitionSource('https://clubee.com/handballbelgium/testv4/?x=1') === 'https://www.clubee.com/handballbelgium/testv4', 'Host and slash variants share one cache key');

$fixture = '<ul><li class="x_row"><a href="/handballbelgium/games/123"></a>'
    . '<div class="x_date">24/11/2026</div><div class="x_time">9:30</div>'
    . '<div class="x_score">0 : 0</div><div class="x_home"><span class="x_name">Apolloon &amp; Spurs</span>'
    . '<img src="https://www.clubee.com/logo.png"></div>'
    . '<div class="x_away"><span class="x_name">Other team</span></div></li></ul>';
$parsed = competitionParseGames($fixture);
check(count($parsed) === 1, 'One parsed match, duplicate overlay link ignored');
check($parsed[0]['home'] === 'Apolloon & Spurs' && $parsed[0]['score'] === '0 - 0', 'Decoded team and zero score');
check($parsed[0]['date'] === '2026-11-24' && $parsed[0]['time'] === '9:30', 'Match date/time retained');
$upcomingFixture = str_replace('<div class="x_time">9:30</div>', '', $fixture);
$upcomingFixture = str_replace('<div class="x_score">0 : 0</div>',
    '<div class="x_mid"><span class="x_kickoff">20:15</span></div>', $upcomingFixture);
$upcomingParsed = competitionParseGames($upcomingFixture);
check($upcomingParsed[0]['time'] === '20:15' && $upcomingParsed[0]['score'] === null,
    'Upcoming kickoff retained without treating it as a score');
check(str_contains(viewMatches($upcomingParsed), '24/11/2026 om 20:15'), 'Upcoming kickoff displayed after date');
check(str_contains(viewMatches($parsed), '24/11/2026 om 9:30'), 'Played match time displayed after date');
check(competitionParseGames(str_replace('20:15', 'Onbekend', $upcomingFixture))[0]['time'] === null,
    'Unknown kickoff does not become an invented time');
check(competitionParseGames(str_replace('24/11/2026', '31/02/2026', $fixture)) === [], 'Invalid upstream date skipped');
check(competitionParseGames('<p>Service unavailable</p>') === [], 'Unknown HTML does not become a match');
$cdnLogo = 'https://d28kyj1r8oju1l.cloudfront.net/logo.png';
check(logoUrl($cdnLogo) === $cdnLogo, 'Clubee CDN logo accepted consistently with score pages');
check(logoUrl('https://evil.example/logo.png') === null, 'Unapproved logo host rejected');
$menu = [];
findCompetitionMenu(['name' => 'COMPETITION', 'children' => [['name' => 'Men', 'children' =>
    [['name' => 'Division 1', 'url' => 'testv4', 'page' => ['type' => 'results']]]]]], $menu);
check(count($menu) === 1 && array_values($menu)[0]['group'] === 'Men', 'Menu parsed without global state');

$base = ['id' => '/handballbelgium/games/123', 'home' => 'Other', 'away' => 'Team', 'date' => '2026-11-24',
    'time' => '12:00', 'score' => '0 - 0', 'cancelled' => false];
$games = [$base, array_replace($base, ['id' => '124', 'home' => 'HBC Apolloon Spurs D1 M (Senior M)', 'date' => '2026-11-25']),
    array_replace($base, ['id' => '125', 'date' => '2026-11-30'])];
check(array_column(viewSelectGames($games, '2026-11-24', '2026-11-25', true), 'id')
    === ['124', '/handballbelgium/games/123'], 'Inclusive filtering and Apolloon first');
check(viewSelectGames($games, '2026-11-24', '2026-11-25', false)[0]['id'] === '/handballbelgium/games/123',
    'Chronological sort when Apolloon first is off');
$sameDay = [array_replace($base, ['id' => '301', 'time' => '12:00']),
    array_replace($base, ['id' => '302', 'time' => '9:30']),
    array_replace($base, ['id' => '303', 'time' => '09:45'])];
check(array_column(viewSelectGames($sameDay, '2026-11-24', '2026-11-24', false), 'id')
    === ['302', '303', '301'], 'Morning matches sort before afternoon with padded or unpadded hours');

$unsafe = array_replace($base, ['home' => '<script>alert(1)</script>', 'away' => '" onmouseover="evil',
    'homeLogo' => 'javascript:alert(1)', 'awayLogo' => 'https://evil.example/pixel.png']);
$html = viewMatches([$unsafe]);
check(!str_contains($html, '<script>') && str_contains($html, '&lt;script&gt;'), 'Team names escaped');
check(!str_contains($html, '<img'), 'Unsafe/unapproved logo URLs rejected');
check(str_contains($html, 'wedstrijdblad.html?match=123'), 'Match sheet link preserved');
check(str_contains($html, 'Open wedstrijdblad</a><a target="_blank" rel="noopener" href="score.html?match=123">Live Score</a>'),
    'Live Score for the same match follows the match sheet link');
check(!str_contains($html, '/handballbelgium/games/'), 'Clubee game links remain removed');
check(viewMatches([array_replace($base, ['id' => 'javascript:alert(1)'])]) === '', 'Invalid match IDs not rendered');
check(!str_contains(viewTicker([$unsafe]), '<script>'), 'Ticker team names escaped');
check(str_contains(viewTicker([array_replace($base, ['cancelled' => true, 'notUpdated' => true])]),
    'Afgelast (niet bijgewerkt)'), 'Ticker cancellation and warning preserved');
check(viewTicker([]) === 'Geen wedstrijden van Apolloon Spurs in deze periode', 'Empty ticker message');
$options = viewOptions([['source' => 'https://www.clubee.com/handballbelgium/testv4', 'name' => '<img>', 'group' => '"<script>']],
    'https://www.clubee.com/handballbelgium/testv4/leagues/1/seasons/2');
check(str_contains($options, ' selected') && !str_contains($options, '<script>') && !str_contains($options, '<img>'),
    'Selected season and menu escaping');
$clubOptions = viewOptions([], 'club');
check(str_contains($clubOptions, 'value="club" selected'), 'Club option remains available without competition menu');
check(substr_count(viewOptions(array_values($menu), 'club'), ' selected') === 1, 'Only club option selected');
check(str_contains(viewOptions([], 'https://www.clubee.com/handballbelgium/testv4'), 'value="club">'),
    'Club option does not override competition selection');
check(str_contains(viewMatches([array_replace($base, ['cancelled' => true, 'notUpdated' => true])]),
    'Afgelast (niet bijgewerkt)'), 'Club match cards preserve cancellation and failed score checks');
$clubGames = []; $recognised = 0;
foreach ([['id' => '201', 'team1' => ['name' => 'HBC Apolloon Spurs U16 VHV R'], 'team2' => ['name' => 'Other']],
    ['id' => '202', 'team1' => ['name' => 'Other'], 'team2' => ['name' => 'Apolloon Spurs Cup W']],
    ['id' => '203', 'team1' => ['name' => 'Other'], 'team2' => ['name' => 'Another']]] as $match) {
    tickerCollectGames($match + ['start_date' => '2026-11-24 12:00:00'], $clubGames, $recognised);
}
check(count($clubGames) === 3, 'Shared calendar retains matches for all clubs');
$apolloonGames = array_values(array_filter($clubGames, fn($game) => clubHasGame($game, 'HBC Apolloon Spurs')));
check(array_column(viewSelectGames($apolloonGames, '2026-11-24', '2026-11-24', false), 'id')
    === ['201', '202'], 'Club calendar includes home and away teams across divisions, excludes other clubs');

$liveGame = ['id' => '201', 'score' => '12 - 10', 'cancelled' => false];
$liveMatch = ['id' => 201, 'team1' => [], 'team2' => [], 'score1' => 13, 'score2' => 11];
foreach ([null, ['id' => 201], array_replace($liveMatch, ['id' => 202]),
    array_replace($liveMatch, ['score2' => null]),
    array_replace($liveMatch, ['score1' => null, 'score2' => null])] as $invalidUpdate) {
    $unchanged = $liveGame;
    check(!tickerUpdateGame($unchanged, $invalidUpdate) && $unchanged === $liveGame,
        'Failed or incomplete live update retains the known score');
}
check(tickerUpdateGame($liveGame, $liveMatch) && $liveGame['score'] === '13 - 11', 'Complete live score applied');
check(tickerUpdateGame($liveGame, array_replace($liveMatch, ['score1' => 0, 'score2' => 0]))
    && $liveGame['score'] === '0 - 0', 'Explicit live zero score remains valid');
$upcoming = ['id' => '201', 'score' => null, 'cancelled' => false];
check(tickerUpdateGame($upcoming, array_replace($liveMatch, ['score1' => null, 'score2' => null]))
    && $upcoming['score'] === null, 'Upcoming match without a score is valid');
check(tickerUpdateGame($liveGame, array_replace($liveMatch, ['cancelled' => true, 'score1' => null, 'score2' => null]))
    && $liveGame['cancelled'] && $liveGame['score'] === null, 'Cancellation applied without a score');

foreach (json_decode(file_get_contents(__DIR__ . '/team-name-cases.json'), true, 512, JSON_THROW_ON_ERROR) as [$name, $expected]) {
    check(displayTeamName($name) === $expected, 'Displayed name: ' . $name);
}
$named = array_replace($base, ['home' => 'Apolloon & Spurs (M)', 'away' => 'Gent (U16)']);
foreach ([viewMatches([$named]), viewTicker([$named])] as $markup) {
    check(str_contains($markup, 'Apolloon &amp; Spurs') && !str_contains($markup, '(M)'), 'Home name shortened and escaped');
    check(str_contains($markup, 'Gent') && !str_contains($markup, '(U16)'), 'Away name shortened');
}
check($named['home'] === 'Apolloon & Spurs (M)', 'Source names remain intact');

// Ranking navigation follows the upstream league and season, including other seasons.
$ranking = 'https://www.clubee.com/handballbelgium/standings-371073v4/leagues/18702/seasons/220';
check(competitionRankingFromHtml('<a href="/handballbelgium/standings-371073v4/leagues/18702/seasons/220">Stand</a>') === $ranking, 'Read public ranking navigation');
check(competitionRankingFromHtml('<a href="https://evil.example/handballbelgium/standings-371073v4/leagues/18702/seasons/220">Stand</a>') === null, 'Reject foreign ranking links');
check(viewRankingLink('javascript:alert(1)') === '' && viewRankingLink(null) === '', 'Missing and unsafe ranking links omitted');
$ranked = array_replace($base, ['rankingUrl' => $ranking]);
check(!str_contains(viewMatches([$ranked]), 'Open Ranking'), 'Competition cards do not repeat the top ranking');
check(str_contains(viewMatches([$ranked], true), 'href="' . $ranking . '"'), 'Club cards link to their competition ranking');
$rankGames = []; $recognised = 0;
tickerCollectGames(['id' => 999, 'start_date' => '2026-11-24 12:00:00', 'team1' => ['name' => 'Aalst'],
    'team2' => ['name' => 'Other'], 'competition' => ['id' => 18713]], $rankGames, $recognised, rankingUrl: $ranking);
check($rankGames[999]['rankingUrl'] === str_replace('/18702/', '/18713/', $ranking), 'Each game uses its own league and the page season');
check(str_contains(viewMatches(array_values($rankGames), true), '/leagues/18713/seasons/220'), 'Collected club ranking rendered');
echo "All server view regression checks passed.\n";
