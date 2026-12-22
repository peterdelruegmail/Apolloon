<?php
declare(strict_types=1);
require __DIR__ . '/../../programmas/handbal-live/wedstrijdblad-parser.php';
function check(bool $condition, string $message): void {
    if (!$condition) throw new RuntimeException($message);
}
function page(string $body): string {
    return '<html><head><title>Home / Away - Match</title></head><body>' . $body . '</body></html>';
}
function lineup(array $stats, ?array $awayStats = null): string {
    $table = static function (array $values): string {
        $cells = array_merge(['7', 'Test Player'], $values);
        return '<table><thead><tr><th>7MS</th><th>7MM</th></tr></thead><tbody><tr><td>'
            . implode('</td><td>', $cells) . '</td></tr></tbody></table>';
    };
    return page('<section>' . $table($stats) . '<p>Trainer (Coach)</p></section><section>'
        . $table($awayStats ?? $stats) . '</section>');
}
$zeros = lineup(array_fill(0, 8, '0'));
$upcoming = parseSheet(page('<span>20:15</span>'), $zeros);
check($upcoming['score'] === null && $upcoming['halftime'] === [null, null], 'Kickoff is not a score');
check($upcoming['events'] === [] && $upcoming['verified'] === null, 'No events needed to show lineup');
check($upcoming['players'][0][0][1] === 'Test Player', 'Upcoming players retained');
check($upcoming['staff'][0] === ['Trainer (Coach)'], 'Upcoming staff retained');
$kickoff = parseSheet(page('<section class="Dtbl2q_scoreboard"><div class="Dtbl2q_center">'
    . '<div class="Dtbl2q_status">Starting time</div><div class="Dtbl2q_digits"><span>17:45</span></div>'
    . '</div></section>'), $zeros);
check($kickoff['score'] === null && $kickoff['halftime'] === [null, null], 'Match 2849080 kickoff is not 17-45');
check($kickoff['verified'] === null && $kickoff['players'][0][0][1] === 'Test Player', 'Kickoff retains lineup without claiming verification');
foreach ([[26, 20], [0, 0], [0, 12]] as [$home, $away]) {
    $digits = parseSheet(page('<div class="Dtbl2q_digits"><span>' . $home . '</span><span>:</span><span>'
        . $away . '</span></div>'), $zeros);
    check($digits['score'] === [$home, $away], 'Three-span scores, including zero, remain available');
}
$blank = parseSheet(page(''), lineup(['', '-', '–', '', '', '', '', '']));
check(array_slice($blank['players'][0][0], 2) === array_fill(0, 8, null), 'Unpublished statistics stay unknown');
$empty = parseSheet(page(''), page('<p>No lineup yet</p>'));
check($empty['players'] === [[], []] && $empty['staff'] === [[], []], 'No published lineup is allowed');
check($empty['verified'] === null, 'Empty report does not claim verification');
$noEvents = parseSheet(page('<div class="match_score">0 : 0</div>'), $zeros);
check($noEvents['score'] === [0, 0] && $noEvents['verified'] === null, 'Zero score without events stays unverified');
$game = page('<div class="match_score">1 : 1</div>'
    . '<div class="event__action">H2 1\'0\'\' Goal - Away #7 Test Player</div>'
    . '<div class="event__action">H1 1\'0\'\' Goal - Home #7 Test Player</div>');
$played = parseSheet($game, lineup(['0', '0', '1', '0', '0', '0', '0', '0']));
check($played['verified'] === true && $played['halftime'] === [1, 0], 'Completed match still verifies');
check($played['players'][0][0][3] === 1, 'Seven-meter correction retained');
check(parseSheet($game, $zeros)['verified'] === false, 'Actual goal mismatch still warns');
check(parseSheet($game, page(''))['verified'] === null, 'Missing lineup is not a mismatch');
$scoreboard = '<section class="x_scoreboard"><div class="x_home"><span class="x_name">Home 1 (Senior M)</span></div>'
    . '<div class="x_away"><span class="x_name">Away 2 (Senior M)</span></div></section>';
$subteamsGame = str_replace('<body>', '<body>' . $scoreboard, $game);
$subteamsGame = str_replace(['Goal - Home #', 'Goal - Away #'], ['Goal - Home 1 (Senior M) #', 'Goal - Away 2 (Senior M) #'], $subteamsGame);
$subteams = parseSheet($subteamsGame, lineup(['0', '0', '1', '0', '0', '0', '0', '0']));
check($subteams['unassigned'] === 0 && $subteams['verified'] === true, 'Scoreboard subteam names identify goals correctly');
check($subteams['teams'] === ['Home 1 (Senior M)', 'Away 2 (Senior M)'], 'Full team names retained');
$unknownTeam = parseSheet(str_replace('Goal - Away 2', 'Goal - Away 3', $subteamsGame), $zeros);
check($unknownTeam['unassigned'] === 1, 'Another subteam is not assigned by a loose prefix');
$mixedNames = parseSheet(str_replace('Goal - Home 1 (Senior M)', 'Goal - Home', $subteamsGame), $zeros);
check($mixedNames['unassigned'] === 0, 'Short title names remain supported alongside full names');
check(parseSheet(page('<div class="event__action">H1 1\'0\'\' Goal - Home #7 Test Player</div>'), $zeros)['score'] === null,
    'Events without score can still be displayed');
foreach ([str_replace('Home / Away', 'Different / Teams', $zeros),
    lineup(['invalid', '0', '0', '0', '0', '0', '0', '0']), lineup(['0'])] as $invalid) {
    try { parseSheet(page(''), $invalid); }
    catch (RuntimeException $error) { continue; }
    throw new RuntimeException('Invalid source accepted');
}
foreach (['H. Bilzen D3 M VHV', 'Home / Bye', 'Bye / Away'] as $byeTitle) {
    $byePage = str_replace('Home / Away', $byeTitle, page(''));
    try { parseSheet($byePage, $byePage); }
    catch (RuntimeException $error) {
        check($error->getMessage() === 'Dit is een bye; er is geen wedstrijdblad beschikbaar.', 'Clear bye message');
        continue;
    }
    throw new RuntimeException('Bye accepted as a playable match');
}
foreach ([['<title>Service unavailable</title>', '<title>Service unavailable</title>'],
    [str_replace('Home / Away', 'Home', page('')), str_replace('Home / Away', 'Away', page(''))]] as [$gamePage, $linePage]) {
    try { parseSheet($gamePage, $linePage); }
    catch (RuntimeException $error) {
        check($error->getMessage() === 'Ploegnamen komen niet overeen.', 'Invalid or mismatched pages are not byes');
        continue;
    }
    throw new RuntimeException('Invalid page accepted');
}
// Clubee match 3053732 uses ET1..ET4 and registers the shootout at ET4
// 80:00. Use the same DOM shape and clock/phase pattern with fictitious teams.
function action(string $period, string $clock, string $kind, string $team): string {
    return '<div class="example_action"><div class="example_actionTime"><div><div>'
        . $period . '</div><span>' . $clock . '</span></div></div><div class="example_actionInfo">'
        . $kind . ' - ' . $team . ' #7 Test Player</div></div>';
}
$normalAndExtra = [
    action('H1', "1'00''", 'Goal', 'Home'),
    action('H2', "35'00''", 'Goal', 'Away'),
    action('ET1', "61'00''", 'Goal', 'Home'),
    action('ET2', "66'00''", 'Goal', 'Away'),
    action('ET3', "71'00''", 'Goal', 'Away'),
    action('ET4', "77'00''", 'Goal', 'Home'),
];
$shootoutActions = [
    action('ET4', "80'00''", '7-meter throw scored', 'Home'),
    action('ET4', "80'00''", 'Goal', 'Away'),
    action('ET4', "80'00''", '7-meter throw missed', 'Home'),
    action('ET4', "80'00''", '7-meter throw scored', 'Away'),
];
$extendedLineup = lineup(['0','4','1','1','0','0','0','0'], ['0','5','1','0','0','0','0','0']);
$extendedGame = page('<div class="match_score">4 : 5</div>' . implode('', array_reverse(array_merge($normalAndExtra, $shootoutActions))));
$extended = parseSheet($extendedGame, $extendedLineup);
check(count($extended['events']) === 10 && $extended['unparsed'] === [], 'All normal, extra time and shootout actions retained');
check(array_column(array_slice($extended['events'], 0, 6), 'periodCode') === ['H1','H2','ET1','ET2','ET3','ET4'], 'Period codes retained in chronological order');
check($extended['halftime'] === [1,0] && $extended['regulation'] === [1,1], 'Regular time and half time are distinct');
check($extended['shootout']['before'] === [3,3] && $extended['shootout']['score'] === [1,2], 'Shootout is separated from overtime');
check(count(array_filter($extended['events'], static fn($e) => !empty($e['shootout']))) === 4, 'Only the terminal repeated-clock series is marked as shootout');
check($extended['verified'] === true && $extended['events'][9]['score'] === [4,5], 'Final, running and lineup scores reconcile');
check($extended['orderVerified'] === false && $extended['actionIdsUsed'] === false,
    'No false confirmation of equal-clock actions without source IDs');
function actionRow(int $id, int $period, int $time, string $kind, string $team): array {
    return ['id'=>$id, 'period'=>$period, 'time'=>$time,
        'group'=>['name'=>$team, 'full_name'=>$team],
        'scene_action_type'=>['translate'=>$kind], 'user1'=>['jersey_number'=>7]];
}
function withSummary(string $page, array $rows): string {
    $payload = "1a:" . json_encode(['props'=>['summary'=>$rows]], JSON_THROW_ON_ERROR) . "\n";
    // The real Next.js record is split across transport chunks.
    $scripts = '';
    foreach (str_split($payload, 95) as $chunk) {
        $scripts .= '<script>self.__next_f.push(' . json_encode([1, $chunk], JSON_THROW_ON_ERROR) . ')</script>';
    }
    return str_replace('</body>', $scripts . '</body>', $page);
}
$sourceRows = [
    actionRow(1000,1,60,'Goal','Home'), actionRow(12,2,2100,'Goal','Away'),
    actionRow(13,3,3660,'Goal','Home'), actionRow(14,4,3960,'Goal','Away'),
    actionRow(15,5,4260,'Goal','Away'), actionRow(16,6,4620,'Goal','Home'),
    actionRow(103,6,4800,'7-meter throw scored','Home'),
    actionRow(102,6,4800,'Goal','Away'),
    actionRow(101,6,4800,'7-meter throw missed','Home'),
    actionRow(104,6,4800,'7-meter throw scored','Away'),
];
$ordered = parseSheet(withSummary($extendedGame, $sourceRows), $extendedLineup);
check($ordered['actionIdsUsed'] === true && $ordered['orderVerified'] === true, 'All source IDs matched independent of list order');
check(array_column(array_slice($ordered['events'], 6), 'actionId') === [101,102,103,104], 'Equal clocks order by increasing Clubee action ID');
check(array_column(array_slice($ordered['events'], 6), 'score') === [[3,3],[3,4],[4,4],[4,5]], 'Recalculate every intermediate score in ID order');
check($ordered['events'][0]['actionId'] === 1000, 'Match time and period take priority over ID');
$wrongSource = $sourceRows;
$wrongSource[6]['user1']['jersey_number'] = 99;
$notMatched = parseSheet(withSummary($extendedGame, $wrongSource), $extendedLineup);
check($notMatched['actionIdsUsed'] === false && $notMatched['orderVerified'] === false && count($notMatched['events']) === 10,
    'A mismatched summary never attaches the wrong ID or discards visible actions');
$duplicateSource = $sourceRows;
$duplicateSource[6]['id'] = $duplicateSource[7]['id'];
check(parseSheet(withSummary($extendedGame, $duplicateSource), $extendedLineup)['actionIdsUsed'] === false, 'Duplicate IDs rejected');

$ordinary = parseSheet(page('<div class="match_score">3 : 4</div>'
    . action('ET4', "80'00''", 'Goal', 'Away') . implode('', array_reverse($normalAndExtra))),
    lineup(['0','3','0','0','0','0','0','0'], ['0','4','0','0','0','0','0','0']));
check($ordinary['shootout'] === null && count($ordinary['events']) === 7 && $ordinary['verified'] === true, 'A genuine goal at the final clock is not mislabeled');
$unknownPeriod = parseSheet(page('<div class="match_score">4 : 5</div>'
    . action('SO', "81'00''", 'New source action', 'Home') . implode('', array_reverse(array_merge($normalAndExtra, $shootoutActions)))), $extendedLineup);
check(count($unknownPeriod['events']) === 11 && $unknownPeriod['unknownPeriods'] === ['SO']
    && $unknownPeriod['verified'] === false, 'An unexpected structured period remains visible and is not silently verified');
$badAction = parseSheet(str_replace('</body>', '<div class="example_action">Unknown source action without clock</div></body>', $extendedGame), $extendedLineup);
check(count($badAction['events']) === 10 && $badAction['unparsed'] === ['Unknown source action without clock']
    && $badAction['verified'] === false && $badAction['shootout'] === null, 'Unparsable source action retained and verification withheld');
echo "Wedstrijdblad parser tests passed.\n";
