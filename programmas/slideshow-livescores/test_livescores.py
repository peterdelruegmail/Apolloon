import unittest
from unittest.mock import patch
import livescores


def game(identifier, home='HBC Apolloon Spurs U14', away='Gent', date='2026-11-24', time='19:00'):
    return dict(id=identifier, home=home, away=away, date=date, time=time, score=None)


class ClubScoresTests(unittest.TestCase):
    def setUp(self):
        livescores._club_calendar = None
        self.items = [dict(name='Heren', source='men'), dict(name='Jeugd', source='youth')]

    def tearDown(self):
        livescores._club_calendar = None

    def test_home_away_youth_deduplication_order_and_cache_isolation(self):
        calendars = {'men': [game('2', home='Gent', away='Apolloon Spurs', time='20:00'),
                              game('9', home='Gent', away='Brugge')],
                     'youth': [game('1'), game('2', home='Gent', away='Apolloon Spurs', time='20:00'),
                               game('3', home='Apolloontest', away='Brugge')]}
        with patch.object(livescores, 'competitions', return_value=self.items) as menu, \
             patch.object(livescores, 'games', side_effect=lambda source: calendars[source]) as fetch:
            result = livescores.club_games()
            self.assertEqual([g['id'] for g in result], ['1', '2'])
            result[0]['score'] = 'OLD (niet bijgewerkt)'
            self.assertIsNone(livescores.club_games()[0]['score'])
            self.assertEqual(fetch.call_count, 2)
            self.assertEqual(menu.call_count, 1)

    def test_incomplete_scan_raises_and_is_not_cached(self):
        def fetch(source):
            if source == 'youth':
                raise ConnectionError('offline')
            return [game('1')]
        with patch.object(livescores, 'competitions', return_value=self.items), \
             patch.object(livescores, 'games', side_effect=fetch):
            with self.assertRaisesRegex(ConnectionError, 'Jeugd: offline'):
                livescores.club_games()
        self.assertIsNone(livescores._club_calendar)

    def test_expired_cache_is_rescanned(self):
        livescores._club_calendar = (0, [game('old')], livescores.DEFAULT_CLUB)
        with patch.object(livescores.time, 'monotonic', return_value=301), \
             patch.object(livescores, 'competitions', return_value=self.items), \
             patch.object(livescores, 'games', return_value=[game('new')]):
            self.assertEqual(livescores.club_games()[0]['id'], 'new')

    def test_selected_club_has_its_own_calendar(self):
        matches = [game('1'), game('2', home='Dameshandbalclub Overpelt', away='Gent'),
                   game('3', home='Gent', away='DHC Overpelt D1 W (Senior F)'),
                   game('4', home='HC Overpelt D1 M', away='Gent')]
        with patch.object(livescores, 'competitions', return_value=self.items) as menu, \
             patch.object(livescores, 'games', return_value=matches):
            self.assertEqual([g['id'] for g in livescores.club_games()], ['1'])
            self.assertEqual([g['id'] for g in livescores.club_games('DHC Overpelt')], ['2', '3'])
            self.assertEqual([g['id'] for g in livescores.club_games('DHC Overpelt')], ['2', '3'])
            self.assertEqual(menu.call_count, 2)

    def test_division_keeps_chronological_order_for_all_clubs(self):
        matches = [game('1', home='Gent', away='Brugge', time='12:00'),
                   game('2', home='Gent', away='HC Don Bosco Gent U14', time='19:00')]
        with patch.object(livescores, 'games', return_value=matches), \
             patch.object(livescores, 'live_game', side_effect=dict):
            scores, _ = livescores.load_scores('division', '2026-11-24', '2026-11-24',
                                               'HC Don Bosco Gent')
        self.assertEqual([g['id'] for g in scores], ['1', '2'])

    def test_date_boundaries_and_score_failure(self):
        calendar = [game('1', date='2026-11-23'), game('2'), game('3', date='2026-11-25')]
        with patch.object(livescores, 'club_games', return_value=calendar), \
             patch.object(livescores, 'live_game', side_effect=ConnectionError('offline')):
            selected, failures = livescores.load_scores(livescores.CLUB_SOURCE, '2026-11-23', '2026-11-24')
        self.assertEqual([g['id'] for g in selected], ['1', '2'])
        self.assertEqual(failures, 2)
        self.assertTrue(all('niet bijgewerkt' in g['score'] for g in selected))

    def test_specific_division_still_includes_opponents(self):
        other = game('9', home='Gent', away='Brugge')
        with patch.object(livescores, 'games', return_value=[other]), \
             patch.object(livescores, 'club_games') as club, \
             patch.object(livescores, 'live_game', side_effect=lambda g: dict(g, score='0 - 0')):
            selected, failures = livescores.load_scores('division', '2026-11-24', '2026-11-24')
        self.assertEqual(selected[0]['score'], '0 - 0')
        self.assertEqual(failures, 0)
        club.assert_not_called()

    def test_source_validation(self):
        self.assertTrue(livescores.valid_source(livescores.CLUB_SOURCE))
        self.assertFalse(livescores.valid_source(livescores.CLUB_SOURCE, allow_club=False))
        self.assertTrue(livescores.valid_source(livescores.ROOT + '/first-division-m--982001v4'))
        self.assertFalse(livescores.valid_source('https://example.org/testv4'))

    def test_partial_score_does_not_invent_zero(self):
        import json
        for values, expected in [({'score1': 3}, None), ({'score2': 4}, None),
                                 ({'score1': 0, 'score2': 0}, '0 - 0'),
                                 ({'score1': '12', 'score2': 14}, '12 - 14')]:
            with self.subTest(values=values), patch.object(livescores, 'fetch',
                    return_value=json.dumps(dict(id=1, **values))):
                self.assertEqual(livescores.live_game(game('1'))['score'], expected)

    def test_api_reschedule_updates_date_and_wall_clock_together(self):
        import json
        payload = dict(id=1, start_date='2026-11-25T09:30:00+00:00')
        with patch.object(livescores, 'fetch', return_value=json.dumps(payload)):
            result = livescores.live_game(game('1'))
        self.assertEqual((result['date'], result['time']), ('2026-11-25', '09:30'))
        payload['date_unknown'] = True
        with patch.object(livescores, 'fetch', return_value=json.dumps(payload)):
            result = livescores.live_game(game('1'))
        self.assertEqual((result['date'], result['time']), ('2026-11-24', '19:00'))
        payload.update(date_unknown=False, time_unknown=True)
        with patch.object(livescores, 'fetch', return_value=json.dumps(payload)):
            self.assertEqual(livescores.live_game(game('1'))['time'], '')

    def test_rescheduled_scores_are_filtered_and_ordered_again(self):
        calendar = [game('1'), game('2'), game('3')]
        refreshed = {'1': game('1', time='12:00'), '2': game('2', time='9:30'),
                     '3': game('3', date='2026-11-25')}
        with patch.object(livescores, 'club_games', return_value=calendar), \
             patch.object(livescores, 'live_game', side_effect=lambda g: refreshed[g['id']]):
            selected, failures = livescores.load_scores(livescores.CLUB_SOURCE,
                                                       '2026-11-24', '2026-11-24')
        self.assertEqual([g['id'] for g in selected], ['2', '1'])
        self.assertEqual(failures, 0)

    def test_club_calendar_orders_unpadded_morning_before_noon(self):
        with patch.object(livescores, 'competitions', return_value=self.items), \
             patch.object(livescores, 'games', return_value=[game('1', time='12:00'),
                                                            game('2', time='9:30')]):
            self.assertEqual([g['id'] for g in livescores.club_games()], ['2', '1'])

    def test_division_calendar_orders_unpadded_morning_before_noon(self):
        cards = ''.join(f'<a href="/games/{identifier}"><strong>Apolloon</strong>'
                        f'<strong>Gent</strong><p>24/11/2026</p><p>{hour}</p></a>'
                        for identifier, hour in [('1', '12:00'), ('2', '9:30')])
        with patch.object(livescores, 'fetch', return_value=cards):
            self.assertEqual([g['id'] for g in livescores.games(livescores.ROOT + '/testv4')],
                             ['2', '1'])


class SettingsChoiceTests(unittest.TestCase):
    def test_choices_save_reload_and_old_division_settings(self):
        import tempfile
        from pathlib import Path
        import slideshow
        with tempfile.TemporaryDirectory() as folder, \
             patch.object(slideshow, 'CONFIG', Path(folder) / 'settings.ini'), \
             patch.object(slideshow.Settings, 'load_divisions'), \
             patch.object(slideshow.messagebox, 'showerror') as error:
            slideshow.CONFIG.write_text('[LiveScores]\nSource = apolloon-spurs\n'
                                        'Division = Alle matchen van Apolloon Spurs\nClubFirst = true\n', encoding='utf-8')
            settings = slideshow.Settings()
            settings.root.withdraw()
            try:
                self.assertEqual([group.cget('text') for group in settings.option_groups.values()],
                                 ['Presentatie', 'Opties voor ticker', 'Opties voor uitslagenticker'])
                self.assertIs(settings.textbox.master, settings.option_groups['Ticker'])
                self.assertIs(settings.division_box.master.master, settings.option_groups['LiveScores'])
                self.assertTrue(settings.values[('Slideshow', 'FitBetweenTickers')].get())
                self.assertEqual(str(settings.fit_box.cget('state')), 'disabled')
                settings.values[('Slideshow', 'FitBetweenTickers')].set(False)
                self.assertEqual(str(settings.fit_box.cget('state')), 'readonly')
                self.assertIn(livescores.CLUB_LABEL, settings.divisions)
                self.assertTrue(settings.values[('LiveScores', 'ShowLogos')].get())
                settings.values[('LiveScores', 'ShowLogos')].set(False)
                self.assertEqual(settings.values[('LiveScores', 'Club')].get(), livescores.DEFAULT_CLUB)
                self.assertEqual(settings.club_box.get(), 'Apolloon Spurs')
                self.assertIn('Apolloon Spurs', settings.club_box['values'])
                self.assertNotIn('HBC Apolloon Spurs', settings.club_box['values'])
                settings.club_choice.set('Apolloon Spurs')
                settings.club_box.event_generate('<<ComboboxSelected>>')
                settings.root.update()
                self.assertTrue(settings.save())
                self.assertNotIn('clubfirst', slideshow.CONFIG.read_text(encoding='utf-8').lower())
                self.assertEqual(slideshow.read_config().get('LiveScores', 'Club'), livescores.DEFAULT_CLUB)
                self.assertFalse(slideshow.read_config().has_option('LiveScores', 'ClubFirst'))
                self.assertNotIn(('LiveScores', 'ClubFirst'), settings.values)
                settings.division_choice.set(livescores.CLUB_LABEL)
                settings.division_box.event_generate('<<ComboboxSelected>>')
                settings.root.update()
                settings.values[('LiveScores', 'Club')].set('Aalst')
                self.assertEqual(settings.club_box.get(), 'Aalst')
                self.assertTrue(settings.save())
                self.assertEqual(slideshow.read_config().get('LiveScores', 'Source'), livescores.CLUB_SOURCE)
                self.assertEqual(slideshow.read_config().get('LiveScores', 'Club'), 'Aalst')
                items = [dict(name='Testreeks', source=livescores.ROOT + '/testv4')]
                settings.apply_divisions(items)
                self.assertEqual(settings.division_choice.get(), livescores.CLUB_LABEL)
                settings.division_choice.set('Testreeks')
                settings.division_box.event_generate('<<ComboboxSelected>>')
                settings.root.update()
                self.assertTrue(settings.save())
                saved = slideshow.read_config()
                self.assertEqual(saved.get('LiveScores', 'Source'), items[0]['source'])
                self.assertEqual(saved.get('LiveScores', 'Division'), 'Testreeks')
                settings.apply_divisions(items)
                self.assertEqual(settings.division_choice.get(), 'Testreeks')
                error.assert_not_called()
            finally:
                for callback in settings.root.tk.splitlist(settings.root.tk.call('after', 'info')):
                    settings.root.after_cancel(callback)
                settings.root.destroy()
            restored = slideshow.Settings()
            restored.root.withdraw()
            try:
                self.assertFalse(restored.values[('Slideshow', 'FitBetweenTickers')].get())
                self.assertEqual(restored.values[('LiveScores', 'Source')].get(), items[0]['source'])
                self.assertEqual(restored.division_choice.get(), 'Testreeks')
                self.assertFalse(restored.values[('LiveScores', 'ShowLogos')].get())
                self.assertEqual(restored.values[('LiveScores', 'Club')].get(), 'Aalst')
                self.assertNotIn(('LiveScores', 'ClubFirst'), restored.values)
                self.assertIn(livescores.CLUB_LABEL, restored.divisions)
            finally:
                for callback in restored.root.tk.splitlist(restored.root.tk.call('after', 'info')):
                    restored.root.after_cancel(callback)
                restored.root.destroy()



class TeamNameTests(unittest.TestCase):
    def test_display_names_match_shared_web_cases(self):
        import json
        from pathlib import Path
        cases = Path(__file__).resolve().parents[2] / '.github/tests/team-name-cases.json'
        for name, expected in json.loads(cases.read_text(encoding='utf-8')):
            with self.subTest(name=name):
                self.assertEqual(livescores.display_team_name(name), expected)

    def test_ticker_shortens_both_teams_without_changing_source(self):
        match = game('1', home='Apolloon (M)', away='Gent (U16)')
        rendered = livescores.ticker_text([match])
        self.assertIn('Apolloon', rendered)
        self.assertIn('Gent', rendered)
        self.assertNotIn('(M)', rendered)
        self.assertNotIn('(U16)', rendered)
        self.assertEqual(match['home'], 'Apolloon (M)')
        self.assertEqual(match['away'], 'Gent (U16)')


class TickerLogoTests(unittest.TestCase):
    def test_logo_order_matches_web_ticker(self):
        match = game('1', home='Thuis', away='Uit')
        match.update(home_logo='home.png', away_logo='away.png')
        parts = livescores.ticker_parts([match])
        self.assertTrue(parts[0].endswith('Thuis'))
        self.assertEqual(parts[1], ('home.png',))
        self.assertEqual(parts[-2:], (('away.png',), 'Uit'))
        plain = dict(match, home_logo=None, away_logo=None)
        self.assertEqual(''.join(livescores.ticker_parts([plain])), livescores.ticker_text([plain]))

    def test_only_approved_image_hosts_and_one_load_per_url(self):
        url = 'https://clubee-websites-prod.s3.eu-central-1.amazonaws.com/x.png'
        bad = 'https://www.clubee.com@example.org/x.png'
        match = {}
        livescores.add_team_logos(match, {'team1': {'pic': url}, 'team2': {'pic': bad}})
        self.assertEqual(match, {'home_logo': url})
        with patch.object(livescores, 'fetch_logo', return_value='image') as load:
            self.assertEqual(livescores.load_ticker_logos([match, match]), {url: 'image'})
            load.assert_called_once_with(url)

    def test_logo_option_disables_image_downloads(self):
        games = [game('1')]
        with patch.object(livescores, 'load_scores', return_value=(games, 0)), \
             patch.object(livescores, 'load_ticker_logos', return_value={'url': 'image'}) as logos:
            self.assertEqual(livescores.load_ticker_scores(False, 'club'), (games, 0, {}))
            logos.assert_not_called()
            self.assertEqual(livescores.load_ticker_scores(True, 'club'), (games, 0, {'url': 'image'}))
            logos.assert_called_once_with(games)


if __name__ == '__main__':
    unittest.main()
