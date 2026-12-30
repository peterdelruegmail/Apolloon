import unittest
from unittest.mock import patch
import tkinter as tk
from PIL import Image
from scrolling_ticker import ScrollingTicker


class LongTickerTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.canvas = tk.Canvas(self.root, width=640, height=80)
        self.ticker = ScrollingTicker(self.canvas)
        self.font = ('Arial', 32, 'bold')

    def tearDown(self):
        self.root.destroy()

    def render(self, text, x, enabled=True, gap=30):
        with patch.object(self.canvas, 'winfo_width', return_value=640):
            return self.ticker.render(text, self.font, 'white', enabled, gap, x, 40)

    def visible(self):
        return [(self.canvas.itemcget(item, 'text'), self.canvas.coords(item)[0])
                for item in self.ticker.items
                if self.canvas.itemcget(item, 'state') == 'normal']

    def test_long_club_list_keeps_changing_past_windows_coordinate_limit(self):
        text = '   |   '.join(
            f'{i:03d} Apolloon Spurs U14 24 - 21 Tegenstander {i:03d}'
            for i in range(180))
        self.render(text, 0)
        self.assertGreater(self.ticker.width, 65536)
        self.assertEqual(''.join(chunk for chunk, _ in self.ticker.chunks), text)
        samples = []
        for offset in (32000, 33000, 40000, 60000):
            self.render(text, -offset)
            visible = self.visible()
            self.assertTrue(visible)
            self.assertTrue(all(-2048 <= left < 640 for _, left in visible))
            self.assertTrue(all(self.ticker.font.measure(chunk) <= 2048
                                for chunk, _ in visible))
            samples.append(visible)
        self.assertNotEqual(samples[1], samples[2])
        self.assertNotEqual(samples[2], samples[3])

    def test_refresh_to_short_result_reuses_a_bounded_number_of_items(self):
        self.render('Apolloon Spurs wedstrijd ' * 300, -90000)
        count = len(self.ticker.items)
        x = self.render('Geen wedstrijden', -90000)
        self.assertGreater(x, -self.ticker.pitch)
        self.assertLessEqual(x, 0)
        self.assertLessEqual(len(self.ticker.items), max(count, 5))
        self.assertTrue(self.visible())
        self.render('Geen wedstrijden', x, enabled=False)
        self.assertFalse(self.visible())

    def test_multiple_laps_and_zero_gap_never_leave_a_blank_ticker(self):
        for offset in (0, 100, 32768, 65536, 1000000):
            x = self.render('Apolloon 24 - 21 Gent', -offset, gap=0)
            self.assertGreater(x, -self.ticker.pitch)
            self.assertLessEqual(x, 0)
            self.assertTrue(self.visible())
        self.render('', -1000000)
        self.assertFalse(self.visible())

    def test_animation_reuses_font_measurements_until_text_or_font_changes(self):
        self.render('Apolloon Spurs ' * 100, 0)
        with patch.object(self.ticker.font, 'measure',
                          side_effect=AssertionError('Animation measured the full text again')):
            self.render('Apolloon Spurs ' * 100, -40000)
        self.render('Nieuwe uitslagen', -40000)
        self.assertEqual(''.join(chunk for chunk, _ in self.ticker.chunks), 'Nieuwe uitslagen')


    def test_logo_is_drawn_after_home_and_before_away(self):
        home = Image.new('RGBA', (100, 100), 'red')
        away = Image.new('RGBA', (100, 100), 'blue')
        parts = ('Thuis', ('home',), '  20 - 19  ', ('away',), 'Uit')
        with patch.object(self.canvas, 'winfo_width', return_value=640):
            self.ticker.render(parts, self.font, 'white', True, 30, 0, 40,
                               {'home': home, 'away': away})
        self.assertEqual(self.ticker.chunks[:5][1][0], ('home',))
        self.assertEqual(self.ticker.chunks[:5][3][0], ('away',))
        self.assertEqual(self.canvas.itemcget(self.ticker.image_items[0], 'image'), str(self.ticker.images['home']))
        self.assertGreater(self.canvas.coords(self.ticker.image_items[0])[0], self.canvas.coords(self.ticker.items[0])[0])
        self.assertLess(self.canvas.coords(self.ticker.image_items[1])[0], self.canvas.coords(self.ticker.items[2])[0])
        padding = 2 + max(1, self.ticker.font.measure(' '))
        home_left = self.canvas.coords(self.ticker.image_items[0])[0]
        away_right = self.canvas.coords(self.ticker.image_items[1])[0] + self.ticker.images['away'].width()
        self.assertEqual(home_left - self.ticker.offsets[1], padding)
        self.assertEqual(self.canvas.coords(self.ticker.items[2])[0] - away_right, padding)

    def test_missing_logo_does_not_add_padding(self):
        parts = ('Thuis', ('home',), '  20 - 19  ', ('away',), 'Uit')
        self.ticker.render(parts, self.font, 'white', True, 30, 0, 40, {})
        width_without_logos = self.ticker.width
        self.assertEqual([chunk for chunk, _ in self.ticker.chunks],
                         [parts[0], parts[2], parts[4]])
        self.assertFalse(self.ticker.image_items)
        self.ticker.render((parts[0], parts[2], parts[4]), self.font,
                           'white', True, 30, 0, 40)
        self.assertEqual(self.ticker.width, width_without_logos)

    def test_logo_height_tracks_font_and_keeps_aspect_ratio(self):
        images = {'wide': Image.new('RGBA', (200, 100), 'red')}
        parts = (('wide',), 'Uitslag')
        for size in (12, 32, 48):
            self.ticker.render(parts, ('Arial', size, 'bold'), 'white', True,
                               30, 0, 40, images)
            height = self.ticker.font.metrics('linespace')
            logo = self.ticker.images['wide']
            self.assertEqual(logo.height(), height)
            self.assertEqual(logo.width(), height * 2)
            padding = 2 + max(1, self.ticker.font.measure(' '))
            self.assertEqual(self.ticker.logo_padding, padding)
            self.assertEqual(self.ticker.offsets[1], logo.width() + 2 * padding)
        prepared = self.ticker.images['wide']
        self.ticker.render(parts, ('Arial', 48, 'bold'), 'white', True,
                           30, -10, 40, images)
        self.assertIs(self.ticker.images['wide'], prepared)


if __name__ == '__main__':
    unittest.main()
