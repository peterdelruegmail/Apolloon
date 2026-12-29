import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image, UnidentifiedImageError
import slideshow
import livescores


class ImageSafetyTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / 'slide.png'

    def test_supported_formats(self):
        for fmt in slideshow.SLIDE_FORMATS:
            with self.subTest(format=fmt):
                Image.new('RGB', (12, 9), 'white').save(self.path, format=fmt)
                result = slideshow.load_slide_image(self.path)
                self.assertEqual(result.size, (12, 9))
                self.assertEqual(result.mode, 'RGB')

    def test_reject_renamed_unsupported_format(self):
        Image.new('RGB', (12, 9)).save(self.path, format='TIFF')
        with self.assertRaises(UnidentifiedImageError):
            slideshow.load_slide_image(self.path)

    def test_reject_oversized_file_before_decoding(self):
        self.path.write_bytes(b'x' * 100)
        with patch.object(slideshow, 'MAX_SLIDE_BYTES', 99), \
             patch.object(Image, 'open') as decoder:
            with self.assertRaisesRegex(ValueError, 'te groot'):
                slideshow.load_slide_image(self.path)
            decoder.assert_not_called()

    def test_reject_oversized_dimensions_before_conversion(self):
        Image.new('RGB', (12, 9)).save(self.path)
        with patch.object(slideshow, 'MAX_SLIDE_PIXELS', 107), \
             patch.object(slideshow.ImageOps, 'exif_transpose') as convert:
            with self.assertRaisesRegex(ValueError, 'pixels'):
                slideshow.load_slide_image(self.path)
            convert.assert_not_called()


    def test_logos_accept_known_raster_images_but_not_unsupported_format(self):
        url = 'https://www.clubee.com/example.png'
        self.addCleanup(livescores.fetch_logo.cache_clear)
        for fmt in ('PNG', 'GIF', 'TIFF'):
            with self.subTest(format=fmt):
                buffer = io.BytesIO()
                Image.new('RGB', (12, 9)).save(buffer, format=fmt)
                buffer.seek(0)
                livescores.fetch_logo.cache_clear()
                opener = Mock()
                opener.open.return_value = buffer
                with patch.object(livescores.urllib.request, 'build_opener', return_value=opener):
                    if fmt == 'TIFF':
                        with self.assertRaises(UnidentifiedImageError):
                            livescores.fetch_logo(url)
                    else:
                        result = livescores.fetch_logo(url)
                        self.assertEqual(result.mode, 'RGBA')
                        self.assertGreater(result.width, 0)


if __name__ == '__main__':
    unittest.main()
