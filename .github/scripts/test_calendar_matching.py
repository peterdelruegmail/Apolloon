"""Regression checks for deterministic, one-to-one calendar matching."""
import importlib.util
import itertools
from pathlib import Path
import unittest


spec = importlib.util.spec_from_file_location(
    "calendar_matching", Path(__file__).with_name("check_match_calendar.py"))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class CalendarMatchingTests(unittest.TestCase):
    def fixture(self, identifier, date="2027-04-17", **changes):
        fixture = dict(id=identifier, title="Schoten - Apolloon", date=date,
                       time="12:45", team="D1", opponent="schoten", home=False,
                       location="Sporthal Vordensteyn")
        fixture.update(changes)
        return fixture

    def result(self, clubee, twizzit):
        rows, extras, matched = check.compare(clubee, twizzit)
        return (sorted((label, game["id"], other["id"] if other else "")
                       for label, game, other in rows),
                sorted(item["id"] for item in extras), matched)

    def assert_permutations(self, clubee, twizzit, expected):
        for left in itertools.permutations(clubee):
            for right in itertools.permutations(twizzit):
                with self.subTest(clubee=[item["id"] for item in left],
                                  twizzit=[item["id"] for item in right]):
                    self.assertEqual(self.result(left, right), expected)

    def test_exact_date_reserved_before_possible_rescheduling(self):
        clubee = [self.fixture("c1", "2027-04-16"), self.fixture("c2")]
        twizzit = [self.fixture("t1")]
        self.assert_permutations(clubee, twizzit,
                                 ([("Niet gevonden in Twizzit", "c1", "")], [], 1))

    def test_two_clubee_matches_cannot_consume_one_moved_candidate(self):
        clubee = [self.fixture("c1", "2027-04-15"), self.fixture("c2", "2027-04-16")]
        twizzit = [self.fixture("t1")]
        self.assert_permutations(clubee, twizzit,
                                 ([("Mogelijke koppeling onduidelijk", "c1", ""),
                                   ("Mogelijke koppeling onduidelijk", "c2", "")], ["t1"], 0))

    def test_unique_moved_game_after_exact_pairs(self):
        clubee = [self.fixture("c1", "2027-04-16"), self.fixture("c2")]
        twizzit = [self.fixture("t1"), self.fixture("t2", "2027-04-18")]
        self.assert_permutations(clubee, twizzit,
                                 ([("Mogelijke datumwijziging; koppeling controleren", "c1", "t2")], [], 2))

    def test_two_candidates_on_same_date_remain_ambiguous(self):
        clubee = [self.fixture("c1"), self.fixture("c2")]
        twizzit = [self.fixture("t1"), self.fixture("t2")]
        self.assert_permutations(clubee, twizzit,
                                 ([("Mogelijke koppeling onduidelijk", "c1", ""),
                                   ("Mogelijke koppeling onduidelijk", "c2", "")], ["t1", "t2"], 0))

    def test_short_reserve_name_stays_a_warning(self):
        clubee = [self.fixture("c1", opponent="schoten 2")]
        twizzit = [self.fixture("t1")]
        self.assertEqual(self.result(clubee, twizzit),
                         ([("Ploegnummer controleren", "c1", "t1")], [], 1))

    def test_two_reserve_teams_cannot_share_a_short_name(self):
        clubee = [self.fixture("c1", opponent="schoten 2"),
                  self.fixture("c2", opponent="schoten 3")]
        twizzit = [self.fixture("t1")]
        self.assert_permutations(clubee, twizzit,
                                 ([("Mogelijke koppeling onduidelijk", "c1", ""),
                                   ("Mogelijke koppeling onduidelijk", "c2", "")], ["t1"], 0))

    def test_short_name_does_not_take_contested_exact_candidate(self):
        clubee = [self.fixture("c1", opponent="schoten 2"),
                  self.fixture("c2", opponent="schoten 2"),
                  self.fixture("c3", opponent="schoten 3")]
        twizzit = [self.fixture("t1", opponent="schoten 2")]
        self.assert_permutations(clubee, twizzit,
                                 ([("Mogelijke koppeling onduidelijk", "c1", ""),
                                   ("Mogelijke koppeling onduidelijk", "c2", ""),
                                   ("Mogelijke koppeling onduidelijk", "c3", "")], ["t1"], 0))

    def test_exact_reserve_name_has_priority(self):
        clubee = [self.fixture("c1"), self.fixture("c2", opponent="schoten 2")]
        twizzit = [self.fixture("t1")]
        self.assert_permutations(clubee, twizzit,
                                 ([("Niet gevonden in Twizzit", "c2", "")], [], 1))

    def test_exact_pair_keeps_other_difference_warnings(self):
        clubee = [self.fixture("c1", home=True, cancelled=True, time_unknown=True)]
        twizzit = [self.fixture("t1", home=True, time="13:45", location="Andere zaal")]
        rows, extras, matched = check.compare(clubee, twizzit)
        self.assertEqual(matched, 1)
        self.assertFalse(extras)
        self.assertEqual(rows[0][0],
                         "Afgelast in Clubee, Uur verschilt, Datum/uur onbekend in Clubee, Locatie controleren")

    def test_away_venue_difference_is_ignored(self):
        clubee = [self.fixture("c1")]
        twizzit = [self.fixture("t1", location="Andere zaal")]
        self.assertEqual(self.result(clubee, twizzit), ([], [], 1))

    def test_away_date_and_time_differences_still_reported(self):
        clubee = [self.fixture("c1", "2027-04-16")]
        twizzit = [self.fixture("t1", time="13:45", location="Andere zaal")]
        self.assertEqual(self.result(clubee, twizzit),
                         ([("Mogelijke datumwijziging; koppeling controleren, Uur verschilt", "c1", "t1")], [], 1))

    def test_home_venue_difference_is_reported(self):
        clubee = [self.fixture("c1", home=True)]
        twizzit = [self.fixture("t1", home=True, location="Andere zaal")]
        self.assertEqual(self.result(clubee, twizzit),
                         ([("Locatie controleren", "c1", "t1")], [], 1))

    def test_mimosa_address_is_same_venue_in_both_directions(self):
        names = ("Sportcentrum Mimosa Kortrijk",
                 "Sportcentrum Mimosa - Mimosalaan, 8500 Kortrijk, Belgium")
        for first, second in itertools.permutations(names):
            with self.subTest(clubee=first, twizzit=second):
                clubee = [self.fixture("c1", home=True, location=first)]
                twizzit = [self.fixture("t1", home=True, location=second)]
                self.assertEqual(self.result(clubee, twizzit), ([], [], 1))

    def test_mimosa_address_does_not_hide_time_difference(self):
        clubee = [self.fixture("c1", home=True, location="Sportcentrum Mimosa Kortrijk")]
        twizzit = [self.fixture("t1", home=True, time="13:45",
                               location="Sportcentrum Mimosa - Mimosalaan, 8500 Kortrijk, Belgium")]
        self.assertEqual(self.result(clubee, twizzit),
                         ([("Uur verschilt", "c1", "t1")], [], 1))

    def test_mimosa_is_not_equivalent_to_another_venue(self):
        clubee = [self.fixture("c1", home=True, location="Sportcentrum Mimosa Kortrijk")]
        for other_venue in ("Sportcampus Lange Munte", "Sportcentrum Mimosa Gent"):
            with self.subTest(venue=other_venue):
                twizzit = [self.fixture("t1", home=True, location=other_venue)]
                self.assertEqual(self.result(clubee, twizzit),
                                 ([("Locatie controleren", "c1", "t1")], [], 1))

    def test_other_venue_matching_unchanged(self):
        clubee = [self.fixture("c1", home=True)]
        twizzit = [self.fixture("t1", home=True, location="Sporthal Vordensteyn - straat")]
        self.assertEqual(self.result(clubee, twizzit), ([], [], 1))

    def test_unknown_team_is_never_linked(self):
        clubee = [self.fixture("c1", team=None)]
        twizzit = [self.fixture("t1", team=None)]
        self.assertEqual(self.result(clubee, twizzit),
                         ([("Niet gevonden in Twizzit", "c1", "")], ["t1"], 0))


if __name__ == "__main__":
    unittest.main()
