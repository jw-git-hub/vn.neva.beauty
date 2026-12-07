import random
import unittest
from unittest import mock

from PIL import Image

import make_images

FRAME_SIZE = 200


def flat_frame():
    """Однотонный кадр: кодируется в крошечный файл, потолок не нарушает."""
    return Image.new("RGB", (FRAME_SIZE, FRAME_SIZE), (200, 150, 140))


def noisy_frame():
    """Белый шум: вес на пиксель заведомо выше любого потолка, как у текстуры волос."""
    generator = random.Random(0)
    noise = bytes(generator.randrange(256) for _ in range(FRAME_SIZE * FRAME_SIZE * 3))
    return Image.frombytes("RGB", (FRAME_SIZE, FRAME_SIZE), noise)


class CeilingTest(unittest.TestCase):
    def test_ceiling_is_the_reference_value_at_reference_width(self):
        self.assertAlmostEqual(make_images.max_bytes_per_pixel(make_images.REFERENCE_WIDTH),
                               make_images.MAX_BYTES_PER_PIXEL_AT_REFERENCE)

    def test_narrower_copy_is_allowed_more_bytes_per_pixel(self):
        self.assertGreater(make_images.max_bytes_per_pixel(320), make_images.max_bytes_per_pixel(760))


class QualityChoiceTest(unittest.TestCase):
    def test_light_frame_stays_on_default_quality(self):
        quality, _ = make_images.encode_within_ceiling(flat_frame())
        self.assertEqual(quality, make_images.QUALITY)

    def test_heavy_frame_gets_lower_quality_but_not_below_floor(self):
        quality, data = make_images.encode_within_ceiling(noisy_frame())
        self.assertLess(quality, make_images.QUALITY)
        self.assertEqual(quality, make_images.QUALITY_FLOOR)
        self.assertGreater(len(data), 0)

    def test_quality_drops_in_steps_only_until_file_fits(self):
        frame = flat_frame()
        pixels = frame.width * frame.height
        ceiling_bytes = make_images.max_bytes_per_pixel(frame.width) * pixels
        sizes = {78: ceiling_bytes * 1.5, 76: ceiling_bytes * 1.2, 74: ceiling_bytes * 0.9}
        with mock.patch("make_images.encode_webp",
                        side_effect=lambda image, quality: b"x" * int(sizes[quality])):
            quality, _ = make_images.encode_within_ceiling(frame)
        self.assertEqual(quality, 74)


class StemSelectionTest(unittest.TestCase):
    STEMS = [("service_hero", "tokio-inkarami"), ("related_card", "card-tokio-inkarami"),
             ("service_hero", "facial-treatments")]

    def select(self, requested):
        with mock.patch("make_images.load_stems", return_value=self.STEMS):
            return make_images.select_stems(requested)

    def test_no_names_selects_every_frame(self):
        self.assertEqual(self.select([]), self.STEMS)

    def test_names_select_only_those_frames(self):
        self.assertEqual(self.select(["tokio-inkarami", "card-tokio-inkarami"]), self.STEMS[:2])

    def test_unknown_name_is_named_in_the_error(self):
        with self.assertRaisesRegex(SystemExit, "no-such-frame"):
            self.select(["no-such-frame"])


if __name__ == "__main__":
    unittest.main()
