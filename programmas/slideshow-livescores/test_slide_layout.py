import tempfile
from pathlib import Path
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

from PIL import Image, ImageTk
import slideshow


class SlideLayoutTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.folder = tempfile.TemporaryDirectory()
        self.slide = slideshow.Slideshow.__new__(slideshow.Slideshow)
        self.slide.window = self.root
        self.slide.canvas = tk.Canvas(self.root)
        for name in ('image_item', 'status_item'):
            creator = (self.slide.canvas.create_image if name == 'image_item'
                       else self.slide.canvas.create_text)
            setattr(self.slide, name, creator(0, 0))
        self.slide.live_bg = self.slide.canvas.create_rectangle(0, 0, 0, 0)
        self.slide.ticker_bg = self.slide.canvas.create_rectangle(0, 0, 0, 0)
        self.slide.position_live = Mock()
        self.slide.position_ticker = Mock()
        self.slide.live_height = 80
        self.slide.height = 96
        self.slide.fit = 'cover'
        self.slide.fit_between_tickers = True

    def tearDown(self):
        self.root.destroy()
        self.folder.cleanup()

    def render(self, size, viewport=(1000, 700)):
        image = Image.new('RGB', size, 'white')
        # Distinct edges must survive scaling; cover would crop these away.
        image.paste('red', (0, 0, size[0], 10))
        image.paste('blue', (0, size[1] - 10, size[0], size[1]))
        self.slide.current = Path(self.folder.name) / 'slide.png'
        image.save(self.slide.current)
        with patch.object(self.slide.canvas, 'winfo_width', return_value=viewport[0]), \
             patch.object(self.slide.canvas, 'winfo_height', return_value=viewport[1]):
            self.slide.render_current()

    def test_entire_slide_fits_for_each_combination_of_visible_tickers(self):
        for top, bottom in ((False, False), (True, False), (False, True), (True, True)):
            for size in ((1600, 900), (600, 1200)):
                with self.subTest(top=top, bottom=bottom, size=size):
                    self.slide.live_enabled = top
                    self.slide.enabled = bottom
                    self.render(size)
                    image = ImageTk.getimage(self.slide.photo)
                    free_height = 700 - (80 if top else 0) - (96 if bottom else 0)
                    self.assertLessEqual(image.width, 1000)
                    self.assertLessEqual(image.height, free_height)
                    self.assertAlmostEqual(image.width / image.height,
                                           size[0] / size[1], delta=0.005)
                    self.assertEqual(image.getpixel((image.width // 2, 0))[:3], (255, 0, 0))
                    self.assertEqual(image.getpixel((image.width // 2, image.height - 1))[:3], (0, 0, 255))
                    _, center_y = self.slide.canvas.coords(self.slide.image_item)
                    self.assertGreaterEqual(center_y - image.height / 2, 80 if top else 0)
                    self.assertLessEqual(center_y + image.height / 2, 700 - (96 if bottom else 0))

    def test_small_slide_is_enlarged_and_recomputed_after_resize(self):
        self.slide.live_enabled = self.slide.enabled = True
        self.render((160, 90))
        first = self.slide.photo.width(), self.slide.photo.height()
        self.assertGreater(first[0], 160)
        self.render((160, 90), (640, 480))
        self.assertLess(self.slide.photo.width(), first[0])
        self.assertLessEqual(self.slide.photo.height(), 480 - 80 - 96)

    def test_disabling_full_slide_option_preserves_cover(self):
        self.slide.live_enabled = self.slide.enabled = True
        self.slide.fit_between_tickers = False
        self.render((600, 1200))
        self.assertEqual((self.slide.photo.width(), self.slide.photo.height()), (1000, 524))

    def test_tickers_using_all_available_height_hide_the_slide(self):
        self.slide.live_enabled = self.slide.enabled = True
        self.render((160, 90), (640, 100))
        self.assertEqual(self.slide.canvas.itemcget(self.slide.image_item, 'image'), '')


if __name__ == '__main__':
    unittest.main()
