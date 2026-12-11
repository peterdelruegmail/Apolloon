<?php
declare(strict_types=1);
require __DIR__ . '/../../programmas/handbal-live/wedstrijdblad-parser.php';
function check(bool $condition, string $message): void {
    if (!$condition) throw new RuntimeException($message);
}
function page(string $body): string {
    return '<html><head><title>Home / Away - Match</title></head><body>' . $body . '</body></html>';
}
function lineup(array $stats): string {
    $cells = array_merge(['7', 'Test Player'], $stats);
    $table = '<table><thead><tr><th>7MS</th><th>7MM</th></tr></thead><tbody><tr><td>'
        . implode('</td><td>', $cells) . '</td></tr></tbody></table>';
    return page('<section>' . $table . '<p>Trainer (Coach)</p></section><section>' . $table . '</section>');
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
echo "Wedstrijdblad parser tests passed.\n";
