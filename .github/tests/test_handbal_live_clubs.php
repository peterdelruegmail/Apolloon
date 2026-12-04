<?php
declare(strict_types=1);
require_once __DIR__ . '/../../programmas/handbal-live/club-ticker-data.php';
require_once __DIR__ . '/../../programmas/handbal-live/server-view.php';

function expect($actual, $expected, string $message): void {
    if ($actual !== $expected) throw new RuntimeException($message . ': ' . var_export($actual, true));
}

$cases = [
    'Apolloon Spurs Cup W (Senior F)' => 'HBC Apolloon Spurs',
    'HBC Apolloon Spurs (U12-Beker) (U12 M/F)' => 'HBC Apolloon Spurs',
    'HBC Apolloon Spurs G14 VHV-B R (U14 F)' => 'HBC Apolloon Spurs',
    'Heren 1 SHL Besox Handbalclub Izegem (Senior M)' => 'Besox Izegem',
    'Besox Handbalclub Izegem U10 (U10 M/F)' => 'Besox Izegem',
    'derdaele Sp. Pelt  2 (U18 M)' => 'Derdaele Sporting Pelt',
    'Kreasa houthalen 2 (U14 M)' => 'Kreasa Houthalen',
    'Maasmechelen 65 B18 VHV-B R (U18 M)' => 'Maasmechelen 65',
    'HvH \'t Noorden B (U16 M)' => 'HvH \'t Noorden',
    'Dameshandbalclub Overpelt (U10 M/F)' => 'DHC Overpelt',
    'HC Overpelt U14 VHV R (U14 M)' => 'HC Overpelt',
    'DHC Meeuwen M10 (U10 M/F)' => 'DHC Meeuwen',
    'HHV Meeuwen (U10 M/F) 1 (U10 M/F)' => 'HHV Meeuwen',
    'HC Visé BM SHL (Senior M)' => 'Visé BM',
    'Fémina Visé G16 LFH (U16 F)' => 'Fémina Visé',
    'United West L G12 VHV R (U12 M/F)' => 'United West',
    'Bye 1 (Senior M)' => '', 'TBA' => '', 'HC Test (AllAges M/F)' => '',
];
foreach ($cases as $team => $club) expect(clubName($team), $club, $team);

function fixtureGame(string $id, string $home, string $away, string $date = '2026-12-05'): array {
    return ['id' => $id, 'start_date' => $date . 'T18:00:00+00:00', 'score1' => 0, 'score2' => 0,
        'team1' => ['full_name' => $home], 'team2' => ['full_name' => $away]];
}
$games = []; $recognised = 0;
$fixtures = [
    fixtureGame('1', 'Aalst Cup M (Senior M)', 'Apolloon Spurs Cup M (Senior M)'),
    fixtureGame('2', 'HBC Apolloon Spurs U12 VHV R (U12 M)', 'Aalst U12 VHV R (U12 M)'),
    fixtureGame('3', 'HC Overpelt D2 M VHV (Senior M)', 'HHV Meeuwen Cup M (Senior M)'),
    fixtureGame('4', 'DHC Overpelt D1 W (Senior F)', 'DHC Meeuwen D2 W (Senior F)'),
    fixtureGame('5', 'Aalst Cup M (Senior M)', 'AtomiX Cup M (Senior M)', '2027-01-01'),
];
tickerCollectGames(['phases' => [$fixtures, [$fixtures[0]]]], $games, $recognised);
expect(count($games), 5, 'Duplicate game IDs across phases must collapse');
expect($recognised, 6, 'All phase games must be recognised');
expect($games[1]['score'], '0 - 0', 'Zero scores must survive');
expect(count(array_filter($games, fn($game) => clubHasGame($game, 'HBC Apolloon Spurs'))), 2, 'Home and away, cup and youth');
expect(count(array_filter($games, fn($game) => clubHasGame($game, 'HC Overpelt'))), 1, 'HC and DHC Overpelt must stay separate');
expect(count(array_filter($games, fn($game) => clubHasGame($game, 'HHV Meeuwen'))), 1, 'HHV and DHC Meeuwen must stay separate');
expect(clubHasGame($games[1], 'Aal'), false, 'Club filtering must never use a substring');
$selected = viewSelectGames(array_values($games), '2026-12-01', '2026-12-06', true, 'DHC Overpelt');
expect(count($selected), 4, 'Period filter');
expect($selected[0]['id'], '4', 'Selected club first in a competition');
$foreign = fixtureGame('6', 'Example D1 M (Senior M)', 'Aalst Cup M (Senior M)');
$foreign['team1']['country']['name'] = 'de';
tickerCollectGames($foreign, $games, $recognised);
expect($games[6]['homeClub'], '', 'Foreign opponents must not enter the Belgian club directory');
$options = viewOptions([], 'club');
expect(str_contains($options, 'Alle matchen van onze club'), true, 'Generic club option');
expect(str_contains($options, 'value="club" selected'), true, 'Selected club source');
expect(str_contains(viewMatches([$games[1]]), '0 - 0'), true, 'Rendered match keeps zero score');
expect(clubPreferenceId(), null, 'No preference without a visitor cookie');
$_COOKIE['handbal_live_visitor'] = '../../invalid';
expect(clubPreferenceId(), null, 'Reject invalid visitor paths');
expect(count(clubDirectory()) >= 79, true, 'Dropdown available without a calendar scan');
echo "Club names, matching, filtering, rendering and preference validation: OK\n";
