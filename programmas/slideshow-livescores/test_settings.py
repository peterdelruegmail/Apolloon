"""Regression tests for the actual Tk settings window (no network requests)."""
import tempfile
from pathlib import Path
import tkinter as tk
import unittest
from unittest.mock import patch

import slideshow


class SettingsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.config = Path(folder.name) / 'settings.ini'
        self.config.write_text(
            '[LiveScores]\ntextcolor = #123456\nbackgroundcolor = #234567\n'
            '[Ticker]\ntextcolor = #345678\nbackgroundcolor = #456789\n',
            encoding='utf-8')
        self.addCleanup(patch.stopall)
        patch.object(slideshow, 'CONFIG', self.config).start()
        patch.object(slideshow.Settings, 'load_divisions').start()
        self.settings = slideshow.Settings()
        self.root = self.settings.root
        self.addCleanup(self.close_window)
        self.root.update()
        self.page = next(child for child in self.root.winfo_children()
                         if isinstance(child, tk.Canvas))

    def close_window(self):
        # Cancel scheduled callbacks before destroying the test's interpreter.
        for callback in self.root.tk.splitlist(self.root.tk.call('after', 'info')):
            self.root.after_cancel(callback)
        self.root.destroy()

    def color_controls(self, section, label):
        group = self.settings.option_groups[section]
        row = next(w.grid_info()['row'] for w in group.winfo_children()
                   if isinstance(w, slideshow.ttk.Label) and w.cget('text') == label)
        return (group.grid_slaves(row=row, column=1)[0],
                group.grid_slaves(row=row, column=2)[0])

    def test_playback_shortcut_hint_has_readable_separator(self):
        panel = self.settings.option_groups['Slideshow'].master
        labels = [str(widget.cget('text')) for widget in panel.winfo_children()
                  if isinstance(widget, slideshow.ttk.Label)]
        self.assertIn('Tijdens afspelen: F2 of Esc instellingen  |  F11 venster/volledig scherm', labels)

    def test_presentation_and_independent_color_controls(self):
        self.assertEqual(self.settings.option_groups['Slideshow'].cget('text'), 'Presentatie')
        cases = (
            ('LiveScores', 'Tekstkleur', 'TextColor', '#123456', '#aabbcc'),
            ('LiveScores', 'Achtergrondkleur', 'BackgroundColor', '#234567', '#112233'),
            ('Ticker', 'Tekstkleur', 'TextColor', '#345678', '#445566'),
            ('Ticker', 'Achtergrondkleur', 'BackgroundColor', '#456789', '#778899'),
        )
        for section, label, key, initial, new in cases:
            with self.subTest(section=section, key=key):
                entry, button = self.color_controls(section, label)
                self.assertEqual(entry.get(), initial)
                with patch.object(slideshow.colorchooser, 'askcolor',
                                  return_value=(None, new)) as picker:
                    button.invoke()
                    picker.assert_called_once_with(color=initial, parent=self.root)
                self.assertEqual(entry.get(), new.upper())
                # Cancelling the native dialog must retain the user's choice.
                with patch.object(slideshow.colorchooser, 'askcolor', return_value=(None, None)):
                    button.invoke()
                self.assertEqual(entry.get(), new.upper())
        self.assertTrue(self.settings.save())
        saved = slideshow.read_config()
        for section, _, key, _, new in cases:
            self.assertEqual(saved.get(section, key), new.upper())

    def test_invalid_color_is_rejected_without_overwriting_ini(self):
        original = self.config.read_bytes()
        for section in ('LiveScores', 'Ticker'):
            for key in ('TextColor', 'BackgroundColor'):
                with self.subTest(section=section, key=key):
                    var = self.settings.values[(section, key)]
                    old = var.get()
                    var.set('geen-geldige-kleur')
                    with patch.object(slideshow.messagebox, 'showerror') as error:
                        self.assertFalse(self.settings.save())
                        self.assertIn('ongeldige', error.call_args.args[1])
                    self.assertEqual(self.config.read_bytes(), original)
                    var.set(old)

    def test_saved_colors_reach_both_tickers(self):
        values = self.settings.values
        values[('LiveScores', 'TextColor')].set('#ABCDEF')
        values[('LiveScores', 'BackgroundColor')].set('#112233')
        values[('Ticker', 'TextColor')].set('#FEDCBA')
        values[('Ticker', 'BackgroundColor')].set('#332211')
        with patch.object(slideshow.Slideshow, 'refresh_live'):
            self.settings.start()
            slide = self.settings.slide
            self.assertIsNotNone(slide)
            self.root.update()
            slide.layout()
            self.assertEqual(slide.canvas.itemcget(slide.live_bg, 'fill'), '#112233')
            self.assertEqual(slide.canvas.itemcget(slide.ticker_bg, 'fill'), '#332211')
            self.assertEqual(slide.live_color, '#ABCDEF')
            self.assertEqual(slide.text_color, '#FEDCBA')
            self.assertTrue(slide.live_renderer.items)
            self.assertEqual(slide.canvas.itemcget(slide.live_renderer.items[0], 'fill'), '#ABCDEF')
            self.assertEqual(slide.canvas.itemcget(slide.ticker_items[0], 'fill'), '#FEDCBA')
            self.settings.return_to_settings()
            self.assertEqual(values[('LiveScores', 'TextColor')].get(), '#ABCDEF')
            self.assertEqual(values[('LiveScores', 'BackgroundColor')].get(), '#112233')

    def test_closed_dropdown_wheel_scrolls_settings_not_selection(self):
        for box, key in ((self.settings.division_box, 'Source'),
                         (self.settings.club_box, 'Club')):
            with self.subTest(key=key):
                self.assertGreater(len(box.cget('values')), 2)
                box.current(1)
                box.event_generate('<<ComboboxSelected>>')
                self.root.update()
                initial = box.get(), self.settings.values[('LiveScores', key)].get()
                self.page.yview_moveto(0)
                for sequence, kwargs in (('<MouseWheel>', {'delta': -120}),
                                         ('<Button-5>', {})):
                    before = self.page.yview()[0]
                    box.event_generate(sequence, **kwargs)
                    self.root.update()
                    self.assertEqual((box.get(), self.settings.values[('LiveScores', key)].get()), initial)
                    self.assertGreater(self.page.yview()[0], before)

    def test_open_dropdown_can_scroll_and_select(self):
        # Tk's real popdown list (separate toplevel) must retain native scrolling.
        for box, key in ((self.settings.division_box, 'Source'),
                         (self.settings.club_box, 'Club')):
            with self.subTest(key=key):
                self.page.yview_moveto(1)
                box.current(0)
                box.event_generate('<<ComboboxSelected>>')
                self.root.update()
                before_selection = box.get()
                tkapp = box.tk
                tkapp.call('ttk::combobox::Post', box._w)
                self.root.update()
                popdown = tkapp.call('ttk::combobox::PopdownWindow', box._w)
                listbox = popdown + '.f.l'
                try:
                    tkapp.call(listbox, 'yview', 'moveto', 0)
                    self.root.update()
                    before = float(tkapp.call(listbox, 'yview')[0])
                    sequence = '<Button-5>' if tkapp.call('tk', 'windowingsystem') == 'x11' else '<MouseWheel>'
                    args = () if sequence == '<Button-5>' else ('-delta', -120)
                    tkapp.call('event', 'generate', listbox, sequence, *args)
                    self.root.update()
                    self.assertGreater(float(tkapp.call(listbox, 'yview')[0]), before)
                    self.assertEqual(box.get(), before_selection)
                    # Select a visible entry from the open list.
                    index = int(tkapp.call(listbox, 'nearest', 5))
                    self.assertGreater(index, 0)
                    x, y, width, height = tkapp.call(listbox, 'bbox', index)
                    tkapp.call('event', 'generate', listbox, '<Button-1>', '-x', x + 2, '-y', y + height // 2)
                    tkapp.call('event', 'generate', listbox, '<ButtonRelease-1>', '-x', x + 2, '-y', y + height // 2)
                    self.root.update()
                    self.assertEqual(box.current(), index)
                    self.assertNotEqual(box.get(), before_selection)
                    expected = ((self.settings.divisions if key == 'Source' else self.settings.club_labels)
                                [box.get()])
                    self.assertEqual(self.settings.values[('LiveScores', key)].get(), expected)
                finally:
                    tkapp.call('ttk::combobox::Unpost', box._w)


if __name__ == '__main__':
    unittest.main()
